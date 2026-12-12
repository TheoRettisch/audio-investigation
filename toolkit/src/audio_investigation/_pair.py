"""One trial WAV, two independent listening maps and an unmapped gap."""

from contextlib import ExitStack
from pathlib import Path
import wave

import numpy as np

from ._checkpoint import hold
from ._render import _publish, _stage
from .budget import Size


def _words(render):
    output = render["output"]
    with wave.open(output["path"], "rb") as reader:
        return np.frombuffer(reader.readframes(output["frame_count"]), dtype="<i2").reshape(
            output["frame_count"], output["channels"]
        )


def _layout(first, second, gap):
    if type(gap) is not int or gap <= 0:
        hold("Supply a positive gap in output frames")
    for key in ("channels", "rate_hz", "frame_count"):
        if first["output"][key] != second["output"][key]:
            hold("Match both trial sections")
    frames = first["output"]["frame_count"]
    return [
        dict(start=0, stop=frames, render=first),
        dict(start=frames + gap, stop=2 * frames + gap, render=second),
    ]


def _join(first, second, gap):
    silence = np.zeros((gap, first["output"]["channels"]), dtype="<i2")
    return np.concatenate((_words(first), silence, _words(second)))


def pair(first, second, gap, path):
    segments = _layout(first, second, gap)
    with ExitStack() as stack:
        staged, output = _stage(stack, str(Path(path).absolute()), first["output"]["rate_hz"],
                                _join(first, second, gap))
        _publish([(staged, output["path"])])
    return dict(segments=segments, gap_frames=gap, output=output)


def verify_pair(result, verify):
    left, right = result["segments"]
    first = verify(left["render"])
    second = verify(right["render"])
    gap = result["gap_frames"]
    size = Size.from_render(result)
    if (result["segments"] != _layout(first, second, gap)
            or size.frames != right["stop"] or size.channels != first["output"]["channels"]
            or result["output"]["rate_hz"] != first["output"]["rate_hz"]
            or not np.array_equal(_words(result), _join(first, second, gap))):
        hold("Trial WAV disagrees with section mappings")
    return result
