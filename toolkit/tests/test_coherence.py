import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation import compare, local_output, open_audio


class Coherence(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def measure(self, a, b, *, pair=(0, 1), band=(999, 1001), rate=48000, **options):
        path = self.root / "stereo.wav"
        sf.write(path, np.column_stack((a.ravel(), b.ravel())), rate, subtype="DOUBLE")
        with open_audio(path) as source:
            result = compare(source.select(), source.select(), pairs=[pair], band_hz=band,
                             phase_coherence=True, **options)
        return result.summary()["phase_coherence"]["bases"]

    def test_signed_phase_reverses_with_channel_order_and_tracks_timing(self):
        k = np.arange(64 * 4800 + 91)
        nuisance = .02 * np.cos(k * np.pi / 12 + k // 4800)
        a = .5 * np.sin(k * np.pi / 24) + nuisance
        b = .5 * np.sin((k - 12) * np.pi / 24) + nuisance
        original = self.measure(a, b, lag_frames=12)
        basis = original["original"]
        bin_, = basis["pairs"][0]["bins"]
        self.assertEqual(bin_["frequency_hz_ratio"], [1000, 1])
        self.assertAlmostEqual(bin_["phase_degrees"], -90, delta=.1)
        self.assertEqual(basis["support"]["unexamined_tail_frames"], 91)
        self.assertEqual(basis["support"]["window_count"], 64)
        self.assertEqual(original["aligned"]["support"]["first_window"]["b"]["frames"], [12, 4812])
        self.assertAlmostEqual(original["aligned"]["pairs"][0]["bins"][0]["phase_degrees"], 0, delta=.1)
        reverse = self.measure(a, b, pair=(1, 0))["original"]["pairs"][0]["bins"][0]
        self.assertAlmostEqual(reverse["phase_degrees"], 90, delta=.1)
        self.assertAlmostEqual(reverse["coherence"], bin_["coherence"])

    def test_inverted_broadband_and_supported_fractional_correction(self):
        a = np.random.default_rng(42).normal(size=64 * 4800)
        pair = self.measure(a, -.5 * a, band=(1000, 1090))["original"]["pairs"][0]
        self.assertEqual(len(pair["bins"]), 10)
        for item in pair["bins"]:
            self.assertAlmostEqual(abs(item["phase_degrees"]), 180, delta=.1)
            self.assertAlmostEqual(item["coherence"], 1, delta=1e-10)
        k = np.arange(12 * 4800)
        def signal(x):
            rng = np.random.default_rng(42)
            return .2 * np.sin(x * np.pi / 24) + sum(np.sin(x * f) for f in rng.uniform(.3, 2, 48)) / 32
        bases = self.measure(signal(k), signal(k - .5), timing="align", timing_model="fractional",
                             max_lag_frames=5)
        for name, angle in (("original", -3.75), ("corrected", 0)):
            self.assertAlmostEqual(bases[name]["pairs"][0]["bins"][0]["phase_degrees"], angle, delta=.1)

    def test_replication_silence_and_no_frequency_support(self):
        phases = np.arange(8)[:, None] * np.pi / 4
        a = np.sin(np.arange(4800) * np.pi / 24 + phases)
        for count, repeats in ((1, 1), (1, 8), (7, 1), (8, 1)):
            x = np.tile(a[:count], (repeats, 1))
            result = self.measure(x, x)["original"]["pairs"][0]["bins"][0]
            self.assertEqual(result["distinct_up_to_minimum"], count)
            if count == 8:
                self.assertEqual(result["coherence"], 1)
            else:
                self.assertIn("insufficient_distinct_windows", result["reasons"])
                self.assertIsNone(result["coherence"])
                self.assertIsNone(result["phase_degrees"])
        silent = self.measure(a, a * 0)["original"]["pairs"][0]["bins"][0]
        self.assertIn("zero_b_power", silent["reasons"])
        self.assertIsNone(silent["coherence"])
        # A rounding residue from removing DC would leak into the first Hann bin.
        tone = np.linspace(.1, .2, 8)[:, None] * np.cos(2 * np.pi * np.arange(4410) / 4410)
        dc = self.measure(np.full_like(tone, .93), tone, rate=44100, band=(9, 11))
        flat, = dc["original"]["pairs"][0]["bins"]
        self.assertIn("zero_a_power", flat["reasons"])
        self.assertEqual(flat["jointly_excited"], 0)
        self.assertIsNone(flat["coherence"])
        self.assertIsNone(flat["phase_degrees"])
        self.assertIsNone(flat["maximum_departure"])
        empty = self.measure(a, a, band=(1001, 1002))["original"]["pairs"][0]
        self.assertEqual(empty["reason"], "no_bin_centers")

    def test_phase_includes_exact_four_fifths_coherence(self):
        # Four starting phases at each of two gains. Equal A powers give
        # coherence mean(gain)^2 / mean(gain^2) = 2^2 / 5 for gains 1 and 3.
        cycle = np.tile([.25, 0, -.25, 0], 1200)
        a = np.stack([np.roll(cycle, i) for i in range(4)] * 2)
        for gain in (3., np.nextafter(3., 4.)):
            b = a.copy()
            b[4:] *= gain
            result = self.measure(a, b, band=(11999, 12001))
            line, = result["original"]["pairs"][0]["bins"]
            if gain == 3:
                self.assertEqual(line["coherence"], .8)
                self.assertEqual(line["status"], "measured")
                self.assertAlmostEqual(line["phase_degrees"], 0)
                self.assertAlmostEqual(line["maximum_departure"]["degrees"], 0)
            else:
                self.assertIn("low_coherence", line["reasons"])
                self.assertIsNone(line["phase_degrees"])
                self.assertIsNone(line["maximum_departure"])

    def test_independent_noise_keeps_low_coherence_without_phase(self):
        a, b = [np.random.default_rng(i).normal(size=64 * 4800) for i in (37, 91)]
        path = self.root / "bins.json"
        with local_output(path) as output:
            noise = self.measure(a, b, band=(1000, 8000), details=output)["original"]["pairs"][0]
        bins = json.loads(path.read_text())["records"]
        self.assertEqual(len(bins), 701)
        self.assertLess(np.median([item["coherence"] for item in bins]), .05)
        self.assertEqual(noise["status_counts"], {"coherence_only": 701})
        for item in noise["bins"]:
            self.assertLess(item["coherence"], .8)
            self.assertIsNone(item["phase_degrees"])
            self.assertIsNone(item["maximum_departure"])

    def test_masking_and_dominance_withhold_both_measurements(self):
        k = np.arange(4800)
        x = k * np.pi / 24
        a = np.tile(1e-6 * np.sin(x), (9, 1))
        b = 1e-6 * np.sin(x + np.arange(9)[:, None] * np.pi / 4)
        a[-1] *= 40
        b[-1] = -a[-1]
        loud = self.measure(a, b)["original"]["pairs"][0]["bins"][0]
        self.assertAlmostEqual(loud["dominant"]["a_power"]["share"], 1600 / 1608)
        self.assertEqual(loud["dominant"]["b_power"]["first_window"]["b"]["frames"], [38400, 43200])
        a[-1] += .5 * np.sin(2 * x)
        b[-1] += .5 * np.sin(2 * x)
        masked = self.measure(a, b)["original"]["pairs"][0]["bins"][0]
        for share in masked["joint_shares"].values():
            self.assertAlmostEqual(share, 8 / 1608, delta=1e-10)
        for record in (masked, loud):
            self.assertAlmostEqual(record["diagnostic_coherence"], (1600 / 1608)**2, delta=1e-10)
            self.assertIsNone(record["coherence"])
            self.assertIsNone(record["phase_degrees"])
            self.assertIsNone(record["maximum_departure"])

    def test_repeated_fingerprint_majority_and_inclusive_share_boundaries(self):
        from audio_investigation._coherence import _Aggregate

        class Windows:
            def spectra(self, columns):
                # Nine independent unit contributions, then nine copies of
                # another window and two units excluded by excitation.
                for i in range(20):
                    identity = str(min(i, 9)).encode()
                    unit = np.ones(1)
                    yield i, identity, (unit, unit), unit, np.ones((3, 1)), np.array([i < 18])

        aggregate = _Aggregate(1)
        for _, identity, _, cross, weights, eligible in Windows().spectra(None):
            aggregate.add(identity, cross, weights, eligible)
        aggregate.verify(Windows(), None)
        shares, failures = aggregate.contributions(Windows(), 0)
        self.assertEqual(failures, [])
        self.assertEqual(shares["joint_shares"]["cross_magnitude"], .9)

        unique = np.random.default_rng(42).normal(size=(8, 4800))
        repeated = np.vstack([unique, np.tile(unique[0], (15, 1))])
        record = self.measure(repeated, repeated)["original"]["pairs"][0]["bins"][0]
        self.assertIn("dominant_cross_magnitude", record["reasons"])
        self.assertIsNone(record["coherence"])

    def test_one_reversal_survives_averaging(self):
        a = np.sin(np.arange(4800) * np.pi / 24 + np.arange(64)[:, None] / 11)
        b = a.copy()
        b[40] *= -1
        changed = self.measure(a, b)["original"]["pairs"][0]["bins"][0]
        self.assertAlmostEqual(changed["coherence"], (62 / 64)**2, delta=1e-10)
        self.assertAlmostEqual(changed["phase_degrees"], 0, delta=.1)
        peak = changed["maximum_departure"]
        self.assertAlmostEqual(peak["degrees"], 180, delta=.1)
        for side in ("a", "b"):
            self.assertEqual(peak["window"][side]["frames"], [192000, 196800])
        control = self.measure(a, a)["original"]["pairs"][0]["bins"][0]
        self.assertLess(control["maximum_departure"]["degrees"], .1)
