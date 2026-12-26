"""One lost writer interval, a mute and a deletion with identical surviving bytes."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from audio_investigation import AudioError
from audio_investigation._cli import main
from audio_investigation.recording import examine, payload, validate, verify, window


def run(channel, frames, key, stored, file_channel=0):
    return dict(channel=channel, frames=frames, payload=key, payload_revision=1,
                file_channel=file_channel, stored_frames=stored)


class PartialRecording(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.files = dict(a=self.root / "a.wav", b=self.root / "b.wav")
        original = np.random.default_rng(42).integers(-12000, 12000, 24000, dtype=np.int16)
        self.edited = np.r_[original[:12000], original[12480:]]
        original[12000:12480] = 0
        sf.write(self.files["a"], original, 48000)
        sf.write(self.files["b"], np.column_stack((self.edited, self.edited)), 48000)
        self.doc = dict(version=1, owner="capture", capture_id="take", capture_revision=1,
                        clock="native", revision=3, channels=[0, 1, 2],
                        payloads={k: payload(p) for k, p in self.files.items()}, epochs=[
            dict(epoch="one", frames=[0, 24000], rate_hz=48000, runs=[
                run(0, [0, 24000], "a", [0, 24000]),
                run(1, [0, 12000], "b", [0, 12000]),
                dict(channel=1, frames=[12000, 12480], reason="writer"),
                run(1, [12480, 24000], "b", [12000, 23520]),
                run(2, [0, 23520], "b", [0, 23520], 1),
                dict(channel=2, frames=[23520, 24000], reason="end_of_edit"),
            ]),
            dict(epoch="reset", frames=[0, 100], rate_hz=48000, runs=[
                dict(channel=i, frames=[0, 100], reason="disconnected") for i in range(3)
            ]),
        ])

    def test_equal_bytes_can_mean_lost_coverage_or_an_earlier_edit(self):
        def inspect(action, **kw):
            return examine(self.doc, self.files, action, epoch="one", **kw)

        scan = inspect("events")
        gaps = [(r["channels"], c["frames"]) for r in scan["pieces"]
                for c in r["source_candidates"] if c["category"] == "gap"]
        self.assertEqual(gaps, [([0], [12000, 12480])])
        compared = inspect("compare", channels=[0, 1], timing="align", max_lag_frames=600)
        self.assertEqual([x["frames"] for x in compared["pieces"]], [[0, 12000], [12480, 24000]])
        self.assertEqual([x["result"]["timing"]["applied_lag_frames"] for x in compared["pieces"]], [0, 0])
        self.assertEqual(compared["withheld"][0]["frames"], [12000, 12480])
        moved = inspect("compare", channels=[0, 2], frames=[14000, 22000], timing="align", max_lag_frames=600)
        self.assertEqual(moved["pieces"][0]["result"]["timing"]["applied_lag_frames"], -480)

    def test_context_and_export_stay_on_the_clock_even_after_partial_reopen(self):
        with self.assertRaisesRegex(AudioError, "context"):
            with window(self.doc, self.files, "one", [1], [12480, 13000], context=(1, 0)):
                self.fail("Filter history was not captured")
        with window(self.doc, self.files, "one", [1], [12481, 13000], context=(1, 0)) as (mapping, views):
            self.assertEqual(mapping["maps"][0]["source_minus_stored"], 480)
            np.testing.assert_array_equal(views[0].native[:, 0], self.edited[12000:12520])
        descriptor = self.root / "case.json"
        descriptor.write_text(json.dumps(self.doc))
        output = self.root / "clips"
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["coverage", "prepare", str(descriptor), "--epoch", "one",
                                   "--file", "a", str(self.files["a"]), "--file", "b", str(self.files["b"]),
                                   "--channels", "1", "--frames", "11990", "12490", "--output", str(output)]), 0)
        report = json.loads((output / "coverage.json").read_text())
        self.assertEqual(json.loads(out.getvalue()), report)
        self.assertFalse(report["presentation_credit"])
        self.assertEqual([r["frames"] for r in report["pieces"]], [[11990, 12000], [12480, 12490]])
        for i, block in enumerate((self.edited[11990:12000], self.edited[12000:12010]), 1):
            np.testing.assert_array_equal(sf.read(output / f"part-{i}.wav", dtype="int16")[0], block)
        self.files["b"].unlink()
        reopened = verify(report["descriptor"], self.files)
        self.assertEqual(reopened["coverage"][0]["covered_frames"], [[0, 24000]])
        self.assertEqual(reopened["coverage"][1]["covered_frames"], [])
        self.assertEqual(reopened["coverage"][3]["epoch"], "reset")
        self.assertEqual(len(reopened["unavailable"]), 3)

    def test_explicit_pilot_and_gain_stay_on_the_native_side_of_a_writer_loss(self):
        def compared(**settings):
            return examine(self.doc, self.files, "compare", epoch="one", channels=[1, 0],
                           timing="align", max_lag_frames=20, **settings)

        # Two contiguous files and the same stimulus. The first file omits
        # 480 samples. A pilot in the second run cannot time the first run.
        result = compared(reference=((1, 14000, 20000), (0, 14000, 20000)))
        self.assertEqual([(r["frames"], r["excluded"][0]["reason"]) for r in result["withheld"]],
                         [([0, 12000], "unmapped_timing_reference"), ([12000, 12480], "writer")])
        piece, = result["pieces"]
        self.assertEqual(piece["references"][0]["stored_frames"], [13520, 19520])
        self.assertEqual(piece["result"]["timing"]["applied_lag_frames"], 0)
        crossed = compared(frames=[14000, 22500], reference=((1, 8000, 20000), (0, 8000, 20000)))
        self.assertFalse(crossed["pieces"])
        self.assertEqual(crossed["withheld"][0]["excluded"][0]["reason"], "unmapped_timing_reference")
        gain = compared(frames=[14000, 22500], match_gain=(1, 0, 15000, 20000))
        self.assertEqual(gain["pieces"][0]["result"]["settings"]["match_gain"], [0, 0, 14520, 19520])

    def test_bad_map_is_not_a_gap_and_same_length_replacement_is_not_verified(self):
        wrong = deepcopy(self.doc)
        wrong["epochs"][0]["runs"][3]["stored_frames"] = [11999, 23519]
        with self.assertRaisesRegex(AudioError, "Reused stored frames"):
            validate(wrong)
        wrong = deepcopy(self.doc)
        wrong["epochs"][0]["runs"].pop(2)
        with self.assertRaisesRegex(AudioError, "Missing"):
            validate(wrong)
        sf.write(self.files["a"], np.zeros(24000, dtype=np.int16), 48000)
        report = verify(self.doc, self.files)
        self.assertEqual(report["unavailable"][0]["reason"], "payload_mismatch")
        self.assertEqual(report["coverage"][1]["covered_frames"], [[0, 12000], [12480, 24000]])
