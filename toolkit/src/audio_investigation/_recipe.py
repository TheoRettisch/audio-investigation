"""Version 1 offline stimulus declarations. Validation never opens a recording."""

from contextlib import contextmanager
from dataclasses import fields as dataclass_fields
import sys
from types import SimpleNamespace

from ._formats import AudioError, RawPCM, raw_info
from ._input import SourceMetadata
from ._record_json import digest, encode, fields, fingerprint, read_json, require, sequence, words
from ._selection import Selection, source_identity


@contextmanager
def experiment_errors():
    """Use the record's strict JSON primitives without changing record error semantics."""
    try:
        yield
    except AudioError as exc:
        if exc.code not in ("invalid_investigation", "invalid_analysis", "invalid_render"):
            raise
        raise AudioError("invalid_experiment", exc.message) from exc


def read_document(path):
    with experiment_errors():
        return read_json(path)


def identity(document, field):
    """Exclude only the document's own digest and known local locators."""
    data = document.copy()
    data.pop(field, None)
    if "recipe" in data:
        data["recipe"] = portable_recipe(data["recipe"])
    elif field == "recipe_fingerprint":
        data = portable_recipe(data)
    return fingerprint(data)


def portable_recipe(recipe):
    control = recipe["control"]
    if control["kind"] == "synthetic":
        return recipe
    view = control["input"]
    view = {**view, "source": source_identity(view["source"])}
    return {**recipe, "control": {**control, "input": view}}


def version_one(data):
    require(type(data["schema_version"]) is int and data["schema_version"] == 1,
            "Unsupported schema_version")


def indexed(items, name, *, empty=False):
    result = {}
    for item in sequence(items, name, empty=empty):
        require(isinstance(item, dict), f"Expected an object in {name}")
        words(item, "id")
        key = item["id"]
        require(key not in result, f"Duplicate ID {key} in {name}")
        result[key] = item
    return result


def integer(n, key, minimum=0):
    require(type(n) is int and n >= minimum, f"Invalid {key}: {n}")
    return n


def number(n, key):
    require(type(n) in (float, int) and abs(n) <= sys.float_info.max, f"Invalid {key}: {n}")
    return float(n)


def channels(order, count=None):
    sequence(order, "channels")
    for ch in order:
        integer(ch, "channel")
        require(count is None or ch < count, f"Channel {ch} outside {count} channels")
    require(len(set(order)) == len(order), "Duplicate channels")


def interval(a, b, frames=None):
    integer(a, "start")
    integer(b, "stop")
    require(a < b and (frames is None or b <= frames),
            f"Invalid bounds [{a}, {b}) for {frames} frames")


def _recording(view):
    fields(view, "source selection units operations limitations")
    src, crop = view["source"], view["selection"]
    fields(src, " ".join(f.name for f in dataclass_fields(SourceMetadata)) + " channel_indices")
    fields(crop, "start_frame stop_frame frame_count channels start_seconds stop_seconds")
    words(src, "path format encoding timeline decoder decoder_version libsndfile_version")
    digest(src["sha256"], "recording sha256")
    for key in ("channels", "rate_hz", "frame_count"):
        integer(src[key], key, 1)
    roles = sequence(src["channel_roles"], "channel_roles")
    require(len(roles) == src["channels"] and all(r is None or isinstance(r, str) for r in roles),
            "Invalid channel_roles")
    require(src["wrapper"] in (None, "zstandard") and type(src["lossy"]) is bool,
            "Invalid wrapper or lossy flag")
    require(src["format"] in ("wav", "flac", "raw", "mp3")
            and src["lossy"] == (src["format"] == "mp3")
            and src["timeline"] == ("decoded" if src["lossy"] else "source"),
            "Invalid recording format or timeline")
    if src["lossy"]:
        require(src["precision_bits"] is None and src["encoding"] == "mpeg_layer_iii"
                and src["channels"] <= 2 and src["wrapper"] is None,
                "Invalid MP3 description")
    else:
        bits = integer(src["precision_bits"], "precision_bits", 1)
        if src["format"] == "wav":
            require(src["encoding"] in ("s16le", "s24le", "s32le", "f32le", "f64le")
                    and int(src["encoding"][1:3]) == bits, "Invalid WAV precision or encoding")
        if src["format"] == "flac":
            require(bits in (16, 24) and src["encoding"] == f"s{bits}", "Invalid FLAC precision")
    require((src["raw"] is not None) == (src["format"] == "raw"), "Invalid raw description")
    metadata = {k: v for k, v in src.items() if k != "channel_indices"}
    if src["raw"] is not None:
        fields(src["raw"], "rate_hz channels format layout")
        raw = metadata["raw"] = RawPCM(**src["raw"])
        try:
            info = raw_info(raw, src["channels"] * (src["precision_bits"] // 8))
        except AudioError as exc:
            require(False, f"Invalid recorded raw description: {exc}")
        require((info.rate, info.channels, info.encoding, info.bits) ==
                (src["rate_hz"], src["channels"], src["encoding"], src["precision_bits"]),
                "Conflicting raw description")
    # Reconstruct the exact operations, units and decoder limitations from metadata alone.
    interval(crop["start_frame"], crop["stop_frame"], src["frame_count"])
    channels(crop["channels"], src["channels"])
    source = SimpleNamespace(metadata=SourceMetadata(**metadata))
    expected = Selection(source, crop["start_frame"], crop["stop_frame"], crop["channels"])
    try:
        require(encode(view) == encode(expected.summary()), "Inconsistent recording selection summary")
    except OverflowError as exc:
        raise AudioError("invalid_experiment", "Unrepresentable recording extent") from exc
    return src["rate_hz"], len(crop["channels"]), crop["frame_count"]


def _event(event, rate, count, frames):
    words(event, "kind")
    kind = event["kind"]
    params = {
        "impulse": "value_fs", "marker": "value_fs", "noise": "bound_fs seed",
        "tone": "amplitude_fs hz phase_turns", "burst": "amplitude_fs hz phase_turns ramp_frames",
        "sweep": "amplitude_fs start_hz stop_hz phase_turns law",
    }
    require(kind in params, f"Unknown event kind {kind}")
    fields(event, "id kind start stop channel " + params[kind])
    a, b = event["start"], event["stop"]
    interval(a, b, frames)
    channels([event["channel"]], count)
    if kind in ("impulse", "marker"):
        require(b == a + 1 and 0 < abs(number(event["value_fs"], "value_fs")) <= 1,
                "Use one nonzero sample within ±1 FS")
    elif kind == "noise":
        integer(event["seed"], "seed")
        require(0 < number(event["bound_fs"], "bound_fs") <= 1, "Invalid noise bound_fs")
    else:
        require(0 < number(event["amplitude_fs"], "amplitude_fs") <= 1, "Invalid amplitude_fs")
        number(event["phase_turns"], "phase_turns")
        for key in ("start_hz", "stop_hz") if kind == "sweep" else ("hz",):
            hz = number(event[key], key)
            require(0 < 2 * hz < rate, f"{key}={hz} must be positive and below Nyquist")
        if kind == "sweep":
            require(event["law"] in ("linear", "logarithmic")
                    and event["start_hz"] != event["stop_hz"], "Invalid sweep law or endpoints")
        if kind == "burst":
            ramp = integer(event["ramp_frames"], "ramp_frames")
            require(2 * ramp < b - a, "Burst needs a plateau between ramps")


def _variant(edit, count, frames):
    words(edit, "kind")
    kind = edit["kind"]
    params = {"mute": "", "click": "delta_fs", "attenuate": "gain", "invert": "",
              "clip": "threshold_fs", "delete": "", "repeat": "mode"}
    require(kind in params, f"Unknown edit kind {kind}")
    if kind == "repeat":
        require(edit.get("mode") in ("insert", "overwrite"), "Specify repeat mode insert or overwrite")
    full = kind == "delete" or edit.get("mode") == "insert"
    fields(edit, "id kind start stop " + params[kind] + ("" if full else " channels"))
    a, b = edit["start"], edit["stop"]
    interval(a, b, frames)
    length = b - a
    if full:
        size = frames + (length if kind == "repeat" else -length)
        require(size > 0, "Deletion must leave at least one frame")
        return size
    channels(edit["channels"], count)
    if kind == "repeat":
        require(b + length <= frames, "Overwrite needs a complete following block")
    if kind == "click":
        require(length == 1 and number(edit["delta_fs"], "delta_fs") != 0,
                "Click needs one frame and nonzero delta_fs")
    if kind == "clip":
        require(0 < number(edit["threshold_fs"], "threshold_fs") <= 1, "Invalid threshold_fs")
    if kind == "attenuate":
        require(0 < number(edit["gain"], "gain") < 1, "Invalid gain")
    return frames


def validate_recipe(recipe):
    """Return rate, column count and each member's resulting frame count."""
    fields(recipe, "schema_version control variants")
    version_one(recipe)
    control = recipe["control"]
    require(isinstance(control, dict), "Expected a control object")
    if control.get("kind") == "synthetic":
        fields(control, "kind rate_hz channels frames events")
        rate, count, frames = (integer(control[k], k, 1) for k in ("rate_hz", "channels", "frames"))
        events = indexed(control["events"], "events", empty=True)
        for key, event in events.items():
            try:
                _event(event, rate, count, frames)
            except AudioError as exc:
                raise AudioError(exc.code, f"Event {key}: {exc}") from exc
        ends = {}
        for event in sorted(events.values(), key=lambda e: e["start"]):
            ch = event["channel"]
            require(event["start"] >= ends.get(ch, 0), f"Overlapping event {event['id']} on channel {ch}")
            ends[ch] = event["stop"]
    else:
        fields(control, "kind input")
        require(control["kind"] == "recording", "Expected a synthetic or recording control")
        rate, count, frames = _recording(control["input"])
    sizes = {"control": frames}
    for key, edit in indexed(recipe["variants"], "variants", empty=True).items():
        require(key != "control", "Reserved variant ID control")
        try:
            sizes[key] = _variant(edit, count, frames)
        except AudioError as exc:
            raise AudioError(exc.code, f"Variant {key}: {exc}") from exc
    return rate, count, sizes
