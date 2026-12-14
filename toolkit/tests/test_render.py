from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np
import soundfile as sf

from audio_investigation import (
    AudioError, map_interval, map_position, open_audio, render, render_group, render_output,
)
from audio_investigation._render import _stage


def amplitude(samples, rate, frequency):
    phase = 2 * np.pi * frequency * np.arange(len(samples)) / rate
    return 2 * abs(np.mean(samples * np.exp(-1j * phase)))


class ListeningCopies(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.directory / "source.wav"

    def test_complete_and_cropped_copies(self):
        words = np.array([4, -257, 1024, -10000], dtype=np.int16)
        sf.write(self.path, words, 44100)
        original = self.path.read_bytes()
        with open_audio(self.path) as source:
            for name, window, expected in (
                ("whole", source.select(), words),
                ("crop", source.select(1, 3), words[1:3]),
            ):
                output = self.directory / f"{name}.wav"
                summary = window.summary()
                result = json.loads(json.dumps(render(window, output), allow_nan=False))
                self.assertEqual(result["input"], summary)
                self.assertEqual(window.summary(), summary)
                actual, rate = sf.read(output, dtype="int16", always_2d=True)
                np.testing.assert_array_equal(actual, expected[:, None])
                self.assertEqual(rate, 44100)
                info = result["output"]
                self.assertEqual((info["frame_count"], info["channels"]), actual.shape)
                self.assertEqual(info["rate_hz"], rate)
                self.assertEqual(info["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
                self.assertEqual(result["operations"][-1]["op"], "encode")
        self.assertEqual(self.path.read_bytes(), original)

    def test_signed_contributions_follow_selection_order(self):
        # A is channel 2, B is channel 0. The middle channel is unrelated.
        a = [400, 800, -400]
        b = [400, -800, -400]
        sf.write(self.path, np.array([b, [900] * 3, a], dtype=np.int16).T, 48000)
        with open_audio(self.path) as source:
            for name, channels, mix, expected in (
                ("solo_a", [2], "mono", a),
                ("solo_b", [0], "mono", b),
                ("mid", [2, 0], "mid", [400, 0, -400]),
                ("side", [2, 0], "side", [0, 800, 0]),
                ("keep", [2, 0], "keep", np.column_stack((a, b))),
                ("weighted", [2, 0], [1, -0.25], [300, 1000, -300]),
            ):
                output = self.directory / f"{name}.wav"
                result = render(source.select(channels=channels), output, mix=mix)
                np.testing.assert_array_equal(sf.read(output, dtype="int16")[0], expected)
            self.assertEqual(result["operations"][0]["outputs"], [[
                {"source_channel": 2, "role": None, "weight": 1},
                {"source_channel": 0, "role": None, "weight": -0.25},
            ]])

    def test_invalid_mix_cannot_publish(self):
        sf.write(self.path, [[0.5, 0.5]], 48000)
        with open_audio(self.path) as source:
            for mix in ([1], [1, np.nan], [1, np.inf]):
                with self.subTest(mix=mix), self.assertRaises(AudioError) as caught:
                    render(source.select(), self.directory / "bad.wav", mix=mix)
                self.assertEqual(caught.exception.code, "invalid_render")
        self.assertEqual(list(self.directory.iterdir()), [self.path])

    def test_quarter_speed_bursts(self):
        samples = np.zeros(4800)
        burst = 0.5 * np.sin(2 * np.pi * 1000 * np.arange(960) / 48000)
        samples[480:1440] = samples[2400:3360] = burst
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        output = self.directory / "slow.wav"
        with open_audio(self.path) as source:
            render(source.select(), output, speed=0.25, rate_hz=24000)
        audio, rate = sf.read(output)
        self.assertEqual((len(audio), rate), (9600, 24000))
        # Rising threshold crossings separated by more than a cycle start a new burst.
        active = np.flatnonzero(abs(audio) > 0.25)
        starts = active[np.r_[True, np.diff(active) > 96]]
        np.testing.assert_allclose(np.diff(starts), [3840], atol=1)
        self.assertAlmostEqual(amplitude(audio[960:2880], rate, 250), 0.5, delta=0.005)

    def test_filter_prevents_folding_on_rate_or_speed_change(self):
        t = np.arange(9600) / 48000
        low = 0.5 * np.sin(2 * np.pi * 2000 * t)
        high = 0.5 * np.sin(2 * np.pi * 14000 * t)
        sf.write(self.path, np.column_stack((low, low + high, high)), 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            for rate, speed in ((16000, 1), (48000, 3)):
                output = self.directory / f"{rate}.wav"
                render(source.select(), output, rate_hz=rate, speed=speed, mix="keep")
                audio, actual_rate = sf.read(output)
                levels = [amplitude(x, actual_rate, speed * 2000) for x in audio[400:-400].T]
                np.testing.assert_allclose(levels[:2], [0.5, 0.5], atol=0.005)
                self.assertLess(levels[2], 0.0005)

    def test_unusable_rate_speed_or_cue(self):
        sf.write(self.path, [0.0], 48000)
        with open_audio(self.path) as source:
            for options in ({"speed": 0}, {"speed": float("inf")}, {"speed": 1.00000001},
                            {"rate_hz": -1}, {"speed": 2, "cue_hz": 14000}):
                with self.subTest(options=options), self.assertRaises(AudioError) as caught:
                    render(source.select(), self.directory / "bad.wav", **options)
                self.assertEqual(caught.exception.code, "invalid_render")

    def test_marker_after_crop_resampling_and_padding(self):
        samples = np.zeros(6000)
        samples[3201] = 0.5
        sf.write(self.path, samples, 48000)
        output = self.directory / "marker.wav"
        with open_audio(self.path) as source:
            result = render(source.select(1200, 5401), output, rate_hz=24000, speed=0.75,
                            leading_frames=200, trailing_frames=50)
        audio, rate = sf.read(output)
        self.assertEqual((len(audio), rate), (200 + 2801 + 50, 24000))
        self.assertFalse(audio[:200].any() or audio[-50:].any())
        self.assertAlmostEqual(np.argmax(abs(audio)), 200 + 1334, delta=1)
        self.assertEqual(result["output"]["frame_count"], len(audio))

        result = json.loads(json.dumps(result))
        marker = map_position(result, 1534)
        self.assertEqual(marker["source_frame"], 3201)
        self.assertEqual(marker["source_seconds"], Fraction(3201, 48000))
        self.assertFalse(marker["filter_edge"])
        self.assertTrue(map_position(result, 200)["filter_edge"])
        self.assertEqual(map_position(result, 201)["source_frame"], Fraction(2403, 2))
        interval = map_interval(result, 201, 203)
        self.assertEqual((interval["source_start_frame"], interval["source_stop_frame"]), (1201, 1205))
        self.assertTrue(interval["rounded_start"] and interval["rounded_stop"])
        tail = map_interval(result, 3000, 3001)
        self.assertEqual((tail["source_start_frame"], tail["source_stop_frame"]), (5400, 5401))
        self.assertTrue(tail["clipped_stop"] and tail["filter_edge"])
        self.assertIsNone(map_position(result, 199))
        self.assertIsNone(map_interval(result, 0, 200))
        self.assertIsNone(map_interval(result, 3001, len(audio)))
        whole = map_interval(result, 0, len(audio))
        self.assertEqual(whole["source_start_seconds"], Fraction(1200, 48000))
        self.assertEqual(whole["source_stop_seconds"], Fraction(5401, 48000))
        self.assertTrue(whole["includes_padding"])

    def test_isolated_translation_and_images(self):
        t = np.arange(14400) / 48000
        # Both tones would produce 2 kHz with an unfiltered cosine mixer.
        tones = np.column_stack([0.5 * np.cos(2 * np.pi * f * t) for f in (17000, 13000)])
        tones[:2400] = tones[12000:] = 0
        sf.write(self.path, tones, 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            for rate, speed in ((48000, 1), (16000, 1), (16000, 0.5)):
                output = self.directory / f"{rate}-{speed}.wav"
                result = render(source.select(), output, mix="keep", rate_hz=rate, speed=speed,
                                band_hz=(16500, 17500), shift_hz=-15000, cue_hz=17000)
                audio, actual_rate = sf.read(output)
                probe, control = audio[len(audio)//3 : 2*len(audio)//3].T
                self.assertAlmostEqual(amplitude(probe, actual_rate, speed * 2000), 0.5, delta=0.005)
                self.assertLess(amplitude(control, actual_rate, speed * 2000), 0.0005)
                if rate == 48000:
                    # An unwanted sum component at 32 kHz folds to 16 kHz.
                    self.assertLess(amplitude(probe, rate, 16000), 0.0005)
                if speed == 0.5:
                    ops = result["operations"]
                    self.assertEqual([op["op"] for op in ops[:3]], ["mix", "translate", "resample"])
                    self.assertEqual(ops[1]["source_band_hz"], [16500, 17500])
                    self.assertEqual(ops[1]["shift_hz"], -15000)
                    # A steady line alone cannot expose uncompensated translation delay.
                    # At 16 kHz the 50–250 ms burst now spans 100–500 ms.
                    center = np.average(np.arange(len(audio)), weights=audio[:, 0] ** 2)
                    self.assertAlmostEqual(center, 4800, delta=1)
                    region = map_interval(result, 1600, 8000)
                    self.assertEqual((region["source_start_frame"], region["source_stop_frame"]),
                                     (2400, 12000))
                    self.assertFalse(region["filter_edge"])
                    self.assertTrue(map_position(result, 0)["filter_edge"])

    def test_band_needs_transition_room_at_each_stage(self):
        sf.write(self.path, [0.0], 48000)
        with open_audio(self.path) as source:
            for band, shift in (((100, 500), 2000), ((16500, 17500), -17000),
                                ((16500, 17500), -10500)):
                with self.subTest(band=band, shift=shift), self.assertRaises(AudioError) as caught:
                    render(source.select(), self.directory / "bad.wav", rate_hz=16000,
                           band_hz=band, shift_hz=shift)
                self.assertEqual(caught.exception.code, "invalid_render")

    def test_group_gain_uses_loudest_processed_copy(self):
        # The second sum exceeds FS even though each source sample is safe.
        sf.write(self.path, [[0.25, 0.125], [-0.75, -0.75], [0.0, 0.0]], 48000)
        paths = [self.directory / f"{i}.wav" for i in range(3)]
        with open_audio(self.path) as source:
            results = render_group(
                [(source.select(i, i + 1), path) for i, path in enumerate(paths)],
                mix=[1, 1], gain=2,
            )
        words = [int(sf.read(p, dtype="int16")[0][0]) for p in paths]
        self.assertLessEqual(abs(words[1]), 0.99 * 32768)
        self.assertAlmostEqual(words[1], -0.99 * 32768, delta=1)
        self.assertAlmostEqual(words[0], -words[1] / 4, delta=0.5)
        self.assertEqual(words[2], 0)
        for result in results:
            gain = result["operations"][-2]
            self.assertEqual(gain["requested_linear"], 2)
            self.assertAlmostEqual(gain["applied_linear"], -words[1] / (32768 * 1.5))

    def test_requested_gain_silence_and_interpolation_overshoot(self):
        samples = np.zeros(400)
        samples[100:200] = 0.96
        samples[200:300] = -0.96
        samples[300] = 1.25
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            for name, window, gain, expected in (
                ("silence", source.select(0, 10), 3, 0),
                ("quiet", source.select(300, 301), 0.5, 20480),
            ):
                path = self.directory / f"{name}.wav"
                result = render(window, path, gain=gain)
                np.testing.assert_array_equal(sf.read(path, dtype="int16")[0], expected)
                self.assertEqual(result["operations"][-2]["applied_linear"], gain)
            path = self.directory / "step.wav"
            result = render(source.select(0, 300), path, speed=0.5)
            words = sf.read(path, dtype="int32")[0].astype(float) / 2**31
            self.assertLessEqual(max(abs(words)), 0.99)
            self.assertGreater(max(abs(words)), 0.989)
            self.assertLess(words[300], 0.96)
            self.assertGreater(result["operations"][-2]["processed_peak_fs"], 1)
            self.assertEqual(source.select(300, 301).samples.item(), 1.25)

    def test_render_detects_replacement_before_returning(self):
        other = self.directory / "other.wav"
        sf.write(other, [0.125], 48000)

        def replace_after_staging(stack, path, rate, words):
            staged = _stage(stack, path, rate, words)
            if Path(path) == last:
                replacement = self.path.with_suffix(".new")
                replacement.write_bytes(b"replacement")
                replacement.replace(self.path)
            return staged

        for group in (False, True):
            with self.subTest(group=group), tempfile.TemporaryDirectory() as directory:
                first, last = Path(directory) / "first.wav", Path(directory) / "last.wav"
                # Identical bytes still require independent checks of both open sources.
                self.path.write_bytes(other.read_bytes())
                with (
                    self.assertRaises(AudioError) as closed,
                    open_audio(self.path) as a, open_audio(other) as b,
                    patch("audio_investigation._render._stage", replace_after_staging),
                ):
                    with self.assertRaises(AudioError) as caught:
                        if group:
                            render_group([(a.select(), first), (b.select(), last)])
                        else:
                            render(a.select(), last)
                    self.assertEqual(caught.exception.code, "io_error")
                    self.assertEqual(list(Path(directory).iterdir()), [])
                self.assertEqual(closed.exception.code, "io_error")
                self.assertEqual(self.path.read_bytes(), b"replacement")

    def test_render_output_waits_for_outer_exit(self):
        other = self.directory / "other.wav"
        sf.write(self.path, [0.0, 0.25], 48000)
        sf.write(other, [-0.5], 48000)
        first, second = self.directory / "first.wav", self.directory / "second.wav"
        with render_output() as output:
            with open_audio(self.path) as a, open_audio(other) as b:
                copies = output.stage([(a.select(1), first), (b.select(), second)], gain=1.5)
                self.assertFalse(first.exists() or second.exists())
            self.assertFalse(first.exists() or second.exists())
        expected = [(first, 1, 12288), (second, 0, -24576)]
        for copy, (path, start, word) in zip(copies, expected, strict=True):
            info = copy["output"]
            self.assertEqual(info["path"], str(path))
            self.assertEqual(info["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(map_position(copy, 0)["source_frame"], start)
            self.assertEqual(sf.read(path, dtype="int16")[0].item(), word)

    def test_render_output_cancels_group_on_source_close_error(self):
        other = self.directory / "other.wav"
        sf.write(self.path, [0.25], 48000)
        sf.write(other, [0.125], 48000)
        with self.assertRaises(AudioError) as caught, render_output() as output:
            with open_audio(self.path) as a, open_audio(other) as b:
                output.stage([
                    (a.select(), self.directory / "first.wav"),
                    (b.select(), self.directory / "second.wav"),
                ])
                replacement = self.path.with_suffix(".new")
                replacement.write_bytes(b"replacement")
                replacement.replace(self.path)
        self.assertEqual(caught.exception.code, "io_error")
        self.assertEqual(self.path.read_bytes(), b"replacement")
        self.assertEqual(set(self.directory.iterdir()), {self.path, other})

    def test_render_output_cancels_on_caller_error_after_source_close(self):
        sf.write(self.path, [0.25], 48000)
        with self.assertRaisesRegex(ValueError, "summary"), render_output() as output:
            with open_audio(self.path) as source:
                output.stage([(source.select(), self.directory / "copy.wav")])
            raise ValueError("invalid summary")
        self.assertEqual(list(self.directory.iterdir()), [self.path])

    def test_render_output_rejects_reuse(self):
        sf.write(self.path, [0.25], 48000)
        with self.assertRaises(AudioError) as caught, render_output() as output:
            with open_audio(self.path) as source:
                output.stage([(source.select(), self.directory / "first.wav")])
                output.stage([(source.select(), self.directory / "second.wav")])
        self.assertEqual(caught.exception.code, "invalid_render")
        self.assertEqual(list(self.directory.iterdir()), [self.path])

        with render_output() as unused:
            pass
        with open_audio(self.path) as source, self.assertRaises(AudioError) as caught:
            unused.stage([(source.select(), self.directory / "late.wav")])
        self.assertEqual(caught.exception.code, "invalid_render")
        with self.assertRaises(AudioError) as caught, unused:
            pass
        self.assertEqual(caught.exception.code, "invalid_render")
        self.assertEqual(list(self.directory.iterdir()), [self.path])

    def test_rollback_preserves_a_replaced_first_link(self):
        sf.write(self.path, [0.25], 48000)
        first, second = self.directory / "first.wav", self.directory / "second.wav"
        link = os.link

        def compete(staged, path):
            if Path(path) == second:
                self.assertTrue(first.exists())
                replacement = self.directory / "replacement"
                replacement.write_bytes(b"new first")
                replacement.replace(first)
                second.write_bytes(b"new second")
            link(staged, path)

        with (
            self.assertRaises(AudioError) as caught, patch("os.link", compete),
            render_output() as output, open_audio(self.path) as source,
        ):
            output.stage([(source.select(), first), (source.select(), second)])
        self.assertEqual(caught.exception.code, "invalid_render")
        self.assertEqual(first.read_bytes(), b"new first")
        self.assertEqual(second.read_bytes(), b"new second")
        self.assertEqual(set(self.directory.iterdir()), {self.path, first, second})

    def test_failed_verification_or_publication_leaves_no_copy(self):
        sf.write(self.path, [0.5], 48000)
        output = self.directory / "first.wav"
        alias = self.directory / "alias"
        alias.symlink_to(self.path)
        original = self.path.read_bytes()
        with open_audio(self.path) as source:
            window = source.select()
            write = wave.Wave_write.writeframes
            with patch.object(wave.Wave_write, "writeframes", lambda w, b: write(w, bytes(len(b)))):
                with self.assertRaises(AudioError) as caught:
                    render(window, output)
                self.assertEqual(caught.exception.code, "io_error")
            with self.assertRaises(AudioError) as caught:
                render_group([(window, output), (window, alias)])
            self.assertEqual(caught.exception.code, "invalid_render")
        self.assertEqual(set(self.directory.iterdir()), {self.path, alias})
        self.assertEqual(self.path.read_bytes(), original)
