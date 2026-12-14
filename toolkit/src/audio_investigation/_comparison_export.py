"""Verify a comparison before using its timing, support or gain for an export."""

from ._comparison import Comparison, _ordered, comparison_id, comparison_inputs, selection_binding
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
    if not isinstance(basis, str) or basis not in ("original", "common_rate", "aligned", "gain_matched"):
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

    history = []
    while view:
        history[:0] = view["operations"]
        view = views.get(view["parent"])
    timing = next((op["basis"] for op in history if "basis" in op), "selection_starts")
    return {**export, "basis_operations": history, "timing": timing}
