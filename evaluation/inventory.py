"""Check a private calibration split using provenance only. Never open audio."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

from .measure import ROOT


CONDITIONS = {"speech", "acoustic_instruments", "percussion", "dense_music",
              "quiet", "intentional_silence", "fades", "sharp_attacks"}
CAPTURES = ("microphone", "digital")
SPLITS = ("development", "holdout")


def private_path(path):
    path = Path(path).resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("Keep study files outside the checkout")
    return path


def source_digest(row):
    value = row.get("sha256")
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Expected lowercase SHA-256 source digest")
    return value


def validate(rows):
    """Return entries by ID only after checking the whole collection."""
    if not isinstance(rows, list):
        raise ValueError("Supply the inventory as an array of sources")
    entries = {}
    splits = {}
    recordings = {}
    sessions = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("authorized") is not True:
            raise ValueError("Only authorized sources may enter the inventory")
        for field in ("id", "recording", "session"):
            value = row.get(field)
            if not isinstance(value, str) or not value or value != value.strip():
                raise ValueError(f"Missing or invalid {field}")
        digest = source_digest(row)
        key, split, capture = row["id"], row.get("split"), row.get("capture")
        if key in entries or split not in SPLITS or capture not in (*CAPTURES, "generated"):
            raise ValueError(f"Duplicate ID or invalid split or capture for {key}")
        conditions = row.get("conditions")
        if not isinstance(conditions, list) or not set(conditions) <= CONDITIONS:
            raise ValueError(f"Invalid collection conditions for {key}")
        for field in ("recording", "session", "sha256"):
            identity = (field, row[field])
            if splits.setdefault(identity, split) != split:
                raise ValueError(f"{key} crosses the split by {field}")
        if recordings.setdefault(digest, row["recording"]) != row["recording"]:
            raise ValueError(f"Inconsistent recording for the same source digest at {key}")
        if sessions.setdefault(row["recording"], row["session"]) != row["session"]:
            raise ValueError(f"Inconsistent session for {key}")
        if split == "holdout" and (capture == "generated" or row.get("unseen") is not True):
            raise ValueError(f"Holdout requires an unseen real source group for {key}")
        entries[key] = row
    return entries


def read_inventory(path):
    data = private_path(path).read_bytes()
    return validate(json.loads(data)), hashlib.sha256(data).hexdigest()


def coverage(entries):
    """Show which sessions are reserved and where real material is missing."""
    groups = {split: defaultdict(list) for split in SPLITS}
    covered = defaultdict(set)
    for key, row in entries.items():
        split = row["split"]
        groups[split][row["session"]].append(key)
        covered[split, row["capture"]].update(row["conditions"])
    missing = {
        split: {kind: sorted(CONDITIONS - covered[split, kind]) for kind in CAPTURES}
        for split in SPLITS
    }
    return dict(sessions=groups, missing_conditions=missing)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    entries, sha256 = read_inventory(parser.parse_args().inventory)
    print(json.dumps(dict(inventory_sha256=sha256, **coverage(entries)), indent=2))
