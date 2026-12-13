"""Score one verified pair, in original frame and channel coordinates."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from .measure import MEMBERS, digest, load_pair
from .support import exclusion, negative_regions


STAGES = ("full", "top_ten")


def timing_errors(mark, hit, limits):
    """Return signed frame errors for a compatible same-channel, same-family pair."""
    family = mark["family"]
    start, stop = mark["start"], mark["stop"]
    left, right = hit["start_frame"], hit["stop_frame"]
    anchor = hit["anchor_frame"] - mark["anchor"]
    if family in ("impulse", "step"):
        if anchor == 0:
            return {"anchor": anchor}
    elif family in ("gap", "zero_run"):
        if (start, stop) == (left, right):
            return {"start": 0, "stop": 0}
    elif family == "repeat":
        evidence = hit["evidence"]
        if (evidence["previous_frames"] == [mark["previous_start"], start]
                and evidence["repeated_frames"] == [start, stop]):
            return {"anchor": anchor}
    elif family == "attenuation":
        if max(abs(left - start), abs(right - stop)) <= limits["attenuation_edge_frames"]:
            return {"start": left - start, "stop": right - stop}
    elif family == "ringing":
        evidence = hit["evidence"]
        if (abs(anchor) <= limits["ringing_onset_frames"]
                and abs(evidence["frequency_hz"] - mark["frequency_hz"]) <= evidence["tolerance_hz"]):
            return {"anchor": anchor}
    elif family == "burst":
        if left < stop and start < right:
            return {"start": left - start, "stop": right - stop}
    else:
        raise ValueError(f"No matching rule for {family}")


def compatible(marks, hits, limits):
    """Marks are indexed by position in this recording's independent key."""
    groups = defaultdict(list)
    for hit in hits:
        groups[hit["source_index"], hit["category"]].append(hit)
    edges = {}
    for i, mark in marks.items():
        edges[i] = {}
        for hit in groups[mark["channel"], mark["family"]]:
            errors = timing_errors(mark, hit, limits)
            if errors is not None:
                edges[i][hit["key"]] = errors
    return edges


def cost(errors):
    return sum(map(abs, errors.values()))


def assign(edges):
    """Maximize cardinality, then minimize total absolute error across all marks."""
    rows = sorted(i for i, choices in edges.items() if choices)
    if not rows:
        return {}
    keys = sorted({key for i in rows for key in edges[i]})
    columns = {key: j for j, key in enumerate(keys)}
    # A single unmatched mark costs more than every feasible timing error combined.
    # Give each mark its own spare column. Fixed row/key order breaks ties independently
    # of review order or the order in which detail was streamed.
    penalty = 1 + sum(max(map(cost, edges[i].values())) for i in rows)
    matrix = np.full((len(rows), len(keys) + len(rows)), np.inf)
    for row, i in enumerate(rows):
        matrix[row, len(keys) + row] = penalty
        for key, errors in edges[i].items():
            matrix[row, columns[key]] = cost(errors)
    r, c = linear_sum_assignment(matrix)
    return {rows[i]: keys[j] for i, j in zip(r, c) if j < len(keys)}


def match(marks, hits, limits, controls):
    """Use full control coincidences even when hits contains only the shortlist."""
    edges = compatible(marks, hits, limits)
    selected = assign({i: row for i, row in edges.items() if not controls[i]})
    used = set(selected.values())
    results = {}
    extra = defaultdict(list)
    for i, choices in edges.items():
        key = selected.get(i)
        results[i] = dict(key=key, errors_frames=choices.get(key), compatible=sorted(choices),
                          duplicates=[], withheld=[])
        for candidate, errors in choices.items():
            if candidate not in used:
                extra[candidate].append((i not in selected, cost(errors), i))
    # An extra candidate can overlap several credited marks. Attribute it once,
    # to the closest credited mark, or to a withheld coincidence if none qualified.
    for candidate, options in sorted(extra.items()):
        withheld, _, i = min(options)
        results[i]["withheld" if withheld else "duplicates"].append(candidate)
    return results


def outcomes(events, summary, ordered, limits, *, review_order=None):
    marks = dict(enumerate(events["marks"]))
    reasons = {i: exclusion(m, summary) for i, m in marks.items()}
    eligible = {i: m for i, m in marks.items() if not reasons[i]}
    controls = compatible(marks, ordered["clean"], limits)
    full = match(eligible, ordered["marked"], limits, controls)
    review = ordered if review_order is None else review_order
    top = match(eligible, review["marked"][:10], limits, controls)
    rows = []
    for i, mark in marks.items():
        row = dict(index=i, mark=mark, background=events["channels"][mark["channel"]],
                   exclusion=reasons[i], control_keys=sorted(controls[i]),
                   full=full.get(i), top_ten=top.get(i))
        if reasons[i]:
            row["outcome"] = "excluded"
        elif full[i]["key"]:
            row["outcome"] = "visible" if top[i]["key"] else "omitted"
        elif top[i]["key"]:
            row["outcome"] = "top_only"
        elif controls[i] and full[i]["compatible"]:
            row["outcome"] = "withheld"
        else:
            row["outcome"] = "missed"
        for stage in STAGES:
            result = row[stage]
            if result and result["key"]:
                result["errors_ms"] = {k: v * 1000 / events["rate_hz"]
                                       for k, v in result["errors_frames"].items()}
        rows.append(row)
    return rows


def timing(results, rate):
    errors = defaultdict(list)
    for result in results:
        if result["key"]:
            for point, value in result["errors_frames"].items():
                errors[point].append(value)
    table = {}
    for point, values in errors.items():
        median, p90 = np.percentile(np.abs(values), [50, 90])
        frames = dict(signed_bias=float(np.mean(values)), median_absolute=float(median),
                      p90_absolute=float(p90))
        table[point] = dict(count=len(values), frames=frames,
                            ms={k: v * 1000 / rate for k, v in frames.items()})
    return table or {"reason": "no_matches"}


def recall(rows, rate):
    eligible = [r for r in rows if not r["exclusion"]]
    counts = Counter(r["outcome"] for r in rows)
    report = dict(marks=len(rows), eligible=len(eligible), detector_misses=counts["missed"],
                  shortlist_omissions=counts["omitted"], top_only=counts["top_only"],
                  exclusions=Counter(r["exclusion"] for r in rows if r["exclusion"]),
                  control_coincidences=counts["withheld"])
    for stage in STAGES:
        results = [r[stage] for r in eligible]
        matched = sum(r["key"] is not None for r in results)
        stats = dict(matched=matched, duplicates=sum(len(r["duplicates"]) for r in results),
                     withheld_items=sum(len(r["withheld"]) for r in results),
                     timing=timing(results, rate))
        for field, count in (("recall_all", len(rows)), ("recall_eligible", len(eligible))):
            stats[field] = matched / count if count else None
            if not count:
                stats[field + "_reason"] = "no_marks" if field == "recall_all" else "no_eligible_marks"
        report[stage] = stats
    return report


def assignments(rows, stage):
    """Also expose a hit that changes owners when the shortlist is rematched."""
    return {row[stage]["key"]: row["index"] for row in rows
            if row[stage] and row[stage]["key"]}


def classify(hit, member, labels, negatives, credit):
    if hit["key"] in credit:
        return credit[hit["key"]]
    index, frame = hit["source_index"], hit["anchor_frame"]
    if hit["category"] == "attenuation":
        frame = hit["evidence"]["interior_frames"][0]
    label = next((r["label"] for r in labels if r["channel"] == index
                  and r["start"] <= frame < r["stop"]), "unlabeled")
    if label != "negative":
        return label
    if member == "clean" and any(a <= frame < b for a, b in negatives[index]):
        return "false_alarm"
    return "other"


def review_load(events, clean, ordered, rows, families, *, review_order=None):
    """Count every candidate. Only the untouched member supplies negative time."""
    regions = events["control_regions"]
    negatives = {f: negative_regions(clean, f, regions) for f in families}
    report = {}
    for family, per_channel in negatives.items():
        frames = sum(b - a for spans in per_channel.values() for a, b in spans)
        report[family] = dict(clean_channel_frames=frames,
                              clean_channel_minutes=frames / (60 * events["rate_hz"]))
    for stage in STAGES:
        credit = dict.fromkeys(assignments(rows, stage), "matched")
        for row in rows:
            if row[stage]:
                for field in ("duplicates", "withheld"):
                    credit.update(dict.fromkeys(row[stage][field], field))
        counts = defaultdict(Counter)
        ambiguous = defaultdict(Counter)
        review = ordered if stage == "full" or review_order is None else review_order
        for member, hits in review.items():
            for hit in hits if stage == "full" else hits[:10]:
                family = hit["category"]
                label = classify(hit, member, regions, negatives[family],
                                 credit if member == "marked" else {})
                counts[member, family][label] += 1
                # Detector uncertainty overlaps the independent label or match outcome.
                if family == "zero_run" or hit["evidence"].get("ambiguity"):
                    ambiguous[member, family][label] += 1
        for family, info in report.items():
            alarms = counts["clean", family]["false_alarm"]
            minutes = info["clean_channel_minutes"]
            stats = dict(false_alarms=alarms, alarms_per_channel_minute=alarms / minutes if minutes else None)
            if not minutes:
                stats["rate_reason"] = "no_eligible_clean_exposure"
            for member in MEMBERS:
                items = counts[member, family]
                stats[member] = dict(total=items.total(), by_kind=items,
                                     detector_ambiguous_by_kind=ambiguous[member, family])
            info[stage] = stats
    return report


def missing_review():
    return dict(active_seconds=None, items_examined=None, follow_ups=None,
                stopping_reason=None, reason="not_observed")


def score(manifest, trial, ordered, *, review_order=None):
    events, scans = manifest["events"], trial["scans"]
    clean, marked = (scans[m]["summary"] for m in MEMBERS)
    rows = outcomes(events, marked, ordered, trial["tolerances"], review_order=review_order)
    families = sorted(set(marked["settings"]["priority"]["classes"]) - {"counter"})
    rate = events["rate_hz"]
    by_family = {f: recall([r for r in rows if r["mark"]["family"] == f], rate) for f in families}
    by_background = defaultdict(list)
    by_strength = defaultdict(list)
    for row in rows:
        mark = row["mark"]
        strength = {k: mark[k] for k in ("change_fs", "reduction_db", "peak_fs", "uniform_bound_fs")
                    if k in mark}
        by_background[mark["family"], row["background"]].append(row)
        by_strength[mark["family"], mark["stop"] - mark["start"], tuple(strength.items())].append(row)
    full, top = (assignments(rows, stage) for stage in STAGES)
    return dict(
        recording=manifest["recording"], session=manifest["session"], split=manifest["split"],
        seed=manifest["seed"], rate_hz=rate, manifest_sha256=trial["manifest_sha256"],
        scans={m: dict(scan_id=s["summary"]["findings"]["scan_id"],
                       elapsed_seconds=s["elapsed_seconds"], peak_rss_kib=s["peak_rss_kib"])
               for m, s in scans.items()},
        review=missing_review(),
        marks=rows, overall=recall(rows, rate), by_family=by_family,
        by_background=[dict(family=f, background=b, scores=recall(group, rate))
                       for (f, b), group in by_background.items()],
        by_strength=[dict(family=f, duration_frames=d, strength=dict(s), scores=recall(group, rate))
                     for (f, d, s), group in by_strength.items()],
        reassignments=[dict(key=k, full_mark=full[k], top_mark=i)
                       for k, i in top.items() if k in full and full[k] != i],
        candidates=review_load(events, clean, ordered, rows, families, review_order=review_order),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="private trial directory printed by measure")
    directory = parser.parse_args().directory
    report = score(*load_pair(directory))
    report["trial_sha256"] = digest(directory / "trial.json")
    print(json.dumps(report, indent=2, allow_nan=False))
