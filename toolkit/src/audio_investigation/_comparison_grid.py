"""Selection-relative comparison rows and their absolute source coordinates."""

from fractions import Fraction
import math

import numpy as np

from ._processing import LOWPASS_ATTENUATION_DB, lowpass_fir
from ._selection import Selection, block_frames


class Grid:
    """One side of a comparison, before shifting B relative to A."""

    def __init__(self, selection: Selection, rate: int, *, filtered=False):
        self.selection = selection
        self.rate = rate
        source_rate = selection.metadata.rate_hz
        self.step = Fraction(source_rate, rate)
        self.down, self.up = self.step.as_integer_ratio()
        self.length = selection.frame_count / self.step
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
                "phase_origin_frame": selection.start_frame,
                "passband_max_hz": 0.9 * limit, "stopband_start_hz": limit,
                "filter": {
                    **design, "extension": "none", "design_attenuation_db": LOWPASS_ATTENUATION_DB,
                    "delay_source_frames_ratio": (self.trim * self.step).as_integer_ratio(),
                },
                "residual_delay_output_frames": 0,
            }

    @property
    def valid(self):
        # The last tap is floor((k + trim) * step). It must precede the
        # source stop, and the entire nominal cell must also fit.
        whole = math.floor(self.length)
        first = min(whole, self.trim)
        stop = min(whole, math.ceil(self.length) - self.trim)
        return first, max(first, stop)

    def position(self, row):
        return self.selection.start_frame + row * self.step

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

    def support(self, start, stop):
        view = self.selection
        result = {
            "rate_hz": view.metadata.rate_hz,
            "selection_frames": [view.start_frame, view.stop_frame],
            "source_frames_per_grid_frame": self.step.as_integer_ratio(),
            "valid_grid_frames": self.valid,
        }
        if self.kernel is not None:
            first, end = self.valid
            whole = math.floor(self.length)
            result.update({
                "filter_excluded_prefix_grid_frames": [0, first],
                "filter_excluded_suffix_grid_frames": [end, whole],
                "partial_tail_grid_frame_ratio": (self.length - whole).as_integer_ratio(),
            })
        if stop <= start:
            return {**result, "unpaired_frames": [view.start_frame, view.stop_frame]}
        span = self.interval(start, stop)
        first, end = span["frames"]
        result.update({
            "paired_grid_frames": [start, stop],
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
                "unmatched_prefix_length_ratio": (start * self.step).as_integer_ratio(),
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
            return view._linear(view._values(view.start_frame + start, stop - start))

        from scipy.signal import upfirdn

        # Begin on a joint sample boundary at or before the first needed
        # tap. Discard both the extra rows and the FIR's group delay.
        base = (start - self.trim) // self.up * self.up
        first = int(self.position(base))
        _, end = self.footprint(start, stop)
        samples = view._linear(view._values(first, end - first))
        filtered = upfirdn(self.kernel, samples, self.up, self.down, axis=0)
        offset = start - base + self.trim
        tile = filtered[offset:offset + stop - start]
        if len(tile) != stop - start or not np.isfinite(tile).all():
            raise ArithmeticError("incomplete or non-finite comparison filter output")
        return tile


def overlap(a, b, lag):
    """Intersect the two valid ranges on A's grid, without rounding the shift."""
    first_a, stop_a = a.valid
    first_b, stop_b = b.valid
    first = max(first_a, first_b - lag)
    stop = min(stop_a, stop_b - lag)
    delay = Fraction(lag, a.rate)
    difference = (
        Fraction(b.selection.start_frame, b.selection.metadata.rate_hz)
        - Fraction(a.selection.start_frame, a.selection.metadata.rate_hz) + delay
    )
    return {
        "grid_rate_hz": a.rate,
        "lag_frames": lag,
        "lag_seconds": float(delay),
        "lag_seconds_ratio": delay.as_integer_ratio(),
        "b_minus_a_file_seconds": float(difference),
        "b_minus_a_file_seconds_ratio": difference.as_integer_ratio(),
        "pair_count": max(0, stop - first),
        "a": a.support(first, stop),
        "b": b.support(first + lag, stop + lag),
    }
