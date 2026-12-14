"""Frame and channel selections on a validated recording."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
import operator
from typing import TYPE_CHECKING

import numpy as np

from ._formats import AudioError

if TYPE_CHECKING:
    from ._input import AudioSource


def source_identity(source):
    """Keep the supplied bytes and their full interpretation separate from the locator."""
    identity = source.copy()
    del identity["path"]
    return identity


def block_frames(stored_channels):
    # Decoding reads every stored channel, even for a solo.
    return max(1, 65536 // stored_channels)


def _index(value, name):
    # Accept NumPy integer indices, but never interpret a boolean as position 0 or 1.
    if not isinstance(value, (bool, np.bool_)):
        try:
            return operator.index(value)
        except TypeError:
            pass
    raise AudioError("invalid_selection", f"{name} must be an integer, got {value!r}")


def _channels(request, count):
    if request is None:
        return tuple(range(count))
    if (
        not isinstance(request, (Sequence, np.ndarray))
        or isinstance(request, (str, bytes, bytearray))
        or (isinstance(request, np.ndarray) and request.ndim != 1)
    ):
        raise AudioError("invalid_selection", "Supply an ordered list of channel indices")
    if not len(request):
        raise AudioError("invalid_selection", "Select at least one channel")
    ordered = {}
    for value in request:
        channel = _index(value, "Channel index")
        if not 0 <= channel < count:
            raise AudioError("invalid_selection", f"Channel {channel} is outside [0, {count})")
        if channel in ordered:
            raise AudioError("invalid_selection", f"Duplicate channel {channel}")
        ordered[channel] = None
    return tuple(ordered)


@dataclass(frozen=True)
class Selection:
    _source: "AudioSource"
    start_frame: int
    stop_frame: int
    channels: tuple[int, ...]

    def __post_init__(self):
        count = self.metadata.frame_count
        start = _index(self.start_frame, "start_frame")
        stop = count if self.stop_frame is None else _index(self.stop_frame, "stop_frame")
        if not 0 <= start < stop <= count:
            raise AudioError(
                "invalid_selection",
                f"Invalid frame range [{start}, {stop}). "
                f"Select a nonempty range within [0, {count}).",
            )
        object.__setattr__(self, "start_frame", start)
        object.__setattr__(self, "stop_frame", stop)
        object.__setattr__(self, "channels", _channels(self.channels, self.metadata.channels))

    @property
    def metadata(self):
        """The original recording's identity and interpretation."""
        return self._source.metadata

    @property
    def frame_count(self):
        return self.stop_frame - self.start_frame

    @property
    def _full_scale(self):
        if self.metadata.encoding.startswith("s"):
            return 1 << (self.metadata.precision_bits - 1)
        return 1.0

    def _values(self, start, count):
        values = self._source._read_values(start, count)
        if self.channels == tuple(range(self.metadata.channels)):
            return values
        return values[:, self.channels]

    def _linear(self, values):
        samples = values.astype(np.float64, copy=False)
        reference = self._full_scale
        if reference != 1:
            samples /= reference
        return samples

    def _blocks(self, *, max_frames=None):
        """Yield native and linear views together from each checked read."""
        size = block_frames(self.metadata.channels)
        if max_frames is not None:
            size = min(size, max_frames)
        for start in range(self.start_frame, self.stop_frame, size):
            values = self._values(start, min(size, self.stop_frame - start))
            native = None if self.metadata.lossy else values
            yield native, self._linear(values)

    @property
    def native(self):
        """Read lossless words or original-precision floats, or return None for MP3."""
        return None if self.metadata.lossy else self._values(self.start_frame, self.frame_count)

    @property
    def samples(self):
        """Read binary64 linear amplitudes in units of digital full scale."""
        return self._linear(self._values(self.start_frame, self.frame_count))

    def summary(self):
        """Describe the selection in JSON-compatible values without reading audio."""
        info = self.metadata
        source = asdict(info)
        source["channel_roles"] = list(info.channel_roles)
        source["channel_indices"] = list(range(info.channels))
        selection = {
            "start_frame": self.start_frame,
            "stop_frame": self.stop_frame,
            "frame_count": self.frame_count,
            "channels": list(self.channels),
            "start_seconds": self.start_frame / info.rate_hz,
            "stop_seconds": self.stop_frame / info.rate_hz,
        }
        operations = []
        if info.wrapper:
            operations.append({"op": "unwrap", "wrapper": info.wrapper})
        operations.append(
            {
                "op": "decode",
                "format": info.format,
                "encoding": info.encoding,
                "decoder": info.decoder,
            }
        )
        if self.start_frame or self.stop_frame != info.frame_count:
            operations.append(
                {"op": "crop", "start_frame": self.start_frame, "stop_frame": self.stop_frame}
            )
        if selection["channels"] != source["channel_indices"]:
            operations.append({"op": "select_channels", "channels": list(self.channels)})
        limitations = []
        if info.raw is not None:
            limitations.append("Raw PCM interpretation relies on the supplied description.")
        if info.lossy:
            limitations.append(
                "Lossy MP3 frame zero is the first PCM frame emitted by FFmpeg. "
                "Encoder delay and padding make timing relative to the pre-encoding signal uncertain."
            )
        return {
            "source": source,
            "selection": selection,
            "units": {
                "frame_origin": 0,
                "channel_origin": 0,
                "time_basis": "absolute frame / rate_hz",
                "amplitude": "linear FS",
                "full_scale_reference": self._full_scale,
                "native_available": not info.lossy,
            },
            "operations": operations,
            "limitations": limitations,
        }
