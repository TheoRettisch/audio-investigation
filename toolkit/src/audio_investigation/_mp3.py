"""Probe a local MPEG audio stream and decode from the beginning once."""

import json
import os
import subprocess

from ._formats import AudioError, RawPCM


_MPEG1_KBPS = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_MPEG2_KBPS = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def _layer_iii(header):
    # Check sync, layer, version, bitrate and rate fields. A sync prefix
    # alone is common in signed PCM.
    return (
        len(header) >= 4
        and header[0] == 0xFF
        and header[1] & 0xE6 == 0xE2
        and header[1] & 0x18 != 0x08
        and header[2] & 0xF0 != 0xF0
        and header[2] & 0x0C != 0x0C
    )


def _packet(header):
    """Return clock, channels and packet bytes, including any padding byte."""
    version = (header[1] >> 3) & 3
    hz = _RATES[version][(header[2] >> 2) & 3]
    channels = 1 if header[3] >> 6 == 3 else 2
    index = header[2] >> 4
    if not index:
        return hz, channels, None  # Free format requires the probed packet size.
    # Layer III uses 1152 samples per MPEG-1 packet and 576 for MPEG-2/2.5.
    length = (144000 * _MPEG1_KBPS[index] if version == 3 else 72000 * _MPEG2_KBPS[index]) // hz
    return hz, channels, length + ((header[2] >> 1) & 1)


def is_mp3_candidate(file, header, *, explicit_raw):
    if header.startswith(b"ID3"):
        return True
    if not _layer_iii(header):
        return False
    if not explicit_raw:
        return True
    # A plausible sync word also occurs in PCM. For an explicit raw request,
    # check for packet structure when the header predicts a boundary.
    _, _, length = _packet(header)
    fd = file.fileno()
    if length is None or length == os.fstat(fd).st_size:
        return True
    following = os.pread(fd, 4, length)
    return _layer_iii(following) or following.startswith((b"TAG", b"APET", b"ID3"))


def _check_prefix(fd, start, rate, channels):
    """Account for bytes the demuxer skipped before its first emitted packet."""
    offset = 0
    while offset < start:
        tag = os.pread(fd, 10, offset)
        if not tag.startswith(b"ID3"):
            break
        if (len(tag) != 10 or tag[3] not in (2, 3, 4) or tag[4] == 255
                or tag[5] & (255 >> tag[3]) or any(b >= 128 for b in tag[6:])):
            raise AudioError("invalid_data", "Invalid MP3 ID3v2 header")
        size = 0
        for byte in tag[6:]:
            size = size * 128 + byte
        offset += 10 + size
        if tag[5] & 0x10:
            if os.pread(fd, 10, offset) != b"3DI" + tag[3:]:
                raise AudioError("invalid_data", "Invalid MP3 ID3v2 footer")
            offset += 10
    if offset == start:
        return

    # A seek/delay header occupies exactly one Layer III packet. Only
    # recognize its signature at the defined offset for this layout.
    header = os.pread(fd, 4, offset)
    if _layer_iii(header):
        hz, count, length = _packet(header)
        if (hz, count) != (rate, channels):
            raise AudioError("invalid_data", f"MP3 rate or channel count changed at byte {offset}")
        if length == start - offset:
            side_info = (17 if count == 1 else 32) if hz >= 32000 else (9 if count == 1 else 17)
            packet = os.pread(fd, length, offset)
            marker = 4 + side_info
            if (packet[marker:marker + 4] in (b"Xing", b"Info")
                    or packet[36:42] == b"VBRI\x00\x01"):
                return
    raise AudioError("invalid_data", f"Unexplained MP3 prefix before packet at byte {start}")


def _check_frames(fd, offset, first_size, rate, channels):
    # FFmpeg can emit a complete block of PCM from a truncated last packet.
    size = os.fstat(fd).st_size
    _check_prefix(fd, offset, rate, channels)
    free_length = None
    while offset < size:
        header = os.pread(fd, 4, offset)
        if header.startswith((b"TAG", b"APET", b"ID3")):
            break
        if not _layer_iii(header):
            raise AudioError("invalid_data", f"Invalid MP3 frame at byte {offset}")
        hz, count, length = _packet(header)
        if (hz, count) != (rate, channels):
            raise AudioError("invalid_data", f"MP3 rate or channel count changed at byte {offset}")
        if length is None:
            # Free-format frames have a fixed unpadded length.
            padding = (header[2] >> 1) & 1
            if free_length is None:
                free_length = first_size - padding
            length = free_length + padding
        offset += length
    if offset > size:
        raise AudioError("invalid_data", "Truncated final MP3 frame")


def _run(tool, args, *, pass_fds=(), stdout=subprocess.PIPE):
    # Never let a host logging preference create reports beside evidence.
    env = os.environ.copy()
    env.pop("FFREPORT", None)
    try:
        result = subprocess.run(
            [tool, *args],
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=subprocess.PIPE,
            pass_fds=pass_fds,
            env=env,
        )
    except (FileNotFoundError, PermissionError) as exc:
        raise AudioError("decoder_unavailable", f"MP3 requires {tool} on PATH: {exc}") from exc
    if result.returncode or result.stderr:
        detail = result.stderr.decode(errors="replace").strip() or f"exit {result.returncode}"
        if "No space left on device" in detail or "Disk quota exceeded" in detail:
            raise AudioError("io_error", f"Cannot store temporary MP3 audio: {detail}")
        raise AudioError("invalid_data", f"{tool} failed on MP3: {detail}")
    return result.stdout


def _probe(fd, source):
    probe = _run(
        "ffprobe",
        [
            "-v", "error", *source, "-select_streams", "a", "-read_intervals", "%+#1",
            "-show_entries", "stream=codec_name,sample_rate,channels:packet=pos,size", "-of", "json",
        ],
        pass_fds=(fd,),
    )
    try:
        result = json.loads(probe)
        (stream,) = result["streams"]
        if stream["codec_name"] != "mp3":
            raise AudioError("unsupported_format", "Expected MPEG Audio Layer III")
        rate = int(stream["sample_rate"])
        channels = stream["channels"]
        start = int(result["packets"][0]["pos"])
        first_size = int(result["packets"][0]["size"])
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        raise AudioError("invalid_data", "Expected one MP3 stream with rate and channels") from exc
    if rate <= 0 or channels not in (1, 2) or start < 0 or first_size < 4:
        raise AudioError("invalid_data", "MP3 requires a positive rate and mono or stereo audio")
    _check_frames(fd, start, first_size, rate, channels)
    return rate, channels


def decode_mp3(file, output):
    # Reopen the already hashed file through its inherited descriptor. Both
    # tools get a seekable input without resolving the caller's path again.
    fd = file.fileno()
    source = ["-protocol_whitelist", "file", "-f", "mp3", "-i", f"/proc/self/fd/{fd}"]
    rate, channels = _probe(fd, source)
    version = _run("ffmpeg", ["-version"]).decode(errors="replace").split()
    if version[:2] != ["ffmpeg", "version"] or len(version) < 3:
        raise AudioError("decoder_unavailable", "Cannot identify FFmpeg version for MP3")
    # Reject midstream rate/layout changes instead of silently converting.
    _run(
        "ffmpeg",
        [
            "-nostdin", "-v", "error", "-xerror", "-err_detect", "explode",
            "-reinit_filter", "0", *source, "-map", "0:a:0", "-f", "f64le", "pipe:1",
        ],
        pass_fds=(fd,),
        stdout=output,
    )
    size = output.tell()
    if not size or size % (8 * channels):
        raise AudioError("invalid_data", "Empty or incomplete MP3 decoder output frame")
    output.seek(0)
    return RawPCM(rate, channels, "f64le", "interleaved"), version[2]
