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
        self.width = scan["settings"]["cell_frames"]
        self.min_gap = scan["settings"]["min_gap_frames"]
        delay = interval.delay if side == "b" else 0
        self.origin = view.start_frame + delay * self.rate
        self.first = self.origin + interval.start * self.rate
        self.stop = self.origin + interval.stop * self.rate

    def elapsed(self, anchor):
        return (Fraction(anchor) - self.origin) / self.rate

    def records(self):
        for clipped, record in self.db.execute(
            "SELECT clipped, record FROM hits WHERE side=? AND channel=?", (self.side, self.channel),
        ):
            yield clipped, json.loads(record)

    def search_range(self, time, tolerance):
        # Both tolerance endpoints are inclusive. Clamp before binding to
        # SQLite even for tolerances much longer than either recording.
        center = self.origin + time * self.rate
        radius = tolerance * self.rate
        return (math.ceil(max(self.first, center - radius)),
                min(math.floor(self.stop) - 1, math.floor(center + radius)))

    def candidates(self, category, low, high):
        # Two witnesses prove non-uniqueness. Order is independent of score.
        return self.db.execute("""
            SELECT anchor, key, record FROM hits
            WHERE side=? AND channel=? AND category=? AND anchor BETWEEN ? AND ?
                AND first>=? AND stop<=? AND clipped=0
            ORDER BY anchor, key LIMIT 2
        """, (self.side, self.channel, category, low, high,
              math.ceil(self.first), math.floor(self.stop))).fetchall()

    def searched(self, hit, low, high):
        """Could this method have reported an anchor in the tolerated range?"""
        category = hit["category"]
        if low > high:
            return False
        if category in ("impulse", "step"):
            # An impulse also needs an observed return after its anchor.
            if category == "impulse":
                high = min(high, self.support["stop_frame"] - 2)
            return any(max(low, a) <= min(high, b - 1)
                       for a, b in self.support["changes"]["anchor_ranges"])
        if category == "repeat":
            size = hit["evidence"]["length_frames"]
            ranges = self.support["repeats"]["lengths"]
            region = next(r for r in ranges if r["length_frames"] == size)
        elif category in ("gap", "zero_run"):
            region = self.support["zero_runs"]
        elif category == "ringing":
            region = self.support["ringing"]
        else:
            region = self.support["attenuation_and_burst"]
        if region["status"] != "searched":
            return False
        first, stop = region["start_frame"], region["stop_frame"]
        if category in ("gap", "zero_run"):
            # Both edges must be observed in the scan. The run itself must
            # fit in paired coverage, even if its flanks extend beyond it.
            margin = 2 * self.width if category == "gap" else 1
            first += margin
            stop = min(stop - margin, math.floor(self.stop) - self.min_gap + 1)
        if category in ("attenuation", "burst", "ringing"):
            # Attenuation can refine an onset into the preceding cell.
            if category == "attenuation":
                high += self.width - 1
            low += (first - low) % self.width
        return max(low, first) <= min(high, stop - 1)


def _classify(track, other, hit, clipped, time, tolerance):
    first, stop = hit["start_frame"], hit["stop_frame"]
    if stop <= track.first or first >= track.stop:
        return "out_of_overlap", {}
    if clipped or first < track.first or stop > track.stop:
        return "truncated", {}

    low, high = other.search_range(time, tolerance)
    category = hit["category"]
    peers = other.candidates(category, low, high)
    if not peers:
        if not other.searched(hit, low, high):
            return "unsupported", {"reason": "no_eligible_partner_anchor"}
        return "unmatched", {}
    if len(peers) == 1:
        anchor, _, record = peers[0]
        peer_time = other.elapsed(anchor)
        reverse = track.candidates(category, *track.search_range(peer_time, tolerance))
        if len(reverse) == 1:
            if track.side == "b":
                return "matched", {}  # The A endpoint supplies the shared example.
            difference = peer_time - time
            return "matched", {
                "b": json.loads(record), "difference_seconds": float(difference),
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
                       "Positive difference means B later after the stated shift.",
        "display": "Chronological examples per pair. Count a match once in total and once on "
                   "each side in counts. Keep up to two partner keys for competing associations.",
        "limitations": [
            "A match is a conditional coincidence. Tolerance describes neither detector "
            "precision nor timing uncertainty. Check scan context and edge flags.",
            "Unmatched detections cannot establish absence, loss, fault or cause.",
        ],
    }
