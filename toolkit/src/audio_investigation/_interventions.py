"""One independent edit per variant. All coordinates refer to control columns."""

import numpy as np

from ._record_json import require
from ._selection import block_frames


def _transform(samples, edit):
    kind = edit["kind"]
    if kind == "mute":
        return np.zeros_like(samples)
    if kind == "click":
        result = samples + edit["delta_fs"]
        require(np.all(np.abs(result) <= 1), f"Variant {edit['id']} click exceeds ±1 FS")
        return result
    if kind == "clip":
        threshold = edit["threshold_fs"]
        return np.clip(samples, -threshold, threshold)
    if kind == "attenuate":
        return samples * edit["gain"]
    if kind == "invert":
        return -samples
    raise ValueError(f"Unknown level edit {kind}")


def _spans(edit, frames):
    """Output-to-control map for the affected group. Empty output marks loss."""
    a, b = edit["start"], edit["stop"]
    length = b - a
    spans = []

    def add(kind, start, stop, output, removed=False):
        if start < stop:
            end = output if removed else output + stop - start
            spans.append(dict(kind=kind, control=[start, stop], output=[output, end]))

    add("unchanged", 0, a, 0)
    if edit["kind"] == "delete":
        add("deleted", a, b, a, removed=True)
        add("retained", b, frames, a)
    elif edit["kind"] == "repeat":
        add("original", a, b, a)
        add("repeated", a, b, b)
        if edit["mode"] == "overwrite":
            add("overwritten", b, b + length, b, removed=True)
            add("unchanged", b + length, frames, b + length)
        else:
            add("retained", b, frames, b + length)
    else:
        add("edited", a, b, a)
        add("unchanged", b, frames, b)
    return spans


def _markers(events, edit, affected, maps):
    for event in events:
        if event["kind"] != "marker":
            continue
        ch, frame = event["channel"], event["start"]
        positions, changed = [], False
        if ch not in affected:
            positions.append(frame)
        else:
            for span in maps:
                start, stop = span["control"]
                left, right = span["output"]
                if start <= frame < stop and left < right:
                    positions.append(left + frame - start)
                    if span["kind"] == "edited":
                        original = np.float64(event["value_fs"])
                        changed = bool(_transform(original, edit) != original)
        yield dict(id=event["id"], channel=ch, control_frame=frame,
                   output_frames=positions, value_changed=changed)


def intervention(control, edit, count, frames):
    """Compose the affected map with the parent crop. Other columns are identity."""
    affected = edit.get("channels", list(range(count)))
    maps = _spans(edit, frames)
    a, b = edit["start"], edit["stop"]
    parameters = {k: v for k, v in edit.items() if k not in ("id", "kind", "channels", "start", "stop")}
    description = dict(operation=edit["kind"], frames=[a, b], channels=affected, parameters=parameters)
    join = []
    if edit["kind"] == "delete":
        join = [a]
    elif edit["kind"] == "repeat":
        join = [b, b + b - a]
    result = dict(edit=description, maps=maps, joins=join,
                  added_frames=b-a if edit.get("mode") == "insert" else 0,
                  removed_frames=b-a if edit["kind"] == "delete" else 0)
    if control["kind"] == "recording":
        crop = control["input"]["selection"]
        start = crop["start_frame"]
        result["parent_map"] = {
            "channels": [crop["channels"][i] for i in affected],
            "frames": [[start+x, start+y] for x, y in (span["control"] for span in maps)],
        }
    else:
        result["markers"] = list(_markers(control["events"], edit, affected, maps))
    return result


def variant_blocks(control, edit, maps):
    """Read each span directly from the verified file, including the second occurrence."""
    size = block_frames(control.metadata.channels)
    for span in maps:
        left, right = span["output"]
        for pos in range(left, right, size):
            length = min(size, right - pos)
            start = span["control"][0] + pos - left
            block = control.select(start, start+length).samples
            if span["kind"] == "edited":
                columns = edit["channels"]
                block[:, columns] = _transform(block[:, columns], edit)
            elif span["kind"] == "repeated" and edit["mode"] == "overwrite":
                columns = edit["channels"]
                original = control.select(pos, pos+length).samples
                original[:, columns] = block[:, columns]
                block = original
            yield block
