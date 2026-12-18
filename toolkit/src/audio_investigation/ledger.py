"""Private, conversation-wide SQLite accounting for native listening."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import stat
from uuid import uuid4

from ._formats import AudioError
from .budget import Balance, Policy, Size, _count, _plan, plan


_ROOT = Path(f"/tmp/audio-investigation-{os.getuid()}")
_SCHEMA = """
CREATE TABLE conversation (
    ledger_id TEXT PRIMARY KEY, thread_hash TEXT NOT NULL UNIQUE,
    prior_bytes INTEGER NOT NULL CHECK(prior_bytes >= 0),
    ordinary_bytes INTEGER NOT NULL CHECK(ordinary_bytes > 0),
    ceiling_bytes INTEGER NOT NULL CHECK(ceiling_bytes >= ordinary_bytes)
) STRICT;
CREATE TABLE members (
    run_id TEXT, batch_id TEXT NOT NULL, item_id TEXT, PRIMARY KEY (run_id, item_id)
) STRICT;
CREATE TABLE attempts (
    attempt_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, item_id TEXT NOT NULL,
    purpose TEXT NOT NULL, ordinary_bytes INTEGER NOT NULL, ceiling_bytes INTEGER NOT NULL,
    estimated_bytes INTEGER NOT NULL CHECK(estimated_bytes > 0),
    pcm_bytes INTEGER NOT NULL, file_bytes INTEGER NOT NULL, transport_bytes INTEGER NOT NULL,
    outcome TEXT,
    status TEXT GENERATED ALWAYS AS (CASE
        WHEN outcome IS NULL THEN 'reserved'
        WHEN outcome='pre_call_rejected' THEN 'released'
        ELSE 'charged' END),
    FOREIGN KEY (run_id, item_id) REFERENCES members
) STRICT;
"""


def _hold(message):
    raise AudioError("accounting_hold", message)


def _opaque(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{32}", value):
        _hold("Use opaque UUID hex identifiers for accounting")


def _thread_hash():
    hint = os.environ.get("CODEX_THREAD_ID")
    if not hint or not hint.strip():
        _hold("Missing conversation reference. Reconcile usage before listening")
    return hashlib.sha256(hint.encode()).hexdigest()


@contextmanager
def _transaction(expected_id, *, create=False, thread=None):
    """Never recreate a missing ledger while checking or reserving capacity."""
    if thread is None:
        thread = _thread_hash()
    elif not re.fullmatch("[0-9a-f]{64}", thread):
        _hold("Invalid saved conversation reference")
    path = _ROOT / f"{thread}.sqlite3"
    try:
        if create:
            _ROOT.mkdir(mode=0o700, exist_ok=True)
        directory = _ROOT.lstat()
        if (
            not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid()
            or directory.st_mode & 0o077
        ):
            _hold("Conversation ledger directory must be private")
        if create:
            # Exclusive creation also protects against two competing initializers.
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            _hold("Conversation ledger must be a private regular file")
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA synchronous = FULL")
            with db:
                if create:
                    db.executescript("BEGIN IMMEDIATE;\n" + _SCHEMA)
                    yield db, thread
                else:
                    db.execute("BEGIN IMMEDIATE")
                    records = db.execute("SELECT ledger_id, thread_hash FROM conversation").fetchall()
                    if len(records) != 1 or records[0][1] != thread:
                        _hold("Inconsistent conversation binding. Reconcile usage")
                    ledger_id = records[0][0]
                    _opaque(ledger_id)
                    if expected_id is not None and ledger_id != expected_id:
                        _hold("Conversation ledger conflicts with the expected history")
                    _upgrade(db)
                    yield db, ledger_id
    except FileExistsError as exc:
        raise AudioError("accounting_hold", "Ledger already exists. Recover its balance") from exc
    except (OSError, sqlite3.Error, OverflowError) as exc:
        raise AudioError(
            "accounting_hold", "Cannot read or commit conversation usage. Hold presentation"
        ) from exc


def _upgrade(db):
    """Upgrade under the binding lock. Old ledgers cannot attest to fresh isolation."""
    version, = db.execute("PRAGMA user_version").fetchone()
    if version == 0:
        db.execute("""ALTER TABLE conversation ADD COLUMN outside_bytes
                      INTEGER NOT NULL DEFAULT 0 CHECK(outside_bytes >= 0)""")
        db.execute("""ALTER TABLE conversation ADD COLUMN audio_too_large
                      INTEGER NOT NULL DEFAULT 0 CHECK(audio_too_large IN (0, 1))""")
    if version < 2:
        db.execute("""ALTER TABLE conversation ADD COLUMN verified_fresh
                      INTEGER NOT NULL DEFAULT 0 CHECK(verified_fresh IN (0, 1))""")
        db.execute("""ALTER TABLE conversation ADD COLUMN outside_unknown
                      INTEGER NOT NULL DEFAULT 0 CHECK(outside_unknown IN (0, 1))""")
        db.execute("PRAGMA user_version = 2")
    elif version > 2:
        _hold("Unknown ledger version. Reconcile usage")


def _balance(db, *, policy=None, policy_limit=None):
    prior, ordinary, ceiling, outside, blocked, unknown = db.execute(
        """SELECT prior_bytes, ordinary_bytes, ceiling_bytes, outside_bytes,
                  audio_too_large, outside_unknown FROM conversation"""
    ).fetchone()
    policy = policy or Policy(ordinary, ceiling)
    if policy_limit is not None:
        policy = Policy(min(policy.ordinary_bytes, policy_limit.ordinary_bytes),
                        min(policy.ceiling_bytes, policy_limit.ceiling_bytes))
    totals = dict(db.execute("SELECT status, SUM(estimated_bytes) FROM attempts GROUP BY status"))
    return Balance(prior + totals.get("charged", 0), totals.get("reserved", 0),
                   policy, outside, bool(blocked), bool(unknown))


def _charged_batches(db, run_id):
    return {row[0] for row in db.execute("""
        SELECT DISTINCT batch_id FROM attempts JOIN members USING (run_id, item_id)
        WHERE run_id=? AND status='charged'
    """, (run_id,))}


@dataclass(frozen=True)
class Ledger:
    """A handle bound to the current conversation, independent of the run directory."""

    ledger_id: str

    def __post_init__(self):
        _opaque(self.ledger_id)

    @classmethod
    def initialize(cls, *, verified_fresh=False, reconciled_bytes=None, policy=Policy()):
        """Create once, with explicit isolation evidence or known prior obligations."""
        if verified_fresh is True and reconciled_bytes is None:
            prior = 0
        elif verified_fresh is False and reconciled_bytes is not None:
            prior = Balance(charged=reconciled_bytes).charged
        else:
            _hold("Verify fresh isolation or reconcile all prior usage before listening")
        ledger = cls(uuid4().hex)
        with _transaction(ledger.ledger_id, create=True) as (db, thread):
            _upgrade(db)
            db.execute("""INSERT INTO conversation
                          (ledger_id, thread_hash, prior_bytes, ordinary_bytes, ceiling_bytes, verified_fresh)
                          VALUES (?, ?, ?, ?, ?, ?)""", (
                ledger.ledger_id, thread, prior, policy.ordinary_bytes, policy.ceiling_bytes,
                verified_fresh,
            ))
        return ledger

    @classmethod
    def current(cls, *, expected_id=None):
        """Recover the existing binding, checking any known ledger reference."""
        with _transaction(expected_id) as (_, ledger_id):
            return cls(ledger_id)

    def balance(self):
        with _transaction(self.ledger_id) as (db, _):
            return _balance(db)

    def _verified_fresh(self):
        with _transaction(self.ledger_id) as (db, _):
            return bool(db.execute("SELECT verified_fresh FROM conversation").fetchone()[0])

    def reconcile_outside(self, outside_bytes):
        """Record a cumulative outside total, or hold on None until reconciled."""
        with _transaction(self.ledger_id) as (db, _):
            if outside_bytes is None:
                db.execute("UPDATE conversation SET outside_unknown=1")
            else:
                _count(outside_bytes, "Outside audio bytes")
                if outside_bytes < _balance(db).outside_bytes:
                    _hold("Cannot reduce recorded outside audio. Reconcile usage")
                db.execute("UPDATE conversation SET outside_bytes=?, outside_unknown=0", (outside_bytes,))
            return _balance(db)

    def mark_audio_too_large(self):
        """Stop presentations in this conversation without preventing settlement."""
        with _transaction(self.ledger_id) as (db, _):
            db.execute("UPDATE conversation SET audio_too_large=1")
            return _balance(db)

    @contextmanager
    def _dispatch(self, run_id, item_id, attempt_id, policy_limit):
        """Keep outside usage and holds stable through the checkpoint marker."""
        with _transaction(self.ledger_id) as (db, _):
            row = db.execute("""
                SELECT purpose, ordinary_bytes, ceiling_bytes FROM attempts
                WHERE run_id=? AND item_id=? AND attempt_id=? AND status='reserved'
            """, (run_id, item_id, attempt_id)).fetchone()
            if row is None:
                _hold("Dispatch requires a matching unused reservation")
            # The reservation is already included. Retain its original policy.
            balance = _balance(db, policy=Policy(row[1], row[2]), policy_limit=policy_limit)
            yield balance.allows(0, purpose=row[0])

    def set_policy(self, policy):
        """Change future decisions. Existing reservations keep their original policy."""
        with _transaction(self.ledger_id) as (db, _):
            db.execute("UPDATE conversation SET ordinary_bytes=?, ceiling_bytes=?",
                       (policy.ordinary_bytes, policy.ceiling_bytes))

    def _plan_handoff(self, run_id, sizes, *, max_transport_bytes, finish, policy_limit):
        """Preview a fitting subset without creating attempts or holding capacity."""
        with _transaction(self.ledger_id) as (db, _):
            balance = _balance(db, policy_limit=policy_limit)
            retries = {row[0] for row in db.execute(
                "SELECT item_id FROM attempts WHERE run_id=?", (run_id,)
            )}
            if finish:
                started = _charged_batches(db, run_id)
                declared = {item for item, batch in db.execute(
                    "SELECT item_id, batch_id FROM members WHERE run_id=?", (run_id,)
                ) if batch in started}

        def proposals():
            for item, size in sizes.items():
                if item in retries:
                    yield item, size, "retry"
                elif not finish:
                    yield item, size, "ordinary"
                elif item in declared:
                    yield item, size, "finish"

        return _plan(proposals(), balance, max_transport_bytes)

    def reserve(
        self, run_id, batch_id, attempts, *, max_transport_bytes, purpose="ordinary",
        remaining=(), policy_limit=None,
    ):
        """Reserve a fitting subset of item_id -> (attempt_id, render result).

        Declare any unrendered members in remaining on the first reservation.
        Only an already started batch can use the finishing allowance.
        """
        _opaque(run_id)
        _opaque(batch_id)
        attempts = dict(attempts)
        members = set(attempts).union(remaining)
        for item_id in members:
            _opaque(item_id)
        sizes = {}
        for item_id, (attempt_id, result) in attempts.items():
            _opaque(attempt_id)
            sizes[item_id] = Size.from_render(result)

        with _transaction(self.ledger_id) as (db, _):
            balance = _balance(db, policy_limit=policy_limit)
            batch = plan(sizes, balance, max_transport_bytes=max_transport_bytes, purpose=purpose)
            known = {row[0] for row in db.execute(
                "SELECT item_id FROM members WHERE run_id=? AND batch_id=?", (run_id, batch_id)
            )}
            if known and not members <= known:
                _hold("Cannot append new work to an existing batch")
            if purpose == "finish" and batch_id not in _charged_batches(db, run_id):
                _hold("Finishing requires a batch already underway")
            if purpose == "retry" and len(attempts) != 1:
                _hold("Retry one previously attempted item at a time")
            if batch.eligible and not known:
                db.executemany("INSERT INTO members VALUES (?, ?, ?)",
                               ((run_id, batch_id, item) for item in members))
            for item_id in batch.eligible:
                previous = db.execute(
                    "SELECT status FROM attempts WHERE run_id=? AND item_id=?", (run_id, item_id)
                ).fetchall()
                if bool(previous) != (purpose == "retry") or ("reserved",) in previous:
                    _hold("Reconcile previous attempts and use retry only for repeated work")
                size = sizes[item_id]
                db.execute("INSERT INTO attempts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)", (
                    attempts[item_id][0], run_id, item_id, purpose,
                    balance.policy.ordinary_bytes, balance.policy.ceiling_bytes,
                    size.estimated_bytes, size.pcm_bytes, size.file_bytes, size.transport_bytes,
                ))
            return batch

    def attempt(self, attempt_id):
        """Return the accounting record, or None if no reservation committed."""
        _opaque(attempt_id)
        with _transaction(self.ledger_id) as (db, _):
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM attempts WHERE attempt_id=?", (attempt_id,)).fetchone()
            return dict(row) if row is not None else None

    def settle(self, attempt_id, *, outcome):
        """Record call evidence once. Only proven pre-call rejection releases cost."""
        _opaque(attempt_id)
        with _transaction(self.ledger_id) as (db, _):
            _settle(db, attempt_id, outcome)
            return _balance(db)


def _settle(db, attempt_id, outcome):
    if outcome not in ("pre_call_rejected", "failed", "uncertain", "missing", "ambiguous", "received"):
        _hold("Supply call evidence or settle an interrupted attempt as uncertain")
    row = db.execute("SELECT outcome FROM attempts WHERE attempt_id=?", (attempt_id,)).fetchone()
    if row is None:
        _hold("Cannot settle an unknown attempt")
    previous = row[0]
    if previous is None:
        db.execute("UPDATE attempts SET outcome=? WHERE attempt_id=?", (outcome, attempt_id))
    elif (previous == "pre_call_rejected") != (outcome == "pre_call_rejected"):
        _hold("Conflicting settlement evidence. Reconcile this attempt before continuing")


def _reconcile(run_id, attempt):
    """Only settle an existing matching obligation on its original ledger."""
    with _transaction(attempt["ledger_id"], thread=attempt["thread_hash"]) as (db, _):
        key = attempt["attempt_id"]
        binding = db.execute("SELECT run_id, item_id FROM attempts WHERE attempt_id=?", (key,)).fetchone()
        if binding is None and (
            attempt["state"] == "planned" or attempt["outcome"] == "reservation_unknown"
        ):
            return False  # Intent committed, reservation never committed.
        if binding != (run_id, attempt["item_id"]):
            _hold("Reservation disagrees with the investigation checkpoint")
        outcome = attempt["outcome"]
        if outcome in (None, "reservation_unknown", "interrupted_before_dispatch"):
            outcome = "uncertain"
        _settle(db, key, outcome)
        return True


def _check_history(run_id, thread, ledger_id, attempts):
    """Check a saved binding and return whether that conversation hit a size error."""
    with _transaction(ledger_id, thread=thread) as (db, _):
        records = {key: (item, status) for key, item, status in db.execute(
            "SELECT attempt_id, item_id, status FROM attempts WHERE run_id=?", (run_id,)
        )}
        for row in attempts:
            record = records.pop(row["attempt_id"], None)
            if row["state"] == "deferred":
                if record:
                    _hold("Deferred item has a reservation")
                continue
            if record is None:
                if row["state"] == "planned" or row["outcome"] == "reservation_unknown":
                    continue
                _hold("Saved reservation is missing")
            expected = "released" if row["outcome"] == "pre_call_rejected" else "charged"
            if record[0] != row["item_id"] or (row["settled"] and record[1] != expected):
                _hold("Conversation history conflicts with the checkpoint")
        if records:
            _hold("Conversation has attempts absent from this checkpoint")
        return bool(db.execute("SELECT audio_too_large FROM conversation").fetchone()[0])
