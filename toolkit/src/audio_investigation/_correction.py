"""One affine relation on the nominal comparison grids, anchored at the target starts."""

from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np


@dataclass(frozen=True)
class TimingMap:
    """Map elapsed A grid rows to elapsed base rows. Both origins may follow the pilot."""

    offset: Fraction = Fraction(0)
    ratio: Fraction = Fraction(1)

    @classmethod
    def from_fit(cls, offset, ppm):
        return cls(Fraction(offset), 1 + Fraction(ppm) / 1_000_000)

    @classmethod
    def from_summary(cls, model):
        return cls(Fraction(*model["offset_frames_ratio"]), Fraction(*model["rate_ratio"]))

    def __call__(self, row):
        return self.offset + self.ratio * row

    def inverse(self):
        return TimingMap(-self.offset / self.ratio, 1 / self.ratio)

    def file_times(self, a, b):
        """B minus A file seconds at target row zero and the change per A grid row."""
        difference = (Fraction(b.origin, b.selection.metadata.rate_hz)
                      - Fraction(a.origin, a.selection.metadata.rate_hz) + self.offset / a.rate)
        return {
            "b_minus_a_file_seconds_at_zero_ratio": difference.as_integer_ratio(),
            "b_minus_a_file_seconds_per_row_ratio": ((self.ratio - 1) / a.rate).as_integer_ratio(),
        }

    def summary(self, rate):
        return {
            "offset_frames": float(self.offset),
            "offset_frames_ratio": self.offset.as_integer_ratio(),
            "offset_seconds": float(self.offset / rate),
            "drift_ppm": float((self.ratio - 1) * 1_000_000),
            "rate_ratio": self.ratio.as_integer_ratio(),
        }


RADIUS = 64
_BETA = 9
_PASS = Fraction(85, 100)


def taps(distance, stop=1.0):
    """Unity-DC Kaiser sinc. Distances are grid frames, stop is relative to Nyquist."""
    from scipy.special import i0

    window = i0(_BETA * np.sqrt(np.maximum(0, 1 - (distance / RADIUS) ** 2)))
    weights = np.where(np.abs(distance) <= RADIUS,
                       window * np.sinc(distance * (float(stop) * 0.925)), 0)
    return weights / weights.sum(axis=-1, keepdims=True)


def base_rows(clock, first, stop):
    """All integer taps within the closed radius of at least one evaluation."""
    return math.ceil(clock(first)) - RADIUS, math.floor(clock(stop - 1)) + RADIUS + 1


class CorrectedGrid:
    """Read complete A-time cells with a centered, delay-compensated sinc on a base grid.

    The base has already handled nominal conversion. No padding or extension is
    allowed. 'valid' and 'within' include both filter footprints. A mapped row
    is measured in A grid frames, 'position' returns absolute native frames.
    """

    def __init__(self, base, clock, stop):
        self.base, self.clock = base, clock
        self.selection, self.origin, self.rate = base.selection, base.origin, base.rate
        self.step = base.step * clock.ratio
        self.block_size = min(2048, base.block_size)
        self.stop = stop
        self.operation = {
            "op": "interpolate", "filter": "unity DC Kaiser sinc", "beta": _BETA,
            "radius_base_frames": RADIUS, "extension": "none",
            "passband_max_hz": float(_PASS * stop * self.rate / 2),
            "stopband_start_hz": float(stop * self.rate / 2),
            "cutoff_hz": float((1 + _PASS) * stop * self.rate / 4),
            "compensation": "centered on mapped position", "residual_delay_output_frames": 0,
        }
        self.valid = self._interior(*base.valid)

    def _interior(self, lo, hi):
        # ceil(u) - radius >= lo, floor(u) + radius < hi. Keep strict
        # inequalities here, including when u lands exactly on a sample.
        inverse = self.clock.inverse()
        start = math.floor(inverse(lo + RADIUS - 1)) + 1
        stop = math.ceil(inverse(hi - RADIUS))
        start = min(start, math.floor(inverse(hi)))
        return start, max(start, stop)

    def within(self, first, stop):
        return self._interior(*self.base.within(self.clock(first), self.clock(stop)))

    def position(self, row):
        return self.base.position(self.clock(row))

    def interval(self, start, stop):
        result = self.base.interval(self.clock(start), self.clock(stop))
        rows = base_rows(self.clock, start, stop)
        result["base_filter_grid_frames"] = rows
        result["filter_frames"] = self.base.footprint(*rows)
        return result

    def read(self, start, stop):
        if not self.valid[0] <= start < stop <= self.valid[1]:
            raise ArithmeticError("corrected tile outside valid support")
        first, end = base_rows(self.clock, start, stop)
        samples = self.base.read(first, end)
        if self.clock.ratio == 1:
            count = len(samples) - (stop - start) + 1
            distances = np.arange(count) + float(first - self.clock(start))
            weights = taps(distances, self.stop)
            return np.column_stack([np.correlate(x, weights, mode="valid") for x in samples.T])

        # Derive each phase from an absolute row, including exact integer
        # crossings. Only the fractional part is converted to binary64.
        denominator = math.lcm(self.clock.offset.denominator, self.clock.ratio.denominator)
        initial = int((self.clock(start) - first) * denominator)
        stride = int(self.clock.ratio * denominator)
        positions = [divmod(initial + i * stride, denominator) for i in range(stop - start)]
        centers, phases = zip(*positions)
        phases = np.array([p / denominator for p in phases])
        offsets = np.arange(-RADIUS, RADIUS + 1)
        distances = offsets - phases[:, None]
        # An exact fractional part smaller than one binary64 ulp at
        # radius 64 still excludes the left tap before DC normalization.
        distances[phases != 0, 0] = -RADIUS - 1
        weights = taps(distances, self.stop)
        indices = np.array(centers)[:, None] + offsets
        # At a fractional position the leftmost coefficient is outside
        # the radius. Avoid indexing a nonexistent sample for that zero.
        np.maximum(indices, 0, out=indices)
        return np.column_stack([np.einsum("ij,ij->i", x[indices], weights) for x in samples.T])


def corrected_grid(base, side, clock):
    common = min(Fraction(1), clock.ratio)
    if side == "a":
        return CorrectedGrid(base, TimingMap(), common)
    return CorrectedGrid(base, clock, common / clock.ratio)


def corrected_grids(grids, clock):
    return tuple(corrected_grid(base, side, clock) for side, base in zip("ab", grids))


def correction_operations(grids, model):
    return [
        {"op": "apply_timing_model", "basis": model["kind"], "model": model},
        *({"side": side, **grid.operation} for side, grid in zip("ab", grids)),
    ]


def _side_support(grid, first, stop):
    base = grid.base
    start, end = grid.valid
    inverse = grid.clock.inverse()
    result = {
        "rate_hz": grid.selection.metadata.rate_hz,
        "grid_origin_frame": grid.origin,
        "selection_frames": [grid.selection.start_frame, grid.selection.stop_frame],
        "base_valid_grid_frames": base.valid,
        "valid_grid_frames": grid.valid,
        "filter_excluded_prefix_grid_frames": [math.ceil(inverse(base.start)), start],
        "filter_excluded_suffix_grid_frames": [end, math.floor(inverse(base.end))],
        "source_frame_at_zero_ratio": grid.position(0).as_integer_ratio(),
        "source_frames_per_grid_frame": grid.step.as_integer_ratio(),
        "filters": ([base.operation] if base.kernel is not None else []) + [grid.operation],
    }
    if first >= stop:
        return {**result, "unpaired_frames": result["selection_frames"]}
    span = grid.interval(first, stop)
    return {
        **result, "paired_grid_frames": [first, stop], "paired_frames": span["frames"],
        "paired_start_frame_ratio": span["start_frame_ratio"],
        "paired_stop_frame_ratio": span["stop_frame_ratio"],
        "rounded_start": span["rounded_start"], "rounded_stop": span["rounded_stop"],
        "filter_frames": span["filter_frames"], "base_filter_grid_frames": span["base_filter_grid_frames"],
        "unmatched_prefix_frames": [grid.selection.start_frame, span["frames"][0]],
        "unmatched_suffix_frames": [span["frames"][1], grid.selection.stop_frame],
        "unmatched_prefix_length_ratio": (grid.position(first) - grid.selection.start_frame).as_integer_ratio(),
        "unmatched_suffix_length_ratio": (grid.selection.stop_frame - grid.position(stop)).as_integer_ratio(),
    }


def corrected_support(grids, model):
    """Intersect complete cells once for every channel. Drift never extrapolates."""
    a, b = grids
    first = max(a.valid[0], b.valid[0])
    stop = min(a.valid[1], b.valid[1])
    interior = [first, stop] if stop > first else []
    left, right = model["supported_centers_grid_frames"]
    if model["kind"] == "drift":
        first, stop = max(first, math.ceil(left)), min(stop, math.floor(right))
    result = {
        "grid_rate_hz": a.rate, "grid_origin": "A selection start", "model": model,
        **b.clock.file_times(a, b),
        "usable_passband_max_hz": a.operation["passband_max_hz"],
        "filter_interior_grid_frames": interior,
        "transfers_outside_centers": first < stop and (first < left or stop > right),
        "pair_count": max(0, stop - first),
        "a": _side_support(a, first, stop), "b": _side_support(b, first, stop),
    }
    if first >= stop:
        result["reason"] = "outside_drift_support" if interior else "insufficient_filter_support"
    return result
