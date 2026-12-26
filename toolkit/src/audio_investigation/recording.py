"""Partial recordings on native clocks, projected into verified contiguous selections."""

import argparse
from contextlib import contextmanager, ExitStack
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from . import AudioError, RawPCM, analyze, compare, detect_events, open_audio, render_group
from ._record_json import encode, fields, fingerprint, read_json
from .stimuli import _destination, _publish


def _check(ok, reason):
    if not ok:
        raise AudioError("invalid_coverage", reason)


def _integer(value, minimum=0):
    _check(type(value) is int and minimum <= value < 2**63, "Invalid frame, rate, channel or revision")
    return value


def _label(value):
    _check(isinstance(value, str) and value.strip() and len(value) <= 256, "Expected a name or loss reason")


def _bounds(frames):
    _check(isinstance(frames, (list, tuple)) and len(frames) == 2, "Expected half-open frame bounds")
    first = _integer(frames[0])
    return first, _integer(frames[1], first + 1)


def _channels(channels):
    _check(isinstance(channels, (list, tuple)) and channels and
           len({_integer(c) for c in channels}) == len(channels), "Choose distinct channels")


def _identity(source, revision):
    info = source.metadata
    return dict(revision=_integer(revision, 1), sha256=info.sha256,
                size_bytes=Path(info.path).stat().st_size, rate_hz=info.rate_hz,
                channels=info.channels, frame_count=info.frame_count,
                raw=asdict(info.raw) if info.raw else None, timeline=info.timeline,
                decoder=info.decoder, decoder_version=info.decoder_version,
                libsndfile_version=info.libsndfile_version)


def payload(path, *, revision=1, raw=None):
    """Fingerprint a payload and its decoding interpretation. Store paths separately."""
    with open_audio(path, raw=raw) as source:
        return _identity(source, revision)


def _payload(identity):
    fields(identity, "revision sha256 size_bytes rate_hz channels frame_count raw timeline "
           "decoder decoder_version libsndfile_version")
    for key in ("revision", "size_bytes", "rate_hz", "channels", "frame_count"):
        _integer(identity[key], 1)
    digest = identity["sha256"]
    _check(isinstance(digest, str) and len(digest) == 64 and
           set(digest) <= set("0123456789abcdef"), "Invalid payload identity")
    for key in ("timeline", "decoder", "decoder_version", "libsndfile_version"):
        _label(identity[key])
    if identity["raw"] is not None:
        fields(identity["raw"], "rate_hz channels format layout")


def validate(descriptor):
    """Return a detached, structurally checked descriptor. This does no file I/O."""
    doc = json.loads(encode(descriptor))
    fields(doc, "version owner capture_id capture_revision revision clock channels epochs payloads")
    _check(_integer(doc["version"]) == 1, "Unsupported coverage revision")
    for key in ("owner", "clock", "capture_id"):
        _label(doc[key])
    for key in ("revision", "capture_revision"):
        _integer(doc[key], 1)
    _channels(doc["channels"])
    files = doc["payloads"]
    _check(isinstance(files, dict), "Expected payload identities")
    for key, identity in files.items():
        _label(key)
        _payload(identity)
    epochs = doc["epochs"]
    _check(isinstance(epochs, list) and epochs, "Expected clock epochs")
    seen, storage = set(), {}
    for epoch in epochs:
        fields(epoch, "epoch frames rate_hz runs")
        _label(epoch["epoch"])
        _check(epoch["epoch"] not in seen, "Duplicate epoch")
        seen.add(epoch["epoch"])
        start, stop = _bounds(epoch["frames"])
        rate = _integer(epoch["rate_hz"], 1)
        cursor = dict.fromkeys(doc["channels"], start)
        _check(isinstance(epoch["runs"], list), "Expected recording runs")
        for run in epoch["runs"]:
            fields(run, "channel frames", "reason payload payload_revision file_channel stored_frames")
            channel = _integer(run["channel"])
            low, high = _bounds(run["frames"])
            _check(cursor.get(channel) == low and high <= stop,
                   "Missing, unordered, overlapping or out-of-range mapping")
            cursor[channel] = high
            if "reason" in run:
                fields(run, "channel frames reason")
                _label(run["reason"])
                continue
            fields(run, "channel frames payload payload_revision file_channel stored_frames")
            key = run["payload"]
            _label(key)
            _check(key in files, "Undeclared payload")
            info = files[key]
            _check(rate == info["rate_hz"] and
                   _integer(run["payload_revision"], 1) == info["revision"], "Wrong rate or payload revision")
            first, end = _bounds(run["stored_frames"])
            index = _integer(run["file_channel"])
            _check(index < info["channels"] and end <= info["frame_count"] and
                   end - first == high - low, "Invalid source-to-file map")
            storage.setdefault((key, index), []).append((first, end))
        _check(all(v == stop for v in cursor.values()), "Unaccounted channel tail")
    _distinct_frames(storage)
    _check(set(files) == {key for key, _ in storage}, "Unreferenced payload")
    return doc


def _distinct_frames(storage):
    for intervals in storage.values():
        intervals.sort()
        _check(all(b <= c for (_, b), (c, _) in zip(intervals, intervals[1:])),
               "Reused stored frames across coverage runs")


def _bound_frames(doc, sources):
    """Two descriptor keys may have opened the same underlying file."""
    formats = {}
    for source in sources.values():
        raw = source.metadata.raw
        _check(formats.setdefault(source._file_key, raw) == raw,
               "Conflicting interpretations of one recording")
    if len(formats) == len(sources):
        return
    storage = {}
    for epoch in doc["epochs"]:
        for run in epoch["runs"]:
            source = sources.get(run.get("payload"))
            if source is not None:
                storage.setdefault((source._file_key, run["file_channel"]), []).append(run["stored_frames"])
    _distinct_frames(storage)


def _epoch(doc, name):
    for epoch in doc["epochs"]:
        if epoch["epoch"] == name:
            return epoch
    raise AudioError("invalid_coverage", "Choose a declared epoch")


def _selected_payloads(epoch, channels, bounds):
    low, high = _bounds(bounds)
    _channels(channels)
    return {r["payload"] for r in epoch["runs"]
            if "payload" in r and r["channel"] in channels
            and r["frames"][0] < high and r["frames"][1] > low}


@contextmanager
def _sources(doc, bindings, *, selected=None):
    """Bind files once per operation. A missing sibling does not erase intact support."""
    _check(isinstance(bindings, dict) and bindings.keys() <= doc["payloads"].keys(),
           "Unexpected file binding")
    sources, losses = {}, {}
    # A sibling key can alias a selected file even outside this channel or
    # interval. Equal digests identify possible aliases, never prove one.
    digests = None if selected is None else {doc["payloads"][k]["sha256"] for k in selected}
    with ExitStack() as stack:
        for key, identity in doc["payloads"].items():
            if digests is not None and identity["sha256"] not in digests:
                continue
            if key not in bindings:
                losses[key] = "unbound_payload"
                continue
            raw = RawPCM(**identity["raw"]) if identity["raw"] else None
            try:
                source = stack.enter_context(open_audio(bindings[key], raw=raw))
                actual = _identity(source, identity["revision"])
            except (OSError, AudioError):
                losses[key] = "unavailable_payload"
                continue
            if encode(actual) != encode(identity):
                losses[key] = "payload_mismatch"
            else:
                sources[key] = source
        _bound_frames(doc, sources)
        yield sources, losses


def _recheck(doc, losses):
    for epoch in doc["epochs"]:
        for run in epoch["runs"]:
            if run.get("payload") in losses:
                yield {**run, "epoch": epoch["epoch"], "reason": losses[run["payload"]]}


def _report(doc, losses):
    rows = []
    for epoch in doc["epochs"]:
        for channel in doc["channels"]:
            covered, missing, reasons = [], [], []
            for run in epoch["runs"]:
                if run["channel"] != channel:
                    continue
                reason = run.get("reason") or losses.get(run["payload"])
                if reason:
                    missing.append(run["frames"])
                    reasons.append(reason)
                else:
                    covered.append(run["frames"])
            row = dict(channel=channel, epoch=epoch["epoch"], covered_frames=covered,
                       missing_frames=missing)
            if reasons:
                row["reason"] = reasons[0] if len(set(reasons)) == 1 else "multiple"
                row["losses"] = [dict(frames=f, reason=r) for f, r in zip(missing, reasons)]
            rows.append(row)
    return dict(descriptor=doc, binding=fingerprint(doc), coverage=rows,
                complete=not any(r["missing_frames"] for r in rows),
                unavailable=list(_recheck(doc, losses)))


def declared(descriptor):
    """Report only the owner's partition. This never establishes actual availability."""
    return _report(validate(descriptor), {})


def verify(descriptor, bindings):
    """Distinguish declared losses from changes discovered when opening the payloads."""
    doc = validate(descriptor)
    with _sources(doc, bindings) as (_, losses):
        return _report(doc, losses)


def _partition(epoch, channels, bounds, losses, context):
    """Walk the common refinement. Never coalesce across a map or epoch boundary."""
    _channels(channels)
    _check(isinstance(context, (tuple, list)) and len(context) == 2, "Supply context before and after")
    before, after = context
    _integer(before)
    _integer(after)
    lo, hi = _bounds(epoch["frames"] if bounds is None else bounds)
    _check(epoch["frames"][0] <= lo and hi <= epoch["frames"][1], "Outside epoch")
    runs = {ch: [r for r in epoch["runs"] if r["channel"] == ch] for ch in channels}
    _check(all(runs.values()), "Unknown recording channel")
    cursor = dict.fromkeys(channels, 0)
    while lo < hi:
        active = []
        for ch, spans in runs.items():
            while spans[cursor[ch]]["frames"][1] <= lo:
                cursor[ch] += 1
            active.append(spans[cursor[ch]])
        end = min(hi, *(r["frames"][1] for r in active))
        mapped, excluded = [], []
        for run in active:
            start, stop = run["frames"]
            reason = run.get("reason") or losses.get(run["payload"])
            if not reason and (lo - before < start or end + after > stop):
                reason = "insufficient_context"
            if reason:
                excluded.append(dict(channel=run["channel"], reason=reason))
            else:
                offset = run["stored_frames"][0] - start
                mapped.append(dict(channel=run["channel"], payload=run["payload"],
                                   payload_revision=run["payload_revision"], file_channel=run["file_channel"],
                                   stored_frames=[lo + offset, end + offset], source_minus_stored=-offset))
        yield dict(frames=[lo, end], epoch=epoch["epoch"], rate_hz=epoch["rate_hz"],
                   channels=list(channels), maps=mapped, excluded=excluded)
        lo = end


def _select(sources, item, before=0, after=0):
    low, high = item["stored_frames"]
    return sources[item["payload"]].select(low - before, high + after, [item["file_channel"]])


@contextmanager
def window(descriptor, bindings, epoch, channels, frames, *, context=(0, 0)):
    """Open one jointly supported window including its required input context."""
    doc = validate(descriptor)
    interval = _epoch(doc, epoch)
    selected = _selected_payloads(interval, channels, interval["frames"] if frames is None else frames)
    with _sources(doc, bindings, selected=selected) as (sources, losses):
        parts = list(_partition(interval, channels, frames, losses, context))
        _check(len(parts) == 1 and not parts[0]["excluded"], "Window or context crosses a coverage boundary")
        mapping = dict(parts[0], context=list(context), binding=fingerprint(doc))
        yield mapping, [_select(sources, item, *context) for item in mapping["maps"]]


def _comparison_options(epoch, piece, losses, options):
    """Translate native requests without letting the file reader cross a coverage boundary."""
    settings = options.copy()
    channels = piece["channels"]
    a, b = piece["maps"]
    files = (a["file_channel"], b["file_channel"])
    pairs = settings.get("pairs")
    if pairs is not None:
        _check(isinstance(pairs, (tuple, list)) and len(pairs) == 1
               and isinstance(pairs[0], (tuple, list)) and list(pairs[0]) == channels,
               "Specify the selected source pair in order")
        settings["pairs"] = [files]
    gain = settings.get("match_gain")
    if gain is not None:
        _check(isinstance(gain, (tuple, list)) and len(gain) == 4 and list(gain[:2]) == channels,
               "Specify the selected source pair and native gain interval")
        first, stop = _bounds(gain[2:])
        if first < piece["frames"][0] or stop > piece["frames"][1]:
            piece["excluded"].append(dict(channel=channels[0], reason="insufficient_gain_support"))
        shift = a["source_minus_stored"]
        settings["match_gain"] = (*files, first-shift, stop-shift)
    reference = settings.get("reference")
    if reference is not None:
        _check(isinstance(reference, (tuple, list)) and len(reference) == 2, "Supply both timing references")
        settings["reference"] = []
        piece["references"] = []
        for request, target in zip(reference, piece["maps"]):
            _check(isinstance(request, (tuple, list)) and len(request) == 3,
                   "Specify timing reference channel, start and stop")
            channel = _integer(request[0])
            first, stop = _bounds(request[1:])
            # compare() reads its pilot from the target file, relative to the
            # target origin. Verify both the pilot samples and that relationship.
            span = [min(first, piece["frames"][0]), max(stop, piece["frames"][1])]
            parts = list(_partition(epoch, [channel], span, losses, (0, 0)))
            source = parts[0]["maps"][0] if len(parts) == 1 and not parts[0]["excluded"] else None
            if not source or any(source[k] != target[k] for k in ("payload", "source_minus_stored")):
                piece["excluded"].append(dict(channel=channel, reason="unmapped_timing_reference"))
                continue
            shift = source["source_minus_stored"]
            piece["references"].append(dict(source, frames=[first, stop], stored_frames=[first-shift, stop-shift]))
            settings["reference"].append((source["file_channel"], first-shift, stop-shift))
    return settings


def _calculate(operation, selections, item, options):
    if operation == "compare":
        return compare(*selections, **options).summary()
    if operation == "analyze":
        return analyze(selections[0], **options).summary()
    result = detect_events(selections[0], **options).summary()
    offset = item["maps"][0]["source_minus_stored"]
    item["source_candidates"] = [
        dict(frames=[c["start_frame"] + offset, c["stop_frame"] + offset], category=c["category"])
        for c in result["findings"]["candidates"]
    ]
    return result


def examine(descriptor, bindings, operation, *, epoch, channels=None, frames=None,
            context=(0, 0), output=None, **options):
    """Run existing tools on separate native selections. Keep original results and source maps."""
    doc = validate(descriptor)
    selected = doc["channels"] if channels is None else channels
    _channels(selected)
    interval = _epoch(doc, epoch)
    _check(operation in ("events", "analyze", "compare", "prepare"), "Unknown coverage operation")
    _check(operation != "compare" or len(selected) == 2, "Compare exactly two source channels")
    _check((operation == "prepare") == (output is not None), "Only preparation requires a new output directory")
    _check(operation != "prepare" or not options, "Prepare only unmodified, native-rate solo views")
    groups = [selected] if operation == "compare" else [[ch] for ch in selected]
    results, omitted, renders = [], [], []
    with ExitStack() as stack:
        if operation == "prepare":
            dest = _destination(output)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=dest.parent)))
        with _sources(doc, bindings) as (sources, losses):
            report = dict(_report(doc, losses), operation=operation,
                          requested=dict(epoch=epoch, channels=list(selected),
                                         frames=interval["frames"] if frames is None else list(frames)),
                          pieces=results, withheld=omitted, presentation_credit=False)
            for group in groups:
                for piece in _partition(interval, group, frames, losses, context):
                    settings = options
                    if operation == "compare" and not piece["excluded"]:
                        settings = _comparison_options(interval, piece, losses, options)
                    if piece["excluded"]:
                        omitted.append(piece)
                        continue
                    views = [_select(sources, item) for item in piece["maps"]]
                    if operation == "prepare":
                        renders.append((views[0], stage / f"part-{len(renders) + 1}.wav"))
                    else:
                        piece["result"] = _calculate(operation, views, piece, settings)
                    results.append(piece)
            report.update(context=list(context), requested_support_complete=not omitted,
                          continuity="separate selections, independent state at every boundary")
            if renders:
                rendered = render_group(renders)
                for piece, result, (_, path) in zip(results, rendered, renders, strict=True):
                    result["output"]["path"] = str(dest / path.name)
                    piece["result"] = result
        if renders:
            index = stage / "coverage.json"
            index.write_bytes(encode(report))
            _publish(dest, [index, *(p for _, p in renders)])
    return report


def run(argv):
    parser = argparse.ArgumentParser(prog="audio-investigation coverage", allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    identity = commands.add_parser("payload", allow_abbrev=False)
    identity.add_argument("path")
    identity.add_argument("--revision", type=int, default=1)
    for action in ("verify", "analyze", "events", "compare", "prepare"):
        cmd = commands.add_parser(action, allow_abbrev=False)
        cmd.add_argument("descriptor")
        cmd.add_argument("--file", nargs=2, metavar=("ID", "PATH"), action="append", default=[])
        if action != "verify":
            cmd.add_argument("--epoch", required=True)
            cmd.add_argument("--channels", type=int, nargs="+")
            cmd.add_argument("--frames", type=int, nargs=2)
            cmd.add_argument("--context", type=int, nargs=2, default=[0, 0])
        if action == "prepare":
            cmd.add_argument("--output", required=True)
        if action == "compare":
            cmd.add_argument("--align", type=int, metavar="MAX_LAG_FRAMES")
    args = vars(parser.parse_args(argv))
    action = args.pop("action")
    if action == "payload":
        return payload(**args)
    doc = read_json(args.pop("descriptor"))
    paths = args.pop("file")
    _check(len(paths) == len(dict(paths)), "Duplicate file binding")
    if action == "verify":
        return verify(doc, dict(paths))
    lag = args.pop("align", None)
    if lag is not None:
        args.update(timing="align", max_lag_frames=lag)
    return examine(doc, dict(paths), action, **args)
