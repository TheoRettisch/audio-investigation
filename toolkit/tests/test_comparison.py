import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation import AudioError, RawPCM, compare, open_audio


class RecordingComparison(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.a = Path(directory.name) / "a.wav"
        self.b = self.a.with_name("b.pcm")

    def test_reordered_crops_bind_source_indices_and_raw_interpretation(self):
        words = np.array([
            [32767, 0, 32767, 0],
            [0, 0, 16384, -32768],
            [8192, 0, -16384, 0],
        ], dtype="<i2")
        sf.write(self.a, words, 48000, subtype="PCM_16")
        self.b.write_bytes(np.array([
            [32767, 32767], [32767, 32767], [-8192, 0], [8192, 8192], [32767, 32767],
        ], dtype=">i2").tobytes())
        raw = RawPCM(48000, 2, "s16be", "interleaved")
        digests = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.a, self.b)]
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            a = left.select(1, 3, [2, 0, 3])
            b = right.select(2, 4, [1, 0])
            result = compare(a, b, pairs=[(2, 0), (0, 1)])
            reordered = compare(a, b, pairs=[(0, 1), (2, 0)])

        snapshot = result.summary()
        snapshot["inputs"]["b"]["input"]["source"]["raw"].clear()
        snapshot["views"]["original"]["pairs"].clear()
        summary = result.summary()
        self.assertEqual(json.loads(json.dumps(summary, allow_nan=False)), summary)
        self.assertNotEqual(summary["comparison_id"], reordered.summary()["comparison_id"])
        self.assertEqual(set(self.a.parent.iterdir()), {self.a, self.b})
        self.assertEqual([hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.a, self.b)], digests)
        inputs = summary["inputs"]
        self.assertEqual([inputs[s]["input"]["source"]["sha256"] for s in ("a", "b")], digests)
        self.assertEqual(inputs["b"]["input"]["source"]["raw"]["format"], "s16be")
        self.assertEqual(inputs["a"]["input"]["selection"]["channels"], [2, 0, 3])
        self.assertEqual(inputs["b"]["input"]["selection"]["channels"], [1, 0])
        settings = summary["settings"]
        self.assertEqual([p["source_indices"] for p in settings["pairs"]], [[2, 0], [0, 1]])
        self.assertEqual(settings["unpaired_channels"], {"a": [3], "b": []})
        original = summary["views"]["original"]
        unmapped = original["full"]["a"]["channels"][2]
        self.assertEqual((unmapped["source_index"], unmapped["peak_fs"]), (3, 1))
        inverted, identical = original["pairs"]
        self.assertEqual(inverted["source_indices"], [2, 0])
        self.assertAlmostEqual(inverted["correlation"], -1)
        self.assertAlmostEqual(inverted["rms_difference_db"], 20 * math.log10(2))
        self.assertEqual(inverted["residual"]["extremum"], {
            "signed_fs": 0.75, "a_frames": [1, 2], "b_frames": [2, 3],
        })
        self.assertEqual(identical["residual"]["rms_fs"], 0)
        self.assertIsNone(identical["residual"]["peak_dbfs"])
        self.assertIsNone(identical["residual"]["extremum"])

    def test_tail_affects_only_full_levels_and_dc_survives_correlation(self):
        # Different stored widths force different decoder block limits.
        a = np.tile([0.25, -0.25], 24000)
        b = np.zeros((60000, 2), dtype=">i2")
        b[:48000, 1] = (a + 0.125) * 32768
        b[-1, 1] = -32768
        sf.write(self.a, a, 48000, subtype="DOUBLE")
        self.b.write_bytes(b.tobytes())
        raw = RawPCM(48000, 2, "s16be", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            original = compare(left.select(), right.select(channels=[1])).summary()["views"]["original"]
            control = compare(left.select(), right.select(0, 48000, [1])).summary()["views"]["original"]
        self.assertEqual(original["pairs"], control["pairs"])
        self.assertEqual(original["support"]["b"]["unmatched_suffix_frames"], [48000, 60000])
        self.assertEqual(original["support"]["b"]["paired_frames"], [0, 48000])
        full = original["full"]["b"]["channels"][0]
        self.assertEqual(full["limits"]["native_endpoints"]["lower_count"], 1)
        self.assertEqual((full["sample_count"], full["peak_fs"], full["zero_count"]), (60000, 1, 11999))
        self.assertEqual(full["dc_fs"], (48000 * 0.125 - 1) / 60000)
        pair, = original["pairs"]
        self.assertEqual(pair["pair_count"], 48000)
        self.assertAlmostEqual(pair["correlation"], 1)
        self.assertEqual(pair["residual"]["rms_fs"], 0.125)
        self.assertEqual(pair["residual"]["extremum"]["signed_fs"], -0.125)

    def test_silent_and_constant_whole_recordings(self):
        sf.write(self.a, [0., 0.], 48000)
        self.b.write_bytes(bytes.fromhex("1000 1000"))
        raw = RawPCM(48000, 1, "s16be", "interleaved")
        with open_audio(self.a) as left, open_audio(self.b, raw=raw) as right:
            result = compare(left.select(), right.select())
        pair, = result.summary()["views"]["original"]["pairs"]
        self.assertEqual((pair["a"]["rms_fs"], pair["b"]["rms_fs"]), (0, 0.125))
        self.assertEqual(pair["rms_difference_db_reason"], "zero_amplitude")
        self.assertEqual(pair["correlation_reason"], "zero_variance")
        self.assertEqual(pair["polarity_reason"], "zero_variance")
        self.assertEqual(pair["residual"]["peak_fs"], 0.125)

    def test_clock_changes_identity_and_elapsed_coverage_without_pairing_rows(self):
        sf.write(self.a, [0.25] * 44100, 44100)
        self.b.write_bytes(bytes.fromhex("1000") * 48000)
        with open_audio(self.a) as left:
            def measure(rate):
                raw = RawPCM(rate, 1, "s16be", "interleaved")
                with open_audio(self.b, raw=raw) as right:
                    return compare(left.select(), right.select()).summary()

            native = measure(48000)
            changed = measure(44100)
        self.assertNotEqual(native["comparison_id"], changed["comparison_id"])
        original = native["views"]["original"]
        self.assertIsNone(original["pairs"])
        self.assertEqual(original["pairs_reason"], "rate_mismatch")
        self.assertEqual(original["support"]["shared_duration_seconds"], 1)
        self.assertTrue(original["support"]["equal_duration"])
        full = original["full"]
        self.assertEqual(full["a"]["channels"][0]["sample_count"], 44100)
        self.assertEqual(full["b"]["channels"][0]["sample_count"], 48000)
        self.assertAlmostEqual(full["differences"][0]["rms_difference_db"], 20 * math.log10(2))

    def test_pairs_require_selected_one_to_one_endpoints(self):
        sf.write(self.a, np.zeros((2, 3)), 48000)
        with open_audio(self.a) as source:
            a, b = source.select(channels=[2, 0]), source.select(channels=[1, 0])
            for pairs, detail in (
                (None, "ordered pairs"), ([], "ordered pairs"), ([(2,)], "one A and one B"),
                ([(2, 1), (2, 0)], "A channel 2 is repeated"),
                ([(2, 1), (0, 1)], "B channel 1 is repeated"),
                ([(1, 0)], "A channel 1 is unselected"),
                ([(0, 2)], "B channel 2 is unselected"),
                ([(0, True)], "B channel must be an integer"),
            ):
                with self.subTest(pairs=pairs), self.assertRaisesRegex(AudioError, detail) as error:
                    compare(a, b, pairs=pairs)
                self.assertEqual(error.exception.code, "invalid_analysis")
