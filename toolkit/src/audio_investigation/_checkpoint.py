"""Private, single-writer storage for an investigation, independent of its ledgers."""

from contextlib import contextmanager, ExitStack, closing
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat

from ._formats import AudioError
from ._processing import mix_operation
from ._render import render_digest
from ._selection import _channels, source_identity


_ROOT = Path(f"/tmp/audio-investigation-runs-{os.getuid()}")
_SCHEMA = """
CREATE TABLE manifest (
    version INTEGER NOT NULL, run_id TEXT PRIMARY KEY, question TEXT NOT NULL,
    retry_limit INTEGER NOT NULL CHECK(retry_limit >= 0)
) STRICT;
CREATE TABLE protected (material TEXT NOT NULL) STRICT;
CREATE TABLE items (
    item_id TEXT PRIMARY KEY, batch_id TEXT NOT NULL, parent_id TEXT,
    condition TEXT NOT NULL, render TEXT NOT NULL
) STRICT;
CREATE TABLE numerical (
    item_id TEXT REFERENCES items, start INTEGER, stop INTEGER,
    PRIMARY KEY(item_id, start, stop)
) STRICT;
CREATE TABLE attempts (
    attempt_id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES items,
    ledger_id TEXT NOT NULL, thread_hash TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('planned','reserved','dispatched','closed','deferred')),
    outcome TEXT, settled INTEGER NOT NULL DEFAULT 0,
    UNIQUE(item_id, attempt_id)
) STRICT;
CREATE UNIQUE INDEX one_active ON attempts(item_id)
    WHERE state IN ('planned','reserved','dispatched');
CREATE TABLE receipts (
    item_id TEXT, attempt_id TEXT, evidence TEXT NOT NULL,
    CHECK((item_id IS NOT NULL AND attempt_id IS NOT NULL) = (evidence='received')),
    UNIQUE(item_id, attempt_id),
    FOREIGN KEY(item_id, attempt_id) REFERENCES attempts(item_id, attempt_id)
) STRICT;
CREATE TABLE responses (
    item_id TEXT NOT NULL, attempt_id TEXT NOT NULL, answer TEXT NOT NULL,
    UNIQUE(item_id, attempt_id, answer),
    FOREIGN KEY(item_id, attempt_id) REFERENCES attempts(item_id, attempt_id)
) STRICT;
CREATE TABLE judgments (
    item_id TEXT PRIMARY KEY, attempt_id TEXT NOT NULL, answer TEXT NOT NULL,
    FOREIGN KEY(item_id, attempt_id) REFERENCES receipts(item_id, attempt_id),
    FOREIGN KEY(item_id, attempt_id, answer) REFERENCES responses(item_id, attempt_id, answer)
) STRICT;
"""


def hold(message):
    raise AudioError("checkpoint_hold", message)


def opaque(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{32}", value):
        hold("Use an opaque UUID hex identifier for listening work")
    return value


def encode(value):
    try:
        return json.dumps(value, allow_nan=False, sort_keys=True)
    except (TypeError, ValueError) as exc:
        raise AudioError("checkpoint_hold", "Expected finite JSON checkpoint data") from exc


def source_binding(info):
    """Keep the locator separate from the recording digest and interpretation."""
    return Path(info["path"]).resolve(), encode(source_identity(info))


def source_bindings(db):
    """Index the saved inputs once per open run, including completed trials."""
    bindings = {}
    for render, in db.execute("SELECT render FROM items"):
        result = json.loads(render)
        sections = [s["render"] for s in result["segments"]] if "segments" in result else [result]
        for section in sections:
            path, identity = source_binding(section["input"]["source"])
            bindings.setdefault(path, set()).add(identity)
    return bindings


def verified_mix(result):
    """Check the mix and its binding to this WAV, including for historical coverage."""
    expected = _check_mix(result)
    try:
        digest = render_digest(result)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise AudioError("checkpoint_hold", "Incomplete listening render") from exc
    if result.get("render_sha256") != digest:
        hold("Missing or inconsistent render checksum. Reconcile this listening copy")
    return expected


def _check_mix(result):
    try:
        mix, = (op for op in result["operations"] if op["op"] == "mix")
        roles = result["input"]["source"]["channel_roles"]
        indices = _channels(result["input"]["selection"]["channels"], len(roles))
        mode = mix["mode"]
        if mode == "weighted":
            mode = [entry["weight"] for entry in mix["outputs"][0]]
        expected = mix_operation(indices, roles, mode)
        # JSON distinguishes boolean and fractional indices from integer indices.
        if (len(expected["outputs"]) == result["output"]["channels"]
                and encode(mix) == encode(expected)):
            return expected
    except (AudioError, IndexError, KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise AudioError("checkpoint_hold", "Invalid listening mix") from exc
    hold("Listening mix disagrees with the selected channels or copy")


def request_digest(result, item, parent, condition):
    """Bind the checked request and its private associations to this window."""
    data = encode([item, opaque(parent), condition, result])
    return hashlib.sha256(data.encode()).hexdigest()


def _bound_render(row):
    result = json.loads(row["render"])
    if "comparison" in result and "request_sha256" not in result:
        hold("Missing comparison request digest. Reconcile this matched passage")
    if {"requested_frames", "candidate", "comparison", "request_sha256"}.intersection(result):
        digest = result.pop("request_sha256", None)
        if digest != request_digest(result, row["item_id"], row["parent_id"], row["condition"]):
            hold("Listening request or private link changed. Reconcile this item")
    return result


def saved_render(db, row):
    """Check both ends of a matched link even when only one item is pending."""
    result = _bound_render(row)
    if "comparison" not in result:
        return result
    link = result["comparison"]
    if not isinstance(link, dict):
        hold("Invalid comparison link")
    partner = opaque(link.get("partner"))
    side = link.get("side")
    if partner == row["item_id"] or side not in ("a", "b"):
        hold("Invalid comparison side or partner")
    other = db.execute("SELECT * FROM items WHERE item_id=?", (partner,)).fetchone()
    if (other is None or row["batch_id"] != row["parent_id"]
            or other["batch_id"] != row["batch_id"] or other["parent_id"] != row["parent_id"]
            or other["condition"] != row["condition"]):
        hold("Missing comparison partner or conflicting batch")
    expected = dict(link, side="b" if side == "a" else "a", partner=row["item_id"])
    if encode(_bound_render(other).get("comparison")) != encode(expected):
        hold("Comparison partners disagree about the matched passage")
    return result


def verify_request(result, selection, mix):
    """Check optional sighted metadata against the verified source window."""
    if "requested_frames" not in result and "candidate" not in result:
        return
    first, end = result["requested_frames"]
    if (type(first) is not int or type(end) is not int
            or not 0 <= first <= selection.start_frame
            or not selection.stop_frame <= end <= selection.metadata.frame_count):
        hold("Listening window lies outside the requested source interval")
    if "candidate" not in result:
        return
    event = result["candidate"]
    start, stop = event["event_frames"]
    index = event["source_index"]
    if (type(start) is not int or type(stop) is not int or not first <= start < stop <= end
            or type(index) is not int or selection.channels != (index,) or mix["mode"] != "mono"
            or not re.fullmatch("[0-9a-f]{64}", event["scan_id"])
            or not re.fullmatch(f"{index}/[a-z_]+/{start}/{stop}", event["key"])):
        hold("Candidate identity disagrees with the requested solo")
    for field, actual in (("before_frames", start - first), ("after_frames", end - stop)):
        margin = event[field]
        requested = margin["requested"]
        if type(requested) is not int or requested < actual:
            hold("Invalid requested candidate context")
        expected = dict(requested=requested, actual=actual, missing=requested - actual)
        if encode(margin) != encode(expected):
            hold("Candidate context disagrees with the requested interval")
    lo, hi = max(start, selection.start_frame), min(stop, selection.stop_frame)
    if encode(event["intersection_frames"]) != encode([lo, hi] if lo < hi else None):
        hold("Candidate intersection disagrees with the listening window")


def _private(path, kind):
    info = path.lstat()
    if not kind(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        hold("Use owner-only investigation storage")


@contextmanager
def checkpoint(handle, root, *, initial=None):
    """Lock across independent checkpoint commits and ledger transactions."""
    base = _ROOT if root is None else Path(root).absolute()
    directory = base / opaque(handle)
    path = directory / "run.sqlite3"
    with ExitStack() as rollback, ExitStack() as stack:
        try:
            if initial is not None:
                base.mkdir(mode=0o700, exist_ok=True)
            _private(base, stat.S_ISDIR)
            if initial is not None:
                directory.mkdir(mode=0o700)
                rollback.callback(shutil.rmtree, directory)
                os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            _private(directory, stat.S_ISDIR)
            lock = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, lock)
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _private(path, stat.S_ISREG)
            db = stack.enter_context(closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)))
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA synchronous = FULL")
            if initial is not None:
                question, limit, protected = initial
                with db:
                    db.executescript("BEGIN IMMEDIATE;\n" + _SCHEMA)
                    db.execute("INSERT INTO manifest VALUES (1, ?, ?, ?)", (handle, question, limit))
                    if protected is not None:
                        db.execute("INSERT INTO protected VALUES (?)", (encode(protected),))
            rows = db.execute("SELECT * FROM manifest").fetchall()
            if (len(rows) != 1 or rows[0]["version"] != 1 or rows[0]["run_id"] != handle
                    or db.execute("PRAGMA foreign_key_check").fetchone()):
                hold("Inconsistent or unsupported investigation checkpoint")
        except (OSError, sqlite3.Error, OverflowError) as exc:
            raise AudioError(
                "checkpoint_hold", "Cannot open private checkpoint. Check storage and active writer"
            ) from exc
        # Once opened, normal runs must survive interruptions and failed writes.
        rollback.pop_all()
        yield db, directory, rows[0]
