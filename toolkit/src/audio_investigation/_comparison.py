"""Comparison of independently selected original recording channels."""

from collections.abc import Sequence
from contextlib import contextmanager
from fractions import Fraction
import hashlib
from itertools import zip_longest
import json

import numpy as np

from ._comparison_grid import Grid, overlap
from ._formats import AudioError
from ._levels import Power, _level, _missing
from ._processing import MAX_RATE_FACTOR
from ._results import (
    Investigation, input_fields, integer_setting, memory_guard, method_versions, strict_json,
)
from ._selection import Selection, block_frames
from ._statistics import Correlations, NativeStatistics, rms_difference


@contextmanager
def _side(name):
    try:
        yield
    except AudioError as exc:
        raise AudioError(exc.code, f"{name}: {exc.message}") from exc
    except ArithmeticError as exc:
        raise AudioError("analysis_failed", f"{name}: cannot represent measurements: {exc}") from exc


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

    def summary(self, indices, support, grids):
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
            extremum = {"signed_fs": self.signed_peak}
            for side, grid in zip(("a", "b"), grids, strict=True):
                row = support[side]["paired_grid_frames"][0] + self.peak_row
                span = grid.interval(row, row + 1)
                extremum[f"{side}_frames"] = span.pop("frames")
                if grid.kernel is not None:
                    extremum[f"{side}_map"] = {"grid_frame": row, **span}
            residual["extremum"] = extremum
        return {
            **pair,
            "pair_count": self.count,
            "a": channels[0],
            "b": channels[1],
            "residual": residual,
            **_missing("polarity", pair.get("correlation_reason", "timing_unverified")),
        }


def _native_blocks(side, selection, statistics, size):
    with _side(side):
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

    with _side("A"):
        full_a = left.summary(a)
    with _side("B"):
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


def _derived(a, b, mapping, lag, parent, operations):
    support = overlap(a, b, lag)
    view = {"parent": parent, "operations": operations, "support": support}
    if not support["pair_count"]:
        empty = any(first == stop for first, stop in (a.valid, b.valid))
        reason = "insufficient_filter_support" if empty else "no_overlap"
        return {**view, **_missing("pairs", reason)}

    pairs = list(_reducers(a.selection, b.selection, mapping))
    size = min(a.block_size, b.block_size)
    first, stop = support["a"]["paired_grid_frames"]
    for start in range(first, stop, size):
        end = min(start + size, stop)
        with _side("A"):
            x = a.read(start, end)
        with _side("B"):
            y = b.read(start + lag, end + lag)
        for i, j, samples in pairs:
            samples.update(x[:, i], y[:, j])
    operations.append({"op": "pair_samples", "rate_hz": a.rate, "lag_frames": lag})
    view["pairs"] = [
        samples.summary(pair["source_indices"], support, (a, b))
        for (_, _, samples), pair in zip(pairs, mapping, strict=True)
    ]
    return view


def _views(a, b, settings):
    mapping = settings["pairs"]
    lag = settings["lag_frames"]
    rate = min(a.metadata.rate_hz, b.metadata.rate_hz)
    grids = (Grid(a, rate), Grid(b, rate)) if a.metadata.rate_hz == b.metadata.rate_hz else None
    views = {"original": _original(a, b, mapping, grids)}
    parent = "original"
    if grids is None:
        if not settings["resample"]:
            if lag is not None:
                views.update(_missing("aligned", "rate_mismatch"))
            return views
        ratio = Fraction(a.metadata.rate_hz, b.metadata.rate_hz)
        if max(ratio.as_integer_ratio()) > MAX_RATE_FACTOR:
            views.update(_missing("common_rate", "unsupported_rate_ratio"))
            if lag is not None:
                views.update(_missing("aligned", "unsupported_rate_ratio"))
            return views
        grids = (Grid(a, rate, filtered=True), Grid(b, rate, filtered=True))
        operations = [{"side": side, **grid.operation} for side, grid in zip(("a", "b"), grids)]
        views["common_rate"] = _derived(*grids, mapping, 0, parent, operations)
        parent = "common_rate"
    if lag is not None:
        views["aligned"] = _derived(
            *grids, mapping, lag, parent,
            [{"op": "assume_b_delay", "lag_frames": lag, "basis": "supplied"}],
        )
    return views


def _comparison_id(inputs, settings, method):
    # Bind the interpretation and crop as well as the bytes. Paths are locators.
    binding = [method, settings]
    for side in ("a", "b"):
        view = inputs[side]["input"]
        source = view["source"].copy()
        del source["path"]
        binding.append([source, view["selection"]])
    encoded = json.dumps(binding, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


@memory_guard("recording comparison")
def compare(
    a: Selection, b: Selection, *, pairs=None, lag_frames=None, resample=False,
) -> Investigation:
    """Compare open selections using ordered (A, B) source channel indices.

    Only two solo selections imply a correspondence. A supplied positive
    lag pairs A with later B samples, relative to their selection starts.
    Set resample=True to compare unlike rates on the lower nominal clock.
    """
    inputs = {}
    for side, view in (("a", a), ("b", b)):
        with _side(side.upper()):
            if not isinstance(view, Selection):
                raise AudioError("invalid_selection", "Supply a selection from source.select()")
            view._source._check_open()
            inputs[side] = input_fields(view)
    if lag_frames is not None:
        lag_frames = integer_setting(lag_frames, "lag_frames", minimum=None)
    if not isinstance(resample, bool):
        raise AudioError("invalid_analysis", "resample must be a boolean")
    settings = {
        **_correspondence(a, b, pairs),
        "timing": "none" if lag_frames is None else "supplied",
        "lag_frames": lag_frames,
        "resample": resample,
        "match_gain": None,
        "match_gain_reason": "not_requested",
    }
    method = {"name": "compare", **method_versions(2)}
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            views = _views(a, b, settings)
    except ArithmeticError as exc:
        raise AudioError("analysis_failed", f"Cannot represent A/B measurements: {exc}") from exc
    limitations = []
    if views.get("common_rate"):
        limitations.append(
            "Nominal positions round outward for frame coverage. Filter footprints are wider. "
            "A filtered peak cannot establish an exact onset. Filter mismatch, sub-frame "
            "timing and clock error can contribute to residuals. Compare levels on like support."
        )
    return Investigation(strict_json({
        "comparison_id": _comparison_id(inputs, settings, method),
        "inputs": inputs,
        "method": method,
        "settings": settings,
        "units": {
            "frames": "absolute half-open source intervals",
            "grid_frames": "half-open from each selection start, B row = A row + lag_frames",
            "ratios": "[numerator, denominator]",
            "amplitude": "linear FS, absolute sample peak, RMS including DC, signed mean",
            "level": "20 log10(amplitude / 1 FS) dBFS",
            "differences": "A minus B, RMS levels in dB, sample residual in FS",
            "correlation": "dimensionless mean-centred Pearson coefficient",
        },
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
    }))
