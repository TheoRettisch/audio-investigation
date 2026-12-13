"""Prepare and verify one development pair from a private, pre-scan plan."""

import argparse
from contextlib import ExitStack
from importlib.metadata import version
import json
import math
from pathlib import Path
import platform
import shutil
import tempfile

import numpy as np
from scipy.io import wavfile
import soundfile as sf

from audio_investigation import open_audio

from .inventory import private_path, read_inventory
from .measure import MEMBERS, digest, tolerances
from .support import union


LABELS = {"negative", "intentional", "ambiguous", "known_defect", "unlabeled"}


def check_intervals(rows, frames, channels):
    """Validate half-open regions, counting a repeat's first witness as occupied."""
    ends = {}
    for row in sorted(rows, key=lambda r: r["start"]):
        i, a, b = row["channel"], row["start"], row["stop"]
        if (any(type(x) is not int for x in (i, a, b)) or not 0 <= i < channels
                or not 0 <= a < b <= frames):
            raise ValueError(f"Invalid source interval {row}")
        if row.get("family") == "repeat":
            a -= b - a
        if a < ends.get(i, 0):
            raise ValueError(f"Overlapping or incomplete source interval {row}")
        ends[i] = b


def reserve_passages(source, request, occupied):
    """Draw one uniform valid start per requested channel without using scan results."""
    width, seed = request["frames"], request["seed"]
    if type(width) is not int or width < 1 or type(seed) is not int or seed < 0:
        raise ValueError("Supply a positive passage length and a nonnegative passage seed")
    view = source.select(request.get("start", 0), request.get("stop"), request.get("channels"))
    rng = np.random.default_rng(seed)
    lo, hi = view.start_frame, view.stop_frame - width + 1
    passages = []
    for i in view.channels:
        # A window can overlap a mark even if it starts up to width - 1 frames earlier.
        blocked = union(
            (max(lo, r.get("previous_start", r["start"]) - width + 1), min(hi, r["stop"]))
            for r in occupied if r["channel"] == i
        )
        count = hi - lo - sum(b - a for a, b in blocked)
        if count <= 0:
            raise ValueError(f"No unmarked passage of {width} frames on channel {i}")
        start = lo + int(rng.integers(count))
        for a, b in blocked:
            if start < a:
                break
            start += b - a
        passages.append(dict(channel=i, start=start, stop=start + width))
    return dict(request=request, intervals=passages)


def key(source, plan):
    """Use only the original and the independent intervention and label records."""
    info = source.metadata
    rate, frames = info.rate_hz, info.frame_count
    channels, regions = plan["channels"], plan["control_regions"]
    if (not isinstance(channels, list) or len(channels) != info.channels
            or not all(isinstance(c, str) and c for c in channels)):
        raise ValueError("Supply a background description for each original channel")
    check_intervals(regions, frames, info.channels)
    defects = []
    for r in regions:
        if r["label"] not in LABELS:
            raise ValueError(f"Unknown control label {r['label']}")
        if r["label"] == "known_defect":
            if not isinstance(r.get("evidence"), str) or not r["evidence"].strip():
                raise ValueError("A known defect requires an independent evidence reference")
            defects.append(r)
    marks, seed = plan["marks"], plan["seed"]
    if type(seed) is not int or seed < 0 or not marks:
        raise ValueError("Supply a nonnegative seed and at least one mark")
    check_intervals([*marks, *defects], frames, info.channels)
    keyed = []
    for index, mark in enumerate(marks):
        i, a, b = mark["channel"], mark["start"], mark["stop"]
        family = mark["family"]
        params = {}
        if family in ("impulse", "step"):
            if family == "impulse" and b != a + 1:
                raise ValueError("Use one frame per impulse")
            params["change_fs"] = mark["change_fs"]
        elif family == "repeat":
            params["previous_start"] = a - (b - a)
        elif family == "attenuation" and mark["reduction_db"] > 0:
            params["reduction_db"] = mark["reduction_db"]
        elif family == "burst" and mark["uniform_bound_fs"] > 0:
            params.update(uniform_bound_fs=mark["uniform_bound_fs"], noise_seed=[seed, index])
        elif (family == "ringing" and 0 < mark["frequency_hz"] < rate / 2
              and mark["decay_ms"] > 0):
            params.update(frequency_hz=mark["frequency_hz"], decay_ms=mark["decay_ms"],
                          peak_fs=mark["peak_fs"])
        elif family not in ("gap", "zero_run"):
            raise ValueError(f"Unknown family or invalid intervention {mark}")
        if any(type(x) not in (int, float) or not math.isfinite(x)
               for name, x in params.items() if name != "noise_seed"):
            raise ValueError("Mark strengths and timing parameters must be finite numbers")
        amplitude = params.get("change_fs", params.get("peak_fs"))
        start = max(0, a - max(1, round(rate * 0.02)))
        rms = None
        if start < a:
            reference = source.select(start, a, [i]).samples
            rms = float(np.sqrt(np.mean(reference**2)))
        keyed.append(dict(channel=i, start=a, stop=b, anchor=a, family=family,
                          polarity=None if amplitude is None else int(np.sign(amplitude)),
                          reference_frames=[start, a], preceding_20ms_rms_fs=rms, **params))
    events = dict(rate_hz=rate, frames=frames, channels=channels, control_regions=regions, marks=keyed)
    if "passages" in plan:
        events["unmarked"] = reserve_passages(source, plan["passages"], [*keyed, *defects])
    return events


def replacement(original, mark, rate, scale):
    """Compute just the keyed interval at the original stored precision."""
    i, a, b = mark["channel"], mark["start"], mark["stop"]
    family = mark["family"]
    if family == "repeat":
        return original[mark["previous_start"]:a, i]
    samples = original[a:b, i].astype(np.float64) / scale
    if family in ("impulse", "step"):
        samples += mark["change_fs"]
    elif family in ("gap", "zero_run"):
        samples.fill(0)
    elif family == "attenuation":
        samples *= 10 ** (-mark["reduction_db"] / 20)
    elif family == "burst":
        bound = mark["uniform_bound_fs"]
        samples += np.random.default_rng(mark["noise_seed"]).uniform(-bound, bound, b - a)
    elif family == "ringing":
        t = np.arange(b - a) / rate
        samples += (mark["peak_fs"] * np.cos(2 * np.pi * mark["frequency_hz"] * t)
                    * np.exp(-1000 * t / mark["decay_ms"]))
    else:
        raise ValueError(f"Unsupported mark {family}")
    if scale != 1:
        samples = np.rint(samples * scale)
        if np.any((samples < -scale) | (samples >= scale)):
            raise ValueError(f"Intervention would clip PCM at {a} on channel {i}")
    words = samples.astype(original.dtype)
    if not np.isfinite(words).all() or (family == "attenuation" and not words.any()):
        raise ValueError(f"Invalid encoded {family} at {a} on channel {i}")
    return words


def write_copy(path, words, info):
    if info.encoding.startswith("s"):
        # SoundFile takes left-aligned int32, including for packed 24-bit PCM.
        bits = info.precision_bits
        sf.write(path, words << (32 - bits), info.rate_hz, subtype=f"PCM_{bits}")
    else:
        wavfile.write(path, info.rate_hz, words)


def bits(words):
    # Distinguish even the sign of a floating zero, as the repeat detector does.
    return words.view(f"u{words.itemsize}")


def verify(directory, source, events):
    """Check decoded copies independently of the arrays passed to the writer."""
    view = source.select()
    original, info = view.native, source.metadata
    scale = view.summary()["units"]["full_scale_reference"]
    hashes = {}
    for member in MEMBERS:
        path = directory / f"{member}.wav"
        with open_audio(path) as copy:
            grid = copy.metadata
            # FLAC identifies signed PCM by width, WAV also declares byte order.
            if (grid.rate_hz != info.rate_hz or grid.frame_count != info.frame_count
                    or grid.channels != info.channels or grid.format != "wav"
                    or grid.encoding.removesuffix("le") != info.encoding.removesuffix("le")):
                raise ValueError(f"Changed frame grid or encoding in {member}")
            decoded = copy.select().native
            hashes[path.name] = grid.sha256
        if member == "marked":
            for mark in events["marks"]:
                i, a, b = mark["channel"], mark["start"], mark["stop"]
                expected = replacement(original, mark, info.rate_hz, scale)
                if np.array_equal(expected, original[a:b, i]):
                    raise ValueError(f"No decoded change at {a} on channel {i}")
                if not np.array_equal(bits(decoded[a:b, i]), bits(expected)):
                    raise ValueError(f"Wrong decoded {mark['family']} at {a} on channel {i}")
                # Restore only this verified interval. The whole-array check below
                # also protects every first repeat witness and simultaneous channel.
                decoded[a:b, i] = original[a:b, i]
        mismatch = bits(decoded) != bits(original)
        if mismatch.any():
            frame, channel = np.unravel_index(mismatch.argmax(), mismatch.shape)
            raise ValueError(f"Unexpected {member} change at {frame} on channel {channel}")
    return hashes


def make_copies(directory, source, plan):
    events = key(source, plan)
    view = source.select()
    scale = view.summary()["units"]["full_scale_reference"]
    clean = view.native
    marked = clean.copy()
    for mark in events["marks"]:
        i, a, b = mark["channel"], mark["start"], mark["stop"]
        marked[a:b, i] = replacement(clean, mark, source.metadata.rate_hz, scale)
    write_copy(directory / "clean.wav", clean, source.metadata)
    write_copy(directory / "marked.wav", marked, source.metadata)
    return events


def prepare(inventory, member, original, plan):
    inventory = private_path(inventory)
    entries, inventory_hash = read_inventory(inventory)
    entry = entries[member]
    if entry["split"] != "development":
        raise ValueError("Leave the holdout closed")
    path = private_path(original)
    if digest(path) != entry["sha256"]:
        raise ValueError("Wrong inventory source digest")
    with ExitStack() as cleanup:
        directory = Path(tempfile.mkdtemp(dir=inventory.parent, prefix="pair-"))
        cleanup.callback(shutil.rmtree, directory)
        with open_audio(path) as source:
            info = source.select().summary()["source"]
            if info["sha256"] != entry["sha256"] or info["lossy"]:
                raise ValueError("Expected the inventoried lossless original")
            events = make_copies(directory, source, plan)
            hashes = verify(directory, source, events)
        # A lossless re-encode may reproduce a reserved file byte for byte
        # even when the supplied original has a different container digest.
        if any(row["split"] == "holdout" and row["sha256"] in hashes.values()
               for row in entries.values()):
            raise ValueError("A prepared copy matches a holdout digest")
        manifest = dict(
            recording=entry["recording"], session=entry["session"], split=entry["split"],
            inventory_sha256=inventory_hash, member=member, source=info,
            seed=plan["seed"], events=events, tolerances=tolerances(info["rate_hz"]), sha256=hashes,
            environment=dict(python=platform.python_version(), numpy=np.__version__,
                             scipy=version("scipy"), soundfile=sf.__version__,
                             libsndfile=sf.__libsndfile_version__),
        )
        with (directory / "manifest.json").open("x") as stream:
            json.dump(manifest, stream, indent=2, allow_nan=False)
        cleanup.pop_all()
    return directory


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("member")
    parser.add_argument("original", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(prepare(args.inventory, args.member, args.original,
                  json.loads(private_path(args.plan).read_bytes())))
