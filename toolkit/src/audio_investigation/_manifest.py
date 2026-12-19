"""Create and validate portable preparation identities without following locators."""

import soundfile as sf

from ._interventions import intervention
from ._recipe import (experiment_errors, identity, integer, number, portable_recipe, read_document,
                      validate_recipe, version_one)
from ._record_json import digest, encode, fields, require, sequence, words
from ._results import memory_guard, method_versions
from ._stimulus_signal import NOISE_METHOD
from ._stimulus_wav import wav_size


_MEMBER = "sha256 size_bytes encoding rate_hz channels frame_count"
_LEVELS = "peak_fs rms_fs above_unity_count"
_VERSIONS = "toolkit_version python_version numpy_version scipy_version soundfile_version libsndfile_version"
_LIMITS = ["Digital preparation only. No listening, diagnostic or causal result.",
           "Exact sample replay depends on the recorded generator and environment."]


def _limits(recipe, members):
    notes = _LIMITS + recipe["control"].get("input", {}).get("limitations", [])
    if any(any(m["above_unity_count"]) for m in members):
        notes.append("Finite samples above nominal unity retained. No protective gain.")
    return notes


def build_manifest(recipe, plan_id, control, variants):
    versions = method_versions(1)
    revision = versions.pop("revision")
    versions.update(soundfile_version=sf.__version__, libsndfile_version=sf.__libsndfile_version__)
    result = dict(schema_version=1, generator_revision=revision, versions=versions,
                  noise_method=NOISE_METHOD, recipe=recipe, recipe_fingerprint=identity(recipe, "recipe_fingerprint"),
                  control=control, variants=variants, limitations=_limits(recipe, [control, *variants]))
    if plan_id:
        result["plan_fingerprint"] = plan_id
    result["manifest_fingerprint"] = identity(result, "manifest_fingerprint")
    return result


def _member(row, key, rate, count, frames, extra, edit=None):
    fixed = edit and "channels" in edit
    fields(row, f"id {_MEMBER} {_LEVELS} verified " + " ".join(extra)
           + (" changed_samples" if fixed else ""))
    digest(row["sha256"], "member sha256")
    size = wav_size(rate, count, frames)
    expected = dict(id=key, size_bytes=size, rate_hz=rate, channels=list(range(count)),
                    encoding="f64le", frame_count=frames, verified="bit-exact binary64", **extra)
    require(encode({k: row[k] for k in expected}) == encode(expected),
            f"Conflicting member identity, edit or map for {key}")
    for field in _LEVELS.split() + (["changed_samples"] if fixed else []):
        require(len(sequence(row[field], field)) == count, f"Invalid {field} for {key}")
    for ch in range(count):
        peak = number(row["peak_fs"][ch], "peak_fs")
        rms = number(row["rms_fs"][ch], "rms_fs")
        above = integer(row["above_unity_count"][ch], "above_unity_count")
        require(0 <= rms <= peak and (rms == 0) == (peak == 0)
                and above <= frames and (above > 0) == (peak > 1), f"Invalid levels for {key}")
        if fixed:
            changes = integer(row["changed_samples"][ch], "changed_samples")
            require(changes <= edit["stop"] - edit["start"]
                    and (changes > 0) == (ch in edit["channels"]), f"Invalid changes for {key}")


def validate_manifest(data):
    fields(data, "schema_version generator_revision versions noise_method recipe recipe_fingerprint "
           "manifest_fingerprint control variants limitations", "plan_fingerprint")
    version_one(data)
    require(integer(data["generator_revision"], "generator_revision") == 1, "Unknown generator_revision")
    require(data["noise_method"] == NOISE_METHOD, "Unknown noise stream")
    fields(data["versions"], _VERSIONS)
    words(data["versions"], _VERSIONS)
    if "plan_fingerprint" in data:
        digest(data["plan_fingerprint"], "plan_fingerprint")
    recipe = data["recipe"]
    rate, count, sizes = validate_recipe(recipe)
    require(data["recipe_fingerprint"] == identity(recipe, "recipe_fingerprint"),
            "Recipe fingerprint mismatch")
    control = data["control"]
    frames = sizes["control"]
    _member(control, "control", rate, count, frames, {})
    rows = sequence(data["variants"], "variants", empty=True)
    require(len(rows) == len(recipe["variants"]), "Wrong number of prepared variants")
    for row, edit in zip(rows, recipe["variants"]):
        key = edit["id"]
        extra = intervention(recipe["control"], edit, count, frames)
        _member(row, key, rate, count, sizes[key], extra, edit)
        # Every intervention changes samples or length. Sibling variants may still match.
        require(row["sha256"] != control["sha256"], f"Variant {key} has the same SHA-256 as its control")
    require(data["limitations"] == _limits(recipe, [control, *rows]), "Inconsistent limitations")
    require(data["manifest_fingerprint"] == identity(data, "manifest_fingerprint"),
            "Manifest fingerprint mismatch")


@memory_guard("preparation inspection")
def read_preparation(path, variant_id):
    """Extract one declared relationship. Actual files still require explicit checks."""
    with experiment_errors():
        data = read_document(path)
        validate_manifest(data)
        variant = next((v for v in data["variants"] if v["id"] == variant_id), None)
        require(variant is not None, f"Unknown variant ID {variant_id}")
        result = {k: data[k] for k in ("manifest_fingerprint", "generator_revision",
                  "recipe_fingerprint", "plan_fingerprint") if k in data}
        result.update(manifest_version=data["schema_version"], variant_id=variant_id)
        for key, row in (("control", data["control"]), ("variant", variant)):
            result[key] = {field: row[field] for field in _MEMBER.split()}
        for key in ("edit", "maps", "joins", "parent_map", "added_frames", "removed_frames",
                    "markers", "changed_samples"):
            if key in variant:
                result[key] = variant[key]
        control = portable_recipe(data["recipe"])["control"]
        if "input" in control:
            result["parent"] = control["input"]
        return result
