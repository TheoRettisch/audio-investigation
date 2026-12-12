import json
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation import AudioError, RawPCM, analyze, open_audio


class SignalStatistics(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "capture.wav"

    def measure(self, samples, *args, **kwargs):
        sf.write(self.path, np.asarray(samples, dtype=np.float64), 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            result = analyze(source.select(*args, **kwargs))
        return result.summary()

    def test_full_and_cropped_measurements_survive_close(self):
        words = np.zeros((96000, 2), dtype=np.int16)
        words[0] = [4096, -512]
        words[47999] = [10000, 30000]
        words[48000:76800] = [8192, -4096]
        words[76800] = [-20000, 12345]
        sf.write(self.path, words, 48000)
        with open_audio(self.path) as source:
            whole = source.select()
            crop = source.select(48000, 76800, [1, 0])
            full_result = analyze(whole)
            crop_result = analyze(crop)

        full = full_result.summary()
        self.assertEqual(full["input"], whole.summary())
        self.assertEqual(full["source_duration_seconds"], 2)
        self.assertEqual(full["selected_duration_seconds"], 2)
        self.assertEqual(
            [c["peak_fs"] for c in full["channels"]], [20000 / 32768, 30000 / 32768]
        )
        energy = 4096**2 + 10000**2 + 28800 * 8192**2 + 20000**2
        self.assertAlmostEqual(
            full["channels"][0]["rms_fs"], math.sqrt(energy / 96000) / 32768, delta=1e-12
        )
        selected = crop_result.summary()
        self.assertEqual(selected["input"], crop.summary())
        self.assertEqual(selected["source_duration_seconds"], 2)
        self.assertEqual(selected["selected_duration_seconds"], 0.6)
        self.assertEqual(full["joint_zero_frames"], 96000 - 28803)
        self.assertEqual(selected["joint_zero_frames"], 0)
        self.assertEqual(
            [(c["source_index"], c["peak_fs"]) for c in selected["channels"]],
            [(1, 0.125), (0, 0.25)],
        )
        self.assertEqual(json.loads(json.dumps(selected, allow_nan=False)), selected)
        with self.assertRaises(AudioError) as caught:
            analyze(crop)
        self.assertEqual(caught.exception.code, "io_error")

    def test_offset_and_unity_peak_sine(self):
        measured = self.measure([[-1, 0], [0.5, 1], [0.5, 0], [0.5, -1]])
        offset, sine = measured["channels"]
        self.assertEqual(offset["peak_fs"], 1)
        self.assertEqual(offset["dc_fs"], 0.125)
        self.assertAlmostEqual(offset["rms_fs"], math.sqrt(7) / 4, delta=1e-12)
        self.assertEqual(sine["peak_dbfs"], 0)
        self.assertAlmostEqual(sine["rms_dbfs"], -10 * math.log10(2), delta=1e-6)

    def test_final_float_sample_above_unity(self):
        measured = self.measure([[4, 0], [-1.25, 1]], start_frame=1)
        channel = measured["channels"][0]
        self.assertEqual(channel["peak_fs"], 1.25)
        self.assertEqual(channel["rms_fs"], 1.25)
        self.assertEqual(channel["dc_fs"], -1.25)
        self.assertAlmostEqual(channel["peak_dbfs"], 20 * math.log10(1.25), delta=1e-6)
        self.assertEqual(channel["rms_dbfs"], channel["peak_dbfs"])
        pair = measured["pairs"][0]
        self.assertIsNone(pair["correlation"])
        self.assertEqual(pair["correlation_reason"], "too_short")
        self.assertEqual(pair["rms_difference_db"], channel["peak_dbfs"])

    def test_packed_pcm_counts_both_rails_at_recorded_width(self):
        self.path.write_bytes(bytes.fromhex("feff7f ffff7f ffff7f 000080"))
        with open_audio(self.path, raw=RawPCM(48000, 1, "s24le", "interleaved")) as source:
            channel = analyze(source.select()).summary()["channels"][0]
        endpoints = channel["limits"]["native_endpoints"]
        self.assertEqual((endpoints["lower_word"], endpoints["upper_word"]), (-8388608, 8388607))
        self.assertEqual((endpoints["lower_count"], endpoints["upper_count"]), (1, 2))
        self.assertEqual(channel["sample_count"], 4)

    def test_float_counts_both_signs_separately_from_overs(self):
        channel = self.measure([-1.25, 1, -1, 0.999])["channels"][0]
        limits = channel["limits"]
        self.assertIsNone(limits["native_endpoints"])
        self.assertEqual(limits["at_unity_count"], 2)
        self.assertEqual(limits["above_unity_count"], 1)
        self.assertEqual(channel["peak_fs"], 1.25)

    def test_extreme_floats_keep_independent_channel_scales(self):
        high, low = 2.0**1023, 2.0**-700
        measured = self.measure([[high, low]] * 4 + [[0, 0]] * 12)
        for channel, peak in zip(measured["channels"], (high, low), strict=True):
            self.assertEqual(channel["rms_fs"], peak / 2)
            self.assertEqual(channel["dc_fs"], peak / 4)
            self.assertAlmostEqual(channel["rms_dbfs"], 20 * math.log10(peak / 2), delta=1e-6)

    def test_signed_sum_preserves_a_small_residual_across_reads(self):
        values = np.zeros(65537)
        values[0], values[1], values[-1] = 1e200, 1e-200, -1e200
        channel = self.measure(values)["channels"][0]
        self.assertEqual(channel["dc_fs"], 1e-200 / len(values))
        self.assertEqual(channel["zero_count"], len(values) - 3)

    def test_unrepresentable_rms_fails_instead_of_reporting_silence(self):
        tiny = math.ulp(0.0)
        with self.assertRaises(AudioError) as caught:
            self.measure([tiny, -tiny] + [0] * 14)
        self.assertEqual(caught.exception.code, "analysis_failed")

    def test_staggered_zeros_and_one_silent_channel(self):
        words = np.array([[0, 1, 0, 7], [0, 0, 0, 7], [1, 0, 0, 7]], dtype=np.int16)
        sf.write(self.path, words, 48000)
        with open_audio(self.path) as source:
            measured = analyze(source.select(channels=[0, 1, 2])).summary()
            silent = analyze(source.select(channels=[2])).summary()
        self.assertEqual([c["zero_count"] for c in measured["channels"]], [2, 2, 3])
        self.assertEqual(measured["joint_zero_frames"], 1)
        self.assertFalse(measured["digitally_silent"])
        self.assertEqual(
            [c["digitally_silent"] for c in measured["channels"]], [False, False, True]
        )
        staggered, undefined = measured["pairs"]
        self.assertAlmostEqual(staggered["correlation"], -0.5, delta=1e-12)
        self.assertIsNone(undefined["rms_difference_db"])
        self.assertEqual(undefined["rms_difference_db_reason"], "zero_amplitude")
        self.assertIsNone(undefined["correlation"])
        self.assertEqual(undefined["correlation_reason"], "zero_variance")

        self.assertEqual(silent["pairs"], [])
        self.assertTrue(silent["digitally_silent"])
        channel = silent["channels"][0]
        self.assertEqual((channel["peak_fs"], channel["rms_fs"], channel["dc_fs"]), (0, 0, 0))
        for level in ("peak_dbfs", "rms_dbfs"):
            self.assertIsNone(channel[level])
            self.assertEqual(channel[f"{level}_reason"], "zero_amplitude")
        self.assertEqual(json.loads(json.dumps(silent, allow_nan=False)), silent)

    def test_constant_has_a_level_but_no_correlation(self):
        measured = self.measure([[0.1, 0.1], [0.1, -0.1]] * 3)
        pair = measured["pairs"][0]
        self.assertEqual(pair["rms_difference_db"], 0)
        self.assertIsNone(pair["correlation"])
        self.assertEqual(pair["correlation_reason"], "zero_variance")

    def test_first_channel_pairs_across_blocks_with_a_dc_shift(self):
        signal = np.repeat([-1.0, 1.0], 24000)
        inverted = -0.5 * signal
        values = np.column_stack((signal, inverted + 0.5, inverted))
        measured = self.measure(values, channels=[2, 0, 1])
        inverse, shifted = measured["pairs"]
        self.assertEqual(inverse["source_indices"], [2, 0])
        self.assertAlmostEqual(inverse["correlation"], -1, delta=1e-12)
        self.assertAlmostEqual(inverse["rms_difference_db"], -20 * math.log10(2), delta=1e-6)
        self.assertEqual(shifted["source_indices"], [2, 1])
        self.assertAlmostEqual(shifted["correlation"], 1, delta=1e-12)
        self.assertAlmostEqual(shifted["rms_difference_db"], -10 * math.log10(2), delta=1e-6)
        with open_audio(self.path) as source:
            reverse = analyze(source.select(channels=[0, 2])).summary()["pairs"][0]
        self.assertAlmostEqual(reverse["correlation"], -1, delta=1e-12)
        self.assertAlmostEqual(reverse["rms_difference_db"], 20 * math.log10(2), delta=1e-6)
