import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import AudioError, RawPCM, compare, open_audio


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
