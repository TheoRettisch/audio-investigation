import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from audio_investigation import AudioError, RawPCM, map_position, open_audio, render
from audio_investigation.budget import Balance, Policy
from audio_investigation.ledger import Ledger
from audio_investigation.recovery import Run


class ListeningRecovery(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("audio_investigation._checkpoint._ROOT", self.base / "runs"))
        self.enterContext(patch("audio_investigation.ledger._ROOT", self.base / "ledgers"))
        self.enterContext(patch.dict(os.environ, CODEX_THREAD_ID="first"))
        self.ledger = Ledger.initialize(verified_fresh=True)
        self.path = self.base / "private.pcm"
        self.path.write_bytes(b"\x00\x10\x00\x20" * 1000)
        self.raw = RawPCM(16000, 2, "s16le", "interleaved")

    def copy(self, run, start=0, stop=10, channels=(0,), **options):
        with open_audio(self.path, raw=self.raw) as source:
            selection = source.select(start, stop, channels)
            return render(selection, run.directory / f"{os.urandom(8).hex()}.wav", **options)

    def submit(self, run, item):
        attempt = run.reserve(item, max_transport_bytes=10000)
        run.dispatch(item, attempt)
        return attempt

    def test_interrupted_commit_and_changed_evidence(self):
        with Run.create("Private question") as run:
            handle = run.handle
            result = self.copy(run)
            first = run.add(result)
            second = run.add(result)
            attempt = self.submit(run, first)
            run.receipt(first, attempt)
            run.respond(first, attempt, "saved")
            another = self.submit(run, second)
            run.receipt(second, another)
            # Simulate storage failure between saving the response and accepting it.
            run._db.execute("""CREATE TEMP TRIGGER fail BEFORE INSERT ON judgments
                               BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            with self.assertRaisesRegex(AudioError, "unconfirmed"):
                run.respond(second, another, "lost")
            with self.assertRaisesRegex(AudioError, "Reopen"):
                run.add(result)
        changed_clock = RawPCM(8000, 2, "s16le", "interleaved")
        with self.assertRaisesRegex(AudioError, "interpretation"):
            with Run.resume(handle, raw_by_item={second: changed_clock}):
                self.fail("A changed raw description must hold continuation")
        with Run.open(handle) as run:
            self.assertEqual(run.pending(), (second,))
            self.assertEqual(run.attempts()[0]["ledger_id"], self.ledger.ledger_id)
            self.assertEqual(run.verify(first), result)
        original = self.path.read_bytes()
        self.path.write_bytes(bytes(len(original)))
        with Run.open(handle) as run:
            with self.assertRaisesRegex(AudioError, "Source"):
                run.reserve(second, max_transport_bytes=10000)
        self.path.write_bytes(original)
        with Run.open(handle) as run:
            wav = Path(result["output"]["path"])
            wav.write_bytes(wav.read_bytes()[:-2] + b"\0\0")
            with self.assertRaisesRegex(AudioError, "WAV"):
                run.verify(first)
            review = run.review()
            self.assertEqual(len(review["responses"]), 1)
            self.assertEqual(review["judgments"], {first: dict(attempt_id=attempt, answer="saved")})
            for path in (run.directory, *run.directory.iterdir()):
                self.assertFalse(path.stat().st_mode & 0o077)

    def test_partial_batch_needs_identified_audio_and_answers(self):
        with Run.create("Describe") as run:
            result = self.copy(run)
            first, middle, last = [run.add(result) for _ in range(3)]
            a, b, c = [self.submit(run, item) for item in (first, middle, last)]
            run.receipt()
            run.receipt()
            run.respond(last, c, "last")
            with self.assertRaisesRegex(AudioError, "match"):
                run.receipt(middle, c)
            self.assertEqual(run.pending(), (first, middle, last))
            run.receipt(last, c)
            run.receipt(first, a)
            run.respond(first, a, "first")
            run.receipt(middle, b)
            handle = run.handle
        with Run.open(handle) as run:
            self.assertEqual(run.pending(), (middle,))
            review = run.review()
            self.assertEqual([r["evidence"] for r in review["receipts"]].count("ambiguous"), 2)
            self.assertEqual(review["judgments"], {
                first: dict(attempt_id=a, answer="first"), last: dict(attempt_id=c, answer="last")
            })

    def test_stale_answer_and_late_conflict(self):
        with Run.create("Describe") as run:
            item = run.add(self.copy(run))
            old = self.submit(run, item)
            run.end(item, old, "missing")
            new = self.submit(run, item)
            run.receipt(item, new)
            run.respond(item, old, "late")
            self.assertEqual(run.pending(), (item,))
            answer = dict(choice="uncertain", time=None)
            run.respond(item, new, answer)
            run.receipt(item, old)
            run.respond(item, new, answer)
            run.receipt(item, new)
            review = run.review()
            self.assertEqual(review["judgments"], {item: dict(attempt_id=new, answer=answer)})
            self.assertEqual(len(review["responses"]), 2)
            self.assertEqual(review["responses"][0], dict(
                item_id=item, attempt_id=old, answer="late", conflict=True
            ))
            self.assertEqual(len(review["receipts"]), 2)

    def test_only_the_dispatching_conversation_can_report_attempt_evidence(self):
        with Run.create("Describe") as run:
            item = run.add(self.copy(run))
            attempt = self.submit(run, item)
            with patch.dict(os.environ, CODEX_THREAD_ID="other"):
                Ledger.initialize(verified_fresh=True)
                with self.assertRaisesRegex(AudioError, "conversation"):
                    run.receipt(item, attempt)
                with self.assertRaisesRegex(AudioError, "conversation"):
                    run.end(item, attempt, "missing")
            self.assertEqual(self.ledger.balance(), Balance(reserved=40))
            self.assertFalse(run.review()["receipts"])
            run.receipt(item, attempt)
            with patch.dict(os.environ, CODEX_THREAD_ID="other"):
                with self.assertRaisesRegex(AudioError, "conversation"):
                    run.respond(item, attempt, "foreign answer")
            self.assertFalse(run.review()["responses"])
            run.respond(item, attempt, "heard")
            self.assertEqual(run.review()["judgments"][item]["answer"], "heard")

    def test_channel_provenance_must_match_the_selection_and_mix(self):
        with Run.create("Describe") as run:
            solo = self.copy(run)
            solo["operations"][0]["outputs"][0][0]["source_channel"] = 1
            with self.assertRaisesRegex(AudioError, "mix"):
                run.add(solo)
            weighted = self.copy(run, channels=(1, 0), mix=[0.25, -0.5])
            item = run.add(weighted)
            self.assertEqual(run.verify(item), weighted)
            contributions = weighted["operations"][0]["outputs"][0]
            contributions.reverse()
            with self.assertRaisesRegex(AudioError, "mix"):
                run.add(weighted)
            keep = self.copy(run, channels=(1, 0), mix="keep")
            keep["operations"][0]["outputs"][0][0]["role"] = "front_left"
            with self.assertRaisesRegex(AudioError, "mix"):
                run.add(keep)
            side = self.copy(run, channels=(0, 1), mix="side")
            side["operations"][0]["outputs"][0][1]["weight"] = 0.5
            with self.assertRaisesRegex(AudioError, "mix"):
                run.add(side)
            self.assertEqual(run.pending(), (item,))

            # A checkpoint written by an older version can already contain
            # an inconsistent mapping. Neither reuse nor coverage can trust it.
            attempt = run.reserve(item, max_transport_bytes=10000)
            with run._db:
                run._db.execute("UPDATE items SET render=? WHERE item_id=?",
                                (json.dumps(weighted), item))
            with self.assertRaisesRegex(AudioError, "mix"):
                run.dispatch(item, attempt)
            with self.assertRaisesRegex(AudioError, "mix"):
                run.coverage()
            run.end(item, attempt, "pre_call_rejected")

    def test_solo_cannot_borrow_another_output_of_equal_shape_and_peak(self):
        self.path.write_bytes(b"\x00\x20\x00\xe0" * 100)
        with Run.create("Describe") as run:
            left = self.copy(run)
            right = self.copy(run, channels=(1,))
            swapped = dict(left, output=right["output"])
            with self.assertRaisesRegex(AudioError, "render checksum"):
                run.add(swapped)
            with self.assertRaisesRegex(AudioError, "render checksum"):
                run.add({key: value for key, value in swapped.items() if key != "render_sha256"})
            # A path-only move preserves the render. A later descriptor
            # swap in a saved item must still block reuse and attribution.
            moved = Path(left["output"]["path"]).rename(self.base / "moved.wav")
            left["output"]["path"] = str(moved)
            item = run.add(left)
            with run._db:
                run._db.execute("UPDATE items SET render=? WHERE item_id=?", (json.dumps(swapped), item))
            with self.assertRaisesRegex(AudioError, "render checksum"):
                run.verify(item)
            with self.assertRaisesRegex(AudioError, "render checksum"):
                run.coverage()

    def test_conflicting_candidates_before_receipt_do_not_choose_a_winner(self):
        with Run.create("Describe") as run:
            item = run.add(self.copy(run))
            attempt = self.submit(run, item)
            run.respond(item, attempt, "yes")
            run.respond(item, attempt, "no")
            run.receipt(item, attempt)
            self.assertEqual(run.pending(), (item,))
            self.assertTrue(all(r["conflict"] for r in run.review()["responses"]))

    def test_interruption_before_and_after_reservation(self):
        with Run.create("Describe", retry_limit=0) as run:
            handle = run.handle
            item = run.add(self.copy(run))
            with patch.object(Ledger, "reserve", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    run.reserve(item, max_transport_bytes=10000)
        with Run.open(handle) as run:
            run.recover()
            self.assertEqual(self.ledger.balance().projected(0), 0)
            # Lose confirmation of a committed reservation.
            run._db.execute("""CREATE TEMP TRIGGER fail BEFORE UPDATE ON attempts
                               BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
            with self.assertRaisesRegex(AudioError, "unconfirmed"):
                run.reserve(item, max_transport_bytes=10000)
            self.assertEqual(self.ledger.balance().reserved, 40)
        with Run.open(handle) as run:
            for _ in range(2):
                run.recover()
                self.assertEqual(self.ledger.balance().charged, 40)
                self.assertEqual(self.ledger.balance().reserved, 0)
                with self.assertRaisesRegex(AudioError, "exhausted"):
                    run.reserve(item, max_transport_bytes=10000)
            with self.assertRaisesRegex(AudioError, "unsubmitted"):
                run.receipt(item, run.attempts()[-1]["attempt_id"])

    def test_repeat_recovery_success_and_exhaustion(self):
        with Run.create("Describe") as run:
            handle = run.handle
            result = self.copy(run)
            success, missing = run.add(result), run.add(result)
            first = self.submit(run, success)
            with self.assertRaisesRegex(AudioError, "unused"):
                run.dispatch(success, first)
            with self.assertRaisesRegex(AudioError, "possible"):
                run.end(success, first, "pre_call_rejected")
            rejected = run.reserve(missing, max_transport_bytes=10000)
            run.end(missing, rejected, "pre_call_rejected")
        with Run.open(handle) as run:
            run.recover()
            self.assertEqual(self.ledger.balance().charged, 40)
            self.assertIsNone(run.reserve(success, max_transport_bytes=1))
            again = self.submit(run, success)
            self.assertNotEqual(first, again)
            self.assertEqual(self.ledger.attempt(again)["purpose"], "retry")
            run.receipt(success, again)
            run.respond(success, again, "saved")
            self.submit(run, missing)
        for _ in range(2):
            with Run.open(handle) as run:
                self.assertEqual(run.recover(), (missing,))
                self.assertEqual(run.handoff()["items"], [])
                self.assertEqual(self.ledger.balance().charged, 120)
                self.assertEqual(self.ledger.balance().reserved, 0)
                with self.assertRaisesRegex(AudioError, "judgment"):
                    run.reserve(success, max_transport_bytes=10000)
                with self.assertRaisesRegex(AudioError, "exhausted"):
                    run.reserve(missing, max_transport_bytes=10000)
                self.assertEqual(len(run.attempts()), 5)
                review = run.sighted_review()
                self.assertEqual(review["judgments"][success]["attempt_id"], again)
                self.assertEqual(review["pending"], {missing: "exhausted"})
                # The two unannotated items cover the same frames. Neither
                # that overlap nor an empty offer establishes the original extent.
                self.assertFalse(review["coverage"][0]["outstanding"])
                request = review["requests"][0]
                self.assertEqual(request["items"][success], result)
                self.assertIsNone(request["intended"])
                self.assertIsNone(request["unregistered"])

    def test_sighted_review_keeps_both_sections_of_one_pair(self):
        with Run.create("Compare the passages") as run:
            handle = run.handle
            item = run.add_pair(
                self.copy(run, 100, 160), self.copy(run, 130, 190), gap_frames=17,
                item_id=uuid4().hex, batch_id=uuid4().hex,
            )

        with Run.open(handle) as run:
            review = run.sighted_review()
            self.assertEqual(review["pending"], {item: "eligible"})
            first, second = review["requests"]
            self.assertEqual(first["pair_frames"], (0, 60))
            self.assertEqual(second["pair_frames"], (77, 137))
            for section, start in ((first, 100), (second, 130)):
                self.assertEqual(section["registered"], [(start, start + 60)])
                self.assertEqual(map_position(section["items"][item], 0)["source_frame"], start)
            # Only coverage combines the overlapping source passages.
            view, = review["coverage"]
            self.assertEqual(view["requested"], [(100, 190)])

    def test_source_coverage_separates_views_conditions_and_numerical_work(self):
        subdir = self.base / "subdir"
        subdir.mkdir()
        alias = subdir / ".." / self.path.name
        with Run.create("Describe") as run:
            for start, stop in ((0, 600), (500, 900), (900, 1000)):
                result = self.copy(run, start, stop, (0, 1), leading_frames=20)
                if start == 500:
                    result["input"]["source"]["path"] = str(alias)
                mix = run.add(result)
                attempt = self.submit(run, mix)
                run.receipt(mix, attempt)
                if start != 900:
                    run.respond(mix, attempt, "quiet")
                else:
                    run.examined(mix, start, stop)
            self.assertEqual(self.ledger.balance().charged, (600 + 400 + 100 + 3 * 20) * 4)
            solo = run.add(self.copy(run, 0, 1000))
            run.examined(solo, 100, 200)
            run.examined(solo, 150, 300)
            with self.assertRaisesRegex(AudioError, "source interval"):
                run.examined(mix, 900, 1001)
            followup = run.add(self.copy(run, 0, 1000), condition="prompted")
            attempt = self.submit(run, followup)
            run.receipt(followup, attempt)
            run.respond(followup, attempt, "click")
            run.add(self.copy(run, 0, 1000, speed=0.5))
            handle = run.handle
        with Run.open(handle) as run:
            groups = run.coverage()
            self.assertEqual(len(groups), 4)
            mix, solo, prompted, slow = groups
            self.assertEqual(mix["source_paths"], [str(self.path), str(alias)])
            self.assertEqual(mix["requested"], [(0, 1000)])
            self.assertEqual(mix["presented"], [(0, 1000)])
            self.assertEqual(mix["judged"], [(0, 900)])
            self.assertEqual(mix["numerical"], [(900, 1000)])
            self.assertEqual(mix["outstanding"], [(900, 1000)])
            self.assertEqual(solo["unheard"], [(0, 1000)])
            self.assertEqual(solo["outstanding"], [(0, 1000)])
            self.assertEqual(solo["unexamined"], [(0, 100), (300, 1000)])
            self.assertEqual(prompted["outstanding"], [])
            self.assertEqual(slow["unexamined"], [(0, 1000)])

    def test_continuation_keeps_original_charges_and_private_answers(self):
        with Run.create("Diagnostic history", protected={"seed": 42, "key": "control"}) as run:
            handle = run.handle
            result = self.copy(run)
            done, interrupted, tail = [run.add(result) for _ in range(3)]
            attempt = self.submit(run, done)
            run.receipt(done, attempt)
            run.respond(done, attempt, "private answer")
        with Run.resume(handle) as run:
            self.assertEqual(self.ledger.balance(), Balance(charged=40))
            self.submit(run, interrupted)
        self.assertEqual(self.ledger.balance(), Balance(charged=40, reserved=40))

        with patch.dict(os.environ, CODEX_THREAD_ID="used"):
            policy = Policy(100, 120)
            used = Ledger.initialize(reconciled_bytes=50, policy=Policy(90, 120))
            with Run.resume(handle) as run:
                self.assertEqual(run.handoff(), {"handle": handle, "items": [interrupted, tail]})
                # The interrupted call was charged elsewhere, so neither
                # item can use this destination's retry allowance yet.
                self.assertFalse(run.handoff(max_transport_bytes=10000)["items"])
                used.set_policy(policy)
                self.assertEqual(run.handoff(max_transport_bytes=10000)["items"], [interrupted])
                again = self.submit(run, interrupted)
                run.receipt(interrupted, again)
                run.respond(interrupted, again, "uncertain")
                self.assertIsNone(run.reserve(tail, max_transport_bytes=10000))
            self.assertEqual(used.balance(), Balance(90, 0, policy))
        self.assertEqual(self.ledger.balance(), Balance(charged=80))

        with patch.dict(os.environ, CODEX_THREAD_ID="new"):
            with self.assertRaises(AudioError) as missing:
                with Run.resume(handle):
                    self.fail("Unknown destination usage must hold presentation")
            self.assertEqual(missing.exception.code, "accounting_hold")
            fresh = Ledger.initialize(verified_fresh=True)
            with Run.resume(handle) as run:
                self.assertEqual(run.handoff(), {"handle": handle, "items": [tail]})
                final = self.submit(run, tail)
                run.receipt(tail, final)
                run.respond(tail, final, "quiet")
            with Run.open(handle) as run:
                self.assertFalse(run.pending())
                self.assertEqual(run.review()["judgments"][done]["answer"], "private answer")
            self.assertEqual(fresh.balance(), Balance(charged=40))
        self.assertEqual(self.ledger.balance(), Balance(charged=80))

    def test_unavailable_previous_ledger_requires_isolation_and_keeps_obligation(self):
        with Run.create("Describe") as run:
            handle = run.handle
            item = run.add(self.copy(run))
            first = self.submit(run, item)
        ledger_file, = (self.base / "ledgers").iterdir()
        offline = ledger_file.rename(self.base / "offline")
        with patch.dict(os.environ, CODEX_THREAD_ID="isolated"):
            destination = Ledger.initialize(verified_fresh=True)
            with self.assertRaises(AudioError) as missing:
                with Run.resume(handle):
                    self.fail("Previous balance is unavailable")
            self.assertEqual(missing.exception.code, "accounting_hold")
            with Run.resume(handle, verified_isolated=True) as run:
                again = self.submit(run, item)
                run.receipt(item, again)
                run.respond(item, again, "saved")
                self.assertFalse(run.attempts()[0]["settled"])
            self.assertEqual(destination.balance(), Balance(charged=40))
        offline.rename(ledger_file)
        with Run.resume(handle) as run:
            self.assertFalse(run.pending())
            self.assertEqual(self.ledger.attempt(first)["status"], "charged")
            self.assertEqual(self.ledger.balance(), Balance(charged=40))
