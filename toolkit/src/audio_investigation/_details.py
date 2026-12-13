"""Stream chronological measurements without retaining a second series."""

from contextlib import ExitStack
import json
import logging
import os
import tempfile

from ._formats import AudioError
from ._loudness import block_offset


def publish_details(path, summary, windows, blocks, sections):
    try:
        path = os.fsdecode(path)
    except TypeError as exc:
        raise AudioError("invalid_analysis", "Supply a new detail file path") from exc
    if not path or "\0" in path:
        raise AudioError("invalid_analysis", "Supply a valid detail file path")
    if os.path.lexists(path):
        raise AudioError("invalid_analysis", f"Choose a new detail path. Already exists: {path}")
    summary["details"] = path
    published = False
    try:
        with ExitStack() as cleanup:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=os.path.dirname(path) or ".", delete=False
            ) as staged:
                # Unlink even if the stream itself fails on flush or close.
                cleanup.callback(os.unlink, staged.name)
                stream_details(staged, summary, windows, blocks, sections)
                staged.flush()
            # Another writer may have claimed the name during a long export.
            try:
                os.link(staged.name, path)
            except FileExistsError as exc:
                raise AudioError(
                    "invalid_analysis", f"Choose a new detail path. Already exists: {path}"
                ) from exc
            published = True
    except OSError as exc:
        if not published:
            raise AudioError("io_error", f"Cannot write analysis details to {path}: {exc}") from exc
        # The destination already owns the complete file. Only the temporary name remains.
        if not isinstance(exc, FileNotFoundError):
            logging.getLogger(__name__).warning(
                "Published analysis details to %r but could not remove temporary link %r: %s",
                path, staged.name, exc,
            )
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
