"""Structural checks only. A recorded preparation never certifies a new claim."""

from ._findings import labels
from ._record_json import bound, digest, fields, require, sequence, words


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
           "variant_id control variant edit maps", "plan_fingerprint parent validated")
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
    bound(observation["kind"] == "measurement" and variant["source"] in labels(observation),
          "Preparation must identify the observed variant")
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
        fields(parent, "source frames channels")
        words(parent, "source")
        require(parent["source"] in sources, "Supply the earlier recorded parent identity")
        source = sources[parent["source"]]
        _span(parent["frames"], source["frame_count"])
        require(all(type(i) is int and i in source["channel_indices"]
                    for i in sequence(parent["channels"], "parent channels")), "Invalid parent mapping")
