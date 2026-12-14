import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import (
    AudioError, RawPCM, candidate_binding, candidate_selection, detect_events, local_output,
    open_audio,
)


def candidates(view, **options):
    result = detect_events(view, limit=50, **options).summary()["findings"]
    if result["omitted"]:
        raise AssertionError("Fixture exceeded test shortlist")
    return result["candidates"]


class Events(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "capture.wav"

    def scan(self, samples, *, rate=48000, **options):
        sf.write(self.path, samples, rate, subtype="DOUBLE")
        with open_audio(self.path) as source:
            return candidates(source.select(), **options)

    def test_signed_peaks_survive_crop_reordering_and_read_seams(self):
        samples = np.zeros((80000, 3))
        samples[[60000, 61920]] = [-0.75, 1, 0.75]
        samples[[47999, 76800]] = 1
        sf.write(self.path, samples, 48000, subtype="PCM_16")
        with open_audio(self.path) as source:
            view = source.select(48000, 76800, [2, 0])
            hits = candidates(view)
            with patch("audio_investigation._selection.block_frames", return_value=12001):
                self.assertEqual(candidates(view), hits)
        impulses = [h for h in hits if h["category"] == "impulse"]
        self.assertCountEqual(
            [(h["source_index"], h["start_frame"], h["stop_frame"], h["evidence"]["peak_fs"])
             for h in impulses],
            [(channel, f, f + 1, level) for channel, level in [(2, 0.75), (0, -0.75)]
             for f in (60000, 61920)],
        )
        self.assertAlmostEqual(impulses[0]["evidence"]["threshold_fs"], 10 ** 0.9 / 32768)

    def test_persistent_step_and_resolved_returns(self):
        samples = np.full(4800, -0.25)
        samples[2400:] = 0.25
        samples[3600:3603:2] = -0.75
        hits = self.scan(samples)
        step, = [h for h in hits if h["category"] == "step"]
        self.assertEqual((step["anchor_frame"], step["evidence"]["jump_fs"]), (2400, 0.5))
        self.assertEqual([h["anchor_frame"] for h in hits if h["category"] == "impulse"],
                         [3600, 3602])

    def test_same_excursion_needs_more_sensitivity_on_an_active_channel(self):
        samples = np.tile([1.0, -1.0], 2400)[:, None] * [0.001, 0.02]
        samples[2400] += 0.2
        for margin, expected in [(18, [0]), (12, [0, 1])]:
            hits = self.scan(samples, transient_db=margin)
            impulses = [h for h in hits if h["category"] == "impulse"]
            self.assertEqual([(h["source_index"], h["anchor_frame"]) for h in impulses],
                             [(i, 2400) for i in expected])

    def test_mute_and_nonzero_drop_straddle_a_processing_boundary(self):
        samples = np.tile([0.25, -0.25], 11000)
        pair = np.column_stack((samples, samples))
        # Start off the cell grid, so the edge cells mix both levels.
        start = 12007
        pair[start:start + 480] *= [0, 0.01]
        hits = self.scan(pair)
        gap, = [h for h in hits if h["category"] == "gap"]
        self.assertEqual((gap["source_index"], gap["start_frame"], gap["stop_frame"]),
                         (0, start, start + 480))
        drop, = [h for h in hits if h["category"] == "attenuation"]
        self.assertEqual(drop["source_index"], 1)
        self.assertAlmostEqual(drop["start_frame"], start, delta=96)
        self.assertAlmostEqual(drop["stop_frame"], start + 480, delta=96)
        self.assertAlmostEqual(drop["evidence"]["reduction_db"], 40, delta=0.1)
        self.assertGreater(drop["evidence"]["edge_resolution_frames"], 1)

    def test_overlong_drop_cannot_restart_inside_the_low_plateau(self):
        samples = np.tile([0.25, -0.25], 10000)
        samples[250 * 48:280 * 48] *= 0.01  # Continues into the next processing block.
        samples[320 * 48:340 * 48] *= 0.01
        drops = [h for h in self.scan(samples) if h["category"] == "attenuation"]
        self.assertEqual([(h["start_frame"], h["stop_frame"]) for h in drops], [(320 * 48, 340 * 48)])
        self.assertAlmostEqual(drops[0]["evidence"]["reduction_db"], 40)

    def test_cropped_fade_has_no_observed_recovery(self):
        hits = self.scan(np.r_[np.linspace(0.5, 0, 4800, endpoint=False), np.zeros(1000)])
        run, = [h for h in hits if h["category"] == "zero_run"]
        self.assertEqual((run["start_frame"], run["stop_frame"]), (4800, 5800))
        self.assertFalse(run["evidence"]["end_observed"])
        self.assertIn("missing_right", run["edge_flags"])
        self.assertFalse(any(h["category"] in ("attenuation", "gap") for h in hits))
        with open_audio(self.path) as source:
            scan = detect_events(source.select(4799, 4800)).summary()
            self.assertEqual(scan["support"]["changes"]["status"], "insufficient_frames")
            self.assertEqual(scan["findings"]["total"], 0)

    def test_tonal_decay_vs_broadband_burst_and_steady_line(self):
        rng = np.random.default_rng(8)
        samples = rng.normal(0, 0.001, (12000, 3))
        samples[:, 0] = 0
        n = np.arange(2400)
        samples[4800:7200, 0] = 0.5 * np.sin(2 * np.pi * n / 16) * np.exp(-n / 480)
        samples[4800, 0] = 1
        samples[4800:5040, 1] += rng.normal(0, 0.15, 240)
        samples[:, 2] = 0.5 * np.sin(2 * np.pi * np.arange(12000) / 48)
        hits = self.scan(samples)
        tail, = [h for h in hits if h["category"] == "ringing"]
        self.assertEqual(tail["source_index"], 0)
        self.assertAlmostEqual(tail["anchor_frame"], 4800, delta=240)
        evidence = tail["evidence"]
        self.assertAlmostEqual(evidence["frequency_hz"], 3000, delta=400)
        self.assertAlmostEqual(evidence["decay_db"], 20 * np.log10(np.e), delta=0.1)
        burst, = [h for h in hits if h["category"] == "burst"]
        self.assertEqual(burst["source_index"], 1)
        self.assertLess(burst["start_frame"], 5040)
        self.assertGreater(burst["stop_frame"], 4800)
        self.assertGreater(burst["evidence"]["rise_db"], 30)
        self.assertFalse(any(h["source_index"] == 2 and h["category"] != "repeat" for h in hits))

    def test_ringing_accepts_two_bins_but_checks_the_whole_decay(self):
        # Sweep through the centers of the first, middle and last 221-frame
        # windows. All three tones decay by over 12 dB in ten 44-frame hops.
        n = np.arange(661)
        samples = np.full((62 * 44, 3), 0.0001)
        for channel, bins in enumerate(((10, 11, 12), (14, 15, 16), (10, 13, 11))):
            frequency = np.interp(n, [110, 330, 550], bins)
            phase = 2 * np.pi * np.cumsum(frequency) / 221
            samples[1100:1761, channel] = 0.5 * np.exp(-n / 300) * np.sin(phase)

        hits = self.scan(samples, rate=44100)
        tails = {h["source_index"]: h["evidence"] for h in hits if h["category"] == "ringing"}
        self.assertEqual(set(tails), {0, 1})
        for channel, first in enumerate((10, 14)):
            evidence = tails[channel]
            np.testing.assert_allclose(evidence["frequency_range_hz"],
                                       [first * 44100 / 221, (first + 2) * 44100 / 221])
            self.assertAlmostEqual(evidence["frequency_hz"], (first + 1) * 44100 / 221)
            self.assertAlmostEqual(evidence["tolerance_hz"], 88200 / 221)
        burst, = [h for h in hits if h["category"] == "burst"]
        self.assertEqual((burst["source_index"], burst["anchor_frame"]), (2, 1100))

    def test_native_repeat_off_grid_and_single_bit_mismatch(self):
        words = np.random.default_rng(7).integers(2**30, 2**31, 1600, dtype="<i4")
        words[[1021, 1084]] = 2**31 - 1
        words[1085:1149] = words[1021:1085]
        raw = RawPCM(48000, 1, "s32le", "interleaved")
        for changed in (False, True):
            words[1100] ^= int(changed)
            self.path.write_bytes(words.tobytes())
            with (open_audio(self.path, raw=raw) as source,
                  patch("audio_investigation._selection.block_frames", return_value=1111)):
                hits = [h for h in candidates(source.select()) if h["category"] == "repeat"]
            if changed:
                self.assertEqual(hits, [])
            else:
                match, = hits
                e = match["evidence"]
                self.assertEqual(e["comparison"], "native_signed_words")
                self.assertEqual(e["previous_frames"], [1021, 1085])
                self.assertEqual(e["repeated_frames"], [1085, 1149])
                self.assertEqual(e["ambiguity"], ["consecutive_full_scale_samples"])
                self.assertEqual(match["demotion"], 2)

    def test_sustained_pattern_grouped_across_chunks_at_stored_float_precision(self):
        period = np.sin(np.arange(64) * np.pi / 32)
        samples = np.tile(period, 500)
        hits = self.scan(samples, repeat_frames=[64])
        run, = [h for h in hits if h["category"] == "repeat"]
        self.assertIn("sustained_repetition", run["evidence"]["ambiguity"])
        self.assertEqual(run["support_frames"], [0, len(samples)])
        samples[64] = -0.0
        hits = self.scan(samples[:128], repeat_frames=[64])
        self.assertFalse(any(h["category"] == "repeat" for h in hits))

    def test_counter_evidence_is_conditional_and_preserves_the_join(self):
        values = np.arange(906, dtype="<i4")
        values[900:] = [99, 100, 104, 105, -2**31, -2**31 + 1]
        self.path.write_bytes(values.tobytes())
        with open_audio(self.path, raw=RawPCM(48000, 1, "s32le", "interleaved")) as source:
            view = source.select(900)
            self.assertFalse(any(h["category"] == "counter" for h in candidates(view)))
            scan = detect_events(view, counter_channel=0).summary()
            self.assertEqual(scan["support"]["audio_source_indices"], [])
            self.assertEqual(scan["support"]["changes"]["status"], "counter_only")
            reset, skip = scan["findings"]["candidates"]
        self.assertEqual((skip["start_frame"], skip["anchor_frame"], skip["stop_frame"]),
                         (901, 902, 903))
        e = skip["evidence"]
        self.assertEqual((e["previous_word"], e["word"]), (100, 104))
        self.assertEqual((e["missing_first"], e["missing_last"], e["missing_count"]), (101, 103, 3))
        self.assertEqual(reset["anchor_frame"], 904)
        self.assertIsNone(reset["evidence"]["missing_count"])

    def test_rank_across_reads_with_ties_and_recover_omissions(self):
        samples = np.zeros((78000, 2))
        samples[2000] = 0.2
        samples[5000, 0] = -0.2
        samples[75000, 1] = 0.8
        sf.write(self.path, samples, 48000, subtype="DOUBLE")
        path = self.path.with_suffix(".json")
        with local_output(path) as out, open_audio(self.path) as source:
            view = source.select(channels=[1, 0])
            best = detect_events(view, limit=1, details=out)
            more = detect_events(view, limit=4).summary()["findings"]
            changed = detect_events(view, transient_db=24).summary()["findings"]
        detail = json.loads(path.read_text())
        self.assertEqual(detail["summary"], best.summary())
        one = detail["summary"]["findings"]
        self.assertNotEqual(one["scan_id"], changed["scan_id"])
        self.assertEqual(one["by_category"]["repeat"], 0)
        self.assertEqual(one["by_category"]["impulse"], 4)
        self.assertEqual(one["omitted"], len(detail["records"]) - 1)
        self.assertEqual(more["omitted"], one["omitted"] - 3)
        self.assertEqual(one["candidates"], more["candidates"][:1])
        self.assertEqual([(h["start_frame"], h["source_index"]) for h in more["candidates"]],
                         [(75000, 1), (2000, 0), (2000, 1), (5000, 0)])
        for hit in more["candidates"]:
            self.assertIn(hit, detail["records"])
            self.assertEqual(hit["scan_id"], one["scan_id"])
        # An omitted record is usable without reranking or widening the scan.
        early = next(h for h in detail["records"] if h["start_frame"] == 5000)
        with open_audio(self.path) as source:
            solo, _ = candidate_selection(source, candidate_binding(detail["summary"], early))
            self.assertEqual(solo.samples.item(), -0.2)

    def test_candidate_preserves_event_and_clips_only_context_to_scan(self):
        words = np.zeros((80000, 3), dtype="<i2")
        words[60000] = [-24576, 32767, 24576]
        self.path.write_bytes(words.tobytes())
        raw = RawPCM(48000, 3, "s16le", "interleaved")
        with open_audio(self.path, raw=raw) as source:
            scan = detect_events(source.select(48000, 76800, [2, 0]), transient_db=21).summary()
        hit = next(h for h in scan["findings"]["candidates"]
                   if h["category"] == "impulse" and h["source_index"] == 2)
        binding = candidate_binding(scan, hit)
        with open_audio(self.path, raw=raw) as source:
            solo, event = candidate_selection(source, binding, before_frames=14400, after_frames=11999)
            self.assertEqual((solo.start_frame, solo.stop_frame, solo.channels), (48000, 72000, (2,)))
            self.assertEqual(solo.samples[12000, 0], 0.75)
            self.assertEqual(event["event_frames"], [60000, 60001])
            self.assertEqual(event["before_frames"], dict(requested=14400, actual=12000, missing=2400))
            self.assertEqual(event["after_frames"], dict(requested=11999, actual=11999, missing=0))
            for options in (dict(before_frames=True), dict(after_frames=-1), dict(before_frames=1.5)):
                with self.subTest(options=options), self.assertRaises(AudioError) as caught:
                    candidate_selection(source, binding, **options)
                self.assertEqual(caught.exception.code, "invalid_analysis")

            for changes in (
                dict(settings=dict(scan["settings"], transient_db=18)),
                dict(method=dict(scan["method"], revision=1)),  # Stale method with a current scan ID.
                dict(scan_id="other"),
                dict(candidate=dict(hit, scan_id="other")),
                dict(candidate=dict(hit, key="0/impulse/60000/60001")),
                dict(candidate=dict(hit, source_index=1, key="1/impulse/60000/60001")),
                dict(candidate=dict(hit, stop_frame=76801, key="2/impulse/60000/76801")),
            ):
                with self.subTest(changes=changes), self.assertRaises(AudioError) as caught:
                    candidate_selection(source, {**binding, **changes})
                self.assertEqual(caught.exception.code, "invalid_selection")

        # A second locator preserves the scan ID but cannot reopen the original binding.
        alias = self.path.with_suffix(".alias")
        alias.hardlink_to(self.path)
        with open_audio(alias, raw=raw) as source:
            repeated = detect_events(source.select(48000, 76800, [2, 0]), transient_db=21).summary()
            self.assertEqual(repeated["findings"]["scan_id"], binding["scan_id"])
            with self.assertRaisesRegex(AudioError, "path differs"):
                candidate_selection(source, binding)

        with open_audio(self.path, raw=RawPCM(44100, 3, "s16le", "interleaved")) as source:
            with self.assertRaisesRegex(AudioError, "interpretation"):
                candidate_selection(source, binding)
        words[0, 1] = 1  # Same shape, even the samples in the crop still agree.
        self.path.write_bytes(words.tobytes())
        with open_audio(self.path, raw=raw) as source:
            with self.assertRaisesRegex(AudioError, "Recording"):
                candidate_selection(source, binding)

    def test_validate_settings_before_insufficient_support(self):
        sf.write(self.path, np.zeros(1), 48000, subtype="DOUBLE")
        with open_audio(self.path) as source:
            for options in (
                {"limit": False}, {"drop_db": float("inf")}, {"transient_db": 0},
                {"min_gap_frames": 0}, {"repeat_frames": []}, {"repeat_frames": [1, 1]},
                {"repeat_frames": [1.5]}, {"counter_channel": 0},
            ):
                with self.subTest(options=options), self.assertRaises(AudioError) as caught:
                    detect_events(source.select(), **options)
                self.assertEqual(caught.exception.code, "invalid_analysis")
