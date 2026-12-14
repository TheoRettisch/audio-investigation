"""Half-open source frame coverage, independent of presentation cost."""

from ._checkpoint import encode, hold, saved_render, verified_mix
from ._selection import source_identity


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
        source=source_identity(result["input"]["source"]), channels=verified_mix(result)["outputs"],
        condition=condition, rate_hz=rate["output_rate_hz"], speed=rate["speed"],
        translation=stages.get("translate"), gain=stages["gain"]["applied_linear"],
    )
    if "comparison" in result:
        # A and B can even reference the same source, track and interval.
        view["comparison"] = {key: result["comparison"][key] for key in
                              ("comparison_id", "basis", "view_pair", "side")}
    return view


def _sections(row, result, pair_frames=None):
    """Keep the item ID and locate each source render in the joined WAV."""
    if "segments" not in result:
        yield row, pair_frames, result
        return
    offset = 0 if pair_frames is None else pair_frames[0]
    for segment in result["segments"]:
        frames = offset + segment["start"], offset + segment["stop"]
        yield from _sections(row, segment["render"], frames)


def _verified_sections(db, verify):
    for row in db.execute("SELECT item_id, parent_id, condition FROM items ORDER BY rowid"):
        yield from _sections(row, verify(row["item_id"]))


def requests(db, verify):
    """Account for preparation per parent, even when two requests have the same view."""
    groups = {}
    identities = {}
    for row, pair_frames, result in _verified_sections(db, verify):
        item, parent, condition = row
        intended = result.get("requested_frames")
        # Matched members share a parent but use different source timelines.
        side = None
        if "comparison" in result:
            comparison = result["comparison"]
            side = comparison["side"]
            intended = comparison["passage"][side]["actual_frames"]
        key = (parent or item, side, pair_frames)
        candidate = {k: v for k, v in result.get("candidate", {}).items()
                     if k != "intersection_frames"}
        identity = encode([intended, _view(result, condition), candidate])
        if identities.setdefault(key, identity) != identity:
            hold("Saved windows disagree about their parent listening request")
        group = groups.setdefault(key, dict(
            parent_id=parent, condition=condition, intended=intended, registered=[], items={},
        ))
        if pair_frames is not None:
            group["pair_frames"] = pair_frames
        mapping = result["mapping"]
        start, stop = mapping["source_start_frame"], mapping["source_stop_frame"]
        if intended is not None and not intended[0] <= start < stop <= intended[1]:
            hold("Listening window lies outside the intended request")
        group["registered"].append((start, stop))
        group["items"][item] = result

    for group in groups.values():
        registered = group["registered"] = _union(group["registered"])
        intended = group["intended"]
        # A legacy prefix cannot establish the extent of the original request.
        group["unregistered"] = None if intended is None else list(_gaps([intended], registered))
    return list(groups.values())


def _coverage_sections(db):
    for row in db.execute("""
        SELECT i.*, j.attempt_id IS NOT NULL AS judged,
               EXISTS(SELECT 1 FROM receipts r WHERE r.item_id=i.item_id
                      AND r.evidence='received') AS presented
        FROM items i LEFT JOIN judgments j USING(item_id) ORDER BY i.rowid
    """):
        yield from _sections(row, saved_render(db, row))


def coverage(db):
    groups = {}
    for row, _, result in _coverage_sections(db):
        view = _view(result, row["condition"])
        group = groups.setdefault(encode(view), dict(
            **view, source_paths=[], requested=[], presented=[], judged=[], numerical=[]
        ))
        path = result["input"]["source"]["path"]
        if path not in group["source_paths"]:
            group["source_paths"].append(path)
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
        # Preserve the original single-locator field as well as all aliases.
        group["source"]["path"] = group["source_paths"][0]
        for key in ("requested", "presented", "judged", "numerical"):
            group[key] = _union(group[key])
        requested = group["requested"]
        group["outstanding"] = list(_gaps(requested, group["judged"]))
        group["unheard"] = list(_gaps(requested, group["presented"]))
        group["unexamined"] = list(_gaps(requested, _union(group["numerical"] + group["presented"])))
    return list(groups.values())
