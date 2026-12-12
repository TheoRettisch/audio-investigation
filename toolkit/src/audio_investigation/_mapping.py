"""Inverse coordinates for a verified listening result, including after JSON round trips."""

from fractions import Fraction
import math
from numbers import Integral

from ._formats import AudioError


def time_map(selection, operations):
    stages = {operation["op"]: operation for operation in operations}
    rate = stages["resample"]
    pad = stages["pad"]
    first = pad["leading_output_frames"]
    # Cascaded FIR support adds once both half-widths are on the source grid.
    radius = 0
    if "translate" in stages:
        radius += stages["translate"]["filter"]["delay_source_frames"]
    if rate["filter"]:
        radius += Fraction(rate["filter"]["delay_upsampled_frames"], rate["up"])
    return {
        "source_start_frame": selection.start_frame, "source_stop_frame": selection.stop_frame,
        "source_rate_hz": selection.metadata.rate_hz, "output_rate_hz": rate["output_rate_hz"],
        "content_start_output_frame": first,
        "content_stop_output_frame": first + rate["content_frames"],
        "source_frames_per_output_frame": [rate["down"], rate["up"]],
        "residual_delay_output_frames": rate["residual_delay_output_frames"],
        "filter_radius_source_frames": math.ceil(radius),
        "uncertainty": (
            "Nominal coordinates only. Filter support can include zero extension at edges. "
            "Intervals round out by less than one source frame per edge and exclude padding."
        ),
    }


def _index(result, value, *, endpoint=False):
    count = result["output"]["frame_count"]
    limit = count + 1 if endpoint else count
    if isinstance(value, Integral) and not isinstance(value, bool) and 0 <= value < limit:
        return int(value)
    raise AudioError("invalid_render", f"Expected an output frame index within {count} frames")


def _position(mapping, frame):
    offset = frame - mapping["content_start_output_frame"] - mapping["residual_delay_output_frames"]
    step = Fraction(*mapping["source_frames_per_output_frame"])
    return mapping["source_start_frame"] + offset * step


def _filter_edge(mapping, first, last):
    radius = mapping["filter_radius_source_frames"]
    return (
        first - radius < mapping["source_start_frame"]
        or last + radius >= mapping["source_stop_frame"]
    )


def map_position(result, output_frame):
    """Return exact nominal source frame and seconds as Fractions, or None in padding."""
    k = _index(result, output_frame)
    m = result["mapping"]
    if not m["content_start_output_frame"] <= k < m["content_stop_output_frame"]:
        return None
    x = _position(m, k)
    return {
        "source_frame": x, "source_seconds": x / m["source_rate_hz"],
        "filter_edge": _filter_edge(m, x, x),
    }


def map_interval(result, start_frame, stop_frame):
    """Map a half-open output interval to covering source frames, or None for padding."""
    m = result["mapping"]
    start = _index(result, start_frame)
    stop = _index(result, stop_frame, endpoint=True)
    if stop <= start:
        raise AudioError("invalid_render", "Supply a nonempty half-open output interval")
    first = max(start, m["content_start_output_frame"])
    end = min(stop, m["content_stop_output_frame"])
    if first >= end:
        return None
    x, y = _position(m, first), _position(m, end)
    a = max(m["source_start_frame"], math.floor(x))
    b = min(m["source_stop_frame"], math.ceil(y))
    return {
        "source_start_frame": a, "source_stop_frame": b,
        "source_start_seconds": Fraction(a, m["source_rate_hz"]),
        "source_stop_seconds": Fraction(b, m["source_rate_hz"]),
        "rounded_start": x != a, "rounded_stop": math.ceil(y) != y,
        "clipped_stop": y > b, "includes_padding": first != start or end != stop,
        "filter_edge": _filter_edge(m, x, _position(m, end - 1)),
    }
