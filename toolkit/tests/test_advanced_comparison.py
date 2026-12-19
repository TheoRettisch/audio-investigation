from fractions import Fraction
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import AudioError, compare, local_output, open_audio
from audio_investigation._comparison_grid import Grid
from audio_investigation._correction import TimingMap, corrected_grids, corrected_support


class AdvancedComparison(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def source(self, name, samples, rate=48000):
        path = self.root / name
        sf.write(path, samples, rate, subtype="DOUBLE")
        return self.enterContext(open_audio(path))

    def test_map_on_both_sides_of_unequal_origins(self):
        source = self.source("clock.wav", np.zeros(600000))
        a = Grid(source.select(48000), 48000)
        b = Grid(source.select(96000), 48000)
        clock = TimingMap.from_fit(0.5, 50)
        self.assertEqual(clock.inverse().ratio, Fraction(20000, 20001))
        self.assertEqual(clock.inverse()(-20000), Fraction(-400010000, 20001))
        self.assertEqual(clock(-20000), Fraction(-40001, 2))
        self.assertEqual(a.interval(480000, 480001)["frames"], [528000, 528001])
        span = b.interval(clock(480000), clock(480001))
        self.assertEqual(span["frames"], [576024, 576026])
        self.assertEqual(Fraction(*span["start_frame_ratio"]), Fraction("576024.5"))
        self.assertEqual(Fraction(*span["stop_frame_ratio"]), Fraction("576025.50005"))
        self.assertEqual(clock.inverse()(Fraction("480024.5")), 480000)

    def test_interpolation_filters_both_clocks_and_keeps_absolute_phase(self):
        rows = np.arange(6000)
        probes = 0.5 * np.sin(2 * np.pi * rows[:, None] * [2000, 23990] / 48000)
        base = Grid(self.source("probe.wav", probes).select(), 48000)
        a, b = corrected_grids((base, base), TimingMap.from_fit(0.5, 1000))
        left = a.read(100, 2100)
        right = np.vstack([b.read(100, 1500), b.read(1500, 2100)])
        np.testing.assert_array_equal(right, b.read(100, 2100))
        self.assertAlmostEqual(left[:, 0].max(), 0.5, delta=0.001)
        expected = 0.5 * np.sin(2 * np.pi * (0.5 + 1.001 * rows[100:2100]) / 24)
        np.testing.assert_allclose(right[:, 0], expected, atol=0.001)
        self.assertLess(np.mean(right[:, 1] ** 2) ** 0.5, 0.0005)

        tiny = Grid(base.selection._source.select(0, 128), 48000)
        short, _ = corrected_grids((tiny, base), TimingMap())
        self.assertEqual(*short.valid)
        with self.assertRaises(ArithmeticError):
            short.read(64, 65)

    def test_nominal_conversion_precedes_fractional_filter(self):
        source = self.source("mixed.wav", np.arange(10000) / 10000)
        base = Grid(source.select(123, 9000), 44100, filtered=True)
        _, b = corrected_grids((base, base), TimingMap.from_fit(0.5, 0))
        span = b.interval(4410, 4411)
        self.assertEqual(span["frames"], [4923, 4925])
        self.assertEqual(span["base_filter_grid_frames"], (4347, 4475))
        self.assertEqual(span["filter_frames"], [
            123 + math.ceil((4347 - base.trim) * 160 / 147),
            124 + math.floor((4474 + base.trim) * 160 / 147),
        ])
        self.assertAlmostEqual(b.read(4410, 4411)[0, 0], (4923 + 80 / 147) / 10000, places=5)

    def test_only_constant_timing_can_transfer_from_a_disjoint_pilot(self):
        base = Grid(self.source("target.wav", np.zeros(4000)).select(1000), 48000)
        clock = TimingMap.from_fit(0.5, 50)
        grids = corrected_grids((base, base), clock)
        model = {**clock.summary(48000), "kind": "drift", "supported_centers_grid_frames": [-900, 520.5]}
        support = corrected_support(grids, model)
        self.assertEqual(support["a"]["paired_grid_frames"], [64, 520])
        self.assertEqual(support["b"]["unmatched_suffix_frames"], [1521, 4000])
        model["supported_centers_grid_frames"] = [-900, -50]
        self.assertEqual(corrected_support(grids, model)["reason"], "outside_drift_support")
        clock = TimingMap.from_fit(0.5, 0)
        model.update(clock.summary(48000), kind="fractional")
        transferred = corrected_support(corrected_grids((base, base), clock), model)
        self.assertTrue(transferred["transfers_outside_centers"])
        self.assertEqual(transferred["a"]["paired_grid_frames"], [64, 2936])

    def test_signed_search_on_a_lead_in_and_repeated_or_constant_reference(self):
        from audio_investigation._local_timing import search

        def pilot(k):
            return sum(np.sin(k * f) for f in np.random.default_rng(42).uniform(.15, 2, 32)) / 64

        def grid(name, values, rate=48000):
            view = self.source(name, values, rate).select()
            return Grid(view, 48000, origin=len(values), filtered=rate != 48000)

        k = np.arange(4000)
        a = grid("a.wav", pilot(k))
        for d in (.5, -.328):
            b = grid(f"b{d}.wav", -0.5 * pilot(k - d))
            window = search(a, b, -3000, 1920, 32)
            self.assertEqual(window["status"], "supported")
            self.assertAlmostEqual(window["best"]["lag_frames"], d, delta=.01)
            self.assertLess(window["best"]["correlation"], -.999)
            self.assertEqual(window["a"]["frames"], [1000, 2920])
            self.assertEqual(window["b_search"]["filter_frames"], [904, 3016])
        tone = grid("tone.wav", np.sin(k * np.pi / 8))
        repeated = search(tone, tone, -3000, 1920, 32)
        self.assertEqual(repeated["status"], "ambiguous")
        self.assertEqual(len(repeated["alternatives"]), 4)
        self.assertEqual(repeated["omitted_peaks"], 4)
        flat = grid("dc.wav", np.full(8000, .1), 96000)
        self.assertIsNone(search(a, flat, -3000, 1920, 32)["best"])

    def test_drift_fit_and_specific_refusals(self):
        from audio_investigation._local_timing import estimate_local

        k = np.arange(60000)
        def probe(x):
            return sum(np.sin(f * x) for f in np.random.default_rng(42).uniform(.15, 2, 32)) / 64

        def measure(name, other, bound=100, length=60000):
            a = Grid(left.select(0, length), 48000)
            b = Grid(self.source(name, other).select(0, length), 48000)
            return estimate_local(a, b, dict(timing_model="drift", max_lag_frames=12,
                                              max_drift_ppm=bound))

        amplitude = np.where(k < 30000, 1, .2)
        left = self.source("a.wav", amplitude * probe(k))
        delayed = amplitude * probe((k - .5) / 1.00008)
        fit = measure("b.wav", delayed)
        self.assertEqual(fit["status"], "supported", fit["reasons"])
        self.assertAlmostEqual(fit["fit"]["drift_ppm"], 80, delta=.5)
        per_row = Fraction(*fit["estimated_model"]["b_minus_a_file_seconds_per_row_ratio"])
        self.assertAlmostEqual(float(per_row * 48000), 80e-6, delta=.5e-6)
        self.assertLess(fit["fit"]["worst_residual_frames"], .05)
        for item in fit["fit"]["sensitivity"]:
            self.assertLess(abs(item["rate_change_ppm"]), .5)
        self.assertIn("insufficient_drift_span", measure("short.wav", delayed, length=24000)["reasons"])
        self.assertIn("drift_bound_exceeded", measure("fast.wav", delayed, 50)["reasons"])
        self.assertIn("search_boundary", measure("edge.wav", probe(k - 12))["reasons"])
        jump = measure("jump.wav", amplitude * probe(k - np.where(k < 30000, 0, 8)))
        self.assertIn("delay_jump", jump["reasons"])
        self.assertIsNone(jump["estimated_model"])

        # In one 40 ms window the peak is interior but its shoulder reaches
        # +1. It must neither shift the fit nor silently hide the local jump.
        rows = k[:12000]
        near = probe(rows - .98 * ((rows >= 3905) & (rows < 5825)))
        right = self.source("near.wav", near)
        timing = compare(left.select(0, len(rows)), right.select(), timing="align",
                         timing_model="fractional", max_lag_frames=1).summary()["timing"]
        clipped = timing["windows"][2]
        self.assertLess(clipped["best"]["lag_frames"], 1)
        self.assertEqual(clipped["near_peak_lags_inclusive"][1], 1)
        self.assertIn("search_boundary", clipped["reasons"])
        self.assertFalse(clipped["used"])
        self.assertIn("incompatible_ambiguity", timing["reasons"])
        self.assertIsNone(timing["applied_model"])

    def test_strong_ambiguity_can_veto_beyond_preview_but_never_vote(self):
        from audio_investigation._local_timing import estimate_local

        k = np.arange(60000)
        pilot = np.random.default_rng(42).normal(size=len(k))
        region = (k > 23000) & (k < 30000)
        def grid(delay):
            y = np.where(region, np.sin((k - delay) * np.pi / 8), pilot)
            return Grid(self.source(f"pilot{delay}.wav", y).select(), 48000)

        a, b = grid(0), grid(4)
        options = dict(timing_model="fractional", max_lag_frames=10)
        bad = estimate_local(a, b, options)
        self.assertIn("incompatible_ambiguity", bad["reasons"])
        self.assertGreater(bad["first_conflict"]["index"], 9)
        self.assertEqual(bad["first_conflict"]["predicted_lag_frames"], 0)
        self.assertIsNone(bad["estimated_model"])
        path = self.root / "periodic.json"
        with local_output(path) as output:
            good = compare(a.selection, a.selection, timing="align", timing_model="fractional",
                           max_lag_frames=58, details=output).summary()["timing"]
        self.assertEqual(good["status"], "supported", good["reasons"])
        self.assertEqual(good["estimated_model"]["offset_frames"], 0)
        self.assertEqual(good["used_windows"] + good["status_counts"]["ambiguous"],
                         good["window_count"])
        interior = json.loads(path.read_text())["records"][13]
        self.assertTrue(interior["compatible"])
        self.assertTrue(interior["interpolated_gap"])
        self.assertNotIn(0, [p["lag_frames"] for p in [interior["best"], *interior["alternatives"]]])
        self.assertEqual(interior["nearest_plausible"][0]["lag_frames"], 0)
        with tempfile.TemporaryFile(mode="w+t") as stream:
            with patch("tempfile.TemporaryFile", return_value=stream), \
                 patch("audio_investigation._local_timing.search", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    estimate_local(a, b, options)
            self.assertTrue(stream.closed)

    def test_timing_validation_identity_and_no_fallback(self):
        flat = self.source("flat.wav", np.zeros(15000)).select()
        options = dict(timing="align", timing_model="drift", max_lag_frames=8)
        for settings in (dict(timing_model="fractional", lag_frames=1), options,
                         dict(max_drift_ppm=10), dict(**options, max_drift_ppm=np.inf),
                         dict(**options, max_drift_ppm=1e6), dict(**options, max_drift_ppm=True)):
            with self.assertRaises(AudioError) as error:
                compare(flat, flat, **settings)
            self.assertEqual(error.exception.code, "invalid_analysis")
        refused = compare(flat, flat, **options, max_drift_ppm=100,
                          match_gain=(0, 0, 1000, 8000)).summary()
        self.assertEqual(refused["timing"]["status"], "impossible")
        self.assertIsNone(refused["views"]["corrected"])
        self.assertIsNone(refused["gain"]["factor"])
        other = compare(flat, flat, **options, max_drift_ppm=99,
                        match_gain=(0, 0, 1000, 8000)).summary()
        self.assertNotEqual(refused["comparison_id"], other["comparison_id"])
        pilot = np.random.default_rng(42).normal(size=15000)
        a = self.source("a.wav", np.pad(pilot, (48000, 0))).select(48000)
        b = self.source("b.wav", np.pad(pilot, (96120, 0))).select(96000)
        result = compare(a, b, timing="estimate", timing_model="fractional",
                         max_lag_frames=128).summary()
        model = result["timing"]["estimated_model"]
        self.assertEqual(model["offset_frames"], 120)
        self.assertEqual(model["b_minus_a_file_seconds_at_zero_ratio"], [401, 400])
        self.assertEqual(model["b_minus_a_file_seconds_per_row_ratio"], [0, 1])
        self.assertEqual(result["views"]["original"]["support"]["b_minus_a_file_seconds"], 1)
        self.assertIsNone(result["timing"]["applied_model"])
        self.assertEqual(list(result["views"]), ["original"])
        self.assertNotIn("estimated_lag_frames", result["timing"])

    def test_corrected_event_previews_keep_the_same_matches(self):
        k = np.arange(12000)
        markers = np.arange(500, 11500, 500)
        frequencies = np.random.default_rng(73).uniform(.15, 2, 32)

        def target(name, rows, shift):
            pilot = sum(np.sin(f * rows) for f in frequencies) / 64
            track = np.full(len(k), .125)
            track[markers + shift] = .8
            return self.source(name, np.column_stack((pilot, track)), 8000).select(channels=[1])

        a = target("a.wav", k, 0)
        b = target("b.wav", (k - .5) / 1.00005, 1)

        def measure(limit, tolerance=11):
            return compare(a, b, timing="align", timing_model="drift", max_lag_frames=6,
                           max_drift_ppm=100, reference=((0, 0, len(k)), (0, 0, len(k))),
                           events=True, event_tolerance_ms=tolerance, limit=limit).summary()

        small, large = measure(10), measure(20)
        self.assertEqual(small["comparison_id"], large["comparison_id"])
        self.assertNotEqual(small["comparison_id"], measure(10, 10)["comparison_id"])
        first, more = (s["events"]["bases"]["corrected"]["pairs"][0] for s in (small, large))
        self.assertEqual(first["counts"]["a"]["matched"], len(markers))
        self.assertEqual(first["counts"], more["counts"])
        self.assertEqual(first["examples"], more["examples"][:10])
        self.assertEqual(first["omitted"], len(markers) - 10)
        self.assertEqual(more["omitted"], len(markers) - 20)
        match = first["examples"][0]
        self.assertEqual(match["observed_b_frame"], 501)
        self.assertAlmostEqual(float(Fraction(*match["difference_b_frames_ratio"])), .475, delta=.05)

    def test_pilot_transfers_to_control_marker_and_unrelated_pair(self):
        k = np.arange(24000)
        frequencies = np.random.default_rng(16).uniform(.15, 2, 32)

        def audio(delay, marker):
            pilot = sum(np.cos((k - delay) * f) for f in frequencies) / 64
            control = .3 * np.sin((k - delay) * np.pi / 12)
            edit = np.zeros(len(k))
            edit[marker] = .8
            independent = np.random.default_rng(marker).normal(size=len(k))
            return np.column_stack((pilot, control, edit, independent))

        a = self.source("a.wav", audio(0, 10000))
        b = self.source("b.wav", audio(.5, 10024))
        options = dict(timing="align", timing_model="fractional", max_lag_frames=8,
                       reference=((0, 0, len(k)), (0, 0, len(k))))
        result = compare(a.select(channels=[1, 2, 3]), b.select(channels=[1, 2, 3]),
                         pairs=[(1, 1), (2, 2), (3, 3)], **options).summary()
        original = result["views"]["original"]
        corrected = result["views"]["corrected"]
        control, edit, unrelated = corrected["pairs"]
        self.assertGreater(original["pairs"][0]["residual"]["rms_fs"], .01)
        self.assertLess(control["residual"]["rms_fs"], 1e-4)
        self.assertEqual(edit["residual"]["extremum"]["a_frames"], [10000, 10001])
        self.assertEqual(edit["residual"]["extremum"]["b_frames"], [10000, 10002])
        self.assertIsNone(unrelated["polarity"])
        self.assertEqual(unrelated["similarity"], "weak")
        self.assertEqual(unrelated["pair_count"], control["pair_count"])

        mixed = self.source("mixed.wav", audio(.5, 10024)[::2], 24000)
        converted = compare(a.select(channels=[1]), mixed.select(channels=[1]), resample=True,
                            **{**options, "reference": ((0, 0, 24000), (0, 0, 12000))}).summary()
        self.assertIsNone(converted["views"]["original"]["pairs"])
        self.assertEqual(converted["views"]["common_rate"]["support"]["lag_frames"], 0)
        self.assertEqual(converted["views"]["corrected"]["parent"], "common_rate")

    def test_corrected_gain_excludes_loud_neighbor_and_preserves_native_spectra(self):
        k = np.arange(60000)
        def signal(x):
            rng = np.random.default_rng(42)
            return np.column_stack((sum(np.sin(f * x) for f in rng.uniform(.15, 2, 32)) / 64,
                                    .05 * np.sin(x * np.pi / 12)))

        a = self.source("a.wav", signal(k)).select(channels=[1])
        y = signal((k - .5) / 1.00005)
        y[:, 1] *= .5
        y[20002, 1] = 50
        b = self.source("b.wav", y).select(channels=[1])
        options = dict(timing="align", timing_model="drift", max_drift_ppm=100,
                       max_lag_frames=8, reference=((0, 0, len(k)), (0, 0, len(k))))
        s = compare(a, b, match_gain=(1, 1, 5000, 20000), spectrum=True, **options).summary()
        self.assertAlmostEqual(s["gain"]["factor"], 2, delta=.01)
        self.assertLessEqual(s["gain"]["reference"]["intervals"][0]["b"]["filter_frames"][1], 20001)
        scaled = s["views"]["gain_matched"]
        self.assertEqual(scaled["parent"], "corrected")
        self.assertEqual(scaled["support"], s["views"]["corrected"]["support"])
        self.assertGreater(scaled["pairs"][0]["b"]["rms_fs"],
                           1.99 * s["views"]["corrected"]["pairs"][0]["b"]["rms_fs"])
        self.assertEqual(s["spectrum"]["bases"]["corrected"]["pairs_reason"], "unequal_native_durations")
        self.assertTrue(s["spectrum"]["bases"]["original"]["pairs"])
        short = compare(a, b, match_gain=(1, 1, 5000, 5100), **options).summary()
        self.assertEqual(short["gain"]["factor_reason"], "insufficient_filter_support")

    def test_native_anchor_tolerance_uses_a_time_even_on_reverse_lookup(self):
        from audio_investigation._comparison_events import compare_events
        from audio_investigation._comparison_grid import overlap

        samples = np.full((475000, 2), .125)
        samples[470000, 0] = samples[470048, 1] = .8
        samples[471024:471027, 1] = .8
        source = self.source("markers.wav", samples)
        a, b = source.select(channels=[0]), source.select(channels=[1])
        grids = (Grid(a, 48000), Grid(b, 48000))
        clock = TimingMap.from_fit(.5, 50)
        model = {**clock.summary(48000), "kind": "drift", "supported_centers_grid_frames": [500, 471001]}
        views = {"original": {"support": overlap(*grids, 0)},
                 "corrected": {"pairs": [True], "support": corrected_support(corrected_grids(grids, clock), model)}}
        settings = dict(events=True, pairs=[{"source_indices": [0, 1]}], limit=10)
        def events(ms):
            return compare_events(a, b, views, dict(**settings, event_tolerance_ms=ms))

        s = events(.5)
        self.assertEqual(s["bases"]["original"]["pairs"][0]["counts"]["a"]["matched"], 0)
        pair, = s["bases"]["corrected"]["pairs"]
        match, clipped = pair["examples"]
        self.assertEqual(match["status"], "matched")
        self.assertEqual(Fraction(*match["predicted_b_frame_ratio"]), 470024)
        self.assertEqual(Fraction(*match["difference_seconds_ratio"]), Fraction(24 * 20000, 48000 * 20001))
        self.assertEqual(Fraction(*match["difference_a_frames_ratio"]), Fraction(480000, 20001))
        self.assertEqual(Fraction(*match["difference_b_frames_ratio"]), 24)
        self.assertEqual(clipped["status"], "truncated")
        self.assertEqual(clipped["b"]["scan_id"], s["scans"]["b"]["findings"]["scan_id"])
        self.assertEqual(clipped["b"]["key"], "1/impulse/471024/471027")
        self.assertNotIn("difference_seconds_ratio", clipped)
        narrow = events(.4999)["bases"]["corrected"]["pairs"][0]
        self.assertEqual(narrow["counts"]["a"]["unmatched"], 1)
        self.assertEqual(narrow["counts"]["b"]["unmatched"], 1)
