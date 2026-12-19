"""Bounded control streams, in binary64 linear FS on the requested frame grid."""

from contextlib import contextmanager
import math
import os

import numpy as np

from ._formats import AudioError
from ._input import open_audio
from ._record_json import bound, encode, require
from ._selection import block_frames, source_identity


NOISE_METHOD = "NumPy PCG64 per event seed, one binary64 uniform u per frame, bound_fs * (2u - 1)"


def _oscillator(event, rate, start, stop):
    i = np.arange(start, stop, dtype=np.float64)
    t = i / rate
    length = event["stop"] - event["start"]
    if event["kind"] == "sweep":
        first, last = event["start_hz"], event["stop_hz"]
        duration = length / rate
        if event["law"] == "linear":
            turns = first * t + (last - first) * t * t / (2 * duration)
        else:
            # Subtract logs when the frequency ratio would overflow or underflow.
            ratio = last / first
            log_ratio = math.log(ratio) if 0 < ratio < math.inf else math.log(last) - math.log(first)
            k = log_ratio / duration
            turns = first * np.expm1(k * t) / k if k else first * t
    else:
        turns = event["hz"] * t
    turns += math.remainder(event["phase_turns"], 1)
    values = event["amplitude_fs"] * np.sin(math.tau * turns)
    # Do not let roundoff in sin(pi) turn a one-frame zero crossing into a signal.
    values[turns * 2 == np.rint(turns * 2)] = 0
    if ramp := event.get("ramp_frames"):
        distance = np.minimum(np.minimum(i, length - 1 - i), ramp)
        values *= np.sin(np.pi * distance / (2 * ramp)) ** 2
    return values


def synthetic_blocks(control):
    """Keep only active streams, drawing each event once in local index order."""
    frames, count = control["frames"], control["channels"]
    size = block_frames(count)
    events = iter(sorted(control["events"], key=lambda e: e["start"]))
    pending = next(events, None)
    active, noise, nonzero = [], {}, set()
    for start in range(0, frames, size):
        stop = min(start + size, frames)
        block = np.zeros((stop - start, count), dtype=np.float64)
        while pending and pending["start"] < stop:
            active.append(pending)
            if pending["kind"] == "noise":
                noise[pending["id"]] = np.random.Generator(np.random.PCG64(pending["seed"]))
            pending = next(events, None)
        for event in active:
            key, a, b = event["id"], event["start"], event["stop"]
            left, right = max(start, a), min(stop, b)
            view = block[left-start:right-start, event["channel"]]
            if event["kind"] in ("impulse", "marker"):
                view[:] = event["value_fs"]
            elif event["kind"] == "noise":
                view[:] = event["bound_fs"] * (2 * noise[key].random(len(view)) - 1)
            else:
                with np.errstate(all="ignore"):
                    view[:] = _oscillator(event, control["rate_hz"], left-a, right-a)
            require(np.isfinite(view).all(), f"Non-finite samples in event {key}")
            if np.any(view):
                nonzero.add(key)
            if b <= stop:
                require(key in nonzero, f"Event {key} rendered entirely silent")
                noise.pop(key, None)
        active = [event for event in active if event["stop"] > stop]
        yield block


@contextmanager
def control_stream(control, source, raw):
    """Yield a repeatable stream factory, keeping the original open through verification."""
    if control["kind"] == "synthetic":
        require(source is None and raw is None, "A synthetic control takes no source or raw fields")
        yield lambda: synthetic_blocks(control)
        return
    bound(source is not None, "Supply the recording source explicitly")
    try:
        source = os.fsdecode(source)
    except TypeError as exc:
        raise AudioError("invalid_selection", "Supply a recording path") from exc
    bound(source and "\0" not in source, "Invalid source path")
    expected = control["input"]
    crop = expected["selection"]
    with open_audio(source, raw=raw) as recording:
        selected = recording.select(crop["start_frame"], crop["stop_frame"], crop["channels"])
        actual = selected.summary()
        actual["source"] = source_identity(actual["source"])
        bound(encode(actual) == encode({**expected, "source": source_identity(expected["source"])}),
              "Recording identity, interpretation or selection differs from the recipe")
        yield lambda: (samples for _, samples in selected._blocks())
