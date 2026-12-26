"""Versioned physical intent, separate per-rate CamillaDSP files and readback."""

from copy import deepcopy
from dataclasses import dataclass
import io
import math
from pathlib import Path

import numpy as np

from .._formats import AudioError, wave_info
from .._record_json import encode, fingerprint
from ._io import (
    MAX_DOCUMENT, MAX_TAPS, config_bytes, distinct_rates, document, fresh_directory, identity,
    integer, load_config, number, read_bytes, require,
)
from .graph import COEFFICIENTS, Graph, _biquad, delay_seconds, parse_graph


def _external(data, p, rate):
    """Only explicit file arguments are opened. Ignore all embedded locators."""
    if p["type"] == "Wav":
        import soundfile as sf
        require(not p.keys() - {"type", "channel", "filename"}, "Unsupported WAV extraction")
        # A decoder can return a shorter, apparently valid filter for a truncated WAV.
        # Check the declaration on the same bytes that will be bound to the design.
        stream = io.BytesIO(data)
        header = stream.read(12)
        require(header.startswith(b"RIFF") and header[8:] == b"WAVE", "Invalid kernel WAV header")
        try:
            info = wave_info(stream, header, len(data))
            require(info.rate == rate, "Kernel WAV header or rate mismatch")
            require(info.frames <= MAX_TAPS and info.channels <= 64, "Kernel WAV too large")
            channel = integer(p.get("channel", 0), "kernel channel", 0, info.channels - 1)
            stream.seek(0)
            with sf.SoundFile(stream) as audio:
                require((audio.samplerate, audio.channels, audio.subtype, audio.frames) ==
                        (rate, info.channels, info.subtype, info.frames), "Kernel WAV decoder mismatch")
                values = audio.read(always_2d=True)[:, channel]
                require(len(values) == info.frames, "Incomplete kernel WAV")
        except (AudioError, sf.SoundFileError) as exc:
            raise ValueError(f"Invalid kernel WAV: {exc}") from exc
    else:
        require(p["type"] == "Raw" and not p.keys() - {"type", "filename", "format"},
                "Use a complete Raw or Wav file for the named dependency")
        fmt = p.get("format", "TEXT")
        require(fmt in ("F64_LE", "F32_LE", "TEXT"), "Unsupported raw kernel format")
        if fmt == "TEXT":
            values = [float(line) for line in data.decode().splitlines()]
        else:
            values = np.frombuffer(data, dtype="<f8" if fmt == "F64_LE" else "<f4")
    require(0 < len(values) <= MAX_TAPS and np.isfinite(values).all(), "Invalid kernel values")
    return [float(v) for v in values]


def import_config(path, *, kernels=None):
    """Create editable intent. Supply external kernels as {filter_name: (rate_hz, path)}."""
    data = read_bytes(path)
    config = load_config(data)
    dependencies = {}
    for name, (declared, file) in (kernels or {}).items():
        spec = config["filters"][name]
        require(spec["type"] == "Conv" and integer(declared, "kernel rate") ==
                config["devices"]["samplerate"], "Kernel type or declared rate mismatch")
        raw = read_bytes(file)
        values = _external(raw, spec["parameters"], declared)
        dependencies[name] = {**identity(raw), "rate_hz": declared, "source": spec["parameters"]}
        spec["parameters"] = {"type": "Values", "values": values}
    parse_graph(config)
    return {"version": 1, "source": {**identity(data), "text": data.decode("utf-8"),
                                     "rate_hz": config["devices"]["samplerate"]},
            "dependencies": dependencies, "config": config, "rate_filters": {},
            "precision": "float64"}


def file_design(rate_hz, inputs, outputs=None, *, block_size=256):
    """Start a standalone, revision 1 design with inert file endpoints."""
    def endpoint(kind, channels, filename):
        return {"type": kind, "channels": channels, "filename": filename, "format": "F64_LE"}
    devices = {
        "samplerate": rate_hz, "chunksize": block_size,
        "capture": endpoint("RawFile", inputs, "input.raw"),
        "playback": endpoint("File", inputs if outputs is None else outputs, "output.raw"),
    }
    return {"version": 1, "precision": "float64", "rate_filters": {},
            "config": {"devices": devices, "filters": {}, "mixers": {}, "pipeline": []}}


def _validate(design):
    require(type(design.get("version")) is int and design["version"] == 1, "Unsupported design revision")
    require(not design.keys() - {"version", "config", "source", "dependencies", "precision",
                                "rate_filters", "intent"}, "Unexpected design field")
    require(design.get("precision", "float64") in ("float32", "float64"),
            "Choose float32 or float64 coefficients")
    base = integer(design["config"]["devices"]["samplerate"], "design rate")
    if "source" in design:
        source = design["source"]
        data = source["text"].encode("utf-8")
        original = {**identity(data), "text": source["text"]}
        # The editable clock selects the destination. Only the original
        # configuration can establish units for sample counts and kernels.
        config = load_config(data)
        base = integer(config["devices"]["samplerate"], "imported rate")
        if "rate_hz" in source:
            require(integer(source["rate_hz"], "imported rate") == base, "Conflicting imported rate")
            original["rate_hz"] = base
        require(original == source, "Preserved configuration has changed")
    require(isinstance(design.get("dependencies", {}), dict), "Invalid kernel dependencies")
    for key in design.get("rate_filters", {}):
        require(isinstance(key, str) and key.isdecimal()
                and str(integer(int(key), "override rate")) == key, "Invalid rate override key")
    require(len(encode(design)) <= MAX_DOCUMENT, "Design document too large")
    return base


def _prepare(design, rate, base):
    config = deepcopy(design["config"])
    config["devices"]["samplerate"] = rate
    filters = config.get("filters") or {}
    entry = design.get("rate_filters", {}).get(str(rate), {"rate_hz": rate, "filters": {}})
    require(isinstance(entry, dict) and set(entry) == {"rate_hz", "filters"}
            and integer(entry["rate_hz"], "override rate") == rate and isinstance(entry["filters"], dict),
            "Rate override binding mismatch")
    override = entry["filters"]
    require(not override.keys() - filters.keys(), "Unknown filter in rate override")
    filters.update(deepcopy(override))
    precision = design.get("precision", "float64")
    kernels, delays = {}, {}
    for i, (name, spec) in enumerate(sorted(filters.items())):
        p = spec.get("parameters", {})
        kind = spec.get("type")
        if kind == "Delay" and p.get("subsample") in (False, None):
            require(not p.keys() - {"delay", "unit", "subsample"}
                    and (p.get("subsample") is None or p["subsample"] is False),
                    "Unexpected delay parameter")
            seconds = delay_seconds(p, rate if name in override else base)
            frames = math.floor(seconds * rate + 0.5)
            delays[name] = {"requested_s": seconds, "samples": frames,
                            "achieved_s": frames / rate, "error_s": frames / rate - seconds}
            spec["parameters"] = {"unit": "samples", "delay": frames}
        if kind == "Conv" or (kind == "Biquad" and p.get("type") == "Free"):
            if name in design.get("dependencies", {}) and name not in override:
                dependency = design["dependencies"][name]
                require(isinstance(dependency, dict), f"Invalid dependency for {name}")
                declared = integer(dependency.get("rate_hz"), "kernel rate")
                require(declared == rate,
                        f"{name} dependency declared for {declared} Hz, supply an explicit {rate} Hz revision")
            require(rate == base or name in override,
                    f"{name} coefficients declared for {base} Hz, supply an explicit {rate} Hz revision")
        if kind == "Biquad":
            try:
                values = np.asarray(_biquad(p, rate), dtype=precision).tolist()
            except (ValueError, KeyError):
                # Preserve unsupported forms on inspection-only branches.
                continue
            spec["parameters"] = dict(type="Free", **dict(zip(COEFFICIENTS, values)))
        if kind == "Conv":
            require(set(p) == {"type", "values"} and p["type"] == "Values",
                    f"Missing bound kernel {name}")
            require(isinstance(p["values"], list) and 0 < len(p["values"]) <= MAX_TAPS,
                    f"Invalid kernel {name}")
            taps = np.asarray([number(x, "coefficient") for x in p["values"]], dtype=precision)
            data = taps.astype("<f8").tobytes()
            filename = f"kernel-{i}.raw"
            kernels[name] = ({"rate_hz": rate, "filename": filename, "format": "F64_LE",
                              "taps": len(taps), **identity(data)}, data)
            spec["parameters"] = {"type": "Values", "values": taps.tolist()}
    expected = parse_graph(config)
    for name, (info, _) in kernels.items():
        filters[name]["parameters"] = {"type": "Raw", "filename": info["filename"], "format": "F64_LE"}
    return config, expected, kernels, delays


@dataclass(frozen=True)
class Variant:
    graph: Graph
    expected: Graph
    config: dict
    record: dict
    problems: tuple[str, ...]
    config_data: bytes
    kernel_data: dict[str, bytes]

    @property
    def binding(self):
        return fingerprint({"design": self.record["design"], "precision": self.record["precision"],
                            "config": identity(self.config_data), "graph": self.graph.binding,
                            "kernels": {n: identity(d) for n, d in self.kernel_data.items()}})


def emit(design, directory, rates=None):
    """Publish a checked set. Failed rates stay explicit and never borrow a sibling file."""
    base = _validate(design)
    rates = distinct_rates([design["config"]["devices"]["samplerate"]] if rates is None else rates)
    design_id = fingerprint(design)
    manifest = {"version": 1, "design": design_id, "rates": rates, "variants": {},
                "status": "inspection_only", "live_apply": False}
    with fresh_directory(directory) as root:
        (root / "design.json").write_bytes(encode(design))
        for rate in rates:
            try:
                config, graph, kernels, delays = _prepare(design, rate, base)
            except ValueError as exc:
                manifest["variants"][str(rate)] = {"status": "failed", "reason": str(exc)}
                continue
            data = config_bytes(config)
            require(len(data) <= MAX_DOCUMENT, "Emitted configuration too large")
            folder = root / str(rate)
            folder.mkdir()
            (folder / "graph.yml").write_bytes(data)
            for meta, raw in kernels.values():
                (folder / meta["filename"]).write_bytes(raw)
            manifest["variants"][str(rate)] = {
                "rate_hz": rate, "graph": graph.binding, "config": identity(data),
                "design": design_id, "precision": design.get("precision", "float64"),
                "kernels": {name: pair[0] for name, pair in kernels.items()}, "delays": delays,
                "status": "inspection_only" if graph.unsupported else "emitted",
                "unsupported": graph.unsupported,
            }
        (root / "manifest.json").write_bytes(encode(manifest))
        for rate in rates:
            if manifest["variants"][str(rate)]["status"] != "failed":
                load_variant(root, rate)
    return manifest


def _manifest(root):
    path = root / "manifest.json"
    require(not path.is_symlink() and not (root / "design.json").is_symlink(), "Replaced manifest path")
    manifest = document(path)
    require(manifest.keys() == {"version", "design", "rates", "variants", "status", "live_apply"}
            and manifest["status"] == "inspection_only" and manifest["live_apply"] is False,
            "Unrecognized graph manifest or unsupported live action")
    integer(manifest["version"], "graph manifest revision", 1, 1)
    rates = distinct_rates(manifest["rates"])
    require(isinstance(manifest["variants"], dict)
            and set(map(str, rates)) == manifest["variants"].keys(), "Rate set mismatch")
    return manifest


def manifest_rates(directory):
    return _manifest(Path(directory))["rates"]


def load_variant(directory, rate, *, diagnostic=False):
    """Reparse the bytes at use. Only diagnostic reads may retain a changed file."""
    root = Path(directory)
    integer(rate, "rate_hz")
    folder = root / str(rate)
    manifest = _manifest(root)
    design = document(root / "design.json")
    base = _validate(design)
    require(rate in manifest["rates"], "Rate absent or unsupported manifest")
    record = manifest["variants"][str(rate)]
    require(isinstance(record, dict), "Invalid variant record")
    require(record.get("status") != "failed", record.get("reason", "Failed variant"))
    require(record.keys() == {"rate_hz", "graph", "config", "design", "precision",
                              "kernels", "delays", "status", "unsupported"}, "Incomplete variant record")
    original, expected, kernels, delays = _prepare(design, rate, base)
    require(record["status"] == ("inspection_only" if expected.unsupported else "emitted")
            and record["unsupported"] == expected.unsupported, "Changed support declaration")
    require(integer(record["rate_hz"], "emitted rate") == rate
            and record["design"] == manifest["design"] == fingerprint(design)
            and record["precision"] == design.get("precision", "float64")
            and record["graph"] == expected.binding and record["delays"] == delays,
            "Design, rate, graph or precision binding changed")
    require(record["kernels"] == {name: pair[0] for name, pair in kernels.items()},
            "Kernel manifest, format or rate mismatch")
    problems = []
    config_file = folder / "graph.yml"
    require(not folder.is_symlink() and not config_file.is_symlink(), "Replaced graph path")
    data = read_bytes(config_file)
    config = load_config(data)
    if record["config"] != identity(data) or data != config_bytes(original):
        problems.append("Changed configuration bytes or parameters")
    require(config["devices"]["samplerate"] == rate, "Changed sample rate")
    raw, samples = {}, {}
    for name, (meta, _) in kernels.items():
        path = folder / meta["filename"]
        require(not path.is_symlink(), "Replaced kernel path")
        try:
            require(config["filters"][name]["parameters"] == original["filters"][name]["parameters"],
                    f"Changed kernel reference {name}")
            blob = read_bytes(path, MAX_TAPS * 8)
            require(identity(blob)["sha256"] == meta["sha256"], f"Changed kernel bytes {name}")
        except (KeyError, OSError, ValueError) as exc:
            problems.append(f"Unverified kernel {name}: {exc}")
            continue
        raw[name] = blob
        samples[name] = np.frombuffer(blob, "<f8").tolist()
    actual = parse_graph(config, kernels=samples)
    if actual != expected:
        problems.append("Realized stages or routing differ from design")
    require(diagnostic or not problems, ", ".join(problems))
    return Variant(actual, expected, config, record, tuple(problems), data, raw)
