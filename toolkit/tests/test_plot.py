from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import soundfile as sf

from audio_investigation import local_output, open_audio, plot
from audio_investigation._plot import _spectrogram, _waveform
from audio_investigation._spectral import SpectralGrid


class SignalViews(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "capture.wav"

    def test_waveform_keeps_both_sides_of_a_read_seam_and_the_final_sample(self):
        samples = np.zeros((76801, 3))
        samples[60000:60002, 2] = [1.25, -0.75]
        samples[76799, 0] = -0.5
        samples[76800] = samples[:, 1] = 3
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        with (
            open_audio(self.path) as source,
            patch("audio_investigation._selection.block_frames", return_value=12001),
        ):
            overview, result = _waveform(source.select(48000, 76800, [2, 0]))
            close, _ = _waveform(source.select(59999, 60003, [2]))
        first, second = overview.figure.axes
        self.assertEqual(first.get_ylim(), second.get_ylim())
        self.assertGreater(first.get_ylim()[1], 1.25)
        self.assertLess(first.get_ylim()[0], -0.75)
        # Inspect the values actually sent to the axes, independent of rasterization.
        peak, tail = result["findings"]
        self.assertEqual(peak["source_index"], 2)
        self.assertEqual(peak["min_column"], peak["max_column"])
        stroke = first.collections[0].get_segments()[peak["max_column"]]
        np.testing.assert_array_equal(stroke[:, 1], [-0.75, 1.25])
        self.assertEqual(tail["min_column"], result["settings"]["columns"] - 1)
        self.assertEqual(second.collections[0].get_segments()[-1][0, 1], -0.5)
        axis, = close.figure.axes
        points = axis.lines[0].get_xydata()
        np.testing.assert_array_equal(points[:, 0] + 59999, [59999, 60000, 60001, 60002])
        np.testing.assert_array_equal(points[:, 1], [0, 1.25, -0.75, 0])

    def test_one_slice_survives_both_reductions_and_matches_a_short_hop_zoom(self):
        samples = np.zeros((144000, 2))
        samples[60000:60048, 1] = 0.5 * np.sin(2 * np.pi * 17000 * np.arange(48) / 48000)
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        grid = dict(window="boxcar", window_frames=48, hop_frames=48, fft_frames=960)
        with open_audio(self.path) as source:
            overview, result = _spectrogram(SpectralGrid(source.select(48000, channels=[1, 0]), **grid))
            zoom, _ = _spectrogram(SpectralGrid(
                source.select(59952, 60060, [1]), band_hz=(16000, 18000), **grid,
            ))
        settings = result["settings"]
        self.assertGreater(settings["slices_per_column"][0], 1)
        self.assertGreater(settings["bins_per_row"][0], 1)
        first, silent, _ = overview.figure.axes
        mesh = first.collections[0]
        self.assertEqual(mesh.get_clim(), silent.collections[0].get_clim())
        self.assertEqual(list(mesh.get_clim()), settings["color_limits_db"])
        self.assertTrue(np.all(silent.collections[0].get_array() == settings["display_floor_db"]))
        peak = result["findings"][0]["peak"]
        self.assertEqual((peak["start_frame"], peak["stop_frame"], peak["frequency_hz"]),
                         (60000, 60048, 17000))
        # 17 cycles, 0.125 FS² mean square and a 1000 Hz rectangular bandwidth.
        expected = 10 * np.log10(0.125 / 1000)
        self.assertAlmostEqual(mesh.get_array()[peak["row"], peak["column"]], expected)
        edges = mesh.get_coordinates()
        x0, y0 = edges[peak["row"], peak["column"]]
        x1, y1 = edges[peak["row"] + 1, peak["column"] + 1]
        self.assertTrue(x0 <= 60024 - 48000 < x1 and y0 <= 17000 < y1)
        detail = zoom.figure.axes[0].collections[0]
        self.assertAlmostEqual(detail.get_array()[20, 1], expected)
        # Slice centers at offsets 24, 72 and 84. The last hop is only 12 frames.
        np.testing.assert_array_equal(detail.get_coordinates()[0, :, 0], [0, 48, 78, 108])

    def test_band_edges_remain_visible_in_the_saved_png(self):
        path = self.path.with_suffix(".png")
        for band, hz in (((17000, 19400), 17000), ((17000, 19400), 19400),
                         ((0, 2400), 0), ((0, 24000), 24000)):
            with self.subTest(hz=hz):
                samples = np.zeros(9600)
                samples[4800:] = 0.5 * np.cos(2 * np.pi * hz * np.arange(4800) / 48000)
                sf.write(self.path, samples, 48000, subtype="DOUBLE")
                with open_audio(self.path) as source:
                    grid = SpectralGrid(source.select(), window="boxcar", hop_frames=4800, band_hz=band)
                    canvas, result = _spectrogram(grid)
                self.assertEqual(result["findings"][0]["peak"]["frequency_hz"], hz)
                canvas.print_png(path)
                axis = canvas.figure.axes[0]
                top = hz == band[1]
                (quiet, edge), (tone, _) = axis.transAxes.transform([(0.25, top), (0.75, top)])
                with Image.open(path) as image:
                    row = image.height - round(edge) - int(not top)
                    self.assertNotEqual(image.getpixel((round(quiet), row)), image.getpixel((round(tone), row)))

    def test_silence_has_a_display_floor_but_insufficient_support_has_no_image(self):
        sf.write(self.path, np.zeros(480), 48000)
        path = self.path.with_suffix(".png")
        with local_output(path) as out, open_audio(self.path) as source:
            missing = plot(source.select(0, 479), kind="spectrogram", window_frames=480, output=out)
        self.assertEqual(missing.summary()["support"]["status"], "insufficient_frames")
        self.assertNotIn("output", missing.summary())
        self.assertEqual(set(path.parent.iterdir()), {self.path})
        with local_output(path) as out, open_audio(self.path) as source:
            silent = plot(source.select(), kind="spectrogram", window_frames=480, output=out)
        channel, = silent.summary()["findings"]
        self.assertEqual(channel["max_density_fs2_hz"], 0)
        self.assertIsNone(channel["max_density_db"])
        self.assertEqual(channel["max_density_db_reason"], "zero_power")
        self.assertTrue(path.is_file())
