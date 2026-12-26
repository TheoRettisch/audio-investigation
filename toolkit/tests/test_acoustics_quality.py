from copy import deepcopy
import unittest

import numpy as np

from audio_investigation import AudioError
from audio_investigation.acoustics.excitation import generate
from audio_investigation.acoustics.measurements import estimate
from audio_investigation.acoustics.quality import assess, compare, observe_transfer, verify
from audio_investigation.acoustics.reflections import analyze


class Quality(unittest.TestCase):
    def setUp(self):
        scope = dict(method="sweep", control="reference", conditions={"position": "center"})
        self.policy = dict(**scope, bands_hz=[[50, 100], [100, 200]], minimum_change_db=1, max_repeat_db=0.5)
        self.rows = [dict(**scope, source=name, role=role, clipped=False, chain_ok=True, control_ok=True,
                          environment_ok=True, timing_ok=False, phase_ok=True,
                          bands=[dict(band_hz=[50, 100], level_db=value, coverage=1, excited=True)])
                     for name, role, value in (("t1", "fit", -3), ("t2", "repeat", -2.8))]

    def test_quality_by_purpose_survives_reopening_but_stale_support_fails(self):
        q = assess(self.policy, self.rows)
        self.assertEqual(q["eligible"], {"tonal": [[50, 100]], "alignment": []})
        self.assertEqual(q["bands"][0]["uses"]["alignment"]["status"], "invalid")
        self.assertIsNone(q["bands"][1]["support"][0]["level_db"])
        with self.assertRaisesRegex(AudioError, "Stale acoustic source"):
            verify(q, current_sources=["t1", "t3"])
        edited = deepcopy(q)
        edited["eligible"]["alignment"].append([50, 100])
        with self.assertRaisesRegex(AudioError, "eligibility changed"):
            verify(edited)
        self.rows[1]["clipped"] = True
        bad = assess(self.policy, self.rows)
        self.assertIn("t2 clipped failed", bad["bands"][0]["uses"]["tonal"]["reasons"])
        self.assertFalse(bad["eligible"]["tonal"])
        self.assertEqual(verify(q), q)  # Recompute the frozen input, ignoring later caller mutations.

    def test_claimed_coverage_and_timing_cannot_override_a_gap_or_lost_phase(self):
        self.policy["conditions"].update(supported_hz=[[50, 70], [71, 200]], peak_centered=True)
        for row in self.rows:
            row["timing_ok"] = True
            row["bands"].append(dict(row["bands"][0], band_hz=[100, 200]))
        report = assess(self.policy, self.rows)
        self.assertEqual(report["eligible"], dict(tonal=[[100, 200]], alignment=[]))
        self.assertEqual(report["bands"][0]["uses"]["tonal"]["status"], "limited")
        self.assertTrue(any("centering" in reason for reason in report["bands"][1]["uses"]["alignment"]["reasons"]))

    def test_decision_subtracts_uncertainty_before_testing_inclusive_threshold(self):
        q = assess(self.policy, self.rows)
        for gain, expected in [(1.19999, "unresolved"), (1.2, "resolvable improvement"),
                               (1.20001, "resolvable improvement")]:
            result = compare(q, [dict(band_hz=[50, 100], benefit_db=gain)])
            self.assertEqual(result["bands"][0]["decision"], expected)
            self.assertEqual(result["bands"][1]["decision"], "unresolved")
        changed = compare(q, [dict(band_hz=[50, 100], benefit_db=1.2, uncertainty_db=0.1)])
        self.assertEqual(changed["bands"][0]["decision"], "unresolved")
        self.rows[1]["bands"][0]["level_db"] = -2.4
        noisy = assess(self.policy, self.rows)
        self.assertEqual(noisy["bands"][0]["uses"]["tonal"]["status"], "inconclusive")
        self.assertEqual(noisy["policy"]["max_repeat_db"], 0.5)

    def test_measured_sweeps_bind_actual_support_and_conditions(self):
        control = generate(dict(version=1, family="log_sweep", rate_hz=48000, frames=4752, tail_frames=48,
                                frequencies_hz=[100, 10000], peak_fs=0.25))
        bands = [[20, 40], [200, 400]]
        rows = []
        for source, role, position in (("t1", "fit", "center"), ("t2", "repeat", "nearby")):
            t = estimate(control, control.samples / 2, 48000, time_reference="input")
            views = analyze(t.impulse, direct_frames=256, gate_frames=[512])
            rows.append(observe_transfer(t, bands, views=views, source=source, role=role,
                                         conditions={"position": position}, control_ok=True,
                                         chain_ok=True, environment_ok=True))
        self.assertEqual(rows[0]["control"], control.metadata["excitation"]["recipe_id"])
        self.assertEqual(rows[0]["bands"][0]["coverage"], 0)
        self.assertAlmostEqual(rows[0]["bands"][1]["level_db"], -6.0206, delta=0.0001)
        policy = dict(self.policy, method=rows[0]["method"], control=rows[0]["control"], bands_hz=bands)
        quality = assess(policy, rows)
        self.assertFalse(quality["eligible"]["tonal"])
        reasons = quality["bands"][1]["uses"]["tonal"]["reasons"]
        self.assertIn("t2 conditions mismatch", reasons)
        self.assertIn("t2 dependent observation", reasons)
        self.assertEqual(quality["bands"][1]["independent_count"], 1)

    def test_alignment_uses_unshifted_repeat_phase_in_each_band(self):
        # Integer-cycle carriers and their Hann neighbors. The first pair
        # straddles the phase cut. Only the second carrier reverses polarity.
        time = 2*np.pi*np.arange(480)/480
        high = np.cos(20*time)
        control = .25 * (np.cos(10*time) + high)
        bands = [[900, 1100], [1900, 2100]]

        def take(role, degrees, sign, tap="input"):
            y = .125 * (np.cos(10*time + np.deg2rad(degrees)) + sign*high)
            measured = estimate(control, y, 48000, time_reference=tap)
            return observe_transfer(measured, bands, source=role, role=role, conditions=self.policy["conditions"],
                                    control_ok=True, chain_ok=True, environment_ok=True, timing_ok=True)

        fit = take("fit", 179, 1)
        repeat = take("repeat", -179, -1)
        policy = dict(self.policy, bands_hz=bands, method=fit["method"], control=fit["control"])
        q = verify(assess(policy, [fit, repeat]))
        self.assertEqual(q["eligible"], dict(tonal=bands, alignment=[bands[0]]))
        low, high_use = [b["uses"]["alignment"] for b in q["bands"]]
        self.assertAlmostEqual(low["phase_span_upper_deg"], 2)
        self.assertAlmostEqual(high_use["phase_span_upper_deg"], 180)
        self.assertEqual(high_use["status"], "invalid")
        self.assertFalse(assess(dict(policy, max_phase_deg=1), [fit, repeat])["eligible"]["alignment"])
        moved = assess(policy, [fit, take("repeat", -179, 1, tap="output")])
        self.assertEqual(moved["eligible"], dict(tonal=bands, alignment=[]))
        repeat["bands"][1]["phase"] = fit["bands"][1]["phase"]
        with self.assertRaisesRegex(AudioError, "Changed transfer phase evidence"):
            assess(policy, [fit, repeat])

    def test_whole_cycle_slip_at_a_single_bin_needs_an_adjacent_timing_check(self):
        control = generate(dict(version=1, family="log_sweep", rate_hz=48000, frames=4752, tail_frames=48,
                                frequencies_hz=[100, 10000], peak_fs=.25))
        bands = [[995, 1005]]  # Only the 1 kHz bin. A 48-frame delay rotates it by exactly one turn.
        rows = []
        for role, delay in (("fit", 0), ("repeat", 48)):
            data = np.roll(control.samples, delay) / 2
            t = estimate(control, data, 48000, time_reference="input")
            rows.append(observe_transfer(t, bands, source=role, role=role, conditions=self.policy["conditions"],
                                         control_ok=True, chain_ok=True, environment_ok=True, timing_ok=True))
        policy = dict(self.policy, bands_hz=bands, method=rows[0]["method"], control=rows[0]["control"])
        single = assess(policy, rows[:1])["bands"][0]["uses"]["alignment"]
        self.assertIsNone(single.get("phase_span_upper_deg"))
        q = assess(policy, rows)
        self.assertEqual(q["eligible"], dict(tonal=bands, alignment=[]))
        alignment = q["bands"][0]["uses"]["alignment"]
        self.assertAlmostEqual(alignment["phase_span_upper_deg"], 0)
        self.assertAlmostEqual(alignment["group_delay_span_upper_frames"], 48)

    def test_sweep_averaging_cannot_hide_repeat_variation_or_reuse_of_raw_windows(self):
        control = generate(dict(version=1, family="log_sweep", rate_hz=48000, frames=4798, tail_frames=2,
                                frequencies_hz=[200, 10000], peak_fs=.2, repeats=2))
        conditions = self.policy["conditions"]
        bands = [[500, 2000]]

        def quality(first, second, *, delays=None):
            rows = []
            for name, gains in (("fit", first), ("repeat", second)):
                returned = control.samples * np.repeat(gains, 4800)
                if delays:
                    returned = np.concatenate([np.roll(part, delay)
                                               for part, delay in zip(np.split(returned, 2), delays[name])])
                transfer = estimate(control, returned, 48000, time_reference="input", independent=True,
                                    repeat_conditions=[conditions, conditions])
                row = observe_transfer(transfer, bands, source=name, role=name, conditions=conditions,
                                       control_ok=True, chain_ok=True, environment_ok=True, timing_ok=True)
                rows.append(row)
            return assess(dict(self.policy, bands_hz=bands, method=row["method"], control=row["control"]), rows)

        variable = quality([.1, .9], [.2, .8])
        self.assertAlmostEqual(variable["bands"][0]["repeat_span_db"], 20*np.log10(9))
        self.assertFalse(variable["eligible"]["tonal"])
        close = quality([.5, .51], [.501, .509])
        self.assertEqual(close["eligible"], dict(tonal=bands, alignment=bands))
        self.assertEqual(compare(close, [dict(band_hz=bands[0], benefit_db=1.1)])["bands"][0]["decision"],
                         "unresolved")
        reused = quality([.5, .51], [.51, .501])
        self.assertEqual(reused["bands"][0]["independent_count"], 1)
        # The mean of equal 0- and 2-frame responses has the same phase as
        # a 1-frame response here. Both extremes must survive averaging.
        unstable = quality([.5, .501], [.502, .502], delays=dict(fit=[1, 1], repeat=[0, 2]))
        self.assertEqual(unstable["eligible"], dict(tonal=bands, alignment=[]))
        self.assertAlmostEqual(unstable["bands"][0]["uses"]["alignment"]["group_delay_span_upper_frames"], 2)

        # The window records, even with no metadata on the sample array,
        # bind a repeated sweep to its actual placement.
        left = dict(conditions, position="left")
        taken = estimate(control, control.samples * np.repeat([.5, .501], 4800), 48000,
                         independent=True, repeat_conditions=[left, left], time_reference="input")
        self.assertEqual(taken.table().metadata["position"], "left")
        with self.assertRaisesRegex(AudioError, "measured position differ"):
            observe_transfer(taken, bands, source="take", role="fit", conditions=conditions,
                             control_ok=True, chain_ok=True, environment_ok=True)

    def test_null_has_no_phase_even_when_the_surrounding_tonal_band_is_supported(self):
        x = np.zeros(128)
        x[64] = .5
        bands = [[11500, 12500]]
        rows = []
        for name, amplitude in (("fit", .25), ("repeat", .251)):
            y = np.zeros_like(x)
            y[[63, 65]] = amplitude  # A two-sample separation cancels at 12 kHz.
            t = estimate(x, y, 48000, time_reference="tap")
            rows.append(observe_transfer(t, bands, source=name, role=name, conditions=self.policy["conditions"],
                                         control_ok=True, chain_ok=True, environment_ok=True, timing_ok=True))
        result = assess(dict(self.policy, bands_hz=bands, method=rows[0]["method"], control=rows[0]["control"]), rows)
        self.assertEqual(result["eligible"], dict(tonal=bands, alignment=[]))

        # In a rendered sweep the same physical null usually leaves a
        # floating residual. A small genuine return remains distinguishable.
        control = generate(dict(version=1, family="log_sweep", rate_hz=48000, frames=4752, tail_frames=48,
                                frequencies_hz=[200, 10000], peak_fs=.2))
        source = control.samples
        echo = np.r_[np.zeros(24), source[:-24]]  # 180 degrees at 1 kHz.
        for ratio, supported in [(1., False), (.99, True)]:
            take = estimate(control, .5 * (source + ratio*echo), 48000, time_reference="input")
            row = observe_transfer(take, [[900, 1100]], source="echo", role="fit", conditions=self.policy["conditions"],
                                   control_ok=True, chain_ok=True, environment_ok=True, timing_ok=True)
            self.assertEqual(row["bands"][0]["phase_ok"], supported)
