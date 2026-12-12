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

from audio_investigation import AudioError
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
        self.prepare()
        pair, = self.present()["labels"]
        listen.main("observe", dict(handle=self.handle, **pair, evidence="received", answer="soft"))
        followup = listen.prepare(**self.source, handle=self.handle, condition="prompted",
                                  seconds=["0.10001", "0.20001"], channels=[1], speed=0.25)
        with Run.open(self.handle) as run:
            self.assertEqual(run.review()["judgments"][pair["item"]]["answer"], "soft")
            self.assertEqual(run.pending(), tuple(followup["items"]))
            copy = run.verify(followup["items"][0])
            self.assertEqual(copy["input"]["selection"]["channels"], [1])
            self.assertEqual(copy["output"]["frame_count"], 4 * 2401)
            self.assertEqual(run.coverage()[1]["unheard"], [(2400, 4801)])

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

    def test_throw_after_call_and_successful_retry(self):
        self.prepare()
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
