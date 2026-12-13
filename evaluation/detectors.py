"""Compare individual development interventions at fixed revision 1 priority."""

import argparse
import json
from pathlib import Path

import numpy as np

from audio_investigation import open_audio

from .measure import MEMBERS, VARIANTS, digest, load_pair
from .ranking import evaluate, shortlists
from .score import STAGES, assignments, score


def group_bursts(source, settings, ordered):
    """Keep the highest ranked hit on each uninterrupted burst onset."""
    impulses = {(h["source_index"], h["anchor_frame"]): h for h in ordered
                if h["category"] == "impulse"}
    positions = {h["key"]: i for i, h in enumerate(ordered)}
    grouped = set()
    hidden = set()
    groups = []
    for burst in ordered:
        if burst["category"] != "burst":
            continue
        channel, start = burst["source_index"], burst["start_frame"]
        end = min(burst["stop_frame"], start + 5 * settings["cell_frames"])
        baseline = max(settings["floor_fs"], *burst["evidence"]["flank_rms_fs"])
        samples = source.select(start, end, [channel]).samples[:, 0]
        # Even a single baseline sample resolves the following peak. Never
        # bridge it, including when both peaks fall in one envelope cell.
        returns = np.flatnonzero(np.abs(samples) <= baseline)
        if len(returns):
            end = start + int(returns[0])
        keys = [burst["key"]]
        for frame in range(start, end):
            hit = impulses.get((channel, frame))
            if (hit and hit["stop_frame"] <= end and hit["demotion"] == burst["demotion"]
                    and hit["key"] not in grouped):
                keys.append(hit["key"])
        if len(keys) > 1:
            keys.sort(key=positions.__getitem__)
            grouped.update(keys)
            hidden.update(keys[1:])
            groups.append(dict(representative=keys[0], member_keys=keys,
                               onset_frames=[start, end], baseline_fs=baseline))
    return [h for h in ordered if h["key"] not in hidden], groups


def grouping(directory):
    manifest, trial, baseline = load_pair(directory)
    review, groups = {}, {}
    for member, hits in baseline.items():
        summary = trial["scans"][member]["summary"]
        with open_audio(directory.parent / f"{member}.wav") as source:
            if source.metadata.sha256 != summary["input"]["source"]["sha256"]:
                raise ValueError("Changed source for burst grouping")
            review[member], groups[member] = group_bursts(source, summary["settings"], hits)
    grouped = score(manifest, trial, baseline, review_order=review)
    for member, items in shortlists(review).items():
        grouped["scans"][member].update(review_items=items, groups=groups[member])
    return dict(trial_sha256=digest(directory / "trial.json"), selection=trial["selection"],
                baseline=evaluate(manifest, trial, baseline), grouped=grouped)


def check_comparison(baseline, variant):
    """Only the declared intervention may differ between the paired scans."""
    name = variant.get("variant", "baseline")
    if name == "baseline":
        raise ValueError("Supply a detector variant for comparison")
    if any(baseline[k] != variant[k] for k in ("manifest_sha256", "selection", "platform")):
        raise ValueError("Compare the same development key, selection and host environment")
    intervention = VARIANTS[name]

    def fixed_support(summary):
        support = summary["support"]
        if "repeat_frames" not in intervention:
            return support
        # load_pair checked the exact witness ranges. Suppressed constant
        # runs are counted across lengths and can grow with the search.
        repeats = {k: v for k, v in support["repeats"].items()
                   if k not in ("lengths", "suppressed_constant_runs")}
        return dict(support, repeats=repeats)

    for member in MEMBERS:
        before, after = (t["scans"][member]["summary"] for t in (baseline, variant))
        if (before["input"] != after["input"] or before["method"] != after["method"]
                or before["settings"] | intervention != after["settings"]
                or fixed_support(before) != fixed_support(after)):
            raise ValueError(f"Unpaired {member} scan or unexpected detector change")


def changes(before, after):
    """Keep mark indices so a net zero cannot conceal a gain and a loss."""
    result = {}
    for stage in STAGES:
        a, b = (set(assignments(report["marks"], stage).values()) for report in (before, after))
        result[stage] = dict(gained=sorted(b - a), lost=sorted(a - b))
    return result


def compare(baseline, variant):
    manifest, trial, original = load_pair(baseline)
    _, alternative, rescanned = load_pair(variant, allow_variant=True)
    check_comparison(trial, alternative)
    reports = {}
    for name, directory, run, hits in (("baseline", baseline, trial, original),
                                       ("variant", variant, alternative, rescanned)):
        report = evaluate(manifest, run, hits)
        report["trial_sha256"] = digest(directory / "trial.json")
        for member, scan in run["scans"].items():
            report["scans"][member]["by_channel"] = scan["summary"]["findings"]["by_channel"]
        reports[name] = report
    return dict(intervention=alternative["variant"], selection=trial["selection"],
                changes=changes(reports["baseline"], reports["variant"]), **reports)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    group = commands.add_parser("group")
    group.add_argument("directory", type=Path)
    group.set_defaults(action=grouping)
    compare_scans = commands.add_parser("compare")
    compare_scans.add_argument("baseline", type=Path)
    compare_scans.add_argument("variant", type=Path)
    compare_scans.set_defaults(action=compare)
    args = vars(parser.parse_args())
    action = args.pop("action")
    print(json.dumps(action(**args), indent=2, allow_nan=False))
