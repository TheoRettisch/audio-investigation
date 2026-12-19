"""Associate complete native event scans by elapsed time, independently of rank."""

from collections import Counter
from contextlib import closing, contextmanager
from fractions import Fraction
import heapq
import json
import math
from pathlib import Path
import sqlite3
import tempfile

from ._comparison_grid import milliseconds_setting, native_intervals, on_side
from ._events import scan_events
from ._formats import AudioError
from ._results import integer_setting, strict_json


_OUTCOMES = ("matched", "ambiguous", "unmatched", "unsupported", "truncated", "out_of_overlap")


def event_settings(requested, tolerance, limit):
    if not isinstance(requested, bool):
        raise AudioError("invalid_analysis", "events must be a boolean")
    if not requested:
        if tolerance is not None or limit is not None:
            raise AudioError("invalid_analysis", "event_tolerance_ms and limit require events=True")
        return {"events": False}
    return {
        "events": True, "limit": 10 if limit is None else integer_setting(limit, "limit"),
        "event_tolerance_ms": 1.0 if tolerance is None else milliseconds_setting(
            tolerance, "event_tolerance_ms", allow_zero=True,
        ),
    }


@contextmanager
def _index():
    # Keep the database and any journal together, away from the inputs and
    # listening state. No sort or join needs to materialize a list of hits.
    try:
        with tempfile.TemporaryDirectory(prefix="audio-events-", dir="/tmp") as directory:
            with closing(sqlite3.connect(Path(directory) / "index.sqlite3")) as db:
                db.execute("PRAGMA cache_size = -2048")
                db.execute("""
                    CREATE TABLE hits (
                        side TEXT, channel INTEGER, category TEXT, anchor INTEGER, key TEXT,
                        first INTEGER, stop INTEGER, clipped INTEGER, record TEXT,
                        PRIMARY KEY (side, channel, category, anchor, key)
                    ) WITHOUT ROWID
                """)
                yield db
    except (OSError, sqlite3.Error) as exc:
        raise AudioError("io_error", f"Cannot use temporary event index: {exc}") from exc


class _Records:
    def __init__(self, db, side):
        self.db = db
        self.side = side

    def record(self, hit):
        evidence = hit["evidence"]
        clipped = not evidence.get("start_observed", True) or not evidence.get("end_observed", True)
        self.db.execute("INSERT INTO hits VALUES (?,?,?,?,?,?,?,?,?)", (
            self.side, hit["source_index"], hit["category"], hit["anchor_frame"], hit["key"],
            hit["start_frame"], hit["stop_frame"], clipped, strict_json(hit),
        ))


class _Track:
    """One mapped channel on the original scan, with a possibly shifted origin."""

    def __init__(self, db, side, view, channel, scan, interval):
        self.db = db
        self.side = side
        self.channel = channel
        self.rate = view.metadata.rate_hz
        self.support = scan["support"]
        self.settings = scan["settings"]
        delay = interval.delay if side == "b" else 0
        self.origin = view.start_frame + delay * self.rate
        # Frequencies of native anchors per elapsed A second. The B
        # intercept above is always in the original nominal B clock.
        self.corrected = interval.corrected
        if side == "b":
            self.rate *= interval.ratio
        self.first = self.origin + interval.start * self.rate
        self.stop = self.origin + interval.stop * self.rate

    def elapsed(self, anchor):
        return (Fraction(anchor) - self.origin) / self.rate

    def records(self):
        for clipped, record in self.db.execute(
            "SELECT clipped, record FROM hits WHERE side=? AND channel=?", (self.side, self.channel),
        ):
            yield clipped, json.loads(record)

    def anchor_ranges(self, category, time, tolerance):
        """Tolerated anchors with scan context and room for a complete event."""
        center = self.origin + time * self.rate
        radius = tolerance * self.rate
        low = math.ceil(max(self.first, center - radius))
        high = math.floor(center + radius)
        end = math.floor(self.stop)

        def placements(first, stop, extent, step=1, *, refine=False):
            # Scan support bounds possible starts, not the event's far edge.
            last = min(stop - 1, end - extent)
            last -= (last - first) % step
            if refine:
                # Each eligible interior cell admits every onset back to
                # one frame past the previous cell start. These ranges touch.
                first -= step - 1
                step = 1
            start = max(first, low)
            start += (first - start) % step
            anchors = range(start, min(last, high) + 1, step)
            if anchors:
                yield anchors

        support = self.support
        if category == "repeat":
            # The preceding witness only needs to fit in the original scan.
            for region in support["repeats"]["lengths"]:
                if region["status"] == "searched":
                    yield from placements(region["start_frame"], region["stop_frame"],
                                          region["length_frames"])
            return
        if self.channel not in support["audio_source_indices"]:
            return
        w = self.settings["cell_frames"]
        if category in ("impulse", "step"):
            for first, stop in support["changes"]["anchor_ranges"]:
                if category == "impulse":
                    stop = min(stop, support["stop_frame"] - 1)  # Observe the return.
                yield from placements(first, stop, 1)
        elif category in ("gap", "zero_run"):
            region = support["zero_runs"]
            if region["status"] == "searched":
                margin = 2 * w if category == "gap" else 1
                yield from placements(region["start_frame"] + margin, region["stop_frame"] - margin,
                                      self.settings["min_gap_frames"])
        elif category in ("attenuation", "burst"):
            region = support["attenuation_and_burst"]
            if region["status"] == "searched":
                yield from placements(region["start_frame"], region["stop_frame"], 2 * w, w,
                                      refine=category == "attenuation")
        elif category == "ringing":
            region = support["ringing"]
            if region["status"] == "searched":
                ringing = self.settings["ringing"]
                extent = 10 * ringing["hop_frames"] + ringing["window_frames"]
                yield from placements(region["start_frame"], region["stop_frame"], extent, w)

    def candidates(self, category, time, tolerance):
        """Return None for no eligible anchor, otherwise up to two witnesses."""
        ranges = list(self.anchor_ranges(category, time, tolerance))
        if not ranges:
            return None
        # One indexed pass counts each hit once even where repeat lengths
        # overlap. Check disjoint ranges and cell alignment before limiting.
        low = min(r.start for r in ranges)
        high = max(r[-1] for r in ranges)
        rows = self.db.execute("""
            SELECT anchor, key, record FROM hits
            WHERE side=? AND channel=? AND category=? AND anchor BETWEEN ? AND ?
                AND first>=? AND stop<=? AND clipped=0
            ORDER BY anchor, key
        """, (self.side, self.channel, category, low, high,
              math.ceil(self.first), math.floor(self.stop)))
        witnesses = []
        for row in rows:
            if any(row[0] in r for r in ranges):
                witnesses.append(row)
                if len(witnesses) == 2:
                    break
        return witnesses


def _classify(track, other, hit, clipped, time, tolerance):
    first, stop = hit["start_frame"], hit["stop_frame"]
    if stop <= track.first or first >= track.stop:
        return "out_of_overlap", {}
    if clipped or first < track.first or stop > track.stop:
        return "truncated", {}

    category = hit["category"]
    peers = other.candidates(category, time, tolerance)
    if peers is None:
        return "unsupported", {"reason": "no_eligible_partner_anchor"}
    if not peers:
        return "unmatched", {}
    if len(peers) == 1:
        anchor, _, record = peers[0]
        peer_time = other.elapsed(anchor)
        reverse = track.candidates(category, peer_time, tolerance)
        if reverse and len(reverse) == 1 and reverse[0][1] == hit["key"]:
            if track.side == "b":
                return "matched", {}  # The A endpoint supplies the shared example.
            difference = peer_time - time
            displacement = {}
            if track.corrected:
                prediction = other.origin + time * other.rate
                displacement = {
                    "predicted_b_frame_ratio": prediction.as_integer_ratio(),
                    "observed_b_frame": anchor,
                    "difference_a_frames_ratio": (difference * track.rate).as_integer_ratio(),
                    "difference_b_frames_ratio": (difference * other.rate).as_integer_ratio(),
                }
            return "matched", {
                **displacement, "b": json.loads(record), "difference_seconds": float(difference),
                "difference_seconds_ratio": difference.as_integer_ratio(),
            }
    return "ambiguous", {"partner_key_examples": [key for _, key, _ in peers]}


def _pair(tracks, tolerance, limit):
    counts = {side: Counter(dict.fromkeys(_OUTCOMES, 0)) for side in tracks}
    categories = {}

    def examples():
        for side, peer in (("a", "b"), ("b", "a")):
            track = tracks[side]
            for clipped, hit in track.records():
                time = track.elapsed(hit["anchor_frame"])
                status, extra = _classify(track, tracks[peer], hit, clipped, time, tolerance)
                counts[side][status] += 1
                category = hit["category"]
                if category not in categories:
                    categories[category] = {"a": Counter(), "b": Counter()}
                categories[category][side][status] += 1
                if side == "b" and status == "matched":
                    continue
                yield (time, side, hit["key"]), {
                    "status": status, "category": category, side: hit, **extra,
                }

    shown = [item for _, item in heapq.nsmallest(limit, examples(), key=lambda row: row[0])]
    total = counts["a"].total() + counts["b"].total() - counts["a"]["matched"]
    return {
        "source_indices": [tracks["a"].channel, tracks["b"].channel],
        "counts": counts, "by_category": categories,
        "total": total, "omitted": total - len(shown), "examples": shown,
    }


def compare_events(a, b, views, settings):
    if not settings["events"]:
        return {"status": "not_requested"}
    limit = settings["limit"]
    tolerance = Fraction(str(settings["event_tolerance_ms"])) / 1000
    sources = {"a": a, "b": b}
    scans, bases = {}, {}
    with _index() as db:
        for side, view in sources.items():
            try:
                with on_side(side.upper()):
                    scans[side] = scan_events(view, limit=limit, records=_Records(db, side)).summary()
            except sqlite3.Error as exc:
                raise AudioError("io_error", f"{side.upper()}: cannot write event index: {exc}") from exc
        db.commit()
        for name, interval in native_intervals(views):
            pairs = []
            for mapping in settings["pairs"]:
                tracks = {
                    side: _Track(db, side, sources[side], channel, scans[side], interval)
                    for side, channel in zip(("a", "b"), mapping["source_indices"])
                }
                pairs.append(_pair(tracks, tolerance, limit))
            bases[name] = {**interval.summary(), "pairs": pairs}
    return {
        "status": "completed", "scans": scans, "bases": bases,
        "tolerance_seconds_ratio": tolerance.as_integer_ratio(),
        "association": "Same category, mutual singletons within inclusive anchor tolerance. "
                       "Require complete events in paired coverage and context in the original scans. "
                       "Unsupported means no eligible anchor, unmatched means no eligible detection. "
                       "Positive difference means B later after the stated shift.",
        "display": "Chronological examples per pair. Count a match once in total and once on "
                   "each side in counts. Keep up to two partner keys for competing associations.",
        "limitations": [
            "A match is a conditional coincidence. Tolerance describes neither detector "
            "precision nor timing uncertainty. Check scan context and edge flags.",
            "Unmatched detections cannot establish absence, loss, fault or cause.",
        ],
    }
