"""Resolve declarations, recording roles and selected observations before scoring."""

from fractions import Fraction
import json

from ._criteria import Declarations
from ._comparison_detail import selected_details
from ._findings import capture, check_sources, inputs, register
from ._formats import AudioError
from ._preparation import check_preparation, check_prepared_sources, prepare_link
from ._recipe import identity, indexed, validate_recipe, version_one
from ._record_json import bound, digest, encode, fields, require, sequence, words
from ._selection import source_identity
from ._trials import check_cited_roles, observation_key
from .experiment import ExperimentPlan, _imports
from .investigation import InvestigationRecord, _History


def check_prefix(record, link):
    data = record.to_dict()
    count = link["revision"]
    require(0 < count <= len(data["revisions"]), "Missing referenced investigation revision")
    data["revisions"] = data["revisions"][:count]
    prefix = InvestigationRecord._snapshot(data)
    parent = prefix.parent()
    require(parent["record_id"] == link["record_id"]
            and parent["parent_fingerprint"] == link["fingerprint"],
            "Different investigation snapshot")
    return prefix


def _interpret(data, interpretations):
    """Add a separately attributed reading of prose, leaving the original question open."""
    criteria = indexed(data["criteria"], "criteria")
    for item in sequence(interpretations, "interpretations"):
        fields(item, "of check criterion")
        original = criteria.get(item["of"])
        require(original and isinstance(original["outcome"], str),
                "Only a qualitative criterion accepts an interpretation")
        check, criterion = item["check"], item["criterion"]
        previous = indexed(data["checks"], "checks")[original["check"]]
        words(criterion, "attribution")
        require(check["condition"] == previous["condition"] and check["method"] != "qualitative"
                and criterion["check"] == check["id"]
                and criterion["prediction"] == original["prediction"]
                and set(criterion["controls"]) >= set(original["controls"]),
                "Keep the original condition, prediction and controls")
        data["checks"].append(check)
        data["criteria"].append(criterion)


def declarations(subject):
    fields(subject, "", "plan direct record interpretations prediction_history association")
    require(("plan" in subject) != ("direct" in subject), "Specify a plan or direct declarations")
    if "record" in subject:
        link = subject["record"]
        fields(link, "record_id revision fingerprint")
        words(link, "record_id")
        require(type(link["revision"]) is int and link["revision"] > 0, "Invalid record revision")
        digest(link["fingerprint"], "record fingerprint")
    if "plan" in subject:
        data = ExperimentPlan._snapshot(subject["plan"], new=False).to_dict()
        if "interpretations" in subject:
            _interpret(data, subject["interpretations"])
    else:
        data = subject["direct"]
        fields(data, "conditions roles checks controls criteria predictions")
        require("record" in subject and "interpretations" not in subject, "Missing direct record")
        for prediction in sequence(data["predictions"], "predictions"):
            fields(prediction, "id hypothesis conditions outcome against prior_knowledge",
                   "clues supersedes change_reason")
            words(prediction, " ".join(prediction))
    return Declarations(data, validate_recipe(data["recipe"]) if "recipe" in data else None)


def subject_for(request, plan, record):
    fields(request, "schema_version trials", "evidence select direct interpretations revision")
    version_one(request)
    require(record is None or isinstance(record, InvestigationRecord), "Supply an InvestigationRecord")
    history = _History()
    subject = {}
    if record is not None:
        history.replay(record.to_dict())
        parent = record.parent()
        subject["record"] = dict(record_id=parent["record_id"], revision=parent["parent_revision"],
                                 fingerprint=parent["parent_fingerprint"])
    imports = []
    if plan is not None:
        require(isinstance(plan, ExperimentPlan) and "direct" not in request,
                "Use the supplied ExperimentPlan without replacing declarations")
        data = subject["plan"] = plan.to_dict()
        if "interpretations" in request:
            subject["interpretations"] = request["interpretations"]
        if "investigation" in data:
            link = data["investigation"]
            subject["association"] = "historical"
            if record is not None:
                plan.check_record(check_prefix(record, link))
                subject["association"] = "checked"
                imports = link["imports"]
    else:
        require(record is not None and "interpretations" not in request,
                "Supply a plan or a record and direct declarations")
        direct = request.get("direct")
        fields(direct, "imports conditions roles checks controls criteria")
        imports = direct.pop("imports")
        _, predictions = _imports(record, imports)
        subject["direct"] = dict(direct, predictions=predictions)
    if imports:
        changes = {}
        for ref in imports:
            key = ref["prediction"]
            chain = {key}
            changes[key] = {"revision": history.revisions[key], "later": []}
            for entry in history.entries.values():
                if entry.get("supersedes") in chain:
                    chain.add(entry["id"])
                    changes[key]["later"].append(dict(entry, revision=history.revisions[entry["id"]]))
        subject["prediction_history"] = changes
    return subject, history


def evidence_for(request, history, results, result_details):
    evidence = {}
    recorded = {}
    for key, entry in history.entries.items():
        if entry["kind"] == "measurement":
            recorded.setdefault(observation_key(entry), history.revisions[key])
    items = indexed(request.get("evidence", []), "evidence", empty=True)
    details = selected_details(items.values(), results, result_details)
    for key, item in items.items():
        try:
            if "entry" in item:
                fields(item, "id entry")
                entry = history.ref(item["entry"], "measurement", "gap", "report", "listening")
                evidence[key] = dict(entry=entry, revision=history.revisions[item["entry"]])
            elif item.get("kind") == "gap":
                fields(item, "id kind missing reason conditions", "provenance")
                words(item, " ".join(item))
                evidence[key] = dict(entry=item)
            else:
                require(item.get("kind") == "measurement", "Supply a measurement, recorded entry or gap")
                try:
                    observation = capture(item, results, details)
                    register(observation, history.sources, history.values)
                except AudioError as exc:
                    if exc.code != "invalid_investigation":
                        raise
                    raise AudioError("invalid_selection", exc.message) from exc
                evidence[key] = dict(entry=observation)
                # Retain this result's own selector, even across a larger preview.
                revision = recorded.get(observation_key(observation))
                if revision is not None:
                    evidence[key]["recorded_revision"] = revision
        except AudioError as exc:
            raise AudioError(exc.code, f"Evidence {key}: {exc}") from exc
    return evidence


def _assignment(label, identity, role):
    for key in ("sha256", "rate_hz", "frame_count", "channels"):
        bound(key not in role or role[key] == identity[key],
              f"Wrong {key} for role {role['id']} at {label}")
    return dict(label=label, identity=identity)


def assign(trial, checks, graph, evidence, identities):
    """Bind all uses, including transitive controls, before filtering equivalent targets."""
    observations = trial["observations"]
    require(isinstance(observations, dict) and observations.keys() == checks.keys(),
            f"Supply exactly one observation or gap per check: {list(checks)}")
    labels = trial.get("roles", {})
    require(isinstance(labels, dict) and labels.keys() <= graph.roles.keys(), "Unknown trial role")
    assignments = {k: _assignment(label, identities[label], graph.roles[k])
                   for k, label in labels.items()}
    for key, ref in observations.items():
        require(ref in evidence, f"Check {key}: unknown evidence {ref}")
        entry = evidence[ref]["entry"]
        if entry["kind"] != "measurement":
            bound(entry["kind"] == "gap" or checks[key]["method"] == "qualitative",
                  f"Check {key} needs a measurement or gap")
            continue
        views = checks[key]["inputs"]
        origins = {}
        bound(len(views) == len(entry["finding"]["inputs"]), f"Check {key}: wrong number of inputs")
        for view, (label, saved) in zip(views, inputs(entry)):
            name = view["role"]
            role = graph.roles[name]
            identity = source_identity(saved["source"])
            value = _assignment(label, identity, role)
            bound(assignments.setdefault(name, value) == value,
                  f"Conflicting trial role {name} at {key} ({label} vs {assignments[name]['label']})")
            if checks[key]["method"] == "compare":
                start = Fraction(saved["selection"]["start_frame"], identity["rate_hz"])
                bound(origins.setdefault(role["origin"], start) == start,
                      f"Check {key}: inconsistent common origin at {name}")
    # A report has no measured inputs of its own. Resolve its declared roles
    # after all measurements, so a shared role can be bound in either order.
    for key, ref in observations.items():
        if evidence[ref]["entry"]["kind"] not in ("report", "listening"):
            continue
        for view in checks[key]["inputs"]:
            name = view["role"]
            bound(name in assignments, f"Check {key}: supply recording role {name}")
            source = assignments[name]["identity"]
            bound(view["frames"][1] <= source["frame_count"]
                  and all(ch in source["channel_indices"] for ch in view["channels"]),
                  f"Check {key}: scope outside recording role {name}")
    return assignments


def _possible_alias(first, second, roles):
    # Compare everything except unresolved source names. A known incompatible
    # constraint can settle a split without an observation of the excluded check.
    left, right = json.loads(first), json.loads(second)
    if len(left[1]) != len(right[1]):
        return False

    def constraints(value):
        if isinstance(value, dict):
            return value
        return roles[value[5:]] if value.startswith("role:") else {"member": value[7:]}

    rates = set()
    for a, b in zip(left[1], right[1]):
        x, y = a.pop(0), b.pop(0)
        if isinstance(x, dict) and isinstance(y, dict) and x != y:
            return False
        u, v = constraints(x), constraints(y)
        if any(u[k] != v[k] for k in ("rate_hz", "channels", "sha256", "frame_count", "member")
               if k in u and k in v):
            return False
        rates.update(role["rate_hz"] for role in (u, v) if "rate_hz" in role)
    # An unbound alias can still resolve to the same clock. On equal clocks
    # compare ignores resample, even if only one declaration knew both rates.
    if len(rates) <= 1:
        for key in (left, right):
            key[4].pop("resample", None)
    return left == right


def check_membership(graph, selection, trial, evidence):
    keys = graph.bound_keys(trial["assignments"])
    targets = {c["check"] for c in selection["criteria"]}
    missing = [k for k in graph.targets - targets
               if any(_possible_alias(keys[k], keys[t], graph.roles) for t in targets)]
    require(not missing, f"Missing equivalent or ambiguously bound checks: {sorted(missing)}")
    selected = {}
    identities = {}
    for key, ref in trial["observations"].items():
        identity = observation_key(evidence[ref]["entry"])
        bound(selected.setdefault(keys[key], identity) == identity,
              f"Check {key}: equivalent checks need the same observation")
        identities[key] = identity
    for item in selection["criteria"] + selection["controls"]:
        key = item["check"]
        for dep in graph._closure(item):
            other = graph.controls[dep]["check"]
            bound(keys[key] != keys[other] and identities[key] != identities[other],
                  f"Check {key} uses its own observation as control {dep}")
    return [dict(check=c["check"], condition=graph.checks[c["check"]]["condition"],
                 prediction=c["prediction"], criterion=c["id"], observation=trial["observations"][c["check"]])
            for c in selection["criteria"]]


def _preparations(trial, subject, checks, graph, evidence):
    plan = subject.get("plan", {})
    identities = {v["label"]: v["identity"] for v in trial["assignments"].values()}
    members = {}
    links = trial.get("preparations", {})
    require(links.keys() <= checks.keys(), "Unknown preparation check")
    for key, check in checks.items():
        entry = evidence[trial["observations"][key]]["entry"]
        if entry["kind"] == "gap":
            require(key not in links, "Preparation cannot replace an observation")
            continue
        labels = [trial["assignments"][view["role"]]["label"] for view in check["inputs"]]
        if key in links:
            link = links[key]
            check_preparation(link, entry["id"], labels, identities, members)
            if "recipe" in plan:
                bound(link.get("plan_fingerprint") == plan["plan_fingerprint"]
                      and link["recipe_fingerprint"] == identity(plan["recipe"], "recipe_fingerprint"),
                      f"Check {key}: preparation differs from plan")
        for view, label in zip(check["inputs"], labels):
            member = graph.roles[view["role"]].get("member")
            if member:
                bound(key in links, f"Check {key}: supply preparation for member {member}")
                link = links[key]
                side = "control" if member == "control" else "variant"
                bound((side == "control" or member == link["variant_id"]) and link[side]["source"] == label,
                      f"Check {key}: expected prepared member {member}")
    check_prepared_sources(members, identities)


def resolve_trial(trial, subject, graph, selection, evidence, identities):
    checks = indexed(selection["checks"], "checks")
    fields(trial, "id observations", "roles uncertainties judgments preparations material")
    for field in ("uncertainties", "judgments", "preparations"):
        require(isinstance(trial.get(field, {}), dict), f"Invalid {field}")
    require(trial.get("uncertainties", {}).keys() <= checks.keys(), "Unknown uncertainty check")
    require(trial.get("judgments", {}).keys() <= {c["id"] for c in selection["controls"]},
            "Unknown control judgment")
    trial["assignments"] = assign(trial, checks, graph, evidence, identities)
    trial["expected"] = check_membership(graph, selection, trial, evidence)
    _preparations(trial, subject, checks, graph, evidence)
    return trial


def bind(request, subject, graph, selection, evidence, sources, manifests):
    trials = indexed(request["trials"], "trials")
    checks = indexed(selection["checks"], "checks")
    identities = {}
    links = []
    used = set()
    for trial in trials.values():
        if "gap" in trial:
            fields(trial, "id gap")
            words(trial, "gap")
            trial["observations"] = {}
            gaps = {}
            for key, check in checks.items():
                if graph.keys[key] in gaps:
                    trial["observations"][key] = gaps[graph.keys[key]]
                    continue
                ref = f"gap:{len(evidence)}:{key}"
                require(ref not in evidence, f"Reserved evidence ID {ref}")
                evidence[ref] = dict(entry=dict(id=ref, kind="gap", missing=key,
                                               conditions=check["condition"], reason=trial["gap"]))
                trial["observations"][key] = gaps[graph.keys[key]] = ref
            del trial["gap"]
        require(isinstance(trial.get("observations"), dict), f"Trial {trial['id']} needs observations")
        used.update(trial["observations"].values())
        for label in trial.get("roles", {}).values():
            identities[label] = None
        for key, template in trial.get("preparations", {}).items():
            link = prepare_link(template, manifests)
            trial["preparations"][key] = link
            links.append(link)
    require(used == evidence.keys(), f"Unknown or unused evidence: {sorted(used ^ evidence.keys())}")
    measurements = (r["entry"] for r in evidence.values() if r["entry"]["kind"] == "measurement")
    check_sources(measurements, sources, preparations=links, identities=identities)
    for trial in trials.values():
        try:
            resolve_trial(trial, subject, graph, selection, evidence, identities)
        except AudioError as exc:
            raise AudioError(exc.code, f"Trial {trial['id']}: {exc}") from exc
    return list(trials.values())


def recover(trial, history, graph, evidence, amendments):
    """Match earlier controlled uses by measurement, even when preview IDs change."""
    retained = {}
    for member in trial["expected"]:
        item = graph.criteria[member["criterion"]]
        key = observation_key(evidence[member["observation"]]["entry"])
        prior = history.trials.uses.get((key, member["prediction"]), [])
        matches = [r for r in prior if r["criterion"] == item["id"]]
        for saved in matches or prior:
            if saved["id"] in history.replaced and saved["condition"] != member["condition"]:
                continue
            check_cited_roles(saved, history.entries)
            citation = saved.get("verification", {})
            deps = graph._closure(item)
            uses = {c["id"]: c for c in saved["controls"]}
            require(uses.keys() <= deps, f"Keep recorded controls {sorted(uses)} for {item['id']}")
            if "criterion" in citation:
                revised = (item["check"], citation["report_fingerprint"], saved["check"]) in amendments
                require((revised or item["outcome"] == citation["criterion"]["outcome"])
                        and graph.checks[item["check"]].get("unit") == citation["check"].get("unit")
                        and graph.checks[item["check"]].get("frame_domain") == citation["check"].get("frame_domain"),
                        f"Different recorded criterion {item['id']}. Use a revised test")
            for name, old in [(None, saved), *uses.items()]:
                check = graph.checks[graph.controls[name]["check"] if name else item["check"]]
                current = evidence[trial["observations"][check["id"]]]["entry"]
                original = history.entries[old["observation"] if name else saved["target"]]
                bound(observation_key(current) == observation_key(original),
                      f"Different evidence for recorded control {name}")
                if name and "criterion" in citation:
                    require(old["criterion"] == encode(graph.controls[name]["outcome"]).decode()
                            and set(old["prerequisites"]) <= set(graph.controls[name]["controls"]),
                            f"Changed recorded control {name}")
                if "inputs" in old:
                    bound(old["inputs"] == [v["role"] for v in check["inputs"]],
                          f"Changed roles for recorded trial {saved['trial']}")
                    if original["kind"] in ("report", "listening"):
                        for role in old["inputs"]:
                            bound(saved["assignments"][role]["identity"] == trial["assignments"][role]["identity"],
                                  f"Different recording for qualitative role {role}")
                if "preparation" in old:
                    binding = trial.get("preparations", {}).get(check["id"])
                    bound(binding is not None and
                          binding["manifest_fingerprint"] == old["preparation"]["manifest_fingerprint"]
                          and binding["variant_id"] == old["preparation"]["variant_id"],
                          f"Keep recorded preparation for {check['id']}")
            retained.setdefault(item["id"], []).append(dict(
                id=saved["id"], trial=saved["trial"], validity=saved["validity"],
                outcome=citation.get("outcome"), evidence=citation.get("evidence"),
                report_fingerprint=citation.get("report_fingerprint")))
    return retained
