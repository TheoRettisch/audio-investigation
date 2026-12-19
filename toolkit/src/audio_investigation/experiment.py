"""Portable offline plans. No evidence, trial execution or implicit persistence."""

from dataclasses import dataclass
import json

from ._criteria import Declarations, knowledge
from ._details import publish_snapshot
from ._recipe import experiment_errors, identity, indexed, read_document, validate_recipe, version_one
from ._record_json import digest, encode, fields, require, sequence, words
from ._results import memory_guard
from .investigation import InvestigationRecord


def _imports(record, requests):
    require(isinstance(record, InvestigationRecord), "Supply an InvestigationRecord for imports")
    entries = {item["id"]: item for revision in record.to_dict()["revisions"]
               for item in revision["entries"]}
    predictions = []
    for request in sequence(requests, "imports"):
        fields(request, "hypothesis prediction")
        words(request, "hypothesis prediction")
        row = entries.get(request["prediction"])
        require(row and row["kind"] == "prediction" and row["hypothesis"] == request["hypothesis"],
                f"Unknown or mismatched investigation prediction {request['prediction']}")
        predictions.append({k: v for k, v in row.items() if k != "kind"})
    parent = record.parent()
    link = {"record_id": parent["record_id"], "revision": parent["parent_revision"],
            "fingerprint": parent["parent_fingerprint"], "imports": requests}
    return link, predictions


def _declarations(data):
    grid = validate_recipe(data["recipe"]) if "recipe" in data else None
    return Declarations(data, grid)


def _validate(data, *, new):
    fields(data, "schema_version question decision alternatives predictions conditions roles "
           "checks criteria controls" + ("" if new else " plan_fingerprint"), "recipe investigation")
    version_one(data)
    words(data, "question decision")
    alternatives = indexed(data["alternatives"], "alternatives")
    for row in alternatives.values():
        fields(row, "id explanation")
        words(row, "explanation")
    predictions = indexed(data["predictions"], "predictions")
    for row in predictions.values():
        fields(row, "id hypothesis outcome conditions prior_knowledge",
               "clues attribution against supersedes change_reason")
        words(row, " ".join(row))
        require(row["hypothesis"] in alternatives, f"Unknown hypothesis {row['hypothesis']}")
        knowledge(row)
    if "investigation" in data:
        link = data["investigation"]
        fields(link, "record_id revision fingerprint imports")
        words(link, "record_id")
        require(type(link["revision"]) is int and link["revision"] > 0, "Invalid revision")
        digest(link["fingerprint"], "record fingerprint")
        seen = set()
        for ref in sequence(link["imports"], "imports"):
            fields(ref, "hypothesis prediction")
            words(ref, "hypothesis prediction")
            key = ref["prediction"]
            require(key not in seen and key in predictions
                    and predictions[key]["hypothesis"] == ref["hypothesis"],
                    f"Invalid imported prediction {key}")
            seen.add(key)
    _declarations(data)
    expected = identity(data, "plan_fingerprint")
    if new:
        data["plan_fingerprint"] = expected
    else:
        require(data["plan_fingerprint"] == expected, "Plan fingerprint mismatch")


@dataclass(frozen=True, init=False, repr=False)
class ExperimentPlan:
    """An immutable snapshot of a prospective check and optional preparation."""

    _payload: bytes

    @classmethod
    def _snapshot(cls, data, *, new):
        _validate(data, new=new)
        plan = object.__new__(cls)
        object.__setattr__(plan, "_payload", encode(data))
        return plan

    @classmethod
    @memory_guard("experiment planning")
    def create(cls, request, *, investigation=None):
        with experiment_errors():
            data = json.loads(encode(request))
            require(isinstance(data, dict) and "investigation" not in data,
                    "Supply a plan request with optional imports")
            if "imports" in data:
                link, rows = _imports(investigation, data.pop("imports"))
                data["investigation"] = link
                sequence(data.setdefault("predictions", []), "predictions", empty=True).extend(rows)
            else:
                require(investigation is None, "Specify imports for the supplied investigation")
            return cls._snapshot(data, new=True)

    @classmethod
    @memory_guard("experiment inspection")
    def load(cls, path):
        with experiment_errors():
            return cls._snapshot(read_document(path), new=False)

    def to_dict(self):
        return json.loads(self._payload)

    @memory_guard("experiment export")
    def save(self, path):
        with experiment_errors():
            publish_snapshot(path, self._payload)

    @memory_guard("record association")
    def check_record(self, record):
        """Check the association now, leaving the saved link historical."""
        with experiment_errors():
            data = self.to_dict()
            require("investigation" in data, "No investigation link")
            link, rows = _imports(record, data["investigation"]["imports"])
            predictions = indexed(data["predictions"], "predictions")
            require(link == data["investigation"] and all(predictions[r["id"]] == r for r in rows),
                    "Different investigation snapshot or prediction")
            return {**link, "status": "checked"}

    @memory_guard("experiment selection")
    def resolve(self, checks=None):
        """Resolve prediction checks and all prerequisites before trial binding."""
        with experiment_errors():
            data = self.to_dict()
            result = _declarations(data).resolve(checks)
            ids = {c["prediction"] for c in result["criteria"]}
            return {**result, "predictions": [p for p in data["predictions"] if p["id"] in ids],
                    "conditions": data["conditions"], "plan_fingerprint": data["plan_fingerprint"]}

    @memory_guard("experiment summary")
    def summary(self):
        data = self.to_dict()
        result = {k: data[k] for k in ("schema_version", "plan_fingerprint", "question", "decision")}
        result.update(checks=[{"id": c["id"], "condition": c["condition"],
                               "prerequisites": c["prerequisites"]} for c in data["checks"]],
                      has_recipe="recipe" in data, limitations=["Prospective only. No trial performed."])
        if "investigation" in data:
            result["investigation"] = {**data["investigation"], "status": "historical"}
        return result
