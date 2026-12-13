"""Small control and scoring checks. The development recordings are run separately."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile
import soundfile as sf

from audio_investigation import open_audio

from .criteria import check_limits
from .detectors import group_bursts
from .impulses import additional
from .inventory import coverage, validate
from .measure import VARIANTS, digest, measure, tolerances
from .prepare import prepare, write_copy
from .ranking import evaluate, family_first, percentiles, question_scores
from .review import summarize
from .score import compatible, match, outcomes, recall, review_load
from .support import exclusion, ranges


def mark(family, start, stop, channel=2, **values):
    return dict(channel=channel, family=family, start=start, stop=stop, anchor=start, **values)


def hit(family, start, stop, channel=2, **evidence):
    return dict(key=f"{channel}/{family}/{start}/{stop}", category=family, source_index=channel,
                start_frame=start, stop_frame=stop, anchor_frame=start, evidence=evidence)


class Inventory(unittest.TestCase):
    def test_derivatives_cannot_cross_by_session_original_or_digest(self):
        crop = dict(id="crop", recording="take1", session="A", sha256="a" * 64,
                    authorized=True, capture="digital", conditions=["speech"], split="development")
        encode = dict(crop, id="encode", recording="take2", sha256="b" * 64,
                      session="B", split="holdout", unseen=True)
        alias = dict(encode, id="alias")
        report = coverage(validate([crop, encode, alias]))
        self.assertEqual(report["sessions"]["holdout"], {"B": ["encode", "alias"]})
        with self.assertRaisesRegex(ValueError, "recording"):
            validate([encode, dict(alias, recording="take3")])
        with self.assertRaisesRegex(ValueError, "session"):
            validate([encode, dict(alias, session="C")])
        for field in ("session", "recording", "sha256"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "split by " + field):
                validate([crop, {**encode, field: crop[field]}])
        with self.assertRaisesRegex(ValueError, "unseen"):
            validate([dict(encode, unseen=False)])
        with self.assertRaisesRegex(ValueError, "authorized"):
            validate([dict(crop, authorized=False)])

    def test_reserved_source_is_refused_before_file_access(self):
        row = dict(id="reserved", recording="take", session="B", sha256="a" * 64,
                   authorized=True, capture="digital", conditions=[], split="holdout", unseen=True)
        with tempfile.TemporaryDirectory() as work:
            inventory = Path(work) / "inventory.json"
            inventory.write_text(json.dumps([row]))
            with self.assertRaisesRegex(ValueError, "holdout"):
                prepare(inventory, "reserved", Path(work) / "unavailable.wav", {})


class Preparation(unittest.TestCase):
    def test_only_passage_between_known_defect_and_first_repeat_witness(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path, inventory = work / "original.flac", work / "inventory.json"
        words = np.arange(32, dtype=np.int32) << 8  # One packed PCM24 word per step.
        sf.write(path, words, 48000, subtype="PCM_24")
        entry = dict(id="ramp", recording="ramp", session="generated", sha256=digest(path),
                     authorized=True, capture="generated", conditions=[], split="development")
        inventory.write_text(json.dumps([entry]))
        plan = dict(seed=1, channels=["ramp"], marks=[mark("repeat", 24, 28, channel=0)],
                    control_regions=[dict(channel=0, start=10, stop=16, label="known_defect",
                                          evidence="simulated log")],
                    passages=dict(seed=42, start=10, stop=30, frames=4))
        pair = prepare(inventory, "ramp", path, plan)
        events = json.loads((pair / "manifest.json").read_bytes())["events"]
        self.assertEqual(events["unmarked"]["intervals"], [dict(channel=0, start=16, stop=20)])
        np.testing.assert_array_equal(wavfile.read(pair / "marked.wav")[1][24:28], words[20:24])
        plan["passages"]["frames"] = 5
        with self.assertRaisesRegex(ValueError, "No unmarked passage"):
            prepare(inventory, "ramp", path, plan)

    def test_check_decoded_witness_and_other_channel_before_releasing_pair(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path, inventory = work / "original.wav", work / "inventory.json"
        words = np.arange(64, dtype=np.int32).reshape(32, 2) + (1 << 30)
        wavfile.write(path, 44100, words)
        entry = dict(id="words", recording="original", session="generated", sha256=digest(path),
                     authorized=True, capture="generated", conditions=[], split="development")
        inventory.write_text(json.dumps([entry]))
        plan = dict(seed=3, channels=["one", "two"], control_regions=[], marks=[
            mark("repeat", 13, 17, channel=1), mark("impulse", 21, 22, channel=0, change_fs=-0.25),
        ])
        pair = prepare(inventory, "words", path, plan)
        expected = words.copy()
        expected[13:17, 1] = words[9:13, 1]
        expected[21, 0] -= 1 << 29
        np.testing.assert_array_equal(wavfile.read(pair / "marked.wav")[1], expected)
        np.testing.assert_array_equal(wavfile.read(pair / "clean.wav")[1], words)

        # A writer can corrupt the keyed copy itself or a simultaneous unmarked word.
        errors = [(1, "Wrong decoded repeat"), (0, "Unexpected marked change at 14 on channel 0")]
        for channel, error in errors:
            def faulty_write(destination, data, info, channel=channel):
                if destination.name == "marked.wav":
                    data[14, channel] ^= 1
                write_copy(destination, data, info)

            with self.subTest(channel=channel), patch("evaluation.prepare.write_copy", faulty_write):
                with self.assertRaisesRegex(ValueError, error):
                    prepare(inventory, "words", path, plan)
        self.assertEqual(digest(path), entry["sha256"])
        self.assertEqual(list(work.rglob("manifest.json")), [pair / "manifest.json"])

        # A low bit can also change after preparation, before a scan is requested.
        expected[13, 1] ^= 1
        wavfile.write(pair / "marked.wav", 44100, expected)
        with self.assertRaisesRegex(ValueError, "Changed marked copy before scanning"):
            measure(pair)


class ImpulseTrials(unittest.TestCase):
    def test_equal_difference_flanks_can_have_different_prediction_errors(self):
        samples = np.zeros(28)
        settings = dict(cell_frames=4, flank_frames=8, floor_fs=0.001)

        def extra(name):
            return list(additional(samples, 100, 12, 16, settings | VARIANTS[name], set()))

        # A 0.12 FS jump clears 14 dB but not 18 dB above 0.02 FS.
        samples[20:] = np.tile([0, 0.02], 4)
        samples[13] = -0.12
        peak, = extra("adaptive")
        self.assertEqual(peak["anchor_frame"], 113)
        self.assertEqual(extra("residual"), [])
        self.assertEqual(peak["evidence"]["jump_fs"], -0.12)
        samples /= 4  # Same contrast in quiet material keeps the original margin.
        self.assertEqual(extra("adaptive"), [])

        # A ramp has the same absolute differences, but is perfectly predictable.
        samples[20:] = np.arange(8) * 0.02
        samples[13:15] = [0.06, 0.01]
        self.assertEqual(extra("adaptive"), [])
        peak, = extra("residual")
        self.assertEqual(peak["anchor_frame"], 113)
        self.assertAlmostEqual(peak["evidence"]["residual_fs"], 0.055)
        self.assertAlmostEqual(peak["evidence"]["threshold_fs"], 0.001 * 10**0.9)


class Matching(unittest.TestCase):
    def test_competing_bursts_use_each_hit_once_and_minimize_error(self):
        marks = {0: mark("burst", 100, 130), 1: mark("burst", 140, 170)}
        span = hit("burst", 110, 150)
        exact = hit("burst", 100, 130)
        extra = hit("burst", 102, 128)
        limits = tolerances(48000)
        controls = {0: {}, 1: {}}
        hits = [span, extra, hit("impulse", 141, 142), exact, hit("burst", 140, 170, channel=0)]
        result = match(marks, hits, limits, controls)
        self.assertEqual(result[0]["key"], exact["key"])
        self.assertEqual(result[0]["duplicates"], [extra["key"]])
        self.assertEqual(result[1]["key"], span["key"])
        self.assertEqual(result[1]["errors_frames"], dict(start=-30, stop=-20))
        self.assertEqual(result[1]["duplicates"], [])
        self.assertEqual(match(marks, reversed(hits), limits, controls), result)

        # The spanning hit is now the nearest to the first mark, but taking it
        # there would leave the second mark without a match.
        short = hit("burst", 100, 101)
        span = hit("burst", 100, 141)
        result = match(marks, [span, short], limits, controls)
        self.assertEqual([result[i]["key"] for i in marks], [short["key"], span["key"]])

    def test_preexisting_repeat_requires_both_witnesses_and_withholds_credit(self):
        marks = {0: mark("repeat", 600, 664, previous_start=536)}
        repeat = hit("repeat", 600, 664, previous_frames=[536, 600], repeated_frames=[600, 664])
        limits = tolerances(44100)
        controls = compatible(marks, [repeat], limits)
        outcome = match(marks, [repeat], limits, controls)[0]
        self.assertIsNone(outcome["key"])
        self.assertEqual(outcome["withheld"], [repeat["key"]])
        for change in (dict(previous_frames=[535, 599]), dict(repeated_frames=[601, 665])):
            wrong = dict(repeat, evidence={**repeat["evidence"], **change})
            controls = compatible(marks, [wrong], limits)
            self.assertEqual(match(marks, [repeat], limits, controls)[0]["key"], repeat["key"])

    def test_both_edges_and_ringing_limits_follow_the_source_clock(self):
        limits = tolerances(44100)
        marks = {0: mark("attenuation", 12000, 12500),
                 1: mark("ringing", 16000, 18000, frequency_hz=3000)}
        drop = hit("attenuation", 12088, 12412)
        ring = hit("ringing", 15780, 16500, frequency_hz=3399, tolerance_hz=399)
        edges = compatible(marks, [
            drop, hit("attenuation", 12000, 12589), hit("attenuation", 11911, 12500),
            ring, hit("ringing", 16221, 17000, frequency_hz=3000, tolerance_hz=399),
            hit("ringing", 16000, 16700, frequency_hz=3400, tolerance_hz=399),
        ], limits)
        self.assertEqual(edges[0], {drop["key"]: dict(start=88, stop=-88)})
        self.assertEqual(edges[1], {ring["key"]: dict(anchor=-220)})


class ReviewOrder(unittest.TestCase):
    def test_only_visible_peak_gets_credit_until_a_return_inside_the_burst(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "attack.wav"
        samples = np.zeros((300, 3))
        samples[100:130, 2] = 0.1
        samples[[102, 110, 112], 2] = [0.5, 0.8, 0.6]
        samples[111, 2] = 0  # One baseline sample before the next peak.
        wavfile.write(path, 10000, samples)
        first, best, later = [dict(hit("impulse", i, i + 1), demotion=0) for i in (102, 110, 112)]
        other = dict(hit("impulse", 102, 103, channel=0), demotion=0)
        tail = hit("ringing", 100, 250)
        burst = dict(hit("burst", 100, 130, flank_rms_fs=[0, 0]), demotion=0)
        hits = [best, other, later, first, tail, burst]
        settings = dict(floor_fs=1e-12, cell_frames=10, return_within_frames=10)
        with open_audio(path) as source:
            review, groups = group_bursts(source, settings, hits)
        self.assertEqual(review, [best, other, later, tail])
        group, = groups
        self.assertEqual(group["representative"], best["key"])
        self.assertEqual(group["member_keys"], [best["key"], first["key"], burst["key"]])

        summary = dict(settings=settings, support=dict(start_frame=0, stop_frame=300,
                       audio_source_indices=[2, 0], changes=dict(anchor_ranges=[[1, 300]])))
        events = dict(rate_hz=10000, channels=["one", "unused", "attack"],
                      marks=[mark("impulse", i, i + 1) for i in (102, 110, 112)])
        rows = outcomes(events, summary, dict(clean=[], marked=hits), tolerances(10000),
                        review_order=dict(clean=[], marked=review))
        self.assertEqual([r["outcome"] for r in rows], ["omitted", "visible", "visible"])

    def test_representatives_precede_fill_only_within_their_tier(self):
        gaps = [dict(hit("gap", a, a + 50, channel=0), demotion=0)
                for a in range(100, 1300, 100)]
        late = dict(hit("impulse", 1500, 1501), demotion=0)
        edge = dict(hit("step", 1, 2), demotion=1)
        ambiguous = dict(hit("repeat", 10, 74), demotion=2)
        baseline = [*gaps, late, edge, ambiguous]
        ordered = family_first(baseline)
        self.assertEqual(ordered[:10], [gaps[0], late, *gaps[1:9]])
        self.assertEqual(ordered[10:], [*gaps[9:], edge, ambiguous])
        self.assertEqual(baseline[:10], gaps[:10])

    def test_frozen_percentiles_keep_ties_and_defer_missing_families_within_tier(self):
        gap = dict(hit("gap", 100, 200), demotion=0, strength=100)
        repeat = dict(hit("repeat", 50, 306), demotion=0, strength=256)
        impulse = dict(hit("impulse", 500, 501), demotion=0, strength=2)
        burst = dict(hit("burst", 700, 800), demotion=0, strength=1)
        edge = dict(hit("impulse", 1, 2), demotion=1, strength=50)
        # Gap and burst both score 1/2, impulse 3/4. The stronger repeat has no scale.
        reference = dict(gap=[100, 100], impulse=[0, 1, 1, 3], burst=[0, 2])
        ordered = percentiles([gap, repeat, impulse, burst, edge], reference)
        self.assertEqual(ordered, [impulse, gap, burst, repeat, edge])

    def test_question_keeps_global_budget_and_original_channel_on_a_reordered_scan(self):
        summary = dict(
            input=dict(selection=dict(channels=[2, 0])),
            settings=dict(cell_frames=1, return_within_frames=1, min_gap_frames=1,
                          priority=dict(classes={"gap": 1, "impulse": 3})),
            support=dict(start_frame=0, stop_frame=1000, audio_source_indices=[2, 0],
                         changes=dict(anchor_ranges=[[1, 1000]]),
                         zero_runs=dict(status="searched", start_frame=0, stop_frame=1000)),
        )
        events = dict(rate_hz=1000, channels=["one", "unused", "three"], marks=[
            mark("gap", 20, 25), mark("impulse", 300, 301, channel=0),
            mark("impulse", 700, 701), mark("impulse", 1, 2),
        ])
        gaps = [dict(hit("gap", i, i + 5), demotion=0) for i in range(20, 220, 20)]
        other = [dict(hit("impulse", i, i + 1, channel=0), demotion=0) for i in range(300, 400, 10)]
        click = dict(hit("impulse", 700, 701), demotion=0)
        edge = dict(hit("impulse", 1, 2), demotion=1)
        baseline = dict(clean=[], marked=[*gaps, *other, click, edge])
        report = question_scores(events, summary, baseline, tolerances(1000),
                                 family="impulse", channel=2)
        self.assertEqual([r["index"] for r in report["class_order"]["marks"]], [2, 3])
        self.assertEqual(report["class_order"]["relevant"]["top_ten"]["matched"], 0)
        targeted = report["question_first"]
        self.assertEqual(targeted["relevant"]["top_ten"]["recall_all"], 1 / 2)
        self.assertEqual(targeted["shortlists"]["marked"]["top_ten_keys"],
                         [click["key"], *(g["key"] for g in gaps[:9])])
        self.assertEqual(baseline["marked"][:10], gaps)

    def test_only_timed_decisions_on_the_assigned_prefix_count_as_review(self):
        items = [dict(id="a", family="gap"), dict(id="b", family="repeat"),
                 dict(id="c", family="gap")]
        response = dict(reviewer="model", stopping_reason="time limit", items=[
            dict(id="a", active_seconds=1.5, decision="flat interval", follow_up=None),
            dict(id="b", active_seconds=3, decision="unclear", follow_up="compare words"),
        ])
        observed = summarize(items, response)
        self.assertEqual(observed["active_seconds"], 4.5)
        self.assertEqual(observed["items_examined"], 2)
        self.assertEqual(observed["by_family"]["repeat"]["follow_ups"], 1)
        self.assertEqual(observed["by_family"]["gap"]["active_seconds"], 1.5)
        self.assertIsNone(summarize(items, None)["active_seconds"])
        with self.assertRaisesRegex(ValueError, "assigned prefix"):
            summarize(items[1:], response)
        response["items"][0]["active_seconds"] = None
        with self.assertRaisesRegex(ValueError, "timed decisions"):
            summarize(items, response)


class Acceptance(unittest.TestCase):
    """Exercise the decision on simulated reports only, without opening a recording."""

    @staticmethod
    def source(name, *, session=None):
        return dict(recording=name, session=session or name, split="holdout", unseen=True,
                    sha256=hashlib.sha256(name.encode()).hexdigest(), authorized=True,
                    capture="microphone" if name == "a" else "digital",
                    conditions=["speech", "acoustic_instruments", "percussion", "dense_music",
                                "quiet", "intentional_silence", "fades", "sharp_attacks"])

    def setUp(self):
        self.roster = [self.source(name) for name in "abcd"]
        self.reports = {r["recording"]: self.orders(r) for r in self.roster}

    @staticmethod
    def orders(row, *, keyed_gap=False, burst=False, impulse_frame=6000, extended=False):
        # Ten gaps fill class order. Family first can surface an impulse
        # and a burst at the cost of the last gaps.
        widths = dict(gap=[100, 100], impulse=[1] * 4, step=[500] * 2, burst=[50] * 2,
                      ringing=[500] * 2, attenuation=[100] * 2, repeat=[32, 64, 128, 256, 512])
        marks = [mark("zero_run", 0, 100, channel=0)]
        for family, sizes in widths.items():
            for size in sizes:
                a = 2000 * len(marks)
                params = dict(previous_start=a - size) if family == "repeat" else {}
                marks.append(mark(family, a, a + size, channel=0, **params))
        events = dict(rate_hz=10000, channels=["quiet"], marks=marks,
                      control_regions=[dict(channel=0, start=50000, stop=200000, label="negative")])
        manifest = dict(row, seed=1, events=events)
        lengths = widths["repeat"] if extended else [64, 128, 256]
        span = dict(status="searched", start_frame=0, stop_frame=220000)
        support = dict(span, source_indices=[0], audio_source_indices=[0], zero_runs=span,
                       attenuation_and_burst=span, ringing=span, changes=dict(anchor_ranges=[[1, 220000]]),
                       repeats=dict(lengths=[dict(span, length_frames=n) for n in lengths]))
        settings = dict(cell_frames=10, min_gap_frames=10, return_within_frames=10,
                        priority=dict(classes=[*widths, "zero_run"]), repeat_frames=lengths,
                        ringing=dict(hop_frames=10))
        scans = {m: dict(elapsed_seconds=2, peak_rss_kib=45000, summary=dict(
            settings=settings, support=support, findings=dict(scan_id=f"{m}-{extended}")))
            for m in ("clean", "marked")}
        trial = dict(scans=scans, manifest_sha256=row["recording"], tolerances=tolerances(10000))
        hits = [hit("gap", a, a + 200, channel=0) for a in range(40000, 45000, 500)]
        if keyed_gap:
            hits[-1] = hit("gap", 2000, 2100, channel=0)
        if extended:
            for n in (32, 512):
                a = next(m["start"] for m in marks if m["stop"] - m["start"] == n)
                hits.append(hit("repeat", a, a + n, channel=0, previous_frames=[a - n, a],
                                repeated_frames=[a, a + n]))
        if impulse_frame is not None:
            hits.append(hit("impulse", impulse_frame, impulse_frame + 1, channel=0))
        if burst:
            hits.append(hit("burst", 18000, 18050, channel=0))
        hits = [dict(h, demotion=0) for h in hits]

        def reviewed(ordered):
            report = evaluate(manifest, trial, dict(clean=[], marked=ordered))
            items = [dict(id=h["key"], key=h["key"], family=h["category"]) for h in ordered[:10]]
            answers = [dict(id=i["id"], active_seconds=9, decision="visible", follow_up=None) for i in items]
            report["review"] = summarize(items, dict(reviewer="model", stopping_reason="ten", items=answers))
            return report

        if extended:
            return reviewed(hits)
        return dict(class_order=reviewed(hits), family_first=reviewed(family_first(hits)))

    def test_identical_source_cannot_supply_a_fourth_session(self):
        self.roster[3]["sha256"] = self.roster[2]["sha256"]
        with self.assertRaisesRegex(ValueError, "source digest"):
            check_limits("family_first", self.roster, self.reports)

    def test_equal_overall_gain_can_hide_a_family_loss(self):
        self.assertEqual(check_limits("family_first", self.roster, self.reports)["decision"], "adopt")
        self.reports["a"] = self.orders(self.roster[0], keyed_gap=True, burst=True)
        result = check_limits("family_first", self.roster, self.reports)
        self.assertEqual(result["decision"], "retain")
        self.assertEqual(result["failed"], ["gap top-ten recall"])

    def test_mean_gain_cannot_hide_a_losing_session(self):
        # An unkeyed impulse displaces a marked gap in session a. Seven
        # sessions gain one mark and two gain two. Both the overall gain
        # (+5 points) and the gap loss (−5 points) meet the frozen limits.
        self.reports["a"] = self.orders(self.roster[0], keyed_gap=True, impulse_frame=47000)
        for name in "efghij":
            row = self.source(name)
            self.roster.append(row)
            self.reports[name] = self.orders(row, burst=name in "ef")
        result = check_limits("family_first", self.roster, self.reports)
        self.assertEqual(result["decision"], "retain")
        self.assertEqual(result["failed"], ["session agreement"])

    def test_extra_take_cannot_give_one_session_more_weight(self):
        # The five takes gain 1, 1, 1, 0 and 2 marks. The last take belongs
        # to the first session, giving session means of 1.5, 1, 1 and 0.
        extra = self.source("e", session="a")
        self.reports["e"] = self.orders(extra, burst=True)
        self.reports["d"] = self.orders(self.roster[3], impulse_frame=None)
        result = check_limits("family_first", [*self.roster, extra], self.reports)
        self.assertEqual(result["decision"], "retain")
        self.assertEqual(result["failed"], ["primary gain"])

    def test_repeat_gains_and_measured_scans_cannot_replace_one_missing_review(self):
        for row in self.roster:
            self.reports[row["recording"]]["repeat-both"] = self.orders(row, extended=True)
        self.assertEqual(check_limits("repeat-both", self.roster, self.reports)["decision"], "adopt")
        self.reports["b"]["class_order"]["review"] = summarize([], None)
        result = check_limits("repeat-both", self.roster, self.reports)
        self.assertEqual(result["decision"], "insufficient evidence")
        self.assertEqual(result["missing"], ["b class_order complete timed review"])


class Scoring(unittest.TestCase):
    def test_visible_burst_can_change_matches_when_the_other_hit_is_omitted(self):
        summary = dict(settings=dict(cell_frames=2), support=dict(
            start_frame=0, stop_frame=300, audio_source_indices=[2, 0],
            attenuation_and_burst=dict(status="searched", start_frame=40, stop_frame=258)))
        events = dict(rate_hz=2000, channels=["attacks", "unused", "noise"],
                      marks=[mark("burst", 100, 130), mark("burst", 140, 170)])
        span = hit("burst", 110, 150)
        marked = [hit("impulse", i, i + 1, channel=0) for i in range(10, 100, 10)]
        marked.extend([span, hit("burst", 102, 130)])
        rows = outcomes(events, summary, dict(clean=[], marked=marked), tolerances(2000))
        self.assertEqual(rows[1]["full"]["key"], span["key"])
        self.assertEqual(rows[0]["top_ten"]["key"], span["key"])
        self.assertEqual(rows[1]["outcome"], "omitted")

    def test_four_marks_separate_search_miss_omission_and_exclusion(self):
        summary = dict(
            settings=dict(cell_frames=10, return_within_frames=10, min_gap_frames=10,
                          repeat_frames=[64]),
            support=dict(start_frame=1000, stop_frame=5000, source_indices=[2, 0],
                         audio_source_indices=[2, 0], changes=dict(anchor_ranges=[[1001, 5000]]),
                         zero_runs=dict(status="searched", start_frame=1000, stop_frame=4991)),
        )
        events = dict(rate_hz=10000, channels=["attacks", "unused", "noise"], marks=[
            mark("impulse", 1500, 1501), mark("gap", 2000, 2100),
            mark("impulse", 2500, 2501, change_fs=1e-6),
            mark("repeat", 4000, 4512, previous_start=3488),
        ])
        distractors = [hit("gap", a, a + 100, channel=0) for a in range(1200, 3000, 200)]
        found = hit("impulse", 1500, 1501)
        visible = hit("gap", 2000, 2100)
        ordered = dict(clean=[], marked=[*distractors, visible, found])
        rows = outcomes(events, summary, ordered, tolerances(10000))
        self.assertEqual([r["outcome"] for r in rows], ["omitted", "visible", "missed", "excluded"])
        self.assertEqual(rows[-1]["exclusion"], "unsearched_repeat_length")
        scores = recall(rows, events["rate_hz"])
        self.assertEqual(scores["full"]["recall_eligible"], 2 / 3)
        self.assertEqual(scores["full"]["recall_all"], 2 / 4)
        self.assertEqual(scores["top_ten"]["recall_eligible"], 1 / 3)
        self.assertEqual(scores["top_ten"]["recall_all"], 1 / 4)

        # A control outside its own prefix must veto even a visible marked hit.
        ordered["clean"] = [*distractors, found, visible]
        rows = outcomes(events, summary, ordered, tolerances(10000))
        self.assertEqual(rows[1]["outcome"], "withheld")
        self.assertIsNone(rows[1]["top_ten"]["key"])

    def test_crop_alignment_flanks_and_overlapping_search_lengths(self):
        support = dict(
            start_frame=13, stop_frame=1013, source_indices=[2], audio_source_indices=[2],
            attenuation_and_burst=dict(status="searched", start_frame=213, stop_frame=803),
            repeats=dict(lengths=[
                dict(status="searched", length_frames=32, start_frame=45, stop_frame=982),
                dict(status="searched", length_frames=64, start_frame=77, stop_frame=950),
            ]),
            ringing=dict(status="searched", start_frame=213, stop_frame=864),
        )
        summary = dict(support=support, settings=dict(cell_frames=10, repeat_frames=[64],
                                                      ringing=dict(hop_frames=10)))
        self.assertIsNone(exclusion(mark("attenuation", 213, 233), summary))
        self.assertIsNotNone(exclusion(mark("attenuation", 214, 234), summary))
        self.assertIsNotNone(exclusion(mark("burst", 783, 823), summary))
        self.assertEqual(ranges(summary, "ringing"), [(213, 873)])
        short = mark("repeat", 500, 532, previous_start=468)
        self.assertIsNotNone(exclusion(short, summary))
        summary["settings"]["repeat_frames"].append(32)
        self.assertIsNone(exclusion(short, summary))
        self.assertEqual(ranges(summary, "repeat"), [(45, 982)])

    def test_only_supported_negative_channel_time_supplies_the_alarm_rate(self):
        # Two 30 s intersections at 1 kHz. Channel 1 is outside the selection.
        summary = dict(settings=dict(cell_frames=1), support=dict(
            start_frame=0, stop_frame=40000, audio_source_indices=[2, 0, 3, 4],
            changes=dict(anchor_ranges=[[1, 40000]])))
        events = dict(rate_hz=1000, control_regions=[
            dict(channel=i, start=0, stop=30001, label="negative") for i in range(3)
        ] + [dict(channel=3, start=0, stop=30001, label="intentional"),
             dict(channel=2, start=30001, stop=30002, label="known_defect", evidence="log")])
        clean = [hit("impulse", 100, 101, channel=i) for i in [0, 2, 3, 4]]
        clean.append(hit("impulse", 30001, 30002, channel=2))
        load = review_load(events, summary, dict(clean=clean, marked=[]), [], ["impulse"])
        impulse = load["impulse"]
        self.assertEqual(impulse["clean_channel_minutes"], 1)
        self.assertEqual(impulse["full"]["alarms_per_channel_minute"], 2)
        self.assertEqual(impulse["full"]["clean"]["by_kind"],
                         dict(false_alarm=2, intentional=1, known_defect=1, unlabeled=1))
        events["control_regions"] = []
        load = review_load(events, summary, dict(clean=clean, marked=[]), [], ["impulse"])
        self.assertIsNone(load["impulse"]["full"]["alarms_per_channel_minute"])
        self.assertEqual(load["impulse"]["full"]["rate_reason"], "no_eligible_clean_exposure")

    def test_detector_ambiguity_does_not_override_control_labels(self):
        summary = dict(settings=dict(cell_frames=1, repeat_frames=[32]), support=dict(
            start_frame=0, stop_frame=62000, source_indices=[0], audio_source_indices=[0],
            zero_runs=dict(status="searched", start_frame=0, stop_frame=62000),
            repeats=dict(lengths=[dict(length_frames=32, status="searched",
                                       start_frame=32, stop_frame=61969)])))
        events = dict(rate_hz=1000, control_regions=[
            dict(channel=0, start=100, stop=60100, label="negative"),
            dict(channel=0, start=60100, stop=62000, label="ambiguous"),
        ])
        run = hit("zero_run", 200, 300, channel=0)
        repeat = hit("repeat", 400, 432, channel=0, ambiguity=["low_diversity"])
        uncertain = hit("repeat", 61000, 61032, channel=0)
        ordered = dict(clean=[run, repeat, uncertain], marked=[run, repeat])
        load = review_load(events, summary, ordered, [], ["zero_run", "repeat"])
        self.assertEqual(load["zero_run"]["full"]["alarms_per_channel_minute"], 1)
        self.assertEqual(load["repeat"]["top_ten"]["alarms_per_channel_minute"], 1)
        clean = load["repeat"]["full"]["clean"]
        self.assertEqual(clean["by_kind"], dict(false_alarm=1, ambiguous=1))
        self.assertEqual(clean["detector_ambiguous_by_kind"], dict(false_alarm=1))
        self.assertEqual(clean["total"], 2)
        self.assertEqual(load["zero_run"]["full"]["marked"]["detector_ambiguous_by_kind"],
                         dict(other=1))
