from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import tempfile
import math
import unittest
from unittest.mock import patch

import numpy as np

import soundfile as sf

from audio_investigation import AudioError, RawPCM, generate_stimuli, open_audio, read_preparation
from audio_investigation._recipe import validate_recipe
from audio_investigation._stimulus_signal import synthetic_blocks


def synthetic(events, frames=48000, channels=1, variants=()):
    return dict(schema_version=1, control=dict(kind="synthetic", frames=frames, channels=channels,
                rate_hz=48000, events=events), variants=list(variants))


def samples(recipe, size):
    validate_recipe(recipe)
    with patch("audio_investigation._stimulus_signal.block_frames", return_value=size):
        return np.concatenate(list(synthetic_blocks(recipe["control"])))


class SignalTests(unittest.TestCase):
    def test_signed_edges_and_channel_occupancy(self):
        first = dict(id="first", kind="impulse", start=0, stop=1, channel=2, value_fs=-0.25)
        last = dict(id="last", kind="marker", start=31, stop=32, channel=0, value_fs=0.5)
        recipe = synthetic([last, first], 32, 3)
        expected = np.zeros((32, 3))
        expected[0, 2], expected[-1, 0] = -0.25, 0.5
        np.testing.assert_array_equal(samples(recipe, 7), expected)
        recipe["control"]["events"].append(dict(first, id="collision"))
        with self.assertRaisesRegex(AudioError, "Overlapping"):
            validate_recipe(recipe)

    def test_phase_and_gate_cross_blocks(self):
        tone = dict(id="tone", kind="tone", start=0, stop=48000, channel=0,
                    amplitude_fs=0.5, phase_turns=0, hz=1000)
        burst = dict(tone, id="burst", kind="burst", start=991, stop=1091, channel=1,
                     phase_turns=0.25, hz=12000, ramp_frames=16)
        data = samples(synthetic([tone, burst], channels=2), 1000)
        self.assertAlmostEqual(abs(data[:, 0]).max(), 0.5, delta=1e-12)
        self.assertAlmostEqual(np.mean(data[:, 0]**2)**0.5, 0.5 / math.sqrt(2), delta=1e-12)
        self.assertFalse(data[:992, 1].any() or data[1090:, 1].any())
        self.assertAlmostEqual(data[999, 1], 0.25, delta=1e-12)
        self.assertAlmostEqual(data[1007, 1], 0.5, delta=1e-12)
        with self.assertRaisesRegex(AudioError, "silent"):
            samples(synthetic([dict(tone, stop=1, phase_turns=0.5)]), 10)

    def test_integrated_sweep_phase(self):
        sweep = dict(id="linear", kind="sweep", start=0, stop=48000, channel=0,
                     amplitude_fs=1, phase_turns=0, start_hz=100, stop_hz=1100, law="linear")
        log = dict(sweep, id="log", law="logarithmic", stop_hz=1600, channel=1)
        down = dict(log, id="down", start_hz=1600, stop_hz=100, channel=2)
        recipe = synthetic([sweep, log, down], channels=3)
        data = samples(recipe, 6000)
        for frame, turns in [(6000, [20.3125, 100*(math.sqrt(2)-1)/math.log(16),
                                    1600*(1-1/math.sqrt(2))/math.log(16)]),
                             (24000, [175, 300/math.log(16), 1200/math.log(16)])]:
            np.testing.assert_allclose(data[frame], [math.sin(math.tau*x) for x in turns],
                                       atol=1e-9, rtol=0)
        np.testing.assert_array_equal(data, samples(recipe, 1379))
        sweep["stop_hz"] = 24000
        with self.assertRaisesRegex(AudioError, "24000"):
            validate_recipe(recipe)

    def test_independent_noise_streams(self):
        events = [dict(id=str(c), kind="noise", channel=c, seed=seed, bound_fs=0.125,
                       start=0, stop=65536) for c, seed in enumerate([2026, 2026, 2027])]
        recipe = synthetic(events, 65536, 3)
        data = samples(recipe, 1920)
        self.assertTrue(-0.125 <= data.min() < 0 < data.max() <= 0.125)
        expected = 0.125 / math.sqrt(3)
        self.assertAlmostEqual(np.mean(data[:, 0]**2)**0.5, expected, delta=0.02*expected)
        np.testing.assert_array_equal(data[:, 0], data[:, 1])
        self.assertFalse(np.array_equal(data[:, 0], data[:, 2]))
        recipe["variants"].append(dict(id="gap", kind="mute", channels=[0], start=9, stop=15))
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "copies"
            generate_stimuli(recipe, output)
            np.testing.assert_array_equal(sf.read(output / "control.wav")[0], data)
            data[9:15, 0] = 0
            np.testing.assert_array_equal(sf.read(output / "variant-001.wav")[0], data)


def recording(path, *, raw=None, **crop):
    with open_audio(path, raw=raw) as src:
        return dict(kind="recording", input=src.select(**crop).summary())


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root / "input"
        self.output = self.root / "out"

    def test_refuse_an_ineffective_column_or_overloaded_click(self):
        sf.write(self.source, np.array([[-0.75, -0.0]]), 48000, format="WAV", subtype="DOUBLE")
        for edit, reason in [(dict(kind="mute", channels=[0, 1]), "ineffective on channel 1"),
                             (dict(kind="click", channels=[0], delta_fs=-0.5), "exceeds")]:
            recipe = dict(schema_version=1, control=recording(self.source),
                          variants=[dict(id="change", start=0, stop=1, **edit)])
            with self.assertRaisesRegex(AudioError, reason) as caught:
                generate_stimuli(recipe, self.output, source=self.source)
            self.assertEqual(caught.exception.code, "invalid_experiment")
            self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_preflight_even_the_last_variant_before_synthesis(self):
        frames = 2**28
        recipe = synthetic([], frames, variants=[dict(id="twice", kind="repeat", mode="insert",
                                                      start=0, stop=frames)])
        with (patch("audio_investigation._stimulus_signal.synthetic_blocks", side_effect=AssertionError),
              self.assertRaisesRegex(AudioError, "twice.*RIFF")):
            generate_stimuli(recipe, self.output)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_recorded_crop_and_local_changes(self):
        words = np.arange(90, dtype="<i4").reshape(-1, 3)
        words[5:8, 2] = [-1610612736, 2**31-1, -(2**31)]
        words.tofile(self.source)
        raw = RawPCM(48000, 3, "s32le", "interleaved")
        spec = recording(self.source, raw=raw, start_frame=2, stop_frame=26, channels=[2, 0])
        base = dict(start=3, stop=4, channels=[0])
        edits = [dict(id=k, kind=k, **base) for k in ("mute", "click", "clip", "attenuate", "invert")]
        edits[1].update(delta_fs=0.125)
        edits[2].update(threshold_fs=0.5, stop=19)
        edits[3].update(gain=0.25)
        recipe = dict(schema_version=1, control=spec, variants=edits)
        moved = self.source.rename(self.root / "moved")
        summary = generate_stimuli(recipe, self.output, source=moved, raw=raw)
        expected = words[2:26, [2, 0]] / 2**31
        np.testing.assert_array_equal(sf.read(summary["control"])[0], expected)
        for index, value in enumerate([0, -0.625, -0.5, -0.1875, 0.75], 1):
            actual = sf.read(self.output / f"variant-{index:03d}.wav")[0]
            target = expected.copy()
            target[3, 0] = value
            if index == 3:
                target[4:6, 0] = [0.5, -0.5]
            np.testing.assert_array_equal(actual, target)
        binding = read_preparation(summary["manifest"], "clip")
        self.assertEqual(binding["changed_samples"], [3, 0])
        self.assertEqual(binding["parent_map"]["channels"], [2])
        self.assertEqual(binding["parent_map"]["frames"][1], [5, 21])
        self.assertEqual(binding["parent"]["selection"]["channels"], [2, 0])
        self.assertEqual(moved.read_bytes(), words.tobytes())
        for desc in [RawPCM(44100, 3, "s32le", "interleaved"), raw]:
            if desc == raw:
                (words + 1).tofile(moved)
            with self.assertRaises(AudioError) as caught:
                generate_stimuli(recipe, self.root / "stale", source=moved, raw=desc)
            self.assertEqual(caught.exception.code, "invalid_selection")
            self.assertFalse((self.root / "stale").exists())

    def test_timing_maps_and_bit_exact_copies(self):
        data = np.random.default_rng(42).random((38, 2))
        data[4] = [-0.0, 1.25]
        sf.write(self.source, data, 48000, format="WAV", subtype="DOUBLE")
        edits = [dict(id="cut", kind="delete", start=4, stop=17),
                 dict(id="extra", kind="repeat", mode="insert", start=4, stop=17),
                 dict(id="replace", kind="repeat", mode="overwrite", channels=[1], start=4, stop=17)]
        recipe = dict(schema_version=1, control=recording(self.source), variants=edits)
        with patch("audio_investigation._interventions.block_frames", return_value=5):
            result = generate_stimuli(recipe, self.output, source=self.source)
        manifest = json.loads(Path(result["manifest"]).read_text())
        replaced = data.copy()
        replaced[17:30, 1] = data[4:17, 1]
        for index, expected in enumerate([data, np.vstack([data[:4], data[17:]]),
                                          np.vstack([data[:17], data[4:]]), replaced]):
            path = self.output / (f"variant-{index:03d}.wav" if index else "control.wav")
            row = manifest["variants"][index-1] if index else manifest["control"]
            self.assertEqual(row["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(row["size_bytes"], path.stat().st_size)
            self.assertEqual(sf.read(path)[0].tobytes(), expected.tobytes())
            np.testing.assert_allclose(row["rms_fs"], np.sqrt(np.mean(expected**2, axis=0)), rtol=1e-14)
            np.testing.assert_array_equal(row["peak_fs"], abs(expected).max(axis=0))
        for row in manifest["variants"][1:]:
            occurrences = [span["output"] for span in row["maps"] if span["control"] == [4, 17]]
            self.assertEqual(occurrences, [[4, 17], [17, 30]])
        self.assertEqual(manifest["variants"][2]["maps"][3],
                         dict(kind="overwritten", control=[17, 30], output=[17, 17]))

    def test_staged_corruption_prevents_publication(self):
        from audio_investigation import _stimulus_wav
        write = _stimulus_wav._write

        def corrupt(path, *args):
            write(path, *args)
            if path.name.startswith("variant"):
                with sf.SoundFile(path, "r+") as file:
                    file.seek(position)
                    file.write([0.75])

        event = dict(id="hit", kind="marker", start=1, stop=2, channel=0, value_fs=0.5)
        for position, edit in [(7, dict(id="mute", kind="mute", channels=[0], start=1, stop=2)),
                               (3, dict(id="rep", kind="repeat", mode="insert", start=1, stop=3))]:
            with patch.object(_stimulus_wav, "_write", corrupt), self.assertRaises(AudioError) as caught:
                generate_stimuli(synthetic([event], 8, variants=[edit]), self.output)
            self.assertEqual(caught.exception.code, "analysis_failed")
            self.assertEqual(list(self.root.iterdir()), [])

    def test_closing_checks_precede_publication(self):
        sf.write(self.source, [0.5], 48000, format="WAV")
        recipe = dict(schema_version=1, control=recording(self.source), variants=[])

        @contextmanager
        def fail_on_close(*args, **kwargs):
            with open_audio(*args, **kwargs) as src:
                yield src
            raise AudioError("io_error", "closing check")

        for module in ("_stimulus_wav", "_stimulus_signal"):
            with (patch(f"audio_investigation.{module}.open_audio", fail_on_close),
                  self.assertRaisesRegex(AudioError, "closing check")):
                generate_stimuli(recipe, self.output, source=self.source)
            self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_manifest_collision_rolls_back_only_owned_members(self):
        link = os.link

        def compete(staged, path):
            if path.name == "manifest.json":
                self.assertTrue((path.parent / "variant-001.wav").exists())
                path.write_bytes(b"other manifest")
            link(staged, path)

        recipe = synthetic([], 2, variants=[dict(id="cut", kind="delete", start=0, stop=1)])
        with patch("os.link", compete), self.assertRaisesRegex(AudioError, "exists"):
            generate_stimuli(recipe, self.output)
        self.assertEqual(list(self.root.iterdir()), [self.output])
        self.assertEqual(list(self.output.iterdir()), [self.output / "manifest.json"])
        self.assertEqual((self.output / "manifest.json").read_bytes(), b"other manifest")

    def test_same_muted_bytes_different_origin_and_inconsistent_bindings(self):
        bindings = []
        for i, value in enumerate([0.25, 0.75]):
            event = dict(id="hit", kind="marker", channel=0, start=1, stop=2, value_fs=value)
            mute = dict(id="mute", kind="mute", channels=[0], start=1, stop=2)
            result = generate_stimuli(synthetic([event], 4, variants=[mute]), self.root / str(i))
            path = Path(result["manifest"]).rename(self.root / f"{i}.json")
            bindings.append(read_preparation(path, "mute"))
        a, b = bindings
        self.assertEqual(a["variant"], b["variant"])
        for key in ("control", "recipe_fingerprint", "manifest_fingerprint"):
            self.assertNotEqual(a[key], b[key])

        def reject(data, reason):
            # Recompute the fingerprint so each inconsistency must fail on its own.
            del data["manifest_fingerprint"]
            payload = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
            data["manifest_fingerprint"] = hashlib.sha256(payload).hexdigest()
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(AudioError, reason):
                read_preparation(path, "mute")

        original = path.read_text()
        data = json.loads(original)
        data["variants"][0]["maps"][0]["control"][1] = 2
        reject(data, "map")
        data = json.loads(original)
        data["variants"][0]["sha256"] = data["control"]["sha256"]
        reject(data, "same SHA-256")
