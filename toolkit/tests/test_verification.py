from copy import deepcopy
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from fractions import Fraction
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import (
    AudioError, ExperimentPlan, InvestigationRecord, VerificationReport, analyze,
    compare, detect_events, generate_stimuli, open_audio, spectrum, verify_predictions,
)
from audio_investigation._verification_values import compare_interval, compare_phase, displacement
from audio_investigation._cli import main
from test_experiment import marker_plan
from test_record import extend


def predictions(plan):
    return [dict(kind="prediction", against="other position", **p) for p in plan["predictions"]]


def record_for(plan, question="Cut?"):
    hypotheses = [dict(kind="hypothesis", **h, conditions="common timing") for h in plan["alternatives"]]
    record = InvestigationRecord.create(dict(record_id="edit", question=question, decision="repair",
                                              entries=hypotheses))
    return extend(record, *predictions(plan))


def direct(plan):
    return dict(imports=[dict(hypothesis=p["hypothesis"], prediction=p["id"]) for p in plan["predictions"]],
                **{k: plan[k] for k in ("conditions", "roles", "checks", "controls", "criteria")})


def sample_check(template, key, role, start, stop, metric="zero_count", channels=None):
    return dict(template, id=key, method="analyze", basis="native", settings={}, metric=metric,
                unit="frames" if metric == "zero_count" else "linear FS",
                inputs=[dict(role=role, frames=[start, stop], channels=channels or [0])])


def mute_recipe():
    return dict(schema_version=1, control=dict(kind="synthetic", rate_hz=48000, frames=500, channels=1,
        events=[dict(id="click", kind="marker", channel=0, start=1, stop=2, value_fs=.25)]),
        variants=[dict(id="mute", kind="mute", channels=[0], start=1, stop=2)])


def measurement(key, operation, label, /, **select):
    return dict(id=key, kind="measurement", operation=operation, result=key, source=label,
                conditions="common timing", select=select)


def assessment(report, bindings, direction="inconclusive"):
    data = report.to_dict()
    row = data["rows"][0]
    citation = dict(report="checked", report_fingerprint=data["report_fingerprint"],
                    row_id=row["id"], bindings=bindings)
    link = dict(prediction="mute", observation=bindings[row["observation"]], direction=direction,
                reason="check position", verification=citation)
    return dict(id="review", kind="assessment", hypothesis="silence", reading="limited",
                uncertainty="origin", links=[link])


def event(key, result, source, side="a", basis="original"):
    examples = result["events"]["bases"][basis]["pairs"][0]["examples"]
    hit = next(r for r in examples if side in r)
    other = "b" if side == "a" else "a"
    selector = dict(side=side, key=hit[side]["key"], scan_id=hit[side]["scan_id"])
    if hit["status"] == "matched":
        selector.update(other_key=hit[other]["key"], other_scan_id=hit[other]["scan_id"])
    return measurement(key, "compare", source, metric="event", pair=[0, 0],
                       comparison_id=result["comparison_id"], basis=basis, **selector)


class Numerics(unittest.TestCase):
    def test_phase_uses_the_whole_unwrapped_arc(self):
        target = dict(target=179, absolute_tolerance=2)
        half = Fraction(1, 2)
        for low, high, expected in [(-179, -179, "met"), (-179-half, -179+half, "inconclusive"),
                                    (-178-half, -178+half, "contradicted"), (181, 182, "inconclusive"),
                                    (-1, 359, "inconclusive")]:
            self.assertEqual(compare_phase((low, high), target)[0], expected)
        self.assertEqual(compare_phase((-1, 359), dict(target=0, absolute_tolerance=180))[0], "met")

    def test_exact_intervals_and_drifting_clocks(self):
        target = dict(target=480, absolute_tolerance=1)
        for interval, expected in [((479, 481), "met"), ((481, 482), "inconclusive"),
                                   ((482, 482), "contradicted")]:
            self.assertEqual(compare_interval(interval, target)[0], expected)
        rate = Fraction(20001, 20000)
        elapsed = Fraction(470000, 48000)
        seconds = (Fraction(470048, 48000) - Fraction(1, 96000)) / rate - elapsed
        self.assertEqual(seconds, Fraction(24, 48000) / rate)

        def convert(domain, errors=(0, 0), slope=0):
            return displacement(seconds, 48000, 48000, rate, domain, elapsed, errors, slope)
        a, b = convert("a_native"), convert("b_native")
        self.assertEqual((a[0], b[0]), (24 / rate, 24))
        self.assertEqual(compare_interval(a[1], dict(exact=24))[0], "contradicted")
        self.assertEqual(compare_interval(b[1], dict(exact=24))[0], "met")
        _, interval = convert("b_native", (Fraction(-1, 48000), 0), Fraction(1, 470000))
        self.assertEqual(interval, (22, 25))


class Files(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.sources, self.results = {}, {}
        self.plan = marker_plan()

    def write(self, name, samples):
        path = self.sources[name] = self.root / (name + ".wav")
        sf.write(path, samples, 48000)

    def document(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data))
        return str(path)

    def cli(self, args, expected=0):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            if expected == 2:
                with self.assertRaises(SystemExit) as exc:
                    main(args)
                self.assertEqual(exc.exception.code, 2)
            else:
                self.assertEqual(main(args), expected, err.getvalue())
        if expected:
            self.assertEqual(out.getvalue(), "")
            return err.getvalue()
        return json.loads(out.getvalue())

    def verify(self, request=None, **options):
        if "plan" not in options and "direct" not in (request or self.request):
            options["plan"] = ExperimentPlan.create(self.plan)
        return verify_predictions(request or self.request, sources=self.sources, results=self.results, **options)


class PairedBins(Files):
    def measure(self, a, b, low=0):
        from audio_investigation import local_output

        for label, samples in (("A", a), ("B", b)):
            self.sources[label] = self.root / (label + ".wav")
            sf.write(self.sources[label], samples.ravel(), 48000, subtype="DOUBLE")
        path = self.root / "detail"
        with local_output(path) as output, open_audio(self.sources["A"]) as x, open_audio(self.sources["B"]) as y:
            result = compare(x.select(), y.select(), phase_coherence=True, band_hz=(low, 2000),
                             window_ms=10, details=output).summary()
        self.results = {"pair": result}
        self.details = {"pair": path}
        grid = dict(bin=10, fft_frames=480, rate_hz=48000)
        evidence = []
        for check, key, unit in zip(self.plan["checks"], ("coherence", "phase"), ("unitless", "degrees")):
            check.update(id=key, metric=key, settings=grid.copy(), unit=unit,
                         inputs=[dict(role=r, frames=[0, a.size], channels=[0]) for r in ("a", "b")])
            item = measurement(key, "compare", ["A", "B"], comparison_id=result["comparison_id"],
                               metric=key, pair=[0, 0], basis="original", **grid)
            evidence.append(dict(item, result="pair"))
        self.plan["controls"][0].update(id="excited", check="coherence", outcome=dict(lower=.8))
        phase, independent = self.plan["criteria"]
        phase.update(check="phase", controls=["excited"], outcome=dict(target=0, absolute_tolerance=1))
        independent.update(check="coherence", controls=[], no_controls="direct estimate", outcome=dict(upper=.3))
        self.request = dict(schema_version=1, evidence=evidence, trials=[
            dict(id="test", observations=dict(phase="phase", coherence="coherence"))])

    def test_select_outside_preview_and_reject_late_conflicts(self):
        a = np.sin(np.arange(480) * np.pi / 24 + np.arange(64)[:, None] / 11)
        b = a.copy()
        b[40] *= -1
        self.measure(a, b)
        summary = self.results["pair"]
        summary["details"] = "missing"
        with self.assertRaisesRegex(AudioError, "omitted"):
            self.verify()
        gap = dict(id="phase", kind="gap", missing="outside preview", reason="no detail", conditions="original")
        missing = dict(self.request, evidence=[gap, dict(gap, id="coherence", missing="coherence bin")])
        self.assertEqual(self.verify(missing).to_dict()["rows"][0]["validity"], "unresolved")
        report = self.verify(result_details=self.details)
        row = report.summary()["rows"][0]
        self.assertEqual(row["outcome"], "met")
        self.assertAlmostEqual(row["bin"]["coherence"], (62/64)**2, delta=1e-8)
        self.assertEqual(row["bin"]["maximum_departure"]["window"]["b"]["frames"], [19200, 19680])
        record = extend(record_for(self.plan), *self.request["evidence"], results=self.results,
                        sources=self.sources, result_details=self.details)
        finding = record.to_dict()["revisions"][-1]["entries"][1]["finding"]
        self.assertEqual(report.to_dict()["evidence"]["phase"]["entry"]["finding"], finding)
        self.assertNotIn("bins", finding["phase_coherence"]["pair"])
        path = self.details["pair"]
        envelope = json.loads(path.read_text())
        plan = self.document("plan", ExperimentPlan.create(self.plan).to_dict())
        destination = self.root / "report"
        args = ["verify", "check", self.document("request", self.request), "--plan", plan,
                "--result", "pair", self.document("result", summary), "--result-detail", "pair", str(path),
                "--source", "A", str(self.sources["A"]), "--source", "B", str(self.sources["B"]),
                "--output", str(destination)]
        for problem, message in (("summary", "detail summary"), ("duplicate", "duplicate"),
                                 ("preview", "phase preview"), ("grid", "grid")):
            changed = deepcopy(envelope)
            rows = changed["records"]
            if problem == "summary":
                changed["summary"]["comparison_id"] = "different"
            elif problem == "duplicate":
                rows.append(rows[10])
            elif problem == "preview":
                rows[9]["phase_degrees"] = 17
            else:
                rows[-1]["frequency_hz"] += 1
            path.write_text(json.dumps(changed))
            self.assertIn(message, self.cli(args, 1))
            self.assertFalse(destination.exists())

    def test_low_coherence_fails_control_without_losing_independent_check(self):
        a = np.sin(np.arange(480) * np.pi / 24 + np.arange(8)[:, None])
        b = a.copy()
        b[:2] *= -1
        self.measure(a, b, low=999)
        report = self.verify().to_dict()
        target, independent = report["rows"]
        self.assertEqual((target["validity"], target["outcome"]), ("invalid", "inconclusive"))
        self.assertIn("low_coherence", target["reasons"])
        self.assertEqual(report["trials"][0]["controls"]["excited"]["outcome"], "failed")
        self.assertEqual(independent["outcome"], "met")

    def test_diagnostic_coherence_cannot_pass_control(self):
        # Preserve the small components exactly enough for the excitation screen.
        x = np.arange(480) * np.pi / 24
        a = np.tile(.000001 * np.sin(x), (9, 1))
        b = .000001 * np.sin(x + np.arange(9)[:, None] * np.pi / 4)
        a[-1] *= 40
        b[-1] = -a[-1]
        a[-1] += .5 * np.sin(2*x)
        b[-1] += .5 * np.sin(2*x)
        self.measure(a, b, low=999)
        for details in (None, self.details):
            report = self.verify(result_details=details)
            row = report.summary()["rows"][0]
            self.assertGreater(row["bin"]["diagnostic_coherence"], .99)
            self.assertEqual(row["validity"], "unresolved")
            self.assertIn("insufficient_joint", " ".join(row["reasons"]))
            self.assertNotIn("value_ratio", row)

    def test_physical_phase_requires_a_timing_bound(self):
        a = np.sin(np.arange(480) * np.pi / 24 + np.arange(8)[:, None])
        self.measure(a, a, low=999)
        phase = self.plan["checks"][1]
        self.plan["criteria"][0]["outcome"]["target"] = 360
        self.assertEqual(self.verify().summary()["rows"][0]["outcome"], "met")
        phase["settings"]["physical_timing"] = True
        row = self.verify().summary()["rows"][0]
        self.assertEqual(row["value_ratio"], [0, 1])
        self.assertNotIn("interval_ratios", row)
        self.assertNotIn("timing_degrees_ratio", row)
        self.assertEqual(row["outcome"], "inconclusive")
        error = dict(minus=0, plus=0, timing_seconds=.00001, reason="10 microseconds")
        self.request["trials"][0]["uncertainties"] = dict(phase=error)
        row = self.verify().summary()["rows"][0]
        self.assertEqual(row["interval_ratios"], [[-18, 5], [18, 5]])
        self.assertEqual(row["outcome"], "inconclusive")
        error["timing_seconds"] = -1
        with self.assertRaisesRegex(AudioError, "Negative timing"):
            self.verify()


class MarkerTests(Files):
    def setUp(self):
        super().setUp()
        samples = np.full(96000, .125)
        samples[[12000, 72000]] = .75
        self.write("A", samples)
        self.write("B", np.delete(samples, np.s_[48000:48480]))
        self.request = dict(schema_version=1, trials=[dict(id="pair", observations={"lead": "lead", "late": "late"})],
                            evidence=[self.hit("lead", 11000), self.hit("late", 71000)])

    def hit(self, key, start, label="B", limit=10, side="a", tolerance=11):
        with open_audio(self.sources["A"]) as a, open_audio(self.sources[label]) as b:
            result = compare(a.select(start, start + 2000), b.select(start, start + 2000),
                             events=True, event_tolerance_ms=tolerance, limit=limit).summary()
        self.results[key] = result
        return event(key, result, ["A", label], side)

    def test_linked_history_and_direct_criterion(self):
        record = record_for(self.plan)
        linked = dict(self.plan, imports=direct(self.plan)["imports"], predictions=[])
        plan = ExperimentPlan.create(linked, investigation=record)
        original = plan.to_dict()
        observed = extend(record, *self.request["evidence"], results=self.results, sources=self.sources)
        changed = dict(predictions(self.plan)[1], id="compensated", supersedes="delete",
                       outcome="fixed", change_reason="possible padding")
        later = extend(observed, changed)
        request = dict(self.request, evidence=[dict(id=k, entry=k) for k in ("lead", "late")])
        planned = self.verify(request, plan=plan, record=later).to_dict()
        self.assertEqual(planned["subject"]["prediction_history"]["delete"],
                         dict(revision=2, later=[dict(changed, revision=4)]))
        self.assertEqual(planned["evidence"]["late"]["revision"], 3)
        self.assertEqual([r["outcome"] for r in planned["rows"]], ["contradicted", "met"])
        self.assertEqual(planned["rows"][1]["origin"], "plan")
        separate = self.verify(dict(request, direct=direct(self.plan)), record=later).to_dict()
        self.assertEqual([r["outcome"] for r in separate["rows"]], ["contradicted", "met"])
        self.assertEqual(separate["rows"][1]["timing"], "retrospective")
        # A reimport must keep the new selector and the earlier exposure.
        repeat = self.hit("repeat", 71000, limit=20, side="b")
        retry = dict(self.request, direct=direct(self.plan), evidence=[self.request["evidence"][0], repeat],
                     trials=[dict(id="retry", observations=dict(late="repeat", lead="lead"))])
        report = self.verify(retry, record=later)
        report.save(self.root / "repeat")
        replay = VerificationReport.load(self.root / "repeat").to_dict()
        self.assertEqual(replay["evidence"]["repeat"]["entry"]["select"], repeat["select"])
        self.assertEqual(replay["rows"][1]["timing"], "retrospective")
        self.assertEqual(replay["trials"][0]["controls"]["common_lead"]["timing"], "retrospective")
        with self.assertRaisesRegex(AudioError, "snapshot"):
            self.verify(request, plan=plan, record=record_for(self.plan, "Different branch"))
        with self.assertRaisesRegex(AudioError, "criteria"):
            self.verify(dict(request, criteria=[dict(lower=-500)]), plan=plan, record=later)
        self.assertEqual(plan.to_dict(), original)
        self.assertEqual(later.to_dict()["revisions"][:2], record.to_dict()["revisions"])

    def test_alias_across_selection_boundary(self):
        with open_audio(self.sources["A"]) as a, open_audio(self.sources["B"]) as b:
            result = compare(a.select(71000, 73000), b.select(71000, 73000), lag_frames=0,
                             events=True, event_tolerance_ms=11).summary()
        self.results["late"] = result
        self.request["evidence"][1] = event("late", result, ["A", "B"], basis="aligned")
        late = self.plan["checks"][1]
        late.update(basis="aligned", frame_domain="b_native")
        late["settings"]["lag_frames"] = 0
        alias = deepcopy(late)
        alias["id"] = "also"
        alias["inputs"][1]["role"] = "other"
        self.plan["roles"].append(dict(id="other", origin="common"))
        self.plan["checks"].append(alias)
        self.plan["criteria"][1]["check"] = "also"
        self.sources["copy"] = self.sources["B"]
        trial = self.request["trials"][0]
        # With the alias clock still unknown, resampling could be a no-op.
        with self.assertRaisesRegex(AudioError, "also"):
            self.verify(dict(self.request, select=["late"]))
        trial["roles"] = {"other": "A"}
        self.assertIn("also", self.verify(dict(self.request, select=["late"])).summary()["excluded"])
        trial["roles"] = {"other": "copy"}
        with self.assertRaisesRegex(AudioError, "also"):
            self.verify(dict(self.request, select=["late"]))
        trial["observations"]["also"] = "late"
        trial["roles"]["other"] = "B"
        saved = self.verify().to_dict()["trials"][0]
        self.assertEqual([e["criterion"] for e in saved["expected"]], ["fixed", "advanced"])
        self.assertEqual(saved["controls"]["common_lead"]["outcome"], "passed")

    def test_revise_cited_limits_only_with_the_matching_previous_report(self):
        self.plan["criteria"][1]["outcome"] = dict(exact=-479)
        observed = extend(record_for(self.plan), *self.request["evidence"],
                          results=self.results, sources=self.sources)
        original = self.verify(record=observed)
        uncited = self.verify()
        saved = extend(observed, assessment(original, dict(lead="lead", late="late")),
                       results={"checked": original}, sources=self.sources)
        self.plan["checks"][1]["id"] = "revised"
        for criterion in self.plan["criteria"]:
            criterion.update(id=criterion["id"] + "-new", check="revised",
                             outcome=dict(target=criterion["outcome"]["exact"], absolute_tolerance=1),
                             prior_knowledge="after_result", clues="known marker")
        request = dict(schema_version=1, evidence=[dict(id=k, entry=k) for k in ("late", "lead")],
                       trials=[dict(id="again", observations=dict(revised="late", lead="lead"))])
        with self.assertRaisesRegex(AudioError, "Different recorded criterion"):
            self.verify(request, record=saved)
        request["revision"] = dict(reason="Sensitivity to placement", changes="allow one frame",
                                   correspondence={"revised": "late"}, development=[])
        with self.assertRaisesRegex(AudioError, "Different recorded criterion"):
            self.verify(request, record=saved, previous=uncited)
        for route in ({}, dict(direct=direct(self.plan))):
            report = self.verify(dict(request, **route), record=saved, previous=original).to_dict()
            self.assertEqual(report["history"][0]["rows"], original.to_dict()["rows"])
            self.assertEqual(report["history"][0]["rows"][1]["outcome"], "contradicted")
            self.assertEqual(report["rows"][1]["outcome"], "met")
            self.assertEqual(report["rows"][1]["material"], "reused")
        self.plan["criteria"][1].update(controls=[], no_controls="omit the lead")
        with self.assertRaisesRegex(AudioError, "recorded controls"):
            self.verify(request, record=saved, previous=original)

    def test_conflicting_role_and_shifted_lead(self):
        samples, _ = sf.read(self.sources["B"])
        samples[[12000, 12002]] = [.125, .75]
        self.write("shift", samples)
        self.request["evidence"][1] = self.hit("late", 71000, "shift")
        for options in ({}, dict(direct=direct(self.plan))):
            with self.assertRaisesRegex(AudioError, "role b"):
                self.verify(dict(self.request, **options), record=record_for(self.plan))
        self.request["evidence"][0] = self.hit("lead", 11000, "shift")
        report = self.verify().to_dict()
        self.assertEqual(report["trials"][0]["values"]["lead"]["value_ratio"], [2, 1])
        self.assertEqual(report["trials"][0]["values"]["late"]["value_ratio"], [-480, 1])
        self.assertEqual([(r["validity"], r["outcome"]) for r in report["rows"]],
                         [("invalid", "inconclusive")] * 2)
        self.request["evidence"][0] = dict(id="lead", kind="gap", missing="lead",
                                            conditions="no pilot", reason="absent")
        self.assertEqual(self.verify().to_dict()["rows"][0]["validity"], "unresolved")

    def test_one_sided_lead_retains_reported_reason(self):
        for v in self.plan["checks"][0]["inputs"]:
            v["frames"] = [11968, 13968] if v["role"] == "a" else [11968, 12048]
        with open_audio(self.sources["A"]) as a, open_audio(self.sources["B"]) as b:
            result = compare(a.select(11968, 13968), b.select(11968, 12048),
                             events=True, event_tolerance_ms=11).summary()
        self.results["lead"] = result
        self.request["evidence"][0] = event("lead", result, ["A", "B"])
        data = self.verify().to_dict()
        self.assertIn("unsupported", data["trials"][0]["controls"]["common_lead"]["reasons"])
        self.assertEqual(data["rows"][1]["validity"], "unresolved")
        self.request["evidence"][0]["select"].update(other_key="guess", other_scan_id="other")
        with self.assertRaisesRegex(AudioError, "One-sided"):
            self.verify()

    def test_indirect_lead_and_attributed_review(self):
        trial = self.request["trials"][0]
        review = dict(self.plan["checks"][0], id="review", method="qualitative", inputs=[], settings={})
        for field in ("basis", "unit", "metric"):
            del review[field]
        self.plan["checks"].append(review)
        self.plan["controls"].append(dict(id="origin", check="review", outcome="confirmed",
                                          controls=["common_lead"], prior_knowledge="before_check",
                                          rationale="independent origin check"))
        for item in self.plan["criteria"]:
            item["controls"] = ["origin"]
        record = extend(record_for(self.plan), dict(kind="report", observer="editor", id="account",
                                                   conditions="pair", account="same start"))
        self.request["evidence"].append(dict(id="opinion", entry="account"))
        trial["observations"]["review"] = "opinion"
        self.assertEqual(self.verify(record=record).to_dict()["rows"][0]["validity"], "unresolved")
        trial["judgments"] = dict(origin=dict(observer="editor", outcome="passed"))
        with self.assertRaisesRegex(AudioError, "reason"):
            self.verify(record=record)
        trial["judgments"]["origin"]["reason"] = "same start"
        self.assertEqual(self.verify(record=record).to_dict()["rows"][1]["outcome"], "met")
        trial["observations"]["late"] = "opinion"
        self.request["evidence"].pop(1)
        with self.assertRaisesRegex(AudioError, "measurement"):
            self.verify(record=record)
        samples, _ = sf.read(self.sources["B"])
        samples[0] = .25
        self.write("other", samples)
        trial["observations"]["late"] = "late"
        self.request["evidence"].append(self.hit("late", 71000, "other"))
        with self.assertRaisesRegex(AudioError, "role b"):
            self.verify(record=record)

    def test_qualitative_control_requires_its_prepared_recording_through_citation(self):
        from test_record import conclusion

        self.plan["recipe"] = mute_recipe()
        self.plan["roles"].append(dict(id="baseline", origin="other", member="mute"))
        review = dict(self.plan["checks"][0], id="review", method="qualitative", settings={},
                      inputs=[dict(role="baseline", channels=[0], frames=[0, 500])])
        for field in ("basis", "unit", "metric"):
            del review[field]
        self.plan["checks"].append(review)
        self.plan["controls"].append(dict(id="reviewed", check="review", outcome="accepted",
            controls=[], prior_knowledge="before_check", rationale="review the muted baseline"))
        self.plan["controls"][0]["controls"] = ["reviewed"]
        record = extend(record_for(self.plan), dict(kind="report", observer="editor", id="account",
                                                   conditions="baseline", account="accepted"))
        self.request["evidence"].append(dict(id="opinion", entry="account"))
        trial = self.request["trials"][0]
        trial["observations"]["review"] = "opinion"
        trial["judgments"] = dict(reviewed=dict(observer="editor", outcome="passed", reason="reviewed"))
        with self.assertRaisesRegex(AudioError, "role baseline"):
            self.verify(record=record)
        made = generate_stimuli(ExperimentPlan.create(self.plan), self.root / "made")
        self.sources.update(V=self.root / "made/variant-001.wav", C=made["control"])
        trial["roles"] = dict(baseline="V")
        with self.assertRaisesRegex(AudioError, "preparation"):
            self.verify(record=record)
        trial["preparations"] = dict(review=dict(manifest="made", variant_id="mute", control="C", variant="V"))
        manifests = dict(made=made["manifest"])
        report = self.verify(record=record, manifests=manifests)
        self.assertEqual(report.to_dict()["rows"][0]["outcome"], "contradicted")
        note = assessment(report, dict(lead="lead", late="late", opinion="account"), "contradicts")
        saved = extend(record, *self.request["evidence"][:2], note, manifests=manifests,
                       results=dict(self.results, checked=report.to_dict()), sources=self.sources)
        saved.save(self.root / "record")
        reopened = InvestigationRecord.load(self.root / "record")
        row = reopened.to_dict()["revisions"][-1]["entries"][-2]
        self.assertEqual(row["assignments"]["baseline"]["label"], "V")
        with self.assertRaisesRegex(AudioError, "manifest"):
            extend(reopened, conclusion("review"), sources=self.sources)
        extend(reopened, conclusion("review"), sources=self.sources, manifests=manifests)

    def test_cite_only_mute_then_retry_deletion_with_another_preview(self):
        samples, _ = sf.read(self.sources["B"])
        samples[[12000, 12002]] = [.125, .75]
        self.write("B", samples)
        self.request["evidence"] = [self.hit("lead", 11000), self.hit("late", 71000)]
        other = dict(self.plan["checks"][1], id="deletion")
        self.plan["checks"].append(other)
        self.plan["criteria"][1]["check"] = "deletion"
        self.request["trials"][0]["observations"].update(deletion="late", pilot="missing")
        self.plan["checks"].append(sample_check(other, "pilot", "a", 0, 100))
        control = self.plan["controls"][0]
        self.plan["controls"].append(dict(control, id="baseline", check="pilot"))
        for item in self.plan["criteria"]:
            item["controls"].append("baseline")
        self.request["evidence"].append(dict(id="missing", kind="gap", missing="pilot",
                                             reason="not measured", conditions="no pilot"))
        self.plan["criteria"].append(dict(self.plan["criteria"][0], id="raw", controls=[],
                                           no_controls="digital position alone"))
        record = record_for(self.plan)
        report = self.verify()
        observed = extend(record, *self.request["evidence"], results=self.results, sources=self.sources)
        bindings = {"lead": "lead", "late": "late", "missing": "missing"}

        def cite(bindings, report_input=report):
            return extend(observed, assessment(report, bindings),
                          results={"checked": report_input}, sources=self.sources)
        with self.assertRaisesRegex(AudioError, "complete"):
            cite({"late": "late", "lead": "lead"})
        with self.assertRaisesRegex(AudioError, "Different observation"):
            cite(dict(bindings, lead="late"))
        from audio_investigation._record_json import fingerprint
        for tamper in ("rows", "roles"):
            malformed = report.to_dict()
            if tamper == "rows":
                malformed["rows"].pop(1)
            else:
                malformed["trials"][0]["assignments"]["b"]["label"] = "A"
            del malformed["report_fingerprint"], malformed["history"]
            malformed.update(report_fingerprint=fingerprint(malformed), history=[])
            with self.assertRaisesRegex(AudioError, "Inconsistent verification"):
                cite(bindings, malformed)
        path = self.root / "assessed.json"
        cite(bindings).save(path)
        saved = InvestigationRecord.load(path)
        mute, deletion, independent, review = saved.to_dict()["revisions"][-1]["entries"]
        self.assertEqual(review["links"][0]["trial"], mute["id"])
        self.assertEqual(independent["validity"], "valid")
        self.assertEqual(deletion["validity"], "invalid")
        self.assertEqual(deletion["assignments"]["b"]["label"], "B")
        self.assertEqual([c["outcome"] for c in deletion["controls"]], ["failed", "unresolved"])
        self.assertEqual(deletion["verification"]["value"]["value_ratio"], [-480, 1])
        self.request["evidence"][1] = self.hit("late", 71000, limit=20, side="b")
        self.request["direct"] = direct(self.plan)
        retry = self.verify(record=saved).to_dict()
        self.assertEqual(retry["rows"][1]["validity"], "invalid")
        self.assertNotEqual(deletion["verification"]["evidence"]["select"]["comparison_id"],
                            retry["evidence"]["late"]["entry"]["select"]["comparison_id"])
        self.request["direct"]["criteria"][1]["controls"] = ["baseline"]
        with self.assertRaisesRegex(AudioError, "recorded controls"):
            self.verify(record=saved)
        self.request["direct"]["criteria"][1]["controls"] = ["common_lead", "baseline"]
        self.request["evidence"][0] = self.hit("lead", 71000)
        with self.assertRaisesRegex(AudioError, "own observation"):
            self.verify(record=saved)

    def test_revision_and_historical_inspection(self):
        first = self.verify()
        trial = self.request["trials"][0]
        trial["material"] = dict(parents=[], reservation="pair held out", fixed="before capture",
                                 independent="different session", reason="same predictions")
        self.request["revision"] = dict(reason="recheck lead", changes="new timing reference",
                                        correspondence={"late": "late"}, development=[])
        self.plan["checks"][0]["settings"]["event_tolerance_ms"] = 10
        self.request["evidence"][0] = self.hit("lead", 11000, tolerance=10)
        revised = self.verify(previous=first)
        self.assertEqual(revised.to_dict()["rows"][0]["material"], "reused")
        # A renamed crop shares its parent despite changing both file hashes.
        original = first.to_dict()["trials"][0]["assignments"]["a"]["identity"]["sha256"]
        for key in ("A", "B"):
            self.write(key, sf.read(self.sources[key])[0][:80000])
        trial["material"]["parents"] = [original]
        self.request["evidence"] = [self.hit("lead", 11000, tolerance=10), self.hit("late", 71000)]
        row = self.verify(previous=revised).to_dict()["rows"][0]
        self.assertEqual((row["material"], row["shared"]), ("reused", [original]))
        del trial["material"]["parents"]
        self.assertEqual(self.verify(previous=revised).to_dict()["rows"][0]["material"], "unknown")
        path = self.root / "report"
        revised.save(path)
        self.sources["A"].unlink()
        opened = VerificationReport.load(path)
        self.assertEqual(opened, revised)
        self.assertEqual(opened.to_dict()["history"][0]["rows"][0]["outcome"], "contradicted")

        def race(staged, output):
            Path(output).write_text("another writer")
            raise FileExistsError()
        target = self.root / "late"
        with patch("audio_investigation._details.os.link", race), self.assertRaisesRegex(AudioError, "exists"):
            opened.save(target)
        self.assertEqual(target.read_text(), "another writer")

    def test_cli_orders_marker_sources_and_waits_for_close(self):
        plan = ExperimentPlan.create(self.plan)
        self.request["trials"].append(dict(id="absent", gap="not delivered"))
        path = self.root / "trial"
        args = ["verify", "check", self.document("request", self.request),
                "--plan", self.document("plan", plan.to_dict()), "--output", str(path), "--full"]
        for key in ("late", "lead"):
            args.extend(["--result", key, self.document(key, self.results[key])])
        for key in ("B", "A"):
            args.extend(["--source", key, str(self.sources[key])])
        self.cli([*args, "--manifest", "missing"], 2)

        @contextmanager
        def closing(*args, **kwargs):
            with open_audio(*args, **kwargs) as source:
                yield source
            raise AudioError("io_error", "changed before close")
        with patch("audio_investigation._findings.open_audio", closing):
            self.assertIn("changed before close", self.cli(args, 1))
        self.assertFalse(path.exists())
        data = self.cli(args)
        association = data["evidence"]["late"]["entry"]["finding"]["association"]
        self.assertEqual([association[k]["anchor_frame"] for k in "ab"], [72000, 71520])
        self.assertEqual([r["outcome"] for r in data["rows"]],
                         ["contradicted", "met", "inconclusive", "inconclusive"])
        self.assertEqual(data, self.verify().to_dict())
        self.sources["A"].unlink()
        self.assertEqual(self.cli(["verify", "show", str(path), "--full"]), data)


class ScopeTests(Files):
    def setUp(self):
        super().setUp()
        samples = np.zeros((500, 3))
        samples[:, 0] = .25
        samples[[150, 350], 1] = .75
        self.write("file", samples)
        self.plan["checks"] = [sample_check(self.plan["checks"][0], "level", "a", 100, 300, "rms_fs", [2, 0])]
        self.check = self.plan["checks"][0]
        self.plan["controls"] = []
        for c in self.plan["criteria"]:
            c.update(check="level", controls=[], no_controls="digital samples")
        self.request = dict(schema_version=1, trials=[dict(id="channel", observations={"level": "m"})],
                            evidence=[measurement("m", "analyze", "file", source_index=2, metric="rms_fs")])

    def test_channel_scope_and_missing_spectral_support(self):
        with open_audio(self.sources["file"]) as source:
            self.results["m"] = analyze(source.select(100, 300, [2, 0]))
            self.assertEqual(self.verify().to_dict()["rows"][0]["outcome"], "met")
            self.request["evidence"][0]["select"]["source_index"] = 0
            with self.assertRaisesRegex(AudioError, "channel"):
                self.verify()
            self.request["evidence"][0]["select"]["source_index"] = 2
            self.results["m"] = analyze(source.select(100, 299, [2, 0]))
            row = self.verify().to_dict()["rows"][0]
            self.assertEqual(row["outcome"], "inconclusive")
            self.assertIn("[299, 300)", row["reasons"][0])
            self.results["m"] = analyze(source.select(100, 301, [2, 0]))
            with self.assertRaisesRegex(AudioError, "outside"):
                self.verify()
            self.results["m"] = spectrum(source.select(100, 200, [2, 0]), window_frames=128)
            self.check.update(method="spectrum", metric="strongest_bin", unit="Hz", settings=dict(
                band_hz=[0, 24000], window="hann", window_frames=128, hop_frames=64, fft_frames=128))
            self.request["evidence"][0] = measurement("m", "spectrum", "file", source_index=2,
                                                      metric="strongest_bin")
            self.assertIn("insufficient_frames", self.verify().to_dict()["rows"][0]["reasons"])

    def test_requested_alignment_and_supplied_lag(self):
        self.check.update(method="compare", metric="residual_peak_fs", basis="aligned",
                          settings=dict(max_lag_frames=5),
                          inputs=[dict(role=r, frames=[0, 500], channels=[2]) for r in ("a", "b")])

        def result(**kwargs):
            with open_audio(self.sources["file"]) as source:
                v = source.select(channels=[2])
                summary = compare(v, v, **kwargs).summary()
            self.results["m"] = summary
            self.request["evidence"][0] = measurement("m", "compare", ["file", "file"], pair=[2, 2],
                comparison_id=summary["comparison_id"], basis=self.check["basis"], metric=self.check["metric"])
        result(timing="align", max_lag_frames=5)
        self.assertEqual(self.verify().to_dict()["rows"][0]["outcome"], "inconclusive")
        result(timing="estimate", max_lag_frames=5)
        with self.assertRaisesRegex(AudioError, "Unrequested"):
            self.verify()
        result(lag_frames=0)
        self.check.update(basis="original", settings={})
        with self.assertRaisesRegex(AudioError, "original basis"):
            self.verify()
        self.check.update(metric="lag", unit="frames", settings=dict(max_lag_frames=5))
        result(lag_frames=0)
        self.request["evidence"][0]["select"]["metric"] = "timing"
        with self.assertRaisesRegex(AudioError, "supplied lag"):
            self.verify()

    def test_estimated_lag_cannot_claim_finer_resolution_than_its_grid(self):
        self.write("pilot", np.random.default_rng(42).uniform(-.25, .25, 2000))
        with open_audio(self.sources["pilot"]) as source:
            result = compare(source.select(), source.select(), timing="estimate", max_lag_frames=4).summary()
        self.check.update(method="compare", metric="lag", unit="frames", basis="original",
                          settings=dict(max_lag_frames=4),
                          inputs=[dict(role=r, frames=[0, 2000], channels=[0]) for r in ("a", "b")])
        self.plan["criteria"][0]["outcome"] = dict(target=0, absolute_tolerance=.1)
        self.results["m"] = result
        self.request["evidence"] = [measurement("m", "compare", ["pilot", "pilot"], pair=[0, 0],
            comparison_id=result["comparison_id"], basis="original", metric="timing")]
        self.request["trials"][0]["uncertainties"] = dict(level=dict(minus=.01, plus=.01, reason="pilot"))
        report = self.verify().to_dict()
        self.assertEqual(report["trials"][0]["values"]["level"]["interval_ratios"], [[-1, 2], [1, 2]])
        self.assertEqual(report["rows"][0]["outcome"], "inconclusive")
        result["timing"]["resolution_frames"] = .01
        with self.assertRaisesRegex(AudioError, "resolution"):
            self.verify()

    def test_preview_omission_needs_a_gap(self):
        with open_audio(self.sources["file"]) as source:
            view = source.select(channels=[1])
            scan = detect_events(view, limit=1)
            omitted = detect_events(view, limit=10).summary()["findings"]["candidates"][1]
        self.results["m"] = scan
        self.check.update(method="events", metric="anchor", unit="frames",
                          inputs=[dict(role="a", frames=[0, 500], channels=[1])])
        self.request["evidence"][0] = measurement("m", "events", "file",
                                                  scan_id=omitted["scan_id"], key=omitted["key"])
        with self.assertRaisesRegex(AudioError, "fuller"):
            self.verify()
        self.request["evidence"][0] = dict(id="m", kind="gap", missing="event",
                                           conditions="limited scan", reason="omitted")
        self.assertEqual(self.verify().to_dict()["rows"][0]["outcome"], "inconclusive")

    def test_prepared_control_survives_citation_and_requires_original_relationship(self):
        from test_record import conclusion
        self.plan["recipe"] = recipe = mute_recipe()
        self.plan["roles"][1]["member"] = "mute"
        self.plan["checks"].append(sample_check(self.check, "muted", "b", 1, 2))
        self.plan["controls"] = [dict(id="clean", check="muted", outcome=dict(exact=1),
                                     prior_knowledge="before_check", controls=[], rationale="muted baseline")]
        for item in self.plan["criteria"]:
            item.pop("no_controls")
            item["controls"] = ["clean"]
        plan = ExperimentPlan.create(self.plan)
        original = generate_stimuli(plan, self.root / "one")
        recipe["control"]["events"][0]["value_fs"] = .75
        other = generate_stimuli(ExperimentPlan.create(self.plan), self.root / "two")
        variant = self.root / "one/variant-001.wav"
        self.assertEqual(variant.read_bytes(), (self.root / "two/variant-001.wav").read_bytes())
        self.sources.update(V=variant, C=original["control"])
        with open_audio(variant) as v, open_audio(self.sources["file"]) as target:
            self.results.update(m=analyze(target.select(100, 300, [2, 0])), control=analyze(v.select(1, 2)))
        self.request["evidence"].append(measurement("control", "analyze", "V", source_index=0, metric="zero_count"))
        trial = self.request["trials"][0]
        trial["observations"]["muted"] = "control"
        trial["preparations"] = dict(muted=dict(manifest="made", variant_id="mute", control="C", variant="V"))
        manifests = {"made": original["manifest"]}
        report = self.verify(plan=plan, manifests=manifests)
        with self.assertRaisesRegex(AudioError, "preparation differs"):
            verify_predictions(self.request, plan=plan, manifests={"made": other["manifest"]},
                               sources=dict(self.sources, C=other["control"]), results=self.results)
        note = assessment(report, dict(m="m", control="control"), "supports")
        record = record_for(self.plan)
        saved = extend(record, *self.request["evidence"], note, manifests=manifests,
                       results=dict(self.results, checked=report), sources=self.sources)
        args = ["--manifest", "made", original["manifest"], "--full"]
        for key, path in self.sources.items():
            args.extend(["--source", key, str(path)])
        for key, result in self.results.items():
            args.extend(["--result", key, self.document(key, result.summary())])
        data = self.cli(["verify", "check", self.document("request", self.request),
                         "--plan", self.document("plan", plan.to_dict()), *args])
        link = data["trials"][0]["preparations"]["muted"]
        self.assertEqual(link["variant_id"], "mute")
        self.assertEqual(link["manifest_fingerprint"], original["manifest_fingerprint"])
        self.assertEqual(data, report.to_dict())
        update = dict(record.parent(), entries=[*self.request["evidence"], note])
        cited = self.cli(["investigation", "extend", self.document("record", record.to_dict()),
                          self.document("update", update), "--result", "checked", self.document("report", data), *args])
        self.assertEqual(cited, saved.to_dict())
        path = self.root / "saved.json"
        saved.save(path)
        reopened = InvestigationRecord.load(path)
        decision = conclusion("review")
        extend(reopened, decision, manifests=manifests, sources=self.sources)
        with self.assertRaisesRegex(AudioError, "manifest"):
            extend(reopened, decision, sources=self.sources)
        with self.assertRaisesRegex(AudioError, "source C"):
            extend(reopened, decision, manifests=manifests, sources=dict(V=variant, file=self.sources["file"]))
        with self.assertRaisesRegex(AudioError, "Different preparation"):
            extend(reopened, decision, manifests={"made": other["manifest"]},
                   sources=dict(self.sources, C=other["control"]))
        variant.write_bytes(Path(original["control"]).read_bytes())
        with self.assertRaisesRegex(AudioError, "Source V.*differs"):
            self.verify(plan=plan, manifests=manifests)
        self.assertEqual(reopened.to_dict(), saved.to_dict())
