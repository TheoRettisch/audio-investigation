"""Deterministic IEEE float WAV export and decoded sample verification."""

from contextlib import contextmanager, ExitStack
import struct

import numpy as np

from ._formats import AudioError
from ._input import open_audio
from ._levels import Power
from ._record_json import require


# WAVEFORMATEX, IEEE float, zero extension, fact frame count, no timestamp.
_HEADER = struct.Struct("<4sI4s4sIHHIIHHH4sII4sI")


def wav_size(rate, channels, frames):
    stride = channels * 8
    size = _HEADER.size + stride * frames
    require(stride < 2**16 and rate * stride < 2**32 and size - 8 < 2**32,
            f"Unrepresentable RIFF extent, frame stride or byte rate for {frames} frames")
    return size


def _verified(ok, message):
    if not ok:
        raise AudioError("analysis_failed", message)


def _write(path, rate, count, frames, blocks):
    size = wav_size(rate, count, frames)
    stride = count * 8
    header = _HEADER.pack(b"RIFF", size-8, b"WAVE", b"fmt ", 18, 3, count,
                          rate, rate*stride, stride, 64, 0, b"fact", 4, frames,
                          b"data", frames*stride)
    with path.open("xb") as out:
        out.write(header)
        for block in blocks:
            _verified(block.shape[1] == count and np.isfinite(block).all(),
                      f"Invalid generated samples in {path.name}")
            out.write(block.astype("<f8", copy=False).tobytes())
        _verified(out.tell() == size, f"Wrong generated extent for {path.name}")


def _verify(source, path, rate, count, frames, blocks, control, edit):
    info = source.metadata
    _verified((info.format, info.encoding, info.rate_hz, info.channels, info.frame_count) ==
              ("wav", "f64le", rate, count, frames), f"Wrong WAV grid or encoding in {path.name}")
    size = path.stat().st_size
    _verified(size == wav_size(rate, count, frames), f"Wrong file size for {path.name}")
    power = Power(count)
    above = np.zeros(count, dtype=np.int64)
    changes = np.zeros(count, dtype=np.int64)
    fixed = edit and "channels" in edit
    start = 0
    for expected in blocks:
        stop = start + len(expected)
        actual = source.select(start, stop).samples
        _verified(np.array_equal(actual.view(np.uint64), expected.view(np.uint64)),
                  f"Sample verification failed in {path.name} at [{start}, {stop})")
        if fixed:
            changes += np.count_nonzero(actual != control.select(start, stop).samples, axis=0)
        magnitude = np.abs(actual)
        power.update(actual, magnitude)
        above += np.count_nonzero(magnitude > 1, axis=0)
        start = stop
    _verified(start == frames, f"Incomplete verification of {path.name}")
    row = dict(sha256=info.sha256, size_bytes=size, encoding=info.encoding, rate_hz=rate,
               channels=list(range(count)), frame_count=frames, verified="bit-exact binary64",
               peak_fs=power.peak.tolist(), rms_fs=power.rms(frames).tolist(),
               above_unity_count=above.tolist())
    if fixed:
        for ch in edit["channels"]:
            require(changes[ch] > 0, f"Variant {edit['id']} ineffective on channel {ch}")
        row["changed_samples"] = changes.tolist()
    return row


@contextmanager
def staged_wav(path, rate, count, frames, stream, *, control=None, edit=None):
    """Keep the decoded, verified control open for every independent variant."""
    _write(path, rate, count, frames, stream())
    with ExitStack() as stack:
        try:
            source = stack.enter_context(open_audio(path))
        except AudioError as exc:
            if exc.code in ("invalid_data", "unsupported_format"):
                raise AudioError("analysis_failed", f"Cannot verify {path.name}: {exc}") from exc
            raise
        try:
            result = _verify(source, path, rate, count, frames, stream(), control, edit)
        except ArithmeticError as exc:
            raise AudioError("analysis_failed", f"Cannot measure {path.name}: {exc}") from exc
        yield source, result
