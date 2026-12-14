from dataclasses import replace
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf
import zstandard as zstd

from audio_investigation import AudioError, RawPCM, analyze, detect_events, open_audio, render


def chunk(tag, data):
    return tag + struct.pack("<I", len(data)) + data + bytes(len(data) % 2)


def wav(samples, channels=1, bits=16, tag=1, extension=b""):
    stride = channels * (bits // 8)
    fmt = struct.pack("<HHIIHH", tag, channels, 48000, 48000 * stride, stride, bits)
    return chunk(b"RIFF", b"WAVE" + chunk(b"fmt ", fmt + extension) + chunk(b"data", samples))


def extensible(bits, mask, tag):
    return struct.pack("<HHII", 22, bits, mask, tag) + bytes.fromhex("00001000800000aa00389b71")


def mp3(rate=48000, channels=1, *, cbr=False):
    return subprocess.check_output([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=f=850:d=1.1:r={rate}",
        "-ac", str(channels), "-c:a", "libmp3lame", *(("-b:a", "128k") if cbr else ("-q:a", "2")),
        "-write_xing", "0", "-id3v2_version", "0", "-f", "mp3", "pipe:1",
    ])


requires_mp3 = unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "MP3 tools")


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

    def track_temporary_files(self):
        created = []
        temporary_file = tempfile.TemporaryFile

        def track(*args, **kwargs):
            file = temporary_file(*args, **kwargs)
            created.append(file)
            return file

        self.enterContext(patch("tempfile.TemporaryFile", track))
        return created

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
            window = source.select()
            self.assertEqual(window.native.tolist(), [words])
            samples = window.samples
            self.assertEqual(samples.dtype, np.float64)
            self.assertEqual(samples.tolist(), [[1 - 2**-30, 1 - 2**-31, -1.0]])
            channels = analyze(source.select(channels=[2, 1, 0])).summary()["channels"]
            self.assertEqual(
                [c["role"] for c in channels], ["side_right", "low_frequency", "front_left"]
            )
            self.assertEqual([c["peak_fs"] for c in channels], [1, 1 - 2**-31, 1 - 2**-30])
            endpoints = [c["limits"]["native_endpoints"] for c in channels]
            self.assertEqual([e["upper_count"] for e in endpoints], [0, 1, 0])
            self.assertEqual([e["lower_count"] for e in endpoints], [1, 0, 0])
            copy = render(source.select(channels=[2, 0]), self.path.with_suffix(".wav"))
            inputs = copy["operations"][0]["outputs"][0]
            self.assertEqual([item["role"] for item in inputs], ["side_right", "front_left"])

    def test_loudness_distinguishes_ambiguous_backs_from_excluded_lfe(self):
        samples = struct.pack("<6h", 0, 0, 0, 16384, 0, 0)
        self.path.write_bytes(wav(samples, 6, 16, 0xFFFE, extensible(16, 0x3F, 1)))
        with open_audio(self.path) as source:
            programme = analyze(source.select()).summary()["loudness"]
            fronts = analyze(source.select(channels=[0, 1, 2])).summary()["loudness"]
            lfe = analyze(source.select(channels=[3])).summary()
            for index, weight in ((3, 1), (0, 1.41), (4, 0)):
                with self.subTest(index=index), self.assertRaises(AudioError) as caught:
                    analyze(source.select(channels=[index]), loudness_weights=[(index, weight)])
                self.assertEqual(caught.exception.code, "invalid_analysis")
        self.assertEqual(programme["integrated_lufs_reason"], "missing_assignment")
        self.assertEqual(programme["unresolved_indices"], [4, 5])
        self.assertEqual(fronts["integrated_lufs_reason"], "too_short")
        self.assertEqual(lfe["channels"][0]["rms_fs"], 0.5)
        self.assertEqual(lfe["loudness"]["integrated_lufs_reason"], "all_excluded")
        self.assertTrue(lfe["loudness"]["channels"][0]["excluded"])

    def test_explicit_surrounds_match_side_layout_without_changing_back_roles(self):
        samples = np.zeros((19200, 6), dtype="<i2")
        samples[:, 4:] = np.tile([0, 16384, 0, -16384], 4800)[:, None]
        assignments = list(enumerate([1, 1, 1, 0, 1.41, 1.41]))
        self.path.write_bytes(wav(samples.tobytes(), 6, 16, 0xFFFE, extensible(16, 0x3F, 1)))
        with open_audio(self.path) as source:
            back = analyze(source.select(), loudness_weights=assignments).summary()
        self.path.write_bytes(wav(samples.tobytes(), 6, 16, 0xFFFE, extensible(16, 0x60F, 1)))
        with open_audio(self.path) as source:
            side = analyze(source.select()).summary()["loudness"]
        self.assertEqual(back["input"]["source"]["channel_roles"][4:], ["back_left", "back_right"])
        self.assertEqual([c["power_weight"] for c in side["channels"][4:]], [1.41, 1.41])
        self.assertAlmostEqual(
            back["loudness"]["integrated_lufs"], side["integrated_lufs"], delta=1e-6
        )

    def test_reordered_71_keeps_rear_context_and_excludes_lfe_only_from_loudness(self):
        tone = np.tile([0, 1, 0, -1], 6000)
        samples = tone[:, None] * np.array([16384, 0, 0, 24576, 16384, 4096, 16384, 0])

        def programme():
            header = extensible(16, 0x63F, 1)
            self.path.write_bytes(wav(samples.astype("<i2").tobytes(), 8, 16, 0xFFFE, header))
            return open_audio(self.path)

        with programme() as source:
            mix = analyze(source.select(channels=[3, 6, 5, 0])).summary()
            rear = analyze(source.select(channels=[4])).summary()["loudness"]
            side = analyze(source.select(channels=[6])).summary()["loudness"]
        self.assertAlmostEqual(
            side["integrated_lufs"] - rear["integrated_lufs"], 10 * math.log10(1.41), delta=1e-6
        )
        level = mix["loudness"]["integrated_lufs"]
        self.assertAlmostEqual(
            level - rear["integrated_lufs"], 10 * math.log10(1 + 1.41 + 1 / 16), delta=1e-6
        )
        samples[:, 3] = 0
        with programme() as source:
            changed = analyze(source.select(channels=[0, 5, 6, 3])).summary()
        self.assertEqual(mix["channels"][0]["peak_fs"], 0.75)
        self.assertEqual(changed["channels"][3]["peak_fs"], 0)
        self.assertAlmostEqual(changed["loudness"]["integrated_lufs"], level, delta=1e-6)

    def test_float_above_unity_and_unknown_mask(self):
        extension = extensible(64, 0, 3)
        value = 1.25 + 2**-40
        self.path.write_bytes(wav(struct.pack("<d", value), 1, 64, 0xFFFE, extension))
        with open_audio(self.path) as source:
            self.assertEqual(source.metadata.channel_roles, (None,))
            window = source.select()
            self.assertEqual(window.native.tolist(), [[value]])
            self.assertEqual(window.samples.tolist(), [[value]])

    def test_last_mono_frame_widens_float_without_clipping(self):
        self.path.write_bytes(wav(struct.pack("<3f", 0.25, 0.5, 1.25), bits=32, tag=3))
        with open_audio(self.path) as source:
            window = source.select(start_frame=2)
            native, samples = window.native, window.samples
            self.assertEqual(native.dtype, np.float32)
            self.assertEqual(samples.dtype, np.float64)
            self.assertEqual(native.tolist(), [[1.25]])
            self.assertEqual(samples.tolist(), [[1.25]])

    def test_odd_chunk_and_packed_sample_padding(self):
        body = wav(b"\xff\xff\xff", bits=24)[12:]
        self.path.write_bytes(chunk(b"RIFF", b"WAVE" + chunk(b"JUNK", b"x") + body))
        with open_audio(self.path) as source:
            self.assertEqual(source.metadata.frame_count, 1)
            self.assertEqual(source.select().native.tolist(), [[-1]])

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
                    window = source.select()
                    self.assertEqual(window.native[:, 0].tolist(), words)
                    self.assertEqual(window.samples[:, 0].tolist(), [-1, -2**-23, 1 - 2**-23])

        # Change only STREAMINFO's rate, leaving the 44.1 kHz frame intact.
        self.path.write_bytes(data[:18] + bytes([data[18] ^ 1]) + data[19:])
        self.assertIn("rate", self.assert_rejected("invalid_data"))

    def test_flac_checks_the_clock_beyond_the_first_frame_even_with_matching_pcm_md5(self):
        # Three constant blocks of 4096 mono zeros. Both middle frames have
        # valid header and frame CRCs, and decode to the same PCM words.
        prefix = bytes.fromhex(
            "664c6143 80000022 10001000 00000b00000b 0bb800f000003000 "
            "91ff0dac5df86e798bfef5e573536b08 fff8ca08002800000006bb"
        )
        suffix = bytes.fromhex("fff8ca080226000000de4b")
        inherited = bytes.fromhex("fff8c00001000000006c66")
        self.path.write_bytes(prefix + inherited + suffix)
        with open_audio(self.path) as source:
            self.assertEqual((source.metadata.rate_hz, source.metadata.frame_count), (48000, 12288))
        other_clock = bytes.fromhex("fff8c90801920000004dc5")
        self.path.write_bytes(prefix + other_clock + suffix)
        self.assertIn("rate", self.assert_rejected("invalid_data"))

    def test_flac_follows_subframes_across_stereo_coding_changes_and_embedded_sync(self):
        # Independent noise, then strongly correlated channels with coded
        # residuals. The verbatim portion contains a false frame header.
        words = np.random.default_rng(42).integers(-32768, 32768, (24000, 2), dtype=np.int16)
        words[20:23, 0] = [-8, -14072, 0]  # ff f8 c9 08 00 00
        words[16384:, 0] = np.arange(7616) + np.arange(7616) % 17
        words[16384:, 1] = words[16384:, 0] + 1
        sf.write(self.path, words, 48000, format="FLAC", subtype="PCM_16")
        with open_audio(self.path) as source:
            np.testing.assert_array_equal(source.select().native, words)

    def test_big_endian_raw_keeps_bytes_and_supplied_clock(self):
        data = bytes.fromhex("8000 0102 ffff 7fff")
        self.path.write_bytes(data)
        for rate in (44100, 48000):
            description = RawPCM(rate, 2, "s16be", "interleaved")
            with open_audio(self.path, raw=description) as source:
                info = source.metadata
                self.assertEqual(info.raw, description)
                self.assertEqual(info.sha256, hashlib.sha256(data).hexdigest())
                window = source.select()
                summary = window.summary()
                self.assertEqual(summary["selection"]["stop_seconds"], 2 / rate)
                self.assertEqual(summary["source"]["raw"]["rate_hz"], rate)
                self.assertEqual(window.native.tolist(), [[-32768, 258], [-1, 32767]])
                self.assertEqual(
                    window.samples.tolist(), [[-1, 258 / 32768], [-1 / 32768, 32767 / 32768]]
                )

    def test_crop_and_reorder_preserve_source_coordinates(self):
        markers = [[10, 11, 12], [20, 21, 22], [30, 31, 32], [40, 41, 42]]
        data = wav(bytes(480 * 6) + np.array(markers, dtype="<i2").tobytes(), channels=3)
        self.path.write_bytes(data)
        with open_audio(self.path) as source:
            window = source.select(start_frame=np.int64(480), stop_frame=483, channels=[2, 0])
            summary = window.summary()
            native, samples = window.native, window.samples
            full = source.select()
            self.assertEqual(full.native[480:].tolist(), markers)
            self.assertEqual([step["op"] for step in full.summary()["operations"]], ["decode"])

        expected = [[12, 10], [22, 20], [32, 30]]
        self.assertEqual(native.tolist(), expected)
        np.testing.assert_array_equal(samples, np.array(expected) / 32768)
        self.assertEqual((window.start_frame + 1, window.channels[0]), (481, 2))
        self.assertEqual((window.start_frame + 2, window.channels[1]), (482, 0))
        self.assertEqual(json.loads(json.dumps(summary, allow_nan=False)), summary)
        self.assertEqual(summary["source"]["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(summary["source"]["channel_indices"], [0, 1, 2])
        self.assertEqual(summary["source"]["frame_count"], 484)
        selected = summary["selection"]
        self.assertEqual((selected["start_frame"], selected["stop_frame"]), (480, 483))
        self.assertEqual(selected["frame_count"], 3)
        self.assertEqual(selected["channels"], [2, 0])
        self.assertEqual((selected["start_seconds"], selected["stop_seconds"]), (0.01, 483 / 48000))
        self.assertEqual(summary["units"]["full_scale_reference"], 32768)
        decode, crop, reorder = summary["operations"]
        self.assertEqual((decode["op"], decode["format"]), ("decode", "wav"))
        self.assertEqual(crop, {"op": "crop", "start_frame": 480, "stop_frame": 483})
        self.assertEqual(reorder, {"op": "select_channels", "channels": [2, 0]})

    def test_block_reads_bound_stored_samples_and_preserve_the_crop(self):
        frames = np.arange(24000, dtype=np.int32)
        words = np.column_stack((frames, frames + 100000, -frames - 1))
        self.path.write_bytes(words.astype(">i4").tobytes())
        raw = RawPCM(48000, 3, "s32be", "interleaved")
        with open_audio(self.path, raw=raw) as source:
            for channels in ([2, 0], [0]):
                window = source.select(7, 23999, channels)
                with patch.object(source._decoder, "read", wraps=source._decoder.read) as read:
                    native, samples = zip(*window._blocks())
                sizes = [call.args[0] for call in read.call_args_list]
                self.assertEqual(sum(sizes), 23999 - 7)
                self.assertLessEqual(max(sizes) * 3, 65536)
                expected = words[7:23999, channels]
                np.testing.assert_array_equal(np.concatenate(native), expected)
                np.testing.assert_array_equal(np.concatenate(samples), expected / 2**31)

    def test_invalid_selection_fails_before_read(self):
        self.path.write_bytes(wav(bytes(12), channels=2))
        with open_audio(self.path) as source:
            for options, detail in (
                ({"start_frame": -1}, "[0, 3)"),
                ({"start_frame": 1, "stop_frame": 1}, "nonempty"),
                ({"stop_frame": 4}, "[0, 3)"),
                ({"stop_frame": 2.0}, "stop_frame"),
                ({"start_frame": True}, "start_frame"),
                ({"channels": []}, "at least one"),
                ({"channels": [0, -1]}, "-1"),
                ({"channels": [0, 2]}, "[0, 2)"),
                ({"channels": [1, 1]}, "Duplicate channel 1"),
                ({"channels": [0.5]}, "integer"),
                ({"channels": 1}, "channel indices"),
            ):
                with self.subTest(options=options):
                    with self.assertRaises(AudioError) as caught:
                        source.select(**options)
                    self.assertEqual(caught.exception.code, "invalid_selection")
                    self.assertIn(detail, caught.exception.message)

    def test_replaced_selection_validates_and_freezes_its_coordinates(self):
        self.path.write_bytes(wav(bytes(12), channels=2))
        with open_audio(self.path) as source:
            view = source.select()
            with self.assertRaisesRegex(AudioError, "Duplicate channel"):
                replace(view, channels=(1, 1))
            with self.assertRaisesRegex(AudioError, "outside"):
                replace(view, channels=(-1,))
            with self.assertRaisesRegex(AudioError, "nonempty"):
                replace(view, stop_frame=0)
            channels = [1]
            solo = replace(view, channels=channels)
            channels.append(1)
            self.assertEqual(solo.channels, (1,))

    def test_packed_raw_requires_whole_frames(self):
        raw = RawPCM(48000, 2, "s24le", "interleaved")
        data = bytes.fromhex("000080 ffff7f ffffff 030201")
        self.path.write_bytes(data)
        with open_audio(self.path, raw=raw) as source:
            self.assertEqual(
                source.select().native.tolist(), [[-8388608, 8388607], [-1, 0x010203]]
            )
            window = source.select(channels=[1])
            self.assertEqual(window.native.tolist(), [[8388607], [0x010203]])
            self.assertEqual(window.samples.tolist(), [[1 - 2**-23], [0x010203 / 8388608]])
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

    def test_isolated_mp3_sync_word_does_not_override_explicit_pcm(self):
        data = bytes.fromhex("ff fb 90 00") + bytes(4092)
        raw = RawPCM(48000, 2, "s16le", "interleaved")
        self.path.write_bytes(data)
        with open_audio(self.path, raw=raw) as source:
            self.assertEqual(source.select(0, 1).native.tolist(), [[-1025, 144]])
            self.assertEqual(source.metadata.frame_count, 1024)
        # A second header at the predicted packet boundary is ambiguous.
        self.path.write_bytes(data[:417] + data[:4] + data[421:])
        self.assert_rejected("invalid_raw", raw=raw)

    def test_wrapped_lossless_uses_inner_coordinates_and_outer_identity(self):
        words = np.array([[1, 2], [-3, 4], [5, -6]], dtype="<i2")
        sf.write(self.path, words, 44100, format="FLAC")
        raw = RawPCM(32000, 2, "s16be", "interleaved")
        for payload, description in (
            (self.path.read_bytes(), None),
            (wav(words.tobytes(), channels=2), None),
            # Cross input chunks and the decoder's file buffering boundary.
            (words.astype(">i2").tobytes() + np.arange(131072, dtype=">i2").tobytes(), raw),
        ):
            with self.subTest(header=payload[:4]):
                self.path.write_bytes(payload)
                with open_audio(self.path, raw=description) as direct:
                    reference = direct.select(1, 3, [1, 0])
                    samples = reference.samples
                    native = reference.native
                wrapped = zstd.ZstdCompressor(write_content_size=False).compress(payload)
                self.path.write_bytes(wrapped)
                with open_audio(self.path, raw=description) as source:
                    window = source.select(1, 3, [1, 0])
                    np.testing.assert_array_equal(window.native, native)
                    np.testing.assert_array_equal(window.samples, samples)
                    summary = window.summary()
                    if description is raw:
                        copy = render(window, self.path.with_suffix(".wav"))
                        self.assertEqual(copy["input"], summary)
                        result = analyze(window)
                expected = reference.summary()
                expected["source"].update(
                    wrapper="zstandard", sha256=hashlib.sha256(wrapped).hexdigest()
                )
                expected["operations"].insert(0, {"op": "unwrap", "wrapper": "zstandard"})
                self.assertEqual(summary, expected)
                if description is raw:
                    measured = result.summary()
                    self.assertEqual(measured["input"], expected)
                    self.assertEqual(measured["selected_duration_seconds"], 2 / 32000)
                    self.assertEqual(
                        [c["peak_fs"] for c in measured["channels"]], [6 / 32768, 5 / 32768]
                    )
                self.assertEqual(self.path.read_bytes(), wrapped)

    def test_wrapper_failures_discard_expansion(self):
        compress = zstd.ZstdCompressor(write_checksum=True).compress
        frame = compress(wav(bytes(8)))
        created = self.track_temporary_files()
        for reason, data, code in (
            ("missing checksum", frame[:-1], "invalid_data"),
            ("checksum mismatch", frame[:-1] + bytes([frame[-1] ^ 1]), "invalid_data"),
            ("trailing byte", frame + b"x", "invalid_data"),
            ("extra frame", frame + frame, "invalid_data"),
            ("nested", compress(frame), "invalid_data"),
            ("wrapped MP3", compress(b"ID3" + bytes(32)), "unsupported_format"),
            ("truncated WAV", compress(wav(bytes(8))[:-1]), "invalid_data"),
        ):
            with self.subTest(reason=reason):
                self.path.write_bytes(data)
                created.clear()
                message = self.assert_rejected(code)
                if reason not in ("wrapped MP3", "truncated WAV"):
                    self.assertIn("Zstandard", message)
                self.assertTrue(created)
                self.assertTrue(all(file.closed for file in created))
                self.assertEqual(self.path.read_bytes(), data)
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    @requires_mp3
    def test_mp3_window_uses_sequential_decode_without_xing(self):
        # Repeat a complete stream without a duration tag. After the first
        # pass the decoder has the same history at each subsequent join.
        data = mp3() * 3
        self.path.write_bytes(data)
        linear = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", self.path, "-f", "f64le", "pipe:1",
        ])
        expected = np.frombuffer(linear, dtype="<f8").reshape(-1, 1)
        version = subprocess.check_output(["ffmpeg", "-version"], text=True).split()[2]
        start = len(expected) - 4096
        created = self.track_temporary_files()
        with open_audio(self.path) as source:
            self.assertEqual(source.metadata.frame_count, len(expected))
            window = source.select(start_frame=start)
            np.testing.assert_array_equal(window.samples, expected[start:])
            self.assertIsNone(window.native)
            copy = render(window, self.path.with_suffix(".wav"), band_hz=(600, 1100), shift_hz=500)
            summary = window.summary()
            self.assertEqual(copy["input"], summary)
            result = analyze(window)
            length = len(expected) // 3
            repeated = source.select(length)
            scan = detect_events(repeated, repeat_frames=[length]).summary()
            self.assertEqual(scan["input"], repeated.summary())
            match, = [h for h in scan["findings"]["candidates"] if h["category"] == "repeat"]
            self.assertEqual(match["anchor_frame"], 2 * length)
            self.assertEqual(match["evidence"]["comparison"], "decoded_values_only")
            with self.assertRaises(AudioError) as caught:
                detect_events(window, counter_channel=0)
            self.assertEqual(caught.exception.code, "invalid_analysis")
        self.assertTrue(created and all(file.closed for file in created))
        measured = result.summary()
        self.assertEqual(measured["input"], summary)
        self.assertEqual(measured["source_duration_seconds"], len(expected) / 48000)
        self.assertEqual(measured["selected_duration_seconds"], 4096 / 48000)
        self.assertEqual(measured["channels"][0]["peak_fs"], np.abs(expected[start:]).max())
        limits = measured["channels"][0]["limits"]
        self.assertIsNone(limits["native_endpoints"])
        self.assertEqual((limits["at_unity_count"], limits["above_unity_count"]), (0, 0))
        self.assertEqual(self.path.read_bytes(), data)
        info = summary["source"]
        self.assertEqual(info["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual((info["format"], info["timeline"]), ("mp3", "decoded"))
        self.assertEqual((info["decoder"], info["decoder_version"]), ("FFmpeg", version))
        self.assertTrue(info["lossy"])
        self.assertFalse(summary["units"]["native_available"])
        self.assertEqual(summary["selection"]["start_seconds"], start / 48000)
        self.assertIn("delay", " ".join(summary["limitations"]))
        self.assertIn("padding", " ".join(summary["limitations"]))

    def test_mp3_tools_required_only_for_mp3(self):
        with patch.dict(os.environ, PATH=str(self.path.parent)):
            self.path.write_bytes(b"ID3" + bytes(32))
            self.assertIn("ffprobe", self.assert_rejected("decoder_unavailable"))
            self.path.write_bytes(wav(bytes(4)))
            with open_audio(self.path) as source:
                self.assertEqual(source.select().native.tolist(), [[0], [0]])

    @requires_mp3
    def test_mp3_incomplete_input_and_layout_change(self):
        mono = mp3()
        self.path.write_bytes(mono[:-1])
        self.assertIn("Truncated", self.assert_rejected("invalid_data"))
        self.path.write_bytes(mono + mp3(channels=2))
        self.assertIn("channel", self.assert_rejected("invalid_data"))
        # FFprobe may start at the suffix, skipping the whole first packet.
        self.path.write_bytes(mp3(rate=44100, cbr=True)[:417] + mono)
        self.assert_rejected("invalid_data")

    @requires_mp3
    def test_tagged_gapless_mp3_keeps_the_decoder_timeline(self):
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=850:d=0.1:r=48000",
            "-metadata", "title=example", "-c:a", "libmp3lame", "-f", "mp3", self.path,
        ], check=True)
        with open_audio(self.path) as source:
            self.assertEqual((source.metadata.rate_hz, source.metadata.frame_count), (48000, 4800))

    @requires_mp3
    def test_mp3_decoder_failures_discard_output(self):
        data = mp3(rate=22050, channels=2)
        self.path.write_bytes(data)
        directory = self.path.parent
        (directory / "ffprobe").symlink_to(shutil.which("ffprobe"))
        executable = directory / "ffmpeg"
        created = self.track_temporary_files()
        with patch.dict(os.environ, PATH=str(directory)):
            self.assertIn("ffmpeg", self.assert_rejected("decoder_unavailable"))
            for status, output, detail in (
                (1, "1234567890123456", "exit 1"),  # whole stereo frame despite failure
                (0, "12345678", "incomplete"),       # only one channel
            ):
                with self.subTest(status=status):
                    executable.write_text(
                        "#!/bin/sh\n"
                        'if [ "$1" = -version ]; then echo "ffmpeg version test"; exit 0; fi\n'
                        f"printf '{output}'\nexit {status}\n"
                    )
                    executable.chmod(0o700)
                    created.clear()
                    self.assertIn(detail, self.assert_rejected("invalid_data"))
                    self.assertTrue(created and all(file.closed for file in created))
                    self.assertEqual(self.path.read_bytes(), data)
