"""Stage, verify and exclusively publish an offline control and its variants."""

from functools import partial
import json
import os
from pathlib import Path
import tempfile

from ._formats import AudioError
from ._interventions import intervention, variant_blocks
from ._manifest import build_manifest, validate_manifest
from ._recipe import experiment_errors, read_document, validate_recipe
from ._record_json import bound, encode, require
from ._render import publishing
from ._results import memory_guard
from ._stimulus_signal import control_stream
from ._stimulus_wav import staged_wav, wav_size
from .experiment import ExperimentPlan


def _destination(path):
    try:
        path = os.fsdecode(path)
    except TypeError as exc:
        raise AudioError("invalid_experiment", "Supply a new output directory") from exc
    require(path and "\0" not in path, "Supply a valid output directory")
    dest = Path(path)
    require(dest.name and dest.name != ".." and not os.path.lexists(dest),
            f"Choose a new output directory. Already exists: {path}")
    return dest.parent.resolve(strict=True) / dest.name


def _publish(dest, paths):
    try:
        dest.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise AudioError("invalid_experiment", f"Output directory already exists: {dest}") from exc
    directory = dest.lstat()
    try:
        with publishing([(p, dest / p.name) for p in paths]):
            if not os.path.samestat(directory, dest.lstat()) or any(
                not os.path.samestat(p.stat(), (dest / p.name).lstat()) for p in paths
            ):
                raise AudioError("io_error", f"Published member replaced in {dest}")
    except BaseException:
        # Never recursively remove a destination, even one we just created.
        try:
            if os.path.samestat(directory, dest.lstat()):
                dest.rmdir()
        except OSError:
            pass  # A competing writer may now own the directory or a member.
        raise


def _prepare(stage, recipe, plan_id, grid, source, raw):
    rate, count, sizes = grid
    frames = sizes["control"]
    paths = [stage / "control.wav"]
    variants = []
    with control_stream(recipe["control"], source, raw) as stream, staged_wav(
        paths[0], rate, count, frames, stream
    ) as (control, verified):
        for index, edit in enumerate(recipe["variants"], 1):
            key = edit["id"]
            detail = intervention(recipe["control"], edit, count, frames)
            blocks = partial(variant_blocks, control, edit, detail["maps"])
            path = stage / f"variant-{index:03d}.wav"
            with staged_wav(path, rate, count, sizes[key], blocks, control=control, edit=edit) as (_, row):
                variants.append(dict(id=key, **row, **detail))
            paths.append(path)
        manifest = build_manifest(recipe, plan_id, dict(id="control", **verified), variants)
        path = stage / "manifest.json"
        payload = encode(manifest)
        with path.open("xb") as file:
            file.write(payload)
        try:
            saved = read_document(path)
            require(encode(saved) == payload, "Staged manifest differs from the verified set")
            validate_manifest(saved)
        except AudioError as exc:
            if exc.code in ("invalid_experiment", "invalid_investigation"):
                raise AudioError("analysis_failed", f"Manifest verification failed: {exc}") from exc
            raise
        paths.append(path)
    return manifest, paths


@memory_guard("offline stimulus preparation")
def generate_stimuli(recipe, output_dir, *, source=None, raw=None):
    """Prepare a recipe or ExperimentPlan in a new directory and return a compact summary."""
    with experiment_errors():
        plan_id, roles = None, []
        if isinstance(recipe, ExperimentPlan):
            data = recipe.to_dict()
            require("recipe" in data, "This plan has no recipe")
            roles = recipe.resolve()["roles"]
            recipe, plan_id = data["recipe"], data["plan_fingerprint"]
        else:
            recipe = json.loads(encode(recipe))
        rate, count, sizes = grid = validate_recipe(recipe)
        for key, frames in sizes.items():
            try:
                wav_size(rate, count, frames)
            except AudioError as exc:
                raise AudioError(exc.code, f"{key}: {exc}") from exc
        try:
            dest = _destination(output_dir)
            with tempfile.TemporaryDirectory(dir=dest.parent, ignore_cleanup_errors=True) as stage:
                manifest, paths = _prepare(Path(stage), recipe, plan_id, grid, source, raw)
                members = {v["id"]: v for v in [manifest["control"], *manifest["variants"]]}
                for role in roles:
                    if "member" in role and "sha256" in role:
                        bound(members[role["member"]]["sha256"] == role["sha256"],
                              f"Prepared member differs from role {role['id']}")
                result = {k: manifest[k] for k in ("schema_version", "manifest_fingerprint",
                          "recipe_fingerprint", "plan_fingerprint", "limitations") if k in manifest}
                result.update(output_dir=str(dest), control=str(dest / paths[0].name),
                              manifest=str(dest / paths[-1].name), wav_count=len(paths)-1)
                encode(result)
                _publish(dest, paths)
                return result
        except OSError as exc:
            raise AudioError("io_error", f"Cannot prepare stimuli in {output_dir}: {exc}") from exc
