"""Protection, simultaneous peaks and observed peaks are independent constraints."""

from pathlib import Path
import tempfile
import unittest

import numpy as np

from audio_investigation.dsp import (
    emit, file_design, gain_budget, load_variant, parse_graph, protect_output, rebalance, render,
    virtual_profile,
)


def summing_design():
    design = file_design(48000, 3, 2)
    config = design["config"]
    config["mixers"]["sum"] = {
        "channels": {"in": 3, "out": 2},
        "mapping": [
            {"dest": 0, "sources": [{"channel": 0}, {"channel": 1}]},
            {"dest": 1, "sources": [{"channel": 1}, {"channel": 2}]},
        ],
    }
    config["filters"] = {
        "post": {"type": "Gain", "parameters": {"gain": .25, "scale": "linear"}},
    }
    config["pipeline"] = [
        {"type": "Mixer", "name": "sum"},
        {"type": "Filter", "names": ["post"]},
    ]
    return design


class EquipmentTests(unittest.TestCase):
    def test_quiet_example_cannot_grant_headroom_or_supply_analog_limits(self):
        graph = parse_graph(summing_design()["config"])
        profile = virtual_profile(3, peak_fs=1.)
        profile["inputs"][2]["name"] = "navigation"
        profile["inputs"][2]["peak_fs"] = .5
        profile["equipment"].append({
            "kind": "converter", "id": "out", "revision": 1, "source": "fixture",
            "conditions": profile["conditions"], "precision_bits": 16,
            "limits": [{"id": "rail", "node": "output", "channel": 0,
                        "unit": "V_peak", "upper": None, "uncertainty": 0}],
        })
        data = np.array([[.1, -.1, .2], [.1, .1, -.25]])
        measured = {"source": "simulated observation", "conditions": profile["conditions"],
                    "graph": graph.binding, "peaks_fs": {"stage:0": [.17, .14]}}
        result = gain_budget(graph, profile, samples=data, measured=measured)
        self.assertEqual(result["status"], "blocked")
        mixer = result["trace"][1]
        self.assertEqual(mixer["bound_fs"], [2., 1.5])
        self.assertAlmostEqual(mixer["headroom_db"][0], -6.0206, places=4)
        self.assertEqual(mixer["simulated_peaks_fs"], [.2, .15])
        self.assertEqual(mixer["measured_peaks_fs"], [.17, .14])
        self.assertEqual(result["trace"][2]["bound_fs"], [.5, .375])
        self.assertEqual(result["trace"][-1]["precision"][0]["half_step_fs"], 1 / 65536)
        self.assertIsNone(result["trace"][-1]["noise_bound_rms_fs"][0])
        self.assertIn("rail mandatory upper limit unknown", result["unresolved"])

    def test_measured_peaks_must_address_the_actual_trace_after_a_width_change(self):
        graph = parse_graph(summing_design()["config"])
        profile = virtual_profile(3)
        readings = {"stage:0": [.5, .5], "output": [.125, .125]}
        measured = dict(source="fixture", conditions=profile["conditions"], graph=graph.binding, peaks_fs=readings)
        self.assertEqual(gain_budget(graph, profile, measured=measured)["status"], "eligible")
        # Equipment rule names and out-of-range indices do not identify trace nodes.
        readings.update({"stage:sum": [1.5, 0.], "stage:2": [0., 1.5]})
        result = gain_budget(graph, profile, measured=measured)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["trace"][1]["measured_peaks_fs"], [.5, .5])
        for key in ("stage:sum", "stage:2"):
            self.assertTrue(any(key in reason for reason in result["violations"]))

    def test_multiple_precisions_and_equipment_noise_apply_once_per_device_in_either_order(self):
        graph = parse_graph(file_design(48000, 1)["config"])
        profile = virtual_profile(1, peak_fs=.25002)
        profile["inputs"][0]["noise_rms_fs"] = 0.
        common = dict(node="output", channel=0, uncertainty=0.)
        device = dict(source="fixture", revision=1, conditions=profile["conditions"])
        processor = dict(device, id="processor", kind="dsp", precision_bits=24, noise_rms_fs=.0003,
                         limits=[dict(common, id="digital", unit="FS_peak", upper=1.)])
        rail = dict(common, id="rail", unit="FS_peak", upper=.250025)
        converter = dict(device, id="converter", kind="converter", precision_bits=16, noise_rms_fs=.0001,
                         limits=[rail, dict(common, id="noise", unit="FS_rms_noise", upper=.00042)])
        # Even nearest 16-bit rounding alone exceeds the rail. The two quantizers
        # can each contribute half a code step and the noise can be correlated.
        self.assertGreater(round(.25002 * 32768) / 32768, rail["upper"])
        expected_error = 1/65536 + 1/16777216
        for order in ([processor, converter], [converter, processor]):
            profile["equipment"] = order
            result = gain_budget(graph, profile)
            self.assertEqual(result["status"], "blocked")
            self.assertIn("output[0] exceeds", result["violations"][0])
            actual = result["trace"][-1]
            self.assertAlmostEqual(actual["bound_fs"][0], .25002 + expected_error, places=14)
            self.assertAlmostEqual(actual["noise_bound_rms_fs"][0], .0004 + expected_error, places=14)
        rail["upper"] = .25004
        self.assertEqual(gain_budget(graph, profile)["status"], "eligible")

    def test_noise_follows_the_actual_path_even_without_an_upstream_noise_limit(self):
        config = file_design(48000, 2)["config"]
        config["filters"]["attenuator"] = dict(type="Gain", parameters=dict(gain=.25, scale="linear"))
        config["pipeline"].append(dict(type="Filter", names=["attenuator"]))
        graph = parse_graph(config)
        profile = virtual_profile()
        profile["inputs"][0]["noise_rms_fs"] = 0.  # The other channel remains unknown.
        device = dict(source="fixture", revision=1, conditions=profile["conditions"])
        adc = dict(device, id="adc", kind="converter", noise_rms_fs=.003,
                   limits=[dict(id="in", node="input", channel=0, unit="FS_peak", upper=1., uncertainty=0.)])
        amp = dict(device, id="amp", kind="amplifier", noise_rms_fs=.0001,
                   limits=[dict(id="out", node="output", channel=0, unit="FS_rms_noise", upper=.001,
                                uncertainty=0.)])
        profile["equipment"] = [amp, adc]
        result = gain_budget(graph, profile)
        self.assertEqual(result["status"], "eligible")
        self.assertAlmostEqual(result["trace"][-1]["noise_bound_rms_fs"][0], .00085)
        adc["noise_rms_fs"] = .004
        self.assertIn("Noise exceeds out", gain_budget(graph, profile)["violations"])
        del adc["noise_rms_fs"]
        result = gain_budget(graph, profile)
        self.assertEqual(result["status"], "unresolved")
        self.assertIsNone(result["trace"][-1]["noise_bound_rms_fs"][0])
        adc["noise_rms_fs"] = .00001
        adc["limits"].append(dict(adc["limits"][0], id="second", node="output"))
        self.assertIn("Ambiguous component placement for adc", gain_budget(graph, profile)["unresolved"])

    def test_input_trim_preserves_balance_and_protected_coefficients_across_rates(self):
        with tempfile.TemporaryDirectory() as folder:
            original, changed = Path(folder) / "old", Path(folder) / "new"
            design = summing_design()
            config = design["config"]
            config["filters"]["guard"] = {
                "type": "Biquad", "parameters": {"type": "Highpass", "freq": 80., "q": .707}}
            config["pipeline"].append({"type": "Filter", "channels": [0], "names": ["guard"]})
            emit(design, original, [48000, 96000])
            profile = virtual_profile(3, reserve_db=3., peak_fs=.5)
            profile["protection"].append(protect_output(original, 0, "guard"))
            result = rebalance(original, changed, profile)
            self.assertTrue(result["all_margins_met"])
            self.assertAlmostEqual(result["gain_db"], -3., delta=1.1e-6)
            data = np.array([[.5, .5, .25], [-.5, .5, -.5], [0., -.5, .25]])
            for rate in [48000, 96000]:
                baseline = render(load_variant(original, rate).graph, data)
                actual = render(load_variant(changed, rate).graph, data)
                np.testing.assert_allclose(actual, baseline * 10 ** (result["gain_db"] / 20), atol=1e-12)
                np.testing.assert_allclose(result["after"][str(rate)]["trace"][2]["bound_fs"],
                                           [10 ** (-3/20)] * 2, atol=1e-7)
            # A second mixer can reach a protected output around the original high-pass.
            config["mixers"]["bypass"] = {
                "channels": {"in": 2, "out": 2},
                "mapping": [{"dest": 0, "sources": [{"channel": 0}, {"channel": 1}]}]}
            config["pipeline"].append({"type": "Mixer", "name": "bypass"})
            unsafe = gain_budget(parse_graph(config), profile)
            self.assertTrue(any("bypassed protection" in v for v in unsafe["violations"]))

    def test_identical_sections_must_survive_on_every_path_to_the_output(self):
        with tempfile.TemporaryDirectory() as folder:
            original = Path(folder) / "cascade"
            design = file_design(48000, 1)
            config = design["config"]
            config["filters"]["guard"] = {
                "type": "Biquad", "parameters": {"type": "Highpass", "freq": 80., "q": .707}}
            config["pipeline"] = [{"type": "Filter", "names": ["guard", "guard"]}]
            emit(design, original)
            profile = virtual_profile(1, peak_fs=.01)
            profile["protection"].append(protect_output(original, 0, "guard"))
            self.assertEqual(gain_budget(load_variant(original, 48000).graph, profile)["status"], "eligible")
            config["pipeline"][0]["names"].pop()
            graph = parse_graph(config)
            self.assertGreater(abs(graph.transfer([20.])[0, 0, 0]), .06)
            result = gain_budget(graph, profile)
            self.assertEqual(result["status"], "blocked")
            self.assertTrue(any("bypassed protection guard" in v for v in result["violations"]))

    def test_quality_restricted_ceiling_and_unknown_sensitivity_cannot_relax_driver_limits(self):
        from audio_investigation.acoustics.quality import assess

        profile = virtual_profile(1, peak_fs=.5)
        conditions = profile["conditions"] = {"chain": "equipment", "route": "speaker", "position": "driver"}
        policy = {"bands_hz": [[80, 140], [140, 200]], "conditions": conditions, "method": "sweep", "control": "c1",
                  "minimum_change_db": 1., "max_repeat_db": .5}
        observations = [
            {"source": source, "role": role, "conditions": conditions, "method": "sweep", "control": "c1",
             "clipped": False, "chain_ok": True, "environment_ok": True, "control_ok": True, "absolute_ok": True,
             "bands": [{"band_hz": band, "level_db": level, "excited": True, "coverage": 1}
                       for band in policy["bands_hz"]]}
            for source, role, level in [("t1", "fit", 85), ("t2", "repeat", 85.1)]]
        profile["equipment"].append({
            "kind": "amplifier", "id": "amp", "revision": 1, "source": "bench limit",
            "conditions": conditions, "limits": [
                {"id": "rail", "node": "output", "channel": 0, "unit": "V_peak", "upper": 2.5,
                 "uncertainty": .1},
                {"id": "range", "node": "output", "channel": 0, "unit": "Hz", "lower": 80.,
                 "upper": 200., "uncertainty": 0.}]})
        restriction = {"rule": "rail", "conditions": conditions, "source": "t1",
                       "unit": "V_peak", "upper": 2., "uncertainty": .1, "band_hz": [80, 200],
                       "purpose": "restriction", "quality": assess(policy, observations, purposes=["restriction"])}
        profile["restrictions"].append(restriction)
        graph = parse_graph(file_design(48000, 1)["config"])
        self.assertEqual(gain_budget(graph, profile, requested_band_hz=[80, 200])["status"], "unresolved")
        profile["equipment"][0]["volts_peak_per_fs"] = 4.
        result = gain_budget(graph, profile, requested_band_hz=[80, 200])
        self.assertEqual(result["status"], "blocked")
        self.assertAlmostEqual(result["trace"][-1]["ceiling_fs"][0], 1.9 / 4)
        restriction["upper"] = 4.
        result = gain_budget(graph, profile, requested_band_hz=[50, 200])
        self.assertEqual(result["status"], "blocked")
        self.assertAlmostEqual(result["trace"][-1]["ceiling_fs"][0], 2.4 / 4)
        self.assertIn("outside mandatory operating band", result["violations"][0])
        observations[0]["clipped"] = True
        restriction.update(upper=1., quality=assess(policy, observations, purposes=["restriction"]))
        result = gain_budget(graph, profile, requested_band_hz=[80, 200])
        self.assertEqual(result["limits"]["withheld_measurements"][0]["source"], "t1")
        self.assertAlmostEqual(result["trace"][-1]["ceiling_fs"][0], 2.4 / 4)
        # An absent lower endpoint cannot be supplied by a default or a measurement.
        profile["inputs"][0]["peak_fs"] = .25
        band = profile["equipment"][0]["limits"][1]
        del band["lower"]
        result = gain_budget(graph, profile, requested_band_hz=[50, 200])
        self.assertEqual(result["status"], "unresolved")
        self.assertIn("range mandatory lower limit unknown", result["unresolved"])
        band["lower"] = 0
        self.assertEqual(gain_budget(graph, profile, requested_band_hz=[50, 200])["status"], "eligible")
