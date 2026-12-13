"""Numerical limits for the 13 December 2026 artifact trial. No access to audio."""

from collections import Counter, defaultdict
from fractions import Fraction
import math
from statistics import mean

from .inventory import CAPTURES, CONDITIONS, source_digest
from .measure import MEMBERS
from .score import STAGES


MARKS = dict(impulse=4, step=2, gap=2, zero_run=1, attenuation=2, burst=2, ringing=2, repeat=5)
MAX_ERROR_MS = dict(attenuation=2, burst=5, ringing=5)


def _positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def _costs(name, report, missing, failed):
    review = report.get("review") or {}
    marked = report["scans"]["marked"]
    keys = marked["top_ten_keys"]
    items = review.get("items", [])
    seconds = review.get("active_seconds")
    if (review.get("reviewer") != "model" or not keys or len(keys) != min(10, marked["total"])
            or [i["key"] for i in items] != keys
            or not _positive(seconds) or not all(_positive(i.get("active_seconds")) for i in items)
            or math.fsum(i["active_seconds"] for i in items) != seconds):
        missing.append(f"{name} complete timed review")
    elif seconds > 90:
        failed.append(f"{name} review seconds")

    elapsed = []
    for member in MEMBERS:
        scan = report["scans"][member]
        for field, limit in (("elapsed_seconds", 30), ("peak_rss_kib", 131072)):
            value = scan.get(field)
            if not _positive(value):
                missing.append(f"{name} {member} {field}")
            elif value > limit:
                failed.append(f"{name} {member} {field}")
        if _positive(scan.get("elapsed_seconds")):
            elapsed.append(scan["elapsed_seconds"])
    return math.fsum(elapsed) if len(elapsed) == len(MEMBERS) else None


def _marks(before, after, ranking, missing, failed):
    recording = before["recording"]
    eligible = Counter()
    original, proposed = set(), set()
    recovered = set()
    for old, new in zip(before["marks"], after["marks"], strict=True):
        mark = old["mark"]
        family = mark["family"]
        if mark != new["mark"]:
            raise ValueError("Different injection keys")
        if not old["exclusion"]:
            eligible[family] += 1
        if family == "repeat":
            length = mark["stop"] - mark["start"]
            if not old["exclusion"]:
                original.add(length)
            if not new["exclusion"]:
                proposed.add(length)
            if length in (32, 512) and new["full"] and new["full"]["key"]:
                recovered.add(length)
        if ranking and old["full"] != new["full"]:
            failed.append(f"{recording} {family} changed full assignment")
        elif old["full"] and old["full"]["key"] and not (new["full"] and new["full"]["key"]):
            failed.append(f"{recording} {family} lost full match")
        for stage in STAGES:
            match = new[stage]
            if match and match["key"]:
                limit = MAX_ERROR_MS.get(family, 0) * after["rate_hz"] // 1000
                if max(map(abs, match["errors_frames"].values())) > limit:
                    failed.append(f"{recording} {family} {stage} localization")
    if (Counter(r["mark"]["family"] for r in before["marks"]) != MARKS
            or eligible.total() < 16 or eligible.keys() != MARKS.keys()
            or original != {64, 128, 256}
            or proposed != (original if ranking else {32, 64, 128, 256, 512})):
        missing.append(f"{recording} mark coverage")
    return recovered


def _session_changes(pairs, family=None, stage="top_ten"):
    """Percentage points. Keep exact fractions through the two means."""
    def percent(report):
        group = report["by_family"][family] if family else report["overall"]
        return Fraction(100 * group[stage]["matched"], group["marks"])

    sessions = defaultdict(list)
    for before, after in pairs:
        sessions[before["session"]].append(percent(after) - percent(before))
    return [mean(values) for values in sessions.values()]


def _family_limits(pairs, family, missing, failed):
    if mean(_session_changes(pairs, family)) < -5:
        failed.append(f"{family} top-ten recall")

    rates, duplicates = defaultdict(list), defaultdict(list)
    for group in zip(*pairs):
        minutes = [Fraction(r["candidates"][family]["clean_channel_frames"], 60 * r["rate_hz"])
                   for r in group]
        sessions = {r["session"] for r, value in zip(group, minutes) if value > 0}
        exposure = sum(minutes)
        if len(sessions) < 2 or exposure < 1:
            missing.append(f"{family} clean exposure")
            return
        for stage in STAGES:
            alarms = sum(r["candidates"][family][stage]["false_alarms"] for r in group)
            rates[stage].append(alarms / exposure)
            duplicates[stage].append(sum(r["by_family"][family][stage]["duplicates"] for r in group))
    for stage in STAGES:
        if rates[stage][1] > rates[stage][0]:
            failed.append(f"{family} {stage} alarm rate")
        if duplicates[stage][1] > duplicates[stage][0]:
            failed.append(f"{family} {stage} duplicates")


def check_limits(policy, roster, reports):
    """Check verified, review-joined scores by recording and policy against the fixed roster.

    The caller verifies the split, copies, scan detail and packet bindings first.
    A numerical pass alone cannot establish those prerequisites.
    """
    if policy not in ("family_first", "repeat-both"):
        raise ValueError("Expected one frozen proposal")
    ranking = policy == "family_first"
    missing, failed = [], []
    if len({r["session"] for r in roster}) < 4:
        missing.append("independent sessions")
    if set(CAPTURES) - {r["capture"] for r in roster}:
        missing.append("capture paths")
    missing.extend(sorted(CONDITIONS - {c for r in roster for c in r["conditions"]}))
    if len({r["recording"] for r in roster}) != len(roster):
        raise ValueError("Expected one selection per original")
    if len({source_digest(r) for r in roster}) != len(roster):
        raise ValueError("Expected one selection per source digest")

    pairs, mixed = [], set()
    recovered = defaultdict(set)
    for row in roster:
        name, session = row["recording"], row["session"]
        scores = reports.get(name, {})
        if (row["split"] != "holdout" or row["capture"] not in CAPTURES
                or row["authorized"] is not True or row.get("unseen") is not True
                or "class_order" not in scores or policy not in scores):
            missing.append(f"{name} authorized unseen pair")
            continue
        before, after = scores["class_order"], scores[policy]
        if (before["manifest_sha256"] != after["manifest_sha256"]
                or any(r["split"] != "holdout" or r["session"] != session or r["recording"] != name
                       for r in (before, after))):
            raise ValueError("Scores do not belong to the same reserved recording")
        for member in MEMBERS:
            same_scan = before["scans"][member]["scan_id"] == after["scans"][member]["scan_id"]
            if same_scan != ranking:
                failed.append(f"{name} {member} unexpected scan identity")
        if (before["scans"]["marked"]["total"] > 10
                and sum(c["full"]["marked"]["total"] > 0 for c in before["candidates"].values()) >= 2):
            mixed.add(session)
        baseline = _costs(f"{name} class_order", before, missing, failed)
        proposal = _costs(f"{name} {policy}", after, missing, failed)
        if not ranking and baseline and proposal and proposal > 1.5 * baseline:
            failed.append(f"{name} relative scan time")
        for length in _marks(before, after, ranking, missing, failed):
            recovered[length].add(session)
        pairs.append((before, after))

    if len(mixed) < 2:
        missing.append("mixed sessions with more than ten candidates")
    if not missing:
        top = _session_changes(pairs)
        primary = top if ranking else _session_changes(pairs, "repeat", "full")
        if mean(primary) < (5 if ranking else 20):
            failed.append("primary gain")
        if min(primary) < 0 or sum(delta > 0 for delta in primary) < 2:
            failed.append("session agreement")
        if not ranking:
            if mean(top) < -5:
                failed.append("overall top-ten recall")
            for length in (32, 512):
                if len(recovered[length]) < 2:
                    failed.append(f"{length}-frame repeat gains")
        for family in MARKS:
            _family_limits(pairs, family, missing, failed)

    decision = "insufficient evidence" if missing else "retain" if failed else "adopt"
    return dict(decision=decision, missing=missing, failed=failed)
