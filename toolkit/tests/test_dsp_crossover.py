"""Independent electrical slopes, acoustic coverage and reference-loss controls."""

import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

from audio_investigation.acoustics.quality import assess
from audio_investigation.dsp import emit, file_design, load_variant, protect_output, virtual_profile
from audio_investigation.dsp.crossover import crossover_design, evaluate_crossovers, summation


class CrossoverTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_signed_sum_distinguishes_cancellation_floor_and_missing_overlap(self):
        pairs = summation([1, 2, 3, 4, 5, 6, 7], [1, 1, 1, 1, 0, 1, 1],
                          [1, 1j, complex(-.5, math.sqrt(3) / 2), -1, 0, 0, -1 + 1e-14])
        rows = pairs["rows"]
        np.testing.assert_allclose([r["loss_db"] for r in rows[:3]], [0, -3.0103, -6.0206], atol=1e-5)
        self.assertAlmostEqual(rows[2]["amplitude"], 1.)
        self.assertEqual([r["status"] for r in rows[3:]],
                         ["cancelled", "silent", "missing_path", "below_floor"])
        self.assertFalse(any(r["loss_db"] is not None for r in rows[3:]))
        self.assertEqual(pairs["coverage"], 3 / 7)

    def test_cascaded_orders_asymmetric_transition_and_allpass(self):
        roles = {"left": 0, "right": 1, "other": 2, "mixed": 3}
        design = crossover_design(file_design(48000, 4), [48000], roles, {
            "left": {"family": "linkwitz_riley", "order": 4, "side": "lowpass", "cutoff_hz": 1000},
            "right": {"family": "butterworth", "order": 2, "side": "highpass", "cutoff_hz": 1200,
                      "allpass": [{"hz": 1200, "q": .7}]},
            "other": {"family": "bessel", "order": 3, "side": "lowpass", "cutoff_hz": 1000},
            "mixed": {"family": "butterworth", "order": 4, "side": "lowpass", "cutoff_hz": 1000,
                      "implementation": "fir", "taps": 481, "delay_s": .005}})
        emit(design, self.root / "asymmetric")
        graph = load_variant(self.root / "asymmetric", 48000).graph
        response = graph.transfer([1000, 1200, 2000])
        self.assertAlmostEqual(abs(response[0, 0, 0]), .5, places=10)
        ratio = math.tan(math.pi / 24) / math.tan(math.pi / 48)
        self.assertAlmostEqual(abs(response[2, 0, 0]), 1 / (1 + ratio**4), places=10)
        self.assertAlmostEqual(response[1, 1, 1], -1j / math.sqrt(2), places=10)
        self.assertAlmostEqual(abs(response[0, 2, 2]), 1 / math.sqrt(2), places=10)
        self.assertAlmostEqual(abs(response[0, 3, 3]), 1 / math.sqrt(2), delta=.01)
        self.assertAlmostEqual(response[0, 3, 3].imag, 0., places=10)

    def test_only_colocated_contributions_and_distinct_spatial_controls_count(self):
        roles = {"mid": 0, "upper": 1, "sub": 2}
        groups = dict(side=dict(first=["mid"], second=["upper"], band_hz=[80, 120]),
                      total=dict(first=["mid", "upper"], second=["sub"], band_hz=[80, 120]))
        emit(file_design(48000, 3), self.root / "current")

        def fixed(name, x):
            meta = dict(position=name, frame="head", xyz_m=[x, 0, 0], precision_m=.005,
                        level_reference="input", time_reference="input", time_origin_s=0)
            responses = {k: dict(source=name+k, real=[1]*3, imag=[0]*3, metadata=dict(meta)) for k in roles}
            return dict(position=name, seat="driver", role="fit", tap="post_dsp", model="bench",
                        responses=responses)

        def evaluate(points):
            result = evaluate_crossovers({"current": self.root / "current"}, "current", [48000],
                                         virtual_profile(3), [80, 100, 120], roles, groups, points,
                                         stimulus=[1, 1, 1])
            return result["candidates"]["current"]

        point = fixed("center", 0)
        # Both paths agree with the central reference but disagree with one another.
        point["responses"]["upper"]["metadata"]["xyz_m"] = [.005, 0, 0]
        point["responses"]["sub"]["metadata"]["xyz_m"] = [-.005, 0, 0]
        candidate = evaluate([point])
        self.assertEqual(candidate["status"], "blocked")
        observed = candidate["variants"]["48000"]["positions"][0]["groups"]
        self.assertTrue(observed["side"]["complete"])
        self.assertIn("coordinates", observed["total"]["withheld"])
        nearby = fixed("nearby", .012)
        # The references are disjoint, but one contributing take overlaps.
        nearby["responses"]["sub"]["metadata"]["xyz_m"] = [.008, 0, 0]
        alias = evaluate([fixed("center", 0), nearby])
        self.assertEqual([group["group"] for group in alias["movement"]], ["side"])
        self.assertEqual(alias["status"], "blocked")
        shifted = evaluate([fixed("center", 0), fixed("nearby", .08)])
        self.assertEqual(shifted["status"], "eligible")
        self.assertEqual(len(shifted["movement"]), 2)

    def test_center_improvement_rechecks_independent_sides_sub_and_nearby_position(self):
        roles = {"low": 0, "high": 1, "right": 2, "sub": 3}
        groups = {
            "left": {"first": ["low"], "second": ["high"], "band_hz": [80, 120]},
            "stereo": {"first": ["low", "high"], "second": ["right"], "band_hz": [80, 120]},
            "front_sub": {"first": ["low", "high", "right"], "second": ["sub"], "band_hz": [80, 120]}}
        baseline = file_design(48000, 4)
        revised = crossover_design(baseline, [48000], roles, {"high": {"invert": True}})
        candidates = {"old": self.root / "old", "new": self.root / "new"}
        emit(baseline, candidates["old"])
        emit(revised, candidates["new"])
        points = []
        for label, phase in (("center", 120), ("near", 0)):
            responses = {}
            for role in roles:
                angle = math.radians(phase if role == "high" else 0)
                responses[role] = {
                    "source": f"{label}-{role}", "real": [math.cos(angle)] * 3, "imag": [math.sin(angle)] * 3,
                    "metadata": {"position": label, "time_origin_s": 0, "time_reference": "same",
                                 "level_reference": "same"}}
            points.append({"position": label, "seat": "driver", "role": "fit", "responses": responses,
                           "model": "generated solo responses", "tap": "post_dsp",
                           "early_reflection_s": {"stereo": [.003, .005]}})

        def compare(profile):
            return evaluate_crossovers(candidates, "old", [48000], profile, [80, 100, 120],
                                       roles, groups, points, stimulus=[1.] * 4)

        result = compare(virtual_profile(4))
        changed = result["candidates"]["new"]
        effects = {e["group"]: e for e in changed["effects"] if e["position"] == "center"}
        self.assertGreater(effects["left"]["change_db"], 4.)
        self.assertNotEqual(effects["front_sub"]["change_db"], 0.)
        spatial = changed["variants"]["48000"]["positions"]
        self.assertAlmostEqual(spatial[0]["groups"]["stereo"]["reflection_asymmetry_s"], .002)
        self.assertEqual(spatial[1]["groups"]["left"]["worst_dip"]["status"], "cancelled")
        self.assertEqual(result["selectable"], ["old"])
        points[0]["responses"]["sub"]["metadata"]["time_reference"] = "shifted"
        held = compare(virtual_profile(4))["candidates"]["old"]["variants"]["48000"]
        self.assertIn("sub", held["electrical"])
        self.assertIn("time_reference", held["positions"][0]["groups"]["front_sub"]["withheld"])
        self.assertTrue(held["positions"][0]["groups"]["left"]["complete"])

        # Reuse the fixed table identities as measured fit sources. A phasor
        # substitution can preserve magnitude while invalidating alignment.
        points.pop()
        point = points[0]
        point["responses"]["sub"]["metadata"]["time_reference"] = "same"
        point.pop("model")
        point["quality"] = {}
        where = {"position": "center", "seat": "driver"}
        policy = dict(bands_hz=[[80, 120]], conditions=where, method="sweep", control="same",
                      minimum_change_db=1., max_repeat_db=.5)
        for driver, source in spatial[0]["sources"].items():
            take = dict(conditions=where, method="sweep", control="same", clipped=False,
                        environment_ok=True, chain_ok=True, control_ok=True, phase_ok=True,
                        timing_ok=True, bands=[dict(band_hz=[80, 120], level_db=0., coverage=1, excited=True)])
            point["quality"][driver] = assess(policy, [dict(take, source=source, role="fit"),
                                                        dict(take, source=source + "-repeat", role="repeat")])
        self.assertEqual(compare(virtual_profile(4))["selected"], "new")
        # A distinct response table can still reuse a repeat from another path.
        sub = point["quality"]["sub"]
        primary, repeat = sub["observations"]
        earlier = point["quality"]["high"]["observations"][1]["source"]
        point["quality"]["sub"] = assess(policy, [primary, dict(repeat, evidence_id=earlier)])
        reused = compare(virtual_profile(4))
        self.assertFalse(reused["selectable"])
        variant = reused["candidates"]["old"]["variants"]["48000"]
        self.assertIn("sub", variant["electrical"])
        self.assertIn("Reused", variant["positions"][0]["groups"]["front_sub"]["withheld"])
        point["quality"]["sub"] = sub
        # Looking only at 80, 100 and 120 Hz misses both the failed
        # inner band and the unassessed gap. The other group stays usable.
        for bands, failed in [([[80, 90], [90, 99], [99, 120]], [90, 99]),
                              ([[80, 90], [99, 120]], None),
                              ([[60, 80], [80, 120]], [60, 80])]:
            with self.subTest(bands=bands):
                tests = [dict(t, bands=[dict(t["bands"][0], band_hz=b, timing_ok=b != failed)
                                        for b in bands]) for t in sub["observations"]]
                point["quality"]["sub"] = assess(dict(policy, bands_hz=bands), tests)
                result = compare(virtual_profile(4))
                self.assertIsNone(result["selected"])
                variant = result["candidates"]["old"]["variants"]["48000"]
                self.assertIn("sub", variant["electrical"])
                pairs = variant["positions"][0]["groups"]
                self.assertTrue(pairs["left"]["complete"])
                self.assertIn("Missing alignment", pairs["front_sub"]["withheld"])
        point["quality"]["sub"] = sub
        # Reusing a real report together with its own matching table still
        # cannot stand in for the other physical driver.
        high, receipt = point["responses"]["high"], point["quality"]["high"]
        point["responses"]["high"] = point["responses"]["low"]
        point["quality"]["high"] = point["quality"]["low"]
        reused = compare(virtual_profile(4))
        self.assertFalse(reused["selectable"])
        self.assertIn("Reused measured response", reused["candidates"]["old"]["reasons"][0])
        point["responses"]["high"], point["quality"]["high"] = high, receipt
        point["responses"]["high"]["imag"][0] *= -1
        mismatch = compare(virtual_profile(4))
        self.assertFalse(mismatch["selectable"])
        self.assertIn("Unverified crossover response", mismatch["candidates"]["old"]["reasons"][0])
        point["responses"]["high"]["imag"][0] *= -1

        protected = crossover_design(baseline, [48000], roles, {"high": {
            "family": "butterworth", "order": 2, "side": "highpass", "cutoff_hz": 80}})
        candidates["old"] = self.root / "protected"
        emit(protected, candidates["old"])
        profile = virtual_profile(4, peak_fs=.1)
        profile["protection"].append(protect_output(candidates["old"], 1, "crossover high 0"))
        changed = compare(profile)["candidates"]["new"]
        self.assertEqual(changed["status"], "blocked")
        self.assertTrue(any("protection" in reason for reason in changed["reasons"]))
