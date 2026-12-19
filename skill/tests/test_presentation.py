"""Drive the installed JS caller against real helper actions and isolated stores."""

import json
import os
from pathlib import Path
import shlex
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch

import numpy as np
import soundfile as sf

from audio_investigation import (
    AudioError, RawPCM, _input, candidate_binding, compare, detect_events, map_interval, map_position,
    open_audio, render,
)
from audio_investigation._checkpoint import request_digest
from audio_investigation.budget import MIB, Policy
from audio_investigation.ledger import Ledger
from audio_investigation.recovery import Run

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import listen  # noqa: E402


# Only the shell and native interfaces are substituted. Python handles each
# exec_command request in this process, so tests can interrupt real transactions.
DRIVER = """
const lines = require("node:readline").createInterface({input: process.stdin})[Symbol.asyncIterator]()
const present = eval(require("node:fs").readFileSync(process.argv[1], "utf8"))
const {request, identified, fail} = JSON.parse(process.argv[2])
const execute = async ({cmd}) => {
  console.log(JSON.stringify({cmd}))
  return JSON.parse((await lines.next()).value)
}
const calls = [], labels = []
const emit = url => {
  calls.push(Buffer.from(url.split(",")[1], "base64").length)
  if (fail === "audio_too_large") throw {code: fail}
  if (fail) throw Error()
}
present(request, {execute, identified, emit, show: pair => labels.push(pair)})
  .then(() => finish(null), error => finish(error.message))
function finish(error) {
  console.log(JSON.stringify({calls, labels, error}))
  process.exit()
}
"""


class Presentation(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("audio_investigation._checkpoint._ROOT", self.base / "runs"))
        self.enterContext(patch("audio_investigation.ledger._ROOT", self.base / "ledgers"))
        self.enterContext(patch.dict(os.environ, CODEX_THREAD_ID="listener"))
        self.ledger = Ledger.initialize(verified_fresh=True)
        self.path = self.base / "private.pcm"
        self.path.write_bytes(b"\0\x10\0\x20" * 12000)
        self.source = dict(path=str(self.path), raw=dict(
            rate_hz=24000, channels=2, format="s16le", layout="interleaved"
        ))

    def prepare(self, **options):
        plan = listen.prepare(**self.source, **options)
        self.handle = plan["handle"]
        self.items = plan["items"]
        return plan

    def present(self, *, change=None, identified=False, fail=False):
        request = dict(handle=self.handle, ledger=self.ledger.ledger_id, items=self.items)
        args = json.dumps(dict(request=request, identified=identified, fail=fail))
        with subprocess.Popen(
            ["node", "-e", DRIVER, SKILL / "scripts/present.js", args],
            text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        ) as process:
            for line in process.stdout:
                event = json.loads(line)
                if "cmd" not in event:
                    return event
                action, body = shlex.split(event["cmd"])[-2:]
                try:
                    output = listen.main(action, json.loads(body))
                    if change:
                        output = change(action, output)
                    response = dict(exit_code=0, output=json.dumps(output))
                except (AudioError, ValueError):
                    response = dict(exit_code=1)
                print(json.dumps(response), file=process.stdin, flush=True)
        self.fail("Caller did not return")

    def test_prompted_pass_uses_covering_bounds_without_replacing_initial_answer(self):
        self.prepare(window_frames=96000, overlap_frames=24000)
        pair, = self.present()["labels"]
        listen.main("observe", dict(handle=self.handle, **pair, evidence="received", answer="soft"))
        original = self.path.read_bytes()
        self.path.write_bytes(bytes(len(original)))
        with self.assertRaisesRegex(AudioError, "Source"):
            listen.prepare(**self.source, handle=self.handle, condition="prompted")
        self.path.write_bytes(original)
        with self.assertRaisesRegex(AudioError, "interpretation"):
            listen.prepare(self.path, raw=dict(self.source["raw"], rate_hz=48000),
                           handle=self.handle, condition="prompted")
        with Run.open(self.handle) as run:
            self.assertEqual(len(list(run.directory.glob("*.wav"))), 1)
            self.assertFalse(run.sighted_review()["pending"])
        followup = listen.prepare(**self.source, handle=self.handle, condition="prompted",
                                  seconds=["0.10001", "0.20001"], channels=[1], speed=0.25)
        with Run.open(self.handle) as run:
            self.assertEqual(run.review()["judgments"][pair["item"]]["answer"], "soft")
            self.assertEqual(run.pending(), tuple(followup["items"]))
            copy = run.verify(followup["items"][0])
            self.assertEqual(copy["input"]["selection"]["channels"], [1])
            self.assertEqual(copy["output"]["frame_count"], 4 * 2401)
            self.assertEqual(run.coverage()[1]["unheard"], [(2400, 4801)])

    def test_translated_solo_plans_the_shifted_cue_and_preserves_the_source_frequency(self):
        self.source["raw"]["rate_hz"] = 48000
        words = np.zeros((14400, 2), dtype="<i2")
        words[2400:12000, 1] = np.rint(16384 * np.cos(2 * np.pi * 17000 * np.arange(9600) / 48000))
        words.tofile(self.path)
        request = dict(**self.source, channels=[1], cue_hz=17000, condition="prompted")
        balance = self.ledger.balance()
        with patch.object(listen, "render_group", wraps=listen.render_group) as render_group:
            with self.assertRaisesRegex(AudioError, "Cue must fit"):
                listen.main("prepare", dict(request, rate_hz=24000))
            render_group.assert_not_called()
            self.assertEqual(self.ledger.balance(), balance)

            # The planner needs Hz after translation but before speed. The
            # renderer checks the cue against the original isolation band.
            with patch.object(listen, "forecast", wraps=listen.forecast) as forecast:
                plan = listen.main("prepare", dict(
                    request, band_hz=[16500, 17500], shift_hz=-15000, speed=0.5, rate_hz=16000,
                ))
            self.assertEqual(forecast.call_args.kwargs["cue_hz"], 2000)
            self.assertEqual(render_group.call_args.kwargs["cue_hz"], 17000)

        item, = plan["items"]
        with Run.open(plan["handle"]) as run:
            self.assertFalse(run.attempts())
            copy = run.verify(item)
            self.assertEqual(copy["input"]["selection"]["channels"], [1])
            shift, = (op for op in copy["operations"] if op["op"] == "translate")
            self.assertEqual((shift["source_band_hz"], shift["shift_hz"]), ([16500, 17500], -15000))
            audio, rate = sf.read(copy["output"]["path"])
            self.assertEqual((rate, audio.shape), (16000, (9600,)))
            interior = audio[3200:6400]
            peak = np.argmax(abs(np.fft.rfft(interior)))
            self.assertEqual(peak * rate / len(interior), 1000)
            mapped = map_interval(copy, 1600, 8000)
            self.assertEqual((mapped["source_start_frame"], mapped["source_stop_frame"]),
                             (2400, 12000))
        self.assertEqual(self.ledger.balance(), balance)

    def test_matched_followup_keeps_the_unheard_member_pending_after_measurement(self):
        words = np.zeros((12000, 2), dtype="<i2")
        words[3000] = [30000, 16384]
        words.tofile(self.path)
        other = self.base / "other.wav"
        b = np.zeros(16000)
        b[5090] = -0.25
        sf.write(other, b, 24000)
        self.prepare()
        initial, = self.present()["labels"]
        listen.main("observe", dict(handle=self.handle, **initial, evidence="received", answer="soft"))
        balance = self.ledger.balance()
        settings = dict(lag_frames=90, match_gain=[1, 0, 2500, 3500])
        with open_audio(self.path, raw=RawPCM(**self.source["raw"])) as x, open_audio(other) as y:
            result = compare(x.select(1000, 9000, [1]), y.select(3000, 11090), **settings).summary()
        request = dict(
            handle=self.handle, comparison_id=result["comparison_id"], comparison=settings,
            a=dict(**self.source, start_frame=1000, stop_frame=9000, channels=[1]),
            b=dict(path=str(other), start_frame=3000, stop_frame=11090),
            basis="aligned", excerpt_frames=[2400, 3600], rate_hz=12000, gain=8,
        )
        with self.assertRaisesRegex(ValueError, "Comparison changed"):
            listen.matched(**dict(request, b=dict(request["b"], start_frame=3001)))
        plan = listen.main("matched", json.loads(json.dumps(request)))
        first, second = self.items = plan["items"]
        self.assertEqual(self.ledger.balance(), balance)
        with Run.open(self.handle) as run:
            self.assertEqual(run.handoff(), dict(handle=self.handle, items=self.items))
            gains, peaks = [], []
            for item, side, frame in ((first, "a", 3000), (second, "b", 5090)):
                copy = run.verify(item)
                self.assertEqual(copy["comparison"]["side"], side)
                self.assertEqual(copy["mapping"], plan["comparison"]["members"][item]["mapping"])
                self.assertEqual(map_position(copy, 300)["source_frame"], frame)
                gain, = (op for op in copy["operations"] if op["op"] == "gain")
                gains.append(gain["applied_linear"])
                samples, rate = sf.read(copy["output"]["path"], dtype="int16")
                self.assertEqual((rate, len(samples)), (12000, 600))
                peaks.append(int(samples[300]))
            self.assertEqual(gains[0], gains[1])
            self.assertLess(gains[0], 8)
            self.assertGreater(peaks[0], 32000)
            self.assertAlmostEqual(peaks[1], -peaks[0] / 2, delta=1)
            self.assertEqual(len(run.attempts()), 1)
            run.examined(second, 4490, 5690)

        one, two = self.present(identified=True)["labels"]
        self.assertEqual([one["item"], two["item"]], self.items)
        self.assertEqual(set(one), {"item", "attempt"})
        listen.main("observe", dict(handle=self.handle, **one, evidence="received", answer="tick"))
        listen.main("observe", dict(handle=self.handle, **two, evidence="missing"))
        self.assertEqual(self.ledger.balance().charged - balance.charged, 2 * 600 * 4)
        with Run.resume(self.handle) as run:
            self.assertEqual(run.handoff(), dict(handle=self.handle, items=[second]))
            judgments = run.review()["judgments"]
            self.assertEqual({k: v["answer"] for k, v in judgments.items()},
                             {initial["item"]: "soft", first: "tick"})
            _, left, right = run.coverage()
            self.assertEqual(left["condition"], "prompted")
            self.assertEqual(left["judged"], [(2400, 3600)])
            self.assertEqual(right["numerical"], [(4490, 5690)])
            self.assertEqual(right["presented"], [])
            self.assertEqual(right["judged"], [])
            self.assertEqual(right["unheard"], [(4490, 5690)])
            self.assertEqual(right["outstanding"], [(4490, 5690)])

            # Only the second member is pending. Its already judged partner
            # must still agree with the original comparison.
            with run._db:
                run._db.execute("""
                    UPDATE items SET render=json_set(render, '$.comparison.basis', 'original')
                    WHERE item_id=?
                """, (first,))
        with self.assertRaisesRegex(AudioError, "changed"):
            listen.main("sighted-review", dict(handle=self.handle))
        with self.assertRaisesRegex(AudioError, "changed"):
            listen.main("resume", dict(handle=self.handle, ledger=self.ledger.ledger_id))

    def test_corrected_analysis_cannot_add_matched_listening_work(self):
        rng = np.random.default_rng(42)
        rng.integers(-16000, 16000, (12000, 2), dtype="<i2").tofile(self.path)
        self.prepare()
        settings = dict(timing="align", timing_model="fractional", max_lag_frames=8)
        with open_audio(self.path, raw=RawPCM(**self.source["raw"])) as source:
            view = source.select(channels=[0])
            result = compare(view, view, **settings).summary()
        self.assertTrue(result["timing"]["applied_model"])
        balance = self.ledger.balance()
        files = set(self.base.rglob("*.wav"))
        solo = dict(**self.source, channels=[0])
        with self.assertRaisesRegex(AudioError, "corrected") as error:
            listen.matched(solo, solo, comparison_id=result["comparison_id"], handle=self.handle,
                           comparison=settings, basis="corrected", excerpt_frames=[500, 3000])
        self.assertEqual(error.exception.code, "invalid_analysis")
        self.assertEqual(self.ledger.balance(), balance)
        self.assertEqual(set(self.base.rglob("*.wav")), files)
        with Run.open(self.handle) as run:
            self.assertEqual(run.handoff()["items"], self.items)

    def test_matched_split_keeps_shared_gain_and_distinct_same_source_coverage(self):
        data = np.zeros((12000, 2), dtype="<i2")
        data[11000, 0] = 30000
        data.tofile(self.path)
        solo = dict(**self.source, channels=[0])
        with open_audio(self.path, raw=RawPCM(**self.source["raw"])) as source:
            view = source.select(channels=[0])
            identity = compare(view, view).summary()["comparison_id"]
        with patch.object(listen, "MAX_TRANSPORT", 22000):
            plan = listen.matched(solo, solo, comparison_id=identity, excerpt_frames=[0, 12000], gain=2)
        with Run.open(plan["handle"]) as run:
            first, second, tail_a, tail_b = plan["items"]
            copies = [run.verify(item) for item in (first, second, tail_a, tail_b)]
            bounds = [c["input"]["selection"] for c in copies]
            self.assertEqual(bounds[0], bounds[1])
            self.assertEqual(bounds[2], bounds[3])
            self.assertLess(bounds[2]["start_frame"], bounds[0]["stop_frame"])
            self.assertEqual(bounds[2]["stop_frame"], 12000)
            gains = {op["applied_linear"] for c in copies for op in c["operations"] if op["op"] == "gain"}
            self.assertEqual(len(gains), 1)
            self.assertLess(gains.pop(), 2)
            review = run.sighted_review()
            a, b = review["requests"]
            self.assertEqual(set(a["items"]), {first, tail_a})
            self.assertEqual(set(b["items"]), {second, tail_b})
            left, right = review["coverage"]
            self.assertEqual([v["comparison"]["side"] for v in (left, right)], ["a", "b"])
            self.assertEqual(left["outstanding"], [(0, 12000)])
            self.assertEqual(right["outstanding"], [(0, 12000)])

            # Make the second link individually valid but point back to the
            # wrong A window. The first member still names this B window.
            partner = copies[1]
            partner["comparison"]["partner"] = tail_a
            partner["request_sha256"] = request_digest(
                partner, second, b["parent_id"], b["condition"],
            )
            with run._db:
                run._db.execute("UPDATE items SET render=? WHERE item_id=?",
                                (json.dumps(partner), second))
            with self.assertRaisesRegex(AudioError, "partners disagree"):
                run.verify(first)

    def test_detected_solo_reaches_the_padded_copy_only_after_binding_checks(self):
        words = np.zeros((80000, 3), dtype="<i2")
        words[60000] = [-24576, 0, 24576]
        words[54000, 1] = 32767
        words.tofile(self.path)
        self.source["raw"].update(rate_hz=48000, channels=3)
        self.prepare(start_frame=48000, stop_frame=76800, channels=[2, 0])
        pair, = self.present()["labels"]
        listen.main("observe", dict(handle=self.handle, **pair, evidence="received", answer="quiet"))
        balance = self.ledger.balance()

        with open_audio(self.path, raw=RawPCM(**self.source["raw"])) as source:
            scan = detect_events(source.select(48000, 76800, [2, 0])).summary()
        hit, = (h for h in scan["findings"]["candidates"]
                if h["category"] == "impulse" and h["source_index"] == 2)
        binding = candidate_binding(scan, hit)
        request = dict(**self.source, handle=self.handle, candidate_binding=binding,
                       before_frames=14400, after_frames=11999, speed=0.25,
                       rate_hz=24000, leading_frames=2400)
        with self.assertRaisesRegex(AudioError, "scan"):
            listen.prepare(**{**request, "candidate_binding": dict(binding, scan_id="other")})
        for conflict in (dict(channels=[0]), dict(seconds=[1, 1.5]), dict(mix=[-1])):
            with self.subTest(conflict=conflict), self.assertRaisesRegex(ValueError, "candidate"):
                listen.prepare(**request, **conflict)
        with Run.open(self.handle) as run:
            self.assertEqual(run.pending(), ())
            self.assertEqual({p.stem for p in run.directory.glob("*.wav")}, {pair["item"]})
        self.assertEqual(self.ledger.balance(), balance)

        result = listen.main("prepare", json.loads(json.dumps(request)))
        item, = result["items"]
        event = result["candidate"]
        self.assertEqual(event["key"], hit["key"])
        self.assertEqual(event["before_frames"]["missing"], 2400)
        self.assertEqual(event["excerpts"][item]["intersection_frames"], [60000, 60001])
        with Run.open(self.handle) as run:
            self.assertEqual(run.review()["judgments"][pair["item"]]["answer"], "quiet")
            self.assertEqual(run.pending(), (item,))
            followup = run.coverage()[1]
            self.assertEqual(followup["condition"], "prompted")
            self.assertEqual(followup["unheard"], [(48000, 72000)])
            copy = run.verify(item)
            self.assertEqual(copy["input"]["selection"]["channels"], [2])
            self.assertEqual(copy["mapping"], event["excerpts"][item]["mapping"])
            audio, rate = sf.read(copy["output"]["path"])
            self.assertEqual((rate, audio.shape), (24000, (50400,)))
            peak = int(np.argmax(abs(audio)))
            self.assertAlmostEqual(peak, 26400, delta=1)
            self.assertGreater(audio[peak], 0.7)
            self.assertIsNone(map_interval(copy, 0, 2400))
            self.assertEqual(map_position(copy, 26400)["source_frame"], 60000)
            mapped = map_interval(copy, 26400, 26402)
            self.assertEqual((mapped["source_start_frame"], mapped["source_stop_frame"]),
                             (60000, 60001))
            # A different scan can have the same event coordinates and a valid solo.
            with run._db:
                run._db.execute("""
                    UPDATE items SET render=json_set(render, '$.candidate.scan_id', ?)
                    WHERE item_id=?
                """, ("0" * 64, item))
        with self.assertRaisesRegex(AudioError, "link changed"):
            listen.main("sighted-review", dict(handle=self.handle))
        with self.assertRaisesRegex(AudioError, "link changed"):
            listen.main("resume", dict(handle=self.handle, ledger=self.ledger.ledger_id))
        self.assertEqual(self.ledger.balance(), balance)

    def test_split_candidate_maps_and_costs_with_one_validation_per_action(self):
        words = np.fromfile(self.path, dtype="<i2").reshape(-1, 2)
        words[3800:4280, 1] = 0
        words.tofile(self.path)
        with open_audio(self.path, raw=RawPCM(**self.source["raw"])) as source:
            scan = detect_events(source.select(channels=[1])).summary()
        gap, = (h for h in scan["findings"]["candidates"] if h["category"] == "gap")
        # Source bounds, padded output interval and intersection with the gap.
        windows = (
            ((1000, 4000), (2920, 3120), [3800, 4000]),
            ((3400, 6400), (520, 1000), [3800, 4280]),
            ((5800, 7400), None, None),
        )
        with patch.object(_input, "_validate", wraps=_input._validate) as validate:
            plan = self.prepare(candidate_binding=candidate_binding(scan, gap),
                                before_frames=2800, after_frames=3120, leading_frames=120,
                                window_frames=3000, overlap_frames=600)
            for item, (_, _, expected) in zip(self.items, windows, strict=True):
                self.assertEqual(plan["candidate"]["excerpts"][item]["intersection_frames"], expected)
            del plan
            self.assertEqual(validate.call_count, 1)
            handoff = listen.main("resume", dict(handle=self.handle, ledger=self.ledger.ledger_id))
            self.assertEqual(handoff, dict(handle=self.handle, items=self.items))
            self.assertEqual(validate.call_count, 2)

        # Recover by handle without the preparation response. Padding shifts
        # output positions, but the original gap ends before the last window.
        request, = listen.main("sighted-review", dict(handle=self.handle))["requests"]
        self.assertEqual(request["registered"], [(1000, 7400)])
        self.assertEqual(request["unregistered"], [])
        with Run.open(self.handle) as run:
            for item, (bounds, output, expected) in zip(handoff["items"], windows, strict=True):
                copy = request["items"][item]
                mapping = copy["mapping"]
                self.assertEqual((mapping["source_start_frame"], mapping["source_stop_frame"]), bounds)
                self.assertEqual(copy["candidate"], dict(
                    scan_id=scan["findings"]["scan_id"], key=gap["key"], source_index=1,
                    event_frames=[3800, 4280], intersection_frames=expected,
                    before_frames=dict(requested=2800, actual=2800, missing=0),
                    after_frames=dict(requested=3120, actual=3120, missing=0),
                ))
                if output is None:
                    continue
                attempt = run.reserve(item, max_transport_bytes=listen.MAX_TRANSPORT)
                copy = run.dispatch(item, attempt)
                mapped = map_interval(copy, *output)
                self.assertEqual([mapped["source_start_frame"], mapped["source_stop_frame"]], expected)
                listen.observe(run, item, attempt, "received", answer="simulated")
                self.assertEqual(self.ledger.attempt(attempt)["estimated_bytes"], 3120 * 4)
            view, = run.coverage()
            self.assertEqual(view["judged"], [(1000, 6400)])
            self.assertEqual(view["unheard"], [(6400, 7400)])
            self.assertEqual(self.ledger.balance().charged, 2 * 3120 * 4)
        database, = (self.base / "ledgers").iterdir()
        content = database.read_bytes()
        for private in (gap["scan_id"], gap["key"], "intersection_frames"):
            self.assertNotIn(private.encode(), content)
        with self.assertRaisesRegex(AudioError, "changed"), Run.resume(self.handle) as run:
            self.path.write_bytes(bytes(self.path.stat().st_size))
            run.handoff()
            self.fail("A changed source must stop handoff before returning any IDs")

    def test_failed_preparation_keeps_judgments_and_reports_the_unsaved_tail(self):
        self.prepare()
        original, = self.items
        with self.assertRaisesRegex(ValueError, "Positive control"):
            listen.pairs(self.source, self.source, self.source)
        with self.assertRaisesRegex(AudioError, "condition"):
            listen.prepare(**self.source, condition="")
        with Run.open(self.handle) as run:
            run._db.execute("""CREATE TRIGGER stop BEFORE INSERT ON items
                WHEN (SELECT COUNT(*) FROM items) = 2
                BEGIN SELECT RAISE(ABORT, 'full'); END""")
        solo = dict(**self.source, channels=[0])
        with open_audio(self.path, raw=RawPCM(**self.source["raw"])) as source:
            view = source.select(channels=[0])
            identity = compare(view, view).summary()["comparison_id"]
        with self.assertRaisesRegex(AudioError, "unconfirmed"):
            listen.matched(solo, solo, handle=self.handle, comparison_id=identity,
                           excerpt_frames=[0, 1200])
        with Run.open(self.handle) as run:
            self.assertEqual(run.handoff()["items"], self.items)
            self.assertEqual({p.stem for p in run.directory.glob("*.wav")}, set(self.items))
        initial, = self.present()["labels"]
        listen.main("observe", dict(handle=self.handle, **initial, evidence="received", answer="soft"))
        balance = self.ledger.balance()
        with self.assertRaisesRegex(AudioError, "unconfirmed"):
            listen.prepare(**solo, handle=self.handle, start_frame=1000, stop_frame=7400,
                           condition="prompted", window_frames=3000, overlap_frames=600)
        with Run.resume(self.handle) as run:
            self.assertEqual(list((self.base / "runs").iterdir()), [run.directory])
            committed, = self.items = run.handoff()["items"]
            self.assertNotEqual(committed, original)
            self.assertEqual({p.stem for p in run.directory.glob("*.wav")}, {original, committed})
        self.assertEqual(self.ledger.balance(), balance)
        prefix, = self.present()["labels"]
        listen.main("observe", dict(handle=self.handle, **prefix, evidence="received", answer="steady"))
        handoff = listen.main("resume", dict(handle=self.handle, ledger=self.ledger.ledger_id))
        self.assertEqual(handoff, dict(handle=self.handle, items=[]))
        review = listen.main("sighted-review", dict(handle=self.handle))
        self.assertFalse(review["pending"])
        self.assertEqual({k: v["answer"] for k, v in review["judgments"].items()},
                         {original: "soft", committed: "steady"})
        self.assertEqual([r["item_id"] for r in review["receipts"]], [original, committed])
        self.assertEqual(self.ledger.balance().charged, (12000 + 3000) * 4)
        self.assertEqual(self.ledger.balance().reserved, 0)
        mix, followup = review["requests"]
        self.assertEqual(mix["unregistered"], [])
        self.assertEqual(followup["intended"], [1000, 7400])
        self.assertEqual(followup["registered"], [(1000, 4000)])
        self.assertEqual(followup["unregistered"], [(4000, 7400)])
        self.assertEqual(review["coverage"][1]["judged"], [(1000, 4000)])

    def test_incomplete_group_rejects_all_before_first_call(self):
        self.prepare(window_frames=1201, overlap_frames=1)
        self.assertEqual(len(self.items), 10)

        def drop_last(action, output):
            if action == "chunk" and output["item"] == self.items[-1]:
                return None
            return output

        result = self.present(change=drop_last, identified=True)
        self.assertEqual(result["calls"], [])
        with Run.open(self.handle) as run:
            self.assertEqual(run.pending(), tuple(self.items))
            self.assertEqual([a["outcome"] for a in run.attempts()], ["pre_call_rejected"] * 10)
        self.assertEqual(self.ledger.balance().projected(0), 0)

    def test_corruption_after_first_chunk_releases_cost(self):
        self.prepare()

        def corrupt(action, output):
            if action == "chunk" and output["offset"]:
                output["data"] = "A" * len(output["data"])
            return output

        result = self.present(change=corrupt)
        self.assertEqual(result["calls"], [])
        with Run.open(self.handle) as run:
            self.assertEqual(run.attempts()[0]["outcome"], "pre_call_rejected")
        self.assertEqual(self.ledger.balance().projected(0), 0)

    def test_failed_reservation_and_checkpoint_prevent_native_calls(self):
        self.prepare()
        with patch.object(Ledger, "reserve", side_effect=AudioError("accounting_hold", "failed")):
            result = self.present()
        self.assertIn("reserve", result["error"])
        self.assertEqual(result["calls"], [])
        with Run.resume(self.handle) as run:
            run._db.execute("""CREATE TRIGGER stop BEFORE UPDATE ON attempts
                WHEN NEW.state='dispatched' BEGIN SELECT RAISE(ABORT, 'full'); END""")
        result = self.present()
        self.assertIn("dispatch", result["error"])
        self.assertEqual(result["calls"], [])
        self.assertEqual(self.ledger.balance().reserved, 48000)

    def test_low_rate_duration_includes_padding_and_blocks_unsplit_saved_copy(self):
        raw = dict(self.source["raw"], rate_hz=10)
        plan = listen.prepare(str(self.path), raw=raw, rate_hz=10, trailing_frames=1)
        first, last = plan["items"]
        with Run.open(plan["handle"]) as run:
            self.assertEqual(run.verify(first)["output"]["frame_count"], 12000)
            self.assertEqual(run.verify(last)["mapping"]["source_stop_frame"], 12000)
            self.assertEqual(run.handoff(max_transport_bytes=65536)["items"], [first, last])

        # Offline callers can register a full copy without using skill preparation.
        with Run.create("Describe") as run:
            source = run.source(self.path, raw=RawPCM(**raw))
            item = run.add(render(source.select(), run.directory / "long.wav", trailing_frames=1))
            self.assertEqual(run.handoff(max_transport_bytes=65536)["items"], [])
            self.assertIsNone(run.reserve(item, max_transport_bytes=65536))
            self.assertEqual(run.pending(), (item,))

    def test_resume_offers_only_fitting_items_and_reservation_can_still_defer(self):
        self.prepare(window_frames=8000, overlap_frames=100)
        large, small = self.items
        request = dict(handle=self.handle, ledger=self.ledger.ledger_id)
        with patch.object(listen, "MAX_TRANSPORT", 12000):
            self.assertEqual(listen.main("resume", request.copy())["items"], [small])
        self.ledger.set_policy(Policy(20000, 20000))
        for _ in range(2):
            handoff = listen.main("resume", request.copy())
            self.assertEqual(handoff, dict(handle=self.handle, items=[small]))
        with Run.open(self.handle) as run:
            self.assertFalse(run.attempts())
            self.assertEqual(run.pending(), (large, small))

        # A stale offer cannot spend the balance or consume a retry.
        self.items = [small]
        self.ledger.set_policy(Policy(16400, 20000))
        result = self.present()
        self.assertIn("deferred", result["error"])
        self.assertFalse(result["calls"])
        self.assertFalse(listen.main("resume", request.copy())["items"])
        self.assertEqual(self.ledger.balance().projected(0), 0)

        self.ledger.set_policy(Policy(20000, 48400))
        pair, = self.present()["labels"]
        listen.main("observe", dict(handle=self.handle, **pair, evidence="missing"))
        self.assertEqual(listen.main("resume", request.copy())["items"], [small])
        self.assertEqual(listen.main("resume", dict(request, finish=True))["items"], [large])

    def test_replacement_after_fetch_blocks_dispatch(self):
        self.prepare()

        def replace(action, output):
            if action == "chunk" and output["offset"]:
                with Run.open(self.handle) as run:
                    path = run.directory / f"{self.items[0]}.wav"
                    path.write_bytes(path.read_bytes()[:-2] + b"\0\0")
            return output

        result = self.present(change=replace)
        self.assertIn("dispatch", result["error"])
        self.assertEqual(result["calls"], [])

    def test_single_result_requires_receiving_observation(self):
        self.prepare(window_frames=8000, overlap_frames=100)
        result = self.present()
        self.assertIsNone(result["error"])
        self.assertEqual(result["calls"], [16044])
        pair, = result["labels"]
        self.assertEqual(pair["item"], self.items[0])
        with Run.open(self.handle) as run:
            self.assertEqual(run.pending(), tuple(self.items))
            self.assertEqual(run.review()["receipts"], [])
            with self.assertRaises(ValueError):
                listen.observe(run, **pair, evidence="sent", answer="only text")
            listen.observe(run, **pair, evidence="ambiguous")
            self.assertFalse(run.review()["judgments"])
            self.assertEqual(run.pending(), tuple(self.items))
        self.assertEqual(self.ledger.balance().charged, 32000)

    def test_outside_audio_invalidates_dispatch_and_persists_across_runs(self):
        # A toolkit policy can be looser than the installed skill's limits.
        self.ledger.set_policy(Policy(80 * MIB, 90 * MIB))
        self.prepare()
        request = dict(ledger=self.ledger.ledger_id, outside_bytes=20 * MIB - 48000)

        def after_reserve(action, result):
            if action == "reserve":
                listen.main("outside", request)
            return result

        result = self.present(change=after_reserve)
        self.assertIn("dispatch deferred", result["error"])
        self.assertFalse(result["calls"])
        with Run.resume(self.handle) as run:
            row, = run.attempts()
            self.assertEqual(row["outcome"], "pre_call_rejected")
            self.assertEqual(run.pending(), tuple(self.items))
        balance = listen.main("outside", request)
        self.assertEqual(balance["outside_bytes"], 20 * MIB - 48000)
        self.assertEqual((balance["reserved"], balance["charged"]), (0, 0))
        with self.assertRaisesRegex(AudioError, "reduce"):
            listen.main("outside", dict(request, outside_bytes=0))
        original = self.handle, self.items
        self.prepare()
        handoff = listen.main("resume", dict(handle=self.handle, ledger=self.ledger.ledger_id))
        self.assertFalse(handoff["items"])
        self.assertIn("deferred", self.present()["error"])
        self.assertEqual(self.ledger.balance().projected(0), 20 * MIB - 48000)

        # A retry of the original item would exceed the skill ceiling by one frame.
        self.handle, self.items = original
        self.ledger.reconcile_outside(25 * MIB - 48000 + 4)
        self.assertIn("deferred", self.present()["error"])

    def test_unknown_outside_audio_holds_until_reconciled_without_losing_prior_usage(self):
        self.prepare()
        request = dict(ledger=self.ledger.ledger_id, outside_bytes=960000)
        listen.main("outside", request)
        listen.main("outside", dict(request, outside_bytes=None))
        balance = listen.main("balance", {})
        self.assertTrue(balance["outside_unknown"])
        self.assertEqual(balance["outside_bytes"], 960000)
        handoff = listen.main("resume", dict(handle=self.handle, ledger=balance["ledger"]))
        self.assertFalse(handoff["items"])
        held = self.present()
        self.assertIn("Outside audio unknown", held["error"])
        self.assertFalse(held["calls"])
        with self.assertRaisesRegex(AudioError, "reduce"):
            listen.main("outside", dict(request, outside_bytes=0))
        self.assertTrue(self.ledger.balance().outside_unknown)
        listen.main("outside", request)
        self.assertEqual(self.present()["calls"], [24044])

    def test_size_error_holds_conversation_and_keeps_pending_work_for_isolation(self):
        self.prepare()
        result = self.present(fail="audio_too_large")
        self.assertIn("audio_too_large", result["error"])
        self.assertEqual(result["calls"], [24044])
        balance = listen.main("balance", {})
        self.assertTrue(balance["audio_too_large"])
        self.assertEqual(balance["charged"], 48000)
        request = dict(handle=self.handle, ledger=self.ledger.ledger_id)
        self.assertFalse(listen.main("resume", request)["items"])
        blocked = self.present()
        self.assertIn("audio_too_large", blocked["error"])
        self.assertFalse(blocked["calls"])
        with patch.dict(os.environ, CODEX_THREAD_ID="fork"):
            self.ledger = Ledger.initialize(reconciled_bytes=48000)
            with self.assertRaisesRegex(AudioError, "isolation"):
                listen.main("resume", dict(handle=self.handle, ledger=self.ledger.ledger_id))
            self.assertFalse(self.present()["calls"])
        with patch.dict(os.environ, CODEX_THREAD_ID="isolated"):
            self.ledger = Ledger.initialize(verified_fresh=True)
            handoff = listen.main("resume", dict(handle=self.handle, ledger=self.ledger.ledger_id))
            self.assertEqual(handoff["items"], self.items)
            self.assertEqual(self.present()["calls"], [24044])

    def test_python_handoff_survives_throw_after_call_and_successful_retry(self):
        with Run.create("Describe") as run:
            source = run.source(self.path, raw=RawPCM(**self.source["raw"]))
            run.add(render(source.select(), run.directory / "copy.wav"))
            handoff = run.handoff()
        self.handle, self.items = handoff["handle"], handoff["items"]
        result = self.present(fail=True)
        self.assertIn("uncertain", result["error"])
        self.assertEqual(result["calls"], [24044])
        self.assertEqual(self.ledger.balance().charged, 48000)
        with Run.resume(self.handle) as run:
            self.assertFalse(run.review()["judgments"])
        retry = self.present()
        pair, = retry["labels"]
        self.assertNotEqual(pair["attempt"], result["labels"][0]["attempt"])
        saved = listen.main("observe", dict(handle=self.handle, **pair, evidence="received",
                                           answer="no clear cue"))
        self.assertTrue(saved["judged"])
        self.assertEqual(self.ledger.balance().charged, 96000)

    def test_concealed_single_clips_keep_failed_delivery_out_of_scoring(self):
        gap, clean, lost = (os.urandom(16).hex() for _ in range(3))
        key = {
            gap: dict(label="gap", center_ms=250),
            clean: dict(label="clean", center_ms=250),
            lost: dict(label="gap", center_ms=250),
        }
        with Run.create("Interruption?", protected=dict(seed=42, key=key), retry_limit=0) as run:
            handle = run.handle
            view = run.source(self.path, raw=RawPCM(**self.source["raw"])).select()
            for item in key:
                run.add(render(view, run.directory / f"{item}.wav"), item_id=item)
                attempt = run.reserve(item, max_transport_bytes=listen.MAX_TRANSPORT)
                run.dispatch(item, attempt)
                if item == lost:
                    listen.observe(run, item, attempt, "missing")
                    continue
                answer = dict(description="tick", choice="present", confidence="low", time_seconds=0.3)
                if item == gap:
                    with self.assertRaisesRegex(ValueError, "sections"):
                        listen.observe(run, item, attempt, "both_received", answer)
                    with self.assertRaisesRegex(ValueError, "trial answer"):
                        listen.observe(run, item, attempt, "received", dict(answer, choice="same"))
                    self.assertEqual(run.review()["receipts"], [])
                listen.observe(run, item, attempt, "received", answer)
        with patch.dict(os.environ, CODEX_THREAD_ID="reviewer"):
            trials = listen.main("review", dict(handle=handle))["trials"]
        self.assertEqual(trials[gap]["outcome"], "hit")
        self.assertEqual(trials[gap]["timing_error_ms"], 50)
        self.assertEqual(trials[clean]["outcome"], "false_alarm")
        self.assertIsNone(trials[clean]["timing_error_ms"])
        self.assertEqual(trials[lost]["outcome"], "unanswered")

    def test_concealed_pairs_and_separate_review(self):
        # Distinct signed values at different source offsets. The positive
        # forces a gain reduction that must reach the other two trials too.
        self.path.write_bytes(b"".join(
            value.to_bytes(2, "little", signed=True) * 2 * 1200
            for value in (4096, -8192, 24576)
        ))
        handoff = listen.pairs(*[
            dict(**self.source, start_frame=a, stop_frame=a + 1200) for a in (0, 1200, 2400)
        ], gain=2)
        self.handle = handoff["handle"]
        self.assertEqual(set(handoff), {"handle", "items"})
        self.assertEqual(len(set(handoff["items"])), 3)
        with Run.open(self.handle) as run:
            self.assertEqual(run.handoff(), handoff)
            self.assertTrue(run.protected)
        with self.assertRaises(ValueError):
            listen.main("coverage", dict(handle=self.handle))
        with self.assertRaisesRegex(AudioError, "protected"):
            listen.main("sighted-review", dict(handle=self.handle))
        with self.assertRaisesRegex(ValueError, "protected"):
            listen.matched(self.source, self.source, handle=self.handle, comparison_id="unused",
                           excerpt_frames=[0, 1200])
        with patch.dict(os.environ, CODEX_THREAD_ID="reviewer"):
            with self.assertRaisesRegex(AudioError, "finished"):
                listen.main("review", dict(handle=self.handle))

        answer = dict(description="unsure", confidence="low", choice="uncertain", time_seconds=None)
        for i, item in enumerate(handoff["items"]):
            self.items = [item]
            result = self.present()
            self.assertIsNone(result["error"])
            pair, = result["labels"]
            self.assertEqual(set(pair), {"item", "attempt"})
            observation = dict(**pair, handle=self.handle)
            if i == 0:
                with patch.dict(os.environ, CODEX_THREAD_ID="reviewer"):
                    Ledger.initialize(verified_fresh=True)
                    with self.assertRaisesRegex(AudioError, "conversation"):
                        listen.main("observe", dict(**observation, evidence="both_received",
                                                    answer=answer))
                with self.assertRaises(ValueError):
                    listen.main("observe", dict(**observation, evidence="received", answer=answer))
                saved = listen.main("observe", dict(**observation, evidence="ambiguous"))
                self.assertFalse(saved["judged"])
                retry, = self.present()["labels"]
                listen.main("observe", dict(**retry, handle=self.handle, evidence="missing"))
            else:
                saved = listen.main("observe", dict(**observation, evidence="both_received",
                                                    answer=answer))
                self.assertTrue(saved["judged"])
        self.assertEqual(self.ledger.balance().charged, 4 * (2400 + 12000) * 4)
        with self.assertRaisesRegex(AudioError, "finished"):
            listen.main("review", dict(handle=self.handle))
        with patch.dict(os.environ, CODEX_THREAD_ID="reviewer"):
            review = listen.main("review", dict(handle=self.handle))
        first, second, last = (review["trials"][i] for i in handoff["items"])
        self.assertEqual(first["outcome"], "unanswered")
        self.assertEqual(second["judgment"]["answer"], answer)
        self.assertEqual(last["outcome"], "uncertain")
        self.assertEqual(review["coverage"][0]["requested"], [(0, 3600)])

        expected = {"candidate": [0, 1200], "positive": [0, 2400], "identical": [0, 0]}
        gains = set()
        with Run.open(self.handle) as run:
            for item, trial in review["trials"].items():
                segments = trial["segments"]
                self.assertEqual([(s["start"], s["stop"]) for s in segments],
                                 [(0, 1200), (13200, 14400)])
                offsets = [s["render"]["mapping"]["source_start_frame"] for s in segments]
                self.assertEqual(sorted(offsets), expected.pop(trial["label"]))
                with wave.open(str(run.directory / f"{item}.wav")) as reader:
                    words = struct.unpack("<14400h", reader.readframes(14400))
                self.assertFalse(any(words[1200:13200]))
                for position, section in zip(offsets, segments):
                    gains.add(next(op["applied_linear"] for op in section["render"]["operations"]
                                   if op["op"] == "gain"))
                    expected_word = {0: 5406, 1200: -10813, 2400: 32440}[position]
                    self.assertAlmostEqual(words[section["start"]], expected_word, delta=1)
        self.assertEqual(len(gains), 1)
        self.assertFalse(expected)
