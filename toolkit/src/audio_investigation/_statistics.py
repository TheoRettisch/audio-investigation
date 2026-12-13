"""Bounded, unweighted reductions over selected frames."""

import math

import numpy as np

from ._levels import Power, RMSWindows, channel_levels


# frexp represents even the smallest binary64 subnormal as 0.5 times a
# power of two. Keep all 53 significand bits on that common exponent grid.
_MIN_EXPONENT = math.frexp(math.ulp(0.0))[1]
_FLOAT_SCALE = 1 << (53 - _MIN_EXPONENT)


def _float_sum(column):
    """Exact block sum in units of 1 / _FLOAT_SCALE FS."""
    fractions, exponents = np.frexp(column)
    words = np.ldexp(fractions, 53).astype(np.int64)
    bins = exponents - _MIN_EXPONENT
    # Sum two halves independently by exponent. With at most 2**16 frames
    # per read, each bin needs at most 27 + 16 bits, exact in bincount.
    high = np.bincount(bins, weights=words >> 26)
    low = np.bincount(bins, weights=words & ((1 << 26) - 1))
    return sum(
        ((int(high[i]) << 26) + int(low[i])) << int(i)
        for i in np.flatnonzero((high != 0) | (low != 0))
    )


class _SignedSums:
    """Accumulate integer units across reads and round only the final mean."""

    def __init__(self, channels, reference):
        self.total = [0] * channels
        self.scale = _FLOAT_SCALE if reference == 1 else reference

    def update(self, native, samples):
        if self.scale == _FLOAT_SCALE:
            for i, column in enumerate(samples.T):
                self.total[i] += _float_sum(column)
        else:
            # At most 32 + 16 bits per bounded PCM block.
            for i, words in enumerate(native.sum(axis=0, dtype=np.int64)):
                self.total[i] += int(words)

    def mean(self, count):
        dc = [total / (count * self.scale) for total in self.total]
        if any(total and mean == 0 for total, mean in zip(self.total, dc)):
            raise ArithmeticError("DC offset underflow")
        return dc


def rms_difference(first, other):
    if first["rms_fs"] == 0 or other["rms_fs"] == 0:
        return {"rms_difference_db": None, "rms_difference_db_reason": "zero_amplitude"}
    return {"rms_difference_db": first["rms_dbfs"] - other["rms_dbfs"]}


class Correlations:
    """Centred second moments for the first channel against each other channel."""

    def __init__(self, channels):
        self.mean = np.zeros(channels)
        self.squares = np.zeros(channels)
        self.products = np.zeros(channels - 1)

    def update(self, scaled, shift, count):
        # Measure deviations from the first sample to retain small changes
        # around a large DC offset and centre constants exactly.
        self.origin = np.ldexp(self.origin, shift) if count else scaled[0].copy()
        scaled -= self.origin
        mean = scaled.mean(axis=0)
        scaled -= mean

        # Merge centred block moments, including differences between means.
        previous = np.ldexp(self.mean, shift)
        delta = mean - previous
        fraction = len(scaled) / (count + len(scaled))
        weight = count * fraction
        self.mean = previous + delta * fraction
        self.squares = (
            np.ldexp(self.squares, 2 * shift)
            + (scaled * scaled).sum(axis=0)
            + weight * delta**2
        )
        self.products = (
            np.ldexp(self.products, shift[0] + shift[1:])
            + (scaled[:, :1] * scaled[:, 1:]).sum(axis=0)
            + weight * delta[0] * delta[1:]
        )

    def coefficient(self, i):
        if self.squares[0] == 0 or self.squares[i] == 0:
            return None
        norm = math.sqrt(self.squares[0]) * math.sqrt(self.squares[i])
        coefficient = float(self.products[i - 1]) / norm
        if not math.isfinite(coefficient):
            raise ArithmeticError("non-finite correlation")
        # Rounding the two norms can put a perfect pair just outside ±1.
        return max(-1.0, min(1.0, coefficient))

    def pairs(self, channels, count):
        first = channels[0]
        pairs = []
        for i, other in enumerate(channels[1:], 1):
            pair = {"source_indices": [first["source_index"], other["source_index"]]}
            pair.update(rms_difference(first, other))

            if count < 2:
                pair.update(correlation=None, correlation_reason="too_short")
            else:
                pair["correlation"] = self.coefficient(i)
                if pair["correlation"] is None:
                    pair["correlation_reason"] = "zero_variance"
            pairs.append(pair)
        return pairs


class NativeStatistics:
    """Whole-selection reductions with no per-window storage."""

    def __init__(self, selection):
        channels = len(selection.channels)
        self.count = 0
        self.power = Power(channels)
        self.signed = _SignedSums(channels, selection._full_scale)
        self.zeros = np.zeros(channels, dtype=np.int64)
        self.joint_zeros = 0
        self.reference = selection._full_scale
        if self.reference != 1:
            self.lower = np.zeros(channels, dtype=np.int64)
            self.upper = np.zeros(channels, dtype=np.int64)
        else:
            self.at_unity = np.zeros(channels, dtype=np.int64)
            self.above_unity = np.zeros(channels, dtype=np.int64)

    def update(self, native, samples):
        magnitude = np.abs(samples)
        zeros = samples == 0
        self.zeros += np.count_nonzero(zeros, axis=0)
        self.joint_zeros += int(np.count_nonzero(zeros.all(axis=1)))
        if self.reference != 1:
            self.lower += np.count_nonzero(native == -self.reference, axis=0)
            self.upper += np.count_nonzero(native == self.reference - 1, axis=0)
        else:
            self.at_unity += np.count_nonzero(magnitude == 1, axis=0)
            self.above_unity += np.count_nonzero(magnitude > 1, axis=0)

        scaled, shift = self.power.update(samples, magnitude)
        self.signed.update(native, samples)
        self.count += len(samples)
        return magnitude, scaled, shift

    def _limits(self, i):
        if self.reference != 1:
            return {
                "native_endpoints": {
                    "lower_word": -self.reference,
                    "upper_word": self.reference - 1,
                    "lower_count": int(self.lower[i]),
                    "upper_count": int(self.upper[i]),
                },
            }
        return {
            "native_endpoints": None,
            "native_endpoints_reason": "no_integer_words",
            "at_unity_count": int(self.at_unity[i]),
            "above_unity_count": int(self.above_unity[i]),
        }

    def summary(self, selection):
        rms = self.power.rms(self.count)
        dc = self.signed.mean(self.count)
        if not np.isfinite(dc).all():
            raise ArithmeticError("non-finite DC offset")

        channels = [
            {
                "source_index": index,
                "role": selection.metadata.channel_roles[index],
                "sample_count": self.count,
                "zero_count": int(self.zeros[i]),
                "digitally_silent": bool(self.zeros[i] == self.count),
                "limits": self._limits(i),
                "dc_fs": float(dc[i]),
                **channel_levels(self.power.peak[i], rms[i]),
            }
            for i, index in enumerate(selection.channels)
        ]
        return {
            "channels": channels,
            "joint_zero_frames": self.joint_zeros,
            "digitally_silent": self.joint_zeros == self.count,
        }


class Statistics:
    def __init__(self, selection, quiet_dbfs):
        self.native = NativeStatistics(selection)
        self.windows = RMSWindows(selection, quiet_dbfs)
        self.correlations = Correlations(len(selection.channels))

    def update(self, native, samples):
        previous = self.native.count
        magnitude, scaled, shift = self.native.update(native, samples)
        self.windows.update(magnitude)
        if samples.shape[1] > 1:
            self.correlations.update(scaled, shift, previous)

    def summary(self, selection):
        summary = self.native.summary(selection)
        channels = summary["channels"]
        for channel, windows in zip(channels, self.windows.channels(), strict=True):
            channel.update(windows)
        summary["rms_windows"] = self.windows.summary()
        summary["pairs"] = self.correlations.pairs(channels, self.native.count)
        return summary
