from pathlib import Path
import tempfile
import unittest

from audio_investigation import AudioError
from audio_investigation.acoustics.measurements import moving_average
from audio_investigation.acoustics.quality import assess
from audio_investigation.acoustics.spatial import Layout, curve_id, fit_uncertainty


def record(plan, time, values, *, chain="adc", identity=None, location=None):
    point = plan.next()["position"]
    if plan.next()["action"] == "place":
        plan.confirm(point["id"], time_s=time, temperature_c=20)
    conditions = dict(position=point["id"], seat=point["seat"], orientation=point["orientation"], chain=chain)
    conditions.update(location or {})
    scope = dict(conditions=conditions, method="sweep", control="ref")
    bands = [[75, 85], [95, 105], [145, 155]]
    policy = dict(**scope, bands_hz=bands, minimum_change_db=1, max_repeat_db=0.5)
    source = f"take-{time}"
    takes = [dict(**scope, source=name, role=role, clipped=False, environment_ok=True,
                  chain_ok=True, control_ok=True,
                  bands=[dict(band_hz=b, level_db=v + delta, coverage=1, excited=True)
                         for b, v in zip(bands, values)])
             for name, role, delta in [(source, point["role"], 0), (source + "-r", "repeat", 0.1)]]
    if identity:
        takes[0]["evidence_id"] = identity
    return plan.record(assess(policy, takes, purposes=["tonal"]), values, source=source)


class Spatial(unittest.TestCase):
    center = [0, -9, 4]
    left = [-9, 0, 4]

    def contrast(self, left, **options):
        plan = Layout([80, 100, 150], **options)
        for t, curve in enumerate([self.center, self.center, left]):
            self.assertEqual(plan.next()["position"]["id"], "driver-left" if t == 2 else "driver-center")
            record(plan, t, curve)
        self.assertEqual(plan.next()["position"]["id"], "driver-center")
        return plan

    def test_move_after_resolved_variation_only_with_budget_to_revisit(self):
        stable = self.contrast([0.1, -8.9, 4], spatial_threshold_db=0)
        self.assertEqual(record(stable, 3, self.center)["action"], "stop")
        limited = self.contrast(self.left, max_takes=6)
        self.assertEqual(record(limited, 3, self.center)["action"], "stop")
        plan = self.contrast(self.left)
        next_move = record(plan, 3, self.center)
        self.assertEqual(next_move["action"], "place")
        self.assertIn(next_move["position"]["id"], {"driver-forward", "driver-up", "driver-right"})
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "layout.json"
        plan.save(path)
        restored = Layout.load(path)
        self.assertEqual(restored.next(), next_move)
        self.assertIn(next_move["position"]["id"], restored.summary()["unvisited"])
        rows = restored.fit_rows()
        self.assertEqual([r["response_db"] for r in rows], [self.center, self.left])
        self.assertEqual(fit_uncertainty(rows[0], plan.frequencies_hz), [0.1] * 3)
        rows[0]["response_db"] = self.left
        with self.assertRaisesRegex(AudioError, "measured band"):
            fit_uncertainty(rows[0], plan.frequencies_hz)

    def test_reported_location_must_agree_with_planned_and_confirmed_point(self):
        plan = Layout([80, 100, 150], max_takes=5)
        center = dict(frame="driver-head", xyz_m=[0, 0, 0], precision_m=.005)
        record(plan, 0, self.center, location=center)
        record(plan, 1, self.center, location=center)
        plan.confirm("driver-left", time_s=2, xyz_m=[-.084, 0, 0])
        with self.assertRaisesRegex(AudioError, "planned placement"):
            record(plan, 2, self.left, location=center)
        left = dict(center, xyz_m=[-.08, 0, 0])
        with self.assertRaisesRegex(AudioError, "confirmed placement"):
            record(plan, 2, self.left, location=dict(left, xyz_m=[-.076, 0, 0]))
        with self.assertRaisesRegex(AudioError, "too coarse"):
            record(plan, 2, self.left, location=dict(left, precision_m=.01))
        with self.assertRaisesRegex(AudioError, "frame differs"):
            record(plan, 2, self.left, location=dict(left, frame="passenger"))
        record(plan, 2, self.left, location=left)
        record(plan, 3, self.center, location=center)
        plan.freeze(claim="driver region", candidate="v1")
        with self.assertRaisesRegex(AudioError, "planned placement"):
            record(plan, 4, self.center, location=center)
        self.assertEqual(plan.next()["action"], "measure")
        check = dict(center, xyz_m=plan.next()["position"]["xyz_m"])
        record(plan, 4, self.center, location=check)
        plan.seal("assessment")
        self.assertTrue(plan.summary()["seats"]["driver"]["regional_support"])

    def test_band_power_does_not_bind_the_frequency_of_a_dip(self):
        plan = self.contrast(self.left)
        record(plan, 3, self.center)
        row = plan.fit_rows()[0]
        hz = [80, 82, 100, 150]
        # Power ratios 1.75 and 0.25 have unit mean in the first band.
        values = [2.430380486862944, -6.020599913279624, -9, 4]
        row["response_db"] = values
        with self.assertRaisesRegex(AudioError, "Bind the exact curve"):
            fit_uncertainty(row, hz)
        q = row["quality"]
        q["observations"][0]["provenance"] = dict(curve_id=curve_id(hz, values))
        row["quality"] = assess(q["policy"], q["observations"], purposes=["tonal"])
        self.assertEqual(fit_uncertainty(row, hz), [0.1] * 4)
        values[0], values[1] = values[1], values[0]
        with self.assertRaisesRegex(AudioError, "does not match the quality curve"):
            fit_uncertainty(row, hz)

    def test_drift_or_chain_change_forces_setup_check_before_fitting(self):
        plan = self.contrast(self.left)
        result = record(plan, 3, [0, -8.5, 4])
        self.assertEqual(result["action"], "check_setup")
        self.assertIn("100 Hz", result["reason"])
        with self.assertRaisesRegex(AudioError, "setup hold"):
            plan.fit_rows()
        plan.restart("Restored gain")
        self.assertEqual(plan.fit_rows(), [])
        self.assertEqual(plan.summary()["remaining_takes"], 8)
        record(plan, 4, self.center)
        self.assertEqual(record(plan, 5, self.center, chain="other")["action"], "check_setup")

    def test_no_inferred_placement_or_regional_credit_from_motion_and_repeats(self):
        plan = Layout([80, 100, 150], layout="point", center_repeats=4)
        request = plan.next()
        with self.assertRaisesRegex(AudioError, "Confirm"):
            plan.record({}, self.center, source="unconfirmed")
        plan.add_moving(moving_average([0, 1, 0, -1] * 2, 8000, window_frames=4))
        self.assertEqual(plan.next(), request)
        plan.confirm("driver-center", time_s=0)
        self.assertEqual(Layout.from_dict(plan.to_dict()).next()["action"], "measure")
        for t in range(4):
            record(plan, t, self.center)
        report = plan.summary()
        self.assertFalse(report["moving"][0]["phase_available"])
        self.assertFalse(report["moving"][0]["fixed_location_credit"])
        seat = report["seats"]["driver"]
        self.assertEqual((seat["center_visits"], seat["distinct_positions"]), (4, 1))
        self.assertFalse(seat["regional_support"])

    def test_initially_disjoint_points_cannot_merge_during_verification(self):
        fixed = dict(seat="driver", frame="head", orientation="forward", precision_m=.005)
        points = [dict(fixed, id=name, role=role, center=name == "center", xyz_m=[x, 0, 0])
                  for name, role, x in [("center", "fit", 0), ("side", "fit", .05), ("check", "verification", .011)]]
        plan = Layout([80, 100, 150], layout="manual", positions=points, max_takes=5)
        for t, x in enumerate((.004, .004, .05, .004)):
            record(plan, t, self.center, location=dict(fixed, xyz_m=[x, 0, 0]))
        plan.freeze(claim="driver region", candidate="v1")
        # Both requested positions were valid. Each witness fits its own
        # tolerance but 3 mm of observed separation cannot establish a second point.
        with self.assertRaisesRegex(AudioError, "Overlapping observed"):
            plan.confirm("check", time_s=4, xyz_m=[.007, 0, 0])
        plan.confirm("check", time_s=4)
        with self.assertRaisesRegex(AudioError, "Overlapping observed"):
            record(plan, 4, self.center, location=dict(fixed, xyz_m=[.007, 0, 0]))
        record(plan, 4, self.center, location=dict(fixed, xyz_m=[.015, 0, 0]))
        plan.seal("assessment")
        self.assertTrue(Layout.from_dict(plan.to_dict()).summary()["seats"]["driver"]["regional_support"])

    def test_reserved_alias_and_consumed_checks_cannot_supply_fresh_verification(self):
        point = dict(id="fit", seat="driver", center=True, role="fit", frame="head",
                     xyz_m=[0, 0, 0], precision_m=0.01, orientation="forward")
        alias = dict(point, id="renamed", center=False, role="verification", xyz_m=[0.009, 0, 0])
        with self.assertRaisesRegex(AudioError, "Overlapping"):
            Layout([80], layout="manual", positions=[point, alias])
        plan = self.contrast(self.center)
        record(plan, 3, self.center)
        frozen = dict(claim="driver region", candidate="v1")
        position = plan.freeze(**frozen)["position"]["id"]
        with self.assertRaisesRegex(AudioError, "Evidence reused"):
            record(plan, 4, self.center, identity="take-1")
        record(plan, 4, self.center)
        self.assertNotIn("response_db", plan.summary()["observations"][-1])
        self.assertEqual(len(plan.fit_rows()), 2)
        with self.assertRaisesRegex(AudioError, "revision"):
            plan.verification_rows(claim="driver region", candidate="v2")
        self.assertEqual(plan.verification_rows(**frozen)[0]["position"], position)
        with self.assertRaisesRegex(AudioError, "after sealing"):
            plan.release(position, purpose="inspect", authorization="owner")
        plan.seal("assessment-1")
        self.assertTrue(plan.summary()["seats"]["driver"]["regional_support"])
        plan.release(position, purpose="inspect", authorization="owner")
        with self.assertRaisesRegex(AudioError, "purpose"):
            plan.consume(position, purpose="train", revision="v2")
        plan.consume(position, purpose="inspect", revision="v2")
        resumed = Layout.from_dict(plan.to_dict())
        self.assertEqual(resumed.verification_rows(**frozen), [])
        self.assertFalse(resumed.summary()["seats"]["driver"]["regional_support"])
        self.assertEqual(resumed.summary()["needs_fresh_verification"][0]["revision"], "v2")
        self.assertFalse(resumed.exploratory_row(position, purpose="inspect", revision="v2")["independent"])
