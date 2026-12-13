"""Prepare and verify listening copies without changing the source selection."""

from contextlib import ExitStack
import hashlib
import logging
import math
import os
import tempfile
import wave

import numpy as np

from ._formats import AudioError
from ._mapping import time_map
from ._processing import _finite, process


# Rounding 0.99 FS to the nearest word would slightly exceed the ceiling.
_PEAK_WORD = math.floor(0.99 * 32768)


def _remove_staged(staged, path):
    # Publication (or its rollback) has already decided the group's outcome.
    try:
        os.unlink(staged)
    except FileNotFoundError:
        pass
    except OSError as exc:
        logging.getLogger(__name__).warning(
            "Could not remove temporary WAV link %r for %r: %s", staged, path, exc
        )


def _stage(stack, path, rate, words):
    # Stage on the destination filesystem for atomic, no-replace publication.
    # Close each file before preparing the next member of a comparison.
    frames, channels = words.shape
    pcm = memoryview(words).cast("B")
    with tempfile.NamedTemporaryFile(dir=os.path.dirname(path) or ".", delete=False) as staged:
        stack.callback(_remove_staged, staged.name, path)
        with wave.open(staged, "wb") as writer:
            writer.setparams((channels, 2, rate, frames, "NONE", ""))
            writer.writeframes(pcm)
        size = staged.tell()
        staged.seek(0)
        with wave.open(staged, "rb") as reader:
            if (
                reader.getparams()[:4] != (channels, 2, rate, frames)
                or reader.readframes(frames) != pcm
            ):
                raise AudioError("io_error", f"Failed PCM verification for {path}")
        staged.seek(0)
        digest = hashlib.file_digest(staged, "sha256").hexdigest()
    info = {
        "path": path, "format": "wav", "encoding": "s16le", "rate_hz": rate,
        "channels": channels, "frame_count": frames, "file_bytes": size, "sha256": digest,
    }
    return staged.name, info


def _rollback(staged, path):
    try:
        if os.path.samestat(os.stat(staged), os.lstat(path)):
            os.unlink(path)
    except FileNotFoundError:
        pass


def _publish(files):
    with ExitStack() as rollback:
        for staged, path in files:
            try:
                os.link(staged, path)
            except FileExistsError as exc:
                raise AudioError(
                    "invalid_render", f"Choose a new output path. Already exists: {path}"
                ) from exc
            rollback.callback(_rollback, staged, path)
        rollback.pop_all()


def _peak(samples):
    peak = float(np.max(np.abs(samples)))
    if not math.isfinite(peak):
        raise AudioError("invalid_render", "Non-finite samples after listening transforms")
    return peak


def _encode(samples, operations, requested, worst):
    peak = _peak(samples)
    if worst is None:
        worst = peak
    applied = min(requested, (_PEAK_WORD / 32768) / worst) if worst else requested
    rounded = np.rint(samples * applied * 32768)
    if not np.all(np.abs(rounded) <= _PEAK_WORD):
        raise AudioError("invalid_render", "Processed samples exceed PCM16 headroom")
    operations.extend([
        {
            "op": "gain", "requested_linear": requested, "applied_linear": applied,
            "protective_factor": applied / requested, "processed_peak_fs": peak,
            "group_peak_fs": worst, "encoded_peak_fs": _peak(rounded) / 32768,
        },
        {"op": "encode", "encoding": "s16le", "rounding": "nearest_even"},
    ])
    # Reordered channels can be column-contiguous. WAV stores interleaved frames.
    return rounded.astype("<i2", order="C")


def render(selection, output, **options):
    """Write one new PCM16 WAV. See render_group for shared processing options."""
    return render_group([(selection, output)], **options)[0]


def render_group(
    items, *, mix="mono", rate_hz=None, speed=1, cue_hz=None, band_hz=None, shift_hz=0,
    leading_frames=0, trailing_frames=0, gain=1,
):
    """Render (open selection, new path) pairs at one safe gain, returning results in order."""
    requested = _finite(gain, "Linear gain")
    if requested <= 0:
        raise AudioError("invalid_render", "Linear gain must be positive")
    items = list(items)
    if not items:
        raise AudioError("invalid_render", "Supply at least one selection and output path")

    def prepare(selection):
        return process(
            selection, mix=mix, rate=rate_hz, speed=speed, cue_hz=cue_hz,
            band_hz=band_hz, shift_hz=shift_hz, leading=leading_frames, trailing=trailing_frames,
        )

    # Only groups need a separate peak pass. Keep one excerpt in memory at a time.
    worst = None
    if len(items) > 1:
        worst = max(_peak(prepare(selection)[0]) for selection, _ in items)

    results = []
    files = []
    try:
        with ExitStack() as stack:
            for selection, output in items:
                try:
                    path = os.fsdecode(output)
                except TypeError as exc:
                    raise AudioError("invalid_render", "Supply a new output file path") from exc
                if not path or "\0" in path:
                    raise AudioError("invalid_render", "Supply a valid output file path")
                samples, operations, rate = prepare(selection)
                words = _encode(samples, operations, requested, worst)
                staged, info = _stage(stack, path, rate, words)
                files.append((staged, path))
                results.append({
                    "input": selection.summary(), "operations": operations, "output": info,
                    "mapping": time_map(selection, operations),
                })
                del samples, words
            _publish(files)
    except (OSError, wave.Error, EOFError) as exc:
        raise AudioError("io_error", f"Cannot write listening copy: {exc}") from exc
    return results
