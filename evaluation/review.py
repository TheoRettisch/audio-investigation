"""Prepare counterbalanced visual reviews and join timed decisions after the pilot."""

import argparse
from collections import defaultdict
from contextlib import ExitStack
import json
import math
from pathlib import Path
import secrets
import shutil
import tempfile

from audio_investigation import candidate_binding, candidate_selection, local_output, open_audio, plot

from .inventory import private_path
from .measure import OPTIONS, digest, load_pair
from .ranking import family_first
from .score import missing_review


def card(directory, source, summary, hit):
    """Keep the scan, family, policy and labels on the coordinator side."""
    token = secrets.token_hex(12)
    rate = source.metadata.rate_hz
    margin = round(rate * 0.020)
    view, event = candidate_selection(source, candidate_binding(summary, hit),
                                      before_frames=margin, after_frames=margin)
    window = max(4, round(rate * 0.005))
    for kind in ("waveform", "spectrogram"):
        options = dict(window_frames=window, hop_frames=window // 4) if kind == "spectrogram" else {}
        with local_output(directory / f"{token}-{kind}.png") as out:
            result = plot(view, kind=kind, output=out, **options)
        if "output" not in result.summary():
            raise ValueError(f"Insufficient support for {kind} in the common review protocol")
    return dict(id=token, channel=event["source_index"], event_frames=event["event_frames"],
                context_frames=[view.start_frame, view.stop_frame], rate_hz=rate)


def prepare(directories):
    """Two recordings, opposite first policies, one other recording between passes."""
    directories = [private_path(d) for d in directories]
    if len(directories) != 2:
        raise ValueError("Supply two development trials for a balanced pair")
    first = secrets.randbelow(2)
    rounds = [[], []]
    with ExitStack() as cleanup:
        root = Path(tempfile.mkdtemp(dir=directories[0], prefix="review-"))
        cleanup.callback(shutil.rmtree, root)
        cards = root / "cards"
        cards.mkdir()
        for i, directory in enumerate(directories):
            manifest, trial, baseline = load_pair(directory)
            scan = trial["scans"]["marked"]
            summary = scan["summary"]
            scan_id = summary["findings"]["scan_id"]
            if not baseline["marked"] or any(
                p["recording"] == manifest["recording"] or p["scan_id"] == scan_id for p in rounds[0]
            ):
                raise ValueError("Supply nonempty scans of two different development recordings")
            orders = [("class_order", baseline["marked"]),
                      ("family_first", family_first(baseline["marked"]))]
            if i == first:
                orders.reverse()
            with open_audio(directory.parent / "marked.wav") as source:
                for block, (policy, hits) in zip(rounds, orders, strict=True):
                    packet = secrets.token_hex(12)
                    visible = hits[:OPTIONS["limit"]]
                    views = [card(cards, source, summary, h) for h in visible]
                    (cards / f"{packet}.json").write_text(json.dumps(views, indent=2))
                    block.append(dict(
                        id=packet, recording=manifest["recording"], policy=policy, scan_id=scan_id,
                        trial_sha256=digest(directory / "trial.json"),
                        scan=dict(elapsed_seconds=scan["elapsed_seconds"], peak_rss_kib=scan["peak_rss_kib"]),
                        items=[dict(id=v["id"], key=h["key"], family=h["category"])
                               for v, h in zip(views, visible, strict=True)],
                    ))
        plan = rounds[0] + rounds[1]
        (root / "plan.json").write_text(json.dumps(plan, indent=2))
        (cards / "order.json").write_text(json.dumps([p["id"] for p in plan]))
        cleanup.pop_all()
    return root


def summarize(items, response):
    if response is None:
        return missing_review()
    reason = response["stopping_reason"]
    decisions = response["items"]
    if (response["reviewer"] not in ("human", "model") or not isinstance(reason, str)
            or not reason.strip() or not 0 < len(decisions) <= len(items)):
        raise ValueError("Specify reviewer, observed items and stopping reason")
    groups = defaultdict(list)
    examined = []
    for item, decision in zip(items, decisions):
        seconds = decision["active_seconds"]
        follow = decision["follow_up"]
        if (item["id"] != decision["id"] or type(seconds) not in (int, float)
                or not math.isfinite(seconds) or seconds <= 0
                or not isinstance(decision["decision"], str) or not decision["decision"].strip()
                or (follow is not None and (not isinstance(follow, str) or not follow.strip()))):
            raise ValueError("Expected timed decisions on the assigned prefix in order")
        examined.append(dict(decision, **item))
        groups[item["family"]].append(decision)

    def totals(rows):
        return dict(active_seconds=math.fsum(r["active_seconds"] for r in rows),
                    items_examined=len(rows), follow_ups=sum(r["follow_up"] is not None for r in rows))

    return dict(**totals(examined), reviewer=response["reviewer"], stopping_reason=reason,
                items=examined, by_family={f: totals(rows) for f, rows in groups.items()})


def report(directory, responses):
    plan = json.loads((private_path(directory) / "plan.json").read_bytes())
    answers = json.loads(private_path(responses).read_bytes())
    if answers.keys() - {p["id"] for p in plan}:
        raise ValueError("Unknown review packet")
    for packet in plan:
        packet["review"] = summarize(packet.pop("items"), answers.get(packet["id"]))
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("prepare")
    start.add_argument("directories", type=Path, nargs=2)
    finish = commands.add_parser("report")
    finish.add_argument("directory", type=Path)
    finish.add_argument("responses", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        print(prepare(args.directories))
    else:
        print(json.dumps(report(args.directory, args.responses), indent=2, allow_nan=False))
