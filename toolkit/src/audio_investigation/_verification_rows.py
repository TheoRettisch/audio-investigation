"""One control graph per trial. Each criterion keeps its own validity and reasons."""

from fractions import Fraction

from ._formats import AudioError
from ._record_json import fields, require, words
from ._verification_values import angular_difference, compare_interval, compare_phase, limits, observe, ratio


def _evaluate(item, observation, controls, *, control=False, judgment=None):
    dependencies = [controls[k] for k in item["controls"]]
    failed = any(d["validity"] == "invalid" or d["outcome"] == "failed" for d in dependencies)
    pending = any(d["validity"] == "unresolved" or d["outcome"] == "unresolved" for d in dependencies)
    validity = "invalid" if failed else "unresolved" if pending else "valid"
    reasons = [f"{d['id']} ({d['outcome']}): {reason}" for d in dependencies
               if d["outcome"] != "passed" for reason in d["reasons"]]
    reasons.extend(observation["reasons"])
    result = dict(validity=validity, reasons=reasons)
    outcome = "inconclusive"
    if isinstance(item["outcome"], str):
        if control and judgment is not None:
            fields(judgment, "observer reason outcome")
            words(judgment, "observer reason outcome")
            require(judgment["outcome"] in ("passed", "failed", "unresolved"),
                    f"Invalid control judgment {item['id']}")
            result["judgment"] = judgment
            if not reasons:
                outcome = judgment["outcome"]
            reasons.append(judgment["reason"])
        else:
            reasons.append("Requires attributed qualitative review")
    else:
        require(judgment is None, f"Unexpected judgment for numerical control {item['id']}")
        lower, upper, target = limits(item["outcome"])
        phase = observation.get("unit") == "degrees"
        result["limits"] = [None if n is None else ratio(n) for n in (lower, upper)]
        if target is not None and "value_ratio" in observation:
            value = Fraction(*observation["value_ratio"])
            result["deviation_ratio"] = ratio(angular_difference(value, target) if phase else value - target)
        if not reasons:
            interval = [Fraction(*v) for v in observation["interval_ratios"]]
            compare = compare_phase if phase else compare_interval
            outcome, reason = compare(interval, item["outcome"])
            reasons.append(reason)
    if control:
        mapping = {"met": "passed", "contradicted": "failed", "inconclusive": "unresolved"}
        outcome = mapping.get(outcome, outcome)
    result["outcome"] = outcome
    return result


def _origin(subject, item, evidence):
    supplied = "direct" in subject or "prediction" in item and any(
        i["criterion"]["id"] == item["id"] for i in subject.get("interpretations", []))
    knowledge = item["prior_knowledge"]
    retrospective = knowledge == "after_result" or supplied and (
        "revision" in evidence or "recorded_revision" in evidence)
    return dict(origin="separate" if supplied else "plan",
                timing="retrospective" if retrospective else knowledge)


def evaluate(subject, graph, selection, trial, evidence):
    values = {}
    for key, ref in trial["observations"].items():
        try:
            values[key] = observe(graph.checks[key], evidence[ref]["entry"], graph.roles,
                                  trial.get("uncertainties", {}).get(key))
        except AudioError as exc:
            raise AudioError(exc.code, f"Trial {trial['id']}, check {key}, evidence {ref}: {exc}") from exc
    selected = {c["id"] for c in selection["controls"]}
    controls = {}
    for key in graph.dependencies:  # Topological order, independent of input order.
        if key in selected:
            item = graph.controls[key]
            check = item["check"]
            ref = trial["observations"][check]
            controls[key] = dict(id=key, check=check, observation=ref, controls=item["controls"],
                                 **_origin(subject, item, evidence[ref]),
                                 **_evaluate(item, values[check], controls, control=True,
                                             judgment=trial.get("judgments", {}).get(key)))
    trial.update(values=values, controls=controls)
    rows = []
    for expected in trial["expected"]:
        item = graph.criteria[expected["criterion"]]
        result = _evaluate(item, values[item["check"]], controls)
        for saved in trial["prior"].get(item["id"], []):
            require(saved["validity"] == "valid" or result["validity"] == saved["validity"],
                    f"Cannot clear recorded {saved['validity']} trial {saved['id']}")
            if saved["outcome"] == "inconclusive" and result["outcome"] != "inconclusive":
                result["outcome"] = "inconclusive"
                result["reasons"].append(f"Recorded use {saved['id']} was inconclusive")
        row = dict(id=f"{len(trial['id'])}:{trial['id']}:{item['id']}", trial=trial["id"],
                   **expected, controls=item["controls"], **_origin(subject, item, evidence[expected["observation"]]),
                   **result)
        rows.append(row)
    return rows
