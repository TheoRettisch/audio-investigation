"""Local signed delay searches and a single, independently screened timing fit."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache
import json
import math
import tempfile

import numpy as np

from ._alignment import MIN_STRENGTH, _MARGIN, _TOL, _peaks, _reference_rows
from ._comparison_grid import on_side
from ._correction import RADIUS, TimingMap, base_rows, taps
from ._formats import AudioError
from ._levels import _missing
from ._results import strict_json


LOCAL_TIMING_REVISION = 2
_PHASES = 64
_SCATTER = 0.15
_MIN_ROWS = 128
_PREVIEW = 10


def timing_criteria(kind, bound):
    drift = kind == "drift"
    return {
        "provisional": True, "minimum_rows": _MIN_ROWS, "minimum_strength": MIN_STRENGTH,
        "competing_margin": _MARGIN, "maximum_width_frames": 1, "tie_tolerance": _TOL,
        "maximum_residual_frames": _SCATTER, "minimum_supported_fraction": [2, 3],
        "minimum_supported_windows": 6 if drift else 3, "minimum_per_third": 1,
        "require_same_sign": True, "exclude_competitive_endpoints": True,
        "boundary_veto": True, "check_all_strong_ambiguities": True,
        "maximum_jump": "declared rate change plus 0.15 frame",
        "minimum_span_seconds": 1 if drift else 0, "max_drift_ppm": bound,
        "minimum_drift_excursion": "max(0.25 frame, 4 times RMS scatter)" if drift else None,
        "interpolation": "unit-rate centered Kaiser sinc, radius 64, beta 9, pass to 85% Nyquist",
    }


@lru_cache(maxsize=1)
def _bank():
    return taps(np.arange(-RADIUS, RADIUS + 1) - np.arange(_PHASES)[:, None] / _PHASES)


def _samples(grid, start, stop):
    """Check variation on the native footprint before nominal filtering."""
    if grid.kernel is not None:
        first, end = grid.footprint(start, stop)
        native = grid.selection._linear(grid.selection._values(first, end - first))
        if native.min() == native.max():
            return None
    samples = _reference_rows(grid, start, stop)
    if samples.min() == samples.max():
        return None
    samples = np.ldexp(samples, -math.frexp(float(np.max(np.abs(samples))))[1])
    return samples - samples.mean()


def _scores(x, y, limit):
    """Correlate 64 filtered phases at integer offsets, then interleave by lag.

    Circular convolution is used only on the valid interior. Each comparison
    uses the same A rows and a separately centered B window of equal size.
    """
    from scipy.fft import irfft, next_fast_len, rfft

    bank = _bank()
    x = np.correlate(x, bank[0], mode="valid")
    x -= x.mean()
    n = len(x)
    norm = np.linalg.norm(x)
    if not norm:
        return np.full(2 * limit * _PHASES + 1, np.nan)
    x /= norm
    size = next_fast_len(len(y), real=True)
    filtered = irfft(rfft(y, size) * rfft(bank, size).conj(), size)[:, :n + 2 * limit]
    products = irfft(rfft(filtered, size) * rfft(x, size).conj(), size)[:, :2 * limit + 1]

    def sums(values):
        starts = np.pad(values[:, :2 * limit].cumsum(axis=1), ((0, 0), (1, 0)))
        ends = np.pad(values[:, n:].cumsum(axis=1), ((0, 0), (1, 0)))
        return values[:, :n].sum(axis=1, keepdims=True) + ends - starts

    powers = sums(filtered ** 2)
    variance = powers - sums(filtered) ** 2 / n
    stable = variance > 1e-7 * powers.max()
    table = np.full_like(products, np.nan)
    table[stable] = products[stable] / np.sqrt(variance[stable])
    scores = table.T.flatten()[:2 * limit * _PHASES + 1]

    def recheck(indices):
        for i in indices:
            lag, phase = divmod(int(i), _PHASES)
            z = filtered[phase, lag:lag + n]
            centered = z - z.mean()
            length = np.linalg.norm(centered)
            scores[i] = np.clip(x @ centered / length, -1, 1) if length else np.nan

    recheck(np.flatnonzero(~np.isfinite(scores) | (np.abs(scores) > 1)))
    if np.isfinite(scores).any():
        strength = np.abs(scores)
        gap = np.nanmax(strength) - strength
        close = ((gap < 1e-7) | (np.abs(gap - _MARGIN) < 1e-7)
                 | (np.abs(strength - MIN_STRENGTH) < 1e-7))
        close[_peaks(scores)[:5]] = True
        recheck(np.flatnonzero(close))
    return scores


def _span(grid, first, stop, lag=0):
    clock = TimingMap(Fraction(lag))
    span = grid.interval(clock(first), clock(stop))
    span["filter_frames"] = grid.footprint(*base_rows(clock, first, stop))
    return span


def _summits(scores, peaks):
    """Combine contiguous tied points of one sign, leaving separated summits intact."""
    taken = np.zeros(len(scores), dtype=bool)
    # Break numerical ties in lag order for reproducible previews.
    tied = np.abs(scores[peaks]) >= abs(scores[peaks[0]]) - _TOL
    peaks[tied] = np.sort(peaks[tied])
    for index in peaks:
        if taken[index]:
            continue
        lo = hi = int(index)
        value = scores[lo]
        while lo and abs(scores[lo - 1] - value) <= _TOL:
            lo -= 1
        while hi + 1 < len(scores) and abs(scores[hi + 1] - value) <= _TOL:
            hi += 1
        taken[lo:hi + 1] = True
        yield lo, hi, float(value)


def search(a, b, first, n, limit):
    stop = first + n
    center = first + (n - 1) / 2
    record = {
        "a_grid_frames": [first, stop], "center_grid_frame": center,
        "center_seconds": center / a.rate, "pair_count": n,
        "a": _span(a, first, stop), "b_search": _span(b, first - limit, stop + limit),
    }
    with on_side("A reference"):
        x = _samples(a, first - RADIUS, stop + RADIUS)
    with on_side("B reference"):
        y = _samples(b, first - limit - RADIUS, stop + limit + RADIUS)
    scores = _scores(x, y, limit) if x is not None and y is not None else np.array([])
    peaks = _peaks(scores)
    record["eligible_lags"] = int(np.isfinite(scores).sum())
    if not len(peaks):
        return {**record, "status": "impossible", "reasons": ["zero_variance"],
                **_missing("best", "zero_variance"), "alternatives": [], "omitted_peaks": 0}

    def lag(i):
        return i / _PHASES - limit

    strongest = float(abs(scores[peaks[0]]))
    near = np.abs(scores) >= strongest - _MARGIN - _TOL
    candidates = []
    competing = boundary = False
    count = 0
    for low, high, value in _summits(scores, peaks):
        edge = low == 0 or high == len(scores) - 1
        if near[low]:
            competing |= count > 0
            boundary |= edge and abs(value) >= MIN_STRENGTH
        count += 1
        if count <= 5:
            delay = lag((low + high) / 2)
            candidates.append({
                "lag_frames": delay, "correlation": value, "at_boundary": edge,
                "summit_width_frames": (high - low) / _PHASES,
                "strength_gap": strongest - abs(value),
                "separation_frames": abs(delay - candidates[0]["lag_frames"]) if candidates else 0,
                "b": _span(b, first, stop, delay),
            })
    best = candidates[0]
    lo = hi = int(peaks[0])
    same = near & (np.signbit(scores) == np.signbit(best["correlation"]))
    while lo and same[lo - 1]:
        lo -= 1
    while hi + 1 < len(scores) and same[hi + 1]:
        hi += 1
    width = (hi - lo) / _PHASES
    reasons = []
    if competing:
        reasons.append("competing_peaks")
    if width > 1:
        reasons.append("broad_peak")
    status = "ambiguous" if reasons else "supported"
    if strongest < MIN_STRENGTH:
        reasons.append("weak_correlation")
        status = "unreliable"
    elif near[0] or near[-1]:
        # A clipped shoulder cannot supply a delay, but can still rule out
        # the fit. Only a strong endpoint maximum vetoes it unconditionally.
        reasons.append("search_boundary")
        record["boundary_veto"] = bool(boundary)
        record["competitive_endpoints"] = [
            {"lag_frames": lag(i), "correlation": float(scores[i])}
            for i in (0, len(scores) - 1) if near[i]
        ]
        if status == "supported":
            status = "unreliable" if boundary else "ambiguous"
    if status == "ambiguous":
        # Private replay data only. Do not decide compatibility from the preview.
        record["_plausible"] = [(lag(int(i)), float(scores[i])) for i in np.flatnonzero(near)]
    return {
        **record, "status": status, "reasons": reasons, "best": best,
        "alternatives": candidates[1:], "omitted_peaks": count - len(candidates),
        "near_peak_lags_inclusive": [lag(lo), lag(hi)], "near_peak_width_frames": width,
    }


class _Fit:
    """Exact sufficient sums on the half-row and 1/128-row lattices."""

    def __init__(self):
        self.n = self.x = self.y = self.xx = self.xy = 0

    def add(self, center, lag):
        x, y = Fraction(center), Fraction(lag)
        self.n += 1
        self.x += x
        self.y += y
        self.xx += x * x
        self.xy += x * y

    def coefficients(self, drift):
        if self.n < (2 if drift else 1):
            return None
        slope = (self.n * self.xy - self.x * self.y) / (self.n * self.xx - self.x ** 2) if drift else 0
        return float((self.y - slope * self.x) / self.n), float(1_000_000 * slope)


def _model(offset, ppm, kind, a, b, span):
    clock = TimingMap.from_fit(offset, ppm)
    return {
        "kind": kind, **clock.summary(a.rate), **clock.file_times(a, b),
        "supported_centers_grid_frames": span,
        "endpoint_lags_frames": [offset + x * ppm / 1e6 for x in span],
        "precision": "offset and ppm rounded once to binary64, then mapped as exact ratios",
    }


def _ambiguity(record, prediction, sign):
    plausible = record.pop("_plausible")
    nearest = []
    compatible = False
    for polarity in (sign, -sign):
        choices = [(abs(d - prediction), d, score) for d, score in plausible if score * polarity > 0]
        if choices:
            error, lag, score = min(choices)
            nearest.append({"lag_frames": lag, "correlation": score, "distance_frames": error})
            if polarity == sign and error <= _SCATTER:
                compatible = True
    record.update(compatible=compatible, nearest_plausible=nearest, predicted_polarity=sign)
    return compatible


def _replay(stream, fit, limit, bound, details):
    stream.seek(0)
    windows = []
    previous = None
    reasons = []
    squared = count = 0
    worst = conflict = ambiguity = None
    gap_count = 0
    gaps = []
    for line in stream:
        record = json.loads(line)
        center = record["center_grid_frame"]
        failures = []
        if record.get("boundary_veto"):
            failures.append("search_boundary")
        if fit:
            prediction = fit["offset_frames"] + fit["drift_ppm"] * center / 1e6
            record["predicted_lag_frames"] = prediction
            first, last = fit["supported_centers_grid_frames"]
            if not record["used"] and first < center < last:
                record["interpolated_gap"] = True
                gap_count += 1
                if len(gaps) < _PREVIEW:
                    gaps.append(record["a_grid_frames"])
            if record["status"] == "supported":
                best = record["best"]
                delta = best["lag_frames"] - prediction
                record["residual_frames"] = delta
                count += 1
                squared += delta * delta
                if worst is None or abs(delta) > abs(worst["residual_frames"]):
                    worst = record
                if best["correlation"] * fit["polarity"] < 0:
                    failures.append("inconsistent_polarity")
                if abs(delta) > _SCATTER:
                    failures.append("excess_residual")
                if previous:
                    elapsed = center - previous[0]
                    jump = best["lag_frames"] - previous[1]
                    if abs(jump) > _SCATTER + bound * elapsed / 1e6:
                        record["jump_frames"] = jump
                        failures.append("delay_jump")
                previous = center, best["lag_frames"]
            elif record["status"] == "ambiguous":
                if not _ambiguity(record, prediction, fit["polarity"]):
                    failures.append("incompatible_ambiguity")
                    ambiguity = ambiguity or record
        record.pop("_plausible", None)
        record["conflicts"] = failures
        if failures:
            conflict = conflict or record
            reasons.extend(reason for reason in failures if reason not in reasons)
        if record["index"] < _PREVIEW:
            windows.append(record)
        if details:
            details.record({"type": "timing_window", **record})
    if fit:
        fit["interpolated_gaps"] = {
            "window_count": gap_count, "a_grid_frames": gaps, "omitted": gap_count - len(gaps),
        }
        fit["rms_residual_frames"] = math.sqrt(squared / count)
        fit["worst_window"] = worst
        fit["worst_residual_frames"] = abs(worst["residual_frames"])
        if max(map(abs, fit["endpoint_lags_frames"])) >= limit:
            reasons.append("predicted_search_boundary")
        if abs(fit["drift_ppm"]) > bound:
            reasons.append("drift_bound_exceeded")
        if fit["kind"] == "drift":
            left, right = fit["endpoint_lags_frames"]
            fit["minimum_excursion_frames"] = max(.25, 4 * fit["rms_residual_frames"])
            if abs(right - left) < fit["minimum_excursion_frames"]:
                reasons.append("unresolved_drift")
    return windows, {
        "first_conflict": conflict, "first_incompatible_ambiguity": ambiguity, "reasons": reasons,
    }


def _measure(a, b, kind, limit, bound, details, stream):
    drift = kind == "drift"
    n = (a.rate + 12) // 25
    if drift:
        n = min(n, math.floor(Fraction(250000) / Fraction(bound)))
    start = max(a.valid[0], b.valid[0] + limit) + RADIUS
    end = min(a.valid[1], b.valid[1] - limit) - RADIUS
    count = max(0, end - start) // n if n >= _MIN_ROWS else 0
    evidence = {
        "method": "absolute signed Pearson on nonoverlapping filtered windows, equal-weight fit",
        "revision": LOCAL_TIMING_REVISION, "grid_rate_hz": a.rate, "search_lags_inclusive": [-limit, limit],
        "resolution_frames": 1 / _PHASES, "resolution_seconds": 1 / (_PHASES * a.rate),
        "window_frames": n, "window_count": count,
        "interior_a_grid_frames": [start, end] if end > start else [],
        "unexamined_tail_frames": max(0, end - start - count * n),
        "omitted_windows": max(0, count - _PREVIEW),
        "criteria": timing_criteria(kind, bound),
        "limitations": [
            "Provisional screens are not probabilities. Lag spacing and fit sensitivity are not "
            "accuracy bounds. A common echo or biased pilot can affect every window.",
            "Only supported centers constrain timing. Predictions across excluded windows are "
            "interpolations within the span. Unresolved drift requires a separate fractional request.",
        ],
    }
    for side, grid, margin in (("a", a, 0), ("b", b, limit)):
        evidence[f"{side}_coverage"] = {
            "valid_grid_frames": grid.valid,
            "examined_grid_frames": [start - margin, start + count * n + margin] if count else [],
            "excluded_prefix_rows": start - margin - grid.valid[0] if count else None,
            "excluded_suffix_rows": grid.valid[1] - (start + count * n + margin) if count else None,
            "conversion": grid.operation if grid.kernel is not None else None,
        }
    fits = [_Fit() for _ in range(4)]
    counts = Counter()
    boundary_count = 0
    thirds = [{"used": 0, "excluded": 0} for _ in range(3)]
    span = []
    polarity = None
    for index in range(count):
        record = search(a, b, start + index * n, n, limit)
        center = record["center_grid_frame"]
        third = int(3 * (Fraction(center) - a.start) // (a.end - a.start))
        record.update(index=index, third=third, used=record["status"] == "supported")
        counts[record["status"]] += 1
        boundary_count += "search_boundary" in record["reasons"]
        thirds[third]["used" if record["used"] else "excluded"] += 1
        if record["used"]:
            if not span:
                span = [center, center]
                polarity = 1 if record["best"]["correlation"] > 0 else -1
            span[1] = center
            for omitted, fit in enumerate(fits):
                if omitted != third:
                    fit.add(center, record["best"]["lag_frames"])
        stream.write(strict_json(record) + "\n")

    used = counts["supported"]
    coefficients = fits[-1].coefficients(drift)
    fit = None
    if coefficients:
        fit = _model(*coefficients, kind, a, b, span)
        fit.update(polarity=polarity, span_seconds=(span[1] - span[0]) / a.rate, sensitivity=[])
        for third, partial in enumerate(fits[:3]):
            values = partial.coefficients(drift)
            if not values:
                change = _missing("refit", "insufficient_centers")
            else:
                refit = _model(*values, kind, a, b, span)
                change = {
                    "refit": refit, "rate_change_ppm": values[1] - fit["drift_ppm"],
                    "endpoint_change_frames": [x - y for x, y in zip(
                        refit["endpoint_lags_frames"], fit["endpoint_lags_frames"])],
                }
            fit["sensitivity"].append({"omitted_third": third, **change})

    windows, decision = _replay(stream, fit, limit, bound, details)
    reasons = decision["reasons"]
    if n < _MIN_ROWS:
        reasons.append("window_too_short")
    if not count:
        reasons.append("insufficient_search_support")
    elif counts["impossible"] == count:
        reasons.append("zero_variance")
    elif not used and boundary_count and not reasons:
        reasons.append("search_boundary")
    elif not used and not reasons:
        reasons.append("competing_peaks" if counts["ambiguous"] else "weak_correlation")
    if used < (6 if drift else 3) or 3 * used < 2 * count:
        reasons.append("insufficient_replication")
    if not all(t["used"] for t in thirds):
        reasons.append("insufficient_third_support")
    if drift and (not fit or fit["span_seconds"] < 1):
        reasons.append("insufficient_drift_span")
    status = "supported"
    if reasons:
        if counts["impossible"] == count or count < (6 if drift else 3):
            status = "impossible"
        elif counts["ambiguous"] and not any(r in reasons for r in (
                "incompatible_ambiguity", "excess_residual", "delay_jump", "inconsistent_polarity")):
            status = "ambiguous"
        else:
            status = "unreliable"
    return {
        **evidence, **decision, "windows": windows, "status_counts": counts,
        "used_windows": used, "boundary_windows": boundary_count,
        "thirds": thirds, "fit": fit, "status": status,
        **({"estimated_model": _model(*coefficients, kind, a, b, span)}
           if status == "supported" else _missing("estimated_model", reasons[0])),
    }


def estimate_local(a, b, settings, details=None):
    try:
        with tempfile.TemporaryFile(mode="w+t", dir="/tmp") as stream:
            return _measure(a, b, settings["timing_model"], settings["max_lag_frames"],
                            settings.get("max_drift_ppm", 0), details, stream)
    except OSError as exc:
        raise AudioError("io_error", f"Cannot stream local timing evidence: {exc}") from exc
