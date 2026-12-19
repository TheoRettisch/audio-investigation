from fractions import Fraction
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import (
    AudioError, RawPCM, compare, local_output, open_audio, paired_output, plot_comparison,
    render_comparison,
)


class ComparisonExports(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.left = self.root / "a.wav"
        self.right = self.root / "b.wav"
        self.paths = self.root / "first.wav", self.root / "second.wav"

    def test_reuse_checks_the_open_sources_and_pair_before_processing(self):
        sf.write(self.left, np.zeros(80), 48000)
        self.right.write_bytes(bytes(320))
        raw = RawPCM(48000, 2, "s16le", "interleaved")
        with open_audio(self.left) as x, open_audio(self.right, raw=raw) as y:
            result = compare(x.select(), y.select(), pairs=[(0, 1)])
        before = result.summary()
        with paired_output(*self.paths) as outputs, open_audio(self.left) as x:
            def reuse(y, pair):
                return render_comparison(x.select(), y.select(), result, view_pair=pair,
                                         excerpt_frames=(0, 80), outputs=outputs)

            with patch("audio_investigation._render.process", side_effect=AssertionError("rendered")):
                with open_audio(self.right, raw=raw) as y, self.assertRaisesRegex(AudioError, "not mapped"):
                    reuse(y, (0, 0))
                changed = RawPCM(44100, 2, "s16le", "interleaved")
                with open_audio(self.right, raw=changed) as y, self.assertRaises(AudioError) as caught:
                    reuse(y, (0, 1))
                self.assertEqual(caught.exception.code, "invalid_selection")
                self.assertIn("B:", caught.exception.message)
                self.right.write_bytes(b"\x01" * 320)
                with open_audio(self.right, raw=raw) as y, self.assertRaises(AudioError) as caught:
                    reuse(y, (0, 1))
                self.assertEqual(caught.exception.code, "invalid_selection")
                self.assertIn("B:", caught.exception.message)
        self.assertEqual(result.summary(), before)
        self.assertEqual(set(self.root.iterdir()), {self.left, self.right})

    def test_one_protective_gain_preserves_sign_and_level_despite_a_numerical_fit(self):
        data = np.array([1.25, -0.75, 0, 0.125])
        sf.write(self.left, data, 48000, subtype="DOUBLE")
        sf.write(self.right, -0.5 * data, 48000, subtype="DOUBLE")
        with paired_output(*self.paths) as outputs, open_audio(self.left) as x, open_audio(self.right) as y:
            a, b = x.select(), y.select()
            result = compare(a, b, match_gain=(0, 0, 0, 4))
            self.assertAlmostEqual(result.summary()["gain"]["factor"], 2)
            with self.assertRaisesRegex(AudioError, "gain_matched"):
                render_comparison(a, b, result, basis="gain_matched",
                                  outputs=outputs, excerpt_frames=(0, 4))
            with self.assertRaisesRegex(AudioError, "Cue"):
                render_comparison(a, b, result, cue_hz=17000, outputs=outputs, excerpt_frames=(0, 4))
            copies = render_comparison(a, b, result, outputs=outputs, excerpt_frames=(0, 4), rate_hz=48000)
            self.assertFalse(any(path.exists() for path in self.paths))
        report = copies.summary()
        self.assertEqual(report["comparison_id"], result.summary()["comparison_id"])
        ceiling = math.floor(0.99 * 32768)
        for side, path, scale in (("a", self.paths[0], 1), ("b", self.paths[1], -0.5)):
            render = report["renders"][side]
            gain, = (op for op in render["operations"] if op["op"] == "gain")
            self.assertEqual(gain["requested_linear"], 1)
            self.assertAlmostEqual(gain["protective_factor"], ceiling / (32768 * 1.25))
            words = sf.read(path, dtype="int16")[0]
            np.testing.assert_allclose(words, scale * data * ceiling / 1.25, atol=0.5, rtol=0)

    def test_pair_waits_for_source_close_and_rolls_back_a_late_conflict(self):
        sf.write(self.left, [0.25], 24000)
        sf.write(self.right, [0.125], 24000)
        first, second = self.paths
        for failure, code in (("source", "io_error"), ("destination", "invalid_render")):
            with (
                self.assertRaises(AudioError) as caught, paired_output(*self.paths) as outputs,
                open_audio(self.left) as x, open_audio(self.right) as y,
            ):
                a, b = x.select(), y.select()
                render_comparison(a, b, compare(a, b), outputs=outputs, excerpt_frames=(0, 1))
                if failure == "source":
                    sf.write(self.root / "replacement.wav", [0.5], 24000)
                    (self.root / "replacement.wav").replace(self.right)
                else:
                    second.write_bytes(b"another writer")
            self.assertEqual(caught.exception.code, code)
            self.assertFalse(first.exists())
            if failure == "source":
                self.assertEqual(set(self.root.iterdir()), {self.left, self.right})
        self.assertEqual(second.read_bytes(), b"another writer")
        self.assertEqual(set(self.root.iterdir()), {self.left, self.right, second})

    def test_matched_crops_round_inward_on_the_shifted_shared_boundaries(self):
        sf.write(self.left, np.zeros(4410), 44100)
        sf.write(self.right, np.zeros(4800), 48000)
        with paired_output(*self.paths) as outputs, open_audio(self.left) as x, open_audio(self.right) as y:
            a, b = x.select(441), y.select(960)
            result = compare(a, b, resample=True, lag_frames=1)
            copies = render_comparison(a, b, result, basis="aligned", outputs=outputs,
                                       excerpt_frames=(741, 1331))
        passage = copies.summary()["passage"]
        # A offsets 440 and 881 are one frame before multiples of 147.
        self.assertEqual(passage["a"]["actual_frames"], [881, 1322])
        self.assertEqual(passage["b"]["actual_frames"], [1440, 1920])
        self.assertEqual(passage["a"]["unavailable_prefix_frames_ratio"], [140, 1])
        self.assertEqual(passage["b"]["unavailable_prefix_frames_ratio"], [3200, 21])
        self.assertEqual(passage["b"]["unavailable_suffix_frames_ratio"], [480, 49])
        self.assertEqual([sf.info(path).frames for path in self.paths], [240, 240])

        with (
            paired_output(self.root / "x", self.root / "y") as outputs,
            open_audio(self.left) as x, open_audio(self.right) as y,
        ):
            missing = render_comparison(x.select(441), y.select(960), result, basis="aligned",
                                        outputs=outputs, excerpt_frames=(882, 1028))
        self.assertEqual(missing.summary()["reason"], "no_shared_frame_interval")
        self.assertEqual(set(self.root.iterdir()), {self.left, self.right, *self.paths})

    def test_waveform_keeps_source_peaks_and_unmatched_time_on_one_axis(self):
        a = np.zeros((96000, 3))
        b = np.zeros((120120, 2))
        a[:, 0] = b[:, 1] = 3  # selected decoys
        a[60000:60002, 2] = [1.25, -0.75]
        b[108120, 0] = 0.625
        sf.write(self.left, a, 48000, subtype="DOUBLE")
        sf.write(self.right, b, 48000, subtype="DOUBLE")
        with open_audio(self.left) as x, open_audio(self.right) as y:
            result = compare(x.select(48000, channels=[0, 2]), y.select(96000, channels=[1, 0]),
                             pairs=[(0, 1), (2, 0)], lag_frames=120)

        for basis, time, extent in (("original", 0.2525, [0, 1]), ("aligned", 0.25, [-0.0025, 1])):
            path = self.root / f"{basis}.png"
            with local_output(path) as output, open_audio(self.left) as x, open_audio(self.right) as y:
                view = plot_comparison(
                    x.select(48000, channels=[0, 2]), y.select(96000, channels=[1, 0]), result,
                    basis=basis, view_pair=(2, 0), kind="waveform", output=output,
                )
                self.assertFalse(path.exists())
            report = view.summary()
            self.assertTrue(path.is_file())
            self.assertEqual(report["elapsed_seconds"], extent)
            self.assertGreater(report["settings"]["limits_fs"][1], 1.25)
            left, right = report["panels"]["a"], report["panels"]["b"]
            self.assertEqual((left["min_fs"], left["max_fs"], right["max_fs"]), (-0.75, 1.25, 0.625))
            self.assertEqual(left["peak"]["elapsed_seconds"], 0.25)
            self.assertEqual(right["peak"]["elapsed_seconds"], time)
            self.assertEqual(left["peak"]["frames"], [60000, 60001])
            self.assertEqual(right["peak"]["frames"], [108120, 108121])
            if basis == "original":
                self.assertEqual(left["displayed_source"]["frames"], [48000, 96000])
                self.assertEqual(left["peak"]["column"], left["columns"] // 4)
            else:
                self.assertEqual(report["support"]["b"]["unmatched_prefix_frames"], [96000, 96120])
                self.assertEqual(left["displayed_source"]["frames"], [48000, 72000])

    def test_spectrogram_maps_final_short_hop_on_each_native_clock(self):
        for rate, path in ((44100, self.left), (48000, self.right)):
            # After 20 ms of silence, the last complete window contains exactly 100 cycles.
            t = np.arange(rate // 10) / rate
            data = np.r_[np.zeros(rate + rate // 50), 0.5 * np.sin(2 * np.pi * 1000 * t)]
            sf.write(path, data, rate, subtype="DOUBLE")
        with (
            local_output(self.root / "band.png") as out,
            open_audio(self.left) as x, open_audio(self.right) as y,
        ):
            a, b = x.select(44100), y.select(48000)
            report = plot_comparison(a, b, compare(a, b), kind="spectrogram", output=out).summary()
        self.assertEqual(report["settings"]["band_hz"], [0, 22050])
        for side, frames, hop in (("a", [44982, 49392], 882), ("b", [48960, 53760], 960)):
            panel = report["panels"][side]
            peak = panel["peak"]
            self.assertEqual(panel["grid_support"]["final_hop_frames"], hop)
            self.assertEqual((peak["frames"], peak["frequency_hz"]), (frames, 1000))
            self.assertEqual(panel["column_slice_edges"][peak["column"]:peak["column"] + 2], [1, 2])
            row = peak["row"]
            lo, hi = panel["row_bin_edges"][row:row + 2]
            self.assertTrue(lo <= 100 < hi)
            # A half-scale sine has 0.125 FS² power and a 100 ms Hann has 15 Hz ENBW.
            self.assertAlmostEqual(panel["max_density_db"], 10 * math.log10(0.125 / 15))

    def test_unsupported_views_never_substitute_an_image(self):
        sf.write(self.left, np.zeros(4800), 48000)
        sf.write(self.right, np.zeros(4799), 48000)
        for basis, kind, reason in (("original", "spectrogram", "insufficient_frames"),
                                    ("aligned", "waveform", "no_overlap")):
            with (
                local_output(self.root / "missing.png") as out,
                open_audio(self.left) as x, open_audio(self.right) as y,
            ):
                a, b = x.select(), y.select()
                result = compare(a, b, lag_frames=4799)
                view = plot_comparison(a, b, result, basis=basis, kind=kind, output=out)
            self.assertEqual(view.summary()["reason"], reason)
            self.assertNotIn("output", view.summary())
            self.assertEqual(set(self.root.iterdir()), {self.left, self.right})

    def test_comparison_detail_survives_reopen_but_waits_for_both_closes(self):
        for path in (self.left, self.right):
            sf.write(path, np.random.default_rng(42).normal(size=48000), 48000, subtype="DOUBLE")
        options = dict(timing="estimate", timing_model="fractional", max_lag_frames=8,
                       phase_coherence=True, band_hz=(1000, 1300))
        path = self.root / "detail.json"
        with local_output(path) as output, open_audio(self.left) as a, open_audio(self.right) as b:
            result = compare(a.select(), b.select(), details=output, **options)
            self.assertFalse(path.exists())
        detail = json.loads(path.read_text())
        self.assertEqual(detail["summary"], result.summary())
        windows = [r for r in detail["records"] if r["type"] == "timing_window"]
        bins = [r for r in detail["records"] if r["type"] == "phase_bin"]
        self.assertEqual([w["index"] for w in windows], list(range(24)))
        self.assertEqual([b["bin"] for b in bins], list(range(100, 131)))
        with local_output(self.root / "plot.png") as out, open_audio(self.left) as a, open_audio(self.right) as b:
            plain = compare(a.select(), b.select(), **options).summary()
            self.assertEqual(result.summary(), {**plain, "details": str(path)})
            plot_comparison(a.select(), b.select(), result, kind="waveform", output=out)
        failed = self.root / "failed.json"
        with (self.assertRaises(AudioError) as error, local_output(failed) as output,
              open_audio(self.left) as a, open_audio(self.right) as b):
            compare(a.select(), b.select(), details=output, **options)
            sf.write(self.root / "replacement.wav", [0.5], 48000)
            (self.root / "replacement.wav").replace(self.right)
        self.assertEqual(error.exception.code, "io_error")
        self.assertFalse(failed.exists())

    def test_corrected_plots_reuse_timing_and_map_the_last_short_hop(self):
        k = np.arange(12000)
        for path, delay, marker, gain in ((self.left, 0, 9000, 1), (self.right, .5, 9025, .5)):
            rng = np.random.default_rng(42)
            pilot = sum(np.sin((k - delay) * f) for f in rng.uniform(.15, 2, 32)) / 64
            target = np.full(len(k), .125)
            target[marker] = .9
            sf.write(path, np.column_stack((pilot, gain * target)), 48000, subtype="DOUBLE")
        options = dict(timing_model="fractional", max_lag_frames=8,
                       reference=((0, 0, 12000), (0, 0, 12000)))
        with open_audio(self.left) as a, open_audio(self.right) as b:
            x, y = a.select(channels=[1]), b.select(channels=[1])
            result = compare(x, y, timing="align", match_gain=(1, 1, 500, 3000), **options)
            estimate = compare(x, y, timing="estimate", **options)

        def plot(parent, kind, basis="corrected"):
            with (local_output(self.root / f"{kind}.png") as out,
                  open_audio(self.left) as a, open_audio(self.right) as b):
                return plot_comparison(a.select(channels=[1]), b.select(channels=[1]), parent,
                                       kind=kind, basis=basis, output=out).summary()

        with paired_output(*self.paths) as output, open_audio(self.left) as a, open_audio(self.right) as b:
            with self.assertRaisesRegex(AudioError, "corrected") as error:
                render_comparison(a.select(channels=[1]), b.select(channels=[1]), result, basis="corrected",
                                  outputs=output, excerpt_frames=(500, 3000))
            self.assertEqual(error.exception.code, "invalid_analysis")
        self.assertFalse(any(path.exists() for path in self.paths))
        self.assertEqual(plot(estimate, "waveform")["status"], "unavailable")
        self.assertFalse((self.root / "waveform.png").exists())
        changed = result.summary()
        changed["views"]["corrected"]["support"]["b"]["paired_frames"][1] -= 1
        with self.assertRaisesRegex(AudioError, "Inconsistent corrected"):
            plot(type(result)(json.dumps(changed)), "waveform")
        panels = plot(result, "waveform", "gain_matched")["panels"]
        self.assertEqual(panels["a"]["peak"]["grid_frame"], 9000)
        self.assertIn(panels["b"]["peak"]["grid_frame"], (9024, 9025))
        self.assertAlmostEqual(panels["b"]["gain_linear"], 2)
        report = plot(result, "spectrogram")
        self.assertEqual(report["settings"]["band_hz"][1], 20400)
        last = report["panels"]["b"]["last_column"]
        self.assertEqual(last["paired_sources"]["a"]["frames"], [7136, 11936])
        right = last["paired_sources"]["b"]
        self.assertEqual(Fraction(*right["stop_frame_ratio"]), Fraction("11936.5"))
        self.assertEqual(right["filter_frames"], [7073, 12000])
        self.assertEqual(report["panels"]["b"]["grid_support"]["final_hop_frames"], 2272)
        (self.root / "waveform.png").unlink()
        sf.write(self.right, np.zeros((12000, 2)), 48000)
        with self.assertRaisesRegex(AudioError, "B:"):
            plot(result, "waveform")
        self.assertFalse((self.root / "waveform.png").exists())
