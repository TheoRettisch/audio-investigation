from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir
import os
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch
from uuid import uuid4

import soundfile as sf

from audio_investigation import AudioError, open_audio, render
from audio_investigation.budget import Balance, Policy, forecast, plan
from audio_investigation.ledger import Ledger


def identifier():
    return uuid4().hex


class ConversationAccounting(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = self.directory / "ledgers"
        self.enterContext(patch("audio_investigation.ledger._ROOT", self.store))
        self.enterContext(patch.dict(os.environ, CODEX_THREAD_ID="private-thread-hint"))
        path = self.directory / "sensitive-source.wav"
        sf.write(path, [0.1] * 10, 24000)
        with open_audio(path) as source:
            self.copy = render(source.select(), self.directory / "secret-copy.wav", trailing_frames=1)

    def test_shared_after_compaction_and_private(self):
        first, second = self.directory / "one", self.directory / "two"
        first.mkdir()
        second.mkdir()
        policy = Policy(200, 220)
        with chdir(first):
            ledger = Ledger.initialize(reconciled_bytes=130, policy=policy)
            handle = ledger.ledger_id
            ledger.reserve(identifier(), identifier(), {identifier(): (identifier(), self.copy)},
                           max_transport_bytes=100)
        with chdir(second):
            resumed = Ledger.current(expected_id=handle)
            self.assertEqual(resumed.balance(), Balance(130, 44, policy))
            item = identifier()
            batch = resumed.reserve(identifier(), identifier(), {item: (identifier(), self.copy)},
                                    max_transport_bytes=100)
            self.assertEqual(batch.deferred, (item,))
            with self.assertRaises(AudioError):
                Ledger.initialize(verified_fresh=True)
        database, = self.store.iterdir()
        for path in (database, self.store):
            self.assertFalse(path.stat().st_mode & 0o077)
        content = database.read_bytes()
        for private in (b"private-thread-hint", b"sensitive-source", b"secret-copy",
                        str(self.directory).encode(), self.copy["output"]["sha256"].encode()):
            self.assertNotIn(private, content)

    def test_missing_or_conflicting_usage_holds(self):
        with self.assertRaises(AudioError):
            Ledger.initialize()
        with self.assertRaises(AudioError):
            Ledger.current()
        ledger = Ledger.initialize(verified_fresh=True)
        with self.assertRaisesRegex(AudioError, "conflicts"):
            Ledger.current(expected_id=identifier())
        with patch.dict(os.environ, CODEX_THREAD_ID="another-thread"):
            other = Ledger.initialize(reconciled_bytes=100)
            with self.assertRaisesRegex(AudioError, "conflicts"):
                ledger.balance()
            self.assertEqual(other.balance().charged, 100)
        with patch.dict(os.environ, CODEX_THREAD_ID=""):
            with self.assertRaisesRegex(AudioError, "reference"):
                Ledger.current()

    def test_competing_reservations_cannot_both_spend(self):
        ledger = Ledger.initialize(verified_fresh=True, policy=Policy(80, 80))
        ready = Barrier(2)

        def compete():
            local = Ledger.current()
            self.assertEqual(local.balance().reserved, 0)
            ready.wait(timeout=5)
            return local.reserve(identifier(), identifier(), {identifier(): (identifier(), self.copy)},
                                 max_transport_bytes=100)

        with ThreadPoolExecutor(max_workers=2) as pool:
            batches = [pool.submit(compete) for _ in range(2)]
        self.assertEqual(sum(len(b.result().eligible) for b in batches), 1)
        self.assertEqual(ledger.balance().reserved, 44)

    def test_actual_dimensions_and_atomic_failure(self):
        ledger = Ledger.initialize(verified_fresh=True, policy=Policy(84, 100))
        run, batch, first, last = (identifier() for _ in range(4))
        sizes = dict.fromkeys((first, last), forecast(10, 24000))
        self.assertFalse(plan(sizes, ledger.balance(), max_transport_bytes=100).deferred)
        with open_audio(self.directory / "sensitive-source.wav") as source:
            plain = render(source.select(), self.directory / "plain.wav")
        # The last copy has one extra frame of padding.
        attempts = {first: (identifier(), plain), last: (identifier(), self.copy)}
        decision = ledger.reserve(run, batch, attempts, max_transport_bytes=100)
        self.assertEqual(decision.eligible, (first,))
        self.assertEqual(decision.deferred, (last,))
        ledger.set_policy(Policy(200, 250))
        duplicate = attempts[first][0]
        with self.assertRaises(AudioError):
            ledger.reserve(identifier(), identifier(), {
                identifier(): (identifier(), self.copy), identifier(): (duplicate, self.copy)
            }, max_transport_bytes=100)
        self.assertEqual(ledger.balance(), Balance(0, 40, Policy(200, 250)))
        row = ledger.attempt(duplicate)
        self.assertEqual((row["ordinary_bytes"], row["ceiling_bytes"]), (84, 100))
        self.assertEqual((row["estimated_bytes"], row["pcm_bytes"], row["file_bytes"],
                          row["transport_bytes"]), (40, 20, 64, 88))

    def test_settlement_and_reconciliation(self):
        ledger = Ledger.initialize(verified_fresh=True)
        run, batch, item, rejected = (identifier() for _ in range(4))
        ledger.reserve(run, batch, {item: (rejected, self.copy)}, max_transport_bytes=100)
        self.assertEqual(ledger.balance(), Balance(reserved=44))
        with self.assertRaises(AudioError):
            ledger.settle(identifier(), outcome="pre_call_rejected")
        self.assertEqual(ledger.balance(), Balance(reserved=44))
        for _ in range(2):
            self.assertEqual(ledger.settle(rejected, outcome="pre_call_rejected"), Balance())
        self.assertEqual(ledger.attempt(rejected)["status"], "released")

        for index, outcome in enumerate(("failed", "uncertain", "ambiguous", "received"), 1):
            attempt = identifier()
            ledger.reserve(run, batch, {item: (attempt, self.copy)}, purpose="retry",
                           max_transport_bytes=100)
            recovered = Ledger.current(expected_id=ledger.ledger_id)
            self.assertEqual(recovered.balance(), Balance(44 * (index - 1), 44))
            for _ in range(2):
                self.assertEqual(recovered.settle(attempt, outcome=outcome), Balance(44 * index))
            self.assertEqual(ledger.attempt(attempt)["outcome"], outcome)
            with self.assertRaisesRegex(AudioError, "Conflicting"):
                ledger.settle(attempt, outcome="pre_call_rejected")
            self.assertEqual(ledger.balance(), Balance(44 * index))

    def test_upper_range_requires_started_batch_or_real_retry(self):
        policy = Policy(88, 132)
        ledger = Ledger.initialize(verified_fresh=True, policy=policy)
        run, batch, first, last, attempt = (identifier() for _ in range(5))
        ledger.reserve(run, batch, {first: (attempt, self.copy)}, remaining=[last],
                       max_transport_bytes=100)
        tail = {last: (identifier(), self.copy)}
        with self.assertRaisesRegex(AudioError, "underway"):
            ledger.reserve(run, batch, tail, purpose="finish", max_transport_bytes=100)
        ledger.settle(attempt, outcome="failed")
        self.assertEqual(ledger.reserve(run, batch, tail, max_transport_bytes=100).deferred, (last,))
        with self.assertRaisesRegex(AudioError, "retry"):
            ledger.reserve(run, batch, tail, purpose="retry", max_transport_bytes=100)
        with self.assertRaisesRegex(AudioError, "append"):
            ledger.reserve(run, batch, {identifier(): (identifier(), self.copy)},
                           purpose="finish", max_transport_bytes=100)
        finish = ledger.reserve(run, batch, tail, purpose="finish", max_transport_bytes=100)
        self.assertEqual(finish.eligible, (last,))
        retry = ledger.reserve(run, batch, {first: (identifier(), self.copy)},
                               purpose="retry", max_transport_bytes=100)
        self.assertEqual(retry.eligible, (first,))
        self.assertEqual(ledger.balance(), Balance(44, 88, policy))
