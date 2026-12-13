"""Half-open source frame coverage, independent of presentation cost."""

import json

from ._checkpoint import encode, verified_mix


def _union(intervals):
    merged = []
    for start, stop in sorted(intervals):
        if merged and merged[-1][1] >= start:
            merged[-1] = merged[-1][0], max(merged[-1][1], stop)
        else:
            merged.append((start, stop))
    return merged


def _gaps(requested, covered):
    # Both inputs are unions. Every covered interval belongs to one request.
    intervals = iter(covered)
    part = next(intervals, None)
    for start, stop in requested:
        while part and part[0] < stop:
            if part[0] > start:
                yield start, part[0]
            start = part[1]
            part = next(intervals, None)
        if start < stop:
            yield start, stop


def _view(result, condition):
    stages = {op["op"]: op for op in result["operations"]}
    rate = stages["resample"]
    view = dict(
        source=result["input"]["source"], channels=verified_mix(result)["outputs"],
        condition=condition, rate_hz=rate["output_rate_hz"], speed=rate["speed"],
        translation=stages.get("translate"), gain=stages["gain"]["applied_linear"],
    )
    if "comparison" in result:
        # A and B can even reference the same source, track and interval.
        view["comparison"] = {key: result["comparison"][key] for key in
                              ("comparison_id", "basis", "view_pair", "side")}
    return view


def _items(db):
    for row in db.execute("""
        SELECT i.*, j.attempt_id IS NOT NULL AS judged,
               EXISTS(SELECT 1 FROM receipts r WHERE r.item_id=i.item_id
                      AND r.evidence='received') AS presented
        FROM items i LEFT JOIN judgments j USING(item_id) ORDER BY i.rowid
    """):
        result = json.loads(row["render"])
        if "segments" in result:
            for segment in result["segments"]:
                yield row, segment["render"]
        else:
            yield row, result


def coverage(db):
    groups = {}
    for row, result in _items(db):
        view = _view(result, row["condition"])
        group = groups.setdefault(encode(view), dict(
            **view, requested=[], presented=[], judged=[], numerical=[]
        ))
        # A receipt covers the whole copy. Its source selection excludes
        # padding and any rounding beyond the exclusive source stop.
        selection = result["input"]["selection"]
        interval = selection["start_frame"], selection["stop_frame"]
        group["requested"].append(interval)
        for key in ("presented", "judged"):
            if row[key]:
                group[key].append(interval)
        group["numerical"].extend(tuple(pair) for pair in db.execute(
            "SELECT start, stop FROM numerical WHERE item_id=?", (row["item_id"],)
        ))

    for group in groups.values():
        for key in ("requested", "presented", "judged", "numerical"):
            group[key] = _union(group[key])
        requested = group["requested"]
        group["outstanding"] = list(_gaps(requested, group["judged"]))
        group["unheard"] = list(_gaps(requested, group["presented"]))
        group["unexamined"] = list(_gaps(requested, _union(group["numerical"] + group["presented"])))
    return list(groups.values())
