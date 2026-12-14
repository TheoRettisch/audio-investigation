import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import AudioError, local_output, open_audio, spectrum


def sine(hz, frames=4800):
    return np.sin(2 * np.pi * hz * np.arange(frames) / 48000)


class Spectrum(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "capture.wav"

    def measure(self, samples, *, rate=48000, **options):
        sf.write(self.path, samples, rate, subtype="DOUBLE")
        with open_audio(self.path) as source:
            result = spectrum(source.select(), **options)
        return result.summary()

    def test_support_and_invalid_options_even_on_short_input(self):
        for length, options, reason in (
            (479, {"window_frames": 480}, "insufficient_frames"),
            (3, {}, "insufficient_frames"),
            (480, {"band_hz": (1, 99)}, "no_bin_centers"),
        ):
            summary = self.measure(np.zeros(length), **options)
            self.assertEqual(summary["support"]["slice_count"], 0)
            self.assertEqual(summary["findings"][0]["status"], reason)
        with open_audio(self.path) as source:
            short = source.select(0, 1)
            for options in (
                {"window": "unknown"}, {"window_frames": 3}, {"hop_frames": False},
                {"hop_frames": 0}, {"hop_frames": 481}, {"fft_frames": 479},
                {"band_hz": (1, 24001)}, {"band_hz": (math.nan, 10)}, {"band_hz": (2, 1)},
                {"fundamental_hz": 0}, {"fundamental_hz": True}, {"fundamental_hz": 24001},
                {"test_alias_hz": 24000}, {"test_alias_hz": math.inf},
            ):
                with self.subTest(options=options), self.assertRaises(AudioError) as caught:
                    spectrum(short, **{"window_frames": 480, **options})
                self.assertEqual(caught.exception.code, "invalid_analysis")

    def test_padding_changes_bin_spacing_but_preserves_power_and_aperture(self):
        for fft, spacing in ((4800, 10), (19200, 2.5)):
            summary = self.measure(0.5 * sine(1000), fft_frames=fft)
            settings = summary["settings"]
            self.assertEqual(settings["bin_spacing_hz"], spacing)
            self.assertEqual(settings["window_seconds"], 0.1)
            self.assertEqual(settings["enbw_hz"], 15)
            self.assertEqual(settings["main_lobe_width_hz"], 40)
            channel, = summary["findings"]
            tone = channel["strongest_bin"]
            self.assertEqual(tone["frequency_hz"], 1000)
            self.assertAlmostEqual(tone["peak_fs"], 0.5, delta=1e-9)
            self.assertAlmostEqual(tone["peak_dbfs"], -6.0206, delta=1e-4)
            self.assertAlmostEqual(tone["density_fs2_hz"], 0.125 / 15, delta=1e-9)
            self.assertAlmostEqual(channel["band_power_fs2"], 0.125, delta=1e-9)

    def test_dc_nyquist_and_the_last_odd_fft_bin(self):
        even = np.tile([0.375, 0.125], 32)
        for band, expected in (((0, 1), 0.25), ((23999, 24000), 0.125)):
            item, = self.measure(even, window="boxcar", band_hz=band)["findings"]
            self.assertAlmostEqual(item["strongest_bin"]["peak_fs"], expected, delta=1e-9)
            self.assertAlmostEqual(item["band_power_fs2"], expected**2, delta=1e-9)
        odd = 0.5 * np.cos(2 * np.pi * 31 * np.arange(63) / 63)
        item, = self.measure(odd, window="boxcar")["findings"]
        self.assertEqual(item["strongest_bin"]["bin"], 31)
        self.assertAlmostEqual(item["strongest_bin"]["peak_fs"], 0.5, delta=1e-9)
        self.assertAlmostEqual(item["band_power_fs2"], 0.125, delta=1e-9)

    def test_cropped_tone_change_crosses_reads_and_averages_in_linear_units(self):
        samples = np.full((58000, 3), 2.0)
        samples[48000:57600, 0] = 0
        samples[48000:52800, 2] = sine(1000)
        samples[52800:57600, 2] = sine(3000)
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        path = self.path.with_suffix(".json")
        with (
            local_output(path) as out,
            open_audio(self.path) as source,
            patch("audio_investigation._selection.block_frames", return_value=1337),
        ):
            result = spectrum(source.select(48000, 57600, [2, 0]), window_frames=2400,
                              hop_frames=2400, details=out)
        axis, *records = json.loads(path.read_text())["records"]
        self.assertEqual([
            (r["start_frame"], axis["frequency_hz"][np.argmax(r["density_fs2_hz"])])
            for r in records if r["kind"] == "slice" and r["source_index"] == 2
        ], [(48000, 1000), (50400, 1000), (52800, 3000), (55200, 3000)])
        changing, silent = result.summary()["findings"]
        self.assertEqual(silent["band_power_fs2"], 0)
        self.assertIsNone(silent["band_power_db"])
        self.assertEqual(silent["band_power_db_reason"], "zero_power")
        self.assertEqual(silent["lines"], [])
        self.assertIsNone(silent["background"]["density_db"])
        self.assertEqual({line["frequency_hz"] for line in changing["lines"]}, {1000, 3000})
        for line in changing["lines"]:
            self.assertEqual(line["prominent_slices"], 2)
            self.assertAlmostEqual(line["peak_fs"], math.sqrt(0.5), delta=1e-9)
        self.assertAlmostEqual(changing["band_power_fs2"], 0.5, delta=1e-9)

    def test_scaled_squares_and_unrepresentable_power(self):
        # At 0.5 Hz spacing the unweighted sum exceeds binary64 as well as
        # the raw squared DFT, even though the integrated power fits.
        huge, = self.measure(
            np.full(64, 1e154), rate=64, window="boxcar", window_frames=64, fft_frames=128,
        )["findings"]
        self.assertAlmostEqual(huge["band_power_fs2"] / 1e308, 1, delta=1e-12)
        for amplitude in (1e200, 1e-200):
            with self.assertRaises(AudioError) as caught:
                self.measure(np.full(64, amplitude), window="boxcar")
            self.assertEqual(caught.exception.code, "analysis_failed")

    def test_background_excludes_line_and_scales_as_power(self):
        noise = np.random.default_rng(243).normal(0, 0.01, 48000)
        mixed = noise + 0.5 * sine(1000, len(noise))
        clean, tone, doubled = self.measure(np.column_stack((noise, mixed, 2 * mixed)))["findings"]
        expected = 2 * 0.01**2 / 48000
        for item in (clean, tone):
            self.assertAlmostEqual(item["background"]["density_fs2_hz"] / expected, 1, delta=0.06)
        self.assertEqual(clean["lines"], [])
        line, = tone["lines"]
        self.assertEqual(line["frequency_hz"], 1000)
        self.assertEqual(line["prominent_slices"], 19)
        self.assertGreater(line["contrast_db"], 50)
        self.assertAlmostEqual(
            doubled["background"]["density_db"] - tone["background"]["density_db"],
            10 * math.log10(4), delta=0.05,
        )

    def test_decimal_edge_excludes_a_native_center_rounded_up_to_it(self):
        # 100/3 Hz is below the lower edge. With padding its nearest FFT
        # bin is inside the band, so the mask alone cannot exclude it.
        for fft, last in ((1323, 3), (2400, 5)):
            summary = self.measure(np.zeros(1323), rate=44100, fft_frames=fft,
                                   band_hz=(33.333333333333336, 100))
            support = summary["support"]
            self.assertEqual((support["first_bin"], support["last_bin"]), (2, last))
            self.assertEqual(summary["findings"][0]["background"]["included_native_bins"], 2)

    def test_padding_does_not_resolve_close_lines_or_invent_background_support(self):
        pair = 0.25 * (sine(1000) + sine(1005))
        for size in (4800, 19200):
            channel, = self.measure(pair, fft_frames=size)["findings"]
            peak, = channel["lines"]
            self.assertLessEqual(abs(peak["frequency_hz"] - 1000), 5)
        narrow, = self.measure(0.5 * sine(1000), fft_frames=19200, band_hz=(980, 1020))["findings"]
        self.assertEqual(narrow["lines"][0]["frequency_hz"], 1000)
        self.assertEqual(narrow["background"]["included_bins"], 0)
        # Odd padding leaves many interpolated bins but too few independent
        # centers after excluding the off-bin tone's lobe.
        off, = self.measure(sine(1004), fft_frames=19201, band_hz=(990, 1090))["findings"]
        line, = off["lines"]
        self.assertAlmostEqual(line["frequency_hz"], 1004, delta=1.25)
        self.assertGreater(off["background"]["included_bins"], 8)
        self.assertEqual(off["background"]["density_db_reason"], "insufficient_background_bins")

    def test_reference_orders_and_persistent_unrelated_line(self):
        tones = sum(0.2 * sine(f, 48000) for f in (500, 1000, 1500, 2130))
        item, = self.measure(tones, fundamental_hz=500)["findings"]
        lines = {line["frequency_hz"]: line for line in item["lines"]}
        for hz, order in ((500, 1), (1000, 2), (1500, 3)):
            match = lines[hz]["harmonic"]
            self.assertEqual(match["status"], "matched")
            self.assertEqual((match["order"], match["offset_hz"]), (order, 0))
            self.assertFalse(lines[hz]["interference_candidate"])
        other = lines[2130]
        self.assertEqual(other["harmonic"]["status"], "unmatched")
        self.assertTrue(other["interference_candidate"])
        self.assertEqual(other["prominent_slices"], 19)
        self.assertAlmostEqual(other["peak_fs"], 0.2, delta=1e-9)

    def test_fractional_first_null_is_inclusive_on_both_sides(self):
        phase = 2 * np.pi * np.arange(3 * 1323) / 1323
        samples = 0.25 * (np.sin(28 * phase) + np.sin(32 * phase))
        # Both lines are exactly 200/3 Hz from 1 kHz. A small shift
        # brings one inside the tolerance and puts the other outside.
        for target, statuses in ((1000, {28: "ambiguous", 32: "ambiguous"}),
                                 (1000.001, {28: "unmatched", 32: "matched"})):
            item, = self.measure(samples, rate=44100, window_frames=1323, hop_frames=1323,
                                 fundamental_hz=target, test_alias_hz=44100 - target)["findings"]
            lines = {line["bin"]: line for line in item["lines"]}
            self.assertEqual({k: line["harmonic"]["status"] for k, line in lines.items()}, statuses)
            self.assertEqual({k for k, line in lines.items() if line["interference_candidate"]},
                             {k for k, status in statuses.items() if status == "unmatched"})
            self.assertEqual({m["bin"] for m in item["alias"]["matches"]},
                             {k for k, status in statuses.items() if status != "unmatched"})
            self.assertEqual(item["alias"]["status"], statuses[32])

    def test_fold_considers_lines_beyond_the_summary_and_tests_a_matched_control(self):
        louder = sum(0.05 * sine(f) for f in range(500, 5500, 500))
        samples = np.column_stack((louder + 0.01 * sine(17000), 0.01 * sine(13000)))
        signal, control = self.measure(samples, test_alias_hz=31000)["findings"]
        self.assertEqual(signal["omitted_lines"], 1)
        self.assertNotIn(17000, [line["frequency_hz"] for line in signal["lines"]])
        alias = signal["alias"]
        self.assertEqual(alias["predicted_fold_hz"], 17000)
        self.assertEqual(alias["status"], "matched")
        self.assertEqual(alias["matches"][0]["frequency_hz"], 17000)
        self.assertEqual(control["alias"]["status"], "no_match")
        self.assertEqual(control["lines"][0]["frequency_hz"], 13000)

    def test_excluded_unsupported_and_ambiguous_fold(self):
        signal = sine(16980) + sine(17020)
        for options, status in (
            ({"band_hz": (1000, 14000)}, "outside_band"),
            ({"window_frames": 4801}, "insufficient_frames"),
            ({"fft_frames": 19200}, "ambiguous"),
        ):
            summary = self.measure(signal, test_alias_hz=31000, fundamental_hz=500, **options)
            item, = summary["findings"]
            self.assertEqual(item["alias"]["status"], status)
        self.assertEqual(len(item["lines"]), 2)
        for line in item["lines"]:
            self.assertEqual(line["harmonic"]["status"], "ambiguous")
        # One observed line also fits several orders of a low fundamental.
        item, = self.measure(sine(1000), fundamental_hz=10)["findings"]
        self.assertEqual(item["lines"][0]["harmonic"]["status"], "ambiguous")
