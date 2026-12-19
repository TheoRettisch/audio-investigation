"""Bind all uses of a controlled observation, including unassessed predictions."""

from ._findings import identity, inputs
from ._preparation import check_preparation, check_prepared_sources
from ._record_json import bound, digest, encode, fields, fingerprint, require, sequence, words
from ._selection import source_identity

_COMBINATION = "check condition prediction criterion"


def _combination(row):
    words(row, _COMBINATION)
    return tuple(row[k] for k in _COMBINATION.split())


def _strings(items, name):
    sequence(items, name, empty=True)
    require(all(isinstance(x, str) and x.strip() for x in items)
            and len(set(items)) == len(items), f"Invalid or duplicate {name}")
    return items


def is_gap(observation):
    return observation["kind"] == "gap" or "gap" in observation.get("finding", {})


def observation_key(observation):
    if observation["kind"] == "measurement":
        return identity(observation)
    # Changing a local label or commentary does not create another account.
    keys = {"report": ("observer", "account", "interval"),
            "listening": ("item", "attempt"), "gap": ("missing", "reason")}
    return encode([observation["kind"], *[observation.get(k) for k in keys[observation["kind"]]]])


def _bind_roles(use, evidence, assignments, cited):
    if evidence["kind"] != "measurement":
        if "inputs" in use:
            require(cited is not None and evidence["kind"] in ("report", "listening"),
                    "Qualitative recording roles need a verification citation")
            for role in _strings(use["inputs"], "inputs"):
                require(role in cited, f"Missing cited role {role}")
                binding = cited[role]
                fields(binding, "label identity")
                words(binding, "label")
                require(isinstance(binding["identity"], dict), "Invalid recording identity")
                digest(binding["identity"].get("sha256"), "recording digest")
                bound(assignments.setdefault(role, binding) == binding, f"Conflicting trial role {role}")
        return
    roles = _strings(use.get("inputs"), "inputs")
    measured = list(inputs(evidence))
    require(len(roles) == len(measured), "Supply one role per measurement input")
    for role, (label, view) in zip(roles, measured):
        binding = {"label": label, "identity": source_identity(view["source"])}
        bound(assignments.setdefault(role, binding) == binding,
              f"Conflicting trial role {role} at {evidence['id']}, source {label}")


def _controls(row, target, observe, assignments, cited):
    graph = {}
    evidence_keys = set()
    failed = pending = False
    for control in sequence(row["controls"], "controls", empty=True):
        fields(control, "id prerequisites observation criterion observer outcome reason", "inputs preparation")
        words(control, "id observation criterion observer outcome reason")
        key = control["id"]
        require(key not in graph, f"Duplicate control {key}")
        graph[key] = _strings(control["prerequisites"], "prerequisites")
        evidence = observe(control["observation"])
        _bind_roles(control, evidence, assignments, cited)
        key = observation_key(evidence)
        bound(key != observation_key(target), "Trial target is its own control")
        evidence_keys.add(key)
        outcome = control["outcome"]
        require(outcome in ("passed", "failed", "unresolved"), "Unknown control outcome")
        require(not is_gap(evidence) or outcome == "unresolved", "Control gap must be unresolved")
        failed |= outcome == "failed"
        pending |= outcome == "unresolved"

    # Every listed prerequisite is required. Resolve roots before dependants.
    resolved = set()
    while graph:
        ready = {k for k, deps in graph.items() if resolved.issuperset(deps)}
        require(ready, "Missing or cyclic control prerequisites")
        for key in ready:
            del graph[key]
        resolved.update(ready)
    if not resolved:
        words(row, "no_controls")
    else:
        require("no_controls" not in row, "Unexpected no_controls rationale")
    validity = "invalid" if failed else "unresolved" if pending else "valid"
    return validity, evidence_keys


def _blocked(row):
    return row["validity"] != "valid" or row.get("verification", {}).get("outcome") == "inconclusive"


def check_cited_roles(row, entries):
    """Keep earlier accounts readable, but never reuse a citation that lost a recording."""
    citation = row.get("verification", {})
    if "row" not in citation:
        return
    details = sequence(citation["controls"], "cited controls", empty=True)
    require(len(details) == len(row["controls"]), "Incomplete cited controls")
    for use, detail in zip([row, *row["controls"]], [citation, *details]):
        key = row["target"] if use is row else use["observation"]
        if entries[key]["kind"] not in ("report", "listening"):
            continue
        require(isinstance(detail, dict) and isinstance(detail.get("check"), dict), "Missing cited check")
        views = sequence(detail["check"].get("inputs"), "cited inputs", empty=True)
        bound(all(isinstance(v, dict) for v in views)
              and [v.get("role") for v in views] == use.get("inputs", []),
              f"Missing qualitative recording roles in trial {row['id']}. Repeat verification")


class Trials:
    def __init__(self, sources):
        self.sources = sources
        self.prepared = set()
        self.members = {}
        self.groups = {}
        self.uses = {}
        self.roles = {}
        self.control_evidence = {}
        self.assessed = set()
        self.successors = {}

    def _current(self, key):
        while key in self.successors:
            key = self.successors[key]
        return key

    def add(self, row, observe, revision, *, new, predecessor):
        fields(row, "id kind trial target expected controls validity " + _COMBINATION,
               "no_controls roles inputs assignments preparation verification")
        words(row, "trial target")
        member = _combination(row)
        expected = set()
        for other in sequence(row["expected"], "expected"):
            fields(other, _COMBINATION)
            expected.add(_combination(other))
        require(len(expected) == len(row["expected"]) and member in expected,
                "Invalid trial membership")
        target = observe(row["target"])
        key = observation_key(target)
        require((revision, key, row["prediction"]) not in self.assessed,
                "Declare all trial uses before assessment")
        group = (row["trial"], key)
        # Equivalent previews can have different entry IDs in the same group.
        declaration = (revision, expected)
        saved, seen = self.groups.setdefault(group, (declaration, set()))
        require(saved == declaration and member not in seen, "Conflicting trial membership")
        seen.add(member)
        assignments = {}
        cited = row.get("assignments") if "verification" in row else None
        require(cited is None or isinstance(cited, dict), "Invalid cited assignments")
        _bind_roles(row, target, assignments, cited)
        validity, evidence = _controls(row, target, observe, assignments, cited)
        self.control_evidence[row["id"]] = evidence
        for use in [row, *row["controls"]]:
            if "preparation" in use:
                observation = row["target"] if use is row else use["observation"]
                labels = [assignments[role]["label"] for role in use.get("inputs", [])]
                check_preparation(use["preparation"], observation, labels, self.sources, self.members)
                self.prepared.add(row["id"])
        if "verification" in row:
            citation = row["verification"]
            fields(citation, "report_fingerprint trial_id row_id outcome" +
                   (" row criterion check condition controls evidence value binding" if "row" in citation else ""))
            if "row" in citation:
                details = {k: v for k, v in citation.items() if k != "binding"}
                bound(citation["binding"] == fingerprint(dict(row, verification=details)),
                      "Inconsistent verification trial or membership")
            digest(citation["report_fingerprint"], "verification fingerprint")
            words(citation, "trial_id row_id outcome")
            require(citation["outcome"] in ("supports", "contradicts", "inconclusive"),
                    "Unknown verification outcome")
        if assignments or "roles" in row or "assignments" in row:
            declared = _strings(row.get("roles"), "roles")
            require(set(declared) == assignments.keys(), "Declare every measured trial role")
            shared = self.roles.setdefault(row["trial"], {})
            for role, binding in assignments.items():
                bound(shared.setdefault(role, binding) == binding, f"Conflicting trial role {role}")
                bound(self.sources.setdefault(binding["label"], binding["identity"]) == binding["identity"],
                      f"Conflicting source label {binding['label']}")
            if new and "assignments" not in row:
                row["assignments"] = assignments
            bound(encode(row.get("assignments")) == encode(assignments), "Incorrect saved trial assignments")
        require(row["validity"] == validity, f"Expected {validity} trial validity")
        uses = self.uses.setdefault((key, row["prediction"]), [])
        for previous in uses:
            if previous["trial"] == row["trial"] or _blocked(row):
                continue  # Separately declared criteria in a complete set remain independent.
            if _blocked(previous) or previous["id"] in self.prepared:
                # A different condition can supersede a failure, but cannot clear
                # it if a subsequent revision returns to the original condition.
                different = previous["condition"] != row["condition"]
                if different and previous["id"] in self.successors:
                    continue
                changed = different or evidence - self.control_evidence[previous["id"]]
                bound(predecessor == self._current(previous["id"]) and changed,
                      "Revise the blocked trial with new evidence or changed conditions")
        if predecessor is not None:
            self.successors[predecessor] = row["id"]
        uses.append(row)

    def complete(self):
        check_prepared_sources(self.members, self.sources)
        for (trial, _), ((_, expected), seen) in self.groups.items():
            require(expected == seen, f"Missing declared membership for trial {trial}")

    def check_link(self, link, observation, revision=None):
        key = observation_key(observation)
        if revision is not None:
            self.assessed.add((revision, key, link["prediction"]))
        uses = self.uses.get((key, link["prediction"]), [])
        if uses or "trial" in link:
            row = next((r for r in uses if r["id"] == link.get("trial")), None)
            bound(row is not None, "Cite the applicable trial entry for this prediction and observation")
            bound(not _blocked(row) or link["direction"] == "inconclusive",
                  "Blocked trial requires inconclusive link")
            bound(row["id"] not in self.successors or link["direction"] == "inconclusive",
                  "Use the current trial for a directional claim")
