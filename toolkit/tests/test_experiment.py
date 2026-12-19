from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from audio_investigation import AudioError, ExperimentPlan, InvestigationRecord, generate_stimuli


def marker_plan():
    before = "before_check"
    def marker(key, start):
        return dict(id=key, condition="pair", method="compare", metric="event_displacement",
                    unit="frames", basis="original", settings=dict(event_tolerance_ms=11),
                    inputs=[dict(role=r, frames=[start, start+2000], channels=[0]) for r in ("a", "b")],
                    rationale="Check relative timing", control_material="unedited A", varied="edit",
                    fixed="clock", procedure="Associate markers", assumptions="no other edits",
                    invalid_if="ambiguous match", stop_when="one valid pair", target=key,
                    support="one unique marker per side", prerequisites=["B is missing"],
                    prior_knowledge=before)
    return dict(
        schema_version=1, question="Mute or cut?", decision="Restore time?",
        alternatives=[dict(id=k, explanation=k) for k in ("silence", "cut")],
        predictions=[dict(id=k, hypothesis=h, outcome=text, conditions="common timing",
                          prior_knowledge=before)
                     for k, h, text in (("mute", "silence", "fixed"), ("delete", "cut", "early"))],
        roles=[dict(id=k, origin="common", rate_hz=48000) for k in ("a", "b")],
        conditions=[dict(id="pair", description="Same clock")],
        checks=[marker("lead", 11000), marker("late", 71000)],
        criteria=[dict(id=k, check="late", prediction=p, outcome=dict(exact=n),
                       controls=["common_lead"], prior_knowledge=before)
                  for k, p, n in (("fixed", "mute", 0), ("advanced", "delete", -480))],
        controls=[dict(id="common_lead", check="lead", outcome=dict(exact=0),
                       controls=[], prior_knowledge=before, rationale="Independent origin")])


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "plan.json"
        self.request = marker_plan()

    def reload(self):
        plan = ExperimentPlan.create(self.request)
        plan.save(self.path)
        return ExperimentPlan.load(self.path)

    def test_prospective_identity_and_required_validity(self):
        limits = dict(target=0, absolute_tolerance=0.25)
        self.request["criteria"][0]["outcome"] = limits
        original = self.reload()
        self.assertEqual(original.summary()["checks"][0]["prerequisites"], ["B is missing"])
        limits["absolute_tolerance"] = 1
        revised = ExperimentPlan.create(self.request)
        self.assertNotEqual(original.summary()["plan_fingerprint"], revised.summary()["plan_fingerprint"])
        with self.assertRaisesRegex(AudioError, "exists"):
            revised.save(self.path)
        self.assertEqual(json.loads(self.path.read_text()), original.to_dict())
        del self.request["checks"][0]["invalid_if"]
        with self.assertRaisesRegex(AudioError, "invalid_if"):
            ExperimentPlan.create(self.request)

    def test_members_and_observation_extent(self):
        self.request["recipe"] = dict(schema_version=1, control=dict(
            kind="synthetic", frames=73000, rate_hz=48000, channels=1, events=[
                dict(id="signal", kind="noise", start=0, stop=480, channel=0, bound_fs=0.5, seed=3)]),
            variants=[dict(id=name, kind="mute", channels=[0], start=0, stop=n)
                      for name, n in (("short", 240), ("long", 480))])
        self.request["roles"][0]["member"] = "control"
        self.request["roles"][1]["member"] = "short"
        self.request["roles"].append(dict(id="c", origin="common", member="long"))
        late = self.request["checks"][1]
        other = deepcopy(late)
        other["id"] = "later"
        other["inputs"][1]["role"] = "c"
        self.request["checks"].append(other)
        self.request["criteria"].append(dict(self.request["criteria"][0], id="more", check="later"))
        self.assertEqual(self.reload().to_dict()["recipe"], self.request["recipe"])
        self.request["roles"][1]["sha256"] = "0"*64
        output = self.path.with_name("wrong")
        with self.assertRaisesRegex(AudioError, "role b"):
            generate_stimuli(ExperimentPlan.create(self.request), output)
        self.assertFalse(output.exists())
        variant = self.request["recipe"]["variants"][0]
        variant.pop("channels")
        variant["kind"] = "delete"
        with self.assertRaisesRegex(AudioError, "late.*bounds"):
            ExperimentPlan.create(self.request)
        self.request["roles"][1]["member"] = "unplanned"
        with self.assertRaisesRegex(AudioError, "unplanned"):
            ExperimentPlan.create(self.request)

    def test_shared_control_and_qualitative_review(self):
        late = self.request["checks"][1]
        review = dict(late, id="review", method="qualitative", settings={},
                      target="audible gap", prior_knowledge="after_result", clues="earlier report")
        for field in ("basis", "unit", "metric"):
            del review[field]
        self.request["checks"].append(review)
        self.request["criteria"].append(dict(id="audible", check="review", prediction="mute",
            outcome="listener reports interruption", controls=[], no_controls="individual report",
            prior_knowledge="unknown", attribution="listener"))
        result = self.reload().resolve()
        self.assertEqual(result["criteria"], self.request["criteria"])
        self.assertEqual(result["checks"], self.request["checks"])
        self.assertEqual(result["controls"], self.request["controls"])
        for bad in (dict(lower=1, upper=0), dict(exact=False), dict(exact=0, upper=1),
                    dict(target=0, absolute_tolerance=-1)):
            self.request["criteria"][0]["outcome"] = bad
            with self.assertRaises(AudioError):
                ExperimentPlan.create(self.request)

    def test_no_self_control_even_indirectly(self):
        control = self.request["controls"][0]
        control["controls"] = ["second"]
        other = dict(control, id="second", check="late")
        self.request["controls"].append(other)
        with self.assertRaisesRegex(AudioError, "Cyclic"):
            ExperimentPlan.create(self.request)
        other["controls"] = []
        with self.assertRaisesRegex(AudioError, "own measurement"):
            ExperimentPlan.create(self.request)
        other["controls"] = ["absent"]
        with self.assertRaisesRegex(AudioError, "absent"):
            ExperimentPlan.create(self.request)

    def test_control_cannot_reuse_the_target_through_a_member_alias(self):
        self.request["recipe"] = dict(schema_version=1, control=dict(
            kind="synthetic", frames=73000, rate_hz=48000, channels=1, events=[]), variants=[])
        self.request["roles"][0]["member"] = "control"
        self.request["roles"].append(dict(id="alias", origin="common"))
        lead, late = self.request["checks"]
        lead["inputs"][0].update(role="alias", member="control")
        # A different interval on the same pair is an independent timing check.
        self.assertEqual(self.reload().resolve(["late"])["checks"], [lead, late])
        for earlier, later in zip(lead["inputs"], late["inputs"]):
            earlier["frames"] = later["frames"]
        with self.assertRaisesRegex(AudioError, "own measurement"):
            ExperimentPlan.create(self.request)

    def test_displacement_clock(self):
        late = self.request["checks"][1]
        late.update(basis="corrected", settings=dict(timing_model="drift", max_lag_frames=32,
                                                     max_drift_ppm=100))
        with self.assertRaisesRegex(AudioError, "frame_domain"):
            ExperimentPlan.create(self.request)
        late["frame_domain"] = "a_native"
        saved = self.reload()
        late["frame_domain"] = "b_native"
        self.assertNotEqual(saved.summary()["plan_fingerprint"],
                            ExperimentPlan.create(self.request).summary()["plan_fingerprint"])
        self.request["roles"][0]["rate_hz"] = 44100
        with self.assertRaisesRegex(AudioError, "lead.*frame_domain"):
            ExperimentPlan.create(self.request)

    def test_timing_estimates_need_search_bounds(self):
        late = self.request["checks"][1]
        late.update(basis="corrected", frame_domain="a_native", settings=dict(timing_model="fractional"))
        with self.assertRaisesRegex(AudioError, "late.*max_lag_frames"):
            ExperimentPlan.create(self.request)
        late["settings"].update(timing_model="drift", max_lag_frames=32)
        with self.assertRaisesRegex(AudioError, "late.*max_drift_ppm"):
            ExperimentPlan.create(self.request)

    def test_import_binds_full_history_without_updating_it(self):
        prediction = self.request["predictions"].pop()
        prediction.update(prior_knowledge="after_result", clues="earlier gap")
        entries = [dict(kind="hypothesis", id="cut", explanation="cut", conditions="480 frames"),
                   dict(kind="prediction", **prediction, against="no shift")]
        request = dict(record_id="time", question="Cut?", decision="repair", entries=entries)
        record = InvestigationRecord.create(request)
        source = self.path.with_name("record.json")
        record.save(source)
        self.request["imports"] = [dict(hypothesis="cut", prediction="delete")]
        plan = ExperimentPlan.create(self.request, investigation=InvestigationRecord.load(source))
        plan.save(self.path)
        saved = ExperimentPlan.load(self.path)
        self.assertEqual(saved.summary()["investigation"]["status"], "historical")
        self.assertEqual(saved.check_record(record)["status"], "checked")
        self.assertEqual(saved.to_dict()["predictions"][-1], dict(prediction, against="no shift"))
        entries[0]["explanation"] = "different history, same prediction"
        with self.assertRaisesRegex(AudioError, "snapshot"):
            saved.check_record(InvestigationRecord.create(request))
        self.assertEqual(InvestigationRecord.load(source), record)
        self.assertEqual(ExperimentPlan.load(self.path), plan)

    def test_roles_across_control_chain(self):
        self.request["roles"].append(dict(id="base", origin="independent"))
        baseline = dict(self.request["checks"][0], id="noise", method="analyze", metric="rms_fs",
                        basis="native", unit="linear FS", settings={},
                        inputs=[dict(role="base", frames=[1, 200], channels=[1])])
        self.request["checks"].append(baseline)
        lead = self.request["controls"][0]
        self.request["controls"].append(dict(lead, id="floor", check="noise", outcome=dict(upper=0.1)))
        lead["controls"] = ["floor"]
        saved = self.reload()
        result = saved.resolve(["late"])
        self.assertEqual(result["controls"], self.request["controls"])
        self.assertEqual(result["checks"], self.request["checks"])
        baseline["inputs"][0]["role"] = "a"
        self.assertNotEqual(saved.summary()["plan_fingerprint"],
                            ExperimentPlan.create(self.request).summary()["plan_fingerprint"])
        self.request["checks"][0]["inputs"][0]["member"] = "control"
        baseline["inputs"][0]["member"] = "mute"
        with self.assertRaisesRegex(AudioError, "Conflicting member for role a"):
            ExperimentPlan.create(self.request)

    def test_cannot_split_a_marker_by_renaming_or_conversion(self):
        late = self.request["checks"].pop()
        one = dict(late, id="late_mute", settings=dict(event_tolerance_ms=11, limit=1))
        two = dict(late, id="late_delete", target="later edge", unit="seconds",
                   settings=dict(event_tolerance_ms=11.0, limit=50))
        zero = dict(late, id="zeros", inputs=late["inputs"][:1], metric="zero_count",
                    settings={}, method="analyze", basis="native")
        self.request["checks"].extend([one, two, zero])
        first, second = self.request["criteria"]
        first.update(check="late_mute")
        second.update(check="late_delete", outcome=dict(exact=-0.01))
        self.request["criteria"].append(dict(first, id="other", check="zeros"))
        saved = self.reload()
        with self.assertRaisesRegex(AudioError, "late_delete"):
            saved.resolve(["late_mute"])
        resolved = saved.resolve(["late_delete", "late_mute"])
        self.assertEqual(resolved["criteria"], [first, second])
        self.assertEqual(resolved["controls"], self.request["controls"])
        self.assertEqual(resolved["excluded"], ["zeros"])
        one.update(basis="aligned", settings=dict(lag_frames=1))
        two.update(basis="aligned", settings=dict(lag_frames=1, resample=True))
        with self.assertRaisesRegex(AudioError, "late_delete"):
            ExperimentPlan.create(self.request).resolve(["late_mute"])
        two["inputs"] = deepcopy(two["inputs"])
        two["inputs"][0]["marker"] = [71500, 71600]
        self.assertEqual(ExperimentPlan.create(self.request).resolve(["late_mute"])["criteria"], [first])
