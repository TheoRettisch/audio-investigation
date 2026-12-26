"""Public G08 file-only qualification. Run against the installed candidate, outside Git."""

import argparse
from copy import deepcopy
from importlib.metadata import version
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess

import numpy as np
import soundfile as sf

from audio_investigation.dsp import compare_engine, decide, emit, file_design, virtual_profile

# Declare these independently of the emitted design, simulator and file runner.
RATES = {44100: 221, 48000: 240, 96000: 480, 192000: 960}
LIMITS = {"absolute_fs": 1e-10, "timing_frames": 0, "peak_fs": .75}
BLOCK = 256
BINARY = "f9c7136b596af608e9b2abfcc1eadfd1118269571a4f6f8ec4de4d3d61393cb6"
DECLARATION = {
    "revision": 1, "rates_and_expected_delay_frames": RATES, "limits": LIMITS,
    "frames": 1024, "block": BLOCK, "format": "F64_LE", "executable_sha256": BINARY,
    "initial_state": "zero", "comparison": "unshifted, all channels, all frames including tails",
    "oracle": "signed delayed average, three fixed taps, half-pole recurrence, muted output",
    "failure": "reject any missing, incompatible, failed, shifted, clipped or incomplete check",
}


def graph_design():
    design = file_design(48000, 2, 4, block_size=BLOCK)
    cfg = design["config"]
    cfg["mixers"]["fan"] = {
        "channels": {"in": 2, "out": 4},
        "mapping": [
            {"dest": 0, "sources": [{"channel": i, "gain": .5, "scale": "linear"} for i in [0, 1]]},
            {"dest": 1, "sources": [{"channel": 1}]},
            {"dest": 2, "sources": [{"channel": 0}]},
            {"dest": 3, "sources": [{"channel": 1}], "mute": True},
        ],
    }
    cfg["filters"] = {
        "delay": {"type": "Delay", "parameters": {"unit": "ms", "delay": 5}},
        "trim": {"type": "Gain", "parameters": {"gain": .5, "scale": "linear", "inverted": True}},
        "kernel": {"type": "Conv", "parameters": {"type": "Values", "values": [.5, -.25, .125]}},
        "pole": {"type": "Biquad", "parameters": {
            "type": "Free", "a1": -.5, "a2": 0., "b0": .5, "b1": 0., "b2": 0.}},
    }
    cfg["pipeline"] = [
        {"type": "Mixer", "name": "fan"},
        {"type": "Filter", "channels": [0], "names": ["delay", "trim"]},
        {"type": "Filter", "channels": [1], "names": ["kernel"]},
        {"type": "Filter", "channels": [2], "names": ["pole"]},
    ]
    for rate in RATES:
        design["rate_filters"][str(rate)] = {
            "rate_hz": rate, "filters": {k: deepcopy(cfg["filters"][k]) for k in ("kernel", "pole")}}
    return design


def fixture(delay):
    baseline = np.zeros((1024, 2))
    baseline[[0, 255, 256, 789, 1023]] = [
        [.5, .5], [-.75, .125], [.25, -.25], [.25, .5], [.75, .625]]
    expected = np.zeros((2304, 4))
    for n, (left, right) in enumerate(baseline):
        expected[n + delay, 0] = -.25 * (left + right)
        expected[n:n+3, 1] += right * np.array([.5, -.25, .125])
        expected[n, 2] += .5 * left
    for i in range(1, len(expected)):
        expected[i, 2] += expected[i-1, 2] / 2
    return baseline, expected


def _admission(root, report, wrong):
    def recheck(evidence):
        return decide(root / "emitted", "optimization", profile=virtual_profile(),
                      evidence={"engine": evidence, "require_engine": True})

    full = recheck(report)
    if full["status"] != "eligible":
        raise RuntimeError(f"Full engine witness rejected: {full['reasons']}")
    checks = {"complete": full["binding"]}
    for kind in ("one_probe", "no_recording"):
        shortened = deepcopy(report)
        probes = shortened["variants"]["48000"]["probes"]
        if kind == "one_probe":
            del probes[1:]
        else:
            del probes[-1]
        del shortened["binding"]
        canonical = json.dumps(shortened, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        shortened["binding"] = hashlib.sha256(canonical.encode()).hexdigest()
        result = recheck(shortened)
        if (result["status"] != "blocked" or result["variants"]["96000"]["status"] != "eligible"
                or not any("Incomplete engine probe set" in reason for reason in result["reasons"])):
            raise RuntimeError(f"Rebound incomplete report did not fail coverage: {kind}")
        checks[kind] = result["reasons"]
    history = recheck([wrong, report])
    if (history["status"] != "blocked" or history["variants"]["48000"]["status"] != "blocked"
            or history["variants"]["44100"]["status"] != "eligible"):
        raise RuntimeError("The later passing rate erased an applicable failure")
    checks["contradiction"] = history["reasons"]
    return checks


def _controls(root, binary, report):
    # These use separate witnesses. A missing rate cannot qualify the joint set.
    design = graph_design()
    del design["rate_filters"]["96000"]
    emit(design, root / "partial", [48000, 96000])
    partial = compare_engine(root / "partial", root / "partial-witness", executable=binary)
    if (partial["status"] != "outstanding" or partial["variants"]["48000"]["status"] != "passed"
            or partial["variants"]["96000"]["status"] != "outstanding"):
        raise RuntimeError("Incorrect partial engine evidence")

    # Changing the reference by one block must fail while aligned agreement survives.
    shifted = np.pad(fixture(240)[1], ((256, 0), (0, 0)))
    sf.write(root / "shifted.wav", shifted, 48000, subtype="DOUBLE")
    wrong = compare_engine(root / "emitted", root / "offset-witness", executable=binary,
                           rates=[48000], recordings={
                               48000: (root / "baseline-48000.wav", root / "shifted.wav")})
    probe = wrong["variants"]["48000"]["probes"][-1]
    result = probe["vs_reference"]["channels"][0]
    actual = np.fromfile(root / "offset-witness/48000/recording/output.raw", "<f8").reshape(shifted.shape)
    if (wrong["status"] != "failed" or not probe["vs_simulation"]["passed"]
            or result["offset_frames"] != -256 or result["timing_passed"]
            or np.max(np.abs(actual[:-256] - shifted[256:])) > 1e-10):
        raise RuntimeError("Unshifted timing check did not distinguish the wrong reference")

    invalid = file_design(48000, 1)
    invalid["config"]["filters"]["invalid"] = {
        "type": "Biquad", "parameters": {"type": "UnsupportedFixture"}}
    emit(invalid, root / "invalid")
    rejected = compare_engine(root / "invalid", root / "rejected-witness", executable=binary)
    if (rejected["status"] != "failed"
            or "rejected" not in rejected["variants"]["48000"].get("reason", "")):
        raise RuntimeError("Engine configuration rejection missing")
    return {"partial": partial["binding"], "wrong_reference": wrong["binding"],
            "rejected_configuration": rejected["binding"], "admission": _admission(root, report, wrong)}


def check(directory):
    executable = os.environ.get("CAMILLADSP_BIN")
    cli = shutil.which("audio-investigation")
    if not cli or not executable:
        raise RuntimeError("Require the installed CLI and explicit CAMILLADSP_BIN")
    root = Path(directory).absolute()
    root.mkdir(mode=0o700)
    plan = {**DECLARATION, "python": platform.python_version(), "cli": cli,
            "versions": {k: version(k) for k in ("audio-investigation", "numpy", "scipy", "soundfile")}}
    (root / "declaration.json").write_text(json.dumps(plan, indent=2))
    emit(graph_design(), root / "emitted", list(RATES))
    args = [cli, "dsp", "engine", "emitted", "witness", "--executable", executable,
            "--peak-fs", ".75", "--timing-frames", "0", "--absolute-fs", "1e-10"]
    for rate, delay in RATES.items():
        audio, reference = f"baseline-{rate}.wav", f"known-{rate}.wav"
        original, expected = fixture(delay)
        sf.write(root / audio, original, rate, subtype="DOUBLE")
        sf.write(root / reference, expected, rate, subtype="DOUBLE")
        args.extend(["--recording", str(rate), audio, reference])
    result = subprocess.run(args, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
    (root / "cli.json").write_bytes(result.stdout)
    (root / "cli.stderr").write_bytes(result.stderr)
    result.check_returncode()
    summary = json.loads(result.stdout)
    report = json.loads((root / "witness" / "report.json").read_text())
    if (summary["status"] != "passed" or summary["binding"] != report["binding"]
            or report["backend"].get("sha256") != BINARY or report["plan"]["limits"] != LIMITS
            or report["plan"]["rates"] != list(RATES)):
        raise RuntimeError(f"Engine check incomplete or failed, inspect {root / 'cli.json'}")
    checks = {}
    for rate, delay in RATES.items():
        row = report["variants"][str(rate)]
        names = {p["name"] for p in row["probes"] if p["status"] == "passed"}
        required = {"input-0", "input-1", "silence", "opposing", "concurrent", "recording",
                    "sweep", "transient", "sustained"}
        if names != required or not row["numerical"]["passed"] or row["status"] != "passed":
            raise RuntimeError(f"Missing evidence at {rate}")
        actual = np.fromfile(root / "witness" / str(rate) / "recording" / "output.raw", "<f8")
        original, expected = fixture(delay)
        baseline, native = sf.read(root / f"baseline-{rate}.wav")
        if native != rate or not np.array_equal(baseline, original):
            raise RuntimeError(f"Baseline changed at {rate}")
        actual = actual.reshape(expected.shape)
        errors = abs(actual - expected).max(axis=0)
        if not (errors <= 1e-10).all() or np.max(abs(actual)) > .75:
            raise RuntimeError(f"Unshifted reference mismatch at {rate}")
        onset = int(np.flatnonzero(abs(actual[:, 0]) > 1e-10)[0])
        if onset != delay:
            raise RuntimeError(f"Incorrect delay at {rate}")
        checks[rate] = {"onset": onset, "errors_fs": errors.tolist(), "probes": sorted(names)}
    return {"report": str(root / "witness" / "report.json"), "binding": report["binding"],
            "checks": checks, "controls": _controls(root, executable, report), "status": "passed"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory")
    print(json.dumps(check(parser.parse_args().new_directory), indent=2))
