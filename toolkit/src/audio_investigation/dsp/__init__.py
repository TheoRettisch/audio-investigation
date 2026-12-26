"""Offline DSP design and verification. No backend discovery or live effects."""

from .artifacts import Variant, emit, file_design, import_config, load_variant
from .graph import Graph, Stage, compare_graphs, inspect_graph, parse_graph
from .simulation import Limits, Processor, render, render_recording
from .verification import verify
from .engine import compare_engine
from .equipment import gain_budget, intersect_limits, protect_output, rebalance, virtual_profile
from .eligibility import decide, screen
from .latency import latency_report, processing_cost
from .design import correction, design_filters
from .crossover import crossover_design, evaluate_crossovers, summation
from .targets import targets
from .prediction import (
    discrepancy, freeze_prediction, reserve_prediction, review_prediction, revoke_control, verify_prediction,
)

__all__ = [
    "discrepancy", "freeze_prediction", "reserve_prediction", "review_prediction",
    "revoke_control", "verify_prediction",
    "crossover_design", "evaluate_crossovers", "summation", "targets",
    "correction", "design_filters",
    "decide", "screen", "latency_report", "processing_cost",
    "gain_budget", "intersect_limits", "protect_output", "rebalance", "virtual_profile",
    "compare_engine",
    "Limits", "Processor", "render", "render_recording", "verify",
    "Graph", "Stage", "Variant", "compare_graphs", "emit", "file_design", "import_config",
    "inspect_graph", "load_variant", "parse_graph",
]
