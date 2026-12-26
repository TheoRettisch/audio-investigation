"""Independent gated impulse arithmetic and the life cycle of holdout credit."""

from copy import deepcopy
from hashlib import sha256
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation._record_json import fingerprint
from audio_investigation.acoustics.quality import assess
from audio_investigation.dsp import (
    decide, discrepancy, emit, file_design, freeze_prediction, load_variant, reserve_prediction,
    review_prediction, revoke_control, verify_prediction, virtual_profile,
)


class PredictionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.check = self.root / "check"
        self.base, self.new = self.root / "base", self.root / "new"
        self.args = (self.check, self.new, self.base)
        self.sources = {}

        design = self.design = file_design(48000, 3)
        config = design["config"]
        config["filters"] = {
            "hp": {"type": "Conv", "parameters": {"type": "Values", "values": [.5, -.5]}},
            "align": {"type": "Delay", "parameters": {"unit": "samples", "delay": 1}}}
        config["pipeline"].append({"type": "Filter", "names": ["hp", "align"]})
        emit(design, self.base)
        config["filters"]["trim"] = {"type": "Gain", "parameters": {"gain": .5, "scale": "linear"}}
        config["pipeline"].append({"type": "Filter", "names": ["trim"]})
        emit(design, self.new)

        # First difference divided by two, then one frame of silence. The gate
        # removes the first output sample but the input before it still matters.
        raw = np.array([.25, .25, 0, .2, 0, 0, .8, 0])
        wave = np.array([0., .125, 0, -.125, .1, -.1, 0, .4])
        hz = [6000, 12000]
        w = np.array([math.pi / 4, math.pi / 2])
        self.response = -.125 * np.exp(-3j * w) + .1 * np.exp(-4j * w)
        full = [[5000, 13000]]
        positions = [dict(id=label, role=role, frame="head", seat="driver", xyz_m=[x, 0, 0],
                          orientation="forward", precision_m=.005, center=role == "fit")
                     for label, role, x in [("fit", "fit", 0), ("check", "verification", .06)]]
        conditions = dict(chain="digital_virtual", time_reference="frame 0", level_reference="input",
                          level=1., level_unit="relative", temperature_c=20.)
        limits = dict(max_bias_db=.05, max_rms_db=.1, floor_fs=1e-10, digital_limit_fs=1e-10,
                      min_benefit_db=.25, max_repeat_db=.1, max_phase_deg=5., uncertainty_db=.02)
        models = {k: dict(source=k, tap="includes_baseline" if k == "left" else "post_dsp",
                          support_hz=full) for k in ("left", "right", "sub")}
        self.profile = virtual_profile(3)
        self.plan = dict(
            version=1, claim="system error", origin="simulated", rate_hz=48000, hz=hz,
            baseline=load_variant(self.base, 48000).binding, profile=fingerprint(self.profile),
            bands_hz=[[5000, 8000], [8000, 13000]], gate_frames=[2, 5], stimulus=[1.] * 3,
            target_db=(20 * np.log10(abs(1.5 * self.response))).tolist(),
            routes={"right": 1, "left": 0, "sub": 2}, pairs={"front": ["left", "right"]},
            conditions=conditions, criteria=limits, positions=positions, controls=["marker"],
            fit={"fit": dict(source="fit", repeats=["again"], conditions=conditions)},
            models={"check": models})
        self.save("fit", wave)
        self.save("again", wave)
        self.save("left", wave)
        self.save("right", raw)
        self.save("sub", raw)
        self.observed = dict(version=1, claim=self.plan["claim"], origin="simulated",
                             controls={"marker": dict(revision=1, source="fixture", status="passed")},
                             runs={})
        for arm, directory, gain in [("baseline", self.base, 1.), ("candidate", self.new, .5)]:
            digital = np.tile([0., .5, -.5, 0., 0.], (3, 1)).T * gain
            self.save(arm, digital)
            groups = {}
            for group, n in {"left": 1, "right": 1, "sub": 1, "front": 2, "system": 3}.items():
                source = arm + group
                self.save(source, wave * (gain * n))
                groups[group] = dict(source=source, support_hz=full)
            point = dict(orientation="forward", xyz_m=[.06, 0, 0], groups=groups)
            self.observed["runs"][arm] = dict(variant=load_variant(directory, 48000).binding,
                                              conditions=conditions, digital=arm, positions={"check": point})

    def save(self, name, values):
        path = self.root / (name + ".wav")
        sf.write(path, values, 48000, subtype="DOUBLE")
        self.sources[name] = path

    def freeze(self):
        # No reserved waveform is available in the pre-fit process.
        reserve_prediction(self.check, self.plan, sources={k: self.sources[k] for k in ("fit", "again")})
        return freeze_prediction(*self.args, sources={k: self.sources[k]
                                                      for k in ("fit", "again", "left", "right", "sub")})

    def verify(self):
        return verify_prediction(*self.args, self.observed, sources=self.sources)

    def measured(self, configure=None):
        # Exercise the measured intake contract with generated files. Give
        # every take a distinct noise sample beyond the five-frame gate.
        self.plan["origin"] = self.observed["origin"] = "measured"
        digests = {}
        for i, (name, path) in enumerate(self.sources.items()):
            if name in ("baseline", "candidate"):
                continue
            samples, rate = sf.read(path)
            samples[-1] = (i+1) * 1e-8
            sf.write(path, samples, rate, subtype="DOUBLE")
            digests[name] = sha256(path.read_bytes()).hexdigest()
        for name in digests.keys() - {"again"}:
            fit = name == "fit"
            conditions = dict(self.plan["conditions"], seat="driver", position="fit" if fit else "check",
                              orientation="forward", xyz_m=[0 if fit else .06, 0, 0], frame="head",
                              precision_m=.005, time_origin_s=1/48000, rate_hz=48000)
            policy = dict(conditions=conditions, method="generated", control="A", minimum_change_db=.1,
                          max_repeat_db=.1, bands_hz=[[5000, 6000], [6000, 8000], [8000, 13000]])
            bands = [dict(band_hz=b, level_db=-10, coverage=1, excited=True, timing_ok=True)
                     for b in policy["bands_hz"]]
            primary = dict(source=digests[name], role="fit" if fit else "verification", conditions=conditions,
                           method="generated", control="A", clipped=False, control_ok=True, chain_ok=True,
                           environment_ok=True, phase_ok=True, bands=bands)
            source = digests["again"] if fit else sha256(("repeat" + name).encode()).hexdigest()
            repeat = dict(primary, source=source, role="repeat", bands=deepcopy(bands))
            if configure:
                configure(name, policy, primary, repeat)
            quality = assess(policy, [primary, repeat])
            self.sources[name] = dict(path=self.sources[name], quality=quality)

    def test_measured_verification_needs_physical_placement_and_closed_band_support(self):
        def configure(name, policy, primary, repeat):
            if name == "candidatesystem":
                primary["bands"][0]["timing_ok"] = False
            if name in ("baselinesystem", "candidatefront"):
                policy["conditions"]["xyz_m"][0] = 0 if name == "baselinesystem" else .064

        self.observed["runs"]["candidate"]["positions"]["check"]["xyz_m"] = [.056, 0, 0]
        self.measured(configure)
        self.freeze()
        report = self.verify()
        check = report["comparisons"]["candidate"]["positions"]["check"]
        self.assertTrue(check["left"]["passed"])
        self.assertEqual(check["system"]["unsupported_hz"], [6000])
        self.assertIn("confirmed placement", check["front"]["withheld"])
        baseline = report["comparisons"]["baseline"]["positions"]["check"]
        self.assertIn("planned placement", baseline["system"]["withheld"])
        self.assertFalse(report["proof"]["independent"])
        self.assertFalse(report["proof"]["benefit_supported"])

    def test_measured_common_origin_rotates_once_and_recommendation_requires_current_quality(self):
        self.measured()
        frozen = self.freeze()
        model = frozen["predictions"]["baseline"]["positions"]["check"]["left"]
        response = np.array(model["real"]) + 1j * np.array(model["imag"])
        # A file starting one frame after the reference adds 45 and 90 degrees of lag.
        np.testing.assert_allclose(response, self.response * np.exp(-1j*np.pi*np.array([.25, .5])), atol=1e-14)
        report = self.verify()

        def recommendation():
            return decide(self.new, "recommendation", profile=self.profile, control=self.base,
                          evidence={"benefit": {"48000": report["proof"]}},
                          verification={"48000": {"directory": self.check, "sources": self.sources}})

        self.assertEqual(recommendation()["status"], "eligible")
        source = self.sources["candidatesystem"]
        q = source["quality"]
        # A new owner report for the same file cannot inherit a frozen approval.
        source["quality"] = assess(dict(q["policy"], max_repeat_db=.2), q["observations"])
        self.assertEqual(recommendation()["status"], "blocked")

    def test_verification_rejects_rewrapped_models_and_shared_repeat_evidence(self):
        def configure(name, policy, primary, repeat):
            if name == "baselineleft":
                data, rate = sf.read(self.root / "left.wav")
                path = self.root / "baselineleft.wav"
                sf.write(path, data, rate, format="WAVEX", subtype="DOUBLE")
                primary["source"] = sha256(path.read_bytes()).hexdigest()
            if name == "fit":
                repeat["evidence_id"] = "fit-repeat"
            if name == "candidatefront":
                primary["evidence_id"] = "fit-repeat"

        self.measured(configure)
        self.freeze()
        report = self.verify()
        for arm, group in (("baseline", "left"), ("candidate", "front")):
            row = report["comparisons"][arm]["positions"]["check"][group]
            self.assertIn("Reused measured evidence", row["withheld"])
        self.assertFalse(report["proof"]["independent"])

    def test_measured_arms_must_agree_with_each_other_and_the_frozen_limits(self):
        def configure(name, policy, primary, repeat):
            conditions = policy["conditions"]
            if name in ("baselinesystem", "candidatesystem"):
                conditions["xyz_m"][0] = .056 if name == "baselinesystem" else .064
            elif name == "candidateleft":
                conditions["time_origin_s"] = 0
            elif name == "candidateright":
                conditions["peak_centered"] = True
            elif name == "candidatesub":
                conditions["supported_hz"] = [[8000, 13000]]
            elif name == "candidatefront":
                policy["max_repeat_db"] = 1.
                repeat["bands"][0]["level_db"] = -9.5

        self.measured(configure)
        self.freeze()
        report = self.verify()
        groups = report["comparisons"]["candidate"]["positions"]["check"]
        self.assertIn("coordinates", groups["system"]["withheld"])
        self.assertIn("time origin", groups["left"]["withheld"])
        self.assertIn("peak centering", groups["right"]["withheld"])
        self.assertEqual(groups["sub"]["unsupported_hz"], [6000])
        self.assertEqual(groups["front"]["unsupported_hz"], [6000])
        self.assertFalse(report["proof"]["benefit_supported"])

    def test_gate_after_processing_and_no_reuse_of_verification(self):
        frozen = self.freeze()
        for arm, scale in (("baseline", 1.), ("candidate", .5)):
            groups = frozen["predictions"][arm]["positions"]["check"]
            for name in ("left", "right"):
                response = np.array(groups[name]["real"]) + 1j * np.array(groups[name]["imag"])
                np.testing.assert_allclose(response, self.response * scale, atol=1e-14)
        report = self.verify()
        self.assertEqual(report["status"], "verified")
        self.assertAlmostEqual(report["benefit"]["seats"]["driver"]["lower_bound_db"],
                               20 * math.log10(2) - .02)
        with self.assertRaisesRegex(ValueError, "already consumed"):
            self.verify()
        self.assertEqual(review_prediction(*self.args, sources=self.sources), report)

        def measured(directory):
            variant = load_variant(directory, 48000)
            return {"graph": variant.graph.binding, "source": "simulated fixture",
                    "conditions": self.profile["conditions"], "peaks_fs": {"output": [.1] * 3}}

        def recommend():
            return decide(self.new, "recommendation", profile=self.profile, control=self.base,
                          evidence={"benefit": {"48000": report["proof"]}, "measured": measured(self.new),
                                    "control_evidence": {"measured": measured(self.base)}},
                          verification={"48000": {"directory": self.check, "sources": self.sources}})

        self.assertEqual(recommend()["status"], "eligible")
        revoke_control(self.check, "marker", "later timing fault", source="second review")
        self.assertEqual(recommend()["status"], "blocked")
        current = review_prediction(*self.args, sources=self.sources)
        self.assertFalse(current["benefit"]["benefit_supported"])
        self.assertEqual(current["assessment"], report["id"])
        self.assertEqual(current["withdrawals"][0]["previous"]["status"], "passed")

    def test_full_grid_improvement_does_not_establish_a_narrower_benefit(self):
        # The trim worsens the low bin from +2 dB to about -4 dB while fixing the high bin.
        trim = 20 * math.log10(2)
        self.plan["target_db"] = (20 * np.log10(abs(3 * self.response)) - [2., trim]).tolist()
        self.freeze()
        report = self.verify()
        full_change = (math.hypot(2, trim) - (trim - 2)) / math.sqrt(2)
        self.assertAlmostEqual(report["benefit"]["change_db"], full_change)

        def recommend(**evidence):
            return decide(self.new, "recommendation", profile=self.profile, control=self.base,
                          evidence={"benefit": {"48000": report["proof"]}, **evidence},
                          verification={"48000": {"directory": self.check, "sources": self.sources}})

        self.assertEqual(recommend(band_hz=[5000, 13000])["status"], "eligible")
        self.assertEqual(recommend(band_hz=[6000, 12000])["status"], "eligible")
        for band, reason in [([5000, 8000], "omits frozen"), ([9000, 9500], "No checked frequency"),
                             ([4000, 13000], "Insufficient verification coverage")]:
            with self.subTest(band=band):
                row = recommend(band_hz=band)
                self.assertEqual(row["status"], "blocked")
                self.assertIn(reason, row["reasons"][0])
        mismatched = recommend(control_evidence={"band_hz": [5000, 8000]})
        self.assertIn("Control must share band_hz", mismatched["reasons"][0])

    def test_replacement_at_same_path_withholds_affected_take_after_restart(self):
        self.freeze()
        first = self.verify()
        self.save("candidatefront", np.zeros(8))
        now = review_prediction(*self.args, sources=self.sources)
        self.assertEqual(now["status"], "withheld")
        groups = now["comparisons"]["candidate"]["positions"]["check"]
        self.assertIn("Source changed", groups["front"]["withheld"])
        self.assertEqual(groups["system"], first["comparisons"]["candidate"]["positions"]["check"]["system"])
        self.assertFalse(now["proof"]["benefit_supported"])

    def test_unmatched_upstream_processing_has_no_implicit_inverse(self):
        config = self.design["config"]
        config["filters"]["hp"]["parameters"]["values"] = [.25, -.25]
        config["pipeline"].pop()
        self.new = self.root / "different"
        emit(self.design, self.new)
        self.args = (self.check, self.new, self.base)
        predicted = self.freeze()["predictions"]["candidate"]["positions"]["check"]
        self.assertIn("inverse", predicted["left"]["withheld"])
        self.assertIn("inverse", predicted["system"]["withheld"])
        self.assertEqual(predicted["right"]["support"], [True, True])

    def test_digital_disagreement_disqualifies_an_accurate_acoustic_match(self):
        self.freeze()
        self.save("candidate", np.zeros((5, 3)))
        report = self.verify()
        self.assertEqual(report["status"], "disagreed")
        self.assertFalse(report["comparisons"]["candidate"]["digital"]["passed"])
        self.assertTrue(report["comparisons"]["candidate"]["positions"]["check"]["system"]["passed"])
        self.assertFalse(report["benefit"]["benefit_supported"])

    def test_level_identical_but_inverted_repeat_prevents_reservation(self):
        self.save("again", -sf.read(self.sources["fit"])[0])
        with self.assertRaisesRegex(ValueError, "Repeated phase mismatch"):
            self.freeze()
        self.assertFalse(self.check.exists())

    def test_worse_passenger_position_vetoes_a_positive_weighted_benefit(self):
        def other(label):
            name = "passenger-" + label
            self.save(name, sf.read(self.sources[label])[0] * .5)
            return name

        plan = self.plan
        plan["positions"] += [dict(p, id="p-" + p["id"], seat="passenger",
                                  xyz_m=[p["xyz_m"][0] + .6, 0, 0]) for p in plan["positions"]]
        plan["seats"] = {"driver": {"weight": 4, "max_regression_db": 0.},
                         "passenger": {"weight": 1, "max_regression_db": .5}}
        plan["fit"]["p-fit"] = dict(plan["fit"]["fit"], source=other("fit"), repeats=[other("again")])
        plan["models"]["p-check"] = {name: dict(row, source=other(row["source"]))
                                        for name, row in plan["models"]["check"].items()}
        for run in self.observed["runs"].values():
            passenger = deepcopy(run["positions"]["check"])
            passenger["xyz_m"] = [.66, 0, 0]
            for group in passenger["groups"].values():
                group["source"] = other(group["source"])
            run["positions"]["p-check"] = passenger
        reserve_prediction(self.check, plan, sources=self.sources)
        freeze_prediction(*self.args, sources=self.sources)
        result = self.verify()
        self.assertEqual(result["status"], "verified")
        score = result["benefit"]
        self.assertAlmostEqual(score["change_db"], .6 * 20 * math.log10(2))
        self.assertEqual(score["worst_seat"], "passenger")
        self.assertIn("passenger regression", score["reasons"][0])
        self.assertFalse(score["benefit_supported"])

    def test_partial_pair_support_cannot_silently_change_the_scored_band(self):
        self.freeze()
        observed = self.observed["runs"]["baseline"]["positions"]["check"]["groups"]
        observed["front"]["support_hz"] = [[5000, 8000]]
        report = self.verify()
        self.assertEqual(report["status"], "withheld")
        group = report["comparisons"]["baseline"]["positions"]["check"]["front"]
        self.assertEqual(group["unsupported_hz"], [12000])
        self.assertIsNone(group["absolute"])
        self.assertEqual(group["bands"][0]["status"], "valid")
        self.assertFalse(report["benefit"]["benefit_supported"])


class ErrorTests(unittest.TestCase):
    def test_opposite_offsets_do_not_cancel_rms_or_allow_level_matching_to_pass(self):
        row = discrepancy([100, 200], [[50, 150], [150, 250]], [0, 0], [2, -2],
                          max_bias_db=1., max_rms_db=1., matched=True)
        self.assertEqual(row["absolute"]["bias_db"], 0.)
        self.assertEqual(row["absolute"]["rms_db"], 2.)
        self.assertEqual([x["bias_db"] for x in row["bands"]], [2., -2.])
        self.assertFalse(row["passed"])
        constant = discrepancy([100, 200], [[50, 250]], [0, 0], [2, 2],
                               max_bias_db=1., max_rms_db=1., matched=True)
        self.assertEqual(constant["matched"]["rms_db"], 0.)
        self.assertFalse(constant["passed"])
