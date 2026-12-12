import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation import AudioError, RawPCM, open_audio


def chunk(tag, data):
    return tag + struct.pack("<I", len(data)) + data + bytes(len(data) % 2)


def wav(samples, channels=1, bits=16, tag=1, extension=b""):
    stride = channels * (bits // 8)
    fmt = struct.pack("<HHIIHH", tag, channels, 48000, 48000 * stride, stride, bits)
    return chunk(b"RIFF", b"WAVE" + chunk(b"fmt ", fmt + extension) + chunk(b"data", samples))


def extensible(bits, mask, tag):
    return struct.pack("<HHII", 22, bits, mask, tag) + bytes.fromhex("00001000800000aa00389b71")


class RecordingInput(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "recording.bin"

    def assert_rejected(self, code, **options):
        with self.assertRaises(AudioError) as caught:
            with open_audio(self.path, **options):
                self.fail("Invalid recording reached the caller")
        self.assertEqual(caught.exception.code, code)
        return caught.exception.message

    def test_digest_tracks_bytes_at_reused_path(self):
        for marker in (1, 2):
            data = wav(struct.pack("<4h", marker, 23, -84, 0), channels=4)
            self.path.write_bytes(data)
            with open_audio(self.path) as source:
                info = source.metadata
                self.assertEqual(info.path, str(self.path))
                self.assertEqual(info.sha256, hashlib.sha256(data).hexdigest())
                self.assertEqual((info.rate_hz, info.frame_count), (48000, 1))
                self.assertEqual(info.channel_roles, (None,) * 4)
            self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_missing_and_disguised_unsupported_file(self):
        self.path = self.path.with_suffix(".wav")
        self.assert_rejected("io_error")
        data = b"OggS" + bytes(60)
        self.path.write_bytes(data)
        self.assert_rejected("unsupported_format")
        self.assertEqual(self.path.read_bytes(), data)

    def test_replaced_during_use(self):
        self.path.write_bytes(wav(b"\0\0"))
        with self.assertRaises(AudioError) as caught:
            with open_audio(self.path):
                replacement = self.path.with_suffix(".new")
                replacement.write_bytes(wav(b"\1\0"))
                replacement.replace(self.path)
        self.assertEqual(caught.exception.code, "io_error")

    def test_extensible_speaker_order_and_low_bits(self):
        words = [2147483646, 2147483647, -2147483648]
        extension = extensible(32, 0x409, 1)
        self.path.write_bytes(wav(struct.pack("<3i", *words), 3, 32, 0xFFFE, extension))
        with open_audio(self.path) as source:
            self.assertEqual(
                source.metadata.channel_roles, ("front_left", "low_frequency", "side_right")
            )
            self.assertEqual(source._read_native(0, 1).tolist(), [words])

    def test_float_above_unity_and_unknown_mask(self):
        extension = extensible(64, 0, 3)
        value = 1.25 + 2**-40
        self.path.write_bytes(wav(struct.pack("<d", value), 1, 64, 0xFFFE, extension))
        with open_audio(self.path) as source:
            self.assertEqual(source.metadata.channel_roles, (None,))
            self.assertEqual(source._read_native(0, 1).tolist(), [[value]])

    def test_odd_chunk_and_packed_sample_padding(self):
        body = wav(b"\xff\xff\xff", bits=24)[12:]
        self.path.write_bytes(chunk(b"RIFF", b"WAVE" + chunk(b"JUNK", b"x") + body))
        with open_audio(self.path) as source:
            self.assertEqual(source.metadata.frame_count, 1)
            self.assertEqual(source._read_native(0, 1).tolist(), [[-1]])

    def test_invalid_wav(self):
        extension = extensible(16, 1, 1)
        stereo = wav(bytes(12), 2)
        for reason, data in {
            "truncated": stereo[:-1],
            "partial frame": wav(bytes(10), 2),
            "mask": wav(bytes(4), 2, 16, 0xFFFE, extension),
            "two data chunks": chunk(b"RIFF", stereo[8:] + chunk(b"data", bytes(4))),
            "non-finite": wav(struct.pack("<ff", 1.25, float("nan")), bits=32, tag=3),
        }.items():
            with self.subTest(reason=reason):
                self.path.write_bytes(data)
                self.assert_rejected("invalid_data")

    def test_flac_words_and_streaminfo(self):
        self.path = self.path.with_suffix(".wav")
        words = [-8388608, -1, 8388607]
        sf.write(
            self.path, np.array(words, dtype=np.int32) * 256, 44100, format="FLAC", subtype="PCM_24"
        )
        data = self.path.read_bytes()
        for declared in (3, 0, 4, 2):
            with self.subTest(declared=declared):
                # For this tiny fixture only the low byte of the total changes.
                payload = data[:25] + bytes([declared]) + data[26:]
                if declared in (4, 2):
                    # The count check must stand on its own without an MD5.
                    self.path.write_bytes(payload[:26] + bytes(16) + payload[42:])
                    self.assert_rejected("invalid_data")
                    continue
                self.path.write_bytes(payload)
                with open_audio(self.path) as source:
                    info = source.metadata
                    self.assertEqual((info.format, info.precision_bits), ("flac", 24))
                    self.assertEqual((info.rate_hz, info.frame_count), (44100, 3))
                    self.assertEqual(source._read_native(0, 3)[:, 0].tolist(), words)

        # Change only STREAMINFO's rate, leaving the 44.1 kHz frame intact.
        self.path.write_bytes(data[:18] + bytes([data[18] ^ 1]) + data[19:])
        self.assertIn("rate", self.assert_rejected("invalid_data"))

    def test_big_endian_raw_keeps_bytes_and_supplied_clock(self):
        data = bytes.fromhex("8000 0102 ffff 7fff")
        self.path.write_bytes(data)
        for rate in (44100, 48000):
            description = RawPCM(rate, 2, "s16be", "interleaved")
            with open_audio(self.path, raw=description) as source:
                info = source.metadata
                self.assertEqual(info.raw, description)
                self.assertEqual(info.sha256, hashlib.sha256(data).hexdigest())
                self.assertEqual(info.frame_count / info.rate_hz, 2 / rate)
                self.assertEqual(source._read_native(0, 2).tolist(), [[-32768, 258], [-1, 32767]])

    def test_packed_raw_requires_whole_frames(self):
        raw = RawPCM(48000, 2, "s24le", "interleaved")
        data = bytes.fromhex("000080 ffff7f ffffff 030201")
        self.path.write_bytes(data)
        with open_audio(self.path, raw=raw) as source:
            self.assertEqual(
                source._read_native(0, 2).tolist(), [[-8388608, 8388607], [-1, 0x010203]]
            )
        self.path.write_bytes(data[:9])
        self.assert_rejected("invalid_data", raw=raw)

    def test_raw_needs_explicit_interpretation(self):
        self.path = self.path.with_name("48000.pcm")
        self.path.write_bytes(bytes(8))
        self.assertIn("RawPCM", self.assert_rejected("unsupported_format"))
        for field, raw in (
            ("rate_hz", RawPCM(channels=2, format="s16le", layout="interleaved")),
            ("channels", RawPCM(48000, True, "s16le", "interleaved")),
            ("format", RawPCM(48000, 2, "s16", "interleaved")),
            ("layout", RawPCM(48000, 2, "s16le", "planar")),
        ):
            with self.subTest(field=field):
                self.assertIn(field, self.assert_rejected("invalid_raw", raw=raw))

    def test_raw_cannot_override_a_container(self):
        data = wav(bytes(4))
        self.path.write_bytes(data)
        self.assert_rejected("invalid_raw", raw=RawPCM(48000, 2, "s16le", "interleaved"))
        self.assertEqual(self.path.read_bytes(), data)
