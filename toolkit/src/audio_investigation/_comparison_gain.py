"""Fit one positive numerical B gain without changing timing or channel balance."""

import math

import numpy as np

from ._comparison_grid import paired_blocks
from ._levels import Power, _dbfs, _level, _missing
from ._statistics import rms_difference


def _levels(a, b, columns, lag, intervals):
    """Pool powers across the declared spans, never their logarithms."""
    power = Power(2)
    count = 0
    spans = []
    for first, stop in intervals:
        spans.append({
            "a_grid_frames": [first, stop], "b_grid_frames": [first + lag, stop + lag],
            "a": a.interval(first, stop), "b": b.interval(first + lag, stop + lag),
        })
        for x, y in paired_blocks(a, b, first, stop, lag):
            samples = np.column_stack((x[:, columns[0]], y[:, columns[1]]))
            power.update(samples, np.abs(samples))
            count += len(samples)
    x, y = power.rms(count)
    left, right = _level("rms", x), _level("rms", y)
    return {
        "intervals": spans, "pair_count": count, "a": left, "b": right,
        **rms_difference(left, right),
    }


def fit_gain(a, b, support, request):
    i, j, start, end = request
    columns = a.selection.channels.index(i), b.selection.channels.index(j)
    lag = support["lag_frames"]
    first = math.ceil((start - a.origin) / a.step)
    stop = math.floor((end - a.origin) / a.step)
    fit = {
        "source_indices": [i, j], "requested_a_frames": [start, end],
        "rounded_inward": a.position(first) != start or a.position(stop) != end,
    }
    lo, hi = support["a"]["paired_grid_frames"]
    if not lo <= first < stop <= hi:
        return {**fit, **_missing("factor", "insufficient_paired_coverage")}

    reference = _levels(a, b, columns, lag, [(first, stop)])
    fit["reference"] = reference
    left, right = reference["a"]["rms_fs"], reference["b"]["rms_fs"]
    if not left or not right:
        return {**fit, **_missing("factor", "zero_amplitude")}
    factor = left / right
    if not math.isfinite(factor) or factor <= 0:
        return {**fit, **_missing("factor", "unrepresentable_gain")}

    gain_db = _dbfs(factor)
    fit.update({
        "factor": factor, "gain_db": gain_db, "reuses_target_samples": True,
        "limitation": "Fitting on the tested interval can conceal a level difference there.",
    })
    remaining = [(x, y) for x, y in ((lo, first), (stop, hi)) if x < y]
    if remaining:
        fit["remaining"] = _levels(a, b, columns, lag, remaining)
    else:
        fit.update(_missing("remaining", "entire_overlap_used"))
    for region in (reference, fit["remaining"]):
        if region is not None:
            difference = region["rms_difference_db"]
            if difference is None:
                region.update(_missing("matched_rms_difference_db", "zero_amplitude"))
            else:
                region["matched_rms_difference_db"] = difference - gain_db
    return fit
