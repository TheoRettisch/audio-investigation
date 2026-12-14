"""Complete source-rate windows shared by spectral measurements and views."""

from fractions import Fraction
import math
from numbers import Real
import sys

import numpy as np

from ._formats import AudioError
from ._results import integer_setting
from ._selection import Selection


def frequency(value, name):
    if isinstance(value, Real) and not isinstance(value, bool):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise AudioError("invalid_analysis", f"{name} must be a finite frequency in Hz")


def _band(band_hz, rate):
    if band_hz is None:
        return 0.0, rate / 2
    if isinstance(band_hz, np.ndarray) and band_hz.ndim == 1 and len(band_hz) == 2:
        band_hz = tuple(band_hz)
    if isinstance(band_hz, (tuple, list)) and len(band_hz) == 2:
        low, high = (frequency(edge, "band_hz") for edge in band_hz)
        if 0 <= low < high <= rate / 2:
            return low, high
    raise AudioError("invalid_analysis", f"band_hz requires 0 <= LOW < HIGH <= {rate / 2} Hz")


class WindowGrid:
    """Complete spectral windows over a block stream on one stated clock."""

    _NULL_BINS = {"hann": 2, "boxcar": 1}

    @staticmethod
    def bin_center(index, rate, frames):
        return Fraction(index * rate, frames)

    @classmethod
    def first_null(cls, window, rate, window_frames):
        return cls.bin_center(cls._NULL_BINS[window], rate, window_frames)

    def __init__(
        self, selection, rate_hz, *, window="hann", window_frames=None, hop_frames=None,
        fft_frames=None, band_hz=None,
    ):
        if not isinstance(window, str) or window not in self._NULL_BINS:
            raise AudioError("invalid_analysis", "Choose window='hann' or 'boxcar'")
        self.selection = selection
        self.rate = rate_hz
        self.window = window
        available = selection.frame_count
        if window_frames is None:
            self.length = max(4, min((self.rate + 5) // 10, available))
        else:
            self.length = integer_setting(window_frames, "window_frames", 4)
        self.hop = self.length // 2 if hop_frames is None else integer_setting(hop_frames, "hop_frames")
        if self.hop > self.length:
            raise AudioError("invalid_analysis", "hop_frames cannot exceed window_frames")
        self.fft = self.length if fft_frames is None else integer_setting(fft_frames, "fft_frames", self.length)
        self.band = _band(band_hz, self.rate)
        if self.fft > sys.maxsize // (16 * len(selection.channels)):
            raise AudioError(
                "resource_exhausted", "Spectral workspace too large. Reduce FFT size or channels."
            )
        self.exact_band = tuple(Fraction(str(edge)) for edge in self.band)
        self.spacing = self.bin_center(1, self.rate, self.fft)
        self.native_spacing = self.bin_center(1, self.rate, self.length)
        self.null_native_bins = self._NULL_BINS[window]
        self.half_width = self.first_null(window, self.rate, self.length)
        self.first, self.stop = self._band_bounds(self.spacing)
        self.native_first, self.native_stop = self._band_bounds(self.native_spacing)
        self.reason = None
        if available < self.length:
            self.reason = "insufficient_frames"
        elif self.first == self.stop:
            self.reason = "no_bin_centers"
        self.count = self.extra_hop = 0
        if not self.reason:
            hops, self.extra_hop = divmod(available - self.length, self.hop)
            self.count = 1 + hops + bool(self.extra_hop)
        # Exact sums for a periodic Hann of length >= 4 and for a rectangle.
        hann = self.window == "hann"
        self.weight_sum = self.length * (0.5 if hann else 1)
        self.energy = self.length * (0.375 if hann else 1)
        self.enbw = self.rate * self.energy / self.weight_sum**2

    def _band_bounds(self, spacing):
        low, high = self.exact_band
        return math.ceil(low / spacing), math.floor(high / spacing) + 1

    def nearest_fft_bins(self, first, stop):
        """Round native indices or offsets to FFT bins, taking half ties up."""
        half = self.length // 2
        if (stop - 1) * self.fft + half > np.iinfo(np.int64).max:
            # The product can exceed int64 even when the bin numbers fit.
            return np.fromiter(((k * self.fft + half) // self.length for k in range(first, stop)),
                               dtype=np.int64)
        return (np.arange(first, stop, dtype=np.int64) * self.fft + half) // self.length

    def hz(self, index):
        return index * self.rate / self.fft

    def settings(self):
        return {
            "rate_hz": self.rate,
            "window": self.window,
            "window_frames": self.length,
            "window_seconds": self.length / self.rate,
            "hop_frames": self.hop,
            "hop_seconds": self.hop / self.rate,
            "overlap_frames": self.length - self.hop,
            "placement": "Complete windows from crop start, final window ends at crop stop",
            "center_frame": "start_frame + window_frames / 2",
            "detrend": False,
            "fft_frames": self.fft,
            "zero_padding_frames": self.fft - self.length,
            "band_hz": self.band,
            "bins": "k * rate_hz / fft_frames, both band edges inclusive",
            "bin_spacing_hz": float(self.spacing),
            "native_spacing_hz": float(self.native_spacing),
            "enbw_hz": self.enbw,
            "main_lobe_width_hz": float(2 * self.half_width),
            "window_sum": self.weight_sum,
            "window_sum_squares": self.energy,
            "one_sided": "g = 1 at DC and even-FFT Nyquist, 2 elsewhere",
            "peak_fs": "g * abs(DFT) / window_sum",
            "density_fs2_hz": "g * abs(DFT)^2 / (rate_hz * window_sum_squares)",
        }

    def limitations(self):
        notes = [
            "Hop sets time sampling. Each slice spans the entire window.",
            "Padding samples the same main lobe more densely. Nearby components within "
            "its first-null width may be unresolved. Off-bin leakage and overlap can "
            "bias peak frequencies and amplitudes.",
        ]
        if self.window == "hann":
            notes.append("Periodic Hann attenuates edges and gives zero weight to the first frame.")
        if self.extra_hop:
            notes.append("The shorter final hop gives extra weight to the end of the crop.")
        return notes

    def support(self):
        result = {
            "status": self.reason or "measured",
            "source_indices": list(self.selection.channels),
            "slice_count": self.count,
            "bin_count": self.stop - self.first,
        }
        if self.stop > self.first:
            result.update(
                first_bin=self.first, last_bin=self.stop - 1,
                first_hz=self.hz(self.first), last_hz=self.hz(self.stop - 1),
            )
        if self.count:
            result.update(start_frame=self.selection.start_frame, stop_frame=self.selection.stop_frame)
        if self.extra_hop:
            result.update(
                final_hop_frames=self.extra_hop, final_overlap_frames=self.length - self.extra_hop,
            )
        return result

    def windows(self):
        """Yield absolute starts and a borrowed frames-by-channels buffer."""
        if not self.count:
            return
        view = self.selection
        pending = np.empty((self.length, len(view.channels)))
        start = view.start_frame
        filled = 0
        for _, block in view._blocks():
            while len(block):
                part = block[:self.length - filled]
                pending[filled:filled + len(part)] = part
                filled += len(part)
                block = block[len(part):]
                if filled == self.length:
                    yield start, pending
                    step = min(self.hop, view.stop_frame - (start + self.length))
                    if not step:
                        return
                    start += step
                    filled -= step
                    pending[:filled] = pending[step:]
        raise ArithmeticError("incomplete spectral windows")

    def factors(self):
        factors = np.full(self.fft // 2 + 1, 2.0)
        factors[0] = 1
        if self.fft % 2 == 0:
            factors[-1] = 1
        return factors

    def spectra(self, windows=None):
        """Transform complete windows from the grid or a local attack buffer."""
        if not self.count:
            return
        weights = np.hanning(self.length + 1)[:-1] if self.window == "hann" else np.ones(self.length)
        g = self.factors()
        for start, samples in self.windows() if windows is None else windows:
            # Scale each channel independently before the transform. Restore powers
            # only after normalization so intermediate squares need not fit.
            weighted = samples.T * weights
            if np.any((weighted == 0) & (samples.T != 0) & (weights != 0)):
                raise ArithmeticError("windowed sample underflow")
            shift = np.frexp(np.max(np.abs(weighted), axis=1, keepdims=True))[1]
            magnitude = np.abs(np.fft.rfft(np.ldexp(weighted, -shift), n=self.fft))
            peak = np.ldexp(magnitude * (g / self.weight_sum), shift)
            density = np.ldexp(magnitude**2 * (g / (self.rate * self.energy)), 2 * shift)
            if not np.isfinite(density).all() or np.any((magnitude != 0) & (density == 0)):
                raise ArithmeticError("spectral density outside binary64 range")
            yield start, peak, density


class SpectralGrid(WindowGrid):
    def __init__(self, selection, **settings):
        if not isinstance(selection, Selection):
            raise AudioError("invalid_selection", "Supply a selection from source.select()")
        selection._source._check_open()
        super().__init__(selection, selection.metadata.rate_hz, **settings)
