"""Portable, append-only analyst accounts. Reading history does no recording I/O."""

from dataclasses import dataclass
import json

from ._details import publish_snapshot
from ._comparison_detail import selected_details
from ._findings import capture, check_sources, register
from ._formats import AudioError
from ._preparation import prepare_link, recheck_link
from ._record_json import bound, encode, fields, fingerprint, read_json, require, sequence, words
from ._results import memory_guard
from ._trials import Trials, check_cited_roles, is_gap

_DEPTHS = ("localization", "mechanism_identification", "causal_verification")
_OBSERVATIONS = ("report", "listening", "gap", "measurement")
_ROOT = "record_id question decision requested_depth"


class _History:
    """Replay entries in file order. All indexes are local to one validation."""

    def __init__(self):
        self.entries = {}
        self.sources = {}
        self.trials = Trials(self.sources)
        self.revisions = {}
        self.replaced = set()
        self.dependencies = {}
        self.latest = None
        self.values = {}

    def ref(self, key, *kinds):
        require(isinstance(key, str) and key in self.entries
                and self.entries[key]["kind"] in kinds, f"Expected earlier {kinds} entry: {key}")
        self.references.add(key)
        return self.entries[key]

    def append(self, item, revision, *, new):
        require(isinstance(item, dict), "Expected an entry object")
        words(item, "id kind")
        key = item["id"]
        require(key not in self.entries, f"Duplicate entry ID {key}")
        kind = item["kind"]
        self.references = set()
        saved = item
        if "supersedes" in item:
            words(item, "supersedes change_reason")
            old = self.ref(item["supersedes"], kind)
            require(old["id"] not in self.replaced, "Supersede the current predecessor")
            subjects = {"prediction": ("hypothesis",), "assessment": ("hypothesis",),
                        "gap": ("missing",), "report": ("observer",), "listening": ("item", "attempt"),
                        "measurement": ("source", "operation"), "trial": ("prediction", "criterion")}
            require(all(old.get(k) == item.get(k) for k in subjects.get(kind, ())),
                    "Cannot change the subject of a correction")
            self.replaced.add(old["id"])
            item = {k: v for k, v in item.items() if k not in ("supersedes", "change_reason")}
        common = "id kind "
        if kind == "hypothesis":
            fields(item, common + "explanation conditions", "mechanism alternatives")
            words(item, " ".join(item))
        elif kind == "prediction":
            fields(item, common + "hypothesis outcome conditions against prior_knowledge", "clues")
            words(item, " ".join(item))
            self.ref(item["hypothesis"], "hypothesis")
            require(item["prior_knowledge"] in ("before_check", "after_result", "unknown"),
                    "Unknown prediction prior_knowledge")
            if item["prior_knowledge"] == "after_result":
                words(item, "clues")
        elif kind == "report":
            fields(item, common + "observer account conditions", "interval limitations")
            words(item, " ".join(item))
        elif kind == "listening":
            fields(item, common + "item attempt view account conditions", "limitations")
            words(item, " ".join(item))
        elif kind == "gap":
            fields(item, common + "missing reason conditions", "provenance")
            words(item, " ".join(item))
        elif kind == "measurement":
            register(item, self.sources, self.values)
        elif kind == "trial":
            self.ref(item.get("prediction"), "prediction")
            self.trials.add(item, lambda key: self.ref(key, *_OBSERVATIONS), revision,
                            new=new, predecessor=saved.get("supersedes"))
            if "assignments" in item:
                saved["assignments"] = item["assignments"]
        elif kind == "assessment":
            fields(item, common + "hypothesis links reading uncertainty")
            words(item, "hypothesis reading uncertainty")
            self.ref(item["hypothesis"], "hypothesis")
            for link in sequence(item["links"], "links"):
                fields(link, "prediction observation direction reason", "trial")
                words(link, "prediction observation direction reason")
                prediction = self.ref(link["prediction"], "prediction")
                require(prediction["hypothesis"] == item["hypothesis"],
                        "Prediction belongs to another hypothesis")
                observation = self.ref(link["observation"], *_OBSERVATIONS)
                require(link["direction"] in ("supports", "contradicts", "inconclusive"),
                        "Unknown assessment direction")
                self.trials.check_link(link, observation, revision)
                if "trial" in link:
                    self.ref(link["trial"], "trial")
                if is_gap(observation):
                    require(link["direction"] == "inconclusive", "Gap requires inconclusive link")
        elif kind == "conclusion":
            self.conclusion(item)
        else:
            require(False, f"Unknown entry kind {kind}")
        self.entries[key] = saved
        self.revisions[key] = revision
        self.dependencies[key] = self.references

    def conclusion(self, item):
        fields(item, "id kind assessments achieved_depth scope decision alternatives open_questions stop_reason",
               "next_check cause missing")
        words(item, "achieved_depth scope decision alternatives open_questions stop_reason")
        for field in ("next_check", "missing"):
            if field in item:
                words(item, field)
        depth = item["achieved_depth"]
        require(depth in (*_DEPTHS, "unresolved"), "Unknown achieved_depth")
        assessments = sequence(item["assessments"], "assessments", empty=True)
        links = [link for key in assessments for link in self.ref(key, "assessment")["links"]]
        for link in links:
            self.trials.check_link(link, self.entries[link["observation"]])
        if not links:
            words(item, "missing")
        if depth != "unresolved":
            require(any(link["direction"] != "inconclusive" for link in links),
                    "Inconclusive evidence alone requires unresolved depth")
        if depth == "causal_verification":
            cause = item.get("cause")
            fields(cause, "target prediction observation basis")
            words(cause, "target prediction observation basis")
            require(cause["basis"] in ("direct", "intervention"), "Unknown causal basis")
            evidence = self.ref(cause["observation"], "measurement")
            sources = evidence["source"]
            bound(cause["target"] in (sources if isinstance(sources, list) else [sources])
                  and any(link["prediction"] == cause["prediction"]
                          and link["observation"] == evidence["id"]
                          and link["direction"] == "supports"
                          and (cause["basis"] == "direct" or "trial" in link) for link in links),
                  "Causal claim needs supporting evidence covering the target and prediction")
        else:
            require("cause" not in item, "Reserve cause for causal_verification")
        self.latest = item["id"]

    def related(self, keys, *, corrections=True):
        found = set()
        todo = list(keys)
        while todo:
            key = todo.pop()
            if key not in found:
                found.add(key)
                old = self.entries[key].get("supersedes")
                todo.extend(k for k in self.dependencies[key] if corrections or k != old)
        return found

    def review(self, validated=()):
        cited = set()
        pending = []
        contrary = []
        assessed = set()
        readings = []
        limits = []
        after = []
        for key, entry in self.entries.items():
            if key == self.latest:
                after.clear()
            elif entry["kind"] in (*_OBSERVATIONS, "assessment", "trial"):
                after.append(key)
            if entry["kind"] == "gap":
                limits.append({"id": key, "missing": entry["missing"], "reason": entry["reason"]})
            elif entry["kind"] == "measurement":
                finding = entry["finding"]
                notes = [note for view in finding["inputs"] for note in view["limitations"]]
                notes.extend(finding["limitations"])
                notes.extend(finding.get("timing", {}).get("limitations", []))
                notes.extend(finding.get("association_limitations", []))
                notes.extend(finding.get("phase_coherence", {}).get("limitations", []))
                limits.append({"id": key, "gap": finding.get("gap"), "limitations": notes})
            elif entry["kind"] == "trial" and entry["validity"] != "valid":
                limits.append({"id": key, "validity": entry["validity"],
                               "reasons": [c["reason"] for c in entry["controls"] if c["outcome"] != "passed"]})
            elif "limitations" in entry:
                limits.append({"id": key, "limitations": [entry["limitations"]]})
            if entry["kind"] == "assessment":
                if key not in self.replaced:
                    readings.append({"revision": self.revisions[key], **entry})
                for link in entry["links"]:
                    cited.add(link["observation"])
                    assessed.add(link.get("trial"))
                    if link["direction"] == "contradicts":
                        contrary.append({"assessment": key, **link})
            if entry["kind"] in ("assessment", "conclusion") and key not in self.replaced:
                if self.related([key], corrections=False) & self.replaced:
                    pending.append(key)
        unassessed = [k for k, v in self.entries.items()
                      if v["kind"] in _OBSERVATIONS and k not in cited and k not in self.replaced]
        if self.latest and after and self.latest not in pending:
            pending.append(self.latest)
        unused = [k for k, v in self.entries.items() if v["kind"] == "trial" and k not in assessed]
        return {"assessments": readings, "limitations": limits, "unassessed_trials": unused,
                "unassessed": unassessed, "pending_review": pending, "contrary": contrary,
                "unvalidated_preparations": sorted(self.trials.prepared.difference(validated)),
                "since_conclusion": after if self.latest else []}

    def replay(self, data, *, extending=False):
        fields(data, _ROOT + " schema_version revisions")
        require(type(data["schema_version"]) is int and data["schema_version"] == 1,
                "Unsupported investigation schema_version")
        words(data, _ROOT)
        require(data["requested_depth"] in _DEPTHS, "Unknown requested_depth")
        revisions = sequence(data["revisions"], "revisions")
        for number, revision in enumerate(revisions, 1):
            fields(revision, "number entries" + (" parent_fingerprint" if number > 1 else ""))
            require(type(revision["number"]) is int and revision["number"] == number,
                    f"Expected revision {number}")
            if number > 1:
                parent = {**data, "revisions": revisions[:number - 1]}
                require(revision["parent_fingerprint"] == fingerprint(parent),
                        f"Different parent for revision {number}")
            for item in sequence(revision["entries"], "entries", empty=number == 1):
                try:
                    self.append(item, number, new=extending and number == len(revisions))
                except AudioError as exc:
                    key = item.get("id") if isinstance(item, dict) else None
                    raise AudioError(exc.code, f"Revision {number}, entry {key}: {exc}") from exc
            self.trials.complete()
        return self


@dataclass(frozen=True, init=False, repr=False)
class InvestigationRecord:
    """An independent validated snapshot. Only explicit save() publishes it."""

    _payload: bytes
    _checked: tuple
    _validated: tuple

    @classmethod
    def _snapshot(cls, data, *, sources=None, manifests=None):
        history = _History().replay(data, extending=sources is not None)
        checked = []
        validated = []
        if sources is not None:
            fresh = data["revisions"][-1]["entries"]
            keys = history.related([item["id"] for item in fresh
                                    if item["kind"] in ("measurement", "trial", "assessment", "conclusion")])
            links = []
            validated = sorted(keys & history.trials.prepared)
            for key in validated:
                trial = history.entries[key]
                for use in [trial, *trial["controls"]]:
                    if "preparation" in use:
                        current = recheck_link(use["preparation"], manifests)
                        if "parent" in current:
                            parent = current["parent"]
                            saved = history.sources.get(parent["source"])
                            bound(saved is None or saved == parent["input"]["source"],
                                  "Changed recorded preparation parent")
                        links.append(current)
            # Qualitative observations can depend on a recording without a
            # measurement entry. Recheck those assignments on every dependent use.
            identities = {}
            for key, entry in history.entries.items():
                if key in keys and entry["kind"] == "trial":
                    check_cited_roles(entry, history.entries)
                    for binding in entry.get("assignments", {}).values():
                        identities[binding["label"]] = None
            checked = check_sources((v for k, v in history.entries.items()
                                     if k in keys and v["kind"] == "measurement"), sources,
                                    preparations=links, identities=identities)
            for label, identity in identities.items():
                bound(identity == history.sources[label], f"Different recording for trial source {label}")
        record = object.__new__(cls)
        object.__setattr__(record, "_payload", encode(data))
        object.__setattr__(record, "_checked", tuple(checked))
        object.__setattr__(record, "_validated", tuple(validated))
        return record

    @classmethod
    @memory_guard("investigation creation")
    def create(cls, request):
        request = json.loads(encode(request))
        fields(request, "record_id question decision", "requested_depth entries")
        for entry in sequence(request.get("entries", []), "entries", empty=True):
            require(isinstance(entry, dict) and entry.get("kind") != "measurement",
                    "Use extend with results and sources to import measurements")
            require("verification" not in entry, "Use extend to cite a verification report")
        return cls._snapshot({
            "schema_version": 1, "requested_depth": "mechanism_identification",
            **{k: v for k, v in request.items() if k != "entries"},
            "revisions": [{"number": 1, "entries": request.get("entries", [])}],
        })

    @classmethod
    @memory_guard("investigation inspection")
    def load(cls, path):
        return cls._snapshot(read_json(path))

    def to_dict(self):
        """Return the full exchange document, independent of the stored bytes."""
        return json.loads(self._payload)

    @memory_guard("investigation export")
    def save(self, path):
        """Publish the complete historical document to a fresh local destination."""
        _History().replay(self.to_dict())
        publish_snapshot(path, self._payload)

    @memory_guard("investigation summary")
    def summary(self):
        data = self.to_dict()
        history = _History().replay(data)
        key = history.latest
        result = {k: data[k] for k in _ROOT.split()}
        result.update(schema_version=1, evidence="historical, measurements not reproduced",
                      revision=len(data["revisions"]), fingerprint=fingerprint(data),
                      conclusion=history.entries.get(key), conclusion_revision=history.revisions.get(key),
                      entry_count=len(history.entries), omitted={})
        for name, items in history.review(self._validated).items():
            result[name] = items[-10:]
            result["omitted"][name] = max(0, len(items) - 10)
        result["source_checks"] = {"checked": list(self._checked),
                                   "outstanding": [k for k in history.sources if k not in self._checked]}
        return result

    def parent(self):
        """Fields to include in a proposed update against this exact snapshot."""
        data = self.to_dict()
        return {"record_id": data["record_id"], "parent_revision": len(data["revisions"]),
                "parent_fingerprint": fingerprint(data)}

    @memory_guard("investigation update")
    def extend(self, update, *, results=None, result_details=None, sources=None, manifests=None):
        update = json.loads(encode(update))
        results = {} if results is None else results
        sources = {} if sources is None else sources
        manifests = {} if manifests is None else manifests
        require(all(isinstance(x, dict) for x in (results, sources, manifests)),
                "Supply named results, sources and manifests")
        fields(update, "record_id parent_revision parent_fingerprint entries")
        parent = self.parent()
        require(type(update["parent_revision"]) is int
                and all(update[k] == v for k, v in parent.items()),
                "Stale or different parent. Check record_id, parent_revision and parent_fingerprint")
        entries = sequence(update["entries"], "entries")
        details = selected_details(entries, results, result_details)
        for index, entry in enumerate(entries):
            require(isinstance(entry, dict), "Expected entry object")
            if entry.get("kind") == "trial":
                for use in [entry, *sequence(entry.get("controls"), "controls", empty=True)]:
                    require(isinstance(use, dict), "Expected trial or control")
                    if "preparation" in use:
                        require(isinstance(use["preparation"], dict), "Expected preparation binding")
                        if "manifest_fingerprint" not in use["preparation"]:
                            use["preparation"] = prepare_link(use["preparation"], manifests)
            if entry.get("kind") == "measurement":
                try:
                    entries[index] = capture(entry, results, details)
                except AudioError as exc:
                    message = f"Entry {entry.get('id')}, source {entry.get('source')}: {exc}"
                    raise AudioError(exc.code, message) from exc
        from ._citations import expand_citations

        data = self.to_dict()
        data["revisions"].append({"number": parent["parent_revision"] + 1,
                                  "parent_fingerprint": parent["parent_fingerprint"],
                                  "entries": expand_citations(self, entries, results)})
        return self._snapshot(data, sources=sources, manifests=manifests)
