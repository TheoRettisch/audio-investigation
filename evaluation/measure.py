"""Measure a development control and marked copy with the pinned event scanner."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
BASELINE = "543520b8d6068f3c3ae076dafbbdff22c69d9f6d"
OPTIONS = dict(limit=10, transient_db=18, drop_db=20, min_gap_frames=None,
               repeat_frames=[64, 128, 256], counter_channel=None)
VARIANTS = {
    "baseline": {},
    "margin-21": {"transient_db": 21},
    "repeat-32": {"repeat_frames": [32, *OPTIONS["repeat_frames"]]},
    "repeat-512": {"repeat_frames": [*OPTIONS["repeat_frames"], 512]},
    "repeat-both": {"repeat_frames": [32, *OPTIONS["repeat_frames"], 512]},
    "adaptive": {"impulse_trial": dict(
        name="adaptive", revision=1, active_fs=0.01, active_db=14, context="changes.full_context",
        reference="Larger median absolute first difference of the two guarded flanks",
    )},
    "residual": {"impulse_trial": dict(
        name="residual", revision=1, residual_db=18, context="changes.full_context",
        reference="Larger median absolute error from prediction by the mean of both neighbors",
    )},
}
MEMBERS = ("clean", "marked")


def tolerances(rate):
    # Largest integer offset within the specified time, even at fractional ms rates.
    return dict(impulse="exact anchor", step="exact anchor", gap="exact run",
                zero_run="exact run", repeat="both witnesses", burst="positive overlap",
                attenuation_edge_frames=2 * rate // 1000, ringing_onset_frames=5 * rate // 1000,
                ringing_frequency="one reported resolution width")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def development_manifest(data):
    manifest = json.loads(data)
    if manifest["split"] != "development":
        raise ValueError("Leave the holdout closed")
    limits = tolerances(manifest["events"]["rate_hz"])
    # Original synthetic fixtures predate the separate preparation step.
    if "source" in manifest and manifest.get("tolerances") != limits:
        raise ValueError("Unexpected pre-scan tolerances")
    return manifest


def scan(archive, source_path, destination):
    """Run in a fresh interpreter so peak RSS belongs to one scan."""
    sys.path.insert(0, archive)
    import audio_investigation as toolkit

    if not Path(toolkit.__file__).is_relative_to(archive):
        raise ValueError("Pinned toolkit was not loaded")
    selection, variant = json.load(sys.stdin)
    options = OPTIONS | VARIANTS[variant]
    detect = toolkit.detect_events
    if "impulse_trial" in options:
        # Load the experiment only after binding the toolkit to the archive.
        sys.path.insert(1, str(ROOT))
        from evaluation.impulses import detect

    start = time.perf_counter()
    with toolkit.local_output(destination) as out, toolkit.open_audio(source_path) as source:
        result = detect(source.select(**selection), **options, details=out)
    elapsed = time.perf_counter() - start
    print(json.dumps(dict(elapsed_seconds=elapsed,
                          peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          summary=result.summary()), allow_nan=False))


def rank(hit):
    return (hit["demotion"], hit["class_order"], -hit["strength"],
            hit["start_frame"], hit["source_index"], hit["key"])


def replay(summary, records):
    """Reconstruct revision 1's binding and global prefix without running a detector."""
    method = summary["method"]
    if method["name"] != "events" or method["revision"] != 1:
        raise ValueError("Expected revision 1 event detail")
    parent = summary["input"]
    view = parent["selection"]
    source = dict(parent["source"])
    del source["path"]
    settings = dict(summary["settings"])
    limit = settings.pop("limit")
    binding = ["events", 1, dict(parent, source=source), settings]
    identifier = hashlib.sha256(json.dumps(binding, sort_keys=True, allow_nan=False).encode()).hexdigest()
    findings = summary["findings"]
    if identifier != findings["scan_id"] or limit != OPTIONS["limit"]:
        raise ValueError("Invalid scan binding or review limit")
    classes = settings["priority"]["classes"]
    counts = Counter(dict.fromkeys(classes, 0))
    channels = {i: Counter() for i in view["channels"]}
    seen = set()
    for hit in records:
        i, family = hit["source_index"], hit["category"]
        a, b = hit["start_frame"], hit["stop_frame"]
        key = f"{i}/{family}/{a}/{b}"
        if (hit["scan_id"] != identifier or hit["key"] != key or key in seen
                or i not in channels or family not in classes or hit["class_order"] != classes[family]
                or not view["start_frame"] <= a <= hit["anchor_frame"] < b <= view["stop_frame"]):
            raise ValueError(f"Invalid, misbound or duplicate candidate: {key}")
        seen.add(key)
        channels[i][family] += 1
        counts[family] += 1

    ordered = sorted(records, key=rank)
    totals = [dict(source_index=i, total=c.total(), by_category=c) for i, c in channels.items()]
    if (len(ordered) != findings["total"] or findings["omitted"] != max(0, len(ordered) - limit)
            or dict(counts) != findings["by_category"] or totals != findings["by_channel"]
            or ordered[:limit] != findings["candidates"]):
        raise ValueError("Detail does not reproduce counts, omissions and ordered shortlist")
    return ordered


def check_member(directory, member, manifest, trial):
    measurement = trial["scans"][member]
    path = directory / f"{member}.json"
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != measurement["detail_sha256"]:
        raise ValueError(f"Changed {member} detail")
    detail = json.loads(data)
    summary = measurement["summary"]
    if detail["summary"] != summary:
        raise ValueError(f"Wrong summary in {member} detail")
    events = manifest["events"]
    wav = directory.parent / f"{member}.wav"
    source = summary["input"]["source"]
    expected = manifest["sha256"][wav.name]
    if (source["sha256"] != expected or digest(wav) != expected
            or source["rate_hz"] != events["rate_hz"] or source["frame_count"] != events["frames"]
            or source["channels"] != len(events["channels"])):
        raise ValueError(f"Wrong recording or frame grid for {member}")
    view = summary["input"]["selection"]
    support = summary["support"]
    request = trial["selection"]
    if (any(view[k] != v for k, v in request.items())
            or support["source_indices"] != view["channels"]
            or support["audio_source_indices"] != view["channels"]
            or any(support[k] != view[k] for k in ("start_frame", "stop_frame"))):
        raise ValueError(f"Wrong selection or support for {member}")
    settings = summary["settings"]
    expected = OPTIONS | VARIANTS[trial.get("variant", "baseline")]
    expected["min_gap_frames"] = settings["cell_frames"]
    if (any(k not in settings or settings[k] != v for k, v in expected.items())
            or ("impulse_trial" in settings) != ("impulse_trial" in expected)):
        raise ValueError("Unexpected detector settings for declared trial")
    # Each second witness must fit and have room for its entire predecessor.
    lengths = []
    for length in expected["repeat_frames"]:
        first, last = view["start_frame"] + length, view["stop_frame"] - length
        bounds = (dict(status="searched", start_frame=first, stop_frame=last + 1)
                  if first <= last else dict(status="insufficient_frames"))
        lengths.append(dict(length_frames=length, **bounds))
    if support["repeats"]["lengths"] != lengths:
        raise ValueError("Repeat coverage differs from the declared search")
    return replay(summary, detail["records"])


def load_pair(directory, *, allow_variant=False):
    """Validate both sides, including the independent key, before releasing either."""
    trial = json.loads((directory / "trial.json").read_bytes())
    variant = trial.get("variant", "baseline")
    if variant not in VARIANTS or (variant != "baseline" and not allow_variant):
        raise ValueError(f"Unexpected detector variant: {variant}")
    data = (directory.parent / "manifest.json").read_bytes()
    if trial["baseline"] != BASELINE or trial["manifest_sha256"] != hashlib.sha256(data).hexdigest():
        raise ValueError("Baseline or fixture manifest changed")
    manifest = development_manifest(data)
    if trial["tolerances"] != tolerances(manifest["events"]["rate_hz"]):
        raise ValueError("Matching tolerances changed")
    ordered = {m: check_member(directory, m, manifest, trial) for m in MEMBERS}
    clean, marked = (trial["scans"][m]["summary"] for m in MEMBERS)
    if (clean["settings"] != marked["settings"] or clean["method"] != marked["method"]
            or clean["input"]["selection"] != marked["input"]["selection"]
            or clean["input"]["operations"] != marked["input"]["operations"]):
        raise ValueError("Mismatched scan pair")
    return manifest, trial, ordered


def measure(fixture, *, start_frame=0, stop_frame=None, channels=None, variant="baseline"):
    if variant not in VARIANTS:
        raise ValueError(f"Unknown detector variant: {variant}")
    fixture = fixture.resolve()
    if fixture.is_relative_to(ROOT):
        raise ValueError("Use a private fixture directory outside the checkout")
    data = (fixture / "manifest.json").read_bytes()
    manifest = development_manifest(data)
    for member in MEMBERS:
        name = f"{member}.wav"
        if digest(fixture / name) != manifest["sha256"][name]:
            raise ValueError(f"Changed {member} copy before scanning")
    events = manifest["events"]
    selection = dict(start_frame=start_frame,
                     stop_frame=events["frames"] if stop_frame is None else stop_frame,
                     channels=list(range(len(events["channels"]))) if channels is None else channels)
    prefix = "revision-1" if variant == "baseline" else variant
    directory = Path(tempfile.mkdtemp(dir=fixture, prefix=f"{prefix}-"))
    scans = {}
    trial = dict(baseline=BASELINE, variant=variant, manifest_sha256=hashlib.sha256(data).hexdigest(),
                 platform=platform.platform(), selection=selection,
                 tolerances=tolerances(events["rate_hz"]), scans=scans)
    # Import the exact tree from local Git, including decoding and support logic.
    # Only dependencies and distribution metadata come from the active venv.
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        archive = Path(scratch) / "toolkit.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", archive,
                        f"{BASELINE}:toolkit/src"], cwd=ROOT, check=True)
        for member in MEMBERS:
            path = directory / f"{member}.json"
            result = subprocess.check_output(
                [sys.executable, "-IB", __file__, "_scan", archive, fixture / f"{member}.wav", path],
                input=json.dumps([selection, variant]), text=True,
            )
            scans[member] = dict(json.loads(result), detail_sha256=digest(path))
    with (directory / "trial.json").open("x") as stream:
        json.dump(trial, stream, indent=2, allow_nan=False)
    load_pair(directory, allow_variant=True)
    return directory


if __name__ == "__main__":
    if sys.argv[1:2] == ["_scan"]:
        scan(*sys.argv[2:])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("fixture", type=Path)
        parser.add_argument("--variant", choices=VARIANTS, default="baseline")
        parser.add_argument("--start-frame", type=int, default=0)
        parser.add_argument("--stop-frame", type=int)
        parser.add_argument("--channels", type=int, nargs="+")
        print(measure(**vars(parser.parse_args())))
