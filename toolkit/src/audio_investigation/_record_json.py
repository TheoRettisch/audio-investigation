"""Strict JSON shared by record requests, evidence and snapshots."""

import hashlib
import json
from pathlib import Path
import re

from ._formats import AudioError


def require(condition, message):
    if not condition:
        raise AudioError("invalid_investigation", message)


def bound(condition, message):
    if not condition:
        raise AudioError("invalid_selection", message)


def fields(value, required, optional=""):
    require(isinstance(value, dict), "Expected a JSON object")
    missing = set(required.split()) - value.keys()
    extra = value.keys() - set((required + " " + optional).split())
    require(not missing, f"Missing fields: {sorted(missing)}")
    require(not extra, f"Unknown fields: {sorted(extra)}")


def words(value, keys):
    for key in keys.split():
        require(isinstance(value.get(key), str) and value[key].strip(), f"Supply nonempty {key}")


def sequence(value, name, *, empty=False):
    require(isinstance(value, list) and (empty or value), f"Invalid or missing {name} list")
    return value


def digest(value, name):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), f"Invalid {name}")


def _object(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "Duplicate JSON key")
    return result


def _check_types(value):
    if isinstance(value, dict):
        for key, item in value.items():
            require(isinstance(key, str), "JSON keys must be strings")
            _check_types(item)
    elif isinstance(value, list):
        for item in value:
            _check_types(item)
    else:
        require(value is None or type(value) in (str, bool, int, float), "Expected a JSON value")


def encode(value):
    try:
        _check_types(value)
        return json.dumps(value, allow_nan=False, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")
    except (ValueError, RecursionError) as exc:
        raise AudioError("invalid_investigation", f"Invalid JSON: {exc}") from exc


def fingerprint(value):
    return hashlib.sha256(encode(value)).hexdigest()


def read_json(path):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_object)
        encode(value)  # Reject non-finite numbers, overflow and unpaired surrogates.
        return value
    except (ValueError, RecursionError) as exc:
        raise AudioError("invalid_investigation", f"Invalid UTF-8 JSON in {path}: {exc}") from exc
    except (OSError, TypeError) as exc:
        raise AudioError("io_error", f"Cannot read JSON from {path}: {exc}") from exc
