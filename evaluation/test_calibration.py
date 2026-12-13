"""Small scoring oracles. The development recordings are run separately."""

import unittest

from .measure import tolerances
from .score import compatible, match, outcomes, recall, review_load
from .support import exclusion, ranges


def mark(family, start, stop, **values):
    return dict(channel=2, family=family, start=start, stop=stop, anchor=start, **values)


def hit(family, start, stop, channel=2, **evidence):
    return dict(key=f"{channel}/{family}/{start}/{stop}", category=family, source_index=channel,
                start_frame=start, stop_frame=stop, anchor_frame=start, evidence=evidence)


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
        ] + [dict(channel=3, start=0, stop=30001, label="intentional")])
        clean = [hit("impulse", 100, 101, channel=i) for i in [0, 2, 3, 4]]
        clean.append(hit("impulse", 30001, 30002, channel=2))
        load = review_load(events, summary, dict(clean=clean, marked=[]), [], ["impulse"])
        impulse = load["impulse"]
        self.assertEqual(impulse["clean_channel_minutes"], 1)
        self.assertEqual(impulse["full"]["alarms_per_channel_minute"], 2)
        self.assertEqual(impulse["full"]["clean"]["by_kind"],
                         dict(false_alarm=2, intentional=1, unlabeled=2))
        events["control_regions"] = []
        load = review_load(events, summary, dict(clean=clean, marked=[]), [], ["impulse"])
        self.assertIsNone(load["impulse"]["full"]["alarms_per_channel_minute"])
        self.assertEqual(load["impulse"]["full"]["rate_reason"], "no_eligible_clean_exposure")
