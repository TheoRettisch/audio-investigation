from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation import AudioError
from audio_investigation._cli import main
from audio_investigation.acoustics.exchange import (
    coherent_pair, read_audio, read_table, write_audio, write_table,
)


class Exchange(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_wrapped_phase_survives_exchange_without_fabricating_timing(self):
        source = self.root / "example.txt"
        source.write_text("* Freq(Hz) SPL(dB) Phase(degrees)\n"
                          "100 0 0\n200 6.020599913279624 270\n400 0 -180\n")
        original = sha256(source.read_bytes()).hexdigest()
        response = read_table(source)
        export = self.root / "response.tsv"
        write_table(response, export, layout="tsv")
        restored = read_table(export)
        np.testing.assert_array_equal(restored.hz, [100, 200, 400])
        np.testing.assert_allclose(restored.complex_values(), [1, -2j, -1], rtol=0, atol=1e-14)
        self.assertEqual(restored.columns[-1], "phase_deg")
        self.assertEqual(restored.summary()["source"]["parent"]["sha256"], original)
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["acoustics", "exchange", "response", str(export)]), 0)
        uses = json.loads(out.getvalue())["support"]
        self.assertTrue(uses["magnitude"]["available"])
        self.assertIn("timing reference", uses["relative_delay"]["reason"])
        self.assertFalse(uses["coherent_sum"]["available"])
        with self.assertRaisesRegex(AudioError, "timing reference"):
            coherent_pair(response, restored)
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), original)

        source.write_text("* Freq(Hz) SPL(dB) Phase(degrees)\n100 1 0\n200 1 0\n")
        self.assertIsNone(read_table(source).phase_rad)
        measured = read_table(source, metadata={"phase_measured": True, "peak_centered": True,
                                               "time_reference": "tap", "time_origin_s": 0})
        np.testing.assert_array_equal(measured.phase_rad, [0, 0])
        with self.assertRaisesRegex(AudioError, "centering"):
            measured.complex_values(common=True)

    def test_common_label_cannot_override_a_changed_timing_witness(self):
        path = self.root / "solo.wav"
        sf.write(path, [.5, 0., 0., 0.], 48000, subtype="DOUBLE")
        timing = dict(kind="acoustic", stable=True, geometry="center", tap="crossover",
                      endpoint="measurement", clock="ADC", epoch="first")

        point = dict(frame="head", seat="driver", xyz_m=[.06, 0, 0], precision_m=.005)

        def read(*, placement=None, **change):
            meta = dict(time_reference="pre", time_origin_s=0, level_reference="input", position="P1",
                        timing=dict(timing, **change), **(point if placement is None else placement))
            return read_audio(path, kind="impulse", metadata=meta)

        a = read()
        direct, same = coherent_pair(a, read(placement=dict(point, xyz_m=[.065, 0, 0])))
        np.testing.assert_array_equal(direct + same, np.ones(3))
        for change, reason in [(dict(geometry="left"), "geometry"), (dict(epoch="second"), "epochs"),
                               (dict(stable=False), "stability")]:
            with self.subTest(change=change), self.assertRaisesRegex(AudioError, reason):
                coherent_pair(a, read(**change))
        for change, reason in [(dict(reference_tap="amplifier"), "reference tap"),
                               (dict(xyz_m=[.066, 0, 0]), "coordinates"), (dict(frame="seat"), "frame"),
                               (dict(seat="passenger"), "seat")]:
            with self.subTest(change=change), self.assertRaisesRegex(AudioError, reason):
                coherent_pair(a, read(placement=dict(point, **change)))
        moving = read(placement=dict(point, moving=True))
        self.assertIsNone(moving.response().phase_rad)
        np.testing.assert_allclose(moving.response().amplitude, .5)
        with self.assertRaisesRegex(AudioError, "Moving"):
            coherent_pair(a, moving)

    def test_timing_of_cropped_impulse_and_wav_binding(self):
        source = self.root / "pair.wav"
        samples = np.zeros((216, 2))
        samples[0, 0], samples[24, 1] = 1, 0.5
        sf.write(source, samples, 48000, subtype="DOUBLE")
        meta = dict(time_reference="pre", time_origin_s=0, level_reference="input", position="P1")
        impulse = read_audio(source, kind="impulse", channel=1, start_frame=8, stop_frame=200, metadata=meta)
        result = write_audio(impulse, self.root / "export")
        saved = json.loads(Path(result["metadata"]).read_text())
        restored = read_audio(result["wav"], kind="impulse", metadata=saved)
        np.testing.assert_array_equal(restored.samples, samples[8:200, 1])
        selection = restored.summary()["source"]["parent"]["selection"]
        self.assertEqual((selection["channels"], selection["start_frame"], selection["stop_frame"]),
                         ([1], 8, 200))
        # One period at 1 kHz spans 48 frames. 24 frames invert, including crop offset.
        reference = read_audio(source, kind="impulse", stop_frame=192, metadata=meta)
        direct, delayed = coherent_pair(reference, restored)
        self.assertEqual(restored.response().hz[4], 1000)
        self.assertAlmostEqual(direct[4], 1, delta=1e-12)
        self.assertAlmostEqual(delayed[4], -0.5, delta=1e-12)
        with self.assertRaisesRegex(AudioError, "no longer matches"):
            read_audio(source, kind="impulse", metadata=saved)

    def test_coefficient_rate_and_ambiguous_grid(self):
        source = self.root / "kernel"
        source.write_text("index,tap\n0,1\n1,-0.25\n")
        with self.assertRaisesRegex(AudioError, "rate_hz"):
            read_table(source, kind="coefficients")
        kernel = read_table(source, kind="coefficients", metadata={"rate_hz": 96000})
        export = self.root / "fir"
        write_table(kernel, export, layout="space")
        loaded = read_table(export, kind="coefficients")
        self.assertEqual(loaded.rate_hz, 96000)
        np.testing.assert_array_equal(loaded.data[:, 1], [1, -0.25])
        source.write_text("200 1\n200 2\n")
        with self.assertRaisesRegex(AudioError, "units"):
            read_table(source)
        with self.assertRaisesRegex(AudioError, "duplicates"):
            read_table(source, columns=["hz", "magnitude_db"])
