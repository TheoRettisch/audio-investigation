"""Walk native FLAC frame boundaries independently of libsndfile's stream properties.

RFC 9639 section 9. Skip the encoded subframes without reconstructing PCM.
Sync patterns may occur inside them. SoundFile still handles the actual decode.
"""

from ._formats import AudioError, StreamInfo


class _Bits:
    """Bounded, MSB-first cursor over a file, including unaligned subframes."""

    def __init__(self, file):
        self.file = file
        self.data = ""
        self.pos = 0

    def available(self, width=1):
        while self.pos + width > len(self.data):
            block = self.file.read(65536)
            if not block:
                if self.pos == len(self.data) and width == 1:
                    return False
                raise AudioError("invalid_data", "Truncated FLAC frame")
            # Expand a bounded chunk once, so unary codes can use a native
            # string search even when their first bit is not byte-aligned.
            consumed = min(self.pos // 8 * 8, len(self.data))
            rest = self.data[consumed:]
            self.pos -= consumed
            self.data = rest + format(int.from_bytes(block, "big"), f"0{8 * len(block)}b")
        return True

    def read(self, width):
        if not self.available(width):
            raise AudioError("invalid_data", "Truncated FLAC frame")
        self.pos += width
        return int(self.data[self.pos - width:self.pos], 2)

    def unary(self):
        zeros = 0
        while self.available():
            end = self.data.find("1", self.pos)
            if end >= 0:
                zeros += end - self.pos
                self.pos = end + 1
                return zeros
            zeros += len(self.data) - self.pos
            self.pos = len(self.data)
        raise AudioError("invalid_data", "Incomplete FLAC unary code")


def _residual(stream, size, order):
    width = 4 + stream.read(2)
    partitions = 1 << stream.read(4)
    count, remainder = divmod(size, partitions)
    if width > 5 or remainder or count <= order:
        raise AudioError("invalid_data", "Invalid FLAC residual partitions")
    for i in range(partitions):
        samples = count if i else count - order
        parameter = stream.read(width)
        if parameter == (1 << width) - 1:
            sample_bits = stream.read(5)
            stream.pos += sample_bits * samples
        else:
            for _ in range(samples):
                stream.unary()
                stream.pos += parameter


def _subframe(stream, size, bits):
    kind = stream.read(7)  # Includes the mandatory leading zero.
    if stream.read(1):
        bits -= stream.unary() + 1
    if bits < 1:
        raise AudioError("invalid_data", "Invalid FLAC wasted bits")
    if kind in (0, 1):  # Constant or verbatim
        stream.pos += bits if kind == 0 else size * bits
        return
    if 8 <= kind <= 12:
        order = kind - 8
    elif 32 <= kind <= 63:
        order = kind - 31
    else:
        raise AudioError("invalid_data", "Reserved FLAC subframe type")
    stream.pos += bits * order  # Predictor warm-up samples
    if kind >= 32:
        precision = stream.read(4) + 1
        if precision == 16:
            raise AudioError("invalid_data", "Reserved FLAC coefficient precision")
        stream.pos += 5 + precision * order
    _residual(stream, size, order)


def _block_size(stream, code):
    if code == 0:
        raise AudioError("invalid_data", "Reserved FLAC block size")
    if code == 1:
        return 192
    if code <= 5:
        return 576 << (code - 2)
    if code <= 7:
        return stream.read(8 if code == 6 else 16) + 1
    return 256 << (code - 8)


def _check_frames(file, rate, channels, bits):
    rates = (rate, 88200, 176400, 192000, 8000, 16000, 22050, 24000, 32000, 44100, 48000, 96000)
    stream = _Bits(file)
    first = True
    while stream.available():
        if stream.read(16) not in (0xfff8, 0xfff9):
            raise AudioError("invalid_data", "Invalid FLAC frame sync")
        block_code, rate_code = stream.read(4), stream.read(4)
        assignment, depth = stream.read(4), stream.read(3)
        if stream.read(1) or assignment > 10 or (assignment + 1 if assignment < 8 else 2) != channels:
            raise AudioError("invalid_data", "FLAC channel assignment disagrees with STREAMINFO")
        if depth and depth != (4 if bits == 16 else 6):
            raise AudioError("invalid_data", "FLAC sample width disagrees with STREAMINFO")

        # UTF-8-like coded frame/sample number precedes both optional fields.
        lead = stream.read(8)
        if first and lead:
            raise AudioError("invalid_data", "Invalid first FLAC frame number")
        first = False
        if lead >= 128:
            length = 8 - (lead ^ 255).bit_length()
            if not 2 <= length <= 7 or any(stream.read(8) >> 6 != 2 for _ in range(length - 1)):
                raise AudioError("invalid_data", "Invalid FLAC coded number")
        size = _block_size(stream, block_code)
        if rate_code < 12:
            frame_rate = rates[rate_code]
        elif rate_code < 15:
            frame_rate = stream.read(8 if rate_code == 12 else 16) * (1000, 1, 10)[rate_code - 12]
        else:
            raise AudioError("invalid_data", "Reserved FLAC rate code")
        if frame_rate != rate:
            raise AudioError("invalid_data", "FLAC sample rate disagrees with STREAMINFO")

        stream.pos += 8  # Header CRC
        for index in range(channels):
            # In decorrelated stereo the difference channel needs one extra bit.
            side = (assignment == 9 and index == 0) or (assignment in (8, 10) and index == 1)
            _subframe(stream, size, bits + side)
        stream.pos += -stream.pos % 8 + 16  # Byte padding and frame CRC
    if first:
        raise AudioError("invalid_data", "Missing first FLAC frame")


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
    last_metadata = header[0] & 0x80
    while not last_metadata:
        block = file.read(4)
        if len(block) != 4 or block[0] & 0x7F in (0, 127):
            raise AudioError("invalid_data", "Invalid FLAC metadata block")
        last_metadata = block[0] & 0x80
        file.seek(int.from_bytes(block[1:], "big"), 1)

    _check_frames(file, rate, channels, bits)
    md5 = header[22:38]
    return StreamInfo(
        "FLAC", f"s{bits}", bits, rate, channels, frames or None, pcm_md5=md5 if any(md5) else None
    )
