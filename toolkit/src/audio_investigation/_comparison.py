"""Comparison of independently selected original recording channels."""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from itertools import zip_longest
import json
from numbers import Real

import numpy as np

from ._alignment import MIN_STRENGTH, estimate, paired_correlation
from ._coherence import PHASE_REVISION, phase_comparison, phase_criteria
from ._comparison_events import compare_events, event_settings
from ._comparison_gain import fit_gain
from ._comparison_grid import Grid, on_side, overlap, paired_blocks
from ._comparison_spectrum import compare_spectra, spectrum_settings
from ._correction import TimingMap, corrected_grids, corrected_support, correction_operations
from ._details import LocalOutput
from ._formats import AudioError
from ._levels import Power, _level, _missing
from ._local_timing import LOCAL_TIMING_REVISION, estimate_local, timing_criteria
from ._processing import MAX_RATE_FACTOR
from ._results import (
    Investigation, input_fields, integer_setting, memory_guard, method_versions, strict_json,
)
from ._selection import Selection, block_frames, source_identity
from ._statistics import Correlations, NativeStatistics, rms_difference


def _ordered(value):
    if isinstance(value, np.ndarray):
        return value.ndim > 0
    return isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))


def _correspondence(a, b, pairs):
    if pairs is None and len(a.channels) == len(b.channels) == 1:
        pairs = [(a.channels[0], b.channels[0])]
    if not _ordered(pairs) or not len(pairs):
        raise AudioError("invalid_analysis", "Supply ordered pairs of selected A and B channels")

    remaining = {"a": set(a.channels), "b": set(b.channels)}
    mapping = []
    for position, pair in enumerate(pairs):
        if not _ordered(pair) or len(pair) != 2:
            raise AudioError("invalid_analysis", f"pairs[{position}] needs one A and one B index")
        indices = []
        roles = []
        for side, selection, value in zip(("a", "b"), (a, b), pair):
            option = f"pairs[{position}] {side.upper()} channel"
            index = integer_setting(value, option, minimum=0)
            if index not in remaining[side]:
                reason = "repeated" if index in selection.channels else "unselected"
                raise AudioError("invalid_analysis", f"{option} {index} is {reason}")
            remaining[side].remove(index)
            indices.append(index)
            roles.append(selection.metadata.channel_roles[index])
        status = "unknown" if None in roles else ("match" if roles[0] == roles[1] else "conflict")
        mapping.append({"source_indices": indices, "roles": roles, "role_status": status})
    return {
        "pairs": mapping,
        "unpaired_channels": {
            side: [i for i in view.channels if i in remaining[side]]
            for side, view in (("a", a), ("b", b))
        },
    }


def _timing_settings(a, b, pairs, timing, limit, reference, lag):
    if not isinstance(timing, str) or timing not in ("none", "estimate", "align"):
        raise AudioError("invalid_analysis", "Choose timing='none', 'estimate' or 'align'")
    if timing == "none":
        if limit is not None or reference is not None:
            raise AudioError("invalid_analysis", "max_lag_frames and reference require estimate or align")
        if lag is not None:
            lag = integer_setting(lag, "lag_frames", minimum=None)
        return {"timing": "none" if lag is None else "supplied", "lag_frames": lag}
    if lag is not None:
        raise AudioError("invalid_analysis", "Cannot combine lag_frames with estimate or align")
    limit = integer_setting(limit, "max_lag_frames")
    explicit = reference is not None
    if not explicit:
        if len(pairs) != 1:
            raise AudioError("invalid_analysis", "Supply a timing reference for multiple pairs")
        i, j = pairs[0]["source_indices"]
        reference = ((i, a.start_frame, a.stop_frame), (j, b.start_frame, b.stop_frame))
    if not _ordered(reference) or len(reference) != 2:
        raise AudioError("invalid_analysis", "Supply both A and B timing references")
    checked = []
    for side, target, request in zip(("A", "B"), (a, b), reference):
        name = f"{side} reference"
        if not _ordered(request) or len(request) != 3:
            raise AudioError("invalid_analysis", f"{name} needs a channel, start and stop")
        index, start, stop = (integer_setting(n, name, minimum=0) for n in request)
        if index >= target.metadata.channels or not start < stop <= target.metadata.frame_count:
            raise AudioError("invalid_analysis", f"{name} channel or interval outside the recording")
        checked.append((index, start, stop))
    return {
        "timing": timing, "lag_frames": None, "max_lag_frames": limit,
        "reference": checked, "explicit_reference": explicit,
    }


def _model_settings(timing, model, bound):
    if not isinstance(model, str) or model not in ("integer", "fractional", "drift"):
        raise AudioError("invalid_analysis", "Choose integer, fractional or drift timing_model")
    if model != "integer" and timing == "none":
        raise AudioError("invalid_analysis", f"{model} timing_model requires estimate or align")
    if model == "drift":
        if (not isinstance(bound, Real) or isinstance(bound, bool)
                or not 0 < bound < 1_000_000 or not 0 < float(bound) < 1_000_000):
            raise AudioError("invalid_analysis", "Drift requires 0 < max_drift_ppm < 1000000")
        return {"timing_model": model, "max_drift_ppm": float(bound)}
    if bound is not None:
        raise AudioError("invalid_analysis", "max_drift_ppm requires drift timing_model")
    return {} if model == "integer" else {"timing_model": model}


def _gain_settings(a, pairs, request):
    if request is None:
        return _missing("match_gain", "not_requested")
    if not _ordered(request) or len(request) != 4:
        raise AudioError("invalid_analysis", "match_gain needs a mapped pair and A start and stop")
    i, j, first, stop = (integer_setting(v, "match_gain", minimum=0) for v in request)
    if not any(p["source_indices"] == [i, j] for p in pairs):
        raise AudioError("invalid_analysis", f"match_gain pair ({i}, {j}) is not mapped")
    if not a.start_frame <= first < stop <= a.stop_frame:
        raise AudioError("invalid_analysis", "match_gain needs a nonempty interval within selection A")
    return {"match_gain": (i, j, first, stop)}


def _similarity(correlation):
    if correlation is None:
        return "undefined"
    return "strong" if abs(correlation) >= MIN_STRENGTH else "weak"


def _polarity(pair, basis):
    correlation = pair["correlation"]
    if correlation is None:
        return _missing("polarity", pair["correlation_reason"])
    if abs(correlation) < MIN_STRENGTH:
        return _missing("polarity", "weak_correlation")
    if basis is None:
        return _missing("polarity", "timing_unverified")
    return {
        "polarity": "same" if correlation > 0 else "opposite",
        "polarity_timing_basis": basis,
    }


def residual_extremum(grids, support, peak_row, signed_peak):
    """Map one paired row through both grids, including any filter footprints."""
    extremum = {"signed_fs": signed_peak}
    for side, grid in zip(("a", "b"), grids, strict=True):
        row = support[side]["paired_grid_frames"][0] + peak_row
        span = grid.interval(row, row + 1)
        extremum[f"{side}_frames"] = span.pop("frames")
        if "model" in support or grid.kernel is not None:
            extremum[f"{side}_map"] = {"grid_frame": row, **span}
    return extremum


class _PairedSamples:
    """Reduce A, B and their uncentred difference over the same rows."""

    def __init__(self):
        self.count = 0
        self.power = Power(3)
        self.correlations = Correlations(2)
        self.peak_row = None
        self.signed_peak = 0.0

    def update(self, a, b):
        samples = np.column_stack((a, b, a - b))
        magnitude = np.abs(samples)
        row = int(magnitude[:, 2].argmax())
        if magnitude[row, 2] > self.power.peak[2]:
            self.peak_row = self.count + row
            self.signed_peak = float(samples[row, 2])
        scaled, shift = self.power.update(samples, magnitude)
        self.correlations.update(scaled[:, :2], shift[:2], self.count)
        self.count += len(samples)

    def summary(self, indices, support, grids, basis=None):
        rms = self.power.rms(self.count)
        channels = [
            {"source_index": index, **_level("rms", rms[i])}
            for i, index in enumerate(indices)
        ]
        pair, = self.correlations.pairs(channels, self.count)
        residual = {
            **_level("peak", self.power.peak[2]),
            **_level("rms", rms[2]),
        }
        if self.peak_row is None:
            residual.update(_missing("extremum", "zero_residual"))
        else:
            residual["extremum"] = residual_extremum(grids, support, self.peak_row, self.signed_peak)
        return {
            **pair,
            "pair_count": self.count,
            "a": channels[0],
            "b": channels[1],
            "residual": residual,
            "similarity": _similarity(pair["correlation"]),
            **_polarity(pair, basis),
        }


def _native_blocks(side, selection, statistics, size):
    with on_side(side):
        for native, samples in selection._blocks(max_frames=size):
            statistics.update(native, samples)
            yield samples


def _support(a, b, grids):
    duration_a = Fraction(a.frame_count, a.metadata.rate_hz)
    duration_b = Fraction(b.frame_count, b.metadata.rate_hz)
    shared = min(duration_a, duration_b)
    support = overlap(*grids, 0) if grids else {}
    support.update({
        "equal_duration": duration_a == duration_b,
        "shared_duration_seconds": float(shared),
        "shared_duration_seconds_ratio": shared.as_integer_ratio(),
    })
    for side, view in (("a", a), ("b", b)):
        rate = view.metadata.rate_hz
        stop = view.start_frame + shared * rate
        # A shared elapsed boundary can fall between frames on the other clock.
        support.setdefault(side, {}).update({
            "rate_hz": rate,
            "selection_frames": [view.start_frame, view.stop_frame],
            "shared_stop_frame_ratio": stop.as_integer_ratio(),
            "unmatched_suffix_seconds": float((view.stop_frame - stop) / rate),
        })
    return support


def _reducers(a, b, mapping, *, pointwise=True):
    columns = [{index: i for i, index in enumerate(view.channels)} for view in (a, b)]
    for pair in mapping:
        i, j = pair["source_indices"]
        yield columns[0][i], columns[1][j], _PairedSamples() if pointwise else None


def _original(a, b, mapping, grids):
    left, right = NativeStatistics(a), NativeStatistics(b)
    same_rate = grids is not None
    # Keep read boundaries together even if decoder channel counts differ.
    size = block_frames(max(a.metadata.channels, b.metadata.channels))
    pairs = list(_reducers(a, b, mapping, pointwise=same_rate))
    support = _support(a, b, grids)
    for x, y in zip_longest(
        _native_blocks("A", a, left, size), _native_blocks("B", b, right, size)
    ):
        if same_rate and x is not None and y is not None:
            count = min(len(x), len(y))
            for i, j, samples in pairs:
                samples.update(x[:count, i], y[:count, j])

    with on_side("A"):
        full_a = left.summary(a)
    with on_side("B"):
        full_b = right.summary(b)
    differences = []
    paired = []
    for i, j, samples in pairs:
        first, second = full_a["channels"][i], full_b["channels"][j]
        indices = [first["source_index"], second["source_index"]]
        differences.append({
            "source_indices": indices,
            "peak_difference_fs": first["peak_fs"] - second["peak_fs"],
            "dc_difference_fs": first["dc_fs"] - second["dc_fs"],
            **rms_difference(first, second),
        })
        if same_rate:
            paired.append(samples.summary(indices, support, grids))
    operations = [{"op": "set_elapsed_zero", "a_frame": a.start_frame, "b_frame": b.start_frame}]
    if same_rate:
        operations.append({"op": "pair_samples", "rate_hz": a.metadata.rate_hz, "lag_frames": 0})
    return {
        "parent": "inputs",
        "operations": operations,
        "support": support,
        "full": {"a": full_a, "b": full_b, "differences": differences},
        **({"pairs": paired} if same_rate else _missing("pairs", "rate_mismatch")),
    }


def pairing_gap(grids, support):
    if grids is None:
        return "rate_mismatch"
    if not support["pair_count"]:
        empty = any(first == stop for first, stop in (grid.valid for grid in grids))
        return support.get("reason", "insufficient_filter_support" if empty else "no_overlap")
    return None


def _derived(a, b, mapping, lag, parent, operations, *, basis=None, gain=1.0, support=None):
    if support is None:
        support = overlap(a, b, lag)
    view = {"parent": parent, "operations": operations, "support": support}
    reason = pairing_gap((a, b), support)
    if reason:
        return {**view, **_missing("pairs", reason)}

    pairs = list(_reducers(a.selection, b.selection, mapping))
    first, stop = support["a"]["paired_grid_frames"]
    for x, y in paired_blocks(a, b, first, stop, lag):
        for i, j, samples in pairs:
            samples.update(x[:, i], y[:, j] if gain == 1 else y[:, j] * gain)
    pairing = {"model": support["model"]} if "model" in support else {"lag_frames": lag}
    operations.append({"op": "pair_samples", "rate_hz": a.rate, **pairing})
    view["pairs"] = [
        samples.summary(pair["source_indices"], support, (a, b), basis)
        for (_, _, samples), pair in zip(pairs, mapping, strict=True)
    ]
    return view


def _base_views(a, b, settings):
    rate = min(a.metadata.rate_hz, b.metadata.rate_hz)
    grids = (Grid(a, rate), Grid(b, rate)) if a.metadata.rate_hz == b.metadata.rate_hz else None
    views = {"original": _original(a, b, settings["pairs"], grids)}
    if grids or not settings["resample"]:
        return views, grids, "original"
    ratio = Fraction(a.metadata.rate_hz, b.metadata.rate_hz)
    if max(ratio.as_integer_ratio()) > MAX_RATE_FACTOR:
        views.update(_missing("common_rate", "unsupported_rate_ratio"))
        return views, None, "common_rate"
    grids = (Grid(a, rate, filtered=True), Grid(b, rate, filtered=True))
    operations = [{"side": side, **grid.operation} for side, grid in zip(("a", "b"), grids)]
    views["common_rate"] = _derived(*grids, settings["pairs"], 0, "original", operations)
    return views, grids, "common_rate"


def _fit_timing(grids, settings, details=None):
    references = []
    relation = {"explicit": settings["explicit_reference"]}
    for side, grid, (index, start, stop) in zip(("a", "b"), grids, settings["reference"]):
        target = grid.selection
        selection = target._source.select(start, stop, [index])
        reference = Grid(selection, grid.rate, filtered=grid.kernel is not None, origin=grid.origin)
        references.append(reference)
        first, end = max(start, target.start_frame), min(stop, target.stop_frame)
        relation[side] = {
            "source_index": index, "frames": [start, stop],
            "origin_frame": grid.origin, "valid_grid_frames": reference.valid,
            "target_overlap_frames": [first, end] if first < end else [],
            "channel_in_target": index in target.channels,
            "reuses_target_samples": first < end and index in target.channels,
            "interval_changed": (start, stop) != (target.start_frame, target.stop_frame),
        }
    if settings.get("timing_model") in ("drift", "fractional"):
        evidence = estimate_local(*references, settings, details)
    else:
        evidence = estimate(*references, settings["max_lag_frames"])
    evidence["reference"] = relation
    if "estimated_model" in evidence:
        evidence["limitations"].append(
            "Transfer assumes one stable timing relation across channels and the reported "
            "interval, including any gaps. A pilot alone cannot establish shared content."
        )
    else:
        evidence["limitations"].append(
            "Transfer assumes stable nominal clocks and a shared offset across intervals and "
            "channels. A shared pilot cannot establish common content or isolate a defect."
        )
    if any(relation[side]["reuses_target_samples"] for side in ("a", "b")):
        evidence["limitations"].append(
            "Exploratory fit reuses target samples. Alignment may conceal a timing change there."
        )
    return evidence


def _check_targets(grids, mapping, evidence, aligned):
    """Report similarity at a supported lag. Never search the target again."""
    lag = evidence["estimated_lag_frames"]
    support = aligned["support"] if aligned else overlap(*grids, lag)
    relation = evidence["reference"]
    interval_changed = any(relation[side]["interval_changed"] for side in ("a", "b"))
    reference_indices = [relation[side]["source_index"] for side in ("a", "b")]
    checks = []
    for position, pair in enumerate(mapping):
        indices = pair["source_indices"]
        channel_changed = indices != reference_indices
        if support["pair_count"] < 2:
            score = None
        elif aligned:
            score = aligned["pairs"][position]["correlation"]
        elif not interval_changed and not channel_changed:
            score = evidence["best"]["correlation"]
        else:
            columns = [g.selection.channels.index(i) for g, i in zip(grids, indices)]
            score = paired_correlation(*grids, *support["a"]["paired_grid_frames"], lag, columns)
        check = {
            "source_indices": indices, "channel_changed": channel_changed,
            "interval_changed": interval_changed, "pair_count": support["pair_count"],
            "correlation": score, "similarity": _similarity(score),
        }
        if score is None:
            check["correlation_reason"] = "too_short" if support["pair_count"] < 2 else "zero_variance"
        checks.append(check)
    evidence["targets"] = checks
    if not aligned:
        evidence["target_check_support"] = support


def _timing(views, grids, parent, settings):
    mode = settings["timing"]
    lag = settings["lag_frames"]
    grid_reason = views.get("common_rate_reason", "rate_mismatch") if grids is None else None
    if mode == "none":
        evidence = {"status": "not_requested"}
    elif mode == "supplied":
        evidence = {"status": "supplied", "supplied_lag_frames": lag}
    elif grid_reason:
        evidence = {"status": "impossible", "reasons": [grid_reason]}
    else:
        evidence = _fit_timing(grids, settings)

    if evidence["status"] == "supported":
        lag = evidence["best"]["lag_frames"]
        evidence["estimated_lag_frames"] = lag
    else:
        reason = evidence.get("reasons", [evidence["status"]])[0]
        evidence.update(_missing("estimated_lag_frames", reason))

    aligned = None
    if mode in ("none", "estimate"):
        evidence.update(_missing("applied_lag_frames", "not_requested"))
    elif grid_reason or lag is None:
        reason = grid_reason or evidence["estimated_lag_frames_reason"]
        views.update(_missing("aligned", reason))
        evidence.update(_missing("applied_lag_frames", reason))
    else:
        basis = "supplied" if mode == "supplied" else "estimated"
        operation = "assume_b_delay" if mode == "supplied" else "apply_estimated_b_delay"
        aligned = _derived(
            *grids, settings["pairs"], lag, parent,
            [{"op": operation, "lag_frames": lag, "basis": basis}], basis=basis,
        )
        views["aligned"] = aligned
        if aligned["pairs"] is None:
            evidence.update(_missing("applied_lag_frames", aligned["pairs_reason"]))
        else:
            evidence["applied_lag_frames"] = lag
    if evidence["status"] == "supported":
        _check_targets(grids, settings["pairs"], evidence, aligned)
    return evidence


def _advanced_timing(views, grids, parent, settings, details):
    if grids is None:
        reason = views.get("common_rate_reason", "rate_mismatch")
        evidence = {"status": "impossible", "reasons": [reason], **_missing("estimated_model", reason)}
    else:
        evidence = _fit_timing(grids, settings, details)
    model = evidence["estimated_model"]
    if settings["timing"] == "estimate":
        return {**evidence, **_missing("applied_model", "not_requested")}
    if model is None:
        reason = evidence["estimated_model_reason"]
        views.update(_missing("corrected", reason))
        return {**evidence, **_missing("applied_model", reason)}

    corrected = corrected_grids(grids, TimingMap.from_summary(model))
    support = corrected_support(corrected, model)
    ops = correction_operations(corrected, model)
    view = views["corrected"] = _derived(
        *corrected, settings["pairs"], 0, parent, ops, basis="estimated", support=support,
    )
    if not view["pairs"]:
        return {**evidence, **_missing("applied_model", view["pairs_reason"])}
    ref = evidence["reference"]
    channels = [ref[s]["source_index"] for s in ("a", "b")]
    evidence["targets"] = [{
        "source_indices": pair["source_indices"],
        "channel_changed": pair["source_indices"] != channels,
        "interval_changed": any(ref[s]["interval_changed"] for s in ("a", "b")),
        "transfers_outside_centers": support["transfers_outside_centers"],
        "pair_count": pair["pair_count"], "similarity": pair["similarity"],
        "correlation": pair["correlation"],
    } for pair in view["pairs"]]
    return {**evidence, "applied_model": model}


def _match_gain(views, grids, parent, settings):
    request = settings["match_gain"]
    if request is None:
        return {"status": "not_requested"}
    basis = None
    if settings["timing"] in ("align", "supplied"):
        parent = "corrected" if settings.get("timing_model") in ("fractional", "drift") else "aligned"
        basis = "estimated" if settings["timing"] == "align" else "supplied"
    view = views.get(parent)
    if not view or not view["pairs"]:
        reason = view["pairs_reason"] if view else views[f"{parent}_reason"]
        fit = _missing("factor", reason)
    else:
        if parent == "corrected":
            grids = corrected_grids(grids, TimingMap.from_summary(view["support"]["model"]))
        fit = fit_gain(*grids, view["support"], request)
    fit["parent"] = parent
    if fit["factor"] is None:
        views.update(_missing("gain_matched", fit["factor_reason"]))
        fit["status"] = "unavailable"
    else:
        fit["status"] = "applied"
        operation = {"op": "scale_b", "factor": fit["factor"], "gain_db": fit["gain_db"]}
        views["gain_matched"] = _derived(
            *grids, settings["pairs"], view["support"].get("lag_frames", 0), parent,
            [operation], basis=basis, gain=fit["factor"],
            support=view["support"] if parent == "corrected" else None,
        )
    return fit


def comparison_inputs(a, b):
    inputs = {}
    for side, view in (("a", a), ("b", b)):
        with on_side(side.upper()):
            if not isinstance(view, Selection):
                raise AudioError("invalid_selection", "Supply a selection from source.select()")
            view._source._check_open()
            inputs[side] = input_fields(view)
    return inputs


def selection_binding(fields):
    view = fields["input"]
    return [source_identity(view["source"]), view["selection"]]


def comparison_method(settings):
    model = settings.get("timing_model", "integer")
    phase = settings.get("phase_coherence", False)
    revision = 7 if model != "integer" or phase else 6
    method = {"name": "compare", **method_versions(revision), "minimum_strong_correlation": MIN_STRENGTH}
    if model != "integer":
        method["local_timing"] = {
            "revision": LOCAL_TIMING_REVISION, **timing_criteria(model, settings.get("max_drift_ppm", 0)),
        }
    if phase:
        method["phase_coherence"] = {"revision": PHASE_REVISION, **phase_criteria()}
    return method


def comparison_id(inputs, settings, method):
    if method["revision"] >= 7:
        settings = {k: v for k, v in settings.items() if k != "limit"}
    binding = [method, settings, selection_binding(inputs["a"]), selection_binding(inputs["b"])]
    encoded = json.dumps(binding, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class Comparison(Investigation):
    """Distinguish the immutable result of compare() from general local output summaries."""


@memory_guard("recording comparison")
def compare(
    a: Selection, b: Selection, *, pairs=None, timing="none", max_lag_frames=None,
    reference=None, lag_frames=None, resample=False, match_gain=None,
    timing_model="integer", max_drift_ppm=None, phase_coherence=False, details=None,
    spectrum=False, band_hz=None, window_ms=None, events=False, event_tolerance_ms=None, limit=None,
) -> Comparison:
    """Compare open selections using ordered (A, B) source channel indices.

    Only two solo selections imply a correspondence. A supplied positive
    lag pairs A with later B samples, relative to their selection starts.
    To search instead, set timing="estimate" or "align" and max_lag_frames.
    Choose timing_model="fractional" for constant sub-frame timing or
    "drift" with a positive max_drift_ppm for one common linear trend.
    Each reference is (source channel, absolute start, exclusive stop).
    Set resample=True to compare unlike rates on the lower nominal clock.
    match_gain=(i, j, first, stop) fits one positive B multiplier on that
    mapped pair and absolute A interval for a separate numerical view.
    Set spectrum=True for native spectra in a common band_hz with a
    physical window_ms (default 100 ms).
    Set phase_coherence=True to measure B relative to A on unscaled grids.
    Supply an open local_output as details for full timing windows or bins.
    Set events=True to associate native detections within event_tolerance_ms
    (default 1 ms). The display limit never restricts the search.
    """
    inputs = comparison_inputs(a, b)
    if not isinstance(resample, bool):
        raise AudioError("invalid_analysis", "resample must be a boolean")
    if not isinstance(phase_coherence, bool) or not isinstance(spectrum, bool):
        raise AudioError("invalid_analysis", "spectrum and phase_coherence must be boolean")
    mapping = _correspondence(a, b, pairs)
    settings = {
        **mapping,
        **_timing_settings(a, b, mapping["pairs"], timing, max_lag_frames, reference, lag_frames),
        **_model_settings(timing, timing_model, max_drift_ppm),
        "resample": resample,
        **_gain_settings(a, mapping["pairs"], match_gain),
        **spectrum_settings(a, b, spectrum or phase_coherence, band_hz, window_ms),
        **event_settings(events, event_tolerance_ms, limit),
    }
    advanced = timing_model != "integer"
    if phase_coherence:
        settings.update(phase_coherence=True, spectrum=spectrum, timing_model=timing_model)
    if details is not None:
        if not (advanced or phase_coherence) or not isinstance(details, LocalOutput):
            raise AudioError("invalid_analysis", "details needs local_output and advanced timing or phase_coherence")
        details._require("empty")
    method = comparison_method(settings)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            views, grids, parent = _base_views(a, b, settings)
            if advanced:
                timing_result = _advanced_timing(views, grids, parent, settings, details)
            else:
                timing_result = _timing(views, grids, parent, settings)
            gain_result = _match_gain(views, grids, parent, settings)
            spectral_result = compare_spectra(a, b, views, settings)
            event_result = compare_events(a, b, views, settings)
            if phase_coherence:
                phase = phase_comparison(grids, parent, views, settings, timing_result, details)
    except ArithmeticError as exc:
        raise AudioError("analysis_failed", f"Cannot represent A/B measurements: {exc}") from exc
    limitations = []
    if advanced:
        limitations.append(
            "Corrected rows use A time. Coverage and usable bandwidth can shrink. Compare "
            "residuals on equivalent support before attributing a reduction to timing."
        )
    if views.get("common_rate"):
        limitations.append(
            "Nominal positions round outward for frame coverage. Filter footprints are wider. "
            "A filtered peak cannot establish an exact onset. Filter mismatch, sub-frame "
            "timing and clock error can contribute to residuals. Compare levels on like support."
        )
    summary = {
        "comparison_id": comparison_id(inputs, settings, method),
        "inputs": inputs,
        "method": method,
        "settings": settings,
        "units": {
            "frames": "absolute half-open source intervals",
            "grid_frames": ("Corrected row k on A maps to B offset_frames + rate_ratio * k"
                            if advanced else "half-open from each selection start, B row = A row + lag_frames"),
            "ratios": "[numerator, denominator]",
            "amplitude": "linear FS, absolute sample peak, RMS including DC, signed mean",
            "level": "20 log10(amplitude / 1 FS) dBFS",
            "differences": "A minus B, RMS levels in dB, sample residual in FS",
            "correlation": "dimensionless mean-centred Pearson coefficient",
        },
        "timing": timing_result,
        "gain": gain_result,
        "spectrum": spectral_result,
        "events": event_result,
        **({"phase_coherence": phase} if phase_coherence else {}),
        "views": views,
        "limitations": [
            "Selection starts define elapsed zero. Synchrony and common content are unverified.",
            "Supplied timing is conditional on the caller's assumption. File offsets do not "
            "measure physical latency or establish a shared clock.",
            "Full selections can include unmatched material. Limit counts cannot prove clipping.",
            "Correlation alone cannot establish polarity. Cancellation cannot establish "
            "bit identity, audibility or cause.",
            *limitations,
        ],
    }
    if details is not None:
        return Comparison(details.finish(summary).payload)
    return Comparison(strict_json(summary))
