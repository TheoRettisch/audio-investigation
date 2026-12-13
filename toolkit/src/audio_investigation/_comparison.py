"""Comparison of independently selected original recording channels."""

from collections.abc import Sequence
from contextlib import contextmanager
from fractions import Fraction
import hashlib
from itertools import zip_longest
import json

import numpy as np

from ._formats import AudioError
from ._levels import Power, _level, _missing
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

    def summary(self, indices, a, b):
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
            first = a.start_frame + self.peak_row
            second = b.start_frame + self.peak_row
            residual["extremum"] = {
                "signed_fs": self.signed_peak,
                "a_frames": [first, first + 1],
                "b_frames": [second, second + 1],
            }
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


def _support(a, b):
    duration_a = Fraction(a.frame_count, a.metadata.rate_hz)
    duration_b = Fraction(b.frame_count, b.metadata.rate_hz)
    shared = min(duration_a, duration_b)
    support = {
        "equal_duration": duration_a == duration_b,
        "shared_duration_seconds": float(shared),
        "shared_duration_seconds_ratio": shared.as_integer_ratio(),
    }
    for side, view in (("a", a), ("b", b)):
        rate = view.metadata.rate_hz
        stop = view.start_frame + shared * rate
        # A shared elapsed boundary can fall between frames on the other clock.
        extent = {
            "rate_hz": rate,
            "selection_frames": [view.start_frame, view.stop_frame],
            "shared_stop_frame_ratio": stop.as_integer_ratio(),
            "unmatched_suffix_seconds": float((view.stop_frame - stop) / rate),
        }
        if a.metadata.rate_hz == b.metadata.rate_hz:
            extent["paired_frames"] = [view.start_frame, int(stop)]
            extent["unmatched_suffix_frames"] = [int(stop), view.stop_frame]
        support[side] = extent
    return support


def _original(a, b, mapping):
    left, right = NativeStatistics(a), NativeStatistics(b)
    same_rate = a.metadata.rate_hz == b.metadata.rate_hz
    # Keep read boundaries together even if decoder channel counts differ.
    size = block_frames(max(a.metadata.channels, b.metadata.channels))
    columns = [{index: i for i, index in enumerate(view.channels)} for view in (a, b)]
    pairs = []
    for pair in mapping:
        i, j = pair["source_indices"]
        pairs.append((columns[0][i], columns[1][j], _PairedSamples() if same_rate else None))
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
            paired.append(samples.summary(indices, a, b))
    operations = [{"op": "set_elapsed_zero", "a_frame": a.start_frame, "b_frame": b.start_frame}]
    if same_rate:
        operations.append({"op": "pair_samples", "rate_hz": a.metadata.rate_hz, "lag_frames": 0})
    return {
        "parent": "inputs",
        "operations": operations,
        "support": _support(a, b),
        "full": {"a": full_a, "b": full_b, "differences": differences},
        **({"pairs": paired} if same_rate else _missing("pairs", "rate_mismatch")),
    }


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
def compare(a: Selection, b: Selection, *, pairs=None) -> Investigation:
    """Compare open selections using ordered (A, B) source channel indices.

    Only two solo selections imply a correspondence.
    """
    inputs = {}
    for side, view in (("a", a), ("b", b)):
        with _side(side.upper()):
            if not isinstance(view, Selection):
                raise AudioError("invalid_selection", "Supply a selection from source.select()")
            view._source._check_open()
            inputs[side] = input_fields(view)
    settings = {
        **_correspondence(a, b, pairs),
        "timing": "none",
        "resample": False,
        "match_gain": None,
        "match_gain_reason": "not_requested",
    }
    method = {"name": "compare", **method_versions(1)}
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            original = _original(a, b, settings["pairs"])
    except ArithmeticError as exc:
        raise AudioError("analysis_failed", f"Cannot represent A/B measurements: {exc}") from exc
    return Investigation(strict_json({
        "comparison_id": _comparison_id(inputs, settings, method),
        "inputs": inputs,
        "method": method,
        "settings": settings,
        "units": {
            "frames": "absolute half-open source intervals",
            "ratios": "[numerator, denominator]",
            "amplitude": "linear FS, absolute sample peak, RMS including DC, signed mean",
            "level": "20 log10(amplitude / 1 FS) dBFS",
            "differences": "A minus B, RMS levels in dB, sample residual in FS",
            "correlation": "dimensionless mean-centred Pearson coefficient",
        },
        "views": {"original": original},
        "limitations": [
            "Selection starts define elapsed zero. Synchrony and common content are unverified.",
            "Full selections can include unmatched material. Limit counts cannot prove clipping.",
            "Correlation alone cannot establish polarity. Cancellation cannot establish "
            "bit identity, audibility or cause.",
        ],
    }))
