"""Validate historical links separately from present-day preparation checks."""

import os

from ._findings import labels
from ._formats import AudioError
from ._manifest import read_preparation
from ._record_json import bound, digest, encode, fields, require, sequence, words
from ._selection import source_identity


def _span(value, limit):
    require(isinstance(value, list) and len(value) == 2 and all(type(i) is int for i in value)
            and 0 <= value[0] <= value[1] <= limit, "Invalid preparation frame span")


def _member(member, members, observation):
    fields(member, "source sha256 size_bytes encoding rate_hz channels frame_count")
    words(member, "source encoding")
    digest(member["sha256"], "member digest")
    for name in ("size_bytes", "rate_hz", "frame_count"):
        require(type(member[name]) is int and member[name] > 0, f"Invalid preparation {name}")
    channels = sequence(member["channels"], "channels")
    require(all(type(i) is int and i >= 0 for i in channels) and len(set(channels)) == len(channels),
            "Invalid prepared channel order")
    label = member["source"]
    prior, _ = members.setdefault(label, (member, observation))
    bound(prior == member, f"Different prepared source {label}")


def check_prepared_sources(members, sources):
    # A preparation can precede a measurement of its control. Its partial
    # identity constrains that label without standing in for a measured input.
    for label, (member, observation) in members.items():
        if label in sources:
            source = sources[label]
            bound(all(member[k] == source.get(k) for k in ("sha256", "rate_hz", "encoding", "frame_count"))
                  and member["channels"] == source.get("channel_indices"),
                  f"Different prepared source {label} for observation {observation}")


def check_preparation(link, observation, sources, members):
    fields(link, "manifest_version manifest_fingerprint generator_revision recipe_fingerprint "
           "variant_id control variant edit maps", "plan_fingerprint parent validated manifest "
           "parent_map joins markers added_frames removed_frames changed_samples")
    if "manifest" in link:
        words(link, "manifest")
    require(type(link["manifest_version"]) is int and link["manifest_version"] == 1
            and type(link["generator_revision"]) is int and link["generator_revision"] > 0,
            "Unsupported preparation version")
    if "validated" in link:
        require(type(link["validated"]) is bool, "Invalid historical validation flag")
    words(link, "variant_id")
    for key in ("manifest_fingerprint", "recipe_fingerprint", "plan_fingerprint"):
        if key in link:
            digest(link[key], key)
    control, variant = link["control"], link["variant"]
    _member(control, members, observation["id"])
    _member(variant, members, observation["id"])
    bound(observation["kind"] == "measurement" and
          (variant["source"] in labels(observation) or
           "manifest" in link and control["source"] in labels(observation)),
          "Preparation must identify an observed member")
    require(control["source"] != variant["source"], "Use distinct control and variant labels")
    edit = link["edit"]
    fields(edit, "operation channels frames", "parameters")
    words(edit, "operation")
    require(all(type(i) is int and i in control["channels"]
                for i in sequence(edit["channels"], "affected channels")), "Invalid edit channels")
    _span(edit["frames"], control["frame_count"])
    for span in sequence(link["maps"], "maps"):
        fields(span, "kind control output")
        words(span, "kind")
        _span(span["control"], control["frame_count"])
        _span(span["output"], variant["frame_count"])
    if "parent" in link:
        parent = link["parent"]
        fields(parent, "source frames channels", "input")
        words(parent, "source")
        source = sources.get(parent["source"])
        if "input" in parent:
            fields(parent["input"], "source selection units operations limitations")
            saved = parent["input"]["source"]
            require(isinstance(saved, dict) and type(saved.get("frame_count")) is int
                    and isinstance(saved.get("channel_indices"), list), "Invalid prepared parent")
            bound(source is None or source == saved, "Inconsistent parent source")
            source = saved
        require(source is not None, "Supply the earlier recorded parent identity")
        _span(parent["frames"], source["frame_count"])
        require(all(type(i) is int and i in source["channel_indices"]
                    for i in sequence(parent["channels"], "parent channels")), "Invalid parent mapping")


def prepare_link(request, manifests):
    fields(request, "manifest variant_id control variant", "parent")
    words(request, " ".join(request))
    name = request["manifest"]
    bound(name in manifests, f"Preparation validation requires manifest {name}")
    link = read_preparation(manifests[name], request["variant_id"])
    link["manifest"] = name
    for side in ("control", "variant"):
        link[side]["source"] = request[side]
    bound(("parent" in request) == ("parent" in link), "Supply the applicable recording parent")
    if "parent" in link:
        view = link["parent"]
        crop = view["selection"]
        link["parent"] = dict(source=request["parent"], input=view,
                              frames=[crop["start_frame"], crop["stop_frame"]], channels=crop["channels"])
    return link


def recheck_link(link, manifests):
    """A local alias selects a manifest. Only the complete binding establishes a match."""
    name = link.get("manifest", link["manifest_fingerprint"])
    bound(name in manifests, f"Preparation validation requires manifest {name}")
    request = dict(manifest=name, variant_id=link["variant_id"],
                   control=link["control"]["source"], variant=link["variant"]["source"])
    if "parent" in link:
        request["parent"] = link["parent"]["source"]
    current = prepare_link(request, manifests)
    saved = {k: v for k, v in link.items() if k != "validated"}
    if "manifest" not in saved:  # Older links stored only the required fields.
        current_copy = {k: current[k] for k in saved if k in current}
        if "parent" in current_copy:
            current_copy["parent"] = {k: v for k, v in current["parent"].items() if k != "input"}
        bound(("parent" in current) == ("parent" in saved)
              and ("plan_fingerprint" in current) == ("plan_fingerprint" in saved)
              and encode(saved) == encode(current_copy), "Different historical preparation")
    else:
        bound(encode(saved) == encode(current), f"Different preparation for {name}")
    return current


def check_files(link, recording):
    for side in ("control", "variant"):
        member = link[side]
        label = member["source"]
        source = recording(label, link["variant_id"])
        info = source.metadata
        try:
            size = os.stat(info.path).st_size
        except OSError as exc:
            raise AudioError("io_error", f"Cannot check prepared source {label}: {exc}") from exc
        bound(info.format == "wav" and info.wrapper is None
              and all(getattr(info, k) == member[k] for k in ("sha256", "rate_hz", "encoding", "frame_count"))
              and member["channels"] == list(range(info.channels))
              and size == member["size_bytes"],
              f"Different prepared {side} source {label}")
    if "parent" in link:
        parent = link["parent"]
        source = recording(parent["source"], link["variant_id"])
        view = source.select(*parent["frames"], parent["channels"]).summary()
        view["source"] = source_identity(view["source"])
        bound(encode(view) == encode(parent["input"]), "Different preparation parent or crop")
