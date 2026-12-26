"""Exercise actual serialized pole, protection, authority and prior evidence boundaries."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from audio_investigation._record_json import fingerprint
from audio_investigation.dsp import (
    compare_engine, decide, emit, file_design, latency_report, load_variant, screen, virtual_profile,
)


def permission(request):
    return {"authorized": True, "owner": "example", "owner_generation": 1,
            "session_ref": "bounded", "session_generation": 2, "recovery_ready": True}


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.candidate = self.root / "candidate"

    def test_partial_prediction_never_grants_full_apply_or_export(self):
        design = file_design(48000, 2)
        design["config"]["filters"]["other"] = {"type": "Foreign"}
        design["config"]["pipeline"].append({"type": "Filter", "names": ["other"], "channels": [1]})
        emit(design, self.candidate)
        prediction = decide(self.candidate, "prediction", outputs=[0])
        self.assertEqual(prediction["status"], "eligible")
        self.assertEqual(prediction["variants"]["48000"]["label"], "partial_prediction")
        self.assertEqual(decide(self.candidate, "prediction", outputs=[1])["status"], "blocked")
        self.assertEqual(decide(self.candidate, "export", profile=virtual_profile())["label"], "inspection_only")
        callback = Mock(side_effect=permission)
        refused = decide(self.candidate, "apply", profile=virtual_profile(), authority=callback)
        self.assertEqual(refused["status"], "blocked")
        callback.assert_not_called()

    def test_coefficient_rounding_crosses_a_known_pole_margin_only_at_one_rate(self):
        design = file_design(48000, 1)
        design["precision"] = "float32"
        config = design["config"]
        config["filters"]["recursion"] = {
            "type": "Biquad", "parameters": {
                "type": "Free", "b0": .1, "b1": 0, "b2": 0, "a1": -.79, "a2": 0}}
        config["pipeline"].append({"type": "Filter", "names": ["recursion"]})
        # Denominator z(z - .79999999) gives roots 0 and .79999999 before rounding.
        params = dict(config["filters"]["recursion"]["parameters"], a1=-.79999999)
        design["rate_filters"]["96000"] = {
            "rate_hz": 96000, "filters": {"recursion": {"type": "Biquad", "parameters": params}}}
        profile = virtual_profile(1)
        profile["platform"]["pole_margin"] = .2
        emit(design, self.candidate, [48000, 96000])
        result = decide(self.candidate, "optimization", profile=profile)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["variants"]["48000"]["status"], "eligible")
        actual = result["variants"]["96000"]
        self.assertGreater(actual["poles"][0]["radius"], .8)
        self.assertIn("stability margin", actual["reasons"][0])

    def test_equal_sample_counts_do_not_qualify_a_joint_physical_delay(self):
        design = file_design(48000, 1)
        lag = dict(type="Delay", parameters=dict(unit="samples", delay=240))
        design["config"]["filters"]["lag"] = lag
        design["config"]["pipeline"].append(dict(type="Filter", names=["lag"]))
        profile = virtual_profile(1)
        emit(design, self.root / "coordinated", [48000, 96000])
        self.assertEqual(decide(self.root / "coordinated", "export", profile=profile)["label"],
                         "qualified_export")
        design["rate_filters"]["96000"] = dict(rate_hz=96000, filters=dict(lag=lag))
        emit(design, self.candidate, [48000, 96000])
        result = decide(self.candidate, "export", profile=profile)
        self.assertEqual((result["status"], result["label"]), ("blocked", "inspection_only"))
        self.assertEqual(result["comparisons"][0]["delays"][0]["seconds"], [.005, .0025])
        self.assertTrue(all(v["status"] == "eligible" for v in result["variants"].values()))

    def test_use_rechecks_after_authority_and_rejects_replaced_kernel_or_wrong_rate(self):
        design = file_design(48000, 1)
        config = design["config"]
        config["filters"]["ir"] = {"type": "Conv", "parameters": {"type": "Values", "values": [.5]}}
        config["pipeline"].append({"type": "Filter", "names": ["ir"]})
        design["rate_filters"]["96000"] = {"rate_hz": 48000, "filters": {"ir": config["filters"]["ir"]}}
        emit(design, self.candidate, [48000, 96000])
        profile = virtual_profile(1)
        common = {"profile": profile, "rates": [48000]}
        self.assertEqual(decide(self.candidate, "optimization", profile=profile)["status"], "blocked")
        prior = decide(self.candidate, "optimization", **common)
        self.assertEqual(prior["status"], "eligible")
        self.assertEqual(decide(self.candidate, "apply", prior=prior, **common)["status"], "unresolved")
        kernel = self.candidate / "48000" / load_variant(self.candidate, 48000).record["kernels"]["ir"]["filename"]

        def after_check(request):
            self.assertEqual(request["variant"], prior["variants"]["48000"]["binding"])
            kernel.write_bytes(bytes(8))
            return permission(request)

        result = decide(self.candidate, "apply", prior=prior, authority=after_check, **common)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("kernel", result["reasons"][0])
        self.assertEqual(decide(self.candidate, "inspection", rates=[48000])["status"], "eligible")
        self.assertEqual(decide(self.candidate, "export", prior=prior, **common)["status"], "blocked")

    def test_unavailable_optional_engine_and_later_contradiction(self):
        emit(file_design(48000, 1), self.candidate)
        report = compare_engine(self.candidate, self.root / "evidence")
        profile = virtual_profile(1)

        def evaluate(required):
            evidence = {"engine": report, "require_engine": required}
            return decide(self.candidate, "optimization", profile=profile, evidence=evidence)

        self.assertEqual(evaluate(False)["status"], "eligible")
        self.assertEqual(evaluate(True)["status"], "unresolved")
        # A supplied failed comparison must not be discarded as "optional".
        report["variants"]["48000"]["status"] = report["status"] = "failed"
        del report["binding"]
        report["binding"] = fingerprint(report)
        result = evaluate(False)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("engine comparison failed", result["reasons"][0])

    def test_measured_intermediate_contradiction_stops_admission_before_authorization(self):
        design = file_design(48000, 1)
        config = design["config"]
        for name, gain in (("trim", .5), ("boost", 3.)):
            config["filters"][name] = dict(type="Gain", parameters=dict(gain=gain, scale="linear"))
        config["pipeline"].append(dict(type="Filter", names=["trim", "boost"]))
        emit(design, self.candidate)
        profile = virtual_profile(1, peak_fs=.5)
        measured = dict(source="fixture", conditions=profile["conditions"],
                        graph=load_variant(self.candidate, 48000).graph.binding, peaks_fs={"stage:0": [.25]})
        evidence = {"measured": measured}
        valid = decide(self.candidate, "apply", profile=profile, evidence=evidence, authority=permission)
        self.assertEqual(valid["status"], "eligible")
        # The local rail is 1 FS, but a 0.5 FS intermediate peak would drive the next stage to 1.5 FS.
        measured["peaks_fs"] = {"stage:0": [.5]}
        callback = Mock(side_effect=permission)
        refused = decide(self.candidate, "apply", profile=profile, evidence=evidence, authority=callback)
        callback.assert_not_called()
        self.assertEqual(refused["status"], "blocked")
        self.assertIn("stage:0[0] measured peak exceeds calculated", refused["reasons"][0])
        trace = refused["variants"]["48000"]["gain"]["trace"]
        self.assertEqual(trace[1]["measured_peaks_fs"], [.5])
        self.assertEqual(trace[2]["bound_fs"], [.75])
        evidence["require_engine"] = True
        pending = decide(self.candidate, "optimization", profile=profile, evidence=evidence)
        self.assertEqual(pending["status"], "blocked")
        self.assertTrue(any("stage:0[0]" in reason for reason in pending["reasons"]))
        self.assertTrue(any("engine evidence unavailable" in reason for reason in pending["reasons"]))

    def test_recommendation_requires_separately_bound_control_measurements(self):
        old = self.root / "control"
        design = file_design(48000, 1)
        emit(design, old)
        design["config"]["filters"]["trim"] = {"type": "Gain", "parameters": {"gain": -3.}}
        design["config"]["pipeline"].append({"type": "Filter", "names": ["trim"]})
        emit(design, self.candidate)
        a, b = [load_variant(directory, 48000) for directory in (old, self.candidate)]
        profile = virtual_profile(1)

        def observed(variant):
            return {"source": "simulated fixture", "conditions": profile["conditions"],
                    "graph": variant.graph.binding, "peaks_fs": {"output": [.1]}}

        evidence = {"measured": observed(b), "control_evidence": {"measured": observed(a)},
                    "benefit": {"48000": {"candidate": b.binding, "control": a.binding,
                                          "source": "independent fixture", "independent": True,
                                          "benefit_supported": True}}}
        options = dict(control=old, profile=profile, evidence=evidence)
        unsupported = decide(self.candidate, "recommendation", **options)
        self.assertEqual(unsupported["status"], "unresolved")
        self.assertIn("verification sources required", unsupported["reasons"][0])
        for invalid in (observed(b), None):
            with self.subTest(control_measurement=invalid):
                evidence["control_evidence"]["measured"] = invalid
                refused = decide(self.candidate, "recommendation", **options)
                self.assertEqual(refused["status"], "blocked")
                self.assertIn("Ineligible control", refused["reasons"][0])

    def test_measured_processing_cannot_erase_a_delay_added_on_one_path(self):
        old = self.root / "control"
        design = file_design(48000, 2)
        emit(design, old)
        config = design["config"]
        config["filters"]["lag"] = {"type": "Delay", "parameters": {"unit": "samples", "delay": 480}}
        config["pipeline"].append({"type": "Filter", "names": ["lag"], "channels": [1]})
        emit(design, self.candidate)
        baseline = load_variant(old, 48000).graph
        candidate = load_variant(self.candidate, 48000).graph
        profile = virtual_profile(2)
        platform = profile["platform"]
        terms = platform["latency_terms_s"]
        terms["interface"] = None
        measured = dict(source="simulated baseline", includes=["processing", "interface"], seconds=.001,
                        graph=baseline.binding, rate_hz=48000, endpoints=["digital input", "listening point"],
                        hz=[1000], routes=[[0, 0], [1, 1]])
        platform.update(max_latency_s=.005, latency_hz=[1000], measured_latency=measured)

        def compare():
            result = screen({"old": old, "delayed": self.candidate}, "old", rates=[48000], profile=profile)
            self.assertEqual(result["selectable"], ["old"])
            old_row = result["decisions"]["old"]["variants"]["48000"]
            self.assertEqual(old_row["latency"]["max_total_s"], .001)
            return result["decisions"]["delayed"]["variants"]["48000"]

        row = compare()
        self.assertIn("graph", row["latency"]["withheld_measurement"])
        self.assertIsNone(row["latency"]["max_total_s"])
        self.assertEqual(row["latency"]["missing_terms"], ["interface"])
        self.assertEqual(row["gain"]["status"], "eligible")
        self.assertEqual(row["status"], "unresolved")
        for field, value in [("routes", [[0, 0]]), ("hz", [500]), ("rate_hz", 96000),
                             ("endpoints", ["digital input", "amplifier"])]:
            with self.subTest(field=field):
                report = latency_report(baseline, [1000], terms_s=terms, measurement={**measured, field: value})
                self.assertIn(field, report["withheld_measurement"])
                self.assertIsNone(report["max_total_s"])
        # Even a matching scope cannot put a total below the 480-sample digital path.
        current = dict(measured, graph=candidate.binding, source="simulated candidate")
        short = latency_report(candidate, [1000], terms_s=terms, measurement=current)
        self.assertIn("shorter", short["withheld_measurement"])
        current["seconds"] = .011
        actual = latency_report(candidate, [1000], terms_s=terms, measurement=current)
        self.assertTrue(actual["measurement_applied"])
        self.assertAlmostEqual(actual["max_total_s"], .011)
        # A separate interface-only observation remains reusable on either graph.
        interface = dict(source="separate interface", seconds=.001, includes=["interface"])
        for graph, expected in ((baseline, .001), (candidate, .011)):
            timing = latency_report(graph, [1000], terms_s=terms, measurement=interface)
            self.assertAlmostEqual(timing["max_total_s"], expected)
        terms["interface"] = 0.
        row = compare()
        self.assertAlmostEqual(row["latency"]["max_total_s"], .010)
        self.assertEqual(row["status"], "blocked")

    def test_empty_feasible_set_and_changed_platform_or_content(self):
        design = file_design(48000, 2, 1)
        config = design["config"]
        config["mixers"]["sum"] = {
            "channels": {"in": 2, "out": 1},
            "mapping": [{"dest": 0, "sources": [{"channel": 0}, {"channel": 1}]}]}
        config["filters"]["post"] = {"type": "Gain", "parameters": {"gain": .25, "scale": "linear"}}
        config["pipeline"] = [{"type": "Mixer", "name": "sum"}, {"type": "Filter", "names": ["post"]}]
        emit(design, self.candidate)
        alternative = self.root / "changed"
        config["filters"]["post"]["parameters"]["gain"] = .1
        emit(design, alternative)
        rows = screen({"before": self.candidate, "after": alternative}, "before",
                      rates=[48000], profile=virtual_profile(2, peak_fs=1))
        self.assertFalse(rows["selectable"])
        self.assertIn("stage:0", rows["decisions"]["before"]["reasons"][0])
        profile = virtual_profile()
        content = {"sha256": "a" * 64, "channels": [0, 1], "peaks_fs": [.25, .1], "rate_hz": 48000}
        options = dict(profile=profile, content=content, authority=permission)
        valid = decide(self.candidate, "playback", **options)
        self.assertEqual(valid["status"], "eligible")
        stale = {**options, "authority": lambda req: dict(permission(req), session_generation=0)}
        self.assertEqual(decide(self.candidate, "playback", **stale)["status"], "blocked")
        content["peaks_fs"][0] = .26
        self.assertEqual(decide(self.candidate, "playback", **options)["status"], "blocked")
        profile["digital_limit_fs"] = None
        self.assertEqual(decide(self.candidate, "optimization", profile=profile)["status"], "unresolved")
        path = self.candidate / "manifest.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "version": True}))
        self.assertEqual(decide(self.candidate, "apply", rates=[48000], **options)["status"], "blocked")
