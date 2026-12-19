"""Tools for offline investigation of audio recordings."""

from ._analysis import analyze
from ._comparison import compare
from ._comparison_plot import plot_comparison
from ._comparison_render import render_comparison
from ._details import local_output
from ._events import candidate_binding, candidate_selection, detect_events
from ._formats import AudioError, RawPCM
from ._input import open_audio
from .investigation import InvestigationRecord
from .experiment import ExperimentPlan
from .verification import VerificationReport, verify_predictions
from ._manifest import read_preparation
from .stimuli import generate_stimuli
from ._mapping import map_interval, map_position
from ._plot import plot
from ._render import paired_output, render, render_group, render_output
from ._spectrum import spectrum

__all__ = [
    "AudioError", "RawPCM", "InvestigationRecord", "ExperimentPlan", "open_audio", "analyze", "compare",
    "detect_events", "candidate_binding",
    "candidate_selection", "spectrum", "plot", "local_output", "render", "render_group",
    "render_output", "plot_comparison", "paired_output", "render_comparison",
    "map_interval", "map_position", "generate_stimuli", "read_preparation",
    "VerificationReport", "verify_predictions",
]
