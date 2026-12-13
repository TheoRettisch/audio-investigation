"""Revision 1 search geometry for keyed marks and untouched negative regions."""


def union(intervals):
    merged = []
    for start, stop in sorted(intervals):
        if start >= stop:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], stop))
        else:
            merged.append((start, stop))
    return merged


def channels(support, family):
    return support["source_indices" if family == "repeat" else "audio_source_indices"]


def ranges(summary, family, length=None):
    """Possible anchors, with one hop of exposure per tested cell start."""
    settings, support = summary["settings"], summary["support"]
    origin, end = support["start_frame"], support["stop_frame"]
    width = settings["cell_frames"]
    if family in ("impulse", "step"):
        # A one-sample impulse still needs a return sample.
        return union((a, min(b, end - (family == "impulse")))
                     for a, b in support["changes"].get("anchor_ranges", []))
    if family == "repeat":
        return union((r["start_frame"], r["stop_frame"])
                     for r in support["repeats"]["lengths"] if r["status"] == "searched"
                     and r["length_frames"] in settings["repeat_frames"]
                     and (length is None or length == r["length_frames"]))
    if family in ("gap", "zero_run"):
        runs = support["zero_runs"]
        if runs["status"] != "searched":
            return []
        flank = 2 * width if family == "gap" else 0
        return union([(runs["start_frame"] + flank, runs["stop_frame"] - flank)])
    if family in ("attenuation", "burst"):
        cells, hop = support["attenuation_and_burst"], width
    elif family == "ringing":
        cells, hop = support["ringing"], settings["ringing"]["hop_frames"]
    else:
        raise ValueError(f"No support rule for {family}")
    if cells["status"] != "searched":
        return []
    # The upper bound for ringing can fall just one frame after the last start.
    last = origin + (cells["stop_frame"] - 1 - origin) // hop * hop
    return [(cells["start_frame"], min(end, last + hop))]


def exclusion(mark, summary):
    """Return a geometry failure, never a decision based on measured strength."""
    settings, support = summary["settings"], summary["support"]
    origin, end = support["start_frame"], support["stop_frame"]
    width = settings["cell_frames"]
    start, stop, family = mark["start"], mark["stop"], mark["family"]
    length = stop - start
    if mark["channel"] not in channels(support, family):
        return "channel_not_searched"
    if not origin <= start < stop <= end:
        return "outside_selection"
    anchor = mark["anchor"]
    if family == "repeat":
        if length not in settings["repeat_frames"]:
            return "unsearched_repeat_length"
        if mark["previous_start"] != start - length:
            raise ValueError("Expected adjacent repeat witnesses")
        if mark["previous_start"] < origin:
            return "missing_previous_block"
    elif family == "impulse":
        if length > settings["return_within_frames"] or stop == end:
            return "return_outside_search"
    elif family in ("gap", "zero_run"):
        if length < settings["min_gap_frames"]:
            return "short_zero_run"
        if family == "gap" and min(start - origin, end - stop) < 2 * width:
            return "missing_gap_flank"
    elif family in ("attenuation", "burst"):
        # Round inwards on the selection-relative grid. Partial edge cells do
        # not count towards the run. Its actual length must leave both flanks.
        anchor = start + (origin - start) % width
        right = stop - (stop - origin) % width
        cells = (right - anchor) // width
        if not 2 <= cells <= 20:
            return "outside_2_to_20_complete_cells"
        if min(anchor - origin, end - right) < 20 * width:
            return "missing_envelope_flank"
    if not any(a <= anchor < b for a, b in ranges(summary, family, length)):
        return "outside_anchor_support"
    return None


def negative_regions(summary, family, regions):
    """Intersect known negatives with eligible time once per original channel."""
    spans = ranges(summary, family)
    return {
        index: union((max(a, r["start"]), min(b, r["stop"]))
                     for r in regions if r["label"] == "negative" and r["channel"] == index
                     for a, b in spans)
        for index in channels(summary["support"], family)
    }
