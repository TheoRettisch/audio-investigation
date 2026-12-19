"""Verify a comparison before using its timing, support or gain for an export."""

import json

from ._comparison import (
    Comparison, _ordered, comparison_id, comparison_inputs, comparison_method, selection_binding,
)
from ._comparison_grid import Grid
from ._correction import TimingMap, corrected_grids, corrected_support, correction_operations
from ._formats import AudioError
from ._results import integer_setting, method_versions


_REVISIONS = {"plot_comparison": 2, "render_comparison": 1}


def _pair(mapping, requested):
    if requested is None:
        if len(mapping) != 1:
            raise AudioError("invalid_analysis", "Supply view_pair for multiple mapped pairs")
        return mapping[0]["source_indices"]
    if not _ordered(requested) or len(requested) != 2:
        raise AudioError("invalid_analysis", "view_pair needs one A and one B channel")
    indices = [integer_setting(i, "view_pair", minimum=0) for i in requested]
    if not any(indices == pair["source_indices"] for pair in mapping):
        raise AudioError("invalid_analysis", f"view_pair {indices} is not mapped")
    return indices


def _verify_correction(a, b, parent, basis):
    """Rebuild the map, filters and admissible rows from the reopened selections."""
    invalid = AudioError("invalid_selection", "Inconsistent corrected comparison")
    try:
        settings = parent["settings"]
        timing = parent["timing"]
        model = timing["applied_model"]
        fit = timing["fit"]
        clock = TimingMap.from_fit(fit["offset_frames"], fit["drift_ppm"])
        rate = min(a.metadata.rate_hz, b.metadata.rate_hz)
        filtered = a.metadata.rate_hz != b.metadata.rate_hz
        base = "common_rate" if filtered else "original"
        native = [Grid(v, rate, filtered=filtered) for v in (a, b)]
        grids = corrected_grids(native, clock)
        views = parent["views"]
        corrected = views["corrected"]
        if filtered:
            conversion = [{"side": side, **grid.operation} for side, grid in zip("ab", native)]
            conversion.append({"op": "pair_samples", "rate_hz": rate, "lag_frames": 0})
            if views[base]["parent"] != "original" or views[base]["operations"] != json.loads(json.dumps(conversion)):
                raise invalid
        # The stored payload uses JSON arrays for all exact ratios.
        support = json.loads(json.dumps(corrected_support(grids, model)))
        coefficients = {**clock.summary(rate), **clock.file_times(*grids)}
        pairing = {"op": "pair_samples", "rate_hz": rate, "model": model}
        indices = [p["source_indices"] for p in settings["pairs"]]
        for name in {basis, "corrected"}:
            if [p["source_indices"] for p in views[name]["pairs"]] != indices:
                raise invalid
        if (parent["method"] != comparison_method(settings) or settings["timing"] != "align"
                or timing["status"] != "supported" or model != timing["estimated_model"]
                or model["kind"] not in ("fractional", "drift") or model["kind"] != settings["timing_model"]
                or clock.ratio <= 0 or abs(model["drift_ppm"]) > settings.get("max_drift_ppm", 0)
                or any(model[k] != v for k, v in json.loads(json.dumps(coefficients)).items())
                or model["supported_centers_grid_frames"] != fit["supported_centers_grid_frames"]
                or corrected["parent"] != base or filtered and not settings["resample"]
                or corrected["operations"] != [*correction_operations(grids, model), pairing]
                or corrected["support"] != support or views[basis]["support"] != support
                or not support["pair_count"]):
            raise invalid
        if basis == "gain_matched":
            gain = parent["gain"]
            operation = {"op": "scale_b", "factor": gain["factor"], "gain_db": gain["gain_db"]}
            if (gain["parent"] != "corrected" or views[basis]["parent"] != "corrected"
                    or views[basis]["operations"] != [operation, pairing]):
                raise invalid
    except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
        raise invalid from exc


def checked_view(a, b, result, basis, view_pair, *, method):
    """Bind the open selections and recover only the requested view's history."""
    inputs = comparison_inputs(a, b)
    if not isinstance(result, Comparison):
        raise AudioError("invalid_selection", "Supply the result of compare()")
    parent = result.summary()
    for side in ("a", "b"):
        if selection_binding(inputs[side]) != selection_binding(parent["inputs"][side]):
            raise AudioError(
                "invalid_selection",
                f"{side.upper()}: recording, interpretation or selection differs from comparison",
            )
    settings = parent["settings"]
    if comparison_id(inputs, settings, parent["method"]) != parent["comparison_id"]:
        raise AudioError("invalid_selection", "Inconsistent comparison identity")
    if not isinstance(basis, str) or basis not in ("original", "common_rate", "aligned", "corrected", "gain_matched"):
        raise AudioError("invalid_analysis", "Unknown comparison basis")
    indices = _pair(settings["pairs"], view_pair)
    views = parent["views"]
    view = views.get(basis)
    export = {
        "comparison_id": parent["comparison_id"], "inputs": inputs,
        "method": {"name": method, **method_versions(_REVISIONS[method])},
        "basis": basis, "view_pair": indices,
        "support": view["support"] if view else None,
    }
    # Unlike clocks still support elapsed-time comparisons of the originals.
    if not view or (basis != "original" and not view["pairs"]):
        reason = view["pairs_reason"] if view else views.get(f"{basis}_reason", "not_requested")
        return {**export, "status": "unavailable", "reason": reason}

    advanced = settings.get("timing_model") in ("fractional", "drift") and settings["timing"] == "align"
    if basis == "corrected" or (basis == "gain_matched" and (advanced or view["parent"] == "corrected")):
        _verify_correction(a, b, parent, basis)
        export["method"].update(method_versions(3))
        export["reference"] = parent["timing"]["reference"]
        export["timing_limitations"] = parent["timing"]["limitations"]
    history = []
    visited = set()
    while view:
        if view["parent"] in visited:
            raise AudioError("invalid_selection", "Cyclic comparison history")
        visited.add(view["parent"])
        history[:0] = view["operations"]
        view = views.get(view["parent"])
    timing = next((op["basis"] for op in history if "basis" in op), "selection_starts")
    return {**export, "basis_operations": history, "timing": timing}
