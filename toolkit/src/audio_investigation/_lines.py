"""Prominence and background on the one-sided frequency grid."""

import math
from fractions import Fraction

import numpy as np

from ._formats import AudioError
from ._levels import _missing
from ._spectral import frequency


LINE_LIMIT = 10
_CONTRAST_DB = 15
_RANGE_DB = 180
_MIN_BACKGROUND = 8


def line_settings():
    return {
        "line_limit": LINE_LIMIT,
        "minimum_contrast_db": _CONTRAST_DB,
        "search_range_db": _RANGE_DB,
        "line_search": (
            "Local DFT magnitude maxima within search range of the strongest channel "
            "density per spectrum. Compare density to the median up to eight native "
            "spacings beyond each first null, including context outside the band. "
            "Keep peaks at least one full main-lobe width apart, strongest density first."
        ),
        "prominent_slices": "Count of slices passing the same search at the exact aggregate bin",
        "interference_candidate": (
            "Non-DC line prominent in at least 80% of two or more slices, "
            "unmatched or without a fundamental reference"
        ),
        "background": (
            "Median of mean densities in band excluding DC and all prominent main lobes "
            "through their first nulls. Count native centers at their nearest FFT bins."
        ),
        "minimum_background_native_bins": _MIN_BACKGROUND,
    }


class LineSearch:
    def __init__(self, grid, fundamental, hypothesis):
        self.grid = grid
        self.fundamental = self.hypothesis = None
        if fundamental is not None:
            self.fundamental = frequency(fundamental, "fundamental_hz")
            if not 0 < self.fundamental <= grid.rate / 2:
                raise AudioError("invalid_analysis", "fundamental_hz must be positive through Nyquist")
        if hypothesis is not None:
            self.hypothesis = frequency(hypothesis, "test_alias_hz")
            if self.hypothesis <= grid.rate / 2:
                raise AudioError("invalid_analysis", "test_alias_hz must be above Nyquist")
        null = grid.null_native_bins
        # Compare first-null distances on the rational grid, rounding only
        # the display values. Use the same decimal Hz basis for user inputs.
        self.spacing = Fraction(grid.rate, grid.fft)
        self.tolerance = Fraction(null * grid.rate, grid.length)
        self.low, self.high = (Fraction(str(edge)) for edge in grid.band)
        self.radius = null * grid.fft // grid.length
        self.separation = math.ceil(2 * self.tolerance / self.spacing)
        # Sample the flanks at native spacing even for a heavily padded FFT.
        steps = (null + np.arange(1, 9)) * (grid.fft / grid.length)
        offsets = np.floor(steps + 0.5).astype(int)
        self.offsets = np.concatenate((-offsets, offsets))
        # On very short grids neither flank of a central bin may fit.
        gap = int(offsets[0])
        self.unsupported = range(max(grid.first, grid.fft // 2 + 1 - gap), min(grid.stop, gap))

    def support(self):
        result = self.grid.support()
        if self.unsupported and not self.grid.reason:
            result["insufficient_line_context"] = {
                "first_bin": self.unsupported.start, "last_bin": self.unsupported.stop - 1,
            }
        return result

    def settings(self):
        result = {**line_settings(), "match_tolerance_hz": self.grid.half_width}
        for name, value in (("fundamental_hz", self.fundamental), ("test_alias_hz", self.hypothesis)):
            if value is None:
                result.update(_missing(name, "not_requested"))
            else:
                result[name] = value
        return result

    def harmonic(self, index, indices):
        if self.fundamental is None:
            return {"status": "not_requested"}
        grid = self.grid
        hz = index * self.spacing
        # Bound the order interval without enumerating multiples of a tiny reference.
        step = Fraction(str(self.fundamental))
        first = max(1, math.ceil((hz - self.tolerance) / step))
        last = math.floor(min(Fraction(grid.rate, 2), hz + self.tolerance) / step)
        if first > last or not index:
            return {"status": "unmatched"}
        if first != last:
            return {"status": "ambiguous", "first_order": first, "last_order": last}
        target = first * step
        if not self.low <= target <= self.high:
            return {"status": "outside_band", "target_hz": float(target)}
        shared = any(k != index and abs(k * self.spacing - target) <= self.tolerance for k in indices)
        return {
            "status": "ambiguous" if shared else "matched",
            "order": first, "target_hz": float(target), "offset_hz": float(hz - target),
        }

    def alias(self, indices):
        if self.hypothesis is None:
            return {"status": "not_requested"}
        grid = self.grid
        remainder = Fraction(str(self.hypothesis)) % grid.rate
        fold = min(remainder, grid.rate - remainder)
        result = {
            "hypothesis_hz": self.hypothesis, "sampling_rate_hz": grid.rate,
            "predicted_fold_hz": float(fold), "tolerance_hz": grid.half_width,
            "in_band": self.low <= fold <= self.high,
        }
        if not result["in_band"]:
            return {**result, "status": "outside_band"}
        if grid.reason:
            return {**result, "status": grid.reason}
        matches = [
            {"bin": k, "frequency_hz": grid.hz(k), "offset_hz": float(k * self.spacing - fold)}
            for k in indices if abs(k * self.spacing - fold) <= self.tolerance
        ]
        nearest = min(grid.stop - 1, max(grid.first, round(fold / self.spacing)))
        if not matches and nearest in self.unsupported:
            return {**result, "status": "insufficient_line_context"}
        status = "ambiguous" if len(matches) > 1 else "matched" if matches else "no_match"
        return {**result, "status": status, "matches": matches}

    def prominent(self, density):
        """Return separated maxima and their local reference densities, strongest first."""
        maximum = density.max()
        if not maximum:
            return {}
        # Undo the one-sided doubling for neighbor comparisons at DC and Nyquist.
        shape = density.copy()
        shape[1:(self.grid.fft + 1) // 2] *= 0.5
        rising = shape[1:] > shape[:-1]
        candidates = (density > 0) & (density >= maximum * 10 ** (-_RANGE_DB / 10))
        candidates[1:] &= rising
        candidates[:-1] &= ~rising
        indices = np.flatnonzero(candidates)
        neighbors = indices[:, None] + self.offsets
        valid = (neighbors >= 0) & (neighbors < len(density))
        supported = valid.any(axis=1)
        if not supported.any():
            return {}
        samples = density[neighbors.clip(0, len(density) - 1)]
        samples[~valid] = np.nan
        reference = np.nanmedian(samples[supported], axis=1)
        indices = indices[supported]
        strong = density[indices] * 10 ** (-_CONTRAST_DB / 10) >= reference
        indices, reference = indices[strong], reference[strong]

        result = {}
        masked = np.zeros(len(density), dtype=bool)
        for rank in np.argsort(-density[indices], kind="stable"):
            index = int(indices[rank])
            if not masked[index]:
                result[index] = float(reference[rank])
                masked[max(0, index - self.separation + 1):index + self.separation] = True
        return result

    def background_mask(self, peaks):
        """The same mask drives the estimate and the optional local evidence."""
        grid = self.grid
        mask = np.zeros(grid.fft // 2 + 1, dtype=bool)
        mask[max(1, grid.first):grid.stop] = True
        for index in peaks:
            mask[max(0, index - self.radius):index + self.radius + 1] = False
        return mask

    def background(self, density, mask):
        grid = self.grid
        native = np.arange(grid.length // 2 + 1, dtype=float)
        hz = native * grid.rate / grid.length
        nearest = np.floor(native * grid.fft / grid.length + 0.5).astype(int)
        # An odd FFT has no Nyquist bin. Round its half-bin tie down.
        included = (hz >= grid.band[0]) & (hz <= grid.band[1]) & mask[nearest.clip(max=len(mask) - 1)]
        count = int(included.sum())
        bins = int(mask.sum())
        result = {
            "included_bins": bins,
            "excluded_bins": grid.stop - grid.first - bins,
            "included_native_bins": count,
        }
        if count < _MIN_BACKGROUND:
            for name in ("density_fs2_hz", "density_db"):
                result.update(_missing(name, "insufficient_background_bins"))
        else:
            value = float(np.median(density[mask]))
            result["density_fs2_hz"] = value
            if value:
                result["density_db"] = 10 * math.log10(value)
            else:
                result.update(_missing("density_db", "zero_power"))
        return result


def prominence(density, reference, count, total):
    evidence = {
        "local_density_fs2_hz": reference,
        "prominent_slices": int(count),
        "persistence": int(count) / total,
    }
    if reference:
        evidence["contrast_db"] = 10 * (math.log10(density) - math.log10(reference))
    else:
        evidence.update(_missing("contrast_db", "zero_reference_power"))
    return evidence
