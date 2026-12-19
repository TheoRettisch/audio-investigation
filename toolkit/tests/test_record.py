import json
from pathlib import Path
import tempfile
import unittest

from audio_investigation import AudioError, InvestigationRecord


def predictions():
    entries = []
    for name, position in (("mute", 72000), ("delete", 71520)):
        entries.extend([
            dict(id=name, kind="hypothesis", explanation=name, conditions="480 frames"),
            dict(id=name+"-p", kind="prediction", hypothesis=name, outcome=f"marker at {position}",
                 conditions="common start", against="marker elsewhere", prior_knowledge="before_check"),
        ])
    return entries


def start():
    return InvestigationRecord.create(dict(record_id="edit", question="Muted or removed?",
                                           decision="Restore timeline?", entries=predictions()))


def extend(record, *entries, **options):
    return record.extend({**record.parent(), "entries": list(entries)}, **options)


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.directory / "record.json"

    def test_predictions_precede_evidence(self):
        first = start()
        later = extend(first, dict(id="crop", kind="hypothesis", explanation="crop", conditions="B"),
                       dict(predictions()[1], id="crop-p", hypothesis="crop",
                            prior_knowledge="after_result", clues="discrepancy on B"))
        initial, revised = later.to_dict()["revisions"]
        self.assertEqual(initial["entries"], predictions())
        self.assertEqual(revised["entries"][1]["clues"], "discrepancy on B")
        self.assertEqual(revised["entries"][1]["prior_knowledge"], "after_result")
        self.assertEqual(first.to_dict()["revisions"], [initial])

    def test_reject_partial_update_and_fork(self):
        base = start()
        one, two = [extend(base, dict(predictions()[0], id=name)) for name in ("X", "Y")]
        before = one.to_dict()
        with self.assertRaisesRegex(AudioError, "parent"):
            one.extend({**two.parent(), "entries": [dict(predictions()[0], id="Z")]})
        with self.assertRaisesRegex(AudioError, "earlier"):
            extend(one, dict(predictions()[0], id="Z"), dict(predictions()[1], id="p", hypothesis="W"),
                   dict(predictions()[0], id="W"))
        self.assertEqual(one.to_dict(), before)

    def test_strict_history(self):
        data = start().to_dict()
        valid = json.dumps(data)
        for text in [valid.replace('"number": 1', '"number": true'),
                     valid.replace('"number": 1', '"number": 1, "number": 1'),
                     valid.replace('"number": 1', '"number": 1e500'),
                     valid.replace('"number": 1', '"number": 2')]:
            self.path.write_text(text)
            with self.assertRaises(AudioError) as error:
                InvestigationRecord.load(self.path)
            self.assertEqual(error.exception.code, "invalid_investigation")

    def test_attribution_and_prediction_ownership(self):
        report = dict(id="o", kind="report", observer="editor", account="Marker stayed put",
                      conditions="same start")
        mute = assessment("mute", "o", "supports")
        other = assessment("delete", "o", "contradicts")
        base = start()
        with self.assertRaisesRegex(AudioError, "another hypothesis"):
            extend(base, report, mute, dict(other, hypothesis="mute"))
        with self.assertRaisesRegex(AudioError, "inconclusive"):
            extend(base, gap("o"), mute)
        cited = dict(id="heard", kind="listening", item="clip", attempt="first", view="solo B",
                     conditions="sighted", account="brief gap")
        history = extend(base, report, cited, mute, other).to_dict()
        self.assertEqual(history["revisions"][1]["entries"], [report, cited, mute, other])
        self.assertEqual(len(base.to_dict()["revisions"]), 1)


def gap(key):
    return dict(id=key, kind="gap", missing="time", reason="ambiguous", conditions="repeated")


def assessment(name, observation, direction="inconclusive", **binding):
    return dict(id=name+"-a", kind="assessment", hypothesis=name, reading="limited",
                uncertainty="origin", links=[dict(prediction=name+"-p", observation=observation,
                direction=direction, reason="expected position", **binding)])


def trials(target="marker", lead="lead"):
    members = [dict(check="movement", condition="same origin", prediction=name+"-p", criterion="time")
               for name in ("mute", "delete")]
    control = dict(id="origin", prerequisites=[], observation=lead, criterion="zero shift",
                   observer="editor", outcome="failed", reason="two frames")
    return [dict(id="use-"+member["prediction"], kind="trial", trial="run", target=target,
                 expected=members, controls=[control.copy()], validity="invalid", **member)
            for member in members]


def report(key):
    return dict(id=key, kind="report", observer="editor", account=key, conditions="same start")


class TrialTests(unittest.TestCase):
    def test_return_to_failed_condition_still_needs_new_evidence(self):
        mute, delete = trials()
        failed = extend(start(), report("marker"), report("lead"), mute, delete)
        member = delete["expected"][1]
        retry = dict(delete, id="retry", trial="repeat", expected=[member],
                     controls=[], validity="valid", no_controls="assumed common start")
        clock = dict(retry, id="clock", trial="other", condition="external clock",
                     expected=[dict(member, condition="external clock")],
                     supersedes=delete["id"], change_reason="different reference")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "record"
            extend(failed, clock).save(path)
            changed = InvestigationRecord.load(path)
        link = assessment("delete", "marker", "supports", trial="retry")
        with self.assertRaisesRegex(AudioError, "Revise the blocked trial"):
            extend(changed, retry, link)
        retry.update(supersedes="clock", change_reason="return to first reference")
        with self.assertRaisesRegex(AudioError, "new evidence"):
            extend(changed, retry, link)
        del retry["no_controls"]
        retry["controls"] = [dict(delete["controls"][0], observation="pilot",
                                  outcome="passed", reason="pilot unchanged")]
        extend(changed, report("pilot"), retry, link)

    def test_complete_even_when_only_one_assessed(self):
        mute, delete = trials()
        base = extend(start(), report("marker"), report("lead"), gap("clock"))
        with self.assertRaisesRegex(AudioError, "membership"):
            extend(base, mute)
        with self.assertRaisesRegex(AudioError, "invalid trial"):
            extend(base, mute, dict(delete, validity="valid"))
        control = delete["controls"][0]
        control.update(outcome="passed", prerequisites=["clock"], reason="nominal")
        delete["controls"].append(dict(control, id="clock", observation="clock", prerequisites=[],
                                       outcome="unresolved", reason="missing timebase"))
        delete["validity"] = "unresolved"
        record = extend(base, mute, delete, assessment("mute", "marker", trial=mute["id"]))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history"
            record.save(path)
            record = InvestigationRecord.load(path)
            damaged = record.to_dict()
            del damaged["revisions"][-1]["entries"][1]
            path.write_text(json.dumps(damaged))
            with self.assertRaisesRegex(AudioError, "membership"):
                InvestigationRecord.load(path)
        with self.assertRaisesRegex(AudioError, "trial"):
            extend(record, dict(report("marker"), id="alias"), assessment("delete", "alias", "supports"))
        with self.assertRaisesRegex(AudioError, "inconclusive"):
            extend(record, assessment("delete", "marker", "supports", trial=delete["id"]))
        extend(record, report("count"), assessment("delete", "count", "contradicts"))
        member = delete["expected"][1]
        bypass = dict(delete, id="replacement", trial="renamed", expected=[member],
                      validity="valid", controls=[], no_controls="omit failed control")
        with self.assertRaisesRegex(AudioError, "Revise"):
            extend(record, bypass)
        revised = dict(bypass, supersedes=delete["id"], change_reason="new pilot",
                       controls=[dict(control, prerequisites=[], observation="pilot")])
        del revised["no_controls"]
        extend(record, report("pilot"), revised,
               assessment("delete", "marker", "supports", trial="replacement"))

    def test_controls_cannot_be_cyclic_or_the_same_target(self):
        base = extend(start(), report("marker"), report("lead"))
        mute, delete = trials()
        mute["controls"][0]["prerequisites"] = ["origin"]
        with self.assertRaisesRegex(AudioError, "cyclic"):
            extend(base, mute, delete)
        with self.assertRaisesRegex(AudioError, "own control"):
            extend(base, dict(report("marker"), id="alias"), *trials(lead="alias"))


def conclusion(*ids, depth="localization", **options):
    return dict(id="decision", kind="conclusion", assessments=list(ids), achieved_depth=depth,
                scope="B at marker", decision="check clock", alternatives="crop",
                open_questions="start", stop_reason="no pilot", **options)


class ReviewTests(unittest.TestCase):
    def test_revision_and_unreviewed_contradiction(self):
        original = assessment("mute", "initial", "supports")
        record = extend(start(), report("initial"), original, conclusion("mute-a"))
        new = extend(record, report("independent"))
        self.assertEqual(new.summary()["unassessed"], ["independent"])
        revised = dict(assessment("mute", "independent", "contradicts"), id="new",
                       supersedes="mute-a", change_reason="independent lead")
        reviewed = extend(new, revised)
        status = reviewed.summary()
        self.assertEqual(status["unassessed"], [])
        self.assertEqual(status["pending_review"], ["decision"])
        self.assertEqual(status["contrary"][0]["observation"], "independent")
        self.assertEqual(status["conclusion_revision"], 2)
        self.assertEqual(reviewed.to_dict()["revisions"][1]["entries"][1], original)
        final = extend(reviewed, dict(conclusion("new"), id="updated", supersedes="decision",
                                     change_reason="new reference"))
        self.assertEqual(final.summary()["pending_review"], [])
        with self.assertRaisesRegex(AudioError, "current predecessor"):
            extend(final, dict(revised, id="stale"))

    def test_missing_coverage_cannot_advance_depth(self):
        unresolved = extend(start(), gap("clock"), assessment("mute", "clock"))
        with self.assertRaisesRegex(AudioError, "unresolved"):
            extend(unresolved, conclusion("mute-a"))
        historical = extend(unresolved, conclusion("mute-a", depth="unresolved"))
        self.assertEqual(historical.summary()["conclusion"]["open_questions"], "start")


def measurement(name, operation="analyze", source="B", **selector):
    return dict(id=name, kind="measurement", operation=operation, result=name, source=source,
                select=selector or dict(source_index=2, metric="rms_fs"), conditions="native")


class FindingTests(unittest.TestCase):
    def setUp(self):
        from audio_investigation import RawPCM, analyze, open_audio, spectrum

        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.directory / "B.raw"
        self.path.write_bytes(b"\x00\x40\0\0\0\0" * 106080)
        self.raw = RawPCM(48000, 3, "s16le", "interleaved")
        self.sources = {"B": (self.path, self.raw)}
        with open_audio(self.path, raw=self.raw) as source:
            selection = source.select(105600, 106080, [2, 0])
            self.result = analyze(selection)
            self.power = spectrum(selection, band_hz=(1, 1501))

    def test_silence_and_spectral_support(self):
        record = extend(start(), measurement("levels"),
                        measurement("power", "spectrum", source_index=2, metric="band_power_fs2"),
                        results={"levels": self.result, "power": self.power.summary()}, sources=self.sources)
        rms, power = [x["finding"] for x in record.to_dict()["revisions"][-1]["entries"]]
        self.assertEqual((rms["value"], rms["unit"]), (0, "linear FS"))
        self.assertIsNone(rms["rms_dbfs"])
        self.assertEqual(rms["rms_dbfs_reason"], "zero_amplitude")
        self.assertEqual(rms["support"]["channels"], [2, 0])
        self.assertEqual((rms["support"]["start_frame"], rms["support"]["stop_frame"]), (105600, 106080))
        self.assertEqual((power["support"]["first_hz"], power["support"]["last_hz"]), (100, 1500))
        self.assertEqual((power["value"], power["unit"]), (0, "FS²"))
        summary = self.result.summary()
        summary["method"]["revision"] += 1
        with self.assertRaisesRegex(AudioError, "revision"):
            extend(start(), measurement("m"), results={"m": summary}, sources=self.sources)

    def test_cause_requires_the_actual_target(self):
        record = extend(start(), measurement("control"), assessment("mute", "control", "supports"),
                        sources=self.sources, results={"control": self.result})
        cause = dict(target="original", observation="control", prediction="mute-p", basis="direct")
        with self.assertRaisesRegex(AudioError, "target"):
            extend(record, conclusion("mute-a", depth="causal_verification", cause=cause), sources=self.sources)
        cause.update(target="B")
        extend(record, conclusion("mute-a", depth="causal_verification", cause=cause), sources=self.sources)

    def test_saved_selector_must_belong_to_the_recorded_channels(self):
        from audio_investigation._findings import _binding

        data = extend(start(), measurement("levels"), results={"levels": self.result},
                      sources=self.sources).to_dict()
        entry, = data["revisions"][-1]["entries"]
        entry["select"]["source_index"] = 1  # Valid recording channel outside [2, 0].
        entry["binding"] = _binding(entry, entry["finding"])
        path = self.directory / "record.json"
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(AudioError, "Unselected source_index"):
            InvestigationRecord.load(path)

    def test_relocation_needs_the_original_interpretation(self):
        from audio_investigation import RawPCM

        record = extend(start(), measurement("level"), sources=self.sources, results={"level": self.result})
        other = self.path.rename(self.directory / "relocated")
        link = assessment("mute", "level", "supports")
        with self.assertRaisesRegex(AudioError, "B.*level.*interpretation"):
            extend(record, link, sources={"B": (other, RawPCM(44100, 3, "s16le", "interleaved"))})
        extend(record, link, sources={"B": (other, self.raw)})

    def test_offline_snapshot_is_independent_and_no_clobber(self):
        from unittest.mock import patch

        request = measurement("levels")
        summary = self.result.summary()
        record = extend(start(), request, results={"levels": summary}, sources=self.sources)
        path = self.directory / "record.json"
        record.save(path)
        request["select"].clear()
        summary["input"].clear()
        record.to_dict()["revisions"].clear()
        self.path.unlink()
        with patch("audio_investigation._findings.open_audio", side_effect=AssertionError):
            history = InvestigationRecord.load(path)
            self.assertEqual(history.to_dict(), record.to_dict())
            self.assertEqual(history.summary()["source_checks"], {"checked": [], "outstanding": ["B"]})
            self.assertIn("Raw PCM", history.summary()["limitations"][0]["limitations"][0])
        destination = self.directory / "other.json"
        import os
        link = os.link
        def race(staged, output):
            destination.write_bytes(b"claimed")
            link(staged, output)
        with patch("audio_investigation._details.os.link", race), self.assertRaises(AudioError):
            record.save(destination)
        self.assertEqual(destination.read_bytes(), b"claimed")
        self.assertEqual(set(self.directory.iterdir()), {destination, path})

    def test_candidate_key_and_parent(self):
        import numpy as np
        import soundfile as sf
        from audio_investigation import detect_events, open_audio

        path = self.directory / "hits.wav"
        data = np.full(5000, .125)
        data[[1800, 3000]] = .75
        sf.write(path, data, 48000)
        with open_audio(path) as source:
            result = detect_events(source.select(90), limit=1).summary()
        scan = result["findings"]["scan_id"]
        request = measurement("hit", "events", scan_id=scan, key="0/impulse/1800/1801")
        def select():
            return extend(start(), request, results={"hit": result}, sources={"B": path})
        finding = select().to_dict()["revisions"][-1]["entries"][0]["finding"]
        self.assertEqual(finding["value"]["anchor_frame"], 1800)
        self.assertTrue(finding["value"]["evidence"])
        self.assertEqual(finding["support"]["start_frame"], 90)
        self.assertEqual(finding["omitted"], 1)
        result["settings"]["drop_db"] += 1
        with self.assertRaisesRegex(AudioError, "scan"):
            select()
        request["select"]["key"] = "0/impulse/3000/3001"
        with self.assertRaisesRegex(AudioError, "fuller"):
            select()


def comparison(name, result, basis="original", metric="residual_rms_fs", source=None, **options):
    return measurement(name, "compare", source or ["A", "B"], comparison_id=result["comparison_id"],
                       basis=basis, metric=metric, pair=[0, 0], **options)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        import soundfile as sf

        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.sources = {"A": self.root / "a.wav", "B": self.root / "b.wav"}
        for label, marker in (("A", 5000), ("B", 4520)):
            samples = np.full(9000, .125)
            samples[marker] = .75
            sf.write(self.sources[label], samples, 48000)

    def compare(self, *, starts=(0, 0), stop=9000, **options):
        from audio_investigation import compare, open_audio

        with open_audio(self.sources["A"]) as a, open_audio(self.sources["B"]) as b:
            return compare(a.select(starts[0], stop), b.select(starts[1], stop), **options).summary()

    def test_phase_follows_ordered_pair_and_grid(self):
        import numpy as np
        import soundfile as sf
        from audio_investigation import compare, open_audio

        k = np.arange(8 * 480 + 12)
        tone = .5 * np.sin(k * np.pi / 24 + k // 480)
        sf.write(self.sources["B"], np.column_stack((tone, np.roll(tone, 12))), 48000, subtype="DOUBLE")
        with open_audio(self.sources["B"]) as source:
            result = compare(source.select(), source.select(), pairs=[(0, 1)], lag_frames=12,
                             phase_coherence=True, band_hz=(999, 1001), window_ms=10).summary()
        selector = dict(comparison_id=result["comparison_id"], pair=[0, 1], basis="original",
                        metric="phase", bin=10, rate_hz=48000, fft_frames=480, frequency_hz=1000)

        def capture(**changes):
            entry = measurement("p", "compare", ["B", "B"], **dict(selector, **changes))
            record = extend(start(), entry, results={"p": result}, sources=self.sources)
            return record.to_dict()["revisions"][-1]["entries"][0]["finding"]

        original = capture()
        self.assertAlmostEqual(original["value"], -90, delta=.2)
        self.assertEqual(original["phase_coherence"]["bin"]["frequency_hz_ratio"], [1000, 1])
        aligned = capture(basis="aligned")
        self.assertAlmostEqual(aligned["value"], 0)
        window = aligned["phase_coherence"]["bin"]["maximum_departure"]["window"]
        self.assertEqual(window["a"]["frames"], [0, 480])
        self.assertEqual(window["b"]["frames"], [12, 492])
        for change, reason in ((dict(pair=[1, 0]), "source_indices"), (dict(fft_frames=481), "grid"),
                               (dict(frequency_hz=999.999), "frequency"), (dict(basis="corrected"), "Unrequested")):
            with self.assertRaisesRegex(AudioError, reason):
                capture(**change)
        self.sources["B"] = self.sources["A"]
        with self.assertRaisesRegex(AudioError, "Source B"):
            capture()

    def test_alignment_selects_actual_support_or_declared_gap(self):
        aligned = self.compare(starts=(40, 20), lag_frames=-460)
        unknown = self.compare(stop=4000, timing="align", max_lag_frames=8)
        estimate = self.compare(stop=4000, timing="estimate", max_lag_frames=8)
        record = extend(start(), comparison("shift", aligned, "aligned"),
                        comparison("fit", unknown, "aligned"), comparison("lag", aligned, metric="timing"),
                        results={"shift": aligned, "fit": unknown, "lag": aligned}, sources=self.sources)
        shifted, gap, lag = [e["finding"] for e in record.to_dict()["revisions"][-1]["entries"]]
        self.assertEqual(lag["value"], -460)
        self.assertEqual(shifted["value"], 0)
        self.assertEqual(shifted["support"]["a"]["paired_frames"], [500, 9000])
        self.assertEqual(shifted["support"]["b"]["paired_frames"], [20, 8520])
        self.assertEqual(gap["gap"], unknown["timing"]["reasons"][0])
        self.assertNotIn("value", gap)
        with self.assertRaisesRegex(AudioError, "Unrequested"):
            extend(start(), comparison("fit", estimate, "aligned"), results={"fit": estimate}, sources=self.sources)
        aligned["views"]["aligned"]["support"]["a"]["paired_frames"][0] += 1
        with self.assertRaisesRegex(AudioError, "aligned support"):
            extend(start(), comparison("shift", aligned, "aligned"), results={"shift": aligned}, sources=self.sources)

    def test_residual_requires_consistent_channels_coordinates_and_availability(self):
        result = self.compare()
        def capture():
            return extend(start(), comparison("marker", result), results={"marker": result}, sources=self.sources)

        view = result["views"]["original"]
        pair, = view["pairs"]
        pair["a"]["source_index"] = 1
        with self.assertRaisesRegex(AudioError, "residual channels"):
            capture()
        pair["a"]["source_index"] = 0
        pair["residual"]["extremum"]["b_frames"] = [9000, 9001]
        with self.assertRaisesRegex(AudioError, "extremum"):
            capture()
        view.update(pairs=None, pairs_reason="rate_mismatch")
        with self.assertRaisesRegex(AudioError, "original pairs"):
            capture()

    def test_short_corrected_view_and_exact_timing_share_the_fitted_map(self):
        import numpy as np
        import soundfile as sf

        pilot = np.random.default_rng(42).uniform(-.5, .5, 9000)
        for path in self.sources.values():
            sf.write(path, pilot, 48000)
        result = self.compare(stop=64, timing="align", timing_model="fractional", max_lag_frames=8,
                              reference=((0, 0, 9000), (0, 0, 9000)))
        def cite(basis, metric):
            return extend(start(), comparison("fit", result, basis, metric),
                          results={"fit": result}, sources=self.sources)

        gap = cite("corrected", "residual_rms_fs").to_dict()["revisions"][-1]["entries"][0]["finding"]
        self.assertEqual(gap["gap"], "insufficient_filter_support")
        result["views"]["corrected"]["support"]["pair_count"] = 1
        with self.assertRaisesRegex(AudioError, "corrected support"):
            cite("corrected", "residual_rms_fs")
        result["timing"]["estimated_model"]["offset_frames_ratio"] = [1, 2]
        with self.assertRaisesRegex(AudioError, "timing map"):
            cite("original", "timing")

    def test_repeated_residual_cannot_change_its_logarithmic_level(self):
        small, larger = [self.compare(events=True, limit=n) for n in (10, 20)]
        record = extend(start(), comparison("first", small), results={"first": small}, sources=self.sources)
        larger["views"]["original"]["pairs"][0]["residual"]["rms_dbfs"] = -80
        with self.assertRaisesRegex(AudioError, "Conflicting"):
            extend(record, comparison("again", larger), results={"again": larger}, sources=self.sources)

    def test_failed_lead_survives_another_preview_and_originating_side(self):
        first, second = [self.compare(events=True, limit=limit, event_tolerance_ms=11) for limit in (10, 20)]
        self.assertNotEqual(first["comparison_id"], second["comparison_id"])
        def request(name, result, side, other):
            event = result["events"]["bases"]["original"]["pairs"][0]["examples"][0]
            return comparison(name, result, metric="event", side=side,
                              scan_id=event[side]["scan_id"], key=event[side]["key"],
                              other_scan_id=event[other]["scan_id"], other_key=event[other]["key"])
        a = request("first", first, "a", "b")
        b = request("second", second, "b", "a")
        uses = [dict(t, roles=["reference", "affected"], inputs=["reference", "affected"])
                for t in trials("first")]
        record = extend(start(), a, report("lead"), *uses,
                        assessment("mute", "first", trial="use-mute-p"),
                        results={"first": first}, sources=self.sources)
        path = self.root / "reopen.json"
        record.save(path)
        record = InvestigationRecord.load(path)
        def reuse(*entries):
            return extend(record, b, *entries, results={"second": second}, sources=self.sources)
        with self.assertRaisesRegex(AudioError, "trial"):
            reuse(assessment("delete", "second", "supports"))
        kept = reuse(assessment("delete", "second", trial="use-delete-p"))
        selected = [r["entries"][0]["finding"] for r in kept.to_dict()["revisions"][1:]]
        self.assertEqual([x["value"] for x in selected], [[-1, 100]] * 2)
        self.assertEqual([x["comparison_id"] for x in selected],
                         [first["comparison_id"], second["comparison_id"]])
        b["select"]["comparison_id"] = first["comparison_id"]
        with self.assertRaisesRegex(AudioError, "comparison ID"):
            reuse()
        b["select"]["comparison_id"] = second["comparison_id"]
        second["events"]["bases"]["original"]["pairs"][0]["examples"][0]["difference_seconds_ratio"] = [0, 1]
        with self.assertRaisesRegex(AudioError, "Conflicting"):
            reuse()

    def test_equal_rate_resample_flag_cannot_supply_a_control(self):
        first = self.compare(lag_frames=-480)
        again = self.compare(lag_frames=-480, resample=True)
        uses = trials()
        pair = ["reference", "affected"]
        for row in uses:
            row.update(roles=pair, inputs=pair, validity="valid")
            row["controls"][0].update(inputs=pair, outcome="passed", reason="same clock")
        with self.assertRaisesRegex(AudioError, "own control"):
            extend(start(), comparison("marker", first, "aligned"), comparison("lead", again, "aligned"),
                   *uses, results=dict(marker=first, lead=again), sources=self.sources)

    def test_trial_roles_and_through_control_reuse(self):
        from audio_investigation import analyze, open_audio

        marker = self.compare(starts=(4000, 4000))
        lead = self.compare(stop=4000)
        third = self.root / "other.wav"
        third.write_bytes(self.sources["B"].read_bytes()[:-2] + b"\0\0")
        with open_audio(third) as other, open_audio(self.sources["A"]) as a:
            from audio_investigation import compare
            wrong_lead = compare(a.select(0, 4000), other.select(0, 4000)).summary()
            baseline = analyze(other.select())
            independent = analyze(a.select())
        files = {**self.sources, "C": third}
        results = dict(marker=marker, lead=lead, wrong=wrong_lead, baseline=baseline, count=independent)
        base = extend(start(), comparison("marker", marker), comparison("lead", lead),
                      comparison("wrong", wrong_lead, source=["A", "C"]),
                      measurement("baseline", source="C", source_index=0, metric="rms_fs"),
                      measurement("count", source="A", source_index=0, metric="zero_count"),
                      sources=files, results=results)
        uses = trials()
        for row in uses:
            pair = ["reference", "affected"]
            row.update(roles=pair + ["baseline"], inputs=pair, validity="valid")
            origin = row["controls"][0]
            origin.update(inputs=pair, outcome="passed", reason="same clock")
            row["controls"].append(dict(origin, id="independent", observation="baseline",
                                         inputs=["baseline"], prerequisites=["origin"]))
        origin["observation"] = "wrong"
        with self.assertRaisesRegex(AudioError, "role affected"):
            extend(base, *uses, sources=files)
        origin["observation"] = "lead"
        record = extend(base, *uses, assessment("mute", "marker", "supports", trial="use-mute-p"),
                        sources=files)
        data = record.to_dict()
        data["revisions"][-1]["entries"][0]["assignments"]["affected"]["label"] = "C"
        path = self.root / "damaged.json"
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(AudioError, "assignments"):
            InvestigationRecord.load(path)
        with self.assertRaisesRegex(AudioError, "C.*baseline"):
            extend(record, conclusion("mute-a"), sources=self.sources)
        self.sources["B"].write_bytes(third.read_bytes())
        with self.assertRaisesRegex(AudioError, "^Source B.*marker"):
            extend(record, conclusion("mute-a"), sources=files)
        extend(record, assessment("delete", "count"), sources={"A": files["A"]})
        extend(record, report("note"))

    def test_prepared_history_never_authorizes_new_claims(self):
        import hashlib
        from audio_investigation import analyze, open_audio

        def member(label):
            data = self.sources[label].read_bytes()
            return dict(source=label, sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data),
                        channels=[0], encoding="s16", rate_hz=48000, frame_count=9000)
        link = dict(manifest_version=1, generator_revision=1, manifest_fingerprint="a"*64,
                    recipe_fingerprint="b"*64, plan_fingerprint="c"*64, control=member("A"),
                    variant=member("B"), variant_id="test", validated=True,
                    edit=dict(operation="mute", channels=[0], frames=[0, 480]),
                    maps=[dict(kind="changed", control=[0, 480], output=[0, 480])])
        with open_audio(self.sources["B"]) as b:
            results = {"marker": analyze(b.select(4000)), "lead": analyze(b.select(0, 4000))}
            link["variant"]["encoding"] = link["control"]["encoding"] = b.metadata.encoding
        observations = [measurement(k, source_index=0, metric="rms_fs") for k in results]
        uses = trials()
        for row in uses:
            row.update(roles=["affected"], inputs=["affected"], validity="valid")
            row["controls"][0].update(inputs=["affected"], outcome="passed", reason="common lead")
        recorded = extend(start(), *observations, *uses, results=results, sources=self.sources)
        history = recorded.to_dict()
        # A legacy document could retain a link without checking a manifest.
        history["revisions"][-1]["entries"][-2]["preparation"] = link
        history["revisions"][-1]["entries"][-1]["controls"][0]["preparation"] = link
        uses[0]["preparation"] = link
        with self.assertRaisesRegex(AudioError, "Preparation validation"):
            extend(start(), *observations, *uses, results=results, sources=self.sources)
        history["revisions"][-1]["entries"].append(
            assessment("delete", "marker", "supports", trial="use-delete-p"))
        path = self.root / "prior"
        path.write_text(json.dumps(history))
        reopened = InvestigationRecord.load(path)
        reopened.save(self.root / "copy")
        self.assertEqual(InvestigationRecord.load(self.root / "copy").to_dict(), history)
        control = measurement("control", source="A", source_index=0, metric="rms_fs")
        with self.assertRaisesRegex(AudioError, "prepared source A"):
            extend(reopened, control, results={"control": results["marker"]},
                   sources={"A": self.sources["B"]})
        with open_audio(self.sources["A"]) as a:
            actual = analyze(a.select())
        extend(reopened, control, results={"control": actual}, sources={"A": self.sources["A"]})
        for claim in [assessment("mute", "marker", "supports", trial="use-mute-p"),
                      conclusion("delete-a")]:
            with self.assertRaisesRegex(AudioError, "Preparation validation"):
                extend(reopened, claim, sources=self.sources)
        extend(reopened, measurement("count", source_index=0, metric="zero_count"),
               results={"count": results["marker"]}, sources=self.sources)
