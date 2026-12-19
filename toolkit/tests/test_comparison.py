import hashlib
import json
import math
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import (
    AudioError, RawPCM, compare, detect_events, map_position, open_audio, paired_output, render_comparison,
)


class RecordingComparison(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.a = Path(directory.name) / "a.wav"
        self.b = self.a.with_name("b.pcm")

    def test_reordered_crops_bind_source_indices_and_raw_interpretation(self):
        words = np.array([
            [32767, 0, 32767, 0],
            [0, 0, 16384, -32768],
            [8192, 0, -16384, 0],
        ], dtype="<i2")
        sf.write(self.a, words, 48000, subtype="PCM_16")
        self.b.write_bytes(np.array([
            [32767, 32767], [32767, 32767], [-8192, 0], [8192, 8192], [32767, 32767],
        ], dtype=">i2").tobytes())
        raw = RawPCM(48000, 2, "s16be", "interleaved")
        digests = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.a, self.b)]
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            a = left.select(1, 3, [2, 0, 3])
            b = right.select(2, 4, [1, 0])
            result = compare(a, b, pairs=[(2, 0), (0, 1)])
            reordered = compare(a, b, pairs=[(0, 1), (2, 0)])

        snapshot = result.summary()
        snapshot["inputs"]["b"]["input"]["source"]["raw"].clear()
        snapshot["views"]["original"]["pairs"].clear()
        summary = result.summary()
        self.assertEqual(json.loads(json.dumps(summary, allow_nan=False)), summary)
        self.assertNotEqual(summary["comparison_id"], reordered.summary()["comparison_id"])
        self.assertEqual(set(self.a.parent.iterdir()), {self.a, self.b})
        self.assertEqual([hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.a, self.b)], digests)
        inputs = summary["inputs"]
        self.assertEqual([inputs[s]["input"]["source"]["sha256"] for s in ("a", "b")], digests)
        self.assertEqual(inputs["b"]["input"]["source"]["raw"]["format"], "s16be")
        self.assertEqual(inputs["a"]["input"]["selection"]["channels"], [2, 0, 3])
        self.assertEqual(inputs["b"]["input"]["selection"]["channels"], [1, 0])
        settings = summary["settings"]
        self.assertEqual([p["source_indices"] for p in settings["pairs"]], [[2, 0], [0, 1]])
        self.assertEqual(settings["unpaired_channels"], {"a": [3], "b": []})
        original = summary["views"]["original"]
        unmapped = original["full"]["a"]["channels"][2]
        self.assertEqual((unmapped["source_index"], unmapped["peak_fs"]), (3, 1))
        inverted, identical = original["pairs"]
        self.assertEqual(inverted["source_indices"], [2, 0])
        self.assertAlmostEqual(inverted["correlation"], -1)
        self.assertAlmostEqual(inverted["rms_difference_db"], 20 * math.log10(2))
        self.assertEqual(inverted["residual"]["extremum"], {
            "signed_fs": 0.75, "a_frames": [1, 2], "b_frames": [2, 3],
        })
        self.assertEqual(identical["residual"]["rms_fs"], 0)
        self.assertIsNone(identical["residual"]["peak_dbfs"])
        self.assertIsNone(identical["residual"]["extremum"])

    def test_tail_affects_only_full_levels_and_dc_survives_correlation(self):
        # Different stored widths force different decoder block limits.
        a = np.tile([0.25, -0.25], 24000)
        b = np.zeros((60000, 2), dtype=">i2")
        b[:48000, 1] = (a + 0.125) * 32768
        b[-1, 1] = -32768
        sf.write(self.a, a, 48000, subtype="DOUBLE")
        self.b.write_bytes(b.tobytes())
        raw = RawPCM(48000, 2, "s16be", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            original = compare(left.select(), right.select(channels=[1])).summary()["views"]["original"]
            control = compare(left.select(), right.select(0, 48000, [1])).summary()["views"]["original"]
        self.assertEqual(original["pairs"], control["pairs"])
        self.assertEqual(original["support"]["b"]["unmatched_suffix_frames"], [48000, 60000])
        self.assertEqual(original["support"]["b"]["paired_frames"], [0, 48000])
        full = original["full"]["b"]["channels"][0]
        self.assertEqual(full["limits"]["native_endpoints"]["lower_count"], 1)
        self.assertEqual((full["sample_count"], full["peak_fs"], full["zero_count"]), (60000, 1, 11999))
        self.assertEqual(full["dc_fs"], (48000 * 0.125 - 1) / 60000)
        pair, = original["pairs"]
        self.assertEqual(pair["pair_count"], 48000)
        self.assertAlmostEqual(pair["correlation"], 1)
        self.assertEqual(pair["residual"]["rms_fs"], 0.125)
        self.assertEqual(pair["residual"]["extremum"]["signed_fs"], -0.125)

    def test_supplied_delay_trims_both_ends_and_stops_at_last_real_pair(self):
        samples = np.zeros(97000)
        samples[48000], samples[96899], samples[96900] = 0.25, 0.125, 0.75
        sf.write(self.a, samples, 48000)
        with open_audio(self.a) as source:
            a, b = source.select(48000, 49000), source.select(96000, 96900)
            forward = compare(a, b, lag_frames=120).summary()
            reverse = compare(b, a, lag_frames=-120).summary()
            last = compare(a, b, lag_frames=899).summary()["views"]["aligned"]
            empty = compare(a, b, lag_frames=900).summary()["views"]
            with self.assertRaisesRegex(AudioError, "lag_frames"):
                compare(a, b, lag_frames=True)

        self.assertEqual(forward["settings"]["timing"], "supplied")
        support = forward["views"]["aligned"]["support"]
        self.assertEqual(support["lag_seconds"], 0.0025)
        self.assertEqual(support["b_minus_a_file_seconds_ratio"], [401, 400])
        self.assertEqual(support["a"]["unmatched_suffix_frames"], [48780, 49000])
        self.assertEqual(support["b"]["unmatched_prefix_frames"], [96000, 96120])
        swapped = reverse["views"]["aligned"]
        self.assertEqual(swapped["support"]["b_minus_a_file_seconds"], -1.0025)
        self.assertEqual(swapped["support"]["a"], support["b"])
        self.assertEqual(swapped["support"]["b"], support["a"])
        self.assertEqual(swapped["pairs"][0]["pair_count"], 780)
        self.assertEqual(swapped["pairs"][0]["residual"]["extremum"]["signed_fs"], -0.25)
        self.assertEqual(last["pairs"][0]["pair_count"], 1)
        self.assertEqual(last["pairs"][0]["correlation_reason"], "too_short")
        self.assertEqual(last["pairs"][0]["residual"]["rms_fs"], 0.125)
        self.assertIsNone(empty["aligned"]["pairs"])
        self.assertEqual(empty["aligned"]["pairs_reason"], "no_overlap")
        self.assertEqual(empty["aligned"]["support"]["a"]["unpaired_frames"], [48000, 49000])
        self.assertEqual(empty["aligned"]["support"]["b"]["unpaired_frames"], [96000, 96900])
        self.assertEqual(empty["original"]["pairs"][0]["pair_count"], 900)

    def test_shifted_residual_locates_first_peak_across_reads(self):
        rng = np.random.default_rng(42)
        signal = rng.integers(-4096, 4096, size=48000, dtype=np.int16)
        left = np.full((96001, 6), 30000, dtype=np.int16)
        right = np.full((144121, 3), -30000, dtype="<i2")
        left[48000:96000, [2, 0, 3]] = signal[:, None]
        right[96120:144120] = signal[:, None]
        # Channel 1 stays clean. Channel 2 has a later equal, opposite peak.
        right[108120, [0, 2]] += 8192
        right[140000, 2] -= 8192
        sf.write(self.a, left, 48000, subtype="PCM_16")
        self.b.write_bytes(right.tobytes())
        raw = RawPCM(48000, 3, "s16le", "interleaved")
        with open_audio(self.a) as x, open_audio(self.b, raw=raw) as y:
            a = x.select(48000, 96000, [2, 0, 3, 5])
            b = y.select(96000, 144120, [1, 0, 2])
            pairs = [(2, 0), (0, 1), (3, 2)]
            baseline = compare(a, b, pairs=pairs).summary()["views"]["original"]
            views = compare(a, b, pairs=pairs, lag_frames=120).summary()["views"]

        self.assertEqual(views["original"], baseline)
        changed, clean, tied = views["aligned"]["pairs"]
        self.assertEqual(clean["residual"]["rms_fs"], 0)
        self.assertIsNone(clean["residual"]["extremum"])
        for pair, peaks in ((changed, 1), (tied, 2)):
            self.assertEqual(pair["pair_count"], 48000)
            residual = pair["residual"]
            self.assertEqual(residual["extremum"], {
                "signed_fs": -0.25, "a_frames": [60000, 60001], "b_frames": [108120, 108121],
            })
            self.assertAlmostEqual(residual["peak_dbfs"], 20 * math.log10(0.25))
            self.assertAlmostEqual(residual["rms_fs"], 0.25 * math.sqrt(peaks / 48000), delta=1e-12)

    def test_search_retains_inversion_and_only_align_applies_the_delay(self):
        rng = np.random.default_rng(832)
        words = rng.integers(-8192, 8192, size=2400, dtype=np.int16)
        sf.write(self.a, words * 2, 48000, subtype="PCM_16")
        # A loud unmatched prefix must not enter the winning score.
        self.b.write_bytes(np.r_[np.full(37, 30000), -words].astype("<i2").tobytes())
        raw = RawPCM(48000, 1, "s16le", "interleaved")
        with open_audio(self.a) as x, open_audio(self.b, raw=raw) as y:
            a, b = x.select(), y.select()
            baseline = compare(a, b).summary()["views"]
            estimate = compare(a, b, timing="estimate", max_lag_frames=100).summary()
            with patch("audio_investigation._comparison_grid.block_frames", return_value=512):
                forward = compare(a, b, timing="align", max_lag_frames=100).summary()
            reverse = compare(b, a, timing="align", max_lag_frames=100).summary()
            zero = compare(a, y.select(37), timing="align", max_lag_frames=100).summary()

        self.assertEqual(estimate["views"], baseline)
        self.assertEqual(estimate["timing"]["estimated_lag_frames"], 37)
        self.assertIsNone(estimate["timing"]["applied_lag_frames"])
        self.assertTrue(estimate["timing"]["reference"]["a"]["reuses_target_samples"])
        self.assertEqual(forward["views"]["original"], baseline["original"])
        for result, lag, sign in ((forward, 37, 1), (reverse, -37, -1), (zero, 0, 1)):
            timing = result["timing"]
            self.assertEqual(timing["status"], "supported")
            self.assertEqual(timing["applied_lag_frames"], lag)
            self.assertAlmostEqual(timing["best"]["correlation"], -1, delta=1e-10)
            self.assertEqual(timing["best"]["pair_count"], len(words))
            pair, = result["views"]["aligned"]["pairs"]
            self.assertEqual(pair["polarity"], "opposite")
            self.assertAlmostEqual(pair["correlation"], -1, delta=1e-10)
            self.assertAlmostEqual(pair["rms_difference_db"], sign * 6.0206, delta=0.001)
            expected = 3 * math.sqrt(np.mean((words / 32768.) ** 2))
            self.assertAlmostEqual(pair["residual"]["rms_fs"], expected, delta=1e-12)

    def test_alignment_withheld_for_competing_or_unsupported_peaks(self):
        def withheld(a, b, limit, status, reason):
            sf.write(self.a, a, 48000, subtype="DOUBLE")
            self.b.write_bytes(b.astype("<f8").tobytes())
            raw = RawPCM(48000, 1, "f64le", "interleaved")
            with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
                summary = compare(left.select(), right.select(), timing="align",
                                  max_lag_frames=limit, match_gain=(0, 0, 0, 50)).summary()
            timing = summary["timing"]
            self.assertEqual(timing["status"], status)
            self.assertIn(reason, timing["reasons"])
            self.assertIsNone(timing["estimated_lag_frames"])
            self.assertIsNone(timing["applied_lag_frames"])
            self.assertIsNone(summary["views"]["aligned"])
            self.assertIsNone(summary["views"]["gain_matched"])
            self.assertEqual(summary["views"]["original"]["support"]["lag_frames"], 0)
            return timing

        rng = np.random.default_rng(77)
        x = rng.uniform(-0.25, 0.25, 1200)
        period = np.tile(rng.uniform(-0.25, 0.25, 16), 75)
        periodic = withheld(period, period, 100, "ambiguous", "tied_peak")
        self.assertGreater(periodic["omitted_peaks"], 0)
        self.assertEqual(periodic["alternatives"][0]["separation_frames"] % 16, 0)

        # The second placement is inverted and slightly weaker, so checking
        # only exact ties or only positive correlations would accept the first.
        burst = np.zeros(240)
        burst[80:160] = x[:80]
        repeated = np.r_[burst, np.zeros(60), -burst + 0.2 * np.roll(burst, -80)]
        competition = withheld(burst, repeated, 320, "ambiguous", "competing_peaks")
        self.assertEqual(competition["best"]["lag_frames"], 0)
        runner_up = competition["alternatives"][0]
        self.assertEqual(runner_up["lag_frames"], 300)
        self.assertLess(runner_up["correlation"], -0.95)
        self.assertGreater(competition["margin"], 0)

        smooth = np.exp(-((np.arange(1200) - 600) / 30) ** 2)
        broad = withheld(smooth, smooth, 12, "ambiguous", "broad_peak")
        self.assertGreater(broad["near_peak_width_frames"], 3)
        boundary = withheld(x, np.r_[np.zeros(10), x], 10, "unreliable", "search_boundary")
        self.assertEqual(boundary["best"]["lag_frames"], 10)
        edge = withheld(x[:300], x[150:450], 160, "unreliable", "missing_neighbor")
        self.assertEqual(edge["best"]["pair_count"], 150)
        self.assertNotIn("search_boundary", edge["reasons"])

        withheld(x, np.full_like(x, 0.125), 10, "impossible", "zero_variance")
        withheld(x[:63], x, 10, "impossible", "insufficient_overlap")
        withheld(x, rng.uniform(-0.25, 0.25, len(x)), 50, "unreliable", "weak_correlation")
        withheld(burst, burst, 10, "unreliable", "insufficient_agreement")

    def test_nearly_periodic_peaks_keep_signed_order_on_each_overlap(self):
        # A four-frame cycle inverted at +7 gives peaks of alternating sign
        # at every odd lag. Small variations distinguish the placements.
        a = np.tile([8192, 8192, -8192, -8192], 192)
        a += np.random.default_rng(42).integers(-4, 5, len(a))
        b = -np.roll(a, 7)
        # Make A subnormal so scaling it requires more than a finite multiplier.
        samples = np.column_stack((a * 2.0**-1040, b * 2.0**-15))
        sf.write(self.a, samples, 48000, subtype="DOUBLE")
        with open_audio(self.a) as source, patch(
            "audio_investigation._comparison_grid.block_frames", return_value=113
        ):
            result = compare(source.select(channels=[0]), source.select(channels=[1]),
                             timing="align", max_lag_frames=95)

        timing = result.summary()["timing"]
        intervals = [(0, 768), (0, 256), (256, 512), (512, 768)]
        for region, (first, stop) in zip([timing, *timing["regions"]], intervals, strict=True):
            # Use the well-scaled originals and each placement's actual pairs.
            scores = {}
            for lag in range(-95, 96, 2):
                lo, hi = max(first, -lag), min(stop, len(b) - lag)
                scores[lag] = np.corrcoef(a[lo:hi], b[lo + lag:hi + lag])[0, 1]
            ranked = sorted(scores, key=lambda lag: -abs(scores[lag]))
            peaks = [region["best"], *region["alternatives"]]
            self.assertEqual(region["status"], "ambiguous")
            self.assertNotIn("tied_peak", region["reasons"])
            self.assertEqual([p["lag_frames"] for p in peaks], ranked[:5])
            self.assertEqual(region["omitted_peaks"], len(ranked) - len(peaks))
            for peak in peaks:
                self.assertAlmostEqual(peak["correlation"], scores[peak["lag_frames"]], delta=1e-12)

    def test_quieter_conflicting_third_vetoes_a_strong_global_peak(self):
        x = np.random.default_rng(82).uniform(-0.25, 0.25, 3000)
        x[2000:] *= 0.2
        y = np.r_[np.roll(x[:2000], 5), np.roll(x[2000:], -11)]
        sf.write(self.a, np.column_stack((x, y)), 48000, subtype="DOUBLE")
        with open_audio(self.a) as source:
            result = compare(source.select(channels=[0]), source.select(channels=[1]),
                             timing="align", max_lag_frames=32).summary()
        timing = result["timing"]
        self.assertGreater(timing["best"]["correlation"], 0.95)
        self.assertEqual([r["best"]["lag_frames"] for r in timing["regions"]], [5, 5, -11])
        self.assertEqual(timing["local_spread_frames"], 16)
        self.assertEqual(timing["status"], "unreliable")
        self.assertIn("conflicting_regions", timing["reasons"])
        self.assertIsNone(result["views"]["aligned"])

    def test_lead_in_uses_target_origins_and_leaves_a_later_move_intact(self):
        rng = np.random.default_rng(38)
        a = np.zeros((96000, 4), dtype="<i2")
        b = np.zeros((144120, 4), dtype="<i2")
        # A reference row 0 matches B reference row 40, or target rows -24000/-23880.
        a[24000:47880, 1] = b[72120:96000, 1] = rng.integers(-8192, 8192, 23880)
        a[48000:, 0] = b[96120:, 2] = rng.integers(-8192, 8192, 48000)
        a[60000, 2] = 8192
        b[108144, 0] = 16384
        a[48000:, 3], b[96120:, 3] = rng.integers(-8192, 8192, (2, 48000))
        sf.write(self.a, a, 48000, subtype="PCM_16")
        self.b.write_bytes(b.tobytes())
        raw = RawPCM(48000, 4, "s16le", "interleaved")
        paths = self.a.with_name("left.wav"), self.a.with_name("right.wav")
        with paired_output(*paths) as out, open_audio(self.a) as x, open_audio(self.b, raw=raw) as y:
            left = x.select(48000, 96000, [2, 3, 0])
            right = y.select(96000, 144120, [0, 2, 3])
            options = dict(pairs=[(2, 0), (0, 2), (3, 3)], timing="align", max_lag_frames=480)
            result = compare(left, right, reference=((1, 24000, 48000), (1, 72080, 96000)),
                             events=True, **options)
            copies = render_comparison(
                left, right, result, basis="aligned", view_pair=(2, 0),
                excerpt_frames=(57600, 62400), outputs=out,
            )
            # A different explicit reference is silent, despite a perfect target pair.
            failed = compare(left, right, reference=((1, 0, 24000), (1, 48000, 72000)),
                             **options).summary()
        summary = result.summary()
        for side, path, frame, peak in (("a", paths[0], 60000, 1200), ("b", paths[1], 108120, 1212)):
            render = copies.summary()["renders"][side]
            self.assertEqual(map_position(render, 1200)["source_frame"], frame)
            samples, rate = sf.read(path)
            self.assertEqual((rate, samples.shape, samples.argmax()), (24000, (2400,), peak))
        timing = summary["timing"]
        self.assertEqual(timing["applied_lag_frames"], 120)
        self.assertEqual(timing["support"]["a"]["paired_frames"], [24000, 47880])
        self.assertEqual(timing["support"]["b"]["paired_frames"], [72120, 96000])
        self.assertEqual(timing["reference"]["a"]["target_overlap_frames"], [])
        self.assertTrue(all(t["channel_changed"] and t["interval_changed"] for t in timing["targets"]))
        moved, clean, unrelated = summary["views"]["aligned"]["pairs"]
        self.assertEqual(moved["residual"]["extremum"], {
            "signed_fs": -0.5, "a_frames": [60024, 60025], "b_frames": [108144, 108145],
        })
        events = summary["events"]["bases"]
        before = events["original"]["pairs"][0]["by_category"]["impulse"]
        self.assertEqual(before, {"a": {"unmatched": 1}, "b": {"unmatched": 1}})
        after = events["aligned"]["pairs"][0]
        match, = [e for e in after["examples"] if e["category"] == "impulse"]
        self.assertEqual((match["a"]["key"], match["b"]["key"]),
                         ("2/impulse/60000/60001", "0/impulse/108144/108145"))
        self.assertEqual((match["a"]["anchor_frame"], match["b"]["anchor_frame"]), (60000, 108144))
        self.assertEqual(match["difference_seconds_ratio"], [1, 2000])  # +24 frames
        self.assertEqual(clean["residual"]["rms_fs"], 0)
        self.assertEqual(unrelated["similarity"], "weak")
        self.assertIsNone(unrelated["polarity"])
        self.assertGreater(unrelated["residual"]["rms_fs"], 0)
        self.assertEqual(failed["views"]["original"], summary["views"]["original"])
        self.assertEqual(failed["timing"]["status"], "impossible")
        self.assertEqual(failed["views"]["aligned_reason"], "zero_variance")

    def test_invalid_timing_requests_fail_before_silence_can_hide_them(self):
        sf.write(self.a, np.zeros((300, 2)), 48000)
        with open_audio(self.a) as source:
            solo = source.select(channels=[0])
            stereo = source.select()
            for options, name in (
                (dict(timing="align", lag_frames=0, max_lag_frames=2), "lag_frames"),
                (dict(max_lag_frames=3), "max_lag_frames"),
                (dict(timing="estimate", max_lag_frames=True), "max_lag_frames"),
                (dict(timing="align", max_lag_frames=3, reference=((0, 0, 30), (1, 0, 301))),
                 "B reference"),
            ):
                with self.subTest(options=options), self.assertRaisesRegex(AudioError, name) as error:
                    compare(solo, solo, **options)
                self.assertEqual(error.exception.code, "invalid_analysis")
            with self.assertRaisesRegex(AudioError, "reference"):
                compare(stereo, stereo, pairs=[(0, 1), (1, 0)], timing="align", max_lag_frames=10)

    def test_one_gain_on_the_shifted_pair_preserves_a_later_deficit_and_balance(self):
        x = np.random.default_rng(92).integers(-2048, 2048, 1200, dtype=np.int16)
        a = np.zeros((1300, 2), dtype="<i2")
        b = np.zeros((1417, 2), dtype="<i2")
        a[100:, 1], a[100:, 0] = 4 * x, 3 * x
        b[217:, 0], b[217:, 1] = -2 * x, x
        b[817:, 0] = -x[600:]
        sf.write(self.a, a, 48000, subtype="PCM_16")
        self.b.write_bytes(b.tobytes())
        raw = RawPCM(48000, 2, "s16le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            targets = left.select(100), right.select(200, channels=[1, 0])
            options = dict(pairs=[(0, 1), (1, 0)], timing="align", max_lag_frames=32,
                           reference=((0, 100, 1300), (1, 200, 1417)))
            baseline = compare(*targets, **options).summary()["views"]
            result = compare(*targets, match_gain=(1, 0, 100, 700), **options).summary()

        fit = result["gain"]
        self.assertAlmostEqual(fit["factor"], 2)
        self.assertAlmostEqual(fit["gain_db"], 6.0206, delta=0.001)
        self.assertEqual(fit["reference"]["intervals"][0]["b"]["frames"], [217, 817])
        self.assertAlmostEqual(fit["reference"]["matched_rms_difference_db"], 0)
        self.assertAlmostEqual(fit["remaining"]["rms_difference_db"], 12.0412, delta=0.001)
        self.assertAlmostEqual(fit["remaining"]["matched_rms_difference_db"], 6.0206, delta=0.001)
        views = result["views"]
        matched = views.pop("gain_matched")
        self.assertEqual(views, baseline)
        self.assertEqual(matched["parent"], "aligned")
        self.assertEqual(matched["support"], baseline["aligned"]["support"])
        other, inverted = matched["pairs"]
        self.assertAlmostEqual(other["rms_difference_db"], 20 * math.log10(1.5))
        self.assertEqual(inverted["polarity"], "opposite")
        for pair, before in zip(matched["pairs"], baseline["aligned"]["pairs"]):
            self.assertAlmostEqual(pair["b"]["rms_fs"], before["b"]["rms_fs"] * 2)

    def test_gain_requires_the_named_interval_even_with_louder_material_elsewhere(self):
        x = np.full(120, 0.125)
        x[:30] = 0
        sf.write(self.a, np.column_stack((x, np.ones(120) / 4)), 48000)
        with open_audio(self.a) as source:
            a, b = source.select(channels=[1]), source.select(channels=[0])
            silent = compare(a, b, match_gain=(1, 0, 0, 30)).summary()
            short = compare(a, b, lag_frames=5, match_gain=(1, 0, 90, 120)).summary()
            with self.assertRaisesRegex(AudioError, "match_gain"):
                compare(a, b, match_gain=(0, 1, 30, 60))
        self.assertEqual(silent["gain"]["reference"]["b"]["rms_fs"], 0)
        self.assertEqual(silent["views"]["gain_matched_reason"], "zero_amplitude")
        self.assertGreater(silent["views"]["original"]["pairs"][0]["b"]["rms_fs"], 0)
        self.assertEqual(short["views"]["gain_matched_reason"], "insufficient_paired_coverage")
        self.assertEqual(short["views"]["aligned"]["support"]["pair_count"], 115)

    def test_gain_filters_use_only_the_shifted_reference_on_both_clocks(self):
        slow, fast = np.full(13230, 0.25), np.zeros(14400)
        # A 147-row delay is 160 frames on the faster clock.
        fast[[4959, 9760]] = 0.5
        sf.write(self.a, slow, 44100)
        self.b.write_bytes((fast * 32768).astype("<i2").tobytes())
        raw = RawPCM(48000, 1, "s16le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            for a, b, lag, bounds, silent in (
                (left, right, 147, {"a": (4410, 8820), "b": (4960, 9760)}, "b"),
                (right, left, -147, {"a": (4960, 9760), "b": (4410, 8820)}, "a"),
            ):
                targets = a.select(), b.select()
                options = dict(resample=True, lag_frames=lag)
                start, end = bounds["a"]
                result = compare(*targets, match_gain=(0, 0, start, end), **options).summary()
                views = result["views"]
                self.assertEqual(result["gain"]["status"], "unavailable")
                self.assertEqual(views["gain_matched_reason"], "zero_amplitude")
                reference = result["gain"]["reference"]
                self.assertEqual(reference[silent]["rms_fs"], 0)
                span, = reference["intervals"]
                for side, (lo, hi) in bounds.items():
                    first, stop = span[side]["filter_frames"]
                    self.assertTrue(lo <= first < stop <= hi)
                self.assertEqual(views["original"]["full"][silent]["channels"][0]["peak_fs"], 0.5)
                self.assertGreater(views["aligned"]["pairs"][0][silent]["rms_fs"], 0)
                short = compare(*targets, match_gain=(0, 0, start, start + 48), **options).summary()
                self.assertEqual(short["gain"]["factor_reason"], "insufficient_filter_support")

            # On the slower clock the shifted request is [4411.8375, 8819.08125).
            # A alone admits one extra filter row at each end.
            fit = compare(right.select(), left.select(), resample=True, lag_frames=-147,
                          match_gain=(0, 0, 4962, 9759)).summary()["gain"]
            span, = fit["reference"]["intervals"]
            self.assertEqual(span["b"]["filter_frames"], [4412, 8819])
            self.assertEqual(span["a"]["filter_frames"], [4963, 9758])

    def test_silent_and_constant_whole_recordings(self):
        sf.write(self.a, [0., 0.], 48000)
        self.b.write_bytes(bytes.fromhex("1000 1000"))
        raw = RawPCM(48000, 1, "s16be", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            result = compare(left.select(), right.select())
        pair, = result.summary()["views"]["original"]["pairs"]
        self.assertEqual((pair["a"]["rms_fs"], pair["b"]["rms_fs"]), (0, 0.125))
        self.assertEqual(pair["rms_difference_db_reason"], "zero_amplitude")
        self.assertEqual(pair["correlation_reason"], "zero_variance")
        self.assertEqual(pair["polarity_reason"], "zero_variance")
        self.assertEqual(pair["residual"]["peak_fs"], 0.125)

    def test_clock_changes_identity_and_elapsed_coverage_without_pairing_rows(self):
        sf.write(self.a, [0.25] * 44100, 44100)
        self.b.write_bytes(bytes.fromhex("1000") * 48000)
        with open_audio(self.a) as left:
            def measure(rate):
                raw = RawPCM(rate, 1, "s16be", "interleaved")
                with open_audio(self.b, raw=raw) as right:
                    return compare(left.select(), right.select()).summary()

            native = measure(48000)
            changed = measure(44100)
        self.assertNotEqual(native["comparison_id"], changed["comparison_id"])
        original = native["views"]["original"]
        self.assertIsNone(original["pairs"])
        self.assertEqual(original["pairs_reason"], "rate_mismatch")
        self.assertEqual(original["support"]["shared_duration_seconds"], 1)
        self.assertTrue(original["support"]["equal_duration"])
        full = original["full"]
        self.assertEqual(full["a"]["channels"][0]["sample_count"], 44100)
        self.assertEqual(full["b"]["channels"][0]["sample_count"], 48000)
        self.assertAlmostEqual(full["differences"][0]["rms_difference_db"], 20 * math.log10(2))

    def test_mixed_rate_estimate_and_residual_use_the_same_target_phase(self):
        frequencies = np.random.default_rng(42).uniform(250, 15000, 24)

        def probe(times):
            return sum(0.02 * np.sin(2 * np.pi * f * times) for f in frequencies)

        # Sample the same time function on independent clocks, including
        # a lead-in whose B bounds do not fall on joint sample boundaries.
        a = probe(np.arange(-44100, 10000) / 44100)
        b = probe(np.arange(-96000, 10000) / 48000 - 0.010)
        b[48000:50400] = 0.125  # No timing cue, even if conversion adds ripple.
        b[101280] += 0.25
        sf.write(self.a, a, 44100, subtype="DOUBLE")
        self.b.write_bytes(b.astype("<f8").tobytes())
        raw = RawPCM(48000, 1, "f64le", "interleaved")
        with open_audio(self.a) as x, open_audio(self.b, raw=raw) as y:
            left, right = x.select(44100), y.select(96000)
            opts = dict(timing="align", max_lag_frames=600,
                        reference=((0, 33075, 44000), (0, 84013, 95991)))
            native = compare(left, right, **opts).summary()
            converted = compare(left, right, resample=True).summary()["views"]
            result = compare(left, right, resample=True, **opts).summary()
            flat = compare(left, right, resample=True, timing="align", max_lag_frames=600,
                           reference=((0, 0, 2205), (0, 48000, 50400))).summary()

        self.assertEqual(flat["views"]["aligned_reason"], "zero_variance")
        self.assertEqual(native["timing"]["status"], "impossible")
        self.assertEqual(native["views"]["aligned_reason"], "rate_mismatch")
        self.assertEqual(result["timing"]["applied_lag_frames"], 441)
        timing_b = result["timing"]["support"]["b"]
        self.assertGreaterEqual(timing_b["filter_frames"][0], 84013)
        self.assertLessEqual(timing_b["filter_frames"][1], 95991)
        views = result["views"]
        self.assertEqual(views["original"], native["views"]["original"])
        self.assertEqual(views["common_rate"], converted["common_rate"])
        self.assertEqual(views["common_rate"]["support"]["pair_count"], 9072)
        aligned = views["aligned"]
        self.assertEqual(aligned["parent"], "common_rate")
        self.assertEqual(aligned["operations"][0]["basis"], "estimated")
        self.assertEqual(aligned["support"]["lag_seconds"], 0.010)
        self.assertEqual(aligned["support"]["pair_count"], 8631)
        peak = aligned["pairs"][0]["residual"]["extremum"]
        self.assertEqual(peak["a_frames"], [48510, 48511])
        self.assertEqual(peak["b_frames"], [101280, 101282])
        self.assertEqual(peak["b_map"]["stop_frame_ratio"], [101280 * 147 + 160, 147])
        self.assertEqual(peak["b_map"]["filter_frames"], [101217, 101344])

    def test_fractional_mapping_and_filter_phase_across_a_read_boundary(self):
        sf.write(self.a, np.zeros(54100), 44100)
        words = np.zeros(106000, dtype="<i2")
        words[101281] = 8192
        self.b.write_bytes(words.tobytes())
        raw = RawPCM(48000, 1, "s16le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            a, b = left.select(44100), right.select(96000)
            native = compare(a, b, lag_frames=441).summary()["views"]
            views = compare(a, b, resample=True, lag_frames=441).summary()["views"]
            # Move the first tile boundary from beyond the marker into its FIR support.
            with patch("audio_investigation._comparison_grid.block_frames", return_value=4737):
                split = compare(a, b, resample=True, lag_frames=441).summary()["views"]

        self.assertEqual(native["aligned_reason"], "rate_mismatch")
        self.assertEqual(views["original"], native["original"])
        self.assertEqual(views["common_rate"]["support"]["lag_frames"], 0)
        aligned = views["aligned"]
        self.assertEqual(aligned["parent"], "common_rate")
        residual = aligned["pairs"][0]["residual"]
        other = split["aligned"]["pairs"][0]["residual"]
        self.assertEqual(other["extremum"], residual["extremum"])
        self.assertAlmostEqual(other["rms_fs"], residual["rms_fs"], delta=1e-14)
        peak = residual["extremum"]
        self.assertLess(peak["signed_fs"], -0.2)
        self.assertEqual(peak["a_frames"], [48511, 48512])
        self.assertEqual(peak["b_frames"], [101281, 101283])
        # One grid step after the exact 101280 landmark, then another to the stop.
        self.assertEqual(peak["b_map"]["start_frame_ratio"], [101280 * 147 + 160, 147])
        self.assertEqual(peak["b_map"]["stop_frame_ratio"], [101280 * 147 + 320, 147])
        self.assertEqual(peak["b_map"]["filter_frames"], [101218, 101345])
        self.assertEqual(aligned["support"]["b"]["partial_tail_grid_frame_ratio"], [1, 2])

    def test_conversion_excludes_edges_and_rejects_a_fold_into_the_passband(self):
        t = np.arange(9600) / 96000
        low, high = (0.5 * np.sin(2 * np.pi * f * t) for f in (2000, 46000))
        # A's own Nyquist component also needs filtering on the unchanged clock.
        nyquist = np.tile([0.25, -0.25], 2400)
        sf.write(self.a, np.column_stack((low[::2] + nyquist, np.zeros(4800))), 48000, subtype="DOUBLE")
        path = self.a.with_name("fast.wav")
        sf.write(path, np.column_stack((low + high, high)), 96000, subtype="DOUBLE")
        with open_audio(self.a) as left, open_audio(path) as right:
            views = compare(left.select(), right.select(), pairs=[(0, 0), (1, 1)],
                            resample=True).summary()["views"]
            short = compare(left.select(0, 100, [0]), right.select(channels=[0]),
                            resample=True, lag_frames=0).summary()["views"]
        self.assertGreater(views["original"]["full"]["b"]["channels"][1]["rms_fs"], 0.35)
        common = views["common_rate"]
        probe, fold = common["pairs"]
        self.assertAlmostEqual(probe["b"]["rms_fs"] * math.sqrt(2), 0.5, delta=0.005)
        self.assertLess(probe["residual"]["peak_fs"], 0.0005)
        self.assertLess(fold["residual"]["peak_fs"], 0.0005)
        self.assertEqual(probe["pair_count"], 4684)
        self.assertEqual(common["support"]["a"]["filter_frames"], [0, 4800])
        self.assertEqual(common["support"]["b"]["filter_frames"], [0, 9599])
        for basis in ("common_rate", "aligned"):
            self.assertIsNone(short[basis]["pairs"])
            self.assertEqual(short[basis]["pairs_reason"], "insufficient_filter_support")
            self.assertEqual(short[basis]["support"]["a"]["unpaired_frames"], [0, 100])

    def test_conversion_refuses_an_unsupported_ratio_without_rounding(self):
        sf.write(self.a, np.zeros(500), 48000)
        self.b.write_bytes(bytes(1000))
        raw = RawPCM(48001, 1, "s16le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            a, b = left.select(), right.select()
            with self.assertRaisesRegex(AudioError, "resample"):
                compare(a, b, resample=1)
            views = compare(a, b, resample=True, lag_frames=0).summary()["views"]
        self.assertEqual(views["original"]["support"]["b"]["rate_hz"], 48001)
        self.assertIsNone(views["common_rate"])
        self.assertEqual(views["common_rate_reason"], "unsupported_rate_ratio")
        self.assertEqual(views["aligned_reason"], "unsupported_rate_ratio")

    def test_spectra_use_native_apertures_and_shared_elapsed_boundaries(self):
        x = 0.5 * np.sin(2 * np.pi * 1000 * np.arange(44100) / 44100)
        t = np.arange(48000) / 48000
        y = 0.25 * np.sin(2 * np.pi * 1000 * t) + 0.5 * np.sin(2 * np.pi * 23000 * t)
        sf.write(self.a, np.r_[np.ones(7), x], 44100, subtype="DOUBLE")
        self.b.write_bytes(np.r_[np.ones(13), y].astype("<f8").tobytes())
        raw = RawPCM(48000, 1, "f64le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            a, b = left.select(7), right.select(13)
            opts = dict(spectrum=True, band_hz=(900, 1100), resample=True, lag_frames=1)
            spectra = compare(a, b, **opts).summary()["spectrum"]
            common = compare(a, b, spectrum=True).summary()["spectrum"]
            with self.assertRaisesRegex(AudioError, "band_hz"):
                compare(a, b, spectrum=True, band_hz=(0, 23000))

        self.assertEqual(common["full"]["b"]["unexamined_bands_hz"], [[22050, 24000]])
        self.assertEqual(common["bases"]["original"]["pairs"][0]["band_power_difference_db_reason"],
                         "unequal_bin_coverage")  # Nyquist on A alone
        for side, length in (("a", 4410), ("b", 4800)):
            self.assertEqual(spectra["full"][side]["settings"]["window_frames"], length)
        pair, = spectra["bases"]["original"]["pairs"]
        self.assertAlmostEqual(pair["a"]["band_power_fs2"], 0.125)
        self.assertAlmostEqual(pair["b"]["band_power_fs2"], 0.03125)
        self.assertAlmostEqual(pair["band_power_difference_db"], 6.0206, delta=0.01)
        line, = pair["lines"]["matches"]
        self.assertEqual((line["a_hz"], line["b_hz"]), (1000, 1000))
        self.assertAlmostEqual(line["peak_difference_db"], 6.0206, delta=0.01)
        # Inside the filtered timing support, simultaneous boundaries occur
        # at A offsets 147k - 1 and B offsets 160k, for k = 1 ... 299.
        aligned = spectra["bases"]["aligned"]
        self.assertEqual(aligned["a"]["frames"], [7 + 146, 7 + 43952])
        self.assertEqual(aligned["b"]["frames"], [13 + 160, 13 + 47840])
        self.assertAlmostEqual(aligned["pairs"][0]["band_power_difference_db"], 6.0206, delta=0.01)

    def test_only_shared_spectral_support_contributes_and_line_ties_stay_unresolved(self):
        # A 100 ms Hann rounds to 1103 frames here. Both B peaks lie
        # exactly one first-null radius from A on a non-integral Hz grid.
        phase = 2 * np.pi * np.arange(1103) / 1103
        samples = np.zeros((2206, 4))
        samples[:1103, 0] = samples[:1103, 1] = 0.5 * np.sin(101 * phase)
        samples[:1103, 2] = 0.25 * (np.sin(99 * phase) + np.sin(103 * phase))
        samples[1103:, 2] = 0.9 * np.sin(101 * phase)  # Louder unmatched tail.
        samples[:1103, 3] = sum(0.03 * np.sin(k * phase) for k in range(50, 551, 50))
        sf.write(self.a, samples, 11025, subtype="DOUBLE")
        with open_audio(self.a) as source:
            spectra = compare(source.select(0, 1103, [1, 0]), source.select(channels=[3, 2]),
                              pairs=[(0, 2), (1, 3)], spectrum=True).summary()["spectrum"]
        tied, crowded = spectra["bases"]["original"]["pairs"]
        self.assertAlmostEqual(tied["b"]["band_power_fs2"], 0.0625)
        self.assertGreater(spectra["full"]["b"]["findings"][1]["band_power_fs2"], 0.125)
        self.assertEqual(tied["lines"]["status"], "ambiguous")
        self.assertEqual(tied["lines"]["matches"], [])
        self.assertEqual(crowded["lines"]["matches_reason"], "omitted_lines")

    def test_spectra_retain_one_sided_and_incompatible_observations(self):
        sf.write(self.a, np.full(4410, 0.25), 44100)
        self.b.write_bytes(bytes.fromhex("0010") * 4800)
        raw = RawPCM(48000, 1, "s16le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            a, b = left.select(), right.select()
            short = compare(a, right.select(0, 4799), spectrum=True).summary()["spectrum"]
            for ms, reason in ((5, "unequal_apertures"), (10, "unequal_averaging")):
                result = compare(a, b, spectrum=True, window_ms=ms).summary()
                pair, = result["spectrum"]["bases"]["original"]["pairs"]
                self.assertEqual(pair["band_power_difference_db_reason"], reason)
                self.assertAlmostEqual(pair["b"]["band_power_fs2"], 0.125**2)
                if ms == 5:
                    self.assertEqual(result["settings"]["window_frames"]["a"], 221)
            for options in (dict(window_ms=5), dict(spectrum=True, window_ms=True),
                            dict(spectrum=True, window_ms=0.07)):
                with self.assertRaisesRegex(AudioError, "window_ms"):
                    compare(a, b, **options)

        self.assertAlmostEqual(short["full"]["a"]["findings"][0]["band_power_fs2"], 0.25**2)
        self.assertEqual(short["full"]["b"]["support"]["status"], "insufficient_frames")
        pair, = short["bases"]["original"]["pairs"]
        self.assertEqual(pair["band_power_difference_db_reason"], "insufficient_frames")

    def test_event_association_uses_every_hit_and_exact_elapsed_tolerance(self):
        a = np.full(7 + 13230, 4096, dtype=np.int16)
        b = np.full(13 + 14400, 4096, dtype="<i2")
        # A at 250 ms, B at 251 ms. Earlier gaps outrank the impulse on B.
        a[7 + 11025] = b[13 + 12048] = 16384
        for start in range(1200, 10000, 800):
            b[13 + start:13 + start + 96] = 0
        sf.write(self.a, a, 44100, subtype="PCM_16")
        self.b.write_bytes(b.tobytes())
        raw = RawPCM(48000, 1, "s16le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            x, y = left.select(7), right.select(13)
            parent = detect_events(y, limit=1).summary()
            small = compare(x, y, events=True, limit=1).summary()
            large = compare(x, y, events=True, limit=50).summary()
            self.assertNotEqual(small["comparison_id"], large["comparison_id"])
            limited, more = small["events"], large["events"]
            exact = compare(x, y, events=True, event_tolerance_ms=0).summary()["events"]
        self.assertEqual(limited["scans"]["b"], parent)
        self.assertEqual(parent["findings"]["candidates"][0]["category"], "gap")
        first, = limited["bases"]["original"]["pairs"]
        all_hits, = more["bases"]["original"]["pairs"]
        self.assertEqual(first["counts"], all_hits["counts"])
        self.assertEqual(first["by_category"], all_hits["by_category"])
        self.assertEqual(first["by_category"]["impulse"], {"a": {"matched": 1}, "b": {"matched": 1}})
        self.assertEqual(first["omitted"], all_hits["total"] - 1)
        self.assertEqual(first["examples"], all_hits["examples"][:1])
        match, = [e for e in all_hits["examples"] if e["status"] == "matched"]
        self.assertEqual(match["b"]["scan_id"], parent["findings"]["scan_id"])
        self.assertEqual(match["b"]["key"], "0/impulse/12061/12062")
        self.assertEqual(match["difference_seconds_ratio"], [1, 1000])
        self.assertEqual(exact["bases"]["original"]["pairs"][0]["counts"]["a"]["unmatched"], 1)

    def test_competing_impulses_and_coverage_are_distinct_from_a_missing_detection(self):
        samples = np.full((7200, 2), 0.125)
        samples[[32, 1500, 3000, 4799, 4800, 5500], 0] = 0.5
        samples[[32, 1480, 1520], 1] = 0.5
        sf.write(self.a, samples, 48000)
        with open_audio(self.a) as source:
            a = source.select(channels=[0])
            full = compare(a, source.select(0, 4800, [1]), events=True).summary()
            small = compare(a, source.select(0, 80, [1]), events=True).summary()
            events, short = full["events"], small["events"]
        pair, = events["bases"]["original"]["pairs"]
        # A cropped scan of the overlap would lose the return at 4801.
        self.assertEqual([(e["status"], (e.get("a") or e["b"])["anchor_frame"])
                          for e in pair["examples"]], [
            ("matched", 32), ("ambiguous", 1480), ("ambiguous", 1500), ("ambiguous", 1520),
            ("unmatched", 3000), ("truncated", 4799), ("out_of_overlap", 5500),
        ])
        self.assertEqual(pair["counts"]["b"]["ambiguous"], 2)
        # Both recordings still have the sample at 32, but the short B
        # scan lacks either guarded flank for testing the join.
        limited, = short["bases"]["original"]["pairs"]
        self.assertEqual(limited["examples"][0]["status"], "unsupported")
        self.assertEqual(limited["examples"][0]["a"]["anchor_frame"], 32)
        self.assertEqual(limited["counts"]["a"]["unmatched"], 0)

        from audio_investigation import InvestigationRecord

        record = InvestigationRecord.create(dict(record_id="events", question="Moved?", decision="cut"))
        def cite(summary, side, hit, **extra):
            selector = dict(metric="event", basis="original", pair=[0, 1], side=side,
                            comparison_id=summary["comparison_id"], scan_id=hit["scan_id"], key=hit["key"])
            selector.update(extra)
            entry = dict(kind="measurement", operation="compare", id="event", result="scan",
                         source=["A", "B"], conditions="same start", select=selector)
            updated = record.extend({**record.parent(), "entries": [entry]},
                                    results={"scan": summary}, sources={"A": self.a, "B": self.a})
            return updated.to_dict()["revisions"][-1]["entries"][0]["finding"]

        match, competing, other = pair["examples"][:3]
        self.assertEqual(cite(small, "a", limited["examples"][0]["a"])["gap"], "unsupported")
        gap = cite(full, "b", competing["b"])
        self.assertEqual(gap["gap"], "ambiguous")
        self.assertIn(other["a"]["key"], gap["association"]["partner_key_examples"])
        with self.assertRaisesRegex(AudioError, "partner"):
            cite(full, "b", competing["b"], other_key=other["a"]["key"])
        with self.assertRaisesRegex(AudioError, "both matched"):
            cite(full, "a", match["a"])
        with self.assertRaisesRegex(AudioError, "scan"):
            cite(full, "b", competing["b"], scan_id=match["a"]["scan_id"])
        pair["examples"].remove(competing)
        pair["omitted"] += 1
        with self.assertRaisesRegex(AudioError, "fuller"):
            cite(full, "b", competing["b"])

    def test_zero_run_needs_an_observable_recovery_to_search_for_a_match(self):
        samples = np.full(144, 0.25)
        samples[48:96] = 0
        sf.write(self.a, samples, 48000)
        with open_audio(self.a) as source:
            for stop, status, peer in ((96, "unsupported", "truncated"), (97, "matched", "matched")):
                result = compare(source.select(), source.select(0, stop), events=True,
                                 event_tolerance_ms=0).summary()
                pair, = result["events"]["bases"]["original"]["pairs"]
                self.assertEqual(pair["by_category"]["zero_run"], {"a": {status: 1}, "b": {peer: 1}})

    def test_repeat_needs_room_for_the_second_block_on_the_other_clock(self):
        samples = np.arange(1, 257, dtype=np.int16)
        samples[128:192] = samples[64:128]
        sf.write(self.a, samples, 48000)
        b = np.column_stack((samples[64:192], samples[64:192]))
        b[-1, 1] += 1  # Break the only possible 64-frame repeat.
        self.b.write_bytes(b.astype("<i2").tobytes())
        raw = RawPCM(24000, 2, "s16le", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            def repeats(stop, channel):
                result = compare(left.select(0, stop), right.select(channels=[channel]),
                                 events=True, event_tolerance_ms=0).summary()
                pair, = result["events"]["bases"]["original"]["pairs"]
                return pair["by_category"]["repeat"]

            self.assertEqual(repeats(254, 0), {"a": {"unsupported": 1}, "b": {"truncated": 1}})
            self.assertEqual(repeats(256, 0), {"a": {"matched": 1}, "b": {"matched": 1}})
            self.assertEqual(repeats(256, 1), {"a": {"unmatched": 1}, "b": {}})

    def test_full_event_index_aborts_instead_of_returning_a_partial_scan(self):
        samples = np.full((4800, 2), 0.125)
        samples[240, 0] = 0.5
        samples[240::96, 1] = 0.5
        sf.write(self.a, samples, 48000)
        connect = sqlite3.connect
        indexes = []

        def small_index(path):
            indexes.append(Path(path))
            db = connect(path)
            # Allow the first side to finish but deny growth on the second.
            db.execute("PRAGMA page_size = 4096")
            db.execute("PRAGMA max_page_count = 3")
            return db

        with open_audio(self.a) as source, patch.object(sqlite3, "connect", small_index):
            with self.assertRaisesRegex(AudioError, "B: .*event index") as error:
                compare(source.select(channels=[0]), source.select(channels=[1]), events=True, limit=1)
        self.assertEqual(error.exception.code, "io_error")
        self.assertEqual(error.exception.__cause__.sqlite_errorcode, sqlite3.SQLITE_FULL)
        self.assertFalse(indexes[0].parent.exists())

    def test_pairs_require_selected_one_to_one_endpoints(self):
        sf.write(self.a, np.zeros((2, 3)), 48000)
        with open_audio(self.a) as source:
            a, b = source.select(channels=[2, 0]), source.select(channels=[1, 0])
            for pairs, detail in (
                (None, "ordered pairs"), ([], "ordered pairs"), ([(2,)], "one A and one B"),
                ([(2, 1), (2, 0)], "A channel 2 is repeated"),
                ([(2, 1), (0, 1)], "B channel 1 is repeated"),
                ([(1, 0)], "A channel 1 is unselected"),
                ([(0, 2)], "B channel 2 is unselected"),
                ([(0, True)], "B channel must be an integer"),
            ):
                with self.subTest(pairs=pairs), self.assertRaisesRegex(AudioError, detail) as error:
                    compare(a, b, pairs=pairs)
                self.assertEqual(error.exception.code, "invalid_analysis")
