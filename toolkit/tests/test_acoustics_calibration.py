import tempfile
import unittest
from pathlib import Path

import numpy as np
from audio_investigation import AudioError
from audio_investigation.acoustics.calibration import calibrate, correct, level
from audio_investigation.acoustics.exchange import AcousticData, read_table, write_table

CHAIN = dict(microphone="M", interface="ADC", input="in-1", route="direct", rate_hz=48000,
             gain_db=20, pad_db=0, phantom=True, orientation="forward", direction="on-axis")


def request():
    scope = dict(weighting="Z", band_hz=[0, 24000])
    pre = dict(id="before", dbfs=-20, spl_db=94, clipped=False, **scope)
    return dict(method="calibrator", reference="virtual reference", chain=CHAIN, **scope,
                uncertainty_db=0.25, max_drift_db=0.5, max_residual_db=0.5, min_clearance_db=10,
                pre=pre, post=dict(pre, id="after", dbfs=-19.75), noise_dbfs=[-86, -84],
                steps=[dict(spl_db=40, readings_dbfs=[-74, -73.9], clipped=False),
                       dict(spl_db=100, readings_dbfs=[-14, -14.1], clipped=False),
                       dict(spl_db=110, readings_dbfs=[-6, -6.1], clipped=False)])


class Calibration(unittest.TestCase):
    def test_published_weighting_and_relative_gain(self):
        # NTi Audio octave-band table, 0.1 dB rounding and nominal centers.
        for hz, a, c in [(63, -26.2, -0.8), (1000, 0, 0), (8000, -1.1, -3.0)]:
            x = np.cos(2 * np.pi * hz / 48000 * np.arange(48000)) / 4
            z = level(x, 48000)
            self.assertAlmostEqual(z["dbfs"], -15.0514997832, places=8)
            self.assertIsNone(z["spl_db"])
            for name, correction in [("A", a), ("C", c)]:
                measured = level(x, 48000, weighting=name)["dbfs"]
                self.assertAlmostEqual(measured - z["dbfs"], correction, delta=0.1)
        self.assertAlmostEqual(level(2 * x, 48000)["dbfs"] - z["dbfs"], 6.0206, delta=0.0001)

    def test_history_and_geometry_survive_export(self):
        from audio_investigation.acoustics.measurements import estimate

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        p = root / "profile"
        p.write_text("hz,response_db\n100,-1\n300,-3\n")
        profile = read_table(p, kind="calibration", metadata=dict(
            microphone="M", orientation="forward", direction="on-axis"))
        chain = dict(CHAIN, profile_column="response_db", profile_sha256=profile.summary()["source"]["sha256"])
        path = root / "response"
        path.write_text("hz,magnitude_db,phase_deg\n200,-2,90\n")
        data = read_table(path, metadata=dict(chain=chain, history=[]))
        fixed = correct(data, profile, chain=chain)
        self.assertAlmostEqual(fixed.complex_values()[0], 1j, delta=1e-12)
        write_table(fixed, root / "fixed")
        with self.assertRaisesRegex(AudioError, "corrected"):
            correct(read_table(root / "fixed"), profile, chain=chain)
        rotated = dict(chain, orientation="up")
        with self.assertRaisesRegex(AudioError, "orientation"):
            correct(read_table(path, metadata=dict(chain=rotated, history=[])), profile, chain=rotated)
        changed = dict(chain=chain, direction="off-axis", history=[])
        with self.assertRaisesRegex(AudioError, "direction"):
            correct(read_table(path, metadata=changed), profile, chain=chain)
        mic = AcousticData("recording", ["sample_fs"], np.full((480, 1), .1), source=dict(id="raw"),
                           metadata=dict(changed, rate_hz=48000))
        with self.assertRaisesRegex(AudioError, "direction"):
            level(mic, 48000, profile=profile, band_hz=[100, 300])
        x = np.zeros(480)
        x[240] = .25
        measured = AcousticData("recording", ["sample_fs"], x[:, None] / 2, source=dict(id="raw"),
                                metadata=dict(changed, rate_hz=48000))
        transfer = estimate(x, measured, 48000, band_hz=[100, 300]).table()
        with self.assertRaisesRegex(AudioError, "direction"):
            correct(transfer, profile, chain=chain)
        with self.assertRaisesRegex(AudioError, "history"):
            correct(read_table(path, metadata=dict(chain=chain)), profile, chain=chain)

    def test_profile_requires_bracketing_samples_in_one_supported_interval(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        p = root / "profile"
        p.write_text("hz,correction_db\n500,0\n1000,0\n3000,12\n4000,12\n")
        profile = read_table(p, kind="calibration", metadata=dict(
            microphone="M", orientation="forward", direction="on-axis", supported_hz=[[500, 1200], [3000, 4000]]))
        chain = dict(CHAIN, profile_column="correction_db", profile_sha256=profile.summary()["source"]["sha256"])
        path = root / "response"
        # The target is inside a declared band but its upper interpolation point is across the gap.
        path.write_text("hz,magnitude_db\n1100,0\n")
        with self.assertRaisesRegex(AudioError, "support"):
            correct(read_table(path, metadata=dict(chain=chain, history=[])), profile, chain=chain)
        tone = np.sin(np.arange(480) * np.pi/12) / 4
        with self.assertRaisesRegex(AudioError, "support"):
            level(tone, 48000, band_hz=[2000, 2000], profile=profile, chain=chain, history=[])
        path.write_text("hz,magnitude_db\n1000,0\n3000,0\n")
        edges = correct(read_table(path, metadata=dict(chain=chain, history=[])), profile, chain=chain)
        np.testing.assert_array_equal(edges.data[:, 1], [0, 12])

    def test_scoped_checks_and_range_after_compression(self):
        run = request()
        cal = calibrate(run)
        self.assertEqual(cal["noise_floor_dbfs"], -84)
        self.assertEqual(cal["usable_range_spl_db"], [40, 100])
        x = np.full(120, 0.1)
        known = level(x, 48000, chain=CHAIN, calibration=cal)
        self.assertAlmostEqual(known["spl_db"], 94)
        self.assertGreaterEqual(known["uncertainty_db"], 0.5)
        self.assertIsNone(level(x * 5, 48000, chain=CHAIN, calibration=cal)["spl_db"])
        changed = level(x, 48000, chain=dict(CHAIN, pad_db=10), calibration=cal)
        self.assertIn("chain changed", changed["reasons"][0])
        self.assertIsNone(changed["spl_db"])
        self.assertAlmostEqual(changed["dbfs"], -20)
        scaled = level(1.5*x, 48000, chain=CHAIN, calibration=cal, history=[dict(op="gain", factor=1.5)])
        self.assertIsNone(scaled["spl_db"])
        self.assertAlmostEqual(scaled["dbfs"], 20*np.log10(.15))
        run["post"]["dbfs"] = -19
        self.assertIsNone(level(x, 48000, chain=CHAIN, calibration=calibrate(run))["spl_db"])
        run["method"] = "meter"
        run["post"].update(dbfs=-20, weighting="C")
        self.assertIn("weighting", calibrate(run)["reasons"][0])

    def test_equipment_reference_is_an_estimate_and_missing_sensitivity_is_relative(self):
        config = request()
        for key in ("pre", "post", "steps", "noise_dbfs"):
            del config[key]
        config.update(method="sensitivity", volts_peak_fs=1)
        # 0.01 V/Pa at 20 dB gain gives 0.1 FS RMS for 1 Pa.
        x = np.full(120, 0.1)
        missing = level(x, 48000, chain=CHAIN, calibration=calibrate(config))
        self.assertIsNone(missing["spl_db"])
        self.assertAlmostEqual(missing["dbfs"], -20)
        estimated = level(x, 48000, chain=CHAIN,
                          calibration=calibrate(dict(config, sensitivity_dbv_pa=-40)))
        self.assertAlmostEqual(estimated["spl_db"], 93.9794, delta=0.0001)
        self.assertEqual(estimated["absolute_status"], "estimate")

    def test_absolute_repeats_keep_calibration_and_weighting_separate_from_transfer(self):
        from audio_investigation.acoustics.measurements import estimate
        from audio_investigation.acoustics.quality import assess, observe_transfer

        x = np.random.default_rng(42).uniform(-.3, .3, 480)
        bands = [[0, 24000]]
        conditions = dict(position="center", chain=CHAIN)
        rows = []
        for role, gain, name in (("fit", .5, "one"), ("repeat", .501, "two")):
            y = gain*x
            t = estimate(x, y, 48000, time_reference="tap")
            # Even identical offsets from a revised chain check require reconciliation.
            absolute = level(y, 48000, chain=CHAIN, calibration=calibrate(dict(request(), reference=name)))
            rows.append(observe_transfer(t, bands, source=role, role=role, conditions=conditions,
                                         chain_ok=True, environment_ok=True, control_ok=True, timing_ok=True,
                                         absolute_level=absolute))
        policy = dict(bands_hz=bands, method=rows[0]["method"], control=rows[0]["control"],
                      conditions=conditions, minimum_change_db=1, max_repeat_db=.5)
        requested = ["tonal", "absolute", "restriction"]
        self.assertEqual(assess(policy, rows, purposes=requested)["eligible"],
                         dict(tonal=bands, absolute=[], restriction=[]))
        # Identical calibrations can also hide a level change when the reference
        # and return move together. Absolute comparisons use the SPL readings.
        from audio_investigation.acoustics.quality import compare
        first, second = [row["bands"][0]["absolute"] for row in rows]
        second["calibration_id"] = first["calibration_id"]
        comparison = [dict(band_hz=bands[0], benefit_db=1.1)]
        matched = assess(policy, rows, purposes=requested)
        self.assertEqual(matched["eligible"]["absolute"], bands)
        self.assertEqual(compare(matched, comparison)["bands"][0]["decision"], "resolvable improvement")
        self.assertEqual(compare(matched, comparison, purpose="absolute")["bands"][0]["decision"], "unresolved")
        second["weighting"] = "A"
        self.assertEqual(assess(policy, rows, purposes=requested)["eligible"]["restriction"], [])
        second.update(weighting="Z", spl_db=first["spl_db"] + 6)
        self.assertEqual(assess(policy, rows, purposes=requested)["eligible"],
                         dict(tonal=bands, absolute=[], restriction=[]))

    def test_decoded_level_witness_keeps_known_capture_constraints(self):
        from audio_investigation.acoustics.measurements import estimate
        from audio_investigation.acoustics.quality import observe_transfer

        x = np.random.default_rng(42).uniform(-.3, .3, 480)
        calibration = calibrate(request())
        y = x / 2
        reading = level(y, 48000, chain=CHAIN, calibration=calibration)
        self.assertEqual(reading["absolute_status"], "calibrated")
        meta = dict(rate_hz=48000, chain=CHAIN, calibration=calibration["id"], history=[])
        for change in [{}, dict(orientation="up"), dict(gain_db=30),
                       dict(history=[dict(op="gain", factor=2)]), dict(weighting="A"),
                       dict(calibration=calibrate(dict(request(), reference="replacement"))["id"])]:
            with self.subTest(change=change):
                mic = AcousticData("recording", ["sample_fs"], y[:, None], metadata={**meta, **change},
                                   source=dict(id="window"))
                direct = level(mic, 48000, calibration=calibration)
                row = observe_transfer(estimate(x, mic, 48000, time_reference="input"), [[0, 24000]],
                                       source="take", role="fit", conditions={}, control_ok=True,
                                       chain_ok=True, environment_ok=True, absolute_level=reading)
                self.assertEqual(direct["absolute_status"], "withheld" if change else "calibrated")
                self.assertAlmostEqual(direct["dbfs"], reading["dbfs"])
                self.assertEqual(row["bands"][0]["absolute_ok"], not change)
                self.assertAlmostEqual(row["bands"][0]["level_db"], -6.0206, delta=.0001)

        mic = AcousticData("recording", ["sample_fs"], y[:, None], metadata=dict(meta, gain_db=20),
                           source=dict(id="window"))
        for declared in [dict(gain_db=30), dict(history=[dict(op="gain", factor=2)])]:
            with self.subTest(declared=declared):
                row = observe_transfer(estimate(x, mic, 48000), [[0, 24000]], source="take", role="fit",
                                       conditions=declared, control_ok=True, chain_ok=True, environment_ok=True,
                                       absolute_level=reading)
                self.assertFalse(row["bands"][0]["absolute_ok"])
                self.assertAlmostEqual(row["bands"][0]["level_db"], -6.0206, delta=.0001)
