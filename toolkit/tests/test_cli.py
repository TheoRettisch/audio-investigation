from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import soundfile as sf

from audio_investigation import (
    AudioError, RawPCM, analyze, compare, detect_events, local_output, open_audio, plot, render, spectrum,
)
from audio_investigation._cli import main
from audio_investigation._results import strict_json


class RecordingCommands(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "capture.bin"
        self.stdout = self.enterContext(redirect_stdout(StringIO()))
        self.stderr = self.enterContext(redirect_stderr(StringIO()))

    def test_experiment_binds_supplied_raw_crop_and_waits_for_publication(self):
        from audio_investigation import generate_stimuli

        words = np.arange(60, dtype="<i2").reshape(20, 3)
        words.tofile(self.path)
        raw = RawPCM(44100, 3, "s16le", "interleaved")
        with open_audio(self.path, raw=raw) as src:
            view = src.select(4, 17, [2, 0]).summary()
        recipe = dict(schema_version=1, control=dict(kind="recording", input=view),
                      variants=[dict(id="gap", kind="mute", channels=[1], start=3, stop=5)])
        request = self.path.with_suffix(".json")
        request.write_text(json.dumps(recipe))
        dest = self.path.parent / "cli"
        args = ["experiment", "generate", "--recipe", str(request), "--output-dir", str(dest),
                "--source", str(self.path), "--raw-rate-hz", "44100", "--raw-channels", "3",
                "--raw-format", "s16le", "--raw-layout", "interleaved"]
        self.assertEqual(main(args), 0, self.stderr.getvalue())
        expected = words[4:17, [2, 0]] / 32768
        expected[3:5, 1] = 0
        data, rate = sf.read(dest / "variant-001.wav")
        self.assertEqual(rate, 44100)
        np.testing.assert_array_equal(data, expected)
        python = generate_stimuli(recipe, dest.with_name("python"), source=self.path, raw=raw)
        self.assertEqual(json.loads(self.stdout.getvalue())["manifest_fingerprint"],
                         python["manifest_fingerprint"])
        self.stdout.seek(0)
        self.stdout.truncate()
        args[5] = str(dest.with_name("failed"))
        with patch("os.link", side_effect=OSError("cannot publish")):
            self.assertEqual(main(args), 1)
        self.assertEqual(json.loads(self.stderr.getvalue())["code"], "io_error")
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertFalse(Path(args[5]).exists())

    def test_compare_maps_asymmetric_crops_before_matching_python(self):
        left = self.path.with_suffix(".wav")
        a = np.zeros((96001, 3), dtype="<i2")
        b = np.zeros((144121, 2), dtype="<i2")
        a[60000, 2] = b[108120, 0] = 8192
        a[50000, 0] = a[47999, 2] = b[99000, 1] = b[144120, 0] = 30000
        sf.write(left, a, 48000)
        self.path.write_bytes(b.tobytes())
        status = main([
            "compare", str(left), str(self.path),
            "--a-start-frame", "48000", "--a-stop-frame", "96000", "--a-channels", "2,0",
            "--b-start-frame", "96000", "--b-stop-frame", "144120", "--b-channels", "0",
            "--b-raw-rate-hz", "48000", "--b-raw-channels", "2",
            "--b-raw-format", "s16le", "--b-raw-layout", "interleaved",
            "--pair", "2", "0", "--lag-frames", "120",
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        self.assertEqual(self.stderr.getvalue(), "")
        summary = json.loads(self.stdout.getvalue())
        original, = summary["views"]["original"]["pairs"]
        shifted, = summary["views"]["aligned"]["pairs"]
        self.assertEqual(original["source_indices"], [2, 0])
        self.assertEqual(original["residual"]["extremum"], {
            "a_frames": [60000, 60001], "b_frames": [108000, 108001], "signed_fs": 0.25,
        })
        self.assertEqual(shifted["pair_count"], 48000)
        self.assertEqual(shifted["residual"]["rms_fs"], 0)
        raw = RawPCM(48000, 2, "s16le", "interleaved")
        with open_audio(left) as first, open_audio(self.path, raw=raw) as second:
            expected = compare(first.select(48000, 96000, [2, 0]), second.select(96000, 144120, [0]),
                               pairs=[(2, 0)], lag_frames=120)
        self.assertEqual(summary, expected.summary())
        self.assertEqual(set(left.parent.iterdir()), {left, self.path})

    def test_compare_drift_binds_reference_and_reordered_raw_pair_before_parity(self):
        left = self.path.with_suffix(".wav")
        rows = np.arange(12000)
        def channels(k):
            rng = np.random.default_rng(42)
            pilot = sum(np.sin(f * k) for f in rng.uniform(.2, 2, 32)) * 500
            return np.column_stack((pilot, 8000 * np.sin(k * np.pi / 4), 5000 * np.cos(k))).astype("<i2")

        a, b = channels(rows), channels((rows - 1.5) / 1.00005)
        sf.write(left, np.pad(a[:, [2, 0, 1]], ((101, 2), (0, 0))), 8000)
        np.pad(b[:, [1, 2, 0]], ((73, 4), (0, 0))).tofile(self.path)
        args = [
            "compare", str(left), str(self.path), "--a-channels", "2,0", "--b-channels", "1,0",
            "--a-start-frame", "101", "--a-stop-frame", "12101",
            "--b-start-frame", "73", "--b-stop-frame", "12073",
            "--b-raw-rate-hz", "8000", "--b-raw-channels", "3",
            "--b-raw-format", "s16le", "--b-raw-layout", "interleaved",
            "--pair", "2", "0", "--pair", "0", "1", "--align", "--timing-model", "drift",
            "--max-lag-frames", "6", "--max-drift-ppm", "100",
            "--reference", "1", "121", "12081", "2", "83", "12043",
            "--phase-coherence", "--band-hz", "999", "1001", "--window-ms", "80",
        ]
        detail = self.path.with_suffix(".json")
        self.assertEqual(main([*args, "--details", str(detail)]), 0, self.stderr.getvalue())
        s = json.loads(self.stdout.getvalue())
        for side, start, order in (("a", 101, [2, 0]), ("b", 73, [1, 0])):
            selection = s["inputs"][side]["input"]["selection"]
            self.assertEqual(selection["channels"], order)
            self.assertEqual([selection["start_frame"], selection["stop_frame"]], [start, start + 12000])
        self.assertEqual(s["settings"]["reference"], [[1, 121, 12081], [2, 83, 12043]])
        self.assertAlmostEqual(s["timing"]["applied_model"]["drift_ppm"], 50, delta=.5)
        self.assertAlmostEqual(s["timing"]["applied_model"]["offset_frames"], 1.5, delta=.05)
        basis = s["phase_coherence"]["bases"]["corrected"]
        self.assertEqual(basis["timing"], "drift")
        self.assertEqual(basis["support"]["window_frames"], 640)
        self.assertEqual([p["source_indices"] for p in basis["pairs"]], [[2, 0], [0, 1]])
        self.assertAlmostEqual(basis["pairs"][0]["bins"][0]["phase_degrees"], 0, delta=.1)
        self.assertEqual(json.loads(detail.read_text())["summary"], s)
        raw = RawPCM(8000, 3, "s16le", "interleaved")
        with open_audio(left) as x, open_audio(self.path, raw=raw) as y:
            expected = compare(x.select(101, 12101, [2, 0]), y.select(73, 12073, [1, 0]),
                               pairs=[(2, 0), (0, 1)], timing="align", timing_model="drift",
                               max_lag_frames=6, max_drift_ppm=100,
                               reference=((1, 121, 12081), (2, 83, 12043)),
                               phase_coherence=True, band_hz=(999, 1001), window_ms=80)
        self.assertEqual(s, {**expected.summary(), "details": str(detail)})

    def test_compare_invalid_detail_and_export_requests_publish_nothing(self):
        sf.write(self.path, np.zeros(4800), 48000, format="WAV")
        detail = self.path.with_suffix(".json")
        output = self.path.with_suffix(".png")
        for options in ([], ["--align", "--timing-model", "drift", "--max-lag-frames", "10"],
                        ["--phase-coherence", "--plot", "waveform", "--output", str(output)],
                        ["--phase-coherence", "--excerpts", "a.wav", "b.wav", "--excerpt-frames", "0", "100"]):
            self.stderr.seek(0)
            self.stderr.truncate()
            self.assertEqual(main(["compare", str(self.path), str(self.path),
                                   "--details", str(detail), *options]), 1)
            self.assertEqual(self.stdout.getvalue(), "")
            self.assertEqual(json.loads(self.stderr.getvalue())["code"], "invalid_analysis")
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_compare_uses_independent_reference_for_events_and_matched_export(self):
        a = np.zeros((6000, 3), dtype="<i2")
        b = np.zeros((8020, 2), dtype="<i2")
        a[:2000, 1] = b[2020:4020, 1] = np.random.default_rng(42).integers(-8000, 8000, 2000)
        a[3000, 2], b[5032, 0] = 8192, -4096
        left, right = self.path.with_name("a.wav"), self.path.with_name("b.wav")
        sf.write(left, a, 48000)
        sf.write(right, b, 48000)
        first, second = self.path.with_name("one.wav"), self.path.with_name("two.wav")
        status = main([
            "compare", str(left), str(right), "--a-start-frame", "2000", "--b-start-frame", "4000",
            "--pair", "0", "1", "--pair", "2", "0", "--align", "--max-lag-frames", "40",
            "--reference", "1", "0", "2000", "1", "2000", "4020",
            "--match-gain", "2", "0", "2500", "3500", "--events", "--event-tolerance-ms", "0.5",
            "--limit", "2", "--spectrum", "--band-hz", "600", "1200", "--window-ms", "25",
            "--excerpts", str(first), str(second), "--excerpt-frames", "2800", "3200",
            "--view-pair", "2", "0", "--basis", "aligned", "--rate-hz", "48000",
            "--gain", "1.5", "--cue-hz", "17000",
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        summary = json.loads(self.stdout.getvalue())
        self.assertEqual(summary["timing"]["applied_lag_frames"], 20)
        self.assertEqual(summary["gain"]["factor"], 2)
        self.assertEqual(summary["settings"]["window_frames"], {"a": 1200, "b": 1200})
        self.assertEqual(summary["settings"]["band_hz"], [600, 1200])
        self.assertEqual(summary["settings"]["limit"], 2)
        self.assertEqual(summary["events"]["tolerance_seconds_ratio"], [1, 2000])
        export = summary["export"]
        self.assertEqual(export["comparison_id"], summary["comparison_id"])
        self.assertEqual(export["passage"]["b"]["actual_frames"], [4820, 5220])
        self.assertEqual(export["settings"]["cue_hz"], 17000)
        self.assertEqual(set(left.parent.iterdir()), {left, right, first, second})
        for path, index, value in ((first, 200, 12288), (second, 212, -6144)):
            samples, rate = sf.read(path, dtype="int16")
            self.assertEqual((rate, len(samples), samples[index]), (48000, 400, value))

    def test_compare_withholds_ambiguous_aligned_plot(self):
        sf.write(self.path, np.tile([0.25, 0., -0.25, 0.], 300), 48000, format="WAV")
        out = self.path.with_suffix(".png")
        status = main([
            "compare", str(self.path), str(self.path), "--align", "--max-lag-frames", "12",
            "--plot", "waveform", "--basis", "aligned", "--output", str(out),
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        summary = json.loads(self.stdout.getvalue())
        self.assertEqual(summary["timing"]["status"], "ambiguous")
        self.assertIsNone(summary["timing"]["applied_lag_frames"])
        self.assertEqual(summary["views"]["original"]["pairs"][0]["pair_count"], 1200)
        self.assertEqual(summary["export"]["status"], "unavailable")
        self.assertEqual(summary["export"]["reason"], "tied_peak")
        self.assertEqual(list(out.parent.iterdir()), [self.path])

    def test_compare_rejects_repeated_mapping(self):
        sf.write(self.path, [[0., 0.]], 48000, format="WAV")
        status = main(["compare", str(self.path), str(self.path), "--pair", "1", "0", "--pair", "1", "1"])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        error = json.loads(self.stderr.getvalue())
        self.assertEqual(error["code"], "invalid_analysis")
        self.assertIn("A channel 1 is repeated", error["message"])

    def test_compare_labels_invalid_b_beyond_crop(self):
        left = self.path.with_suffix(".wav")
        sf.write(left, [0.25], 48000)
        sf.write(self.path, [0.25, math.nan], 48000, format="WAV", subtype="FLOAT")
        status = main(["compare", str(left), str(self.path), "--b-stop-frame", "1"])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        error = json.loads(self.stderr.getvalue())
        self.assertEqual(error["code"], "invalid_data")
        self.assertTrue(error["message"].startswith("B: "))

    def test_compare_incomplete_pair_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as caught:
            main(["compare", "a", "b", "--pair", "1"])
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertIn("usage:", self.stderr.getvalue())
        self.assertIn("--pair", self.stderr.getvalue())

    def test_raw_selection_matches_python_summary(self):
        self.path.write_bytes(bytes(13 * 3 * 3))
        raw = RawPCM(48000, 3, "s24le", "interleaved")
        with open_audio(self.path, raw=raw) as source:
            expected = source.select(start_frame=7, stop_frame=11, channels=[2, 0]).summary()

        status = main([
            "inspect", str(self.path),
            "--raw-rate-hz", "48000", "--raw-channels", "3",
            "--raw-format", "s24le", "--raw-layout", "interleaved",
            "--start-frame", "7", "--stop-frame", "11", "--channels", "2,0",
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        self.assertEqual(self.stderr.getvalue(), "")
        summary = json.loads(self.stdout.getvalue())
        selected = summary["selection"]
        self.assertEqual((selected["start_frame"], selected["stop_frame"]), (7, 11))
        self.assertEqual(selected["frame_count"], 4)
        self.assertEqual(selected["channels"], [2, 0])
        self.assertEqual(summary, expected)

    def test_analyze_binds_raw_crop_and_order_before_measuring(self):
        words = np.full((13, 3), 30000, dtype="<i2")
        words[7:11, 2] = [0, 8192, 0, -8192]
        words[7:11, 0] = [-16384, -16384, 16384, 16384]
        self.path.write_bytes(words.tobytes())
        status = main([
            "analyze", str(self.path),
            "--raw-rate-hz", "48000", "--raw-channels", "3",
            "--raw-format", "s16le", "--raw-layout", "interleaved",
            "--start-frame", "7", "--stop-frame", "11", "--channels", "2,0",
            "--quiet-dbfs", "-50",
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        self.assertEqual(self.stderr.getvalue(), "")
        summary = json.loads(self.stdout.getvalue())
        view = summary["input"]["selection"]
        self.assertEqual((view["start_frame"], view["stop_frame"], view["frame_count"]), (7, 11, 4))
        self.assertEqual(view["channels"], [2, 0])
        self.assertEqual(summary["source_duration_seconds"], 13 / 48000)
        self.assertEqual(summary["selected_duration_seconds"], 4 / 48000)
        self.assertEqual(summary["input"]["units"]["full_scale_reference"], 32768)
        self.assertEqual(summary["method"]["amplitude"], "linear FS")
        self.assertIn("dBFS", summary["method"]["level"])
        first, second = summary["channels"]
        self.assertEqual((first["source_index"], second["source_index"]), (2, 0))
        self.assertEqual((first["peak_fs"], second["peak_fs"]), (0.25, 0.5))
        self.assertAlmostEqual(first["rms_dbfs"], -10 * math.log10(32), delta=1e-6)
        self.assertAlmostEqual(second["rms_dbfs"], -10 * math.log10(4), delta=1e-6)
        pair = summary["pairs"][0]
        self.assertEqual(pair["source_indices"], [2, 0])
        self.assertAlmostEqual(pair["rms_difference_db"], -10 * math.log10(8), delta=1e-6)
        self.assertEqual(summary["rms_windows"]["quiet_dbfs"], -50)
        self.assertEqual(first["quiet_window_count_reason"], "too_short")
        with open_audio(self.path, raw=RawPCM(48000, 3, "s16le", "interleaved")) as source:
            expected = analyze(source.select(7, 11, [2, 0]), quiet_dbfs=-50)
        self.assertEqual(summary, expected.summary())

    def test_analyze_weights_by_source_index_and_exports_the_same_summary(self):
        tone = np.sin(2 * np.pi * 997 * np.arange(48000) / 48000)
        words = np.zeros((48000, 4), dtype="<i2")
        words[:, 0] = np.rint(16384 * tone)
        words[:, 2] = np.rint(8192 * tone)
        self.path.write_bytes(words.tobytes())
        output = self.path.with_suffix(".json")
        status = main([
            "analyze", str(self.path),
            "--raw-rate-hz", "48000", "--raw-channels", "4",
            "--raw-format", "s16le", "--raw-layout", "interleaved",
            "--channels", "2,0", "--loudness-weights", "0=1,2=1.41", "--details", str(output),
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        self.assertEqual(self.stderr.getvalue(), "")
        summary = json.loads(self.stdout.getvalue())
        self.assertEqual(summary["input"]["source"]["channel_roles"], [None] * 4)
        meter = summary["loudness"]
        self.assertEqual(
            [(c["source_index"], c["power_weight"], c["basis"]) for c in meter["channels"]],
            [(2, 1.41, "caller"), (0, 1, "caller")],
        )
        self.assertAlmostEqual(meter["integrated_lufs"], -7.72, delta=0.1)
        with open_audio(self.path, raw=RawPCM(48000, 4, "s16le", "interleaved")) as source:
            expected = analyze(source.select(channels=[2, 0]), loudness_weights=[(0, 1), (2, 1.41)])
        self.assertEqual(summary, {**expected.summary(), "details": str(output)})
        self.assertEqual(json.loads(output.read_text())["summary"], summary)

    def test_events_use_original_indices_and_forward_detection_settings(self):
        samples = np.zeros((76801, 3), dtype="<i2")
        samples[48000:76800, 0] = np.arange(28800)
        samples[61000:76800, 0] += 3
        samples[60000, 2] = 24576
        samples[60100, 1] = samples[76800, 2] = 32767
        self.path.write_bytes(samples.tobytes())
        output = self.path.with_suffix(".json")
        status = main([
            "events", str(self.path), "--raw-rate-hz", "48000", "--raw-channels", "3",
            "--raw-format", "s16le", "--raw-layout", "interleaved", "--channels", "2,0",
            "--start-frame", "48000", "--stop-frame", "76800", "--counter-channel", "0",
            "--limit", "1", "--drop-db", "25", "--transient-db", "21",
            "--min-gap-frames", "80", "--repeat-frames", "32", "64", "--details", str(output),
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        summary = json.loads(self.stdout.getvalue())
        skip, = summary["findings"]["candidates"]
        self.assertEqual((skip["source_index"], skip["anchor_frame"], skip["evidence"]["missing_count"]),
                         (0, 61000, 3))
        detail = json.loads(output.read_text())
        impulse, = [h for h in detail["records"] if h["category"] == "impulse"]
        self.assertEqual((impulse["source_index"], impulse["anchor_frame"], impulse["evidence"]["peak_fs"]),
                         (2, 60000, 0.75))
        with open_audio(self.path, raw=RawPCM(48000, 3, "s16le", "interleaved")) as source:
            expected = detect_events(
                source.select(48000, 76800, [2, 0]), counter_channel=0, limit=1,
                transient_db=21, drop_db=25, min_gap_frames=80, repeat_frames=[32, 64],
            )
        self.assertEqual(summary, {**expected.summary(), "details": str(output)})
        self.assertEqual(set(output.parent.iterdir()), {self.path, output})

    def test_events_reject_unselected_counter_even_on_one_frame(self):
        sf.write(self.path, np.zeros((1, 3)), 48000, format="WAV", subtype="PCM_16")
        self.assert_analysis_error("invalid_analysis", "--channels", "2,0", "--counter-channel", "1",
                                   command="events")

    def test_spectrum_selects_a_high_band_and_streams_the_last_short_hop(self):
        time = np.arange(9650) / 48000
        samples = np.ones((58000, 3), dtype="<f8")
        samples[48000:57650, 1] = (
            0.5 * np.sin(2 * np.pi * 17000 * time) + 0.8 * np.sin(2 * np.pi * 13000 * time)
        )
        self.path.write_bytes(samples.tobytes())
        output = self.path.with_suffix(".json")
        status = main([
            "spectrum", str(self.path),
            "--raw-rate-hz", "48000", "--raw-channels", "3",
            "--raw-format", "f64le", "--raw-layout", "interleaved",
            "--start-frame", "48000", "--stop-frame", "57650", "--channels", "1",
            "--window", "boxcar", "--window-frames", "2400", "--hop-frames", "2400",
            "--fft-frames", "4800", "--band-hz", "16000", "18000",
            "--fundamental-hz", "1000", "--test-alias-hz", "31000", "--details", str(output),
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        summary = json.loads(self.stdout.getvalue())
        item, = summary["findings"]
        self.assertEqual(item["source_index"], 1)
        self.assertEqual(item["strongest_bin"]["frequency_hz"], 17000)
        self.assertAlmostEqual(item["strongest_bin"]["density_fs2_hz"], 0.125 / 20, delta=1e-9)
        self.assertEqual(item["lines"][0]["harmonic"]["order"], 17)
        self.assertEqual(item["alias"]["status"], "matched")
        support = summary["support"]
        self.assertEqual((support["first_hz"], support["last_hz"]), (16000, 18000))
        self.assertEqual((support["slice_count"], support["final_hop_frames"]), (5, 50))
        self.assertEqual(support["final_overlap_frames"], 2350)
        detail = json.loads(output.read_text())
        self.assertEqual(detail["summary"], summary)
        axis, *slices, aggregate = detail["records"]
        self.assertEqual(axis["frequency_hz"], list(range(16000, 18001, 10)))
        self.assertEqual([row["start_frame"] for row in slices], [48000, 50400, 52800, 55200, 55250])
        for row in slices:
            self.assertEqual(row["source_index"], 1)
            self.assertEqual(row["stop_frame"] - row["start_frame"], 2400)
            self.assertEqual(row["center_frame"], row["start_frame"] + 1200)
            self.assertAlmostEqual(row["peak_fs"][100], 0.5, delta=1e-9)
        self.assertEqual(aggregate["prominent_slices"][100], 5)
        self.assertIn([1698, 1703], aggregate["background_excluded_bin_ranges"])
        with open_audio(self.path, raw=RawPCM(48000, 3, "f64le", "interleaved")) as source:
            expected = spectrum(
                source.select(48000, 57650, [1]), window="boxcar", window_frames=2400,
                hop_frames=2400, fft_frames=4800, band_hz=(16000, 18000),
                fundamental_hz=1000, test_alias_hz=31000,
            )
        self.assertEqual(summary, {**expected.summary(), "details": str(output)})
        self.assertEqual(set(output.parent.iterdir()), {self.path, output})

    def test_plot_forwards_the_raw_selection_and_spectral_grid_to_a_new_png(self):
        samples = np.zeros((1600, 3), dtype="<f8")
        samples[960:1440, 2] = 0.5 * np.sin(2 * np.pi * 17000 * np.arange(480) / 48000)
        samples[:, 0] = 0.8 * np.sin(2 * np.pi * 13000 * np.arange(1600) / 48000)
        self.path.write_bytes(samples.tobytes())
        output = self.path.with_suffix(".png")
        status = main([
            "plot", str(self.path), "--kind", "spectrogram", "--output", str(output),
            "--raw-rate-hz", "48000", "--raw-channels", "3",
            "--raw-format", "f64le", "--raw-layout", "interleaved",
            "--start-frame", "480", "--stop-frame", "1440", "--channels", "2,0",
            "--window", "boxcar", "--window-frames", "480", "--hop-frames", "480",
            "--fft-frames", "960", "--band-hz", "16000", "18000",
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        summary = json.loads(self.stdout.getvalue())
        tone, control = summary["findings"]
        self.assertEqual((tone["source_index"], control["source_index"]), (2, 0))
        self.assertEqual((tone["peak"]["start_frame"], tone["peak"]["bin"]), (960, 340))
        self.assertAlmostEqual(tone["max_density_fs2_hz"], 0.125 / 100, delta=1e-9)
        self.assertLess(control["max_density_fs2_hz"], 1e-6)
        self.assertEqual(set(output.parent.iterdir()), {self.path, output})
        with Image.open(output) as png:
            self.assertEqual(png.format, "PNG")
            settings = summary["settings"]
            self.assertEqual(png.size, (settings["width_pixels"], settings["height_pixels"]))
            png.verify()
        with (
            local_output(self.path.with_suffix(".ref.png")) as out,
            open_audio(self.path, raw=RawPCM(48000, 3, "f64le", "interleaved")) as source,
        ):
            expected = plot(
                source.select(480, 1440, [2, 0]), kind="spectrogram", output=out,
                window="boxcar", window_frames=480, hop_frames=480, fft_frames=960,
                band_hz=(16000, 18000),
            )
        self.assertEqual(summary, {**expected.summary(), "output": str(output)})

    def test_plot_encoder_failure_discards_partial_png_and_stdout(self):
        sf.write(self.path, [0.25], 48000, format="WAV")

        def fail_save(stream):
            stream.write(b"partial image")
            raise OSError("no space for PNG")

        with patch("matplotlib.backends.backend_agg.FigureCanvasAgg.print_png", side_effect=fail_save):
            message = self.assert_analysis_error("io_error", "--kind", "waveform", command="plot")
        self.assertIn("no space for PNG", message)

    def test_waveform_rejects_even_the_default_spectral_window(self):
        sf.write(self.path, [0.25], 48000, format="WAV")
        self.assert_analysis_error("invalid_analysis", "--kind", "waveform", "--window", "hann",
                                   command="plot")

    def assert_analysis_error(self, code, *options, command="analyze"):
        flag, suffix = ("--output", ".png") if command == "plot" else ("--details", ".json")
        output = self.path.with_suffix(suffix)
        status = main([command, str(self.path), flag, str(output), *options])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        error = json.loads(self.stderr.getvalue())
        self.assertEqual(error["code"], code)
        self.assertTrue(error["message"])
        self.assertEqual(list(output.parent.iterdir()), [self.path])
        return error["message"]

    def test_spectrum_late_numerical_failure_discards_streamed_detail(self):
        samples = np.repeat([0.5, 1e200], 4800)
        sf.write(self.path, samples, 48000, format="WAV", subtype="DOUBLE")
        self.assert_analysis_error("analysis_failed", "--hop-frames", "4800", command="spectrum")

    def test_analyze_rejects_repeated_weight_even_on_a_short_solo(self):
        sf.write(self.path, [0.25], 48000, format="WAV")
        self.assert_analysis_error("invalid_analysis", "--loudness-weights", "0=1,0=1.41")

    def test_negative_infinity_is_an_invalid_threshold(self):
        sf.write(self.path, [0.25], 48000, format="WAV")
        self.assert_analysis_error("invalid_analysis", "--quiet-dbfs", "-inf")

    def test_analyze_rank_allocation_failure_withholds_all_results(self):
        sf.write(self.path, np.zeros(48000), 48000, format="WAV")
        empty = np.empty

        def fail_rank(shape, *args, **kwargs):
            # Ten RMS windows, seven loudness blocks. Only ranking asks
            # for a single row of ten values after the scan.
            if shape == (10,):
                raise MemoryError
            return empty(shape, *args, **kwargs)

        with patch("numpy.empty", fail_rank):
            message = self.assert_analysis_error("resource_exhausted")
        self.assertIn("percentile", message)
        self.assertIn("free memory", message)

    def test_analyze_validates_beyond_the_requested_crop(self):
        sf.write(self.path, [0.25, math.nan], 48000, format="WAV", subtype="FLOAT")
        self.assert_analysis_error("invalid_data", "--stop-frame", "1")

    def test_analyze_publication_failure_withholds_summary(self):
        sf.write(self.path, [0.25], 48000, format="WAV")
        with patch("os.link", side_effect=OSError("storage failure")):
            message = self.assert_analysis_error("io_error")
        self.assertIn("storage failure", message)

    def publish_with_failed_cleanup(self, command, flag, output):
        sf.write(self.path, [0.25], 48000, format="WAV")
        with (
            patch("os.unlink", side_effect=PermissionError("cleanup denied")),
            self.assertLogs("audio_investigation", level="WARNING") as warnings,
        ):
            status = main([command, str(self.path), flag, str(output)])
            self.assertEqual(status, 0, self.stderr.getvalue())

        leftover, = set(output.parent.iterdir()) - {self.path, output}
        self.assertTrue(leftover.samefile(output))
        self.assertIn(str(leftover), warnings.output[0])
        return json.loads(self.stdout.getvalue())

    def test_analyze_cleanup_failure_after_publication_keeps_success(self):
        output = self.path.with_suffix(".json")
        summary = self.publish_with_failed_cleanup("analyze", "--details", output)
        self.assertEqual(summary["details"], str(output))
        self.assertEqual(json.loads(output.read_text())["summary"], summary)

    def test_invalid_channel_preserves_python_error(self):
        sf.write(self.path, [[0.0, 0.0]], 48000, format="WAV")
        with open_audio(self.path) as source:
            with self.assertRaises(AudioError) as caught:
                source.select(channels=[3])
        error = caught.exception
        self.assertEqual(error.code, "invalid_selection")

        status = main(["inspect", str(self.path), "--channels", "3"])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(
            json.loads(self.stderr.getvalue()), {"code": error.code, "message": error.message}
        )

    def test_render_forwards_raw_selection_and_transform(self):
        samples = np.zeros((4800, 3), dtype="<i2")
        samples[2400] = [4000, 9000, -16000]
        self.path.write_bytes(samples.tobytes())
        output = self.path.with_suffix(".wav")
        reference = self.path.with_suffix(".ref")
        with open_audio(self.path, raw=RawPCM(48000, 3, "s16le", "interleaved")) as source:
            expected = render(
                source.select(1200, 3600, [2, 0]), reference, mix=[0.5, -0.25],
                rate_hz=16000, speed=0.5, gain=1.5, leading_frames=200, trailing_frames=40,
                band_hz=(16500, 17500), shift_hz=-15000,
            )
        status = main([
            "render", str(self.path), "--output", str(output),
            "--raw-rate-hz", "48000", "--raw-channels", "3",
            "--raw-format", "s16le", "--raw-layout", "interleaved",
            "--start-frame", "1200", "--stop-frame", "3600", "--channels", "2,0",
            "--weights", "0.5", "-0.25", "--rate-hz", "16000", "--speed", "0.5",
            "--gain", "1.5", "--leading-frames", "200", "--trailing-frames", "40",
            "--band-hz", "16500", "17500", "--shift-hz", "-15000",
        ])
        self.assertEqual(status, 0, self.stderr.getvalue())
        expected["output"]["path"] = str(output)
        self.assertEqual(json.loads(self.stdout.getvalue()), expected)
        self.assertEqual(output.read_bytes(), reference.read_bytes())
        audio, rate = sf.read(output)
        self.assertEqual((rate, len(audio)), (16000, 1840))
        self.assertEqual(np.argmin(audio), 1000)

    def test_render_discards_staged_wav_when_source_changes_before_close(self):
        output = self.path.with_suffix(".wav")
        sf.write(self.path, [0.125], 48000, format="WAV")

        def replace_after_serialization(summary):
            payload = strict_json(summary)
            replacement = self.path.with_suffix(".new")
            sf.write(replacement, [0.25], 48000, format="WAV")
            replacement.replace(self.path)
            return payload

        with patch("audio_investigation._cli.strict_json", replace_after_serialization):
            status = main(["render", str(self.path), "--output", str(output)])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(json.loads(self.stderr.getvalue())["code"], "io_error")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(sf.read(self.path)[0].item(), 0.25)

    def test_render_refuses_source_as_destination(self):
        sf.write(self.path, [0.25], 48000, format="WAV")
        original = self.path.read_bytes()
        status = main(["render", str(self.path), "--output", str(self.path)])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(json.loads(self.stderr.getvalue())["code"], "invalid_render")
        self.assertEqual(self.path.read_bytes(), original)

    def test_render_cleanup_failure_after_publication_keeps_success(self):
        output = self.path.with_suffix(".wav")
        copy = self.publish_with_failed_cleanup("render", "--output", output)["output"]
        self.assertEqual(copy["path"], str(output))
        self.assertEqual(copy["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())

    def test_zero_raw_rate_is_forwarded_for_validation(self):
        self.path.write_bytes(bytes(4))
        status = main(["inspect", str(self.path), "--raw-rate-hz", "0"])
        self.assertEqual(status, 1)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertEqual(json.loads(self.stderr.getvalue())["code"], "invalid_raw")

    def test_malformed_channel_list_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as caught:
            main(["inspect", str(self.path), "--channels", "0,,1"])
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(self.stdout.getvalue(), "")
        self.assertIn("usage:", self.stderr.getvalue())
        self.assertIn("--channels", self.stderr.getvalue())

    def test_investigation_forwards_named_raw_inputs_and_publishes_only_on_success(self):
        from audio_investigation import InvestigationRecord

        folder = self.path.parent
        request, prior, update, output = [folder / p for p in ("question", "prior", "update", "new")]
        request.write_text(json.dumps(dict(record_id="gaps", question="Which side?", decision="cut")))
        self.assertEqual(main(["investigation", "create", str(request), "--output", str(prior)]), 0)
        base = InvestigationRecord.load(prior)
        self.assertEqual(json.loads(self.stdout.getvalue())["fingerprint"], base.parent()["parent_fingerprint"])
        args = ["investigation", "extend", str(prior), str(update), "--full", "--output", str(output)]
        sources, results, entries = {}, {}, []
        for label, rate, count, fmt, channel, value in (("right", 48000, 3, "s16le", 2, 8192),
                                                       ("pilot", 44100, 2, "s16be", 0, 16384)):
            path = folder / label
            samples = np.zeros((10, count), dtype="<i2" if label == "right" else ">i2")
            samples[2:6, channel] = value
            path.write_bytes(samples.tobytes())
            raw = RawPCM(rate, count, fmt, "interleaved")
            sources[label] = (path, raw)
            name = label + "-levels"
            with open_audio(path, raw=raw) as src:
                results[name] = analyze(src.select(2, 6, [channel, 1]))
            result = folder / name
            result.write_text(json.dumps(results[name].summary()))
            args.extend(["--source", label, str(path), "--result", name, str(result),
                         "--raw", label, str(rate), str(count), fmt, "interleaved"])
            entries.append(dict(id=name, kind="measurement", operation="analyze", source=label,
                                result=name, conditions="native", select=dict(source_index=channel, metric="rms_fs")))
        patch_data = {**base.parent(), "entries": entries}

        def rejects(code, message):
            self.stdout.truncate(0)
            self.stdout.seek(0)
            self.stderr.truncate(0)
            self.stderr.seek(0)
            self.assertEqual(main(args), 1)
            error = json.loads(self.stderr.getvalue())
            self.assertEqual(error["code"], code)
            self.assertIn(message, error["message"])
            self.assertEqual(self.stdout.getvalue(), "")
            self.assertFalse(output.exists())

        update.write_text(json.dumps({**patch_data, "parent_revision": 9}))
        rejects("invalid_investigation", "parent")
        update.write_text(json.dumps(patch_data))
        wrong = args.index("44100")
        args[wrong] = "48000"
        rejects("invalid_selection", "pilot")
        args[wrong] = "44100"
        from contextlib import contextmanager
        @contextmanager
        def failed_close(*values, **options):
            with open_audio(*values, **options) as source:
                yield source
            raise AudioError("io_error", "failed closing check")
        with patch("audio_investigation._findings.open_audio", failed_close):
            rejects("io_error", "failed closing check")
        self.stderr.truncate(0)
        self.stderr.seek(0)
        self.assertEqual(main(args), 0, self.stderr.getvalue())
        data = json.loads(self.stdout.getvalue())
        selected = data["revisions"][1]["entries"]
        self.assertEqual([(e["select"]["source_index"], e["finding"]["value"]) for e in selected],
                         [(2, .25), (0, .5)])
        self.assertEqual(data, base.extend(patch_data, sources=sources, results=results).to_dict())
        self.assertEqual(data, InvestigationRecord.load(output).to_dict())

    def test_investigation_incomplete_source_is_usage_error(self):
        with self.assertRaises(SystemExit) as caught:
            main(["investigation", "extend", "case", "update", "--source", "A"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--source", self.stderr.getvalue())
