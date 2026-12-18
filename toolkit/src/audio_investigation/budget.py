"""Offline listening forecasts and provisional conversation allowances."""

from dataclasses import dataclass
import hashlib
import math
from uuid import NAMESPACE_URL, uuid5
import wave

from ._formats import AudioError
from ._processing import _check_cue, _conversion


MIB = 1 << 20
# Responses API guardrails, independent of the provisional Codex policy.
MAX_SECONDS = 20 * 60
MAX_WAV_BASE64 = 50 * MIB - len(b"data:audio/wav;base64,")
MAX_DECODED_BYTES = 64 * MIB


def _count(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise AudioError("invalid_budget", f"{name} must be an integer of at least {minimum}")


@dataclass(frozen=True)
class Size:
    """One PCM16 listening copy. Transport counts base64 payload bytes."""

    frames: int
    channels: int
    file_bytes: int
    rate_hz: int

    def __post_init__(self):
        _count(self.frames, "Rendered frames", 1)
        _count(self.channels, "Rendered channels", 1)
        _count(self.file_bytes, "WAV bytes", self.pcm_bytes)
        _count(self.rate_hz, "Rendered sample rate", 1)

    def fits_recording(self, max_transport_bytes=MAX_WAV_BASE64):
        return (self.frames <= MAX_SECONDS * self.rate_hz
                and self.transport_bytes <= min(max_transport_bytes, MAX_WAV_BASE64))

    @property
    def estimated_bytes(self):
        return self.frames * self.channels * 4

    @property
    def pcm_bytes(self):
        return self.frames * self.channels * 2

    @property
    def transport_bytes(self):
        return 4 * ((self.file_bytes + 2) // 3)

    @classmethod
    def from_output(cls, output):
        """Use only with previously verified render metadata."""
        return cls(output["frame_count"], output["channels"], output["file_bytes"], output["rate_hz"])

    @classmethod
    def from_render(cls, result):
        """Recheck the renderer's PCM16 WAV and digest before reservation."""
        try:
            info = result["output"]
            with open(info["path"], "rb") as stream:
                with wave.open(stream, "rb") as reader:
                    channels, width, rate, frames = reader.getparams()[:4]
                stream.seek(0, 2)
                size = cls(frames, channels, stream.tell(), rate)
                stream.seek(0)
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if (
                width == 2 and info["encoding"] == "s16le" and info["format"] == "wav"
                and (frames, channels, rate) == (info["frame_count"], info["channels"], info["rate_hz"])
                and size.file_bytes == info["file_bytes"] and digest == info["sha256"]
            ):
                return size
        except (OSError, EOFError, wave.Error, KeyError, TypeError, ValueError) as exc:
            raise AudioError("invalid_render", "Cannot verify the listening WAV") from exc
        raise AudioError("invalid_render", "Listening WAV disagrees with the render result")


@dataclass(frozen=True)
class Policy:
    """Ordinary work must stay strictly below ordinary_bytes."""

    ordinary_bytes: int = 20 * MIB
    ceiling_bytes: int = 25 * MIB

    def __post_init__(self):
        _count(self.ordinary_bytes, "Ordinary threshold", 1)
        _count(self.ceiling_bytes, "Ceiling", self.ordinary_bytes)


@dataclass(frozen=True)
class Balance:
    """A snapshot for planning. Only a committed reservation holds capacity."""

    charged: int = 0
    reserved: int = 0
    policy: Policy = Policy()
    outside_bytes: int = 0
    audio_too_large: bool = False
    outside_unknown: bool = False

    def __post_init__(self):
        _count(self.charged, "Charged bytes")
        _count(self.reserved, "Reserved bytes")
        _count(self.outside_bytes, "Outside audio bytes")

    def projected(self, additional):
        _count(additional, "Proposed bytes")
        return self.charged + self.reserved + self.outside_bytes + additional

    def allows(self, additional, *, purpose="ordinary"):
        total = self.projected(additional)
        if purpose == "ordinary":
            fits = total < self.policy.ordinary_bytes
        elif purpose in ("finish", "retry"):
            fits = total <= self.policy.ceiling_bytes
        else:
            raise AudioError("invalid_budget", "Choose ordinary, finish or retry work")
        return fits and not self.audio_too_large and not self.outside_unknown and total <= MAX_DECODED_BYTES


def forecast(
    source_frames, source_rate_hz, *, channels=1, rate_hz=None, speed=1, cue_hz=None,
    leading_frames=0, trailing_frames=0,
):
    """Estimate a PCM16 render from source length and *output* channel count.

    Specify the required frequency after any translation, before speed change.
    The renderer checks the full translation band and filter transitions.
    """
    _count(source_frames, "Source frames", 1)
    _count(source_rate_hz, "Source rate", 1)
    _count(channels, "Rendered channels", 1)
    rate, ratio, _, passband = _conversion(
        source_rate_hz, rate_hz, speed, leading_frames, trailing_frames
    )
    _check_cue(cue_hz, passband)
    frames = math.ceil(source_frames * ratio) + leading_frames + trailing_frames
    return Size(frames, channels, 44 + 2 * frames * channels, rate)


@dataclass(frozen=True)
class Window:
    parent_id: str
    item_id: str
    start_frame: int
    stop_frame: int


def split(parent_id, start_frame, stop_frame, *, window_frames, overlap_frames):
    """Partition an immutable parent request into overlapping source windows."""
    _count(start_frame, "Start frame")
    _count(stop_frame, "Exclusive stop", start_frame + 1)
    _count(overlap_frames, "Overlap", 1)
    _count(window_frames, "Window length", overlap_frames + 1)
    windows = []
    start = start_frame
    while True:
        stop = min(start + window_frames, stop_frame)
        # Bind child IDs to absolute bounds so replanning the same windows is stable.
        item_id = uuid5(NAMESPACE_URL, f"audio-investigation:{parent_id}:{start}:{stop}").hex
        windows.append(Window(parent_id, item_id, start, stop))
        if stop == stop_frame:
            return tuple(windows)
        start = stop - overlap_frames


@dataclass(frozen=True)
class Plan:
    eligible: tuple[str, ...]
    deferred: tuple[str, ...]
    projected_bytes: int


def plan(items, balance, *, max_transport_bytes, purpose="ordinary"):
    """Select in request order from an ID -> Size mapping, one transfer per item."""
    return _plan(((item, size, purpose) for item, size in items.items()), balance, max_transport_bytes)


def _plan(proposals, balance, max_transport_bytes):
    """A continuation can interleave new work and necessary retries."""
    _count(max_transport_bytes, "Per-item base64 limit", 1)
    eligible = []
    deferred = []
    additional = 0
    for item_id, size, purpose in proposals:
        proposed = additional + size.estimated_bytes
        if balance.allows(proposed, purpose=purpose) and size.fits_recording(max_transport_bytes):
            eligible.append(item_id)
            additional = proposed
        else:
            deferred.append(item_id)
    return Plan(tuple(eligible), tuple(deferred), balance.projected(additional))
