"""Read container declarations independently of decoder estimates."""

from dataclasses import dataclass
import re
import struct


class AudioError(Exception):
    """An expected recording error with a stable machine-readable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class RawPCM:
    """Caller-supplied interpretation, checked as a whole by open_audio."""

    rate_hz: int | None = None
    channels: int | None = None
    format: str | None = None
    layout: str | None = None


@dataclass(frozen=True)
class StreamInfo:
    container: str
    encoding: str
    bits: int
    rate: int
    channels: int
    frames: int | None
    roles: tuple[str, ...] = ()
    pcm_md5: bytes | None = None

    @property
    def subtype(self):
        if self.encoding.startswith("s"):
            return f"PCM_{self.bits}"
        return "FLOAT" if self.bits == 32 else "DOUBLE"


def raw_info(raw, size):
    if not isinstance(raw, RawPCM):
        raise AudioError("invalid_raw", "Supply raw=RawPCM(rate_hz, channels, format, layout)")
    for field in ("rate_hz", "channels"):
        value = getattr(raw, field)
        if type(value) is not int or value <= 0:
            raise AudioError("invalid_raw", f"Raw {field} must be a positive integer")
    if raw.layout != "interleaved":
        raise AudioError("invalid_raw", "Raw layout must be 'interleaved'")
    if not isinstance(raw.format, str) or not re.fullmatch(
        r"(s16|s24|s32|f32|f64)(le|be)", raw.format
    ):
        raise AudioError("invalid_raw", "Raw format needs s16, s24, s32, f32 or f64 plus le or be")
    bits = int(raw.format[1:3])
    stride = raw.channels * (bits // 8)
    if not size or size % stride:
        raise AudioError("invalid_data", f"Raw data must contain whole {stride}-byte frames")
    return StreamInfo("RAW", raw.format, bits, raw.rate_hz, raw.channels, size // stride)


# WAVEFORMATEXTENSIBLE stores channels in ascending speaker bit order.
_SPEAKERS = (
    "front_left",
    "front_right",
    "front_center",
    "low_frequency",
    "back_left",
    "back_right",
    "front_left_of_center",
    "front_right_of_center",
    "back_center",
    "side_left",
    "side_right",
    "top_center",
    "top_front_left",
    "top_front_center",
    "top_front_right",
    "top_back_left",
    "top_back_center",
    "top_back_right",
)


def _wave_format(fmt, size, data_size):
    if size < 16 or len(fmt) < min(size, 40):
        raise AudioError("invalid_data", "Incomplete WAV format chunk")
    tag, channels, rate, byte_rate, stride, bits = struct.unpack_from("<HHIIHH", fmt)
    if not channels or not rate:
        raise AudioError("invalid_data", "WAV requires a positive rate and channel count")
    if size != 16 and (size < 18 or 18 + struct.unpack_from("<H", fmt, 16)[0] != size):
        raise AudioError("invalid_data", "Inconsistent WAV format extension length")

    container = "WAV"
    roles = ()
    if tag == 0xFFFE:
        container = "WAVEX"
        if size < 40:
            raise AudioError("invalid_data", "Incomplete extensible WAV format")
        valid, mask, tag = struct.unpack_from("<HII", fmt, 18)
        if fmt[28:40] != bytes.fromhex("00001000800000aa00389b71"):
            raise AudioError("unsupported_format", "Unsupported WAV subformat GUID")
        if valid != bits:
            raise AudioError("unsupported_format", "Extensible WAV requires full-width samples")
        if mask:
            if mask.bit_count() != channels:
                raise AudioError("invalid_data", "WAV speaker mask contradicts channel count")
            if mask >> len(_SPEAKERS):
                raise AudioError("unsupported_format", "Unknown WAV speaker mask bits")
            roles = tuple(role for i, role in enumerate(_SPEAKERS) if mask & (1 << i))

    if tag == 1 and bits in (16, 24, 32):
        encoding = f"s{bits}le"
    elif tag == 3 and bits in (32, 64):
        encoding = f"f{bits}le"
    else:
        raise AudioError("unsupported_format", f"Unsupported WAV tag {tag}, {bits} bits")
    if stride != channels * (bits // 8) or byte_rate != rate * stride:
        raise AudioError("invalid_data", "Inconsistent WAV block alignment or byte rate")
    if not data_size or data_size % stride:
        raise AudioError("invalid_data", "Empty WAV data or incomplete final frame")
    return StreamInfo(container, encoding, bits, rate, channels, data_size // stride, roles)


def wave_info(file, header, size):
    if 8 + int.from_bytes(header[4:8], "little") != size:
        raise AudioError("invalid_data", "WAV RIFF length disagrees with file size")

    fmt = data_size = fact = None
    while file.tell() < size:
        chunk = file.read(8)
        if len(chunk) != 8:
            raise AudioError("invalid_data", "Incomplete WAV chunk header")
        tag, length = struct.unpack("<4sI", chunk)
        end = file.tell() + length + (length % 2)
        if end > size:
            raise AudioError("invalid_data", f"Truncated WAV chunk {tag!r}")
        if tag == b"fmt ":
            if fmt is not None:
                raise AudioError("invalid_data", "Multiple WAV format chunks")
            fmt = file.read(min(length, 40))
            fmt_size = length
        elif tag == b"data":
            if data_size is not None:
                raise AudioError("invalid_data", "Multiple WAV data chunks")
            data_size = length
        elif tag == b"fact":
            if length < 4 or fact is not None:
                raise AudioError("invalid_data", "Invalid WAV fact chunk")
            fact = int.from_bytes(file.read(4), "little")
        file.seek(end)

    if fmt is None or data_size is None:
        raise AudioError("invalid_data", "WAV requires format and data chunks")
    info = _wave_format(fmt, fmt_size, data_size)
    if fact is not None and fact != info.frames:
        raise AudioError("invalid_data", "WAV fact frame count disagrees with data")
    return info


def _check_flac_header(file, last_metadata, rate, channels, bits):
    # libsndfile reports STREAMINFO even when the first audio frame explicitly
    # declares a different clock. Skip metadata without buffering its contents.
    while not last_metadata:
        block = file.read(4)
        if len(block) != 4 or block[0] & 0x7F in (0, 127):
            raise AudioError("invalid_data", "Invalid FLAC metadata block")
        last_metadata = block[0] & 0x80
        file.seek(int.from_bytes(block[1:], "big"), 1)

    # The first frame or sample number is zero (one byte), followed by an
    # optional block size and an optional explicit rate.
    header = file.read(9)
    if len(header) < 9 or header[:2] not in (b"\xff\xf8", b"\xff\xf9") or header[4]:
        raise AudioError("invalid_data", "Missing or invalid first FLAC frame")
    block_size, rate_code = divmod(header[2], 16)
    assignment = header[3] >> 4
    depth_code = (header[3] >> 1) & 7
    if assignment > 10 or (assignment + 1 if assignment < 8 else 2) != channels:
        raise AudioError("invalid_data", "FLAC channel assignment disagrees with STREAMINFO")
    if depth_code and depth_code != (4 if bits == 16 else 6):
        raise AudioError("invalid_data", "FLAC sample width disagrees with STREAMINFO")

    rates = (rate, 88200, 176400, 192000, 8000, 16000, 22050, 24000, 32000, 44100, 48000, 96000)
    if rate_code < 12:
        frame_rate = rates[rate_code]
    else:
        offset = 5 + {6: 1, 7: 2}.get(block_size, 0)
        if rate_code == 12:
            frame_rate = header[offset] * 1000
        elif rate_code in (13, 14):
            frame_rate = int.from_bytes(header[offset : offset + 2], "big")
            if rate_code == 14:
                frame_rate *= 10
        else:
            raise AudioError("invalid_data", "Reserved FLAC rate code")
    if frame_rate != rate:
        raise AudioError("invalid_data", "FLAC sample rate disagrees with STREAMINFO")


def flac_info(file):
    file.seek(4)
    header = file.read(38)
    if len(header) != 38 or header[0] & 0x7F or header[1:4] != b"\0\0\x22":
        raise AudioError("invalid_data", "Missing or incomplete FLAC STREAMINFO")
    # STREAMINFO packs rate, channels - 1, bits - 1 and total into 64 bits.
    fields = int.from_bytes(header[14:22], "big")
    rate = fields >> 44
    channels = ((fields >> 41) & 7) + 1
    bits = ((fields >> 36) & 31) + 1
    frames = fields & ((1 << 36) - 1)
    if not rate:
        raise AudioError("invalid_data", "FLAC sample rate must be positive")
    if bits not in (16, 24):
        raise AudioError("unsupported_format", f"Unsupported {bits}-bit FLAC precision")
    _check_flac_header(file, header[0] & 0x80, rate, channels, bits)
    md5 = header[22:38]
    return StreamInfo(
        "FLAC", f"s{bits}", bits, rate, channels, frames or None, pcm_md5=md5 if any(md5) else None
    )
