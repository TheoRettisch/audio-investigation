"""Read-only recording access and source identity."""

from contextlib import contextmanager, ExitStack
from dataclasses import dataclass, replace
import hashlib
import os
import stat
import tempfile

import numpy as np
import soundfile as sf
import zstandard as zstd

from ._flac import flac_info
from ._formats import AudioError, RawPCM, raw_info, wave_info
from ._mp3 import decode_mp3, is_mp3_candidate
from ._selection import Selection, block_frames


@dataclass(frozen=True)
class SourceMetadata:
    path: str
    sha256: str
    format: str
    encoding: str
    precision_bits: int | None
    rate_hz: int
    channels: int
    channel_roles: tuple[str | None, ...]
    frame_count: int
    raw: RawPCM | None = None
    wrapper: str | None = None
    lossy: bool = False
    timeline: str = "source"
    decoder: str = "SoundFile"
    decoder_version: str = sf.__version__
    libsndfile_version: str = sf.__libsndfile_version__


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _check_file(path, file, identity):
    try:
        if _identity(os.fstat(file.fileno())) == identity and _identity(os.stat(path)) == identity:
            return
    except OSError as exc:
        raise AudioError("io_error", f"Cannot check recording {path}: {exc}") from exc
    raise AudioError("io_error", f"Recording changed during use: {path}. Reopen it.")


class AudioSource:
    def __init__(self, metadata, decoder, check, file_key):
        self._metadata = metadata
        self._decoder = decoder
        self._check = check
        # Local to these open handles. Never serialize host file identities.
        self._file_key = file_key

    @property
    def metadata(self):
        return self._metadata

    def select(self, start_frame=0, stop_frame=None, channels=None):
        """Select a half-open frame range and ordered source channels without reading samples."""
        return Selection(self, start_frame, stop_frame, channels)

    def _check_open(self):
        if self._decoder.closed:
            raise AudioError("io_error", "Read samples inside the open_audio context")
        self._check()

    def _read_values(self, start, count):
        self._check_open()
        try:
            self._decoder.seek(start)
            values = _decode(self._decoder, count, self.metadata.precision_bits)
        except sf.SoundFileError as exc:
            raise AudioError("invalid_data", f"Cannot decode frame {start}: {exc}") from exc
        self._check()
        if len(values) != count:
            raise AudioError("invalid_data", f"Incomplete read at frame {start}")
        return values


def _decode(decoder, count, bits):
    if decoder.subtype in ("FLOAT", "DOUBLE"):
        dtype = "float32" if decoder.subtype == "FLOAT" else "float64"
        values = decoder.read(count, dtype=dtype, always_2d=True)
        if not np.isfinite(values).all():
            raise AudioError("invalid_data", "Recording contains non-finite samples")
    else:
        values = decoder.read(count, dtype="int32", always_2d=True)
        # libsndfile left-aligns signed PCM in the int32 carrier.
        values >>= 32 - bits
    if values.ndim != 2 or values.shape[1] != decoder.channels:
        raise AudioError("invalid_data", "Unexpected decoded channel layout")
    return values


def _validate(decoder, info):
    if (
        decoder.format != info.container
        or decoder.subtype != info.subtype
        or decoder.samplerate != info.rate
        or decoder.channels != info.channels
    ):
        raise AudioError("invalid_data", "Decoder disagrees with recording format or layout")

    block_size = block_frames(info.channels)
    checksum = hashlib.md5(usedforsecurity=False) if info.pcm_md5 else None
    total = 0
    while True:
        block = _decode(decoder, block_size, info.bits)
        if not len(block):
            break
        total += len(block)
        if checksum is not None:
            # FLAC hashes interleaved little-endian words without sign padding.
            words = block.astype("<i4", copy=False).view("u1").reshape(-1, 4)
            checksum.update(words[:, : info.bits // 8].tobytes())
    if not total:
        raise AudioError("invalid_data", "Recording contains no audio frames")
    if info.frames is not None and total != info.frames:
        raise AudioError("invalid_data", f"Decoded {total} frames, expected {info.frames}")
    if checksum is not None and checksum.digest() != info.pcm_md5:
        raise AudioError("invalid_data", "Decoded PCM disagrees with FLAC STREAMINFO checksum")
    return total


class _FlacStream:
    """Present an unknown total to libsndfile so it cannot trim to a bad count."""

    def __init__(self, file):
        self._file = file
        self.seek = file.seek
        self.tell = file.tell

    def read(self, count):
        start = self.tell()
        data = self._file.read(count)
        # Clear only the 36-bit total in the decoder's view of STREAMINFO.
        if start < 26 and start + len(data) > 21:
            data = bytearray(data)
            for offset in range(max(start, 21), min(26, start + len(data))):
                data[offset - start] &= 0xF0 if offset == 21 else 0
            return bytes(data)
        return data


class _FlacDecoder(sf.SoundFile):
    def seekable(self):
        # SoundFile otherwise seeks after every read, including to the first
        # nonexistent frame at EOF. Explicit seeks to validated frames work.
        return False


def _unwrap(file, payload):
    file.seek(0)
    frame = zstd.ZstdDecompressor().decompressobj()
    try:
        # A tiny compressed block can expand to 128 KiB. Limit input per
        # call since decompressobj returns all the resulting bytes at once.
        while not frame.eof:
            chunk = file.read(512)
            if not chunk:
                raise AudioError("invalid_data", "Incomplete Zstandard frame")
            block = frame.decompress(chunk)
            if block and payload.write(block) != len(block):
                raise AudioError("io_error", "Short write expanding Zstandard in temporary storage")
    except zstd.ZstdError as exc:
        raise AudioError("invalid_data", f"Invalid Zstandard frame: {exc}") from exc
    if frame.unused_data or file.read(1):
        raise AudioError("invalid_data", "Trailing data after the Zstandard frame")
    payload.seek(0)


def _open_lossless(file, header, raw):
    if header.startswith(zstd.FRAME_HEADER):
        raise AudioError("invalid_data", "Nested Zstandard frames are not supported")
    wave = header.startswith(b"RIFF") and header[8:] == b"WAVE"
    flac = header.startswith(b"fLaC")
    other = header.startswith((b"OggS", b"FORM", b"RIFX", b"RF64", b"RIFF", b"caff", b".snd"))
    if raw is not None and (wave or flac or other):
        raise AudioError("invalid_raw", "Raw description conflicts with a container header")

    if wave:
        info = wave_info(file, header, os.fstat(file.fileno()).st_size)
        file.seek(0)
        return info, sf.SoundFile(file.fileno(), "r", closefd=False)
    if flac:
        info = flac_info(file)
        file.seek(0)
        return info, _FlacDecoder(_FlacStream(file), "r")
    if other:
        raise AudioError("unsupported_format", "Supply WAV, native FLAC or standalone MP3.")
    if raw is None:
        raise AudioError(
            "unsupported_format",
            "Unrecognized audio. For headerless PCM supply "
            "raw=RawPCM(rate_hz, channels, format, layout).",
        )
    return _open_raw(file, raw)


def _open_raw(file, raw):
    info = raw_info(raw, os.fstat(file.fileno()).st_size)
    file.seek(0)
    try:
        return info, sf.SoundFile(
            file.fileno(),
            "r",
            closefd=False,
            format="RAW",
            subtype=info.subtype,
            samplerate=info.rate,
            channels=info.channels,
            endian="LITTLE" if info.encoding.endswith("le") else "BIG",
        )
    except OverflowError as exc:
        raise AudioError("invalid_raw", "Raw rate or channel count exceeds decoder limits") from exc


def _temporary_audio(stack):
    # SoundFile reads the descriptor directly. Avoid Python read-ahead.
    return stack.enter_context(tempfile.TemporaryFile(dir="/tmp", buffering=0))


def _open_source(stack, path, raw):
    supplied = os.fsdecode(path)
    # Anchor relative paths without normalizing '..' across symbolic links.
    absolute = supplied if os.path.isabs(supplied) else os.path.join(os.getcwd(), supplied)
    status = os.stat(absolute)
    if not stat.S_ISREG(status.st_mode):
        raise AudioError("io_error", f"Expected a regular file: {supplied}")
    file = stack.enter_context(open(absolute, "rb", buffering=0))
    identity = _identity(status)

    def check():
        _check_file(absolute, file, identity)

    check()
    digest = hashlib.file_digest(file, "sha256").hexdigest()
    file.seek(0)
    header = file.read(12)
    wrapper = None
    payload = file
    if header.startswith(zstd.FRAME_HEADER):
        wrapper = "zstandard"
        payload = _temporary_audio(stack)
        _unwrap(file, payload)
        header = payload.read(12)
    mp3_version = None
    if is_mp3_candidate(payload, header, explicit_raw=raw is not None):
        if wrapper:
            raise AudioError("unsupported_format", "MP3 must be standalone, outside Zstandard")
        if raw is not None:
            raise AudioError("invalid_raw", "Raw description conflicts with an MP3 header")
        pcm = _temporary_audio(stack)
        description, mp3_version = decode_mp3(file, pcm)
        info, decoder = _open_raw(pcm, description)
    else:
        info, decoder = _open_lossless(payload, header, raw)
    stack.enter_context(decoder)
    frames = _validate(decoder, info)
    metadata = SourceMetadata(
        path=supplied,
        sha256=digest,
        wrapper=wrapper,
        format="wav" if info.container == "WAVEX" else info.container.lower(),
        encoding=info.encoding,
        raw=raw,
        precision_bits=info.bits,
        rate_hz=info.rate,
        channels=info.channels,
        channel_roles=info.roles or (None,) * info.channels,
        frame_count=frames,
    )
    if mp3_version:
        metadata = replace(
            metadata,
            format="mp3",
            encoding="mpeg_layer_iii",
            precision_bits=None,
            lossy=True,
            timeline="decoded",
            decoder="FFmpeg",
            decoder_version=mp3_version,
        )
    check()
    return AudioSource(metadata, decoder, check, (status.st_dev, status.st_ino))


@contextmanager
def open_audio(path, *, raw: RawPCM | None = None):
    """Open and validate a local recording for the lifetime of the context."""
    with ExitStack() as stack:
        try:
            source = _open_source(stack, path, raw)
        except OSError as exc:
            raise AudioError("io_error", f"Cannot read {path}: {exc}") from exc
        except sf.SoundFileError as exc:
            raise AudioError("invalid_data", f"Cannot decode {path}: {exc}") from exc
        yield source
        source._check()
