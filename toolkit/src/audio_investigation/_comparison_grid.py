"""Selection-relative comparison rows and their absolute source coordinates."""

from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
import math
from numbers import Real

import numpy as np

from ._correction import TimingMap
from ._formats import AudioError
from ._processing import LOWPASS_ATTENUATION_DB, lowpass_fir
from ._selection import Selection, block_frames


@contextmanager
def on_side(name):
    try:
        yield
    except AudioError as exc:
        raise AudioError(exc.code, f"{name}: {exc.message}") from exc
    except ArithmeticError as exc:
        raise AudioError("analysis_failed", f"{name}: cannot represent measurements: {exc}") from exc


def milliseconds_setting(value, name, *, allow_zero=False):
    if isinstance(value, Real) and not isinstance(value, bool):
        try:
            ms = float(value)
            if math.isfinite(ms) and (ms > 0 or (allow_zero and ms == 0)):
                return ms
        except OverflowError:
            pass
    sign = "nonnegative" if allow_zero else "positive"
    raise AudioError("invalid_analysis", f"{name} must be finite and {sign} in milliseconds")


@dataclass(frozen=True)
class NativeInterval:
    """Paired elapsed seconds on A. Add delay to read B on its own clock."""

    start: Fraction
    stop: Fraction
    delay: Fraction
    timing: str
    ratio: Fraction = Fraction(1)

    def summary(self):
        return {
            "timing": self.timing, "lag_seconds_ratio": self.delay.as_integer_ratio(),
            **({"b_rate_ratio": self.ratio.as_integer_ratio()} if self.corrected else {}),
            "a_start_seconds_ratio": self.start.as_integer_ratio(),
            "a_stop_seconds_ratio": self.stop.as_integer_ratio(),
        }

    @property
    def corrected(self):
        return self.timing in ("fractional", "drift")

    def shared_frames(self, a, b):
        """Round inward to simultaneous native boundaries without stepping a grid."""
        fa, fb = a.metadata.rate_hz, b.metadata.rate_hz
        # Native A boundary i also lands on B iff (i/Fa + delay) * Fb
        # is integral. Solve the congruence once, then step by 1/gcd.
        if self.ratio != 1:
            return None
        frequency = math.gcd(fa, fb)
        shift = self.delay * fa * fb / frequency
        if shift.denominator != 1:
            return None
        period = fa // frequency
        residue = (-int(shift) * pow(fb // frequency, -1, period)) % period
        origin = Fraction(residue, fa)
        first = math.ceil((self.start - origin) * frequency)
        end = math.floor((self.stop - origin) * frequency)
        if first >= end:
            return None
        times = [origin + Fraction(k, frequency) for k in (first, end)]
        return {
            "a": [a.start_frame + int(t * fa) for t in times],
            "b": [b.start_frame + int((t + self.delay) * fb) for t in times],
            "rounded_inward": times != [self.start, self.stop],
        }


def paired_interval(support, timing):
    """Elapsed support on the originals, including any grid edge losses."""
    if "shared_duration_seconds_ratio" in support:
        duration = Fraction(*support["shared_duration_seconds_ratio"])
        return NativeInterval(Fraction(0), duration, Fraction(0), timing)
    first, stop = support["a"]["paired_grid_frames"]
    rate = support["grid_rate_hz"]
    if "model" in support:
        clock = TimingMap.from_summary(support["model"])
        return NativeInterval(Fraction(first, rate), Fraction(stop, rate), clock.offset / rate,
                              support["model"]["kind"], clock.ratio)
    return NativeInterval(
        Fraction(first, rate), Fraction(stop, rate), Fraction(support["lag_frames"], rate), timing,
    )


def native_intervals(views):
    """Conversion and gain alone do not introduce new timing hypotheses."""
    yield "original", paired_interval(views["original"]["support"], "selection_starts")
    aligned = views.get("aligned")
    if aligned and aligned["pairs"]:
        yield "aligned", paired_interval(aligned["support"], aligned["operations"][0]["basis"])
    corrected = views.get("corrected")
    if corrected and corrected["pairs"]:
        yield "corrected", paired_interval(corrected["support"], corrected["support"]["model"]["kind"])


class Grid:
    """One side of a comparison, before shifting B relative to A."""

    def __init__(self, selection: Selection, rate: int, *, filtered=False, origin=None):
        self.selection = selection
        # A reference may precede the target. Its rows still count from the target.
        self.origin = selection.start_frame if origin is None else origin
        self.rate = rate
        source_rate = selection.metadata.rate_hz
        self.step = Fraction(source_rate, rate)
        self.down, self.up = self.step.as_integer_ratio()
        self.start = (selection.start_frame - self.origin) / self.step
        self.end = (selection.stop_frame - self.origin) / self.step
        self.block_size = max(1, math.floor(block_frames(selection.metadata.channels) / self.step))
        self.kernel = None
        self.trim = 0
        if filtered:
            limit = rate / 2
            self.kernel, design = lowpass_fir(self.up, self.down, source_rate, limit, 0.9 * limit)
            self.trim = design["trim_start_output_frames"]
            self.operation = {
                "op": "resample",
                "source_rate_hz": source_rate, "output_rate_hz": rate,
                "up": self.up, "down": self.down,
                "phase_origin_frame": self.origin,
                "passband_max_hz": 0.9 * limit, "stopband_start_hz": limit,
                "filter": {
                    **design, "extension": "none", "design_attenuation_db": LOWPASS_ATTENUATION_DB,
                    "delay_source_frames_ratio": (self.trim * self.step).as_integer_ratio(),
                },
                "residual_delay_output_frames": 0,
            }

    @property
    def valid(self):
        return self._valid_rows(self.start, self.end)

    def within(self, first, stop):
        """Complete rows and taps inside a reference on this grid's clock."""
        start = (math.ceil(self.position(first)) - self.origin) / self.step
        end = (math.floor(self.position(stop)) - self.origin) / self.step
        return self._valid_rows(start, end)

    def _valid_rows(self, start, end):
        # The last tap is floor((k + trim) * step). It must precede the
        # source stop, and the entire nominal cell must also fit.
        whole = math.floor(end)
        # ceil(position(k - trim)) must be at least the reference start.
        first_tap = math.floor(start - 1 / self.step) + self.trim + 1
        first = min(whole, max(math.ceil(start), first_tap))
        stop = min(whole, math.ceil(end) - self.trim)
        return first, max(first, stop)

    def position(self, row):
        return self.origin + row * self.step

    def footprint(self, start, stop):
        return [
            math.ceil(self.position(start - self.trim)),
            math.floor(self.position(stop - 1 + self.trim)) + 1,
        ]

    def interval(self, start, stop):
        first, end = self.position(start), self.position(stop)
        lower, upper = math.floor(first), math.ceil(end)
        return {
            "frames": [lower, upper],
            "start_frame_ratio": first.as_integer_ratio(),
            "stop_frame_ratio": end.as_integer_ratio(),
            "rounded_start": first != lower, "rounded_stop": end != upper,
            "filter_frames": self.footprint(start, stop),
        }

    def support(self, rows, span):
        view = self.selection
        result = {
            "rate_hz": view.metadata.rate_hz,
            "grid_origin_frame": self.origin,
            "selection_frames": [view.start_frame, view.stop_frame],
            "source_frames_per_grid_frame": self.step.as_integer_ratio(),
            "valid_grid_frames": self.valid,
        }
        if self.kernel is not None:
            first, end = self.valid
            whole = math.floor(self.end)
            result.update({
                "filter_excluded_prefix_grid_frames": [math.ceil(self.start), first],
                "filter_excluded_suffix_grid_frames": [end, whole],
                "partial_tail_grid_frame_ratio": (self.end - whole).as_integer_ratio(),
            })
        if span is None:
            return {**result, "unpaired_frames": [view.start_frame, view.stop_frame]}
        start, stop = rows
        first, end = span["frames"]
        result.update({
            "paired_grid_frames": rows,
            "paired_frames": span["frames"],
            "paired_start_frame_ratio": span["start_frame_ratio"],
            "paired_stop_frame_ratio": span["stop_frame_ratio"],
            "unmatched_prefix_frames": [view.start_frame, first],
            "unmatched_suffix_frames": [end, view.stop_frame],
        })
        if self.kernel is not None:
            result.update({
                "filter_frames": span["filter_frames"],
                "rounded_start": span["rounded_start"], "rounded_stop": span["rounded_stop"],
                "unmatched_prefix_length_ratio": (self.position(start) - view.start_frame).as_integer_ratio(),
                "unmatched_suffix_length_ratio": (view.stop_frame - self.position(stop)).as_integer_ratio(),
            })
        return result

    def read(self, start, stop):
        """Read a valid half-open tile. Keep a single phase origin across reads."""
        lower, upper = self.valid
        if not lower <= start < stop <= upper:
            raise ArithmeticError("comparison tile outside valid support")
        view = self.selection
        if self.kernel is None:
            return view._linear(view._values(self.origin + start, stop - start))

        from scipy.signal import upfirdn

        # Read only actual taps. Shift the FIR phase to place the first
        # desired output on a decimation boundary, even for negative rows.
        first, end = self.footprint(start, stop)
        samples = view._linear(view._values(first, end - first))
        phase = (start + self.trim) * self.down - (first - self.origin) * self.up
        padding = -phase % self.down
        kernel = np.pad(self.kernel, (padding, 0)) if padding else self.kernel
        filtered = upfirdn(kernel, samples, self.up, self.down, axis=0)
        offset = (phase + padding) // self.down
        tile = filtered[offset:offset + stop - start]
        if len(tile) != stop - start or not np.isfinite(tile).all():
            raise ArithmeticError("incomplete or non-finite comparison filter output")
        return tile


def paired_blocks(a, b, first, stop, lag):
    """Read only corresponding rows, using the same clock for every pair."""
    size = min(a.block_size, b.block_size)
    for row in range(first, stop, size):
        end = min(row + size, stop)
        with on_side("A"):
            x = a.read(row, end)
        with on_side("B"):
            y = b.read(row + lag, end + lag)
        yield x, y


def lagged_intersection(rows_a, rows_b, lag):
    """Return A rows whose B counterpart is in range. A stop <= start means empty."""
    first_a, stop_a = rows_a
    first_b, stop_b = rows_b
    return max(first_a, first_b - lag), min(stop_a, stop_b - lag)


def paired_spans(a, b, first, stop, lag):
    """Map the same pairs to rows and contributing source frames on each grid."""
    for grid, offset in ((a, 0), (b, lag)):
        rows = [first + offset, stop + offset]
        yield rows, grid.interval(*rows) if first < stop else None


def overlap(a, b, lag):
    first, stop = lagged_intersection(a.valid, b.valid, lag)
    left, right = paired_spans(a, b, first, stop, lag)
    delay = Fraction(lag, a.rate)
    difference = (
        Fraction(b.origin, b.selection.metadata.rate_hz)
        - Fraction(a.origin, a.selection.metadata.rate_hz) + delay
    )
    return {
        "grid_rate_hz": a.rate,
        "lag_frames": lag,
        "lag_seconds": float(delay),
        "lag_seconds_ratio": delay.as_integer_ratio(),
        "b_minus_a_file_seconds": float(difference),
        "b_minus_a_file_seconds_ratio": difference.as_integer_ratio(),
        "pair_count": max(0, stop - first),
        "a": a.support(*left),
        "b": b.support(*right),
    }
