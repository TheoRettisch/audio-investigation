"""Investigation checkpoints. Only the receiving listener can attest to delivery."""

from contextlib import contextmanager, ExitStack
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from ._checkpoint import (
    checkpoint, encode, hold, opaque, request_digest, saved_render, source_binding, source_bindings,
    verified_mix, verify_request,
)
from ._comparison_render import matched_copies, matched_passage
from ._coverage import coverage, requests
from ._formats import AudioError, RawPCM
from ._input import open_audio
from ._mapping import time_map
from ._pair import pair, verify_pair
from ._results import memory_guard
from .budget import Size
from .ledger import Ledger, _check_history, _reconcile, _thread_hash


class Run:
    """Open one investigation at a time per handle. Closing retains it for continuation."""

    @classmethod
    @contextmanager
    def create(cls, question, *, retry_limit=1, protected=None, root=None):
        if not isinstance(question, str) or not question.strip():
            hold("Supply a listening question")
        if type(retry_limit) is not int or retry_limit < 0:
            hold("Declare a finite nonnegative integer retry limit")
        initial = question, retry_limit, protected
        with checkpoint(uuid4().hex, root, initial=initial) as args, ExitStack() as stack:
            yield cls(*args, stack)

    @classmethod
    @contextmanager
    def open(cls, handle, *, root=None, verified_isolated=False):
        """Open for review or a single action. Use recover after an interruption."""
        with checkpoint(handle, root) as args, ExitStack() as stack:
            run = cls(*args, stack)
            if verified_isolated is True:
                run._isolated_thread = _thread_hash()
            yield run

    @classmethod
    @contextmanager
    def resume(cls, handle, *, root=None, verified_isolated=False, raw_by_item=None):
        """Continue after interruption, never while a submission is still in flight."""
        with cls.open(handle, root=root, verified_isolated=verified_isolated) as run:
            run._destination()
            pending = run.recover()
            descriptions = {} if raw_by_item is None else raw_by_item
            for item in set(pending).union(descriptions):
                run.verify(item, raw=descriptions.get(item))
            yield run

    def __init__(self, db, directory, manifest, stack):
        self._db = db
        self._stack = stack
        self._sources = {}
        self._bindings = None
        self.directory = directory
        self.handle = manifest["run_id"]
        self.question = manifest["question"]
        self._retry_limit = manifest["retry_limit"]
        self._failed = False
        self._isolated_thread = None
        self._unavailable = set()

    def source(self, path, *, raw=None):
        """Share a validated recording until run close or matched batch finalization."""
        path = str(Path(path).absolute())
        # RawPCM equality alone treats invalid floats and booleans as integer fields.
        key = path, None if raw is None else encode(asdict(raw))
        if key not in self._sources:
            source = self._stack.enter_context(open_audio(path, raw=raw))
            if self._bindings is None:
                self._bindings = source_bindings(self._db)
            locator, identity = source_binding(source.select().summary()["source"])
            if self._bindings.setdefault(locator, {identity}) != {identity}:
                hold("Source or interpretation changed. Reconcile this recording")
            self._sources[key] = source
        source = self._sources[key]
        source._check()
        return source

    @contextmanager
    def _write(self):
        if self._failed:
            hold("Checkpoint failed. Reopen and reconcile before continuing")
        try:
            with self._db:
                yield self._db
        except (sqlite3.Error, OverflowError) as exc:
            self._failed = True
            raise AudioError(
                "checkpoint_hold", "Checkpoint write unconfirmed. Stop and reconcile the attempt"
            ) from exc

    def _render_record(self, result, item, parent, condition):
        """Normalize and verify a new render before binding its private request."""
        copy = json.loads(encode(result))
        try:
            for section in [copy, *(s["render"] for s in copy.get("segments", []))]:
                output = section["output"]
                output["path"] = str(Path(output["path"]).absolute())
                if "input" in section:
                    info = section["input"]["source"]
                    info["path"] = str(Path(info["path"]).absolute())
        except (KeyError, TypeError) as exc:
            raise AudioError("checkpoint_hold", "Supply the complete render result") from exc
        self._verify(copy)
        if "requested_frames" in copy or "comparison" in copy:
            copy["request_sha256"] = request_digest(copy, item, parent, condition)
        return encode(copy)

    def add(self, result, *, condition="initial", item_id=None, parent_id=None, batch_id=None):
        """Bind one render permanently. Pass split window IDs to retain the plan."""
        item = uuid4().hex if item_id is None else opaque(item_id)
        batch = item if batch_id is None else opaque(batch_id)
        if parent_id is not None:
            opaque(parent_id)
        if not isinstance(condition, str) or not condition.strip():
            hold("Supply a listening condition")
        if "comparison" in result:
            hold("Register matched partners together with finish_matched")
        record = self._render_record(result, item, parent_id, condition)
        with self._write() as db:
            db.execute("INSERT INTO items VALUES (?, ?, ?, ?, ?)",
                       (item, batch, parent_id, condition, record))
        return item

    @memory_guard("matched listening batch")
    def finish_matched(self, a, b, result, *, max_transport_bytes, **options):
        """Close run sources and checkpoint both sighted members as separate items."""
        if self.protected:
            hold("Keep protected listening separate")
        export, solos = matched_passage(a, b, result, **options)
        if solos is None:
            return dict(status="unavailable", reason=export["reason"], items=[])

        association = {k: export[k] for k in (
            "comparison_id", "basis", "view_pair", "timing", "passage", "settings",
        )}
        batch = uuid4().hex
        with matched_copies(self.directory, solos, export["settings"], max_transport_bytes) as copies:
            items, renders = copies
            members = {}
            rows = []
            for i, (item, render) in enumerate(zip(items, renders, strict=True)):
                side = "ab"[i % 2]
                partner = items[i + 1 if side == "a" else i - 1]
                render["comparison"] = dict(association, side=side, partner=partner)
                record = self._render_record(render, item, batch, "prompted")
                rows.append((item, batch, batch, "prompted", record))
                members[item] = dict(side=side, partner=partner, mapping=render["mapping"])
            response = dict(handle=self.handle, status="completed", items=items,
                            comparison=dict(association, members=members))
            # A late source check must still be able to roll back both links,
            # including when appending to a run with earlier judgments.
            self._sources.clear()
            self._stack.close()
            with self._write() as db:
                db.executemany("INSERT INTO items VALUES (?, ?, ?, ?, ?)", rows)
        return response

    def add_pair(self, first, second, gap_frames, *, item_id, batch_id):
        """Join two matched, group-rendered copies as a single listening attempt."""
        path = self.directory / f"{opaque(item_id)}.wav"
        result = pair(self._verify(first), self._verify(second), gap_frames, path)
        return self.add(result, condition="pair", item_id=item_id, batch_id=batch_id)

    @property
    def protected(self):
        return self._db.execute("SELECT 1 FROM protected").fetchone() is not None

    def review_material(self):
        """Only release the key after completion or exhaustion, outside listener threads."""
        attempts = self.attempts()
        if (any(a["thread_hash"] == _thread_hash() or
                (a["state"] != "deferred" and not a["settled"]) for a in attempts)
                or self.handoff()["items"]):
            hold("Separate review requires a finished listening pass")
        return json.loads(self._db.execute("SELECT material FROM protected").fetchone()[0])

    def _item(self, item_id):
        row = self._db.execute("SELECT * FROM items WHERE item_id=?", (opaque(item_id),)).fetchone()
        if row is None:
            hold("Unknown listening item")
        return row

    def _verify(self, result, raw=None):
        try:
            if "segments" in result:
                if raw is not None:
                    hold("Verify the raw interpretation of each trial section separately")
                return verify_pair(result, self._verify)
            summary = result["input"]
            info = summary["source"]
            bounds = summary["selection"]
            if raw is None and info["raw"] is not None:
                raw = RawPCM(**info["raw"])
            source = self.source(info["path"], raw=raw)
            selection = source.select(
                bounds["start_frame"], bounds["stop_frame"], bounds["channels"]
            )
            if selection.summary() != summary:
                hold("Source or interpretation changed. Reconcile this item")
            mapping = time_map(selection, result["operations"])
            size = Size.from_render(result)
            verify_request(result, selection, verified_mix(result))
            source._check()
            stages = {op["op"]: op for op in result["operations"]}
            trailing = stages["pad"]["trailing_output_frames"]
            if (mapping != result["mapping"]
                    or mapping["output_rate_hz"] != result["output"]["rate_hz"]
                    or mapping["content_stop_output_frame"] + trailing != size.frames):
                hold("Render mapping disagrees with the source or copy")
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            raise AudioError("checkpoint_hold", "Invalid listening manifest") from exc
        return result

    def verify(self, item_id, *, raw=None):
        """Recheck the original and WAV before reuse, including any supplied raw clock."""
        return self._verify(saved_render(self._db, self._item(item_id)), raw)

    def is_pair(self, item_id):
        """Use the saved presentation shape even if a source moved after dispatch."""
        return "segments" in json.loads(self._item(item_id)["render"])

    def attempts(self):
        return [dict(row) for row in self._db.execute("SELECT * FROM attempts ORDER BY rowid")]

    def _attempt(self, item_id, attempt_id):
        row = self._db.execute("SELECT * FROM attempts WHERE item_id=? AND attempt_id=?",
                               (opaque(item_id), opaque(attempt_id))).fetchone()
        if row is None:
            hold("Attempt does not match the requested item")
        return row

    def _local_attempt(self, item_id, attempt_id):
        """Check the observer before saving any evidence, including late answers."""
        row = self._attempt(item_id, attempt_id)
        if row["thread_hash"] != _thread_hash():
            hold("Only the original conversation can report this attempt")
        Ledger.current(expected_id=row["ledger_id"])
        return row

    def _destination(self):
        ledger = Ledger.current()
        current = _thread_hash()
        histories = {}
        for row in self.attempts():
            histories.setdefault((row["thread_hash"], row["ledger_id"]), []).append(row)
        self._unavailable.clear()
        for (thread, previous), attempts in histories.items():
            if thread == current and ledger.ledger_id != previous:
                hold("Current ledger conflicts with the saved conversation")
            try:
                oversized = _check_history(self.handle, thread, previous, attempts)
            except AudioError as exc:
                if (current != self._isolated_thread or current == thread
                        or not isinstance(exc.__cause__, FileNotFoundError)):
                    raise
                # Preserve the old obligation. Isolation permits new charges
                # here but cannot settle or erase a missing ledger's history.
                self._unavailable.add(previous)
                continue
            if (oversized and thread != current and current != self._isolated_thread
                    and not ledger._verified_fresh()):
                hold("Verify destination isolation after an audio size failure")
        return ledger

    def _prior(self, item_id):
        return self._db.execute("""
            SELECT * FROM attempts WHERE item_id=? AND state!='deferred'
        """, (item_id,)).fetchall()

    def _unresolved(self, previous):
        return any(
            row["state"] != "closed"
            or (not row["settled"] and row["ledger_id"] not in self._unavailable)
            for row in previous
        )

    def reserve(self, item_id, *, max_transport_bytes, finish=False, policy_limit=None):
        """Commit intent first. Return a new reserved attempt ID or None if deferred."""
        item = self._item(item_id)
        ledger = self._destination()
        previous = self._prior(item_id)
        if item_id not in self.pending():
            hold("This item already has a judgment")
        if self._unresolved(previous):
            hold("Reconcile previous attempts before retrying")
        if len(previous) > self._retry_limit:
            hold("Listening retry limit exhausted")
        # A retry in a different conversation is new work for that ledger.
        purpose = "finish" if finish else "ordinary"
        if any(row["ledger_id"] == ledger.ledger_id for row in previous):
            purpose = "retry"
        result = self.verify(item_id)
        attempt = uuid4().hex
        with self._write() as db:
            db.execute("""INSERT INTO attempts(attempt_id,item_id,ledger_id,thread_hash,state)
                          VALUES (?,?,?,?,'planned')""",
                       (attempt, item_id, ledger.ledger_id, _thread_hash()))
        members = [r[0] for r in self._db.execute(
            "SELECT item_id FROM items WHERE batch_id=?", (item["batch_id"],)
        )]
        plan = ledger.reserve(
            self.handle, item["batch_id"], {item_id: (attempt, result)},
            remaining=members, max_transport_bytes=max_transport_bytes,
            purpose=purpose, policy_limit=policy_limit,
        )
        state = "reserved" if plan.eligible else "deferred"
        with self._write() as db:
            db.execute("UPDATE attempts SET state=? WHERE attempt_id=?", (state, attempt))
        return attempt if plan.eligible else None

    def reserved_output(self, item_id, attempt_id):
        """Verify the reserved WAV without decoding the original for every chunk."""
        if self._local_attempt(item_id, attempt_id)["state"] != "reserved":
            hold("Transfer requires a matching unused reservation")
        result = saved_render(self._db, self._item(item_id))
        if "segments" not in result:
            verified_mix(result)
        Size.from_render(result)
        return Path(result["output"]["path"])

    def dispatch(self, item_id, attempt_id, *, policy_limit=None):
        """Commit the one-way marker before the native call. Returns no audio evidence."""
        row = self._attempt(item_id, attempt_id)
        ledger = self._destination()
        if row["thread_hash"] != _thread_hash() or row["ledger_id"] != ledger.ledger_id:
            hold("Dispatch requires the reserving conversation")
        if item_id not in self.pending():
            hold("This item already has a judgment")
        if row["state"] != "reserved":
            hold("Dispatch requires a matching unused reservation")
        result = self.verify(item_id)
        if not Size.from_output(result["output"]).fits_recording():
            hold("Reserved copy exceeds recording limits")
        with ledger._dispatch(self.handle, item_id, attempt_id, policy_limit) as allowed:
            if allowed:
                with self._write() as db:
                    db.execute("UPDATE attempts SET state='dispatched' WHERE attempt_id=?", (attempt_id,))
                return result
        # A definite refusal precedes the marker. Never release on a write failure.
        self.end(item_id, attempt_id, "pre_call_rejected")
        raise AudioError("dispatch_deferred", "Conversation audio no longer permits dispatch")

    def pending(self):
        """Include unanswered items even when delivered, deferred or out of retries."""
        return tuple(row[0] for row in self._db.execute("""
            SELECT item_id FROM items LEFT JOIN judgments USING(item_id)
            WHERE judgments.attempt_id IS NULL ORDER BY items.rowid
        """))

    def _pending_status(self):
        for item in self.pending():
            prior = self._prior(item)
            if self._unresolved(prior):
                yield item, "unreconciled"
            elif len(prior) > self._retry_limit:
                yield item, "exhausted"
            else:
                yield item, "eligible"

    def _presented(self, item_id, attempt_id):
        row = self._local_attempt(item_id, attempt_id)
        if row["state"] not in ("dispatched", "closed") or row["outcome"] in (
            "pre_call_rejected", "interrupted_before_dispatch", "reservation_unknown"
        ):
            hold("Cannot associate listening evidence with an unsubmitted attempt")
        return row

    @staticmethod
    def _match(db, item_id, attempt_id):
        # Both event orders are valid. Multiple incompatible candidate answers
        # before the receipt cannot identify a unique judgment.
        db.execute("""
            INSERT INTO judgments
            SELECT item_id, attempt_id, answer FROM responses
            WHERE item_id=? AND attempt_id=? AND EXISTS (
                SELECT 1 FROM receipts WHERE item_id=? AND attempt_id=? AND evidence='received'
            )
            GROUP BY item_id, attempt_id HAVING COUNT(*)=1
            ON CONFLICT(item_id) DO NOTHING
        """, (item_id, attempt_id, item_id, attempt_id))

    def receipt(self, item_id=None, attempt_id=None):
        """Record an actual complete audio block. Missing labels cannot identify a trial."""
        if item_id is None or attempt_id is None:
            with self._write() as db:
                db.execute("INSERT INTO receipts VALUES (?, ?, 'ambiguous')", (item_id, attempt_id))
            return
        row = self._presented(item_id, attempt_id)
        with self._write() as db:
            db.execute("INSERT INTO receipts VALUES (?, ?, 'received') ON CONFLICT DO NOTHING",
                       (item_id, attempt_id))
            self._match(db, item_id, attempt_id)
            if row["state"] == "dispatched":
                db.execute("UPDATE attempts SET state='closed', outcome='received' WHERE attempt_id=?",
                           (attempt_id,))
        if not row["settled"]:
            self._settle(self._attempt(item_id, attempt_id))

    def respond(self, item_id, attempt_id, answer):
        """Preserve each distinct answer, including conflicts, without replacing judgments."""
        self._presented(item_id, attempt_id)
        if not ((isinstance(answer, str) and answer.strip()) or (isinstance(answer, dict) and answer)):
            hold("Supply a listening response")
        with self._write() as db:
            db.execute("INSERT INTO responses VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                       (item_id, attempt_id, encode(answer)))
            self._match(db, item_id, attempt_id)

    def review(self):
        """Private evidence for review outside the listening context."""
        receipts = [dict(row) for row in self._db.execute("SELECT * FROM receipts ORDER BY rowid")]
        responses = []
        judgments = {}
        for row in self._db.execute("""
            SELECT r.*, j.answer AS accepted, j.attempt_id AS winner,
                   COUNT(*) OVER (PARTITION BY r.attempt_id) AS candidates
            FROM responses r LEFT JOIN judgments j USING(item_id) ORDER BY r.rowid
        """):
            item, attempt, answer = row["item_id"], row["attempt_id"], json.loads(row["answer"])
            conflict = row["candidates"] > 1 or (
                row["accepted"] is not None and row["accepted"] != row["answer"]
            )
            responses.append(dict(item_id=item, attempt_id=attempt, answer=answer, conflict=conflict))
            if row["winner"] == attempt and row["accepted"] == row["answer"]:
                judgments[item] = dict(attempt_id=attempt, answer=answer)
        return dict(receipts=receipts, responses=responses, judgments=judgments)

    def sighted_review(self):
        """Verify registered work privately, without settling attempts or offering calls."""
        if self.protected:
            hold("Keep protected listening separate")
        plans = requests(self._db, self.verify)
        return dict(**self.review(), requests=plans, attempts=self.attempts(),
                    pending=dict(self._pending_status()), coverage=self.coverage())

    def end(self, item_id, attempt_id, outcome):
        """Close a failed or uncertain attempt, or affirm rejection before dispatch."""
        row = self._local_attempt(item_id, attempt_id)
        if row["state"] == "closed" and row["outcome"] == outcome:
            if not row["settled"]:
                self._settle(row)
            return
        if outcome == "pre_call_rejected":
            if row["state"] != "reserved":
                hold("Cannot release a possible call")
        elif row["state"] != "dispatched" or outcome not in (
            "failed", "uncertain", "missing", "ambiguous"
        ):
            hold("Outcome disagrees with dispatch history")
        with self._write() as db:
            db.execute("UPDATE attempts SET state='closed', outcome=? WHERE attempt_id=?",
                       (outcome, attempt_id))
        self._settle(self._attempt(item_id, attempt_id))

    def _settle(self, row):
        # The ledger can commit before the checkpoint. Repeating settlement
        # after a stop in this gap is safe and never creates another debit.
        missing = row["ledger_id"] in self._unavailable
        reserved = missing or _reconcile(self.handle, row)
        outcome = row["outcome"]
        if reserved and not outcome:
            outcome = {
                "planned": "reservation_unknown" if missing else "interrupted_before_dispatch",
                "reserved": "interrupted_before_dispatch",
                "dispatched": "uncertain",
            }[row["state"]]
        with self._write() as db:
            db.execute("UPDATE attempts SET state=?, outcome=?, settled=? WHERE attempt_id=?",
                       ("closed" if reserved else "deferred", outcome, not missing, row["attempt_id"]))

    def recover(self):
        """Abandon interrupted calls. Never reuse their IDs or invent delivery."""
        for row in self.attempts():
            if not row["settled"] and row["state"] != "deferred":
                self._settle(row)
        return self.pending()

    def handoff(self, *, max_transport_bytes=None, finish=False, policy_limit=None):
        """Return opaque references. Supply a transfer limit to plan against the destination."""
        ledger = self._destination() if max_transport_bytes is not None else None
        sizes = {}
        for item, status in self._pending_status():
            if status == "eligible":
                output = self.verify(item)["output"]
                sizes[item] = Size.from_output(output)
        if ledger is None:
            # Offline preparation and protected review must see all retryable work.
            return {"handle": self.handle, "items": list(sizes)}
        plan = ledger._plan_handoff(
            self.handle, sizes, max_transport_bytes=max_transport_bytes, finish=finish,
            policy_limit=policy_limit,
        )
        return {"handle": self.handle, "items": list(plan.eligible)}

    def examined(self, item_id, start, stop):
        """Record actual numerical inspection of this view on the original frame grid."""
        result = self.verify(item_id)
        if "segments" in result:
            hold("Record numerical work on separate source selections")
        selection = result["input"]["selection"]
        if (type(start) is not int or type(stop) is not int
                or not selection["start_frame"] <= start < stop <= selection["stop_frame"]):
            hold("Supply a nonempty source interval within this item")
        with self._write() as db:
            db.execute("INSERT INTO numerical VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                       (item_id, start, stop))

    def coverage(self):
        """Private interval unions and gaps by source, channel view and presentation."""
        return coverage(self._db)
