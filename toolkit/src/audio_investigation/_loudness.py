"""Integrated loudness of the selected programme on its source grid."""

from collections import deque
import math

import numpy as np

from ._levels import _allocate, _missing
from ._weighting import KFilter, programme_channels


_OFFSET_LUFS = -0.691
_ABSOLUTE_GATE_LUFS = -70.0
_ABSOLUTE_GATE_RMS = 10 ** ((_ABSOLUTE_GATE_LUFS - _OFFSET_LUFS) / 20)


def block_offset(index, rate):
    """Round each nominal 100 ms offset independently, with ties up."""
    return (index * rate + 5) // 10


class _BlockPower:
    """Keep weighted energy scaled until the whole block is available."""

    def __init__(self):
        self.peak = self.energy = 0.0

    def add(self, peak, energy):
        if peak > self.peak:
            self.energy *= (self.peak / peak) ** 2
            self.peak = peak
        self.energy += energy * (peak / self.peak) ** 2

    def rms(self, width):
        # Store power in root form. A valid float input can have representable
        # RMS and LUFS even when its square overflows binary64.
        rms = self.peak * math.sqrt(self.energy / width)
        if not math.isfinite(rms) or (self.peak and rms == 0):
            raise ArithmeticError("Unrepresentable K-weighted block power")
        return rms


def _survivors(block_rms, threshold, exponent):
    """Strict gate in linear units, returning the mean power at a common scale."""
    total = 0.0
    count = 0
    for start in range(0, len(block_rms), 65536):
        chunk = block_rms[start:start + 65536]
        keep = chunk > threshold
        count += int(np.count_nonzero(keep))
        scaled = np.ldexp(chunk, -exponent)
        total += float(np.sum(np.square(scaled), where=keep))
    return count, total / count if count else None


def _gate(block_rms):
    # The scale cancels on conversion back to FS. Compare in root power
    # to avoid rounding a boundary through a log and its inverse.
    peak = float(block_rms.max())
    if not math.isfinite(peak):
        raise ArithmeticError("Non-finite K-weighted block power")
    exponent = math.frexp(peak)[1]
    count, mean = _survivors(block_rms, _ABSOLUTE_GATE_RMS, exponent)
    if not count:
        return {
            "absolute_count": 0,
            "final_count": 0,
            **_missing("relative_gate_rms_fs", "below_gate"),
            **_missing("relative_gate_lufs", "below_gate"),
            **_missing("integrated_lufs", "below_gate"),
        }

    # Ten LU below the absolute survivors' mean is one tenth their power.
    relative = math.ldexp(math.sqrt(mean / 10), exponent)
    final, power = _survivors(block_rms, max(_ABSOLUTE_GATE_RMS, relative), exponent)
    integrated = math.ldexp(math.sqrt(power), exponent)
    return {
        "absolute_count": count,
        "relative_gate_rms_fs": relative,
        "relative_gate_lufs": _OFFSET_LUFS + 20 * math.log10(relative),
        "final_count": final,
        "integrated_lufs": _OFFSET_LUFS + 20 * math.log10(integrated),
    }


class Loudness:
    def __init__(self, selection, loudness_weights):
        self.start = selection.start_frame
        self.frames = selection.frame_count
        self.rate = selection.metadata.rate_hz
        self.width = (4 * self.rate + 5) // 10
        self.channels = programme_channels(selection, loudness_weights)
        self.missing = [
            c["source_index"] for c in self.channels if c["power_weight"] is None
        ]
        self.reason = None
        if not 8000 <= self.rate <= 1048575:
            self.reason = "unsupported_rate"
        elif self.missing:
            self.reason = "missing_assignment"
        elif all(c["excluded"] for c in self.channels):
            self.reason = "all_excluded"
        elif self.frames < self.width:
            self.reason = "too_short"

        self.count = 0
        self.covered = 0
        self.completed = self.position = 0
        self.active = deque()
        if not self.reason:
            # Last j satisfying round(j * rate / 10) + width <= frames.
            self.count = 1 + (10 * (self.frames - self.width) + 4) // self.rate
            self.covered = block_offset(self.count - 1, self.rate) + self.width
            self.columns = [i for i, c in enumerate(self.channels) if not c["excluded"]]
            self.weights = np.array([self.channels[i]["power_weight"] for i in self.columns])
            self.filter = KFilter(self.rate, len(self.columns))
        self.block_rms = _allocate((self.count,), "loudness blocks")

    def update(self, samples):
        if self.position == self.covered:
            return
        # Neither excluded columns nor the incomplete tail enter the filter.
        stop = min(self.position + len(samples), self.covered)
        samples = samples[:stop - self.position]
        if len(self.columns) != samples.shape[1]:
            samples = samples[:, self.columns]
        filtered = self.filter.update(samples)

        # Split at both starts and stops. A rounded stop can be one frame
        # either side of the next start, so four fixed hops need not fit.
        while self.position < stop:
            started = self.completed + len(self.active)
            if started < self.count and self.position == block_offset(started, self.rate):
                self.active.append(_BlockPower())
                started += 1
            first_end = block_offset(self.completed, self.rate) + self.width
            end = min(stop, first_end)
            if started < self.count:
                end = min(end, block_offset(started, self.rate))
            size = end - self.position
            self._accumulate(filtered[:size])
            if end == first_end:
                self.block_rms[self.completed] = self.active.popleft().rms(self.width)
                self.completed += 1
            self.position = end
            filtered = filtered[size:]

    def _accumulate(self, samples):
        # Reduce each disjoint piece once. Normalizing a one-frame piece by
        # the full width here could underflow during a long filter decay.
        peak = float(np.max(np.abs(samples)))
        if peak:
            samples /= peak
            squares = np.einsum("ij,ij->j", samples, samples)
            energy = float(squares @ self.weights)
            for block in self.active:
                block.add(peak, energy)

    def _blocks(self):
        # The fractional part of j * rate / 10 repeats after ten hops.
        steps = {
            block_offset(i, self.rate) - block_offset(i - 1, self.rate)
            for i in range(1, min(self.count, 11))
        }
        return {
            "width_frames": self.width,
            "hop_rule": "round(j * rate_hz / 10) from selection start, ties up",
            "step_frames": sorted(steps),
            "count": self.count,
            "covered_interval": {
                "start_frame": self.start,
                "stop_frame": self.start + self.covered,
            } if self.count else None,
            "unused_tail_frames": self.frames - self.covered,
        }

    def summary(self):
        if self.completed != self.count:
            raise ArithmeticError("Incomplete loudness blocks")
        result = {
            "rate_hz": self.rate,
            "profile": "ITU-R BS.1770-5 integrated LUFS estimate relative to nominal full scale",
            "k_weighting": (
                "Annex 1 tables at 48000 Hz, otherwise mapped poles and zeros "
                "matched at 997 Hz. Filter starts at rest at selection start."
            ),
            "channels": self.channels,
            "unresolved_indices": self.missing,
            "blocks": self._blocks(),
            "absolute_gate_lufs": _ABSOLUTE_GATE_LUFS,
            "absolute_gate_rms_fs": _ABSOLUTE_GATE_RMS,
            "weighted_rms": (
                "Square root of the sum of K-weighted channel mean squares times "
                "their power weights, in FS. Level = -0.691 + 20 log10(RMS / 1 FS) LUFS."
            ),
            "gating": (
                "Average weighted powers strictly above both gates. The relative gate "
                "is 10 LU below the level of the absolute survivors' mean power."
            ),
            "limitations": [
                "The crop excludes prior filter history. Speaker positions are nominal.",
                "Supported rates are 8000 through 1048575 Hz. The 0.1 dB filter gain target "
                "applies from 20 Hz to the lesser of Nyquist and 20 kHz. Ultrasonic energy "
                "can contribute.",
                "No claim of compliance, audibility or subjective loudness of tones.",
            ],
        }
        if self.reason:
            result.update(_missing("integrated_lufs", self.reason))
            result.update(_missing("relative_gate_lufs", self.reason))
            result.update(_missing("relative_gate_rms_fs", self.reason))
            result.update(absolute_count=0, final_count=0)
        else:
            result.update(_gate(self.block_rms))
        return result
