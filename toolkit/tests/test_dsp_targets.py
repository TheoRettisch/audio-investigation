"""Scoped overrides, relative-level support and a shared reserve for all layers."""

from pathlib import Path
import tempfile
import unittest

from audio_investigation.dsp import emit, file_design, virtual_profile
from audio_investigation.dsp.targets import targets


class TargetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name) / "baseline"
        emit(file_design(48000, 1), directory)
        context = {"equipment": "virtual", "profile": "p1", "seat": "driver"}
        self.confirmed = {
            "id": "listener curve", "revision": 1, "source": "simulated fixture", "confirmation": "example",
            "context": context, "confirmed": True, "hz": [80, 1000, 10000], "override_db": [.25, 0., 0.],
            "levels": [{"setting": -20, "adjustment_db": [4., 1., 0.]},
                       {"setting": 0, "adjustment_db": [0., 0., 0.]}]}
        self.options = {
            "directory": directory, "profile": virtual_profile(1, reserve_db=3., peak_fs=.5),
            "hz": [80, 1000, 10000], "context": context, "selected": "personalized",
            "level": {"unit": "relative", "setting": -10, "reference": 0},
            "confirmations": [self.confirmed],
            "observations": [{"source": "measured-grid", "role": "fit", "model": "fixture",
                              "response_db": [0., 0., 0.], "scatter_db": [0., 0., 0.],
                              "seat": "driver", "position": "center"}]}

    def test_scoped_profile_suppresses_missing_noise_and_out_of_support_settings(self):
        report = targets(**self.options)
        self.assertEqual(report["selected"], "personalized")
        self.assertEqual(report["references"]["personalized"]["combined_db"], [2.25, .5, 0.])
        self.assertEqual(report["references"]["neutral"]["target_db"], [0., 0., 0.])
        self.assertEqual(report["environment"]["status"], "withheld")
        self.options["level"]["setting"] = -30
        self.assertIn("Outside", targets(**self.options)["loudness"]["reason"])
        self.options["level"]["setting"] = 0
        for method in ("fixed", "continuous", "personalized"):
            result = targets(**self.options, loudness=method,
                             fixed={"range": [-20, 0], "adjustment_db": [1., 0., 0.]},
                             continuous={"range": [-20, 0], "db_per_unit": [.1, 0., 0.]})
            self.assertEqual(result["loudness"]["status"], "active")
            self.assertEqual(result["loudness"]["adjustment_db"], [0., 0., 0.])
        self.options["confirmations"].append(dict(self.confirmed, revision=2, allow=False))
        self.assertEqual(targets(**self.options)["selected"], "baseline")
        self.options["confirmations"] = [dict(self.confirmed, context={"seat": "passenger"})]
        unavailable = targets(**self.options)
        self.assertNotIn("personalized", unavailable["references"])
        self.assertIn("neutral", unavailable["selectable"])

    def test_equal_length_grids_do_not_transfer_listening_or_level_adjustments(self):
        refinement = dict(self.confirmed, id="refinement", adjustment_db=[.1, 0., 0.])
        request = dict(self.options, refinements=[refinement])
        self.assertAlmostEqual(targets(**request)["references"]["personalized"]["combined_db"][0], 2.35)
        changed = targets(**dict(request, hz=[4000, 8000, 16000]))
        self.assertEqual(changed["selected"], "baseline")
        self.assertNotIn("refined", changed["references"])
        self.assertNotIn("personalized", changed["references"])
        self.assertEqual(changed["references"]["baseline"]["combined_db"], [0., 0., 0.])
        self.assertEqual({row["id"] for row in changed["withheld"]}, {"listener curve", "refinement"})
        del self.confirmed["hz"]
        missing = targets(**self.options)
        self.assertEqual(missing["selected"], "baseline")
        self.assertEqual(missing["loudness"]["status"], "withheld")

    def test_joint_compensation_cannot_spend_the_same_headroom_twice(self):
        env = {"source": "simulated noise", "background_db": [60., 55., 40.], "reference_db": [56., 55., 40.],
               "masking_fraction": .25, "max_db": 2.,
               "hvac": {"state": "low", "adjustment_db": [.25, 0., 0.]},
               "telemetry": {"source": "vehicle model", "unit": "km/h", "setting": 30,
                             "levels": [{"setting": 0, "adjustment_db": [0., 0., 0.]},
                                        {"setting": 60, "adjustment_db": [.5, 0., 0.]}]}}
        common = dict(self.options, environment=env, max_boost_db=5.)
        combined = targets(**common)
        self.assertAlmostEqual(combined["available_boost_db"], 3.0206, places=4)
        self.assertEqual(combined["environment"]["adjustment_db"], [1.5, 0., 0.])
        self.assertIn("reserve", combined["references"]["personalized"]["reasons"][0])
        self.assertEqual(combined["selected"], "unchanged")
        self.assertEqual(targets(**common, loudness="off")["selected"], "personalized")
        self.assertEqual(targets(**common, apply_environment=False)["selected"], "personalized")
        constrained = targets(**self.options, custom={"bass": [1., 0., 0.]},
                              band_hz=[100, 10000], loudness="off")
        self.assertNotIn("custom:bass", constrained["selectable"])
        self.assertIn("unchanged", constrained["selectable"])

    def test_requested_target_must_fit_the_lowest_emitted_design_rate(self):
        both = self.options["directory"].parent / "two-rates"
        emit(file_design(48000, 1), both, [96000, 48000])
        request = dict(self.options, directory=both, loudness="off", hz=[80, 22000, 30000],
                       custom=dict(upper=[0., 0., 2.], lower=[0., 2., 0.]), selected="custom:upper")
        report = targets(**request)
        self.assertEqual(report["support"], [True, True, False])
        self.assertNotIn("custom:upper", report["selectable"])
        self.assertEqual(report["references"]["custom:upper"]["target_db"][-1], 2.)
        self.assertIn("custom:lower", report["selectable"])
        self.assertIn("unchanged", report["selectable"])
        self.assertEqual(targets(**request, rates=[96000])["selected"], "custom:upper")
