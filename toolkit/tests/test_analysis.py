from contextlib import contextmanager
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import AudioError, RawPCM, analyze, open_audio
from audio_investigation._loudness import _gate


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

    def test_loudness_rate_limits_take_precedence_over_short_duration(self):
        self.path.write_bytes(bytes.fromhex("0040"))
        for rate, reason in (
            (7999, "unsupported_rate"), (8000, "too_short"),
            (1048575, "too_short"), (1048576, "unsupported_rate"),
        ):
            raw = RawPCM(rate, 1, "s16le", "interleaved")
            with self.subTest(rate=rate), open_audio(self.path, raw=raw) as source:
                measured = analyze(source.select()).summary()
                self.assertEqual(measured["channels"][0]["rms_fs"], 0.5)
                meter = measured["loudness"]
                self.assertEqual(meter["rate_hz"], rate)
                self.assertIsNone(meter["integrated_lufs"])
                self.assertEqual(meter["integrated_lufs_reason"], reason)
                self.assertEqual(meter["channels"][0]["basis"], "assumed_mono")

    def test_unlabelled_subset_keeps_levels_without_programme_assignments(self):
        samples = np.array([[8192, 0, -4096, 0], [-8192, 0, 4096, 0]], dtype="<i2")
        self.path.write_bytes(samples.tobytes())
        with open_audio(self.path, raw=RawPCM(48000, 4, "s16le", "interleaved")) as source:
            view = source.select(channels=[2, 0])
            measured = analyze(view).summary()
            resolved = analyze(view, loudness_weights=[(0, 1), (2, 1.41)]).summary()
        meter = measured["loudness"]
        self.assertEqual(meter["integrated_lufs_reason"], "missing_assignment")
        self.assertEqual(meter["unresolved_indices"], [2, 0])
        self.assertEqual([c["rms_fs"] for c in measured["channels"]], [0.125, 0.25])
        self.assertAlmostEqual(measured["pairs"][0]["correlation"], -1, delta=1e-12)
        for field in ("input", "channels", "pairs"):
            self.assertEqual(resolved[field], measured[field])
        self.assertEqual(
            [(c["source_index"], c["role"], c["power_weight"], c["basis"])
             for c in resolved["loudness"]["channels"]],
            [(2, None, 1.41, "caller"), (0, None, 1, "caller")],
        )

    def test_invalid_weights_before_rate_and_duration_checks(self):
        self.path.write_bytes(bytes(4))
        with open_audio(self.path, raw=RawPCM(6000, 2, "s16le", "interleaved")) as source:
            solo = source.select(channels=[0])
            for pairs in (
                [], [(0, 1), (1, 1)], [(0, 1), (0, 1.41)], [(0,)],
                [(False, 1)], [(0.0, 1)], [(0, True)], [(0, "1")], [(0, math.nan)], [(0, 0.5)],
            ):
                with self.subTest(pairs=pairs), self.assertRaises(AudioError) as caught:
                    analyze(solo, loudness_weights=pairs)
                self.assertEqual(caught.exception.code, "invalid_analysis")

    def test_loudness_starts_at_crop_and_continues_across_reads(self):
        tone = np.sin(2 * np.pi * 997 * np.arange(144000) / 48000)
        samples = np.pad(tone, 1000, constant_values=4)
        first = self.measure(samples, 1000, 145000)["loudness"]
        self.assertEqual(first["blocks"]["count"], 27)
        self.assertAlmostEqual(first["integrated_lufs"], -3.01, delta=0.1)

        # A filter restart partway through a block can still pass the 0.1 LU
        # reference tolerance. Moving the read edges must leave the level intact.
        samples[:1000] = samples[-1000:] = -8
        with patch("audio_investigation._selection.block_frames", return_value=4093):
            second = self.measure(samples, 1000, 145000)["loudness"]
        self.assertAlmostEqual(first["integrated_lufs"], second["integrated_lufs"], delta=1e-6)

    def test_high_rate_bass_response(self):
        rate = 384000
        tone = np.sin(2 * np.pi * 40 * np.arange(3 * rate) / rate)
        sf.write(self.path, tone, rate, subtype="PCM_16")
        with open_audio(self.path) as source:
            meter = analyze(source.select()).summary()["loudness"]
        self.assertEqual(meter["rate_hz"], rate)
        self.assertAlmostEqual(meter["integrated_lufs"], -9.27, delta=0.1)

    def test_loudness_ignores_tone_in_incomplete_tail(self):
        samples = np.zeros(71040)
        samples[67200:] = 0.5 * np.sin(2 * np.pi * 1000 * np.arange(3840) / 48000)
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            short = analyze(source.select(48000, 67199)).summary()["loudness"]
            exact = analyze(source.select(48000, 67200)).summary()["loudness"]
            extended = analyze(source.select(48000)).summary()
        self.assertEqual(short["integrated_lufs_reason"], "too_short")
        self.assertIsNone(short["blocks"]["covered_interval"])
        self.assertEqual(exact["blocks"]["count"], 1)
        self.assertEqual(exact["integrated_lufs_reason"], "below_gate")
        meter = extended["loudness"]
        self.assertEqual(
            meter["blocks"]["covered_interval"], {"start_frame": 48000, "stop_frame": 67200}
        )
        self.assertEqual(meter["blocks"]["unused_tail_frames"], 3840)
        self.assertEqual(meter["integrated_lufs_reason"], "below_gate")
        self.assertEqual(extended["channels"][0]["peak_fs"], 0.5)
        self.assertGreater(extended["channels"][0]["rms_fs"], 0)

    def test_inverted_stereo_adds_power_without_cancelling_or_duplicating_solo(self):
        tone = np.sin(2 * np.pi * 997 * np.arange(24000) / 48000)
        sf.write(self.path, np.column_stack((tone, -tone)), 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            pair = analyze(source.select()).summary()["loudness"]
            solo = analyze(source.select(channels=[1])).summary()["loudness"]
        self.assertEqual(solo["channels"][0]["basis"], "assumed_stereo")
        self.assertAlmostEqual(
            pair["integrated_lufs"] - solo["integrated_lufs"], 10 * math.log10(2), delta=1e-6
        )

    def test_strict_loudness_gates_average_only_surviving_powers(self):
        at_absolute = 10 ** ((-70 + 0.691) / 10)
        # Absolute survivors average 10 FS², so power 1 is exactly at the
        # relative gate. The two remaining powers average 14.5 FS².
        gated = _gate(np.sqrt([0, at_absolute, 1, 4, 25]))
        self.assertEqual(gated["absolute_count"], 3)
        self.assertAlmostEqual(gated["relative_gate_lufs"], -0.691, delta=1e-6)
        self.assertEqual(gated["final_count"], 2)
        self.assertAlmostEqual(gated["integrated_lufs"], -0.691 + 10 * math.log10(14.5), delta=1e-6)

        # A relative gate below the absolute one cannot readmit a rejected block.
        quiet = _gate(np.sqrt([0.5 * at_absolute, 2 * at_absolute]))
        self.assertEqual(quiet["final_count"], 1)
        self.assertAlmostEqual(quiet["integrated_lufs"], -70 + 10 * math.log10(2), delta=1e-6)

    def test_low_rate_tone_near_absolute_gate(self):
        tone = np.sin(2 * np.pi * 2500 * np.arange(24000) / 8000)
        sf.write(self.path, tone, 8000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            loud = analyze(source.select()).summary()["loudness"]
        self.assertAlmostEqual(loud["integrated_lufs"], -0.12, delta=0.1)

        sf.write(self.path, tone * 10**(-70 / 20), 8000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            quiet = analyze(source.select()).summary()
        self.assertFalse(quiet["digitally_silent"])
        meter = quiet["loudness"]
        self.assertEqual(meter["blocks"]["count"], 27)
        self.assertEqual(meter["absolute_gate_lufs"], -70)
        self.assertEqual((meter["absolute_count"], meter["final_count"]), (0, 0))
        self.assertIsNone(meter["relative_gate_lufs"])
        self.assertIsNone(meter["integrated_lufs"])
        self.assertEqual(meter["integrated_lufs_reason"], "below_gate")

    def test_off_grid_filter_decay_leaves_the_first_block_measurable(self):
        # A rounded start and stop can be just one frame apart when the
        # filter response to a single impulse has decayed to subnormal values.
        samples = np.zeros(5 * 8001, dtype=np.int16)
        samples[0] = 16384
        sf.write(self.path, samples, 8001)
        with open_audio(self.path) as source:
            first = analyze(source.select(stop_frame=3200)).summary()["loudness"]
            whole = analyze(source.select()).summary()["loudness"]
        self.assertEqual((whole["absolute_count"], whole["final_count"]), (1, 1))
        self.assertAlmostEqual(whole["integrated_lufs"], first["integrated_lufs"], delta=1e-6)

    def test_quiet_windows_use_fixed_width_from_crop_and_leave_tail_in_rms(self):
        samples = np.full(6716, 2.0)
        samples[100:5615] = np.repeat([0, -0.25, 0.5, -0.5, 1], 1103)
        samples[5615:6715] = 0
        sf.write(self.path, samples, 11025, subtype="DOUBLE")
        threshold = 20 * math.log10(0.25)
        with open_audio(self.path) as source:
            crop = source.select(100, 6715)
            result = analyze(crop, quiet_dbfs=threshold)
            shorter = analyze(source.select(100, 6714)).summary()["loudness"]["blocks"]
            unrequested = analyze(crop).summary()
            short = analyze(source.select(100, 1202), quiet_dbfs=0).summary()

        measured = result.summary()
        grid = measured["rms_windows"]
        self.assertEqual(grid["width_frames"], 1103)
        self.assertEqual((grid["count"], grid["unused_tail_frames"]), (5, 1100))
        self.assertEqual(grid["quiet_dbfs"], threshold)
        channel = measured["channels"][0]
        self.assertEqual(channel["quiet_window_count"], 2)
        self.assertEqual(channel["zero_count"], 2203)
        energy = 1103 * (0.25**2 + 2 * 0.5**2 + 1)
        self.assertAlmostEqual(channel["rms_fs"], math.sqrt(energy / 6615), delta=1e-12)

        blocks = measured["loudness"]["blocks"]
        self.assertEqual(blocks["width_frames"], 4410)
        self.assertEqual(blocks["step_frames"], [1102, 1103])
        self.assertEqual((blocks["count"], blocks["unused_tail_frames"]), (3, 0))
        self.assertEqual(blocks["covered_interval"], {"start_frame": 100, "stop_frame": 6715})
        self.assertEqual((shorter["count"], shorter["unused_tail_frames"]), (2, 1101))
        self.assertEqual(shorter["covered_interval"]["stop_frame"], 1203 + 4410)

        self.assertIsNone(unrequested["rms_windows"]["quiet_dbfs"])
        self.assertEqual(unrequested["rms_windows"]["quiet_dbfs_reason"], "not_requested")
        self.assertIsNone(unrequested["channels"][0]["quiet_window_count"])
        self.assertEqual(short["rms_windows"]["quiet_dbfs"], 0)
        self.assertIsNone(short["channels"][0]["quiet_window_count"])
        self.assertEqual(short["channels"][0]["quiet_window_count_reason"], "too_short")

    def test_invalid_quiet_threshold_even_without_a_complete_window(self):
        sf.write(self.path, [0.0], 48000)
        with open_audio(self.path) as source:
            for value in (math.nan, math.inf, -math.inf, False, "-60"):
                with self.subTest(value=value), self.assertRaises(AudioError) as caught:
                    analyze(source.select(), quiet_dbfs=value)
                self.assertEqual(caught.exception.code, "invalid_analysis")

    def test_exact_window_ranks_across_a_read_boundary(self):
        levels = np.array([7, 12, 1, 9, 3, 5, 2, 8, 10, 4, 11, 6]) / 16
        first = np.repeat(levels, 4800)
        second = np.full_like(first, 0.5)
        second[:4800] = 0
        # Rank two on both channels crosses the stereo read boundary.
        second[28800:32768] = 0.125
        second[32768:33600] = 0.25
        measured = self.measure(np.column_stack((first, second)))
        self.assertEqual(measured["rms_windows"]["count"], 12)
        shuffled, split = measured["channels"]
        self.assertEqual((shuffled["p10_rms_fs"], shuffled["p90_rms_fs"]), (2 / 16, 11 / 16))
        self.assertAlmostEqual(shuffled["window_spread_db"], 20 * math.log10(11 / 2), delta=1e-6)
        expected = math.sqrt((3968 * 0.125**2 + 832 * 0.25**2) / 4800)
        self.assertAlmostEqual(split["p10_rms_fs"], expected, delta=1e-12)
        self.assertEqual(split["p90_rms_fs"], 0.5)

    def test_details_keep_absolute_order_and_both_gates_after_close(self):
        # The first selected channel exercises ranking but is excluded from
        # loudness. Four windows each of silence, quiet and loud signal on
        # the other channel give three distinct gate outcomes.
        levels = [0.75, 0.125, 1, 0.5] * 3
        tone = np.repeat([0, 1 / 128, 0.5], 19200) * np.tile([0, 1, 0, -1], 14400)
        data = np.column_stack((tone, np.repeat(levels, 4800)))
        padded = np.pad(data, ((24000, 3), (0, 0)), constant_values=1)
        sf.write(self.path, padded, 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            view = source.select(24000, 81600, [1, 0])
            result = analyze(view, loudness_weights=[(0, 1), (1, 0)])

        output = self.path.with_suffix(".json")
        summary = result.write_details(output)
        detail = json.loads(output.read_text())
        self.assertEqual(summary, {**result.summary(), "details": str(output)})
        self.assertEqual(detail["summary"], summary)
        self.assertEqual(detail["source_indices"], [1, 0])
        self.assertEqual(np.shape(detail["k_weighting_sos"]), (2, 6))
        windows = detail["rms_windows"]
        self.assertEqual([w["rms_fs"][0] for w in windows], levels)
        self.assertEqual(
            [(w["start_frame"], w["stop_frame"]) for w in windows],
            [(start, start + 4800) for start in range(24000, 81600, 4800)],
        )
        blocks = detail["loudness_blocks"]
        self.assertEqual(
            [(b["start_frame"], b["stop_frame"]) for b in blocks],
            [(start, start + 19200) for start in range(24000, 62401, 4800)],
        )
        self.assertEqual([b["passed_absolute"] for b in blocks], [False] + [True] * 8)
        self.assertEqual([b["passed_both"] for b in blocks], [False] * 5 + [True] * 4)

    def test_details_refuse_occupied_paths_and_clean_up_after_close_failure(self):
        sf.write(self.path, [0.25], 48000)
        original = self.path.read_bytes()
        with open_audio(self.path) as source:
            result = analyze(source.select())
        summary = result.summary()
        alias = self.path.with_suffix(".alias")
        alias.hardlink_to(self.path)
        occupied = self.path.with_suffix(".existing")
        occupied.write_bytes(b"prior result")
        for path in (alias, occupied):
            with self.subTest(path=path), self.assertRaises(AudioError) as caught:
                result.write_details(path)
            self.assertEqual(caught.exception.code, "invalid_analysis")
            self.assertIn(str(path), caught.exception.message)
        self.assertEqual(alias.read_bytes(), original)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(occupied.read_bytes(), b"prior result")

        output = self.path.with_suffix(".json")
        create = tempfile.NamedTemporaryFile

        @contextmanager
        def failing_close(**options):
            with create(**options) as staged:
                yield staged
            self.assertFalse(output.exists())
            raise OSError("no space on close")

        with (
            patch("tempfile.NamedTemporaryFile", failing_close),
            self.assertRaises(AudioError) as caught,
        ):
            result.write_details(output)
        self.assertEqual(caught.exception.code, "io_error")
        self.assertIn("no space on close", caught.exception.message)
        self.assertEqual(set(output.parent.iterdir()), {self.path, alias, occupied})
        self.assertEqual(result.summary(), summary)
        result.write_details(output)
        self.assertEqual(json.loads(output.read_text())["rms_windows"], [])

    def test_crest_and_spread_at_ten_windows_ignore_quiet_threshold(self):
        samples = np.repeat([0.125, 0.5], 24000)
        sf.write(self.path, samples, 48000)
        with open_audio(self.path) as source:
            nine = analyze(source.select(stop_frame=47999)).summary()
            ten = analyze(source.select(), quiet_dbfs=-15).summary()
            none_quiet = analyze(source.select(), quiet_dbfs=-30).summary()

        self.assertEqual(nine["rms_windows"]["count"], 9)
        short = nine["channels"][0]
        self.assertIsNone(short["p10_rms_fs"])
        self.assertIsNone(short["p90_rms_fs"])
        self.assertIsNone(short["window_spread_db"])
        self.assertEqual(short["window_spread_db_reason"], "insufficient_windows")
        self.assertGreater(short["crest_db"], 0)
        self.assertEqual(ten["rms_windows"]["count"], 10)
        channel = ten["channels"][0]
        self.assertEqual(channel["quiet_window_count"], 5)
        self.assertAlmostEqual(channel["crest_db"], 10 * math.log10(32 / 17), delta=1e-6)
        self.assertAlmostEqual(channel["window_spread_db"], 20 * math.log10(4), delta=1e-6)
        other = none_quiet["channels"][0]
        self.assertEqual(other["quiet_window_count"], 0)
        self.assertEqual(other["window_spread_db"], channel["window_spread_db"])

    def test_zero_lower_decile_distinguishes_a_positive_upper_level(self):
        samples = np.zeros((48000, 2))
        samples[4800:, 0] = 1
        samples[43200:, 1] = 1
        positive, zero = self.measure(samples)["channels"]
        self.assertEqual(positive["p10_rms_fs"], 0)
        self.assertIsNone(positive["p10_rms_dbfs"])
        self.assertEqual(positive["p10_rms_dbfs_reason"], "zero_amplitude")
        self.assertEqual(positive["p90_rms_dbfs"], 0)
        self.assertIsNone(positive["window_spread_db"])
        self.assertEqual(positive["window_spread_db_reason"], "zero_p10")
        self.assertEqual(zero["p90_rms_fs"], 0)
        self.assertIsNone(zero["window_spread_db"])
        self.assertEqual(zero["window_spread_db_reason"], "zero_percentiles")
        self.assertAlmostEqual(zero["crest_db"], 10, delta=1e-6)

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
        # Both large terms cancel after the read boundary. The remaining
        # offset is too small to fit in either of the first two terms.
        values = [1e200, 1e100, 1e-200, 0, -1e100, -1e200]
        for width in (3, len(values)):
            with self.subTest(width=width), patch(
                "audio_investigation._selection.block_frames", return_value=width
            ):
                channel = self.measure(values)["channels"][0]
                self.assertEqual(channel["dc_fs"], 1e-200 / len(values))
                self.assertEqual(channel["zero_count"], 1)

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
        for level in ("peak_dbfs", "rms_dbfs", "crest_db"):
            self.assertIsNone(channel[level])
            self.assertEqual(channel[f"{level}_reason"], "zero_amplitude")
        self.assertEqual(json.loads(json.dumps(silent, allow_nan=False)), silent)

    def test_constant_has_a_level_but_no_correlation(self):
        samples = np.tile([[0.1, 0.1], [0.1, -0.1]], (2400, 1))
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            measured = analyze(source.select(), quiet_dbfs=-20).summary()
        for channel in measured["channels"]:
            self.assertEqual(channel["crest_db"], 0)
            self.assertEqual(channel["quiet_window_count"], 1)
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
