"""Numerical measurements on the original source grid."""

from copy import deepcopy
from dataclasses import dataclass
from importlib.metadata import version
from platform import python_version

import numpy as np

from ._formats import AudioError
from ._selection import Selection
from ._statistics import Statistics


@dataclass(frozen=True)
class Analysis:
    """Completed measurements independent of the source and its decoder."""

    _summary: dict

    def summary(self):
        """Return a JSON-compatible snapshot without sample data."""
        return deepcopy(self._summary)


def analyze(selection: Selection) -> Analysis:
    """Measure the original samples of an open selection in the requested order."""
    if not isinstance(selection, Selection):
        raise AudioError("invalid_selection", "Supply a selection from source.select()")
    info = selection.metadata
    statistics = Statistics(selection)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            for native, samples in selection._blocks():
                statistics.update(native, samples)
            summary = statistics.summary(selection)
    except ArithmeticError as exc:
        raise AudioError(
            "analysis_failed", f"Cannot represent signal statistics in binary64: {exc}"
        ) from exc

    return Analysis({
        "input": selection.summary(),
        "source_duration_seconds": info.frame_count / info.rate_hz,
        "selected_duration_seconds": selection.frame_count / info.rate_hz,
        "method": {
            "revision": 1,
            "toolkit_version": version("audio-investigation"),
            "python_version": python_version(),
            "numpy_version": np.__version__,
            "amplitude": "linear FS",
            "peak": "absolute sample peak",
            "rms": "root mean square including DC",
            "dc": "signed arithmetic mean",
            "level": "20 log10(amplitude / 1 FS) dBFS",
            "rms_difference": "first minus second in dB",
            "correlation": "dimensionless zero-lag Pearson correlation",
        },
        "limitations": [
            "Sample peak does not measure true peak between samples.",
            "Limit counts are indicators only. They cannot establish or rule out "
            "prior clipping, intersample overload or audible distortion.",
            "Exact zero counts cannot locate gaps or establish perceptual silence.",
            "Correlation does not establish physical polarity or timing alignment.",
        ],
        **summary,
    })
