"""One fixed delay, screened on a named reference on the target clocks."""

import math

import numpy as np

from ._comparison_grid import on_side, overlap, paired_blocks
from ._levels import _missing
from ._statistics import Correlations


MIN_STRENGTH = 0.80
_MIN_PAIRS = 64
_MARGIN = 0.05
_MAX_WIDTH = 3
_MIN_REGIONS = 2
_MAX_DEVIATION = 1
_PEAK_LIMIT = 5
# Resolve small numerical differences conservatively after direct remeasurement.
_TOL = 1e-12
_RECHECK_BATCH = 64
_FLOAT = np.finfo(float)


def _native_range(selection):
    low, high = math.inf, -math.inf
    for _, values in selection._blocks():
        low = min(low, float(values.min()))
        high = max(high, float(values.max()))
    return low, high


def _reference_rows(grid, start, stop):
    values = np.empty(stop - start)
    for row in range(start, stop, grid.block_size):
        end = min(row + grid.block_size, stop)
        values[row - start:end - start] = grid.read(row, end)[:, 0]
    return values


def _centred(grid, start, stop, bounds, extrema):
    """Scale before centring, preserving small variations around a large DC."""
    low, high = bounds
    exponent = math.frexp(max(abs(low), abs(high)))[1]
    centre = (math.ldexp(low, -exponent) + math.ldexp(high, -exponent)) / 2
    values = _reference_rows(grid, start, stop)
    extrema[0] = min(extrema[0], float(values.min()))
    extrema[1] = max(extrema[1], float(values.max()))
    return np.ldexp(values, -exponent) - centre


def _sums(values, starts, stops):
    prefix = np.empty(len(values) + 1, dtype=np.longdouble)
    prefix[0] = 0
    np.cumsum(values, dtype=prefix.dtype, out=prefix[1:])
    return prefix[stops] - prefix[starts]


class _PairMoments(Correlations):
    """Keep Power's per-channel scaling without computing unused levels."""

    def __init__(self):
        super().__init__(2)
        self.peak = np.zeros(2)
        self.exponent = np.zeros(2, dtype=int)

    def add(self, x, y, count):
        self.peak = np.maximum(self.peak, [np.abs(x).max(), np.abs(y).max()])
        exponent = np.frexp(self.peak)[1]
        # Scale straight into contiguous columns. Shift samples individually
        # if the multiplier itself would be subnormal or overflow.
        pair = np.empty((len(x), 2), order="F")
        for i, samples in enumerate((x, y)):
            shift = -int(exponent[i])
            if _FLOAT.minexp <= shift < _FLOAT.maxexp:
                np.multiply(samples, math.ldexp(1.0, shift), out=pair[:, i])
            else:
                np.ldexp(samples, shift, out=pair[:, i])
        self.update(pair, self.exponent - exponent, count)
        self.exponent = exponent


def paired_correlation(a, b, first, stop, lag, columns=(0, 0)):
    """Measure one lag with centred paired moments on just its own support."""
    moments = _PairMoments()
    count = 0
    for x, y in paired_blocks(a, b, first, stop, lag):
        moments.add(x[:, columns[0]], y[:, columns[1]], count)
        count += len(x)
    return moments.coefficient(1)


def _blocks_at(grid, rows, lengths):
    """Share a reference read across overlapping blocks, keeping each slice exact."""
    first = int(rows.min())
    values = _reference_rows(grid, first, int((rows + lengths).max()))
    return [values[i:i + n] for i, n in zip(rows - first, lengths)]


def _direct_scores(a, b, lags, starts, ends):
    """Remeasure nearby lags with independent centred moments and scales."""
    size = min(a.block_size, b.block_size)
    counts = ends - starts
    moments = [_PairMoments() for _ in lags]
    # Advance from each lag's own start, as in paired_blocks. Changing
    # the reduction boundaries can reorder nearly tied peaks.
    for offset in range(0, int(counts.max()), size):
        active = np.flatnonzero(counts > offset)
        rows = starts[active] + offset
        lengths = np.minimum(counts[active] - offset, size)
        with on_side("A"):
            x = _blocks_at(a, rows, lengths)
        with on_side("B"):
            y = _blocks_at(b, rows + lags[active], lengths)
        for i, left, right in zip(active, x, y):
            moments[i].add(left, right, offset)
    return [m.coefficient(1) for m in moments]


def _scores(a, b, bounds, lags, starts, ends):
    """Linear cross-products and four marginal sums on each lag's real rows."""
    from scipy.signal import correlate

    sx, sy, xx, yy, xy = np.zeros((5, len(lags)), dtype=np.longdouble)
    size = min(a.block_size, b.block_size)
    # Keep unmatched high-energy edges out of the FFT as well as the sums.
    first, stop = int(starts.min()), int(ends.max())
    range_a, range_b = [math.inf, -math.inf], [math.inf, -math.inf]
    for row in range(first, stop, size):
        end = min(row + size, stop)
        # Read the B halo once per A tile. Only intersecting lags contribute.
        left = max(b.valid[0], row + int(lags[0]))
        right = min(b.valid[1], end + int(lags[-1]))
        if right <= left:
            continue
        with on_side("A reference"):
            x = _centred(a, row, end, bounds[0], range_a)
        with on_side("B reference"):
            y = _centred(b, left, right, bounds[1], range_b)
        use = (starts < end) & (ends > row)
        lo, hi = np.maximum(starts[use], row), np.minimum(ends[use], end)
        i, j = lo - row, hi - row
        p, q = lo + lags[use] - left, hi + lags[use] - left
        sx[use] += _sums(x, i, j)
        xx[use] += _sums(x * x, i, j)
        sy[use] += _sums(y, p, q)
        yy[use] += _sums(y * y, p, q)
        # Full linear correlation has its zero lag at len(x) - 1.
        xy[use] += correlate(y, x, mode="full")[lags[use] + row - left + len(x) - 1]

    scores = np.full(len(lags), np.nan)
    # A quiet third of a nonconstant reference may be exactly flat. An
    # observed constant on the union of supports is constant at every lag.
    if range_a[0] == range_a[1] or range_b[0] == range_b[1]:
        return scores
    counts = ends - starts
    vx, vy = xx - sx * sx / counts, yy - sy * sy / counts
    # Loss of precision in a difference of powers must not create a peak.
    stable = (vx > 1e-7 * xx.max()) & (vy > 1e-7 * yy.max())
    scores[stable] = ((xy - sx * sy / counts)[stable]
                      / np.sqrt(vx[stable] * vy[stable]))
    checked = np.zeros(len(lags), dtype=bool)

    def recheck(pending):
        while len(pending):
            # Bound both the number of accumulators and the read span.
            # A lag span below one block needs at most two blocks per side.
            batch = pending[:_RECHECK_BATCH]
            batch = batch[lags[batch] - lags[batch[0]] < size]
            scores[batch] = _direct_scores(a, b, lags[batch], starts[batch], ends[batch])
            checked[batch] = True
            pending = pending[len(batch):]

    recheck(np.flatnonzero(~stable | ~np.isfinite(scores) | (np.abs(scores) > 1)))
    # Re-evaluate the winner, close alternatives, cutoff cases and runner-up.
    # A rare change in rank must not leave the new winner unchecked.
    while np.isfinite(scores).any():
        strength = np.abs(scores)
        gap = np.nanmax(strength) - strength
        # Only numerically close decisions need another read. On unrelated
        # long passages nearly the entire search can fit inside the 0.05 band.
        candidates = ((gap < 1e-6) | (np.abs(gap - _MARGIN) < 1e-6)
                      | (np.abs(strength - MIN_STRENGTH) < 1e-6))
        candidates[_peaks(scores)[:_PEAK_LIMIT]] = True
        pending = np.flatnonzero(candidates & ~checked)
        if not len(pending):
            break
        recheck(pending)
    return scores


def _peaks(scores):
    """Rank both signs together. Preserve tied positions for ambiguity checks."""
    strength = np.where(np.isfinite(scores), np.abs(scores), -np.inf)
    padded = np.pad(strength, 1, constant_values=-np.inf)
    maxima = np.flatnonzero(
        (strength >= 0) & (strength >= padded[:-2]) & (strength >= padded[2:])
    )
    return maxima[np.argsort(-strength[maxima], kind="stable")]


def _screen(a, b, bounds, first, stop, limit):
    left, right = b.valid
    minimum = max(_MIN_PAIRS, (min(stop - first, right - left) + 1) // 2)
    # Discard provably ineligible lags before allocating any search arrays.
    low = max(-limit, left + minimum - stop)
    high = min(limit, right - minimum - first)
    evidence = {"a_grid_frames": [first, stop], "minimum_pairs": minimum}
    if low > high or min(stop - first, right - left) < minimum:
        return _impossible("insufficient_overlap", evidence)
    if any(lo == hi for lo, hi in bounds):
        return _impossible("zero_variance", evidence)

    lags = np.arange(low, high + 1, dtype=np.int64)
    starts, ends = np.maximum(first, left - lags), np.minimum(stop, right - lags)
    scores = _scores(a, b, bounds, lags, starts, ends)
    peaks = _peaks(scores)
    evidence["eligible_lags"] = int(np.isfinite(scores).sum())
    if not len(peaks):
        return _impossible("zero_variance", evidence)

    winner = int(peaks[0])
    strength = np.abs(scores)
    best = float(strength[winner])
    lag = int(lags[winner])
    near = strength >= best - _MARGIN - _TOL
    start = end = winner
    while start > 0 and near[start - 1]:
        start -= 1
    while end + 1 < len(near) and near[end + 1]:
        end += 1
    width = end - start + 1
    reasons = []
    if best < MIN_STRENGTH:
        reasons.append("weak_correlation")
    if np.count_nonzero(strength >= best - _TOL) > 1:
        reasons.append("tied_peak")
    if len(peaks) > 1 and near[peaks[1]]:
        reasons.append("competing_peaks")
    if width > _MAX_WIDTH:
        reasons.append("broad_peak")
    ambiguous = any(reason != "weak_correlation" for reason in reasons)
    if abs(lag) == limit:
        reasons.append("search_boundary")
    if (winner == 0 or winner + 1 == len(lags)
            or not np.isfinite(scores[[winner - 1, winner + 1]]).all()):
        reasons.append("missing_neighbor")
    status = "supported"
    if reasons:
        status = "ambiguous" if ambiguous and best >= MIN_STRENGTH else "unreliable"

    def candidate(i):
        return {
            "lag_frames": int(lags[i]), "correlation": float(scores[i]),
            "pair_count": int(ends[i] - starts[i]),
            "a_grid_frames": [int(starts[i]), int(ends[i])],
            "b_grid_frames": [int(starts[i] + lags[i]), int(ends[i] + lags[i])],
            "at_boundary": abs(int(lags[i])) == limit,
            "separation_frames": abs(int(lags[i]) - lag),
            "strength_gap": best - float(strength[i]),
        }

    return {
        **evidence, "status": status, "reasons": reasons, "best": candidate(winner),
        "alternatives": [candidate(i) for i in peaks[1:_PEAK_LIMIT]],
        "omitted_peaks": max(0, len(peaks) - _PEAK_LIMIT),
        "near_peak_lags_inclusive": [int(lags[start]), int(lags[end])],
        "near_peak_width_frames": width,
        **({"margin": best - float(strength[peaks[1]])} if len(peaks) > 1
           else _missing("margin", "no_other_peak")),
    }


def _impossible(reason, evidence):
    return {**evidence, "status": "impossible", "reasons": [reason], **_missing("best", reason)}


def estimate(a, b, limit):
    """Check a single delay globally and in three independent A intervals."""
    evidence = {
        "method": "absolute signed Pearson on actual overlap", "revision": 1,
        "search_lags_inclusive": [-limit, limit],
        "grid_rate_hz": a.rate, "resolution_frames": 1, "resolution_seconds": 1 / a.rate,
        "criteria": {
            "provisional": True, "minimum_pairs": _MIN_PAIRS,
            "minimum_fraction_of_shorter": 0.5, "minimum_strength": MIN_STRENGTH,
            "competing_margin": _MARGIN, "maximum_width_frames": _MAX_WIDTH,
            "tie_tolerance": _TOL, "require_eligible_neighbors": True,
            "minimum_agreeing_thirds": _MIN_REGIONS, "require_same_sign": True,
            "maximum_deviation_frames": _MAX_DEVIATION, "veto_conflicting_third": True,
        },
        "limitations": [
            "Screening scores are not probabilities. The grid spacing is not an accuracy bound.",
            "The search may exclude other periods or select an echo. Clock stability, encoder "
            "delay and correspondence outside the reference remain unverified.",
        ],
    }
    if any(start == stop for start, stop in (a.valid, b.valid)):
        return _impossible("insufficient_filter_support", evidence)
    with on_side("A reference"):
        x = _native_range(a.selection)
    with on_side("B reference"):
        y = _native_range(b.selection)
    first, stop = a.valid
    evidence.update(_screen(a, b, (x, y), first, stop, limit))
    if evidence["status"] == "impossible":
        return evidence

    best = evidence["best"]
    lag = best["lag_frames"]
    evidence["support"] = overlap(a, b, lag)
    edges = [first + (stop - first) * i // 3 for i in range(4)]
    regions = [_screen(a, b, (x, y), lo, hi, limit) for lo, hi in zip(edges, edges[1:])]
    informative = [r["best"] for r in regions if r["status"] == "supported"]
    lags = [peak["lag_frames"] for peak in informative]
    agreeing = sum(
        abs(peak["lag_frames"] - lag) <= _MAX_DEVIATION
        and peak["correlation"] * best["correlation"] > 0
        for peak in informative
    )
    evidence.update({
        "regions": regions, "agreeing_regions": agreeing,
        **({"local_spread_frames": max(lags) - min(lags)} if len(lags) >= 2
           else _missing("local_spread_frames", "insufficient_informative_regions")),
    })
    if agreeing < len(informative):
        evidence["reasons"].append("conflicting_regions")
    if agreeing < _MIN_REGIONS:
        evidence["reasons"].append("insufficient_agreement")
    if evidence["status"] == "supported" and evidence["reasons"]:
        evidence["status"] = "unreliable"
    return evidence
