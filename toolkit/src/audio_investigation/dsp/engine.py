"""Optional, explicitly selected CamillaDSP file-only witness for emitted graphs."""

from copy import deepcopy
from pathlib import Path
import subprocess

import numpy as np

from .._record_json import encode, fingerprint
from ._io import config_bytes, distinct_rates, fresh_directory, identity, number, read_bytes, require
from .artifacts import load_variant, manifest_rates
from .simulation import (
    MAX_VALUES, Limits, compare_samples, peak, read_recording, reference_output, render, tail_length,
)
from .verification import PROBES, READ_ERRORS, probes, sample_identity, verify_variant

VERSION = "CamillaDSP 4.1.3 (05e9cfc)"
UPSTREAM = "05e9cfcdf43c0dfe078ed3feb8af4c8bd701fd74"
EXECUTABLE_SHA256 = "f9c7136b596af608e9b2abfcc1eadfd1118269571a4f6f8ec4de4d3d61393cb6"
FLAGS = ["--loglevel", "error"]


def _invoke(executable, args, folder, timeout_s):
    result = subprocess.run(
        [executable, *args], cwd=folder, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout_s,
        env={"HOME": str(folder.resolve()), "LC_ALL": "C"}, check=False)
    return {"args": args, "returncode": result.returncode,
            "log": result.stdout[:65536].decode("utf-8", "replace").strip()}


def _identify(executable, root, timeout_s):
    backend = {"status": "missing", "expected_version": VERSION, "upstream": UPSTREAM,
               "expected_sha256": EXECUTABLE_SHA256}
    if not executable:
        return backend
    try:
        path = Path(executable).resolve(strict=True)
        backend.update(path=str(path), **identity(read_bytes(path, 64 << 20)))
        if backend["sha256"] != EXECUTABLE_SHA256:
            backend["status"] = "incompatible"
            return backend  # Do not execute an unrecognized program, even for --version.
        result = _invoke(path, ["--version"], root, timeout_s)
        backend["version"] = result["log"]
        backend["status"] = "available" if (
            result["returncode"] == 0 and result["log"] == VERSION) else "incompatible"
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        backend["reason"] = str(exc)
    return backend


def _file_config(variant):
    """Whitelist processing with canonical kernel files and substitute only the two names."""
    require(not variant.problems and not variant.graph.unsupported,
            "Only intact supported variants can be executed")
    cfg = deepcopy(variant.config)
    devices = cfg["devices"]
    require(set(devices) == {"capture", "playback", "samplerate", "chunksize"},
            "Use plain file endpoints with no device, silence or rate overrides")
    require(not cfg.get("processors"), "External processors are outside the file runner")
    changed = {}
    for key, kind, filename in (("capture", "RawFile", "input.raw"), ("playback", "File", "output.raw")):
        endpoint = devices[key]
        require(endpoint.get("type") == kind and endpoint.get("format") == "F64_LE"
                and set(endpoint) == {"type", "channels", "format", "filename"},
                f"Refused {key} endpoint, require {kind} F64_LE")
        changed[key] = {"original": endpoint["filename"], "tested": filename,
                        "type": kind, "format": "F64_LE", "channels": endpoint["channels"]}
        endpoint["filename"] = filename
    for name, spec in (cfg.get("filters") or {}).items():
        require("$" not in name and spec["type"] in ("Gain", "Delay", "Biquad", "Conv", "Limiter"),
                "Refused unresolved or unmodeled filter")
        if spec["type"] == "Conv":
            require(name in variant.kernel_data, "Refused unbound kernel")
            filename = variant.record["kernels"][name]["filename"]
            require(spec["parameters"] == {"type": "Raw", "filename": filename, "format": "F64_LE"}
                    and Path(filename).name == filename, "Refused external kernel path")
    return config_bytes(cfg), changed


def _saved(variant, paths):
    graph = variant.graph
    samples, source = read_recording(paths[0], graph.rate_hz, graph.inputs)
    expected, ref = read_recording(paths[1], graph.rate_hz, graph.outputs)
    require(len(expected) >= len(samples) + tail_length(graph),
            "Supply a full independent reference through the filter observation tail")
    require(len(expected) % graph.block_size == 0, "Use a whole-block reference with explicit tail")
    require(len(expected) * graph.inputs <= MAX_VALUES, "Recording exceeds input budget")
    padded = np.pad(samples, ((0, len(expected) - len(samples)), (0, 0)))
    return padded, expected, {"baseline": source, "baseline_peak_fs": peak(samples),
                              "reference": ref, "appended_zero_frames": len(expected) - len(samples)}


def _execute(backend, folder, variant, tested, name, samples, limits, timeout_s,
             *, independent=None, sources=None):
    """Each probe starts in a separate private folder with no inherited signal state."""
    root = folder / name
    root.mkdir()
    (root / "graph.yml").write_bytes(tested)
    for kernel, blob in variant.kernel_data.items():
        (root / variant.record["kernels"][kernel]["filename"]).write_bytes(blob)
    simulated = render(variant.graph, samples)
    expected = reference_output(variant.expected, samples) if independent is None else independent
    row = {"name": name, "status": "failed", "calls": [], "sources": sources}
    for key, values in (("input", samples), ("simulated", simulated), ("expected", expected)):
        (root / f"{key}.raw").write_bytes(np.asarray(values, dtype="<f8").tobytes())
        row[key] = sample_identity(values)
    try:
        for mode in (["--check"], []):
            result = _invoke(backend["path"], [*FLAGS, *mode, "graph.yml"], root, timeout_s)
            row["calls"].append(result)
            if result["returncode"]:
                row["reason"] = "Engine rejected configuration" if mode else "Engine execution failed"
                return row
        blob = read_bytes(root / "output.raw", 8 * MAX_VALUES)
        row["output_bytes"] = identity(blob)
        require(len(blob) == 8 * len(samples) * variant.graph.outputs,
                "Incorrect engine output length including tail")
        output = np.frombuffer(blob, "<f8").reshape(len(samples), variant.graph.outputs)
        row["output"] = sample_identity(output)
        row["vs_reference"] = compare_samples(output, expected, limits)
        row["vs_simulation"] = compare_samples(output, simulated, limits)
        if row["vs_reference"]["passed"] and row["vs_simulation"]["passed"]:
            row["status"] = "passed"
        else:
            row["reason"] = "Unshifted engine discrepancy"
    except READ_ERRORS + (subprocess.TimeoutExpired,) as exc:
        row["reason"] = str(exc)
    return row


def _check_rate(directory, rate, folder, backend, recording, limits, timeout_s):
    row = {"rate_hz": rate, "status": "outstanding", "probes": [], "numerical": None}
    try:
        variant = load_variant(directory, rate, diagnostic=True)
        graph = variant.graph
        row.update(variant=variant.binding, configuration=identity(variant.config_data),
                   kernels=variant.record["kernels"], precision=variant.record["precision"],
                   block_size=graph.block_size, initial_state="zero", processing="float64")
        row["numerical"] = verify_variant(variant, hz=[50, 1000, 10000], limits=limits)
        tested, endpoints = _file_config(variant)
        row.update(tested=identity(tested), endpoints=endpoints)
        if backend["status"] != "available":
            row["reason"] = f"Backend {backend['status']}"
            return row
        folder.mkdir()
        (folder / "emitted.yml").write_bytes(variant.config_data)
        for name, samples in probes(graph):
            result = _execute(backend, folder, variant, tested, name, samples, limits, timeout_s)
            row["probes"].append(result)
            if result["status"] != "passed":
                row.update(status="failed", reason=result["reason"])
                return row
        if recording is not None:
            samples, expected, sources = _saved(variant, recording)
            result = _execute(backend, folder, variant, tested, "recording", samples, limits,
                              timeout_s, independent=expected, sources=sources)
            row["probes"].append(result)
            if result["status"] != "passed":
                row.update(status="failed", reason=result["reason"])
                return row
        require(load_variant(directory, rate).binding == variant.binding,
                "Artifact changed during engine execution")
        require(identity(read_bytes(backend["path"], 64 << 20))["sha256"] == EXECUTABLE_SHA256,
                "Engine changed during use")
        row["status"] = "passed" if row["numerical"]["passed"] else "failed"
        if row["status"] != "passed":
            row["reason"] = "Failed numerical prerequisite"
    except READ_ERRORS as exc:
        row["reason"] = str(exc)
    return row


def compare_engine(directory, output, *, executable=None, rates=None, recordings=None,
                   limits=Limits(), timeout_s=15):
    """Witness reloaded graphs, retaining inputs, outputs, references and full suffixes."""
    rates = manifest_rates(directory) if rates is None else distinct_rates(rates)
    recordings = {} if recordings is None else recordings
    require(not recordings.keys() - set(rates), "Recording outside the requested rate set")
    number(timeout_s, "timeout", .01, 120)
    plan = {"version": 1, "rates": rates, "limits": vars(limits), "timeout_s": timeout_s,
            "saved_rates": sorted(recordings), "probes": PROBES, "timing": "unshifted",
            "expected_sha256": EXECUTABLE_SHA256, "flags": FLAGS}
    with fresh_directory(output) as root:
        (root / "plan.json").write_bytes(encode(plan))
        backend = _identify(executable, root, timeout_s)
        rows = {str(rate): _check_rate(directory, rate, root / str(rate), backend,
                                       recordings.get(rate), limits, timeout_s) for rate in rates}
        states = {row["status"] for row in rows.values()}
        status = "failed" if "failed" in states else (
            "passed" if states == {"passed"} else "outstanding")
        report = {"version": 1, "plan": plan, "backend": backend, "variants": rows,
                  "status": status, "evidence": "offline_file_engine", "physical": False}
        report["binding"] = fingerprint(report)
        (root / "report.json").write_bytes(encode(report))
    return report
