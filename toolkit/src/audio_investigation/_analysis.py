"""Numerical measurements on the original source grid."""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from importlib.metadata import version
import math
from numbers import Real
from platform import python_version

import numpy as np

from ._details import publish_details
from ._formats import AudioError
from ._loudness import Loudness
from ._selection import Selection
from ._statistics import Statistics


@contextmanager
def memory_guard(operation):
    """Cover temporary buffers and Python objects outside the pre-sized arrays."""
    try:
        yield
    except MemoryError as exc:
        raise AudioError(
            "resource_exhausted",
            f"Insufficient memory for {operation}. Reduce the selection or free memory.",
        ) from exc


@dataclass(frozen=True)
class Analysis:
    """Completed measurements independent of the source and its decoder."""

    _summary: dict
    _window_rms_fs: np.ndarray = field(repr=False, compare=False)
    _block_rms_fs: np.ndarray = field(repr=False, compare=False)
    _k_weighting_sos: list = field(repr=False, compare=False)

    @memory_guard("the analysis summary")
    def summary(self):
        """Return a JSON-compatible snapshot without sample data."""
        return deepcopy(self._summary)

    @memory_guard("analysis detail export")
    def write_details(self, path):
        """Publish a new local JSON file and return a summary naming it."""
        return publish_details(
            path, self.summary(), self._window_rms_fs, self._block_rms_fs, self._k_weighting_sos
        )


def _quiet_threshold(value):
    if value is None:
        return None
    if isinstance(value, Real) and not isinstance(value, bool):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise AudioError("invalid_analysis", "quiet_dbfs must be a finite number")


@memory_guard("signal analysis")
def analyze(selection: Selection, *, quiet_dbfs=None, loudness_weights=None) -> Analysis:
    """Measure an open selection, optionally counting windows at or below quiet_dbfs.

    Bind loudness_weights by (source index, power weight) for every selected channel.
    """
    if not isinstance(selection, Selection):
        raise AudioError("invalid_selection", "Supply a selection from source.select()")
    info = selection.metadata
    quiet_dbfs = _quiet_threshold(quiet_dbfs)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            loudness = Loudness(selection, loudness_weights)
            statistics = Statistics(selection, quiet_dbfs)
            for native, samples in selection._blocks():
                statistics.update(native, samples)
                loudness.update(samples)
            summary = statistics.summary(selection)
            summary["loudness"] = loudness.summary()
    except ArithmeticError as exc:
        raise AudioError(
            "analysis_failed", f"Cannot represent measurements in binary64: {exc}"
        ) from exc

    sections = loudness.filter.sections.tolist() if loudness.count else []
    return Analysis({
        "input": selection.summary(),
        "source_duration_seconds": info.frame_count / info.rate_hz,
        "selected_duration_seconds": selection.frame_count / info.rate_hz,
        "method": {
            "revision": 5,
            "toolkit_version": version("audio-investigation"),
            "python_version": python_version(),
            "numpy_version": np.__version__,
            "scipy_version": version("scipy"),
            "amplitude": "linear FS",
            "peak": "absolute sample peak",
            "rms": "root mean square including DC",
            "dc": "signed arithmetic mean",
            "level": "20 log10(amplitude / 1 FS) dBFS",
            "rms_windows": (
                "consecutive rectangular windows from selection start, "
                "100 ms rounded once to nearest frame, ties up, minimum one frame"
            ),
            "quiet": "complete windows with RMS at or below quiet_dbfs, including zeros",
            "crest": "sample peak level minus whole-selection RMS level in dB",
            "window_spread": (
                "P90 minus P10 in dB over all complete RMS windows including zeros, "
                "one-based ranks ceil(p * count), minimum 10 windows"
            ),
            "rms_difference": "first minus second in dB",
            "correlation": "dimensionless zero-lag Pearson correlation",
        },
        "limitations": [
            "Sample peak does not measure true peak between samples.",
            "Limit counts are indicators only. They cannot establish or rule out "
            "prior clipping, intersample overload or audible distortion.",
            "Exact zero counts cannot locate gaps or establish perceptual silence.",
            "Window spread depends on crop boundaries and can hide brief excursions. "
            "It measures neither device dynamic range nor loudness range.",
            "Correlation does not establish physical polarity or timing alignment.",
        ],
        **summary,
    }, statistics.windows.rms, loudness.block_rms, sections)
