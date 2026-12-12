"""Scaled signal power and consecutive, selection-relative RMS windows."""

import math
import sys

import numpy as np

from ._formats import AudioError


def _dbfs(amplitude):
    return 20 * math.log10(amplitude)


def _missing(name, reason):
    return {name: None, f"{name}_reason": reason}


def _level(name, amplitude):
    linear, logarithmic = f"{name}_fs", f"{name}_dbfs"
    if amplitude is None:
        return {
            **_missing(linear, "insufficient_windows"),
            **_missing(logarithmic, "insufficient_windows"),
        }
    if amplitude == 0:
        return {linear: 0.0, **_missing(logarithmic, "zero_amplitude")}
    return {linear: float(amplitude), logarithmic: _dbfs(amplitude)}


def channel_levels(peak, rms):
    levels = {**_level("peak", peak), **_level("rms", rms)}
    if rms == 0:
        levels.update(_missing("crest_db", "zero_amplitude"))
    else:
        levels["crest_db"] = levels["peak_dbfs"] - levels["rms_dbfs"]
    return levels


def _allocate(shape, purpose):
    try:
        # NumPy must be able to address each dimension even on an empty grid.
        if math.prod(max(1, size) for size in shape) > sys.maxsize // 8:
            raise OverflowError
        return np.empty(shape, dtype=np.float64)
    except (MemoryError, OverflowError, ValueError) as exc:
        raise AudioError(
            "resource_exhausted",
            f"Cannot allocate {purpose}. Reduce the selection or free memory.",
        ) from exc


class Power:
    """Keep a separate scale per channel and measurement interval."""

    def __init__(self, channels):
        self.peak = np.zeros(channels)
        self.minimum = np.full(channels, np.inf)
        self.exponent = np.zeros(channels, dtype=int)
        self.squares = np.zeros(channels)

    def update(self, samples, magnitude):
        self.peak = np.maximum(self.peak, magnitude.max(axis=0))
        self.minimum = np.minimum(self.minimum, magnitude.min(axis=0))
        # Keep each channel's largest magnitude in [0.5, 1) before squaring.
        # Power-of-two shifts also preserve adjacent codes. Rescale earlier
        # sums whenever a later block changes the exponent.
        exponent = np.frexp(self.peak)[1]
        shift = self.exponent - exponent
        self.exponent = exponent
        scaled = np.ldexp(samples, -exponent, order="F")
        self.squares = np.ldexp(self.squares, 2 * shift) + (scaled * scaled).sum(axis=0)
        return scaled, shift

    def rms(self, count):
        # Roundoff in a sum of squares can put RMS outside the exact magnitude
        # bounds. For constant magnitude these coincide, including at a quiet
        # threshold. Apply the upper bound before restoring the exponent.
        scaled = np.sqrt(self.squares / count)
        peak = np.ldexp(self.peak, -self.exponent)
        rms = np.ldexp(np.minimum(scaled, peak), self.exponent)
        if not np.isfinite(rms).all():
            raise ArithmeticError("non-finite RMS")
        if np.any((self.peak != 0) & (rms == 0)):
            raise ArithmeticError("RMS underflow")
        return np.maximum(rms, self.minimum)


class RMSWindows:
    def __init__(self, selection, quiet_dbfs):
        self.width = max(1, (selection.metadata.rate_hz + 5) // 10)
        self.count, self.tail = divmod(selection.frame_count, self.width)
        self.quiet_dbfs = quiet_dbfs
        self.rms = _allocate((len(selection.channels), self.count), "RMS windows")
        self.completed = 0
        self.pending = 0

    def update(self, magnitude):
        while len(magnitude) and self.completed < self.count:
            if not self.pending:
                self.power = Power(magnitude.shape[1])
            part = magnitude[:self.width - self.pending]
            self.power.update(part, part)
            self.pending += len(part)
            magnitude = magnitude[len(part):]
            if self.pending == self.width:
                self.rms[:, self.completed] = self.power.rms(self.width)
                self.completed += 1
                self.pending = 0

    def summary(self):
        grid = {
            "width_frames": self.width,
            "count": self.count,
            "unused_tail_frames": self.tail,
            "quiet_dbfs": self.quiet_dbfs,
        }
        if self.quiet_dbfs is None:
            grid["quiet_dbfs_reason"] = "not_requested"
        return grid

    def _quiet(self, row):
        if self.quiet_dbfs is None:
            return _missing("quiet_window_count", "not_requested")
        if not self.count:
            return _missing("quiet_window_count", "too_short")
        quiet = sum(
            value == 0 or _dbfs(value) <= self.quiet_dbfs for value in memoryview(row)
        )
        return {"quiet_window_count": quiet}

    def channels(self):
        if self.completed != self.count:
            raise ArithmeticError("incomplete RMS windows")
        # Select both one-based ceil(p * count) ranks in a single reusable
        # row. Partitioning the retained values would lose their chronology.
        if self.count >= 10:
            low = (self.count + 9) // 10 - 1
            high = (9 * self.count + 9) // 10 - 1
            work = _allocate((self.count,), "RMS percentile workspace")
        for row in self.rms:
            p10 = p90 = None
            if self.count >= 10:
                work[:] = row
                work.partition((low, high))
                p10, p90 = work[low], work[high]
            yield {**self._quiet(row), **_spread(p10, p90)}


def _spread(p10, p90):
    levels = {**_level("p10_rms", p10), **_level("p90_rms", p90)}
    if p10 is None:
        levels.update(_missing("window_spread_db", "insufficient_windows"))
    elif p10 == 0:
        reason = "zero_percentiles" if p90 == 0 else "zero_p10"
        levels.update(_missing("window_spread_db", reason))
    else:
        levels["window_spread_db"] = levels["p90_rms_dbfs"] - levels["p10_rms_dbfs"]
    return levels
