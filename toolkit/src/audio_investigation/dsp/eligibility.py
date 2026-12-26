"""Operation-specific admission. Decisions are descriptions, never reusable permission."""

from copy import deepcopy
from itertools import combinations
import re

import numpy as np

from .._record_json import fingerprint
from ._io import distinct_rates, identity, integer, number, require
from .artifacts import load_variant, manifest_rates
from .engine import EXECUTABLE_SHA256, FLAGS, VERSION, _file_config
from .equipment import gain_budget
from .latency import latency_report, processing_cost
from .simulation import Limits, tail_length
from .verification import PROBES, READ_ERRORS, physical_comparison, probes, sample_identity, verify_variant

OPERATIONS = ("inspection", "prediction", "optimization", "export", "playback", "apply", "recommendation")


def _bound(record):
    return record.get("binding") == fingerprint({k: v for k, v in record.items() if k != "binding"})


def _status(failures, missing):
    return "blocked" if failures else "unresolved" if missing else "eligible"


def _comparison(comparison, frames, channels, limits):
    require(comparison["aligned"] is False and comparison["passed"] is True
            and comparison["frames"] == frames and len(comparison["channels"]) == channels,
            "Incomplete unshifted comparison")
    for ch, row in enumerate(comparison["channels"]):
        a, b = row["onset"], row["expected_onset"]
        if a is None or b is None:
            require(a == b and row["offset_frames"] is None, "Onset or silence mismatch")
        else:
            integer(a, "actual onset", 0, frames - 1)
            integer(b, "expected onset", 0, frames - 1)
            require(row["offset_frames"] == a - b and abs(a - b) <= limits.timing_frames,
                    "Engine timing outside declared limits")
        require(row["channel"] == ch and row["passed"] is True and row["timing_passed"] is True
                and number(row["absolute_error_fs"], "engine error", 0) <= limits.absolute_fs
                and number(row["peak_fs"], "engine peak", 0) <= limits.peak_fs,
                "Channel missing or outside declared engine limits")


def _complete_engine(row, variant, plan):
    graph = variant.graph
    limits = Limits(**plan["limits"])
    tested, endpoints = _file_config(variant)
    require(row["tested"] == identity(tested) and row["endpoints"] == endpoints
            and row["configuration"] == identity(variant.config_data)
            and row["kernels"] == variant.record["kernels"]
            and row["block_size"] == graph.block_size and row["initial_state"] == "zero"
            and row["precision"] == variant.record["precision"] and row["processing"] == "float64",
            "Wrong tested graph, kernels, endpoints or initial state")
    expected = {name: sample_identity(values) for name, values in probes(graph)}
    numerical = row["numerical"]
    require(numerical["variant"] == variant.binding and numerical["passed"] is True
            and numerical["revision"] == PROBES and numerical["limits"] == plan["limits"]
            and [p["name"] for p in numerical["probes"]] == list(expected)
            and all(p["passed"] is True and p["input"] == expected[p["name"]] for p in numerical["probes"]),
            "Incomplete numerical engine prerequisite")
    if graph.rate_hz in plan["saved_rates"]:
        expected["recording"] = None
    require([p["name"] for p in row["probes"]] == list(expected), "Incomplete engine probe set")
    for probe in row["probes"]:
        require(probe["status"] == "passed"
                and [item["args"] for item in probe["calls"]] == [
                    [*FLAGS, "--check", "graph.yml"], [*FLAGS, "graph.yml"]]
                and all(call["returncode"] == 0 for call in probe["calls"]),
                "Missing successful engine execution")
        frames = integer(probe["input"]["frames"], "tested frames", 1, 8000000)
        if probe["name"] == "recording":
            saved = probe["sources"]
            require(saved["appended_zero_frames"] >= tail_length(graph)
                    and frames % graph.block_size == 0
                    and saved["baseline"]["selection"]["frame_count"] + saved["appended_zero_frames"] == frames
                    and saved["reference"]["selection"]["frame_count"] == frames,
                    "Missing recording tail or reference")
        else:
            require(probe["input"] == expected[probe["name"]], "Incorrect engine input probe")
        for key in ("input", "simulated", "expected", "output"):
            trace = probe[key]
            width = graph.inputs if key == "input" else graph.outputs
            require(trace["frames"] == frames and trace["channels"] == width
                    and trace["format"] == "F64_LE" and trace["bytes"] == frames * width * 8
                    and re.fullmatch("[0-9a-f]{64}", trace["sha256"]), "Invalid engine trace dimensions")
        require(probe["output_bytes"] == {k: probe["output"][k] for k in ("bytes", "sha256")},
                "Mismatched engine output identity")
        for key in ("vs_reference", "vs_simulation"):
            _comparison(probe[key], frames, graph.outputs, limits)


def _engine(report, variant, rate, failures):
    """Preserve every supplied applicable contradiction even alongside a later success."""
    if report is None:
        return "missing"
    if isinstance(report, list):
        require(report and all(isinstance(item, dict) for item in report), "Invalid engine history")
        states = {_engine(item, variant, rate, failures) for item in report}
        return next(key for key in ("failed", "passed", "outstanding", "missing") if key in states)
    require(_bound(report) and report["evidence"] == "offline_file_engine" and report["version"] == 1,
            "Invalid engine evidence binding")
    row = report["variants"].get(str(rate))
    if row is None:
        return "missing"
    require(row.get("variant") == variant.binding and row["rate_hz"] == rate, "Stale engine comparison")
    # A missing backend leaves the engine check open. It cannot erase an
    # observed numerical violation under that report's declared limits.
    if row["status"] == "outstanding" and row.get("numerical"):
        if any(p["passed"] is False for p in row["numerical"]["probes"]):
            failures.append("Applicable numerical probe failed before engine comparison")
    if row["status"] in ("failed", "outstanding"):
        return row["status"]
    backend, plan = report["backend"], report["plan"]
    require(row["status"] == "passed" and backend["status"] == "available"
            and backend["sha256"] == EXECUTABLE_SHA256 and backend["version"] == VERSION
            and plan["timing"] == "unshifted" and plan["probes"] == PROBES
            and rate in plan["rates"] and plan["flags"] == FLAGS and plan["version"] == 1,
            "Incomplete engine comparison")
    _complete_engine(row, variant, plan)
    return "passed"


def _poles(graph, margin, selected=None):
    number(margin, "pole_margin", 0, 1)
    rows = []
    for i, stage in enumerate(graph.stages):
        if stage.kind != "iir" or (selected is not None and i not in selected):
            continue
        radius = float(max(abs(np.roots(stage.denominator))))
        rows.append({"stage": i, "name": stage.name, "radius": radius,
                     "margin": margin, "passed": radius < 1 and radius <= 1 - margin})
    return rows


def _platform(variant, platform, failures, missing):
    graph = variant.graph
    require(not platform.keys() - {"rates_hz", "precision", "max_taps", "max_macs_per_frame",
                                    "max_delay_s", "pole_margin", "max_latency_s", "latency_terms_s",
                                    "latency_hz", "measured_latency", "endpoints"},
            "Unrecognized platform requirement")
    if platform["rates_hz"] is not None and graph.rate_hz not in distinct_rates(platform["rates_hz"]):
        failures.append("Unsupported platform rate")
    require(isinstance(platform["precision"], list), "List the supported coefficient precisions")
    if variant.record["precision"] not in platform["precision"]:
        failures.append("Unsupported emitted precision")
    costs = processing_cost(graph)
    for key, field in (("max_taps", "longest_fir"), ("max_macs_per_frame", "macs_per_frame"),
                       ("max_delay_s", "explicit_delay_s")):
        if platform[key] is None:
            missing.append(f"Unknown mandatory {key}")
        elif costs[field] > number(platform[key], key, 0):
            failures.append(f"Exceeded {key}")
    grid = platform.get("latency_hz", [f for f in (50, 1000, 10000) if f < graph.rate_hz / 2])
    latency = latency_report(graph, grid, terms_s=platform["latency_terms_s"],
                             measurement=platform.get("measured_latency"),
                             endpoints=platform.get("endpoints", ["digital input", "listening point"]))
    limit = platform["max_latency_s"]
    if limit is not None:
        number(limit, "max_latency_s", 0)
        if latency["max_total_s"] is None:
            missing.append("Unknown end-to-end latency")
        elif latency["max_total_s"] > limit + 1e-15:
            failures.append("Latency limit exceeded")
    return costs, latency


def _content(content, graph, profile, failures):
    require(set(content) == {"rate_hz", "channels", "peaks_fs", "sha256"}
            and re.fullmatch("[0-9a-f]{64}", content["sha256"]), "Invalid content identity")
    require(integer(content["rate_hz"], "content rate") == graph.rate_hz, "Content clock mismatch")
    channels, peaks = content["channels"], content["peaks_fs"]
    require(len(channels) == len(set(channels)) == len(peaks) == graph.inputs,
            "Content channel binding mismatch")
    for channel, actual, bound in zip(channels, peaks, profile["inputs"]):
        integer(channel, "content channel", 0)
        if number(actual, "content peak", 0) > bound["peak_fs"]:
            failures.append(f"Actual content exceeds {bound['name']} input bound")


def _session(authority, request, missing, failures):
    if not callable(authority):
        missing.append("Current owner authorization required")
        return None
    receipt = authority(deepcopy(request))
    if not isinstance(receipt, dict) or receipt.get("authorized") is not True:
        failures.append("Current owner refused or could not verify authorization")
        return None
    if request["operation"] == "apply" and receipt.get("recovery_ready") is not True:
        failures.append("Missing current recovery path")
    for key in ("owner", "session_ref"):
        require(isinstance(receipt[key], str) and receipt[key].strip(), f"Missing {key}")
    for key in ("owner_generation", "session_generation"):
        integer(receipt[key], key, 1, 2**63 - 1)
    return {k: receipt[k] for k in ("owner", "owner_generation", "session_ref", "session_generation")}


def _prior(prior, profile_id, evidence_id, rate, actual):
    require(_bound(prior) and prior["status"] == "eligible"
            and prior["operation"] in ("optimization", "export", "playback", "apply", "recommendation"),
            "Previous decision is unbound or ineligible")
    require(prior["profile"] == profile_id and prior["evidence"] == evidence_id
            and prior["variants"][str(rate)]["binding"] == actual,
            "Previous decision has stale artifacts, profile or evidence")


def _evaluate(directory, rate, operation, profile, evidence, outputs, content, prior, authority,
              control, verification, failures, missing):
    variant = load_variant(directory, rate, diagnostic=True)
    graph = variant.graph
    routes = graph.routes()
    row = {"rate_hz": rate, "binding": variant.binding, "graph": graph.binding,
           "design": variant.record["design"], "precision": variant.record["precision"],
           "configuration": variant.record["config"], "kernels": variant.record["kernels"],
           "routes": routes, "diagnostics": [*variant.problems, *graph.unsupported]}
    if operation == "inspection":
        row["label"] = "inspection_only"
        return row

    require(not evidence.keys() - {"version", "revision", "policy_revision", "require_engine",
                                    "engine", "band_hz", "measured", "benefit", "control_evidence"},
            "Unknown evidence requirement")
    integer(evidence["version"], "evidence version", 1, 1)
    integer(evidence["revision"], "evidence revision")
    integer(evidence["policy_revision"], "policy revision")
    require(type(evidence.get("require_engine", False)) is bool, "Invalid engine requirement")
    engine = _engine(evidence.get("engine"), variant, rate, failures)
    row["engine"] = engine
    if engine == "failed":
        failures.append("Applicable engine comparison failed")
    elif engine != "passed" and evidence.get("require_engine"):
        missing.append("Required engine evidence unavailable")
    if prior is not None:
        _prior(prior, fingerprint(profile), fingerprint(evidence), rate, variant.binding)
        if operation == "playback" and prior["operation"] == "playback":
            require(prior["content"] == content, "Playback material changed since approval")

    selected = None
    if operation == "prediction":
        supported = [r["output"] for r in routes if r["linear"]]
        requested = supported if outputs is None else list(outputs)
        for channel in requested:
            integer(channel, "prediction output", 0, graph.outputs - 1)
        row["outputs"] = requested
        row["label"] = "complete" if len(requested) == graph.outputs else "partial_prediction"
        if not requested or len(set(requested)) != len(requested) or not set(requested) <= set(supported):
            failures.append("No supported transfer for the requested prediction outputs")
        if variant.problems and any("configuration" in problem for problem in variant.problems):
            failures.append("Changed configuration invalidates the prediction")
        selected = {i for r in routes if r["output"] in requested for i in r["stages"]}
    else:
        require(outputs is None, "A complete graph is required for this operation")
        failures.extend(row["diagnostics"])
    margin = 0 if profile is None else profile["platform"]["pole_margin"]
    if margin is None:
        missing.append("Unknown mandatory stability margin")
    else:
        row["poles"] = _poles(graph, margin, selected)
        failures.extend(f"Pole stability margin failed at {p['name']}"
                        for p in row["poles"] if not p["passed"])
    if operation == "prediction":
        if evidence.get("band_hz") is not None:
            low, high = evidence["band_hz"]
            require(number(low, "lower frequency", 0) < number(high, "upper frequency", 0, rate/2),
                    "Unsupported prediction band")
        return row
    if profile is None:
        missing.append("Missing equipment profile")
        return row
    # Missing verification cannot mask a supplied contradiction on an intact graph.
    if failures:
        return row

    if "measured" in evidence:
        require(evidence["measured"] is not None, "Supply the measured peak report")
    row["cost"], row["latency"] = _platform(variant, profile["platform"], failures, missing)
    budget = gain_budget(graph, profile, measured=evidence.get("measured"),
                         requested_band_hz=evidence.get("band_hz"))
    row["gain"] = budget
    failures.extend(budget["violations"])
    missing.extend(budget["unresolved"])
    if not failures and not missing:
        checked = verify_variant(variant, hz=row["latency"]["hz"])
        row["numerical"] = {"revision": checked["revision"], "passed": checked["passed"],
                            "binding": fingerprint(checked), "problems": checked["problems"]}
        if not checked["passed"]:
            failures.append("Emitted routing, numerical or processing check failed")
    if operation == "recommendation" and not failures and not missing:
        benefit = evidence.get("benefit")
        if not benefit or control is None:
            missing.append("Require an independently verified benefit over an eligible control")
        else:
            control_evidence = dict(evidence.get("control_evidence", {}))
            require("band_hz" not in control_evidence or "band_hz" in evidence, "Control must share band_hz")
            for key in ("band_hz", "policy_revision", "require_engine"):
                if key in evidence:
                    require(control_evidence.get(key, evidence[key]) == evidence[key],
                            f"Control must share {key}")
                    control_evidence[key] = evidence[key]
            if "measured" in evidence:
                require("measured" in control_evidence, "Missing control-specific measured evidence")
            checked = decide(control, "optimization", rates=[rate], profile=profile,
                             evidence=control_evidence)
            if checked["status"] != "eligible":
                failures.append("Ineligible control")
            else:
                baseline = checked["variants"][str(rate)]["binding"]
                proof = benefit[str(rate)]
                require(proof["control"] == baseline and proof["candidate"] == variant.binding
                        and baseline != variant.binding, "Wrong benefit comparison")
                if not verification or str(rate) not in verification:
                    missing.append("Current independent verification sources required")
                else:
                    from .prediction import verify_benefit
                    owner = verification[str(rate)]
                    row["benefit"] = verify_benefit(
                        owner["directory"], directory, control, sources=owner["sources"],
                        proof=proof, rate=rate, profile=profile, band_hz=evidence.get("band_hz"))
                    row["proof"] = proof
                    require(load_variant(control, rate).binding == baseline, "Control changed during admission")
    if operation == "playback":
        if content is None:
            missing.append("Missing current playback content")
        elif not failures and not missing:
            _content(content, graph, profile, failures)
    if operation in ("playback", "apply") and not failures and not missing:
        request = {"operation": operation, "rate_hz": rate, "variant": variant.binding,
                   "profile": budget["profile"], "content": content}
        row["session"] = _session(authority, request, missing, failures)
    if not failures and not missing:
        require(load_variant(directory, rate).binding == variant.binding,
                "Graph changed during admission")
    return row


def _joint(result, directory, role):
    """Reopen the whole set after admission. Each rate can pass in isolation."""
    graphs = []
    designs = set()
    grid = set()
    for row in result["variants"].values():
        variant = load_variant(directory, row["rate_hz"])
        expected = row["binding"] if role == "candidate" else row["proof"]["control"]
        require(variant.binding == expected, f"Changed {role} during joint admission")
        designs.add(variant.record["design"])
        graphs.append(variant.graph)
        grid.update(row["latency"]["hz"])
    require(len(designs) == 1, f"Mixed {role} designs across rates")
    for left, right in combinations(graphs, 2):
        pair = physical_comparison(left, right, sorted(grid))
        result.setdefault("comparisons", []).append(dict(pair, role=role))
        if not pair["passed"]:
            result["reasons"].append(
                f"Joint {role} routing or timing mismatch at {left.rate_hz} and {right.rate_hz} Hz")


def decide(directory, operation, *, rates=None, profile=None, evidence=None, authority=None,
           content=None, prior=None, outputs=None, control=None, verification=None):
    """Recheck the requested operation. Only 'eligible' admits this exact use."""
    require(operation in OPERATIONS, "Unknown DSP operation")
    provided = {} if evidence is None else evidence
    require(isinstance(provided, dict), "Specify a versioned evidence object")
    evidence = {"version": 1, "revision": 1, "policy_revision": 1, **provided}
    try:
        rates = manifest_rates(directory) if rates is None else distinct_rates(rates)
    except READ_ERRORS as exc:
        raise ValueError(f"Unverified requested rate set: {exc}") from exc
    require(operation not in ("apply", "playback") or len(rates) == 1,
            "Use the actual operating rate for dispatch")
    original_content = deepcopy(content)
    result = {"version": 1, "operation": operation, "rates": rates,
              "profile": fingerprint(profile), "evidence": fingerprint(evidence),
              "evidence_revision": evidence["revision"], "policy_revision": evidence["policy_revision"],
              "content": original_content, "variants": {}, "reasons": []}
    states = set()
    for rate in rates:
        failures, missing = [], []
        try:
            row = _evaluate(directory, rate, operation, profile, evidence, outputs, content,
                            prior, authority, control, verification, failures, missing)
            require(fingerprint(profile) == result["profile"] and fingerprint(evidence) == result["evidence"]
                    and content == original_content, "Inputs changed during admission")
        except READ_ERRORS as exc:
            row = {"rate_hz": rate, "binding": None}
            failures.append(f"Unverified variant: {exc}")
        row["status"] = _status(failures, missing)
        if operation == "export":
            row["label"] = "qualified_export" if row["status"] == "eligible" else "inspection_only"
        row["reasons"] = failures + missing
        states.add(row["status"])
        result["variants"][str(rate)] = row
        result["reasons"].extend(f"{rate} Hz: {reason}" for reason in row["reasons"])
    if (len(rates) > 1 and states == {"eligible"} and
            operation in ("optimization", "export", "recommendation")):
        try:
            _joint(result, directory, "candidate")
            if operation == "recommendation":
                _joint(result, control, "control")
        except READ_ERRORS as exc:
            result["reasons"].append(f"Unverified joint rate set: {exc}")
        if result["reasons"]:
            states.add("blocked")
    result["status"] = _status("blocked" in states, "unresolved" in states)
    if operation == "export":
        result["label"] = "qualified_export" if result["status"] == "eligible" else "inspection_only"
    result["binding"] = fingerprint(result)
    return result


def screen(candidates, baseline, *, rates, profile, evidence=None):
    """Keep the original assessment even if no candidate can be selected."""
    require(isinstance(candidates, dict) and baseline in candidates, "Provide the baseline and its directory")
    rates = distinct_rates(rates)
    evidence = {} if evidence is None else evidence
    require(isinstance(evidence, dict) and not evidence.keys() - candidates.keys()
            and all(isinstance(value, dict) for value in evidence.values()),
            "Unknown candidate evidence or invalid evidence object")
    rows = {name: decide(directory, "optimization", rates=rates, profile=profile,
                         evidence=evidence.get(name)) for name, directory in candidates.items()}
    return {"baseline": baseline, "decisions": rows,
            "selectable": [name for name, row in rows.items() if row["status"] == "eligible"]}
