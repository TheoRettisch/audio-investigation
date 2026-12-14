"""Source-bound event search over a checked selection."""

from collections import Counter
import hashlib
import heapq
import json
import math
from numbers import Real
from pathlib import Path

import numpy as np

from ._details import LocalOutput
from ._formats import AudioError
from ._input import AudioSource
from ._levels import _missing
from ._results import integer_setting, investigation_result, memory_guard
from ._selection import Selection
from ._sequences import Repeats, comparison_basis, departures
from ._transients import Transients, chunks, milliseconds


_REVISION = 2
_TRANSIENT_DB = 18
_DROP_DB = 20
_REPEAT_FRAMES = (64, 128, 256)
_ORDER = {"counter": 0, "gap": 1, "repeat": 2, "impulse": 3, "step": 3,
          "attenuation": 4, "ringing": 5, "burst": 6, "zero_run": 7}


def _margin(value, name):
    if isinstance(value, Real) and not isinstance(value, bool):
        try:
            if math.isfinite(value) and float(value) > 0:
                return float(value)
        except OverflowError:
            pass
    raise AudioError("invalid_analysis", f"{name} must be a finite positive dB margin")


def _range(first, end):
    if first >= end:
        return {"status": "insufficient_frames"}
    return {"status": "searched", "start_frame": first, "stop_frame": end}


class Scan:
    def __init__(
        self, view, *, transient_db=_TRANSIENT_DB, drop_db=_DROP_DB, min_gap_frames=None,
        repeat_frames=_REPEAT_FRAMES, counter_channel=None,
    ):
        if not isinstance(view, Selection):
            raise AudioError("invalid_selection", "Supply a selection from source.select()")
        view._source._check_open()
        self.view = view
        if not isinstance(repeat_frames, (tuple, list)) or not repeat_frames:
            raise AudioError("invalid_analysis", "Supply one or more repeat lengths")
        lengths = [integer_setting(d, "repeat_frames") for d in repeat_frames]
        if len(set(lengths)) != len(lengths):
            raise AudioError("invalid_analysis", "Supply distinct repeat lengths")
        if counter_channel is not None:
            counter_channel = integer_setting(counter_channel, "counter_channel", 0)
            if counter_channel not in view.channels or not view.metadata.encoding.startswith("s"):
                raise AudioError("invalid_analysis", "Declare a selected signed PCM counter channel")
        self.counter = counter_channel
        self.repeats = {index: Repeats(view, lengths) for index in view.channels}
        transient_db = _margin(transient_db, "transient_db")
        drop_db = _margin(drop_db, "drop_db")
        gap = (milliseconds(view.metadata.rate_hz, 1) if min_gap_frames is None
               else integer_setting(min_gap_frames, "min_gap_frames"))
        self.audio = {i: Transients(view, transient_db, gap, drop_db) for i in view.channels}
        detector = next(iter(self.audio.values()))
        self.width = detector.width
        self.settings = self._settings(detector, lengths)
        self.support = self._support(detector, lengths)

    def _settings(self, detector, lengths):
        w = self.width
        counter_channel = self.counter
        return {
            "cell_frames": w, "transient_db": detector.transient_db,
            "repeat_frames": lengths,
            **(_missing("counter_channel", "not_requested") if counter_channel is None
               else {"counter_channel": counter_channel, "counter_rule": "signed PCM +1, no reset or wrap"}),
            "floor_fs": detector.floor, "flank_frames": detector.flank,
            "jump_reference": "Larger median absolute difference of available flanks, "
                              "one cell guard around the anchor cell, floored before applying margin",
            "return_within_frames": w,
            "shape": "Quarter-jump tolerance for preceding stability, return or median step "
                     "deviation. Excursion stays within half a jump of entry until return.",
            "grouping": "Same channel only. Combine entry and prompt return, group successive "
                        "lag matches and retain a burst at the same cell onset with a ringing tail.",
            "min_gap_frames": detector.min_gap, "drop_db": detector.drop_db,
            "activity": "Both adjacent cells and median of up to 20 cells at or above floor",
            "attenuation": "Cross the preceding median minus drop_db, then require 2 to 20 "
                           "complete nonzero RMS cells below the quieter 20-cell median by "
                           "drop_db. Refine with adjacent samples below threshold.",
            "attack": "Two cells clearing transient_db over floored preceding 20-cell median",
            "burst": "2 to 20 elevated cells, median clears transient_db over both flanks",
            "ringing": {
                "window": "periodic Hann", "window_frames": detector.grid.length,
                "hop_frames": w, "bin_spacing_hz": float(detector.grid.spacing),
                "frequency_tolerance_hz": float(detector.grid.half_width),
                "minimum_line_contrast_db": detector.lines.settings()["minimum_contrast_db"],
                "rule": "Consistent dominant prominent line, at least 7 of 10 hops falling "
                        "and at least 6 dB decay in 10 hops",
            },
            "priority": {
                "classes": _ORDER,
                "sort": "Ascending demotion and class, descending strength, then earlier "
                        "start, lower source index and key",
                "demotion": "1 for limited context, 2 for ambiguous repeats or unflanked zeros",
                "strength": "Absolute departure from expected word for counters, frames above "
                            "minimum for zeros, verified frames for repeats, otherwise dB above criterion",
            },
        }

    def _support(self, detector, lengths):
        view = self.view
        w = self.width
        a, b = view.start_frame, view.stop_frame
        # A central region of a short crop can have neither guarded reference.
        left_start = a + (1 + math.ceil(2 / w)) * w
        right_stop = a + ((b - a - 2) // w - 1) * w
        anchors = [
            [lo, hi] for lo, hi in (
                [(a + 1, b)] if left_start <= right_stop
                else [(a + 1, right_stop), (left_start, b)]
            ) if lo < hi and detector.flank >= 2
        ]
        support = {
            "source_indices": list(view.channels), "start_frame": a, "stop_frame": b,
            "audio_source_indices": [i for i in view.channels if i != self.counter],
            "counter": ({"status": "not_requested"} if self.counter is None else
                        {"source_index": self.counter, **_range(a + 1, b)}),
            "repeats": {
                "comparison": comparison_basis(view.metadata),
                "rule": "Every possible start of the second block. Group successive matches "
                        "and suppress constant blocks.",
                "lengths": [{"length_frames": d, **_range(a + d, b - d + 1)} for d in lengths],
            },
            "zero_runs": {**_range(a, b - detector.min_gap + 1), "rule": "possible starts of exact runs"},
            "attenuation_and_burst": {
                **_range(a + 20 * w, a + ((b - a) // w - 21) * w),
                "rule": "Cell starts with 20 complete flanking cells each side of the run",
                "unused_tail_frames": (b - a) % w,
            },
            "ringing": {
                **_range(a + 20 * w, b - 10 * w - detector.grid.length + 1),
                "rule": "Cell starts with 20 preceding cells and 11 complete attack windows",
            },
            "changes": {
                "status": "searched" if anchors else "insufficient_frames",
                "anchor_ranges": anchors,
                "rule": "Join at f uses f-1 and f. Require at least two samples on one "
                        "guarded flank. Shortened and missing flanks are flagged.",
                "full_context": _range(a + (1 + math.ceil(detector.flank / w)) * w,
                                       a + ((b - a - detector.flank) // w - 1) * w),
            },
        }
        if not support["audio_source_indices"]:
            for method in ("changes", "zero_runs", "attenuation_and_burst", "ringing"):
                support[method] = {"status": "counter_only"}
        return support

    def events(self):
        for origin, first, end, block in chunks(self.view, self.width):
            for index, native in zip(self.view.channels, block.T):
                for hit in self.repeats[index].update(native[first:end], origin + first):
                    yield {"source_index": index, **hit}
                if index == self.counter:
                    lo = max(0, first - 1)
                    for hit in departures(native[lo:end], origin + lo):
                        yield {"source_index": index, **hit}
                    continue
                x = self.view._linear(native)
                detector = self.audio[index]
                for search in (detector.changes, detector.zeros, detector.envelope):
                    for hit in search(origin, first, end, x):
                        yield {"source_index": index, **hit}
        self.support["repeats"]["suppressed_constant_runs"] = [
            {"source_index": index, "count": search.constant_runs}
            for index, search in self.repeats.items()
        ]


def _scan_id(view, settings):
    # Paths are locators. Bind the bytes, their interpretation, selection and
    # detector settings independently of destination and review budget.
    source = view.summary()
    del source["source"]["path"]
    binding = ["events", _REVISION, source, {k: v for k, v in settings.items() if k != "limit"}]
    return hashlib.sha256(json.dumps(binding, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _event_key(hit):
    return f"{hit['source_index']}/{hit['category']}/{hit['start_frame']}/{hit['stop_frame']}"


def candidate_binding(summary, candidate):
    """Package one shortlist or detail record for checking against an open source."""
    try:
        return {
            "input": summary["input"], "method": summary["method"], "settings": summary["settings"],
            "scan_id": summary["findings"]["scan_id"], "candidate": candidate,
        }
    except (KeyError, TypeError) as exc:
        raise AudioError("invalid_selection", "Supply the parent event scan summary") from exc


def _checked_event(source, binding):
    try:
        parent = binding["input"]
        bounds = parent["selection"]
        view = source.select(bounds["start_frame"], bounds["stop_frame"], bounds["channels"])
        actual = view.summary()
        # Run.source anchors relative paths, without resolving symlinks or '..'.
        path = parent["source"]["path"]
        if Path(path).absolute() != Path(source.metadata.path).absolute():
            raise AudioError("invalid_selection", "Candidate recording path differs from the scan")
        actual["source"]["path"] = path
        if json.dumps(actual, sort_keys=True) != json.dumps(parent, sort_keys=True):
            raise AudioError("invalid_selection", "Recording, interpretation or scan selection changed")

        method = binding["method"]
        if (method["name"] != "events" or type(method["revision"]) is not int
                or method["revision"] != _REVISION):
            raise AudioError("invalid_selection", "Unsupported candidate scan method or revision")
        identifier = _scan_id(view, binding["settings"])
        hit = binding["candidate"]
        if identifier != binding["scan_id"] or identifier != hit["scan_id"]:
            raise AudioError("invalid_selection", "Candidate does not match the event scan")
        index, start, stop = hit["source_index"], hit["start_frame"], hit["stop_frame"]
        if type(index) is not int or index not in view.channels:
            raise AudioError("invalid_selection", "Candidate channel was not scanned")
        if (type(start) is not int or type(stop) is not int
                or not view.start_frame <= start < stop <= view.stop_frame):
            raise AudioError("invalid_selection", "Candidate interval must lie within the scan")
        if (hit["category"] not in _ORDER or hit["key"] != _event_key(hit)
                or hit["channel_role"] != source.metadata.channel_roles[index]
                or type(hit["anchor_frame"]) is not int or not start <= hit["anchor_frame"] < stop):
            raise AudioError("invalid_selection", "Inconsistent candidate key, channel or anchor")
        return view, hit
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise AudioError("invalid_selection", "Supply a complete event scan and candidate binding") from exc


def candidate_selection(source, binding, *, before_frames=0, after_frames=0):
    """Return a renderable solo and its separate event and source-frame context."""
    if not isinstance(source, AudioSource):
        raise AudioError("invalid_selection", "Supply a recording from open_audio()")
    source._check_open()
    before = integer_setting(before_frames, "before_frames", 0)
    after = integer_setting(after_frames, "after_frames", 0)
    view, hit = _checked_event(source, binding)
    start, stop = hit["start_frame"], hit["stop_frame"]
    solo = source.select(max(view.start_frame, start - before), min(view.stop_frame, stop + after),
                         [hit["source_index"]])

    def margin(requested, actual):
        return {"requested": requested, "actual": actual, "missing": requested - actual}

    return solo, {
        "scan_id": hit["scan_id"], "key": hit["key"], "source_index": hit["source_index"],
        "event_frames": [start, stop],
        "before_frames": margin(before, start - solo.start_frame),
        "after_frames": margin(after, solo.stop_frame - stop),
    }


def _order(hit):
    return (hit["demotion"], hit["class_order"], -hit["strength"],
            hit["start_frame"], hit["source_index"], hit["key"])


def _rank(scan, limit, details):
    info = scan.view.metadata
    identifier = _scan_id(scan.view, scan.settings)
    totals = Counter(dict.fromkeys(_ORDER, 0))
    channels = {index: Counter() for index in scan.view.channels}

    def scored():
        for hit in scan.events():
            index = hit["source_index"]
            category = hit["category"]
            totals[category] += 1
            channels[index][category] += 1
            ambiguous = category == "zero_run" or hit["evidence"].get("ambiguity")
            hit.update(
                scan_id=identifier,
                key=_event_key(hit),
                channel_role=info.channel_roles[index],
                anchor_seconds=hit["anchor_frame"] / info.rate_hz,
                demotion=2 if ambiguous else int(bool(hit["edge_flags"])),
                class_order=_ORDER[category],
            )
            if details is not None:
                details.record(hit)
            yield hit

    candidates = heapq.nsmallest(limit, scored(), key=_order)
    total = totals.total()
    return {
        "scan_id": identifier, "total": total, "omitted": total - len(candidates),
        "by_category": totals,
        "by_channel": [{"source_index": i, "total": counts.total(), "by_category": counts}
                       for i, counts in channels.items()],
        "candidates": candidates,
    }


@memory_guard("event detection")
def detect_events(
    selection, *, limit=10, transient_db=_TRANSIENT_DB, drop_db=_DROP_DB, min_gap_frames=None,
    repeat_frames=_REPEAT_FRAMES, counter_channel=None, details=None,
):
    """Rank local candidates on an open selection and optionally stream every finding."""
    limit = integer_setting(limit, "limit")
    if details is not None and not isinstance(details, LocalOutput):
        raise AudioError("invalid_analysis", "Supply an open local_output for event details")
    return scan_events(
        selection, limit=limit, records=details, output=details, transient_db=transient_db,
        drop_db=drop_db, min_gap_frames=min_gap_frames, repeat_frames=repeat_frames,
        counter_channel=counter_channel,
    )


def scan_events(selection, *, limit, records, output=None, **options):
    """Send every scored candidate to records before reducing the review list."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            scan = Scan(selection, **options)
            findings = _rank(scan, limit, records)
    except ArithmeticError as exc:
        raise AudioError("analysis_failed", f"Cannot represent event measurements: {exc}") from exc
    return investigation_result(
        selection, method="events", revision=_REVISION,
        settings={**scan.settings, "limit": limit}, support=scan.support, findings=findings,
        units={
            "frames": "absolute half-open source intervals, including support and flanks",
            "fs": "linear digital full scale", "db": "20 log10 amplitude ratio",
            "hz": "cycles per source second", "word": "signed native integer",
        },
        limitations=[
            "Review priority cannot establish fault, cause or audibility. Intentional attacks, "
            "edits, fades, resonance and periodic content can give similar results.",
            "Local activity raises thresholds. Weak, masked and edge events can be missed. "
            "A join alone gives no duration for a sound.",
            "Only specified adjacent lengths are checked. Equal samples do not prove duplication. "
            "Missing values depend on a correct counter assumption and imply no loss on other channels.",
        ],
        output=output,
    )
