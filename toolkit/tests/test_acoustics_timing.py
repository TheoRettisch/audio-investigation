import unittest

import numpy as np

from audio_investigation.acoustics.exchange import AcousticData
from audio_investigation.acoustics.timing import clock_fit, compare


def impulse(x, *, timing=None, **metadata):
    reference = dict(kind="electrical", tap="filter input", endpoint="microphone", clock="ADC",
                     epoch="run-1", stable=True, uncovered=[], distance_m=1,
                     upstream=[dict(start="source", stop="filter input", seconds=0.005)])
    reference.update(timing or {})
    info = dict(rate_hz=48000, time_reference="input", time_origin_s=0, position="center", timing=reference)
    info.update(metadata)
    return AcousticData("impulse", ["sample_fs"], x[:, None], source={"type": "synthetic"}, metadata=info)


class Timing(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros(2048)
        self.x[48] = 1
        self.y = -np.roll(self.x, 24) / 2

    def test_inversion_and_shared_latency_do_not_count_distance_twice(self):
        a, b = impulse(self.x), impulse(self.y)
        cold = compare(a, b, max_lag_frames=96, assumed_temperature_c=5)
        warm = compare(a, b, max_lag_frames=96, assumed_temperature_c=25)
        self.assertAlmostEqual(cold["relative_driver_delay_s"], 0.0005)
        self.assertEqual(cold["proposal"]["delay_path"], "left")
        self.assertEqual(cold["proposal"]["relative_polarity"], -1)
        self.assertEqual(cold["proposal"], warm["proposal"])
        pair = cold["comparisons"][0]
        self.assertGreater(pair["left"]["propagation"]["seconds"],
                           warm["comparisons"][0]["left"]["propagation"]["seconds"])
        self.assertEqual(pair["right"]["source_frame"], 72)
        self.assertAlmostEqual(pair["right"]["latency"]["total_s"], 0.0065)
        for group in pair["correlation"]["relative_group_delay"]:
            self.assertAlmostEqual(group["median_s"], 0.0005, places=10)

    def test_late_louder_echo_cannot_override_direct_or_periodic_ambiguity(self):
        self.y[120] = 0.9
        result = compare(impulse(self.x), impulse(self.y, timing={"known_arrival_frame": 72}), max_lag_frames=96)
        evidence = result["comparisons"][0]
        self.assertEqual(evidence["right"]["first_frame"], 72)
        self.assertEqual(evidence["correlation"]["peaks"][0]["lag_frames"], 72)
        self.assertIn("Correlation disagrees with first arrivals", result["reasons"])
        self.assertIsNone(result["proposal"])
        periodic = impulse(np.sin(np.arange(2048) * (np.pi / 24)))
        result = compare(periodic, periodic, max_lag_frames=96)
        peaks = result["comparisons"][0]["correlation"]["peaks"]
        self.assertTrue({0, 48} <= {p["lag_frames"] for p in peaks if p["competitive"]})
        self.assertIsNone(result["proposal"])

    def test_motion_and_relocated_repeats_cannot_supply_a_fixed_alignment(self):
        center = dict(frame="head", xyz_m=[0, 0, 0], precision_m=.005)
        left, right = impulse(self.x, **center), impulse(self.y, **center)
        moving = impulse(self.y, moving=True, **center)
        result = compare(left, moving, max_lag_frames=96)
        self.assertIsNone(result["proposal"])
        self.assertIsNone(result["comparisons"][0]["polarity"])
        self.assertFalse(result["comparisons"][0]["correlation"]["relative_group_delay"])
        conflict = compare(left, impulse(self.y, reference_tap="filter output", **center), max_lag_frames=96)
        self.assertIn("Conflicting reference tap", conflict["reasons"])
        self.assertIsNone(conflict["proposal"])
        shifted = dict(center, xyz_m=[0, .06, 0])
        a, b = impulse(.9*self.x, **shifted), impulse(.9*self.y, **shifted)
        mismatch = compare(left, b, max_lag_frames=96)
        self.assertIsNone(mismatch["proposal"])
        self.assertIn("Mismatched measurement coordinates", mismatch["reasons"])
        repeated = compare(left, right, max_lag_frames=96, repeats=[(a, b)])
        self.assertAlmostEqual(repeated["comparisons"][1]["difference_s"], .0005)
        self.assertIsNone(repeated["repeat_spread_s"])
        self.assertIsNone(repeated["proposal"])

    def test_clock_slope_jump_and_repeat_inconsistency(self):
        report = clock_fit([[0, 4], [480000, 480028]], 48000, clock="ADC", reference_clock="source")
        self.assertAlmostEqual(report["rate_difference_ppm"], 50)
        self.assertFalse(report["stable"])  # Two markers cannot test a step.
        witness = dict(kind="markers", reference_clock="source",
                       markers=[[0, 0], [100, 100], [200, 200], [300, 300]])
        switched = dict(witness, markers=[[0, 0], [100, 100], [200, 208], [300, 308]])
        bad = compare(impulse(self.x, timing=witness), impulse(self.y, timing=switched), max_lag_frames=96)
        self.assertIn("Clock discontinuity or nonsteady reference", bad["reasons"])
        self.assertIsNone(bad["proposal"])
        restarted = compare(impulse(self.x), impulse(self.y, timing={"epoch": "run-2"}), max_lag_frames=96)
        self.assertIn("Independent clocks or epochs need matched marker evidence", restarted["reasons"])
        self.assertIsNone(restarted["proposal"])
        mapped = impulse(self.y, timing=dict(witness, epoch="run-2"))
        restored = compare(impulse(self.x, timing=witness), mapped, max_lag_frames=96)
        self.assertAlmostEqual(restored["relative_driver_delay_s"], 0.0005)
        shifted = dict(witness, epoch="run-2", markers=[[0, 4], [100, 104], [200, 204], [300, 304]])
        conflicting = compare(impulse(self.x, timing=witness), mapped, max_lag_frames=96,
                              repeats=[(impulse(self.x, timing=witness), impulse(self.y, timing=shifted))])
        self.assertIn("Duplicate sample pair has conflicting timing evidence", conflicting["reasons"])
        self.assertIsNone(conflicting["proposal"])
        run = compare(impulse(self.x), impulse(self.y), max_lag_frames=96,
                      repeats=[(impulse(self.x), impulse(np.roll(self.y, 4)))])
        self.assertAlmostEqual(run["repeat_spread_s"], 4 / 48000)
        self.assertIsNone(run["proposal"])
