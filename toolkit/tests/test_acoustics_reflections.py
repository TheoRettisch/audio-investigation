import csv
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation.acoustics.exchange import AcousticData, read_audio
from audio_investigation.acoustics.reflections import analyze, investigate, save


class Reflections(unittest.TestCase):
    def test_native_gate_energy_phase_and_resolution_survive_export(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        samples = np.zeros(528)
        samples[32], samples[80] = 0.5, 0.25
        sf.write(root / "pair.wav", samples, 8192, subtype="DOUBLE")
        raw = read_audio(root / "pair.wav", kind="impulse", start_frame=16,
                         metadata=dict(time_reference="input", time_origin_s=0))
        result = analyze(raw, anchor_frame=32, direct_frames=16, gate_frames=[128], cycles=4)
        delayed = result.info["arrivals"]["peaks"][1]
        self.assertEqual(delayed["frame"], 80)
        self.assertEqual(delayed["offset_frames"], 48)
        self.assertEqual(delayed["energy_ratio"], 0.25)
        self.assertEqual(result.remaining_fs2[16], 0.3125)
        self.assertEqual(result.remaining_fs2[17], 0.0625)
        self.assertIn(128, result.views["steady"].hz)
        self.assertNotIn(128, result.views["direct"].hz)
        cycle = result.views["cycles"]
        self.assertEqual(cycle.frames[cycle.hz == 512].item(), 64)
        save([result], root / "export")
        with (root / "export" / "position-1-spectra.csv").open() as file:
            direct = [row for row in csv.DictReader(file) if row["view"] == "direct"]
        self.assertEqual(min(float(row["hz"]) for row in direct), 512)
        point = next(row for row in direct if float(row["hz"]) == 800)
        self.assertEqual(int(point["start_frame"]), 32)
        self.assertAlmostEqual(float(point["group_delay_s"]), 32 / 8192)
        self.assertAlmostEqual(np.exp(1j * float(point["excess_phase_rad"])),
                               np.exp(-2j * np.pi * 800 * 32 / 8192), delta=1e-10)

        magnitude_only = read_audio(root / "pair.wav", kind="impulse", start_frame=16,
                                    metadata=dict(phase_measured=False))
        limited = analyze(magnitude_only, anchor_frame=32, direct_frames=16, gate_frames=[128], cycles=4)
        steady = limited.views["steady"]
        np.testing.assert_allclose(steady.values, abs(result.views["steady"].values))
        self.assertEqual(steady.group_delay_s.count(), 0)
        self.assertEqual(steady.excess_phase_rad.count(), 0)
        save([limited], root / "limited")
        with (root / "limited" / "position-1-spectra.csv").open() as file:
            first = next(csv.DictReader(file))
        self.assertTrue(first["amplitude"])
        self.assertFalse(first["real"] or first["imag"])

    def test_stationary_decay_moving_echo_clean_and_merged_controls(self):
        def measured(name, spacing=None, **placement):
            data = np.zeros(4096)
            data[32] = 0.6
            if spacing:
                data[32 + spacing] = 0.54
                i = np.arange(len(data) - 32)
                data[32:] += 0.05 * np.exp(-i / 1024) * np.sin(2 * np.pi * 1200 * i / 8192)
            signal = AcousticData("impulse", ["sample_fs"], data[:, None], source={"id": name},
                                  metadata=dict(rate_hz=8192, position=name, time_origin_s=0,
                                                time_reference="input", **placement))
            return analyze(signal, anchor_frame=32, direct_frames=8, gate_frames=[512, 2048],
                           cycles=30, band_hz=[20, 2000])

        pair = [measured("center", 16), measured("left", 12)]
        study = investigate(pair, peaks=[[900, 1500]], dips=[[180, 440]])
        peak, dip = study["tracks"]
        self.assertEqual(peak["pattern"], "persistent")
        for item in peak["observations"]:
            self.assertAlmostEqual(item["views"]["steady"]["hz"], 1200, delta=2)
            self.assertTrue(item["waterfall"]["decaying_candidate"])
        self.assertEqual(dip["pattern"], "moving")
        # For a delayed positive copy the first notch is at half a cycle.
        for item, frequency in zip(dip["observations"], (256, 8192 / 24)):
            self.assertAlmostEqual(item["views"]["steady"]["hz"], frequency, delta=2)
        point = dict(frame="head", xyz_m=[0, 0, 0], precision_m=.005)
        aliased = [measured("center", 16, **point), measured("alias", 12, **point)]
        track, = investigate(aliased, dips=[[180, 440]])["tracks"]
        self.assertEqual(track["pattern"], "insufficient positions")
        moving = measured("left", 12, moving=True)
        self.assertEqual(moving.views["steady"].group_delay_s.count(), 0)
        self.assertFalse(moving.views["steady"].support["phase_available"])
        track, = investigate([pair[0], moving], peaks=[[900, 1500]])["tracks"]
        self.assertEqual(track["pattern"], "insufficient positions")
        self.assertAlmostEqual(track["observations"][1]["views"]["steady"]["hz"], 1200, delta=2)
        clean = investigate([measured("control")], peaks=[[900, 1500]])
        self.assertEqual(clean["tracks"][0]["pattern"], "no supported candidate")
        merged = measured("merged", 1)
        self.assertFalse(merged.info["arrivals"]["isolated_candidate"])
        self.assertIn("overlap", merged.info["arrivals"]["reason"])
        self.assertGreater(len(merged.views["steady"].hz), 0)
