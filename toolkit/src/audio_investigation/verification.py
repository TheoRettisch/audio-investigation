"""Immutable offline verification reports. Inspection never opens an evidence path."""

from contextlib import contextmanager
from dataclasses import dataclass
import json

from ._criteria import names
from ._details import publish_snapshot
from ._findings import register
from ._formats import AudioError
from ._recipe import indexed, version_one
from ._record_json import digest, encode, fields, fingerprint, read_json, require, words
from ._results import memory_guard, method_versions
from ._verification_inputs import bind, declarations, evidence_for, recover, resolve_trial, subject_for
from ._verification_rows import evaluate


@contextmanager
def verification_errors(*, reading=False):
    try:
        yield
    except AudioError as exc:
        if exc.code not in ("invalid_investigation", "invalid_analysis") and not (
                reading and exc.code in ("invalid_selection", "invalid_experiment")):
            raise
        raise AudioError("invalid_verification", exc.message) from exc
    except (TypeError, KeyError, ValueError, IndexError, AttributeError, ArithmeticError) as exc:
        raise AudioError("invalid_verification", f"Malformed verification binding: {exc}") from exc


def _resolve(subject, selected):
    graph = declarations(subject)
    selection = graph.resolve(selected)
    return graph, selection


def _material(trial, checks, evidence, graph):
    material = trial.get("material", {})
    fields(material, "", "parents sessions reservation fixed independent reason")
    parents = names(material.get("parents", []), "parents")
    for key in parents:
        digest(key, "parent digest")
    lineage = set(parents)
    lineage.update("session:" + s for s in names(material.get("sessions", []), "sessions"))
    fresh = any(k in material for k in ("reservation", "fixed", "independent", "reason"))
    if fresh:
        words(material, "reservation fixed independent reason")
    measured = False
    for key in checks:
        entry = evidence[trial["observations"][key]]["entry"]
        if entry["kind"] != "gap":
            measured |= entry["kind"] == "measurement"
            for view in graph.checks[key]["inputs"]:
                lineage.add(trial["assignments"][view["role"]]["identity"]["sha256"])
        link = trial.get("preparations", {}).get(key)
        if link:
            lineage.update([link["control"]["sha256"], link["variant"]["sha256"], link["recipe_fingerprint"]])
            if "parent" in link:
                lineage.add(link["parent"]["input"]["source"]["sha256"])
    return sorted(lineage), fresh and measured and "parents" in material


def _revision(data, graph, previous):
    revision = data["revision"]
    development = set()
    if previous:
        fields(revision, "previous reason changes correspondence development")
        words(revision, "reason changes")
        require(revision["previous"] == previous["report_fingerprint"], "Different previous report")
        correspondence = revision["correspondence"]
        prior = {r["check"] for r in previous["rows"]}
        require(isinstance(correspondence, dict)
                and correspondence.keys() == {r["check"] for r in data["rows"]}
                and all(k in prior for k in correspondence.values()), "Specify prior check correspondence")
        development.update(previous["development"])
        for row in previous["rows"]:
            development.update(row["lineage"])
        for key in names(revision["development"], "development"):
            digest(key, "development digest")
            development.add(key)
    else:
        require(revision is None, "A revision needs the previous report")
    trials = indexed(data["trials"], "trials")
    for row in data["rows"]:
        deps = graph._closure(graph.criteria[row["criterion"]])
        checks = [row["check"], *(graph.controls[k]["check"] for k in deps)]
        lineage, fresh = _material(trials[row["trial"]], checks, data["evidence"], graph)
        shared = sorted(development.intersection(lineage))
        row.update(lineage=lineage, shared=shared,
                   material="reused" if shared else "declared_fresh" if fresh else "unknown")
    data["development"] = sorted(development)


def _calculate(data, graph, selection, previous):
    data["excluded"] = selection["excluded"]
    data["rows"] = [row for trial in data["trials"] for row in
                    evaluate(data["subject"], graph, selection, trial, data["evidence"])]
    _revision(data, graph, previous)


def _replay(data, previous):
    fields(data, "schema_version method subject select evidence trials rows excluded revision "
           "report_fingerprint development")
    version_one(data)
    method = data["method"]
    fields(method, "revision toolkit_version python_version numpy_version scipy_version")
    words(method, "toolkit_version python_version numpy_version scipy_version")
    require(type(method["revision"]) is int and method["revision"] == 1, "Unknown verification method")
    saved = data.pop("report_fingerprint")
    require(saved == fingerprint(data), "Verification report fingerprint mismatch")
    graph, selection = _resolve(data["subject"], data["select"])
    evidence = data["evidence"]
    require(evidence.keys() == {ref for t in data["trials"] for ref in t["observations"].values()},
            "Missing or unused verification evidence")
    sources, values = {}, {}
    for key, value in evidence.items():
        fields(value, "entry", "revision recorded_revision")
        entry = value["entry"]
        words(entry, "id kind")
        if "revision" not in value:
            require(key == entry["id"] and entry["kind"] in ("measurement", "gap"), "Invalid evidence ID or kind")
        if "recorded_revision" in value:
            require("revision" not in value and entry["kind"] == "measurement", "Invalid reimport")
        if "revision" in value or "recorded_revision" in value:
            revision = value.get("revision", value.get("recorded_revision"))
            require(type(revision) is int and 0 < revision <= data["subject"]["record"]["revision"],
                    "Bad observation revision")
        if entry["kind"] == "measurement":
            register({k: v for k, v in entry.items() if k not in ("supersedes", "change_reason")}, sources, values)
        elif entry["kind"] == "gap":
            fields(entry, "kind id missing reason conditions", "provenance supersedes change_reason")
            words(entry, " ".join(entry))
        else:
            require(entry["kind"] in ("report", "listening"), "Unknown evidence type")
            words(entry, "account conditions")
    for trial in indexed(data["trials"], "trials").values():
        prior = trial.pop("prior")
        identities = {v["label"]: v["identity"] for v in trial.pop("assignments").values()}
        for field in ("expected", "values", "controls"):
            del trial[field]
        resolve_trial(trial, data["subject"], graph, selection, evidence, identities)
        trial["prior"] = prior
    _calculate(data, graph, selection, previous)
    require(fingerprint(data) == saved, "Inconsistent verification membership, binding or outcome")
    data["report_fingerprint"] = saved


@dataclass(frozen=True, init=False, repr=False)
class VerificationReport:
    """A self-contained report, including each earlier version once."""

    _payload: bytes

    @classmethod
    def _snapshot(cls, data):
        report = object.__new__(cls)
        object.__setattr__(report, "_payload", encode(data))
        return report

    @classmethod
    def _read(cls, data):
        with verification_errors(reading=True):
            data = json.loads(encode(data))
            history = data.pop("history")
            require(isinstance(history, list), "Expected report history")
            previous = None
            for version in [*history, data]:
                _replay(version, previous)
                previous = version
            return cls._snapshot(dict(data, history=history))

    @classmethod
    @memory_guard("verification inspection")
    def load(cls, path):
        with verification_errors(reading=True):
            return cls._read(read_json(path))

    def to_dict(self):
        return json.loads(self._payload)

    @memory_guard("verification export")
    def save(self, path):
        with verification_errors():
            publish_snapshot(path, self._payload)

    @memory_guard("verification summary")
    def summary(self):
        data = self.to_dict()
        subject = data["subject"]
        rows = data["rows"]
        trials = indexed(data["trials"], "trials")
        controls = [dict(trial=t["id"], **c) for t in data["trials"] for c in t["controls"].values()]
        result = dict(schema_version=1, report_fingerprint=data["report_fingerprint"],
                      plan_fingerprint=subject.get("plan", {}).get("plan_fingerprint"),
                      record=subject.get("record"), revision=data["revision"], excluded=data["excluded"],
                      limitations=["Historical evidence. Inspection checks no files or listening.",
                                   "Numerical outcomes alone establish neither confidence nor cause."])
        result["omitted"] = {}
        for key, items in (("rows", rows), ("controls", controls),
                           ("contrary", [r for r in rows if r["outcome"] == "contradicted"]),
                           ("gaps", [r for r in rows if r["outcome"] == "inconclusive"])):
            result[key] = []
            for item in items[:10]:
                row = {k: item[k] for k in ("id", "trial", "check", "prediction", "observation", "timing",
                       "validity", "outcome", "reasons", "material", "origin") if k in item}
                value = trials[item["trial"]]["values"][item["check"]]
                row.update({k: value[k] for k in ("value_ratio", "unit", "frame_domain") if k in value})
                finding = data["evidence"][item["observation"]]["entry"].get("finding", {})
                if "phase_coherence" in finding:
                    spectral = finding["phase_coherence"]
                    row.update({k: value[k] for k in ("interval_ratios", "timing_degrees_ratio",
                                                      "uncertainty_basis") if k in value})
                    row["bin"] = spectral.get("bin")
                    row["support"] = spectral.get("basis", {}).get("support")
                    row["limitations"] = spectral.get("limitations", [])
                result[key].append(row)
            result["omitted"][key] = max(0, len(items) - 10)
        return result


@memory_guard("hypothesis verification")
def verify_predictions(request, *, plan=None, record=None, results=None, sources=None,
                       result_details=None, manifests=None, previous=None):
    """Compare explicit criteria with selected evidence, without modifying either input."""
    with verification_errors():
        request = json.loads(encode(request))
        require(all(v is None or isinstance(v, dict) for v in (results, sources, manifests)),
                "Supply named results, sources and manifests")
        subject, history = subject_for(request, plan, record)
        graph, selection = _resolve(subject, request.get("select"))
        evidence = evidence_for(request, history, results or {}, result_details)
        trials = bind(request, subject, graph, selection, evidence, sources or {}, manifests or {})
        versions = []
        amendments = set()
        revision = request.get("revision")
        if previous is not None:
            require(isinstance(previous, VerificationReport), "Supply a VerificationReport")
            prior = previous.to_dict()
            versions = prior.pop("history")
            versions.append(prior)
            fields(revision, "reason changes correspondence development")
            revision["previous"] = prior["report_fingerprint"]
            # Only the named chain of predecessor checks can authorize revised limits.
            for check, predecessor in revision["correspondence"].items():
                for version in reversed(versions):
                    amendments.add((check, version["report_fingerprint"], predecessor))
                    if version["revision"] is not None:
                        predecessor = version["revision"]["correspondence"][predecessor]
        for trial in trials:
            trial["prior"] = recover(trial, history, graph, evidence, amendments)
        data = dict(schema_version=1, method=method_versions(1), subject=subject, select=request.get("select"),
                    trials=trials, evidence=evidence, revision=revision)
        _calculate(data, graph, selection, versions[-1] if versions else None)
        data["report_fingerprint"] = fingerprint(data)
        data["history"] = versions
        return VerificationReport._snapshot(data)
