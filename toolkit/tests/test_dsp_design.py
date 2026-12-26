"""Spatial correction, physical timing and post-emission eligibility at the design caller."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from audio_investigation.dsp import file_design, latency_report, load_variant, virtual_profile
from audio_investigation.dsp.design import correction, design_filters
from audio_investigation.acoustics.quality import assess


def positions():
    hz = [80, 100, 125, 250, 500, 800, 1000, 1250, 1600, 2000, 4000, 8000, 16000]
    rows = []
    for position, notch in (("center", 1), ("side", 2)):
        values = [0.] * len(hz)
        values[notch] = -12.
        values[5:8] = [2., 4., 2.]
        rows.append({"position": position, "seat": "driver", "role": "fit", "source": position,
                     "model": "generated point", "response_db": values, "scatter_db": [.1] * len(hz)})
    return hz, rows


class FilterDesignTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_renamed_position_or_reused_repeat_cannot_change_a_spatial_fit(self):
        def point(name, x, db, repeat):
            conditions = dict(position=name, frame="head", xyz_m=[x, 0, 0], precision_m=.005)
            settings = dict(conditions=conditions, method="sweep", control="same")
            policy = dict(settings, bands_hz=[[80, 120]], minimum_change_db=.5, max_repeat_db=.1)
            take = dict(settings, environment_ok=True, clipped=False, chain_ok=True, control_ok=True,
                        bands=[dict(band_hz=[80, 120], level_db=db, excited=True, coverage=1.)])
            quality = assess(policy, [dict(take, source=name, role="fit"),
                                      dict(take, source=name+"-repeat", evidence_id=repeat, role="repeat")],
                             purposes=["tonal"])
            return dict(position=name, role="fit", source=name, quality=quality,
                        response_db=[db, db], scatter_db=[0., 0.])

        rows = [point("center", 0., 0., "first"), point("other", .1, 8., "second")]
        self.assertTrue(correction([80, 120], [0., 0.], rows))
        with self.assertRaisesRegex(ValueError, "Evidence reused"):
            correction([80, 120], [0., 0.], rows + [point("alias", .05, 0., "first")])
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            correction([80, 120], [0., 0.], rows + [point("alias", .004, 0., "third")])

    def test_mobile_null_and_fixed_limits_across_policies(self):
        hz, rows = positions()
        target = [0.] * len(hz)
        target[0] = 9.
        amounts = []
        for mode in ("conservative", "evidence", "aggressive"):
            grid = correction(hz, target, rows, mode=mode, band_hz=[90, 16000], max_cut_db=3.5)
            self.assertEqual([x["adjustment_db"] for x in grid[:3]], [0., 0., 0.])
            amounts.append(grid[6]["adjustment_db"])
        np.testing.assert_allclose(amounts, [-1.95, -3.315, -3.5], atol=1e-12)
        rows[1]["diagnostic_inverse"] = True
        with self.assertRaisesRegex(ValueError, "inverse"):
            correction(hz, target, rows)

    def test_actual_families_phase_and_delay_at_two_rates(self):
        hz, rows = positions()
        profile = virtual_profile(1)
        folder = self.root / "all"
        result = design_filters(file_design(48000, 1), folder, [48000, 96000], profile,
                                hz, [0.] * len(hz), rows, taps=481)
        self.assertEqual(result["selected"], "iir")  # smaller cost inside 0.1 dB equivalence
        for rate in (48000, 96000):
            variants = {k: v["variants"][str(rate)] for k, v in result["candidates"].items()}
            self.assertAlmostEqual(variants["linear"]["latency"]["max_total_s"], 240 / rate, places=12)
            linear = np.fromfile(next((folder / "linear" / str(rate)).glob("kernel-*.raw")), "<f8")
            self.assertEqual(len(linear), 481)
            np.testing.assert_allclose(linear, linear[::-1], atol=1e-12, rtol=0)
            for family in ("minimum", "mixed", "hybrid"):
                self.assertFalse(variants[family]["effect"]["symmetric"])
                self.assertLess(variants[family]["effect"]["adjustment_db"][6], -1.)
            self.assertGreater(variants["mixed"]["effect"]["pre_energy_fraction"], 0.)
            self.assertEqual(variants["minimum"]["effect"]["pre_energy_fraction"], 0.)
        graph = load_variant(folder / "linear", 48000).graph
        self.assertIsNone(latency_report(graph, [1000])["max_total_s"])
        timing = latency_report(
            graph, [1000], terms_s={"implementation": 0., "buffering": .001, "propagation": .01},
            measurement={"source": "fixture", "seconds": .011, "includes": ["interface", "propagation"]})
        self.assertAlmostEqual(timing["max_total_s"], .017, places=12)
        profile["platform"]["max_latency_s"] = .001
        limited = design_filters(file_design(48000, 1), self.root / "limited", [48000], profile,
                                 hz, [0.] * len(hz), rows, families=["linear"])
        self.assertEqual(limited["selectable"], ["unchanged"])
        self.assertIn("Latency limit exceeded", limited["candidates"]["linear"]["reasons"][0])

    def test_infeasible_unchanged_and_rounded_variant_excluded_at_design_caller(self):
        hz, rows = positions()
        profile = virtual_profile(1)
        profile["platform"]["pole_margin"] = .2
        design = file_design(48000, 1)
        design["precision"] = "float32"
        config = design["config"]
        config["filters"]["base"] = {
            "type": "Biquad", "parameters": {
                "type": "Free", "b0": .1, "b1": 0, "b2": 0, "a1": -.7, "a2": 0}}
        config["pipeline"].append({"type": "Filter", "names": ["base"]})
        params = dict(config["filters"]["base"]["parameters"], a1=-.79999999)
        design["rate_filters"]["96000"] = {
            "rate_hz": 96000, "filters": {"base": {"type": "Biquad", "parameters": params}}}
        report = design_filters(design, self.root / "none", [48000, 96000], profile,
                                hz, [0.] * len(hz), rows, families=["linear"])
        self.assertEqual(report["selectable"], [])
        self.assertIsNone(report["selected"])
        for name in ("unchanged", "linear"):
            variants = report["candidates"][name]["decision"]["variants"]
            self.assertEqual(variants["48000"]["status"], "eligible")
            self.assertIn("stability margin", variants["96000"]["reasons"][0])
