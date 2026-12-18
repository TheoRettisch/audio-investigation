"""Private JSON actions for the installed audio-investigation skill."""

import base64
from contextlib import contextmanager, ExitStack
from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import secrets
import shutil
import sys
from uuid import uuid4

from audio_investigation import AudioError, RawPCM, candidate_selection, compare, render_group
from audio_investigation.budget import MIB, Policy, Size, forecast, split
from audio_investigation.ledger import Ledger
from audio_investigation.recovery import Run


MAX_TRANSPORT = MIB
SKILL_POLICY = Policy()
CHUNK = 24576  # base64 characters, aligned to three-byte input groups
_UNSET = object()


def estimate(selection, frames, options):
    cue = options.get("cue_hz")
    if cue is not None:
        cue += options.get("shift_hz", 0)
    return forecast(
        frames, selection.metadata.rate_hz,
        channels=len(selection.channels) if options.get("mix") == "keep" else 1,
        rate_hz=options["rate_hz"], speed=options.get("speed", 1), cue_hz=cue,
        leading_frames=options.get("leading_frames", 0),
        trailing_frames=options.get("trailing_frames", 0),
    )


def windows(selection, options, window_frames, overlap_frames):
    # Find a fitting source length before reading any samples. Keep the requested bandwidth.
    count = selection.frame_count
    if window_frames is not None and (type(window_frames) is not int or window_frames < 1):
        raise ValueError("Supply a positive integer window length")
    lo, hi = 0, min(count, window_frames or count)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if estimate(selection, mid, options).fits_recording(MAX_TRANSPORT):
            lo = mid
        else:
            hi = mid - 1
    if not lo:
        raise ValueError("Even one frame exceeds the transfer limit. Check padding and speed")
    # A short last (or only) window doesn't shrink the requested overlap limit.
    if lo == count:
        lo = window_frames or max(2, count)
    if overlap_frames is None:
        overlap_frames = max(1, min(lo // 4, selection.metadata.rate_hz // 2))
    return split(uuid4().hex, selection.start_frame, selection.stop_frame,
                 window_frames=lo, overlap_frames=overlap_frames)


def select(source, *, start_frame=None, stop_frame=None, channels=None, seconds=None):
    if seconds is not None:
        if not isinstance(seconds, (list, tuple)) or len(seconds) != 2:
            raise ValueError("Supply two times in seconds")
        if start_frame is not None or stop_frame is not None:
            raise ValueError("Choose either seconds or frame bounds")
        start, stop = (Fraction(str(t)) for t in seconds)
        if start >= stop:
            raise ValueError("Supply an increasing time range")
        start_frame = math.floor(start * source.metadata.rate_hz)
        stop_frame = math.ceil(stop * source.metadata.rate_hz)
    return source.select(0 if start_frame is None else start_frame, stop_frame, channels)


@contextmanager
def preparation(question, *, handle=None, protected=None):
    """Keep new private files only when preparation returns a handle."""
    with ExitStack() as rollback:
        opener = Run.create(question, protected=protected) if handle is None else Run.open(handle)
        with opener as run:
            if handle is None:
                rollback.callback(shutil.rmtree, run.directory)
            elif run.protected:
                raise ValueError("Keep protected listening separate")
            yield run
            if handle is None and not run.pending():
                # An unavailable comparison has no work or handle to retain.
                return
        rollback.pop_all()


def _intersection(event, mapping):
    start, stop = event["event_frames"]
    first = max(start, mapping["source_start_frame"])
    end = min(stop, mapping["source_stop_frame"])
    return [first, end] if first < end else None


def prepare(path, *, raw=None, start_frame=None, stop_frame=None, channels=None,
            seconds=None, handle=None, candidate_binding=_UNSET,
            question="What do you hear?", condition="initial",
            window_frames=None, overlap_frames=None, **options):
    options.setdefault("rate_hz", 24000)
    description = None if raw is None else RawPCM(**raw)
    with preparation(question, handle=handle) as run:
        source = run.source(path, raw=description)
        event = None
        if candidate_binding is _UNSET:
            if "before_frames" in options or "after_frames" in options:
                raise ValueError("Source context requires a candidate binding")
            selection = select(source, start_frame=start_frame, stop_frame=stop_frame,
                               channels=channels, seconds=seconds)
        else:
            manual = (start_frame, stop_frame, channels, seconds)
            if "mix" in options or any(value is not None for value in manual):
                raise ValueError("A candidate defines its own interval and solo channel")
            selection, event = candidate_selection(
                source, candidate_binding, before_frames=options.pop("before_frames", 0),
                after_frames=options.pop("after_frames", 0),
            )
            condition = "prompted"
        plan = windows(selection, options, window_frames, overlap_frames)
        results = render_group([
            (source.select(w.start_frame, w.stop_frame, selection.channels),
             run.directory / f"{w.item_id}.wav") for w in plan
        ], **options)
        excerpts = {}
        try:
            for w, result in zip(plan, results, strict=True):
                result["requested_frames"] = [selection.start_frame, selection.stop_frame]
                if event is not None:
                    mapping = result["mapping"]
                    overlap = _intersection(event, mapping)
                    result["candidate"] = dict(event, intersection_frames=overlap)
                    excerpts[w.item_id] = dict(intersection_frames=overlap, mapping=mapping)
                run.add(result, condition=condition, item_id=w.item_id,
                        batch_id=w.parent_id, parent_id=w.parent_id)
        except (Exception, KeyboardInterrupt):
            if handle is not None:
                # Only this batch's newly published files are ours. Any item
                # already committed by this writer is still pending.
                saved = set(run.pending())
                for w in plan:
                    if w.item_id not in saved:
                        (run.directory / f"{w.item_id}.wav").unlink(missing_ok=True)
            raise
        response = dict(handle=run.handle, items=[w.item_id for w in plan],
                        selection=selection.summary()["selection"])
        if event is not None:
            # Only the sighted coordinator gets the link to the detector evidence.
            response["candidate"] = dict(event, excerpts=excerpts)
        return response


def run_selection(run, spec):
    fields = dict(spec)
    raw = fields.pop("raw", None)
    source = run.source(fields.pop("path"), raw=RawPCM(**raw) if raw is not None else None)
    return select(source, **fields)


def matched(a, b, *, comparison_id, excerpt_frames, comparison=None, handle=None,
            question="What do you hear in each passage?", basis="original", view_pair=None,
            rate_hz=None, gain=1, cue_hz=None):
    """Reproduce the sighted comparison before preparing its two independent items."""
    with preparation(question, handle=handle) as run:
        left, right = run_selection(run, a), run_selection(run, b)
        result = compare(left, right, **({} if comparison is None else comparison))
        if result.summary()["comparison_id"] != comparison_id:
            raise ValueError("Comparison changed. Check both sources, selections and settings")
        return run.finish_matched(
            left, right, result, max_transport_bytes=MAX_TRANSPORT, excerpt_frames=excerpt_frames,
            basis=basis, view_pair=view_pair, rate_hz=rate_hz, gain=gain, cue_hz=cue_hz,
        )


def pairs(reference, candidate, positive, **options):
    """Shuffle trial and section order. The coordinator supplies a known obvious contrast."""
    seed = secrets.token_hex(32)
    rng = random.Random(seed)
    trials = [
        ("candidate", ["reference", "candidate"]),
        ("positive", ["reference", "positive"]),
        ("identical", ["reference", "reference"]),
    ]
    rng.shuffle(trials)
    key = {}
    for label, order in trials:
        rng.shuffle(order)
        key[uuid4().hex] = dict(label=label, order=order)

    options.setdefault("rate_hz", 24000)
    with preparation("Do the sections sound the same or different?",
                     protected=dict(seed=seed, key=key)) as run:
        selections = {}
        for role, spec in zip(("reference", "candidate", "positive"),
                              (reference, candidate, positive)):
            selections[role] = run_selection(run, spec)
        if len({(s.frame_count, s.metadata.rate_hz, len(s.channels))
                for s in selections.values()}) != 1:
            raise ValueError("Match rate, duration and channel count across sections")
        first = selections["reference"]
        size = estimate(first, first.frame_count, options)
        gap = options["rate_hz"] // 2
        frames = size.frames * 2 + gap
        pair = Size(frames, size.channels, 44 + 2 * frames * size.channels, size.rate_hz)
        if not pair.fits_recording(MAX_TRANSPORT):
            raise ValueError("Choose shorter matched passages or defer the trial")

        renders = render_group([
            (s, run.directory / f"{uuid4().hex}.wav") for s in selections.values()
        ], **options)
        copies = dict(zip(selections, renders, strict=True))
        if copies["reference"]["output"]["sha256"] == copies["positive"]["output"]["sha256"]:
            raise ValueError("Positive control vanished in this view")
        batch = uuid4().hex
        for item, trial in key.items():
            a, b = trial["order"]
            run.add_pair(copies[a], copies[b], gap, item_id=item, batch_id=batch)
        return run.handoff()


def trial_answer(answer, *, paired):
    if not isinstance(answer, dict) or set(answer) != {
        "description", "choice", "confidence", "time_seconds"
    }:
        raise ValueError("Supply the four trial fields")
    time = answer["time_seconds"]
    choices = ("same", "different", "uncertain") if paired else ("present", "absent", "uncertain")
    if (not isinstance(answer["description"], str) or not answer["description"].strip()
            or answer["choice"] not in choices
            or answer["confidence"] not in ("low", "medium", "high")
            or (time is not None and (type(time) not in (int, float)
                                      or not math.isfinite(time) or time < 0))):
        raise ValueError("Invalid trial answer")


def trial_outcome(label, choice):
    if label == "positive" and choice == "same":
        return "miss"
    if label == "identical" and choice == "different":
        return "false_alarm"
    if choice in ("present", "absent"):
        if label == "clean":
            return "false_alarm" if choice == "present" else "correct_rejection"
        if label in ("gap", "positive"):
            return "hit" if choice == "present" else "miss"
        raise ValueError("Unknown single-clip condition")
    return choice


def review(run):
    material = run.review_material()
    records = run.review()
    trials = {}
    for item, trial in material["key"].items():
        copy = run.verify(item)
        judgment = records["judgments"].get(item)
        outcome = (trial_outcome(trial["label"], judgment["answer"]["choice"])
                   if judgment else "unanswered")
        trials[item] = dict(**trial, outcome=outcome, judgment=judgment)
        if "segments" in copy:
            trials[item]["segments"] = copy["segments"]
        else:
            trials[item]["render"] = copy
            estimate = judgment["answer"]["time_seconds"] if judgment else None
            trials[item]["timing_error_ms"] = (
                estimate * 1000 - trial["center_ms"]
                if outcome == "hit" and estimate is not None else None
            )
    return dict(seed=material["seed"], trials=trials, responses=records["responses"],
                receipts=records["receipts"], attempts=run.attempts(), coverage=run.coverage())


def reserve(run, items, finish=False):
    if not 1 <= len(items) <= 10 or len(set(items)) != len(items):
        raise ValueError("Request one to ten distinct pending items")
    prior = [a for a in run.attempts() if a["state"] != "deferred"]
    if any(a["state"] != "closed" for a in prior):
        raise ValueError("Finish or reconcile the open transfer first")
    if len(items) > 1 and any(a["item_id"] in items for a in prior):
        raise ValueError("Retry one item at a time")
    tickets = []
    with ExitStack() as rollback:
        for item in items:
            attempt = run.reserve(item, max_transport_bytes=MAX_TRANSPORT, finish=finish,
                                  policy_limit=SKILL_POLICY)
            if attempt is None:
                return dict(deferred=True)
            rollback.callback(run.end, item, attempt, "pre_call_rejected")
            ticket = dict(item=item, attempt=attempt)
            tickets.append(ticket)
            result = run.verify(item)
            size = Size.from_render(result)
            data = Path(result["output"]["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != result["output"]["sha256"]:
                raise ValueError("Copy changed during reservation")
            ticket.update(length=size.transport_bytes, chunk=CHUNK,
                          digest=hashlib.sha256(base64.b64encode(data)).hexdigest())
        rollback.pop_all()
    return tickets


def chunk(run, item, attempt, offset):
    if type(offset) is not int or not 0 <= offset < MAX_TRANSPORT or offset % CHUNK:
        raise ValueError("Invalid transfer request")
    with run.reserved_output(item, attempt).open("rb") as stream:
        stream.seek(offset // 4 * 3)
        data = stream.read(CHUNK // 4 * 3)
    return dict(item=item, attempt=attempt, offset=offset, data=base64.b64encode(data).decode())


def observe(run, item, attempt, evidence, answer=None):
    if item is None or attempt is None:
        raise ValueError("Identify the dispatched item and attempt")
    if run.protected and evidence in ("both_received", "received"):
        paired = run.is_pair(item)
        if paired != (evidence == "both_received"):
            raise ValueError("Confirm exactly the sections presented")
        if answer is not None:
            trial_answer(answer, paired=paired)
        evidence = "received"
    if evidence == "received":
        run.receipt(item, attempt)
        if answer is not None:
            run.respond(item, attempt, answer)
    elif evidence in ("missing", "ambiguous", "uncertain", "failed") and answer is None:
        run.end(item, attempt, evidence)
    else:
        raise ValueError("Require observed audio for an answer")
    accepted = run.review()["judgments"].get(item)
    return dict(judged=accepted is not None and accepted["attempt_id"] == attempt
                and accepted["answer"] == answer)


def main(action, request):
    if action == "matched":
        return matched(**request)
    if action == "pairs":
        return pairs(**request)
    if action == "prepare":
        return prepare(**request)
    if action in ("initialize", "balance"):
        ledger = (Ledger.initialize(**request) if action == "initialize"
                  else Ledger.current(expected_id=request.get("ledger")))
        return dict(ledger=ledger.ledger_id, **asdict(ledger.balance()))
    if action in ("outside", "audio_too_large"):
        ledger = Ledger(request["ledger"])
        balance = (ledger.reconcile_outside(request["outside_bytes"]) if action == "outside"
                   else ledger.mark_audio_too_large())
        return dict(ledger=ledger.ledger_id, **asdict(balance))

    handle = request.pop("handle")
    isolated = request.pop("verified_isolated", False)
    if action in ("reserve", "chunk", "dispatch", "reject", "resume") or "ledger" in request:
        ledger = Ledger.current(expected_id=request.pop("ledger"))
        if action == "reserve":
            balance = ledger.balance()
            if balance.audio_too_large:
                return dict(audio_too_large=True)
            if balance.outside_unknown:
                return dict(outside_unknown=True)
    opener = Run.resume if action == "resume" else Run.open
    with opener(handle, verified_isolated=isolated) as run:
        if action == "resume":
            return run.handoff(max_transport_bytes=MAX_TRANSPORT, finish=request.get("finish", False),
                               policy_limit=SKILL_POLICY)
        if action == "review" and run.protected:
            return review(run)
        if action == "sighted-review":
            return run.sighted_review()
        if action == "coverage" and not run.protected:
            return run.coverage()
        if action == "reserve":
            return reserve(run, **request)
        if action == "chunk":
            return chunk(run, **request)
        if action == "dispatch":
            item, attempt = request["item"], request["attempt"]
            try:
                run.dispatch(item, attempt, policy_limit=SKILL_POLICY)
            except AudioError as exc:
                if exc.code != "dispatch_deferred":
                    raise
                return dict(deferred=True)
            return dict(item=item, attempt=attempt, dispatched=True)
        if action == "reject":
            for pair in request["pairs"]:
                run.end(pair["item"], pair["attempt"], "pre_call_rejected")
            return dict(rejected=True)
        if action == "observe":
            return observe(run, **request)
    raise ValueError("Unknown action")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        print(json.dumps(main(action, json.loads(sys.argv[2])), allow_nan=False))
    except Exception as exc:
        # Never pass paths, decoder details, trial labels or traceback data to a listener.
        message = "Action unconfirmed. Stop and reconcile privately."
        if action in ("prepare", "matched", "initialize", "balance", "outside", "audio_too_large", "pairs"):
            message = str(exc)
        print(json.dumps({"error": message}), file=sys.stderr)
        sys.exit(1)
