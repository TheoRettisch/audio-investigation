"""Numerical probes and cross-rate checks, with no executable dependency."""

from itertools import combinations
import math

import numpy as np

from .._formats import AudioError
from ._io import distinct_rates, identity, number, require
from .artifacts import load_variant, manifest_rates
from .graph import compare_graphs
from .simulation import MAX_VALUES, Limits, compare_samples, peak, reference_traces, render, tail_length

# A failure to compute is evidence about availability, never a successful check.
READ_ERRORS = (ValueError, KeyError, OSError, ArithmeticError, IndexError, TypeError, AttributeError, AudioError)
PROBES = "dsp-probes-v1"


def probes(graph):
    """Cold start for each family. Preserve a whole-block suffix of actual zero input."""
    block = graph.block_size
    tail = tail_length(graph)
    inputs = graph.inputs
    level = 0.125
    width = max([inputs] + [len(stage.matrix) for stage in graph.stages])
    length = max(8192, 8 * block)
    count = block * math.ceil((length + tail + block) / block)
    require(width * count * (len(graph.stages) + 2) <= MAX_VALUES,
            "Probe traces exceed offline budget")
    for channel in range(inputs):
        x = np.zeros((count, inputs))
        x[0, channel] = level
        yield f"input-{channel}", x
    yield "silence", np.zeros((count, inputs))
    x = np.zeros((count, inputs))
    x[[0, block - 1, block, length - 1]] = level
    yield "concurrent", x
    if inputs > 1:
        opposite = x.copy()
        opposite[:, 1::2] *= -1
        yield "opposing", opposite
    # Distinct signed transients straddle a processor block, then an ascending sweep
    # and independent sustained channels exercise accumulation and cross-coupling.
    x = np.zeros((count, inputs))
    index = np.arange(inputs)
    x[block - 1 + index, index] = level * (-1.) ** index
    yield "transient", x
    x = np.zeros((count, inputs))
    n = np.arange(length)[:, None]
    x[:length] = level * np.sin(2 * np.pi * (.0005 * n + .21 * n**2 / length) + index)
    yield "sweep", x
    x = np.zeros((count, inputs))
    x[:length] = np.random.default_rng(20261226).uniform(-level, level, (length, inputs))
    yield "sustained", x


def sample_identity(values):
    return {"frames": len(values), "channels": values.shape[1], "format": "F64_LE",
            **identity(np.asarray(values, dtype="<f8").tobytes())}


def _probe(variant, name, samples, limits, hz):
    graph = variant.graph
    blocks = [[] for _ in graph.stages]
    output = render(graph, samples, trace=lambda i, block: blocks[i].append(block))
    expected = samples
    stages = []
    for index, expected in enumerate(reference_traces(variant.expected, samples)):
        actual = np.concatenate(blocks[index]) if index < len(blocks) else None
        if actual is None or actual.shape != expected.shape:
            stages.append({"index": index, "passed": False, "reason": "Unexpected stage width"})
            continue
        stages.append({"index": index, "name": variant.expected.stages[index].name,
                       **compare_samples(actual, expected, limits)})
    final = compare_samples(output, expected, limits)
    result = {"name": name, "input": sample_identity(samples), "output": sample_identity(output),
              "intermediates": stages, "final": final,
              "passed": len(blocks) == len(stages) and all(s["passed"] for s in stages)
              and final["passed"]}
    if name.startswith("input-") and len(hz):
        source = int(name.split("-")[-1])
        channels = [r["output"] for r in graph.routes() if r["linear"]]
        if channels:
            predicted = graph.transfer(hz, outputs=channels)[:, :, source] * samples[0, source]
            t = np.arange(len(output)) / graph.rate_hz
            measured = np.array([np.exp(-2j * np.pi * f * t) @ output[:, channels] for f in hz])
            error = peak(measured - predicted)
            result["transfer"] = {"hz": list(hz), "outputs": channels,
                                  "max_complex_error_fs": error,
                                  "tail_peak_fs": peak(output[-graph.block_size:]),
                                  "passed": error <= limits.absolute_fs}
            result["passed"] &= result["transfer"]["passed"]
    return result


def verify_variant(variant, *, hz=(), limits=Limits()):
    graph = variant.graph
    supported = [float(f) for f in hz if number(f, "frequency", 0) <= graph.rate_hz / 2]
    problems = [*variant.problems, *graph.unsupported]
    row = {"variant": variant.binding, "rate_hz": graph.rate_hz, "evidence": "simulated",
           "block_size": graph.block_size, "initial_state": "zero", "revision": PROBES,
           "limits": vars(limits), "problems": problems, "probes": [],
           "unsupported_hz": [f for f in hz if f not in supported],
           "difference": compare_graphs(variant.expected, graph)}
    if len(hz) and not supported:
        problems.append("No requested frequency inside the supported band")
    if not graph.unsupported and graph.inputs == variant.expected.inputs:
        try:
            for name, samples in probes(graph):
                row["probes"].append(_probe(variant, name, samples, limits, supported))
        except READ_ERRORS as exc:
            problems.append(f"Numerical check unavailable: {exc}")
    row["passed"] = bool(not problems and row["probes"] and all(p["passed"] for p in row["probes"]))
    return row


def physical_comparison(left, right, hz, *, transfer_limit=None):
    """Preserve measured timing differences even if output magnitude is identical."""
    shared = [float(f) for f in hz if 0 <= f <= min(left.rate_hz, right.rate_hz) / 2]
    a = {i: s for i, s in enumerate(left.stages) if s.kind == "delay"}
    b = {i: s for i, s in enumerate(right.stages) if s.kind == "delay"}
    delays = []
    tolerance = .5 / left.rate_hz + .5 / right.rate_hz
    for i in sorted(set(a) | set(b)):
        seconds_a = a[i].delay / left.rate_hz if i in a else None
        seconds_b = b[i].delay / right.rate_hz if i in b else None
        error = None if i not in a or i not in b else seconds_b - seconds_a
        delays.append({"index": i, "seconds": [seconds_a, seconds_b], "difference_s": error,
                       "within_rounding": error is not None and abs(error) <= tolerance + 1e-15})
    same_shape = (left.inputs, left.outputs) == (right.inputs, right.outputs)
    checked = []
    errors = None
    if shared and same_shape:
        checked = [i for i, (x, y) in enumerate(zip(left.routes(), right.routes()))
                   if x["linear"] and y["linear"]]
        if checked:
            errors = np.max(abs(left.transfer(shared, outputs=checked)
                                - right.transfer(shared, outputs=checked)), axis=(1, 2)).tolist()
    if transfer_limit is not None:
        number(transfer_limit, "transfer limit", 0)
    return {"rates": [left.rate_hz, right.rate_hz], "delays": delays,
            "rounding_tolerance_s": tolerance, "outputs": checked,
            "shared_hz": shared, "unsupported_hz": [f for f in hz if f not in shared],
            "worst_complex_difference": errors, "transfer_limit": transfer_limit,
            "passed": same_shape and bool(shared) and all(d["within_rounding"] for d in delays)
            and (transfer_limit is None or (errors is not None and len(checked) == left.outputs
                 and len(shared) == len(hz) and max(errors) <= transfer_limit))}


def verify(directory, *, rates=None, hz=(50, 1000, 10000), limits=Limits(), transfer_limit=None):
    """Numerical evidence per requested rate, including failed and missing variants."""
    rates = manifest_rates(directory) if rates is None else distinct_rates(rates)
    require(0 < len(hz) <= 256, "Specify 1 to 256 physical comparison frequencies")
    rows, graphs, pairs = {}, [], []
    for rate in rates:
        try:
            variant = load_variant(directory, rate, diagnostic=True)
            graphs.append(variant.graph)
            rows[str(rate)] = verify_variant(variant, hz=hz, limits=limits)
        except READ_ERRORS as exc:
            rows[str(rate)] = {"rate_hz": rate, "passed": False, "problems": [str(exc)]}
    for left, right in combinations(graphs, 2):
        try:
            pairs.append(physical_comparison(left, right, hz, transfer_limit=transfer_limit))
        except READ_ERRORS as exc:
            pairs.append({"rates": [left.rate_hz, right.rate_hz], "passed": False, "reason": str(exc)})
    return {"version": 1, "evidence": "simulated", "rates": rates,
            "variants": rows, "comparisons": pairs,
            "passed": all(item["passed"] for item in [*rows.values(), *pairs])}
