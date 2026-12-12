"""Bounded, unweighted reductions over selected frames."""

from itertools import chain
import math
import sys

import numpy as np


def _level(name, amplitude):
    if amplitude == 0:
        return {name: None, f"{name}_reason": "zero_amplitude"}
    return {name: 20 * math.log10(amplitude)}


class _SignedSums:
    """Preserve small DC residuals when large samples cancel across reads."""

    def __init__(self, channels, frames):
        self.total = np.zeros(channels)
        self.residual = np.zeros(channels)
        self.shift = np.zeros(channels, dtype=int)
        self.max_exponent = sys.float_info.max_exp - frames.bit_length()

    def update(self, samples, exponent):
        # Unlike power, a signed sum can depend entirely on the smallest
        # samples. Scale only if summing a full interval risks overflow.
        shift = np.maximum(exponent - self.max_exponent, 0)
        if shift.any():
            with np.errstate(under="raise"):
                samples = np.ldexp(samples, -shift)
                self.total = np.ldexp(self.total, self.shift - shift)
                self.residual = np.ldexp(self.residual, self.shift - shift)
            self.shift = shift
        for i, column in enumerate(samples.T):
            carry = self.total[i], self.residual[i]
            values = memoryview(column)
            total = math.fsum(chain(carry, values))
            self.residual[i] = math.fsum(chain(carry, values, (-total,)))
            self.total[i] = total

    def mean(self, count):
        dc = np.ldexp(self.total / count, self.shift)
        if np.any((self.total != 0) & (dc == 0)):
            raise ArithmeticError("DC offset underflow")
        return dc


class _Correlations:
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

    def pairs(self, channels, count):
        first = channels[0]
        pairs = []
        for i, other in enumerate(channels[1:], 1):
            pair = {"source_indices": [first["source_index"], other["source_index"]]}
            if first["rms_fs"] == 0 or other["rms_fs"] == 0:
                pair.update(rms_difference_db=None, rms_difference_db_reason="zero_amplitude")
            else:
                pair["rms_difference_db"] = first["rms_dbfs"] - other["rms_dbfs"]

            if count < 2:
                pair.update(correlation=None, correlation_reason="too_short")
            elif self.squares[0] == 0 or self.squares[i] == 0:
                pair.update(correlation=None, correlation_reason="zero_variance")
            else:
                norm = math.sqrt(self.squares[0]) * math.sqrt(self.squares[i])
                coefficient = float(self.products[i - 1]) / norm
                if not math.isfinite(coefficient):
                    raise ArithmeticError("non-finite correlation")
                # Rounding the two norms can put a perfect pair just outside ±1.
                pair["correlation"] = max(-1.0, min(1.0, coefficient))
            pairs.append(pair)
        return pairs


class Statistics:
    def __init__(self, selection):
        channels = len(selection.channels)
        self.count = 0
        self.peak = np.zeros(channels)
        self.exponent = np.zeros(channels, dtype=int)
        self.signed = _SignedSums(channels, selection.frame_count)
        self.squares = np.zeros(channels)
        self.zeros = np.zeros(channels, dtype=np.int64)
        self.joint_zeros = 0
        self.correlations = _Correlations(channels)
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

        self.peak = np.maximum(self.peak, magnitude.max(axis=0))
        # Keep each channel's largest magnitude in [0.5, 1) before squaring.
        # Power-of-two shifts also preserve adjacent codes. Rescale earlier
        # sums whenever a later block changes the exponent.
        exponent = np.frexp(self.peak)[1]
        shift = self.exponent - exponent
        self.exponent = exponent
        # A bounded PCM block sums exactly in binary64 (at most 32 + 16 bits).
        terms = samples.sum(axis=0, keepdims=True) if self.reference != 1 else samples
        self.signed.update(terms, exponent)
        scaled = np.ldexp(samples, -exponent, order="F")
        self.squares = np.ldexp(self.squares, 2 * shift) + (scaled * scaled).sum(axis=0)
        if samples.shape[1] > 1:
            self.correlations.update(scaled, shift, self.count)
        self.count += len(samples)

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
        rms = np.ldexp(np.sqrt(self.squares / self.count), self.exponent)
        dc = self.signed.mean(self.count)
        # Tiny contributions to a scaled sum can round away. A nonzero
        # measurement rounding all the way to silence is a failed analysis.
        if not np.isfinite(rms).all() or not np.isfinite(dc).all():
            raise ArithmeticError("non-finite RMS or DC offset")
        if np.any((self.peak != 0) & (rms == 0)):
            raise ArithmeticError("RMS underflow")

        channels = [
            {
                "source_index": index,
                "role": selection.metadata.channel_roles[index],
                "sample_count": self.count,
                "zero_count": int(self.zeros[i]),
                "digitally_silent": bool(self.zeros[i] == self.count),
                "limits": self._limits(i),
                "peak_fs": float(self.peak[i]),
                "rms_fs": float(rms[i]),
                "dc_fs": float(dc[i]),
                **_level("peak_dbfs", self.peak[i]),
                **_level("rms_dbfs", rms[i]),
            }
            for i, index in enumerate(selection.channels)
        ]
        return {
            "channels": channels,
            "joint_zero_frames": self.joint_zeros,
            "digitally_silent": self.joint_zeros == self.count,
            "pairs": self.correlations.pairs(channels, self.count),
        }
