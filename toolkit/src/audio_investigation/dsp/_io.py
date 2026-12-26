"""Bounded local documents and fresh, atomic directory publication on WSL."""

import ctypes
from contextlib import contextmanager
import hashlib
import json
import math
import os
import re
from pathlib import Path
import tempfile

from .._record_json import _object, encode, read_json
from .._render import publishing

MAX_DOCUMENT = 16 << 20
MAX_TAPS = 131072


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(value, name, lo=-1e30, hi=1e30):
    require(type(value) in (float, int) and lo <= value <= hi and math.isfinite(value),
            f"{name} must be finite in [{lo}, {hi}]")
    return float(value)


def integer(value, name, lo=1, hi=768000):
    require(type(value) is int and lo <= value <= hi, f"{name} must be an integer in [{lo}, {hi}]")
    return value


def distinct_rates(rates):
    require(isinstance(rates, (list, tuple)) and 1 <= len(rates) <= 32,
            "Specify 1 to 32 intended rates in Hz")
    for rate in rates:
        integer(rate, "rate_hz")
    require(len(set(rates)) == len(rates), "Repeated rate")
    return list(rates)


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def read_bytes(path, limit=MAX_DOCUMENT):
    path = Path(path)
    require(path.is_file(), f"Missing or nonregular file {path}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, f"File exceeds {limit} bytes")
    return data


def document(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_size <= MAX_DOCUMENT,
            f"Missing, nonregular or oversized document {path}")
    doc = read_json(path)
    require(isinstance(doc, dict), "Expected a JSON object")
    return doc


def publish(path, doc):
    data = encode(doc)
    require(len(data) <= MAX_DOCUMENT, "Document too large")
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        with publishing([(temp.name, path)]):
            return {"path": str(path), **identity(data)}


@contextmanager
def fresh_directory(path):
    """No partial result and no overwrite, even of another writer's empty directory."""
    path = Path(path)
    require(not os.path.lexists(path), f"Choose a fresh directory, {path} already exists")
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        stage = Path(scratch) / "pending"
        stage.mkdir(mode=0o700)
        yield stage
        # renameat2 with RENAME_NOREPLACE, same filesystem. Never fall back to replace.
        rename = ctypes.CDLL(None, use_errno=True).renameat2
        if rename(-100, os.fsencode(stage), -100, os.fsencode(path), 1):
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), path)


def load_config(data, *, group="dsp"):
    """Decode a single inert configuration. No aliases, merges or executable tags."""
    try:
        # The emitted subset can also be reopened without the optional YAML reader.
        config = json.loads(data, object_pairs_hook=_object)
    except json.JSONDecodeError:
        pass
    except RecursionError as exc:
        raise ValueError("Nested too deeply") from exc
    else:
        require(isinstance(config, dict), "Expected a configuration mapping")
        encode(config)
        return config

    try:
        import yaml
    except ImportError as exc:
        raise ValueError(f"Install audio-investigation[{group}] to read YAML") from exc

    class ConfigLoader(yaml.SafeLoader):
        def compose_node(self, parent, index):
            require(not self.check_event(yaml.AliasEvent), "Expand YAML aliases before import")
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            mapping = super().construct_mapping(node, deep)
            require(len(mapping) == len(node.value), "Duplicate configuration key")
            return mapping

    # CamillaDSP accepts YAML 1.2. Preserve names such as 'on' and 'off'.
    ConfigLoader.yaml_implicit_resolvers = {
        letter: [(tag, pattern) for tag, pattern in rules
                 if not tag.endswith((":bool", ":timestamp", ":int"))]
        for letter, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }
    ConfigLoader.add_implicit_resolver("tag:yaml.org,2002:bool",
                                      re.compile("^(true|false)$", re.I), list("tTfF"))
    ConfigLoader.add_implicit_resolver("tag:yaml.org,2002:int",
                                      re.compile(r"^[+-]?(0|[1-9][0-9]*)$"), list("+-0123456789"))
    ConfigLoader.add_implicit_resolver("tag:yaml.org,2002:float",
                                      re.compile(r"^[+-]?[0-9]+[eE][+-]?[0-9]+$"), list("+-0123456789"))
    try:
        config = yaml.load(data, Loader=ConfigLoader)
    except (yaml.YAMLError, RecursionError, UnicodeError) as exc:
        raise ValueError(f"Invalid DSP configuration: {exc}") from exc
    require(isinstance(config, dict), "Expected a configuration mapping")
    encode(config)  # Reject any non-finite numbers, non-string keys and binary objects.
    return config


def config_bytes(config):
    # JSON is a deterministic YAML subset and round-trips binary64 coefficients.
    return json.dumps(config, allow_nan=False, sort_keys=True, indent=2).encode("utf-8")
