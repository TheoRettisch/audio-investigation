import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from audio_investigation import AudioError
from audio_investigation.acoustics.exchange import AcousticData, read_audio, read_table
from audio_investigation.acoustics.excitation import generate
from audio_investigation.acoustics.measurements import estimate, moving_average
from audio_investigation.acoustics.products import characterize


def scope(x, bands):
    return AcousticData("recording", ["sample_fs"], x[:, None], source={"type": "synthetic"},
                        metadata=dict(rate_hz=48000, supported_hz=bands))


class Measurements(unittest.TestCase):
    def test_joint_support_survives_transfer_inversion_and_moving_analysis(self):
        # A broadband half-gain return supplies energy even in the out-of-scope bins.
        x = np.random.default_rng(42).uniform(-.5, .5, 960)
        ref = scope(x, [[0, 12000]])
        mic = scope(.5*x, [[0, 1000], [3000, 4050], [4070, 24000]])
        t = estimate(ref, mic, 48000, time_reference="input", window_frames=480)
        expected = np.r_[0:1100:100, 3000:12100:100]
        self.assertEqual(t.info["supported_hz"], [[0, 1000], [3000, 4000], [4100, 12000]])
        np.testing.assert_array_equal(t.table().hz, expected)
        np.testing.assert_array_equal(t.impulse.response().hz, expected)
        np.testing.assert_allclose(t.gain.compressed(), .5, atol=1e-10, rtol=0)
        np.testing.assert_array_equal(moving_average(mic, 48000, window_frames=480).hz,
                                      np.r_[0:1100:100, 3000:24100:100])

        # At 100 Hz resolution both bins survive. The declared 20 Hz
        # interruption between them still rules out a full-band claim.
        from audio_investigation.acoustics.quality import assess, observe_transfer
        bands = [[3800, 4000], [4000, 4100], [4200, 4250]]
        conditions = dict(position="fixed")
        rows = []
        for name, gain in (("fit", .5), ("repeat", .501)):
            measured = scope(gain*x, [[0, 4050], [4070, 4150], [4170, 4250], [4270, 24000]])
            take = estimate(ref, measured, 48000, time_reference="input", window_frames=480,
                            independent=True, repeat_conditions=[conditions, conditions])
            rows.append(observe_transfer(take, bands, source=name, role=name, conditions=conditions,
                                         control_ok=True, chain_ok=True, environment_ok=True, timing_ok=True))
        quality = assess(dict(bands_hz=bands, conditions=conditions, method=rows[0]["method"],
                              control=rows[0]["control"], minimum_change_db=1, max_repeat_db=.5), rows)
        # A supported single bin between two gaps cannot borrow either
        # neighboring phase to resolve a possible whole-cycle delay.
        self.assertEqual(quality["eligible"], dict(tonal=[bands[0], bands[2]], alignment=[bands[0]]))
        # Altering only the imaginary component used to leave the support
        # and linear window bounds intact and could relabel the phase.
        take.gain.data[39] += .5j
        with self.assertRaisesRegex(AudioError, "Changed measured transfer"):
            observe_transfer(take, bands, source="edited", role="repeat", conditions=conditions,
                             control_ok=True, chain_ok=True, environment_ok=True, timing_ok=True)

    def test_one_sweep_inverts_and_excluded_bins_stay_absent_on_reopen(self):
        x = generate(dict(version=1, family="log_sweep", rate_hz=48000, frames=4752, tail_frames=48,
                          frequencies_hz=[50, 18000], peak_fs=0.5))
        y = np.r_[np.zeros(24), x.samples[:-24] / 2]
        t = estimate(x, y, 48000, band_hz=[30, 20000], time_reference="input")
        self.assertEqual(np.argmax(abs(t.impulse.samples)), 24)
        self.assertEqual(t.coherence.count(), 0)
        self.assertEqual(t.repeat_sd_db.count(), 0)
        self.assertEqual(t.gain.count(), 1796)
        root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "take"
        t.save(root)
        recovered = read_audio(root / "samples.wav", kind="impulse",
                               metadata=json.loads((root / "metadata.json").read_text()))
        for response in (recovered.response(), read_table(root / "transfer.csv")):
            np.testing.assert_array_equal(response.hz, np.arange(50, 18001, 10))
            np.testing.assert_allclose(response.complex_values(),
                                       0.5 * np.exp(-2j * np.pi * response.hz * 0.0005),
                                       rtol=0, atol=1e-10)

    def test_synchronous_claim_keeps_both_witnesses_and_motion(self):
        x = np.random.default_rng(42).uniform(-.3, .3, 480)
        timing = dict(kind="electrical", tap="source", endpoint="microphone", clock="ADC",
                      epoch="same", stable=True)

        def take(data, witness, **extra):
            return AcousticData("recording", ["sample_fs"], data[:, None], source={"type": "synthetic"},
                                metadata=dict(rate_hz=48000, timing=witness, **extra))

        measured = take(x / 2, timing)
        reference = take(x, timing)
        self.assertIsNotNone(estimate(reference, measured, 48000, time_reference="tap").impulse)
        for ref, mic in [(take(x, dict(timing, stable=False)), measured),
                         (take(x, dict(timing, epoch="other")), measured),
                         (take(x, timing, reference_tap="filter output"), measured),
                         (reference, take(x / 2, timing, moving=True))]:
            result = estimate(ref, mic, 48000, time_reference="tap")
            self.assertIsNone(result.impulse)
            self.assertIsNone(result.table().phase_rad)
            np.testing.assert_allclose(result.table().amplitude, .5, atol=1e-10, rtol=0)
        self.assertTrue(result.table().metadata["moving"])

    def test_dual_channel_power_average_and_per_frequency_replication(self):
        time = np.arange(128) * 2 * np.pi / 128
        tone = np.sin(time * 8)
        x = np.concatenate([tone / 4, tone / 2])
        y = np.tile(tone / 8, 2)
        h = estimate(x, y, 48000, time_reference="tap", window_frames=128)
        self.assertAlmostEqual(h.gain[8], 0.3)  # (1 × 1/2 + 4 × 1/4) / 5
        self.assertTrue(h.gain.mask[40])
        self.assertEqual(h.repeat_sd_db.count(), 0)

        sections = [np.sin(8 * time + i / 3) / 4 for i in range(8)]
        sections[0] += np.sin(16 * time) / 4
        x = np.concatenate(sections)
        settings = dict(window_frames=128, time_reference="electrical", independent=True,
                        repeat_conditions=[{"position": "center", "route": "A"}] * 8)
        t = estimate(x, x / 2, 48000, **settings)
        self.assertAlmostEqual(t.coherence[8], 1)
        self.assertAlmostEqual(t.repeat_sd_db[8], 0)
        self.assertEqual(t.count[16], 1)
        self.assertTrue(t.coherence.mask[16] and t.repeat_sd_db.mask[16])
        x = np.tile(sections[0], 8)
        self.assertEqual(estimate(x, x / 2, 48000, **settings).coherence.count(), 0)

    def test_sequence_circular_delay_and_moving_average(self):
        seq = generate(dict(version=1, family="mls", rate_hz=48000, order=5, seed=3,
                            repeats=2, peak_fs=0.25))
        np.testing.assert_array_equal(seq.samples[:31], seq.samples[31:])
        delayed = np.roll(seq.samples, 13)
        t = estimate(seq, delayed, 48000, time_reference="period")
        expected = np.zeros(31)
        expected[13] = 1
        np.testing.assert_allclose(t.impulse.samples, expected, rtol=0, atol=1e-10)
        self.assertEqual(t.repeat_sd_db.count(), 0)
        tone = np.cos(np.pi / 4 * np.arange(256))
        average = moving_average(np.r_[tone, -tone / 2], 48000, window_frames=256)
        self.assertAlmostEqual(average.amplitude[32], np.sqrt(0.625))
        self.assertIsNone(average.phase_rad)
        self.assertFalse(average.summary()["support"]["coherent_sum"]["available"])

    def test_square_law_products_with_clean_alias_and_absence_controls(self):
        recipe = dict(version=1, family="two_tone", rate_hz=48000, frequencies_hz=[1000, 2200],
                      frames=4800, peak_fs=1)
        excitation = generate(recipe)
        x = excitation.samples

        def lines(samples):
            return {p["hz"]: p for p in characterize(excitation, samples)["windows"][0]["products"]}

        result = lines(x + 0.12 * x ** 2)
        for hz in (0, 1200, 3200):
            self.assertAlmostEqual(result[hz]["measured_fs"], 0.03)
            self.assertEqual(result[hz]["status"], "resolved_line")
        self.assertAlmostEqual(result[2000]["measured_fs"], 0.015)
        self.assertEqual(lines(x)[3200]["status"], "unresolved")
        self.assertIn("Fundamental", lines(np.zeros_like(x))[3200]["reason"])
        limited = characterize(excitation, scope(x + .12 * x ** 2, [[500, 2500]]))
        rows = {r["hz"]: r for r in limited["windows"][0]["products"]}
        self.assertEqual(rows[1200]["status"], "resolved_line")
        self.assertEqual(rows[3200]["status"], "excluded")
        aliased = generate(dict(recipe, frequencies_hz=[1000, 14000]))
        products = aliased.metadata["excitation"]["windows"][0]["products"]
        self.assertIn("Nyquist", next(p for p in products if p["hz"] == 28000)["reason"])

    def test_level_departure_and_burst_tail_control(self):
        recipe = dict(version=1, family="level_sweep", rate_hz=48000, levels_fs=[0.1, 0.2, 1.0],
                      frequencies_hz=[1000], frames=480)
        control = generate(recipe)
        run = characterize(control, np.clip(control.samples, -0.5, 0.5))
        self.assertEqual([v["level_effect"] for v in run["windows"]],
                         ["within bound", "within bound", "compression"])
        dry = characterize(control, control.samples)
        self.assertTrue(all(v["level_effect"] == "within bound" for v in dry["windows"]))
        burst = generate(dict(version=1, family="burst", rate_hz=48000, frequencies_hz=[12000],
                              frames=32, pre_frames=7, tail_frames=8, peak_fs=0.25))
        expected = np.zeros(47)
        expected[8:39:4] = 0.25
        expected[10:39:4] = -0.25
        self.assertFalse(burst.samples[:7].any() or burst.samples[39:].any())
        np.testing.assert_allclose(burst.samples[7:39], expected[7:39], rtol=0, atol=1e-12)
        expected[39] = 0.1
        window = characterize(burst, expected)["windows"][0]
        self.assertAlmostEqual(window["measured"]["tail_rms_fs"], 0.1 / np.sqrt(8))
        self.assertEqual(window["control"]["tail_rms_fs"], 0)
