"""Prepare and verify listening copies without changing the source selection."""

from contextlib import ExitStack, contextmanager
import hashlib
import json
import logging
import math
import os
import tempfile
import wave

import numpy as np

from ._formats import AudioError
from ._mapping import time_map
from ._processing import _finite, process
from ._results import Investigation, memory_guard, strict_json
from ._selection import source_identity


# Rounding 0.99 FS to the nearest word would slightly exceed the ceiling.
_PEAK_WORD = math.floor(0.99 * 32768)


def _destinations(outputs):
    """Preflight all names before reading samples. Publication still uses no-replace links."""
    paths = []
    seen = set()
    for output in outputs:
        try:
            path = os.fsdecode(output)
        except TypeError as exc:
            raise AudioError("invalid_render", "Supply a new output file path") from exc
        if not path or "\0" in path:
            raise AudioError("invalid_render", "Supply a valid output file path")
        # Preserve '..' across symlinks, even if the working directory changes.
        target = path if os.path.isabs(path) else os.path.join(os.getcwd(), path)
        if os.path.lexists(target):
            raise AudioError("invalid_render", f"Choose a new output path. Already exists: {path}")
        resolved = os.path.realpath(target)
        if resolved in seen:
            raise AudioError("invalid_render", f"Repeated listening destination: {path}")
        seen.add(resolved)
        paths.append((path, target))
    return paths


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
    except OSError as exc:
        raise AudioError("io_error", f"Cannot roll back listening copy {path}: {exc}") from exc


@contextmanager
def publishing(files):
    """Keep identity-checked rollback available through a private checkpoint write."""
    with ExitStack() as rollback:
        for staged, path in files:
            try:
                os.link(staged, path)
            except FileExistsError as exc:
                raise AudioError(
                    "invalid_render", f"Choose a new output path. Already exists: {path}"
                ) from exc
            except OSError as exc:
                raise AudioError("io_error", f"Cannot publish listening copy {path}: {exc}") from exc
            rollback.callback(_rollback, staged, path)
        yield
        rollback.pop_all()


def _publish(files):
    with publishing(files):
        pass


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
    """Publish one PCM16 WAV and return its summary while the source is open.

    See render_group for options and render_output to wait for source closure.
    """
    return render_group([(selection, output)], **options)[0]


def render_group(
    items, *, mix="mono", rate_hz=None, speed=1, cue_hz=None, band_hz=None, shift_hz=0,
    leading_frames=0, trailing_frames=0, gain=1,
):
    """Publish (open selection, new path) pairs at one safe gain and return summaries in order.

    Recheck all open sources after encoding and before publication. A later
    open_audio exit error leaves published WAVs in place. Use render_output
    to defer publication through those final checks.
    """
    with staged_group(
        items, gain=gain, mix=mix, rate_hz=rate_hz, speed=speed, cue_hz=cue_hz,
        band_hz=band_hz, shift_hz=shift_hz, leading_frames=leading_frames,
        trailing_frames=trailing_frames,
    ) as results:
        return results


def render_output():
    """Publish one staged group only on successful exit.

    Enter before opening the sources and catch errors outside this context.
    A propagated exception, including a final source check failure, discards
    the staged WAVs.

        with render_output() as output:
            with open_audio("source.wav") as source:
                copy, = output.stage([(source.select(), "copy.wav")])
    """
    return _RenderOutput()


class _RenderOutput:
    def __init__(self):
        self._stack = ExitStack()
        self._state = "new"

    def __enter__(self):
        if self._state != "new":
            raise AudioError("invalid_render", "Enter each render_output context only once")
        self._state = "open"
        return self

    def stage(self, items, **options):
        """Return provisional summaries in request order, with render_group options and defaults.

        Supply a nonempty iterable of (open selection, new path) pairs once.
        Reuse or staging outside the context raises invalid_render.
        """
        if self._state != "open":
            raise AudioError("invalid_render", "Stage one group per open render_output context")
        self._state = "used"
        return self._stack.enter_context(staged_group(items, **options))

    def __exit__(self, *exc):
        self._state = "closed"
        return self._stack.__exit__(*exc)


@contextmanager
def staged_group(items, *, gain=1, **options):
    """Keep the group private until the caller finishes validating its inputs and result."""
    items = list(items)
    if not items:
        raise AudioError("invalid_render", "Supply at least one selection and output path")
    with ExitStack() as stack:
        paths = _destinations(output for _, output in items)
        selections = [selection for selection, _ in items]
        results, files = _stage_group(
            stack, selections, paths, requested=requested_gain(gain), **options,
        )
        # An earlier input can change while a later copy is being encoded.
        sources = {id(s._source): s._source for s in selections}
        for source in sources.values():
            source._check_open()
        yield results
        _publish(files)


def requested_gain(gain):
    requested = _finite(gain, "Linear gain")
    if requested <= 0:
        raise AudioError("invalid_render", "Linear gain must be positive")
    return requested


def render_digest(result):
    """Bind the render at creation, independently of paths and later request metadata."""
    view = result["input"]
    output = {key: value for key, value in result["output"].items() if key != "path"}
    binding = [
        dict(view, source=source_identity(view["source"])),
        result["operations"], result["mapping"], output,
    ]
    data = json.dumps(binding, sort_keys=True, allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def _stage_group(
    stack, selections, paths, *, requested, rate_hz=None, cue_hz=None, mix="mono", speed=1,
    band_hz=None, shift_hz=0, leading_frames=0, trailing_frames=0,
):
    """Measure a common peak, verify each encoding and defer all publication."""
    def prepare(selection, path):
        try:
            return process(
                selection, mix=mix, rate=rate_hz, speed=speed, cue_hz=cue_hz,
                band_hz=band_hz, shift_hz=shift_hz, leading=leading_frames, trailing=trailing_frames,
            )
        except AudioError as exc:
            raise AudioError(exc.code, f"{path}: {exc.message}") from exc

    # Only groups need a separate peak pass. Keep one excerpt in memory at a time.
    worst = None
    if len(selections) > 1:
        worst = max(_peak(prepare(s, path)[0]) for s, (path, _) in zip(selections, paths, strict=True))

    results = []
    files = []
    for selection, (path, target) in zip(selections, paths, strict=True):
        samples, operations, rate = prepare(selection, path)
        words = _encode(samples, operations, requested, worst)
        try:
            staged, info = _stage(stack, target, rate, words)
        except (OSError, wave.Error, EOFError) as exc:
            raise AudioError("io_error", f"Cannot write listening copy {path}: {exc}") from exc
        info["path"] = path
        files.append((staged, target))
        result = {
            "input": selection.summary(), "operations": operations, "output": info,
            "mapping": time_map(selection, operations),
        }
        result["render_sha256"] = render_digest(result)
        results.append(result)
        del samples, words
    return results, files


class PairedOutput:
    """Keep both WAVs private until their maps and summary have been verified."""

    def __init__(self, stack, paths):
        self._stack = stack
        self._paths = paths
        self._files = None
        self._complete = False

    def require_empty(self):
        if self._stack is None or self._files is not None:
            raise AudioError("invalid_render", "Use one open paired_output per comparison")

    def stage(self, solos, settings):
        self.require_empty()
        renders, self._files = _stage_group(
            self._stack, solos, self._paths, requested=settings["gain"],
            rate_hz=settings["rate_hz"], cue_hz=settings["cue_hz"],
        )
        return renders

    def finish(self, summary):
        if self._stack is None or self._files is None or self._complete:
            raise AudioError("invalid_render", "Finish one staged pair of listening copies")
        result = Investigation(strict_json(summary))
        self._complete = True
        return result


@contextmanager
def paired_output(path_a, path_b):
    """Enter outside both open_audio contexts. Publish only a complete matched pair."""
    with memory_guard("matched listening copies"), ExitStack() as stack:
        outputs = PairedOutput(stack, _destinations((path_a, path_b)))
        try:
            yield outputs
            if outputs._complete:
                _publish(outputs._files)
        finally:
            outputs._stack = None
