"""Import complete trial membership from a named report, never a summary."""

from ._findings import register
from ._recipe import indexed
from ._record_json import bound, encode, fields, fingerprint, require, sequence, words
from ._trials import observation_key
from ._verification_inputs import check_prefix, declarations
from .verification import VerificationReport


def _match(saved, actual, sources, values):
    expected = saved["entry"]
    if "revision" in saved:
        bound(encode(actual) == encode(expected), "Different recorded observation")
    bound(observation_key(expected) == observation_key(actual)
          and expected["conditions"] == actual["conditions"], "Different observation or conditions")
    if actual["kind"] == "measurement":
        for entry in (expected, actual):
            register({k: v for k, v in entry.items() if k not in ("supersedes", "change_reason")},
                     sources, values)
        bound(actual["source"] == expected["source"], "Different trial source labels")
    else:
        bound({k: v for k, v in actual.items() if k != "id"}
              == {k: v for k, v in expected.items() if k != "id"}, "Conflicting account or gap")


def _provenance(entry):
    return {k: entry[k] for k in ("id", "binding", "select", "result") if k in entry}


def _use(check, trial, evidence, bindings):
    key = check["id"]
    ref = trial["observations"][key]
    entry = evidence[ref]["entry"]
    use = {}
    if entry["kind"] != "gap" and check["inputs"]:
        use["inputs"] = [v["role"] for v in check["inputs"]]
    if key in trial.get("preparations", {}):
        use["preparation"] = trial["preparations"][key]
    return bindings[ref], use


def _trial_entry(data, graph, trial, row, expected, bindings):
    fp = data["report_fingerprint"]
    evidence = data["evidence"]
    item = graph.criteria[row["criterion"]]
    check = graph.checks[row["check"]]
    target, use = _use(check, trial, evidence, bindings)
    controls, details = [], []
    roles = dict.fromkeys(use.get("inputs", []))
    deps = graph._closure(item)
    for name in graph.dependencies:
        if name not in deps:
            continue
        declaration = graph.controls[name]
        method = graph.checks[declaration["check"]]
        observation, binding = _use(method, trial, evidence, bindings)
        roles.update(dict.fromkeys(binding.get("inputs", [])))
        control = trial["controls"][name]
        controls.append(dict(id=name, prerequisites=declaration["controls"], observation=observation,
                             criterion=encode(declaration["outcome"]).decode(),
                             observer=control.get("judgment", {}).get("observer", "audio-investigation"),
                             outcome=control["outcome"], reason=" / ".join(control["reasons"]), **binding))
        details.append(dict(declaration=declaration, check=method, result=control,
                            evidence=_provenance(evidence[control["observation"]]["entry"]),
                            value=trial["values"][method["id"]]))
    outcome = {"met": "supports", "contradicted": "contradicts", "inconclusive": "inconclusive"}
    citation = dict(report_fingerprint=fp, trial_id=trial["id"], row_id=row["id"],
                    outcome=outcome[row["outcome"]], row=row, criterion=item, check=check,
                    condition=graph.conditions[check["condition"]], controls=details,
                    evidence=_provenance(evidence[row["observation"]]["entry"]),
                    value=trial["values"][check["id"]])
    entry = dict(id=f"verification:{fp}:{row['id']}", kind="trial", trial=f"{fp}:{trial['id']}",
                 target=target, expected=expected, controls=controls, validity=row["validity"],
                 check=row["check"], condition=row["condition"], prediction=row["prediction"],
                 criterion=row["criterion"], roles=list(roles), verification=citation, **use)
    entry["assignments"] = {name: trial["assignments"][name] for name in roles}
    if not controls:
        entry["no_controls"] = item["no_controls"]
    citation["binding"] = fingerprint(entry)
    return entry


def _cite(record, citation, report, entries):
    data = report.to_dict()
    bound(data["report_fingerprint"] == citation["report_fingerprint"], "Wrong report fingerprint")
    subject = data["subject"]
    if "record" in subject:
        check_prefix(record, subject["record"])
    if "plan" in subject and "investigation" in subject["plan"]:
        check_prefix(record, subject["plan"]["investigation"])
    graph = declarations(subject)
    predictions = indexed(subject.get("plan", subject.get("direct"))["predictions"], "predictions")
    selected = indexed(data["rows"], "rows").get(citation["row_id"])
    require(selected, f"Unknown verification row {citation['row_id']}")
    evidence = data["evidence"]
    trial = indexed(data["trials"], "trials")[selected["trial"]]
    key = observation_key(evidence[selected["observation"]]["entry"])
    group = [r for r in data["rows"] if r["trial"] == trial["id"]
             and observation_key(evidence[r["observation"]]["entry"]) == key]
    expected = []
    required = set()
    for row in group:
        prediction = entries.get(row["prediction"])
        bound(prediction and prediction.get("kind") == "prediction"
              and all(prediction.get(k) == v for k, v in predictions[row["prediction"]].items()),
              f"Wrong prediction history for {row['prediction']}")
        expected.append({k: row[k] for k in ("check", "condition", "prediction", "criterion")})
        required.add(row["observation"])
        for name in graph._closure(graph.criteria[row["criterion"]]):
            required.add(trial["controls"][name]["observation"])
    bindings = citation["bindings"]
    require(isinstance(bindings, dict) and bindings.keys() == required,
            f"Supply complete observation bindings for {sorted(required)}")
    sources, values = {}, {}
    for ref, name in bindings.items():
        require(isinstance(name, str) and name in entries
                and entries[name].get("kind") in ("measurement", "report", "gap", "listening"),
                f"Unknown observation {name} for {ref}")
        _match(evidence[ref], entries[name], sources, values)
    return [_trial_entry(data, graph, trial, row, expected, bindings) for row in group]


def expand_citations(record, updates, results):
    """Expand only explicit assessment links, before replaying the complete revision."""
    entries = {e["id"]: e for rev in record.to_dict()["revisions"] for e in rev["entries"]}
    reports, expanded = {}, []
    for item in updates:
        require("verification" not in item, "Cite a named verification report in an assessment")
        if item.get("kind") == "assessment":
            for link in sequence(item.get("links"), "links"):
                if not isinstance(link, dict) or "verification" not in link:
                    continue
                request = link.pop("verification")
                fields(request, "report report_fingerprint row_id bindings")
                words(request, "report report_fingerprint row_id")
                name = request["report"]
                require(name in results and "trial" not in link, f"Supply named report {name} alone")
                if name not in reports:
                    result = results[name]
                    reports[name] = result if isinstance(result, VerificationReport) else VerificationReport._read(result)
                for trial in _cite(record, request, reports[name], entries):
                    key = trial["id"]
                    if trial["verification"]["row_id"] == request["row_id"]:
                        bound(link.get("prediction") == trial["prediction"]
                              and link.get("observation") == trial["target"], "Different assessed row")
                        link["trial"] = key
                    if key in entries:
                        bound(encode(entries[key]) == encode(trial), "Conflicting verification trial")
                    else:
                        expanded.append(trial)
                        entries[key] = trial
        expanded.append(item)
        words(item, "id")
        entries[item["id"]] = item
    return expanded
