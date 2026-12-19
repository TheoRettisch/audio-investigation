"""Stage local investigation outputs and stream chronological measurements."""

from contextlib import ExitStack, contextmanager
import json
import logging
import os
import tempfile

from ._formats import AudioError
from ._loudness import block_offset
from ._results import Investigation, memory_guard, strict_json


class LocalOutput:
    """One private stage. Only a finished result can be published on clean exit."""

    def __init__(self, path, stream):
        self.path = path
        self._stream = stream
        self._state = "empty"

    def _require(self, *states):
        if self._stream.closed or self._state not in states:
            raise AudioError("invalid_analysis", "Use one open local output per result")

    def record(self, evidence):
        """Stream one JSON record without retaining earlier records."""
        self._require("empty", "records")
        prefix = '{"records":[' if self._state == "empty" else ","
        self._stream.write((prefix + strict_json(evidence)).encode("ascii"))
        self._state = "records"

    @contextmanager
    def image(self):
        """Give a PNG encoder a binary stream instead of a destination path."""
        self._require("empty")
        self._state = "writing"
        yield self._stream
        if not self._stream.seek(0, os.SEEK_END):
            raise AudioError("analysis_failed", "The image encoder produced no data")
        self._state = "image"

    def finish(self, summary) -> Investigation:
        """Seal the records (possibly empty) or image and bind its path to the result."""
        self._require("empty", "records", "image")
        key = "output" if self._state == "image" else "details"
        result = Investigation(strict_json({**summary, key: self.path}))
        if key == "details":
            prefix = '{"records":[' if self._state == "empty" else ""
            self._stream.write((prefix + '],"summary":' + result.payload + "}").encode("ascii"))
        self._state = "complete"
        return result


@contextmanager
def local_output(path):
    """Enter outside open_audio. Without finish(), the temporary file is discarded."""
    with memory_guard("local output"), _staged_output(path, mode="w+b") as out:
        yield out


@contextmanager
def _staged_output(path, *, mode):
    try:
        path = os.fsdecode(path)
    except TypeError as exc:
        raise AudioError("invalid_analysis", "Supply a new output file path") from exc
    if not path or "\0" in path:
        raise AudioError("invalid_analysis", "Supply a valid output file path")
    occupied = f"Choose a new output path. Already exists: {path}"
    published = False
    try:
        # Keep relative destinations stable if the caller changes directories.
        target = path if os.path.isabs(path) else os.path.join(os.getcwd(), path)
        if os.path.lexists(target):
            raise AudioError("invalid_analysis", occupied)
        with ExitStack() as cleanup:
            with tempfile.NamedTemporaryFile(
                mode=mode, encoding=None if "b" in mode else "utf-8",
                dir=os.path.dirname(target), delete=False,
            ) as staged:
                # Unlink even if the stream itself fails on flush or close.
                cleanup.callback(os.unlink, staged.name)
                out = LocalOutput(path, staged)
                yield out
                if out._state != "complete":
                    return
                staged.flush()
            # Another writer may have claimed the name during a long scan.
            try:
                os.link(staged.name, target)
            except FileExistsError as exc:
                raise AudioError("invalid_analysis", occupied) from exc
            published = True
    except OSError as exc:
        if not published:
            raise AudioError("io_error", f"Cannot write analysis output to {path}: {exc}") from exc
        # The destination already owns the complete file. Only the temporary name remains.
        if not isinstance(exc, FileNotFoundError):
            logging.getLogger(__name__).warning(
                "Published analysis output to %r but could not remove temporary link %r: %s",
                path, staged.name, exc,
            )


def publish_snapshot(path, payload):
    """Publish a complete UTF-8 snapshot without the measurement detail envelope."""
    with _staged_output(path, mode="wb") as out:
        out._stream.write(payload)
        out._state = "complete"


def publish_details(path, summary, windows, blocks, sections):
    try:
        with _staged_output(path, mode="w") as out:
            summary["details"] = out.path
            stream_details(out._stream, summary, windows, blocks, sections)
            out._state = "complete"
    except ValueError as exc:
        raise AudioError("analysis_failed", f"Cannot encode analysis details: {exc}") from exc
    return summary


def _bounds(selection, grid, index, offset):
    start = selection["start_frame"] + offset
    stop = start + grid["width_frames"]
    end = selection["stop_frame"] - grid["unused_tail_frames"]
    if stop > end or (index == grid["count"] - 1 and stop != end):
        raise AudioError("analysis_failed", "Inconsistent measurement bounds in detail")
    return {"index": index, "start_frame": start, "stop_frame": stop}


def stream_details(stream, summary, windows, blocks, sections):
    """Write one strict JSON object, encoding only one record at a time."""
    selection = summary["input"]["selection"]
    indices = selection["channels"]
    grid = summary["rms_windows"]
    meter = summary["loudness"]
    if windows.shape != (len(indices), grid["count"]) or len(blocks) != meter["blocks"]["count"]:
        raise AudioError("analysis_failed", "Inconsistent record counts in detail")

    encode = json.JSONEncoder(allow_nan=False, separators=(",", ":")).encode
    stream.write('{"summary":' + encode(summary))
    stream.write(',"source_indices":' + encode(indices))
    stream.write(',"k_weighting_sos":' + encode(sections))
    stream.write(',"rms_windows":[')
    for i, row in enumerate(windows.T):
        record = _bounds(selection, grid, i, i * grid["width_frames"])
        record["rms_fs"] = row.tolist()
        stream.write(("," if i else "") + encode(record))

    stream.write('],"loudness_blocks":[')
    # Compare the original root powers directly. Converting the rounded LUFS
    # thresholds back to FS can change the outcome at a strict boundary.
    absolute = meter["absolute_gate_rms_fs"]
    relative = meter["relative_gate_rms_fs"]
    absolute_count = final_count = 0
    for i, rms in enumerate(memoryview(blocks)):
        offset = block_offset(i, meter["rate_hz"])
        record = _bounds(selection, meter["blocks"], i, offset)
        passed = rms > absolute
        both = passed and relative is not None and rms > relative
        absolute_count += passed
        final_count += both
        record.update(weighted_rms_fs=rms, passed_absolute=passed, passed_both=both)
        stream.write(("," if i else "") + encode(record))
    if (absolute_count, final_count) != (meter["absolute_count"], meter["final_count"]):
        raise AudioError("analysis_failed", "Inconsistent loudness gate counts in detail")
    stream.write("]}")
