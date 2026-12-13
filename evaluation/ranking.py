"""Compare offline review orders on complete, verified revision 1 scans."""

import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict
import hashlib
from itertools import groupby
import json
import math
from pathlib import Path

from .measure import BASELINE, OPTIONS, digest, load_pair
from .score import outcomes, recall, score


def freeze(directories):
    """Pool candidate strengths, never mark labels, from declared development pairs."""
    strengths = defaultdict(list)
    sources = []
    for directory in directories:
        manifest, trial, baseline = load_pair(directory)
        sources.append(dict(recording=manifest["recording"], session=manifest["session"],
                            split=manifest["split"], trial_sha256=digest(directory / "trial.json"),
                            scans={m: s["summary"]["findings"]["scan_id"]
                                   for m, s in trial["scans"].items()}))
        for hits in baseline.values():
            for hit in hits:
                strengths[hit["category"]].append(hit["strength"])
    return dict(baseline=BASELINE, sources=sources,
                strengths={family: sorted(values) for family, values in strengths.items()})


def family_first(baseline):
    """Input is already in verified class order. Fill each tier before the next."""
    ordered = []
    for _, tier in groupby(baseline, key=lambda hit: hit["demotion"]):
        seen = set()
        remaining = []
        for hit in tier:
            family = hit["category"]
            if family in seen:
                remaining.append(hit)
            else:
                ordered.append(hit)
                seen.add(family)
        ordered.extend(remaining)
    return ordered


def percentiles(baseline, strengths):
    """Empirical midranks. Stable sort keeps baseline ties and uncalibrated order."""
    def priority(hit):
        values = strengths.get(hit["category"])
        if not values:
            return hit["demotion"], 1
        x = hit["strength"]
        below, through = bisect_left(values, x), bisect_right(values, x)
        return hit["demotion"], -(below + through) / (2 * len(values))

    return sorted(baseline, key=priority)


def shortlists(ordered):
    result = {}
    for member, hits in ordered.items():
        visible = hits[:OPTIONS["limit"]]
        result[member] = dict(total=len(hits), omitted=len(hits) - len(visible),
                              top_ten_keys=[h["key"] for h in visible])
    return result


def evaluate(manifest, trial, ordered):
    result = score(manifest, trial, ordered)
    for member, shortlist in shortlists(ordered).items():
        result["scans"][member].update(shortlist)
    return result


def compare(directory, reference):
    data = reference.read_bytes()
    frozen = json.loads(data)
    strengths = frozen["strengths"]
    if (frozen["baseline"] != BASELINE or not frozen["sources"]
            or any(s["split"] != "development" for s in frozen["sources"])
            or any(not values or values != sorted(values) or not all(map(math.isfinite, values))
                   for values in strengths.values())):
        raise ValueError("Expected frozen revision 1 development strengths")
    manifest, trial, baseline = load_pair(directory)
    classes = trial["scans"]["marked"]["summary"]["settings"]["priority"]["classes"]
    orders = {
        "class_order": baseline,
        "family_first": {m: family_first(hits) for m, hits in baseline.items()},
        "percentiles": {m: percentiles(hits, strengths) for m, hits in baseline.items()},
    }
    return dict(trial_sha256=digest(directory / "trial.json"), selection=trial["selection"],
                reference_sha256=hashlib.sha256(data).hexdigest(), sources=frozen["sources"],
                uncalibrated_families=sorted(set(classes) - {"counter"} - strengths.keys()),
                general={name: evaluate(manifest, trial, hits) for name, hits in orders.items()})


def question_scores(events, summary, baseline, limits, *, family, channel):
    if (family == "counter" or family not in summary["settings"]["priority"]["classes"]
            or type(channel) is not int or channel not in summary["input"]["selection"]["channels"]):
        raise ValueError("Specify a searched family and selected original channel")

    def priority(hit):
        relevant = hit["category"] == family and hit["source_index"] == channel
        return hit["demotion"], not relevant

    targeted = {m: sorted(hits, key=priority) for m, hits in baseline.items()}
    results = {}
    for name, ordered in (("class_order", baseline), ("question_first", targeted)):
        # Take ten globally before restricting the question. Matching already
        # separates channel and family, so the original mark indices survive.
        rows = outcomes(events, summary, ordered, limits)
        relevant = [row for row in rows if row["mark"]["family"] == family
                    and row["mark"]["channel"] == channel]
        results[name] = dict(shortlists=shortlists(ordered), marks=relevant,
                             relevant=recall(relevant, events["rate_hz"]))
    return results


def question(directory, hint):
    data = hint.read_bytes()
    fixed = json.loads(data)
    if (not isinstance(fixed, dict) or set(fixed) != {"family", "channel"}
            or not isinstance(fixed["family"], str)):
        raise ValueError("Fix one family and original channel before opening the key")
    manifest, trial, baseline = load_pair(directory)
    scans = trial["scans"]
    results = question_scores(manifest["events"], scans["marked"]["summary"], baseline,
                              trial["tolerances"], **fixed)
    return dict(trial_sha256=digest(directory / "trial.json"), selection=trial["selection"],
                recording=manifest["recording"], session=manifest["session"], split=manifest["split"],
                scans={m: s["summary"]["findings"]["scan_id"] for m, s in scans.items()},
                question=fixed, question_sha256=hashlib.sha256(data).hexdigest(), targeted=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    fit = commands.add_parser("freeze", help="save a development reference before comparison")
    fit.add_argument("directories", type=Path, nargs="+")
    fit.set_defaults(action=freeze)
    general = commands.add_parser("compare", help="replay general screening orders")
    general.add_argument("directory", type=Path)
    general.add_argument("reference", type=Path)
    general.set_defaults(action=compare)
    targeted = commands.add_parser("question", help="compare two orders for one predeclared hint")
    targeted.add_argument("directory", type=Path)
    targeted.add_argument("hint", type=Path)
    targeted.set_defaults(action=question)
    args = vars(parser.parse_args())
    action = args.pop("action")
    print(json.dumps(action(**args), indent=2, allow_nan=False))
