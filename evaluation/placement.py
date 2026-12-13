"""Coordinator only. Render and check a balanced single-clip listening study."""

import argparse
from contextlib import ExitStack
from itertools import product
import json
import random
import secrets
import shutil
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np
import soundfile as sf

from audio_investigation import map_position, render_group
from audio_investigation.budget import Size
from audio_investigation.recovery import Run


RATE = 48000
CENTER = 93600  # 1.95 s into each 3.6 s source


def blocks(seed):
    """Rotate each background through all eight conditions in separate contexts."""
    rng = random.Random(seed)
    # Whole cycles at all cut points. Keep amplitude and phase fixed across crops.
    frequencies = rng.sample(range(490, 701, 5), 16)
    conditions = list(product((750, 1950), (450, 1650), ("gap", "clean")))
    rng.shuffle(conditions)
    for offset in rng.sample(range(8), 8):
        trials = [(hz, *conditions[(i + offset) % 8]) for i, hz in enumerate(frequencies[:8])]
        trials.append((frequencies[8 + offset], 750, 1650, "positive"))
        rng.shuffle(trials)
        yield {
            uuid4().hex: dict(hz=hz, center_ms=center, tail_ms=tail, label=label)
            for hz, center, tail, label in trials
        }


def source_view(run, item, trial):
    wave = 0.23 * np.sin((2 * np.pi * trial["hz"] / RATE) * np.arange(172800))
    if trial["label"] != "clean":
        half = 9600 if trial["label"] == "positive" else 2400
        # Nominal gap includes two 2 ms ramps, as in the historical probe.
        ramp = np.sin(np.linspace(0, np.pi / 2, 96)) ** 2
        gap = wave[CENTER - half:CENTER + half]
        gap[:96] *= ramp[::-1]
        gap[96:-96] = 0
        gap[-96:] *= ramp
    path = run.directory / f"{item}-source.wav"
    sf.write(path, wave, RATE, subtype="PCM_16")
    path.chmod(0o600)
    return run.source(path).select(
        CENTER - trial["center_ms"] * 48, CENTER + trial["tail_ms"] * 48
    )


def verify(copy, trial, rate):
    """Inspect encoded samples independently of the render's time map."""
    size = Size.from_render(copy)
    samples, actual_rate = sf.read(copy["output"]["path"], dtype="int16")
    center = trial["center_ms"] * rate // 1000
    tail = trial["tail_ms"] * rate // 1000
    if actual_rate != rate or samples.shape != (center + tail,):
        raise ValueError("Unexpected clip length, rate or channel count")
    mapped = map_position(copy, center)
    if mapped["source_frame"] != CENTER or mapped["filter_edge"]:
        raise ValueError("Incorrect source location or insufficient filter support")
    # Check the interior and both flanks well clear of the ramps and filter.
    margin = rate // 100
    width = rate // (5 if trial["label"] == "positive" else 20)
    for start in (center - width - 2 * margin, center + width + margin):
        if np.max(np.abs(samples[start:start + margin])) < 7000:
            raise ValueError("Missing active flank")
    interior = samples[center - width + margin:center + width - margin]
    if trial["label"] == "clean":
        if np.min(np.max(np.abs(interior.reshape(-1, margin)), axis=1)) < 7000:
            raise ValueError("Unexpected interruption in a clean control")
    elif np.any(interior):
        raise ValueError("Gap lost during preparation")
    return size.estimated_bytes


def prepare(seed, rate, *, root=None):
    counts = {"study": 0, "positive": 0}
    handles = []
    with ExitStack() as rollback:
        for trials in blocks(seed):
            with Run.create("Was there an interruption?", root=root,
                            protected=dict(seed=seed, key=trials)) as run:
                rollback.callback(shutil.rmtree, run.directory)
                items = [(source_view(run, item, trial), run.directory / f"{item}.wav")
                         for item, trial in trials.items()]
                copies = render_group(items, rate_hz=rate)
                for (item, trial), copy in zip(trials.items(), copies, strict=True):
                    group = "positive" if trial["label"] == "positive" else "study"
                    counts[group] += verify(copy, trial, rate)
                    run.add(copy, item_id=item, condition="concealed")
                handles.append(run.handle)
        rollback.pop_all()
    return dict(estimated_bytes=counts, handles=handles)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "prepare"))
    parser.add_argument("--rate", type=int, choices=(16000, 24000), default=24000)
    args = parser.parse_args()
    if args.action == "check":
        with TemporaryDirectory() as temporary:
            result = prepare(20261213, args.rate, root=temporary)
            result["checked_blocks"] = len(result.pop("handles"))
    else:
        result = prepare(secrets.token_hex(32), args.rate)
    print(json.dumps(result))
