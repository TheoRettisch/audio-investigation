"""Reproducible, bounded mono acoustic recipes. Nothing here plays a signal."""

from fractions import Fraction
from itertools import combinations
import math

import numpy as np

from .._record_json import fields, fingerprint
from .._results import method_versions
from .._stimulus_signal import synthetic_blocks
from ._common import band, db, integer, number, require, sample_digest, snapshot
from .exchange import AcousticData

_TONES = ("stepped", "two_tone", "multitone", "level_sweep")
TRANSFER = ("log_sweep", "noise", "mls")
NONLINEAR = (*_TONES, "burst")
_MAX_FRAMES = 2**24


def _tone_bin(hz, rate, frames):
    cycles = Fraction(str(hz)) * frames / rate
    require(cycles.denominator == 1, f"{hz} Hz needs an integer number of cycles in {frames} frames")
    return int(cycles)


def _products(freqs, rate, n, order, usable):
    """Enumerate expected product locations before looking at measured levels."""
    bins = [_tone_bin(f, rate, n) for f in freqs]
    indices = [("DC", 0)]
    for i, k in enumerate(bins, 1):
        for h in range(2, order + 1):
            indices.append((f"{h}f{i}", h * k))
    for (i, a), (j, b) in combinations(enumerate(bins, 1), 2):
        indices.extend([(f"f{i}+f{j}", a+b), (f"|f{i}-f{j}|", abs(a-b))])
        if order >= 3:
            indices.extend([(f"|2f{i}-f{j}|", abs(2*a-b)), (f"|2f{j}-f{i}|", abs(2*b-a)),
                            (f"2f{i}+f{j}", 2*a+b), (f"2f{j}+f{i}", 2*b+a)])
    counts = {}
    for _, k in indices:
        folded = min(k % n, (-k) % n)
        counts[folded] = counts.get(folded, 0) + 1
    result = []
    for name, k in indices:
        hz = k * rate / n
        if k * 2 >= n:
            reason = "at or above Nyquist"
        elif not usable[0] <= hz <= usable[1]:
            reason = "outside declared usable band"
        elif k in bins or counts[k] > 1:
            reason = "overlap with excitation, another product or fold"
        else:
            reason = None
        result.append(dict(name=name, bin=k, hz=hz, supported=reason is None, reason=reason))
    return result


def _validate(recipe):
    r = snapshot(recipe)
    require(isinstance(r, dict), "Supply an acoustic recipe")
    family = r.get("family")
    require(family in (*TRANSFER, *NONLINEAR), "Unknown excitation family")
    required = "version family rate_hz "
    required += "order seed " if family == "mls" else "frames "
    required += "levels_fs " if family == "level_sweep" else "peak_fs "
    optional = "repeats pre_frames tail_frames"
    if family in NONLINEAR or family == "log_sweep":
        required += "frequencies_hz"
    elif family == "noise":
        required += "seed"
    if family in _TONES:
        optional += " harmonics usable_hz"
    if family == "burst":
        optional += " ramp_frames"
    fields(r, required, optional)
    integer(r["version"], "recipe version", 1, 1)
    rate = integer(r["rate_hz"], "rate_hz", 1, 10**7)
    repeats = integer(r.setdefault("repeats", 1), "repeats", 1, 256)
    pre = integer(r.setdefault("pre_frames", 0), "pre-roll", 0, _MAX_FRAMES)
    tail = integer(r.setdefault("tail_frames", 0), "tail", 0, _MAX_FRAMES)
    if family == "mls":
        frames = 2 ** integer(r["order"], "MLS order", 3, 22) - 1
        integer(r["seed"], "nonzero initial MLS register", 1, frames)
    else:
        frames = integer(r["frames"], "frames", 4, _MAX_FRAMES)
    if family == "noise":
        integer(r["seed"], "seed")
    if family == "burst":
        integer(r.setdefault("ramp_frames", 0), "ramp_frames", 0, (frames - 1) // 2)
    if family in _TONES:
        integer(r.setdefault("harmonics", 3), "harmonics", 2, 8)
        band(r.setdefault("usable_hz", [0, rate / 2]), rate)
    if family == "level_sweep":
        levels = r["levels_fs"]
        require(isinstance(levels, list) and 2 <= len(levels) <= 128, "Supply at least two levels")
    else:
        levels = [r["peak_fs"]]
    prev = 0
    for level in levels:
        number(level, "peak_fs", 1e-100, 1)
        require(level > prev, "Use strictly increasing levels")
        prev = level
    freqs = r.get("frequencies_hz", [])
    limits = {"stepped": (2, 128), "two_tone": (2, 2), "multitone": (2, 16),
              "burst": (1, 1), "level_sweep": (1, 1), "log_sweep": (2, 2)}
    lo, hi = limits.get(family, (0, 0))
    require(isinstance(freqs, list) and lo <= len(freqs) <= hi, f"Wrong frequency count for {family}")
    for f in freqs:
        require(0 < number(f, "frequency") < rate / 2, "Frequencies must be between DC and Nyquist")
    require(len(set(freqs)) == len(freqs), "Use distinct frequencies")
    groups = [[f] for f in freqs] if family == "stepped" else [freqs]
    runs = repeats * len(levels) * len(groups)
    total = runs * (pre + frames + tail)
    require(frames + tail <= 2**22, "Reduce the per-step window including tail")
    require(total <= _MAX_FRAMES and runs <= 1024, "Reduce acoustic frames or steps")
    if family in _TONES:
        k = len(groups[0])
        require(runs * (1 + k * (r["harmonics"] - 1) + 3 * k * (k-1)) <= 16384,
                "Reduce product combinations or repeats")
    return r, groups, levels, frames, total


def _signal(r, n, freqs, peak, repeat):
    family = r["family"]
    if family == "mls":
        from scipy.signal import max_len_seq

        state = [(r["seed"] >> i) & 1 for i in range(r["order"])]
        bits, _ = max_len_seq(r["order"], state=state)
        return peak * (2 * bits.astype(float) - 1)
    if family in _TONES:
        x = np.zeros(n)
        phase = np.arange(n) * (math.tau / n)
        for hz in freqs:
            x += np.sin(phase * _tone_bin(hz, r["rate_hz"], n))
        return x * (peak / len(freqs))

    event = dict(id="acoustic", start=0, stop=n, channel=0)
    if family == "noise":
        event.update(kind="noise", bound_fs=peak, seed=r["seed"] + repeat)
    elif family == "log_sweep":
        event.update(kind="sweep", law="logarithmic", amplitude_fs=peak, phase_turns=0,
                     start_hz=freqs[0], stop_hz=freqs[1])
    else:
        event.update(kind="burst", amplitude_fs=peak, phase_turns=0, hz=freqs[0],
                     ramp_frames=r["ramp_frames"])
    control = dict(rate_hz=r["rate_hz"], frames=n, channels=1, events=[event])
    return np.concatenate(list(synthetic_blocks(control)))[:, 0]


def generate(recipe: dict) -> AcousticData:
    """Return a mono control with its effective recipe, step windows and product support."""
    r, groups, levels, n, size = _validate(recipe)
    data = np.zeros(size)
    windows = []
    start = r["pre_frames"]
    for repeat in range(r["repeats"]):
        for freqs in groups:
            products = _products(freqs, r["rate_hz"], n, r["harmonics"], r["usable_hz"]) \
                if r["family"] in _TONES else []
            for level in levels:
                stop = start + n
                x = _signal(r, n, freqs, level, repeat)
                peak = float(np.max(np.abs(x)))
                require(0 < peak <= 1, "Silent or overloaded excitation")
                rms = float(np.sqrt(np.mean(x ** 2)))
                row = dict(repeat=repeat, start_frame=start, stop_frame=stop,
                           tail_stop_frame=stop + r["tail_frames"], frequencies_hz=freqs,
                           set_peak_fs=level, peak_fs=peak, rms_fs=rms, crest_db=db(peak / rms),
                           samples_sha256=sample_digest(x), products=products)
                if r["family"] == "noise":
                    row["seed"] = r["seed"] + repeat
                windows.append(row)
                data[start:stop] = x
                start = row["tail_stop_frame"] + r["pre_frames"]
    meta = dict(rate_hz=r["rate_hz"], history=[], excitation=dict(recipe=r, recipe_id=fingerprint(r),
                windows=windows, generator=method_versions(1), samples_sha256=sample_digest(data)))
    source = dict(op="generate", frames=[0, size], channel=0, recipe_id=fingerprint(r))
    return AcousticData("recording", ["sample_fs"], data[:, None], metadata=meta, source=source)


def replay(control: AcousticData):
    """Require the full recipe binding, even on a previously exported WAV."""
    require(isinstance(control, AcousticData) and control.kind == "recording", "Supply the generated control")
    meta = control.metadata.get("excitation")
    require(isinstance(meta, dict) and "recipe" in meta, "Missing acoustic recipe")
    expected = generate(meta["recipe"])
    require(control.rate_hz == expected.rate_hz and meta == expected.metadata["excitation"] and
            np.array_equal(control.samples, expected.samples), "Excitation no longer matches recipe and grid")
    return meta
