"""Per-frequency delay from the actual transfer derivative, including mixed routes."""

import numpy as np
from scipy import signal

from ._io import number, require

TERMS = ("implementation", "buffering", "interface", "propagation")


def _moments(graph, hz):
    """Propagate H and i dH/dω. Separate explicit delay by the same product rule."""
    channels = max([graph.inputs] + [len(s.matrix) for s in graph.stages])
    require(len(hz) * channels * graph.inputs <= 1000000, "Split the latency grid")
    transfer = np.tile(np.eye(graph.inputs, dtype=complex), (len(hz), 1, 1))
    explicit = np.zeros_like(transfer)
    filters = np.zeros_like(transfer)
    for stage in graph.stages:
        if stage.kind == "mixer":
            matrix = np.asarray(stage.matrix)
            transfer, explicit, filters = (matrix @ previous for previous in (transfer, explicit, filters))
            continue
        if stage.kind in ("opaque", "limiter"):
            continue  # Dependent outputs are excluded by routes().
        ch = stage.channels
        response = stage.response(hz, graph.rate_hz)
        explicit[:, ch] = (explicit[:, ch] + transfer[:, ch] * stage.delay) * response[:, None, None]
        filters[:, ch] *= response[:, None, None]
        if stage.kind in ("fir", "iir"):
            b, a = np.asarray(stage.numerator), np.asarray(stage.denominator)

            def evaluate(taps):
                return signal.freqz(taps, [1.], worN=hz, fs=graph.rate_hz)[1]

            moment = (evaluate(b * np.arange(len(b))) - response * evaluate(a * np.arange(len(a)))) / evaluate(a)
            filters[:, ch] += transfer[:, ch] * moment[:, None, None]
        transfer[:, ch] *= response[:, None, None]
    return transfer, explicit, filters


def _measurement(measurement, scope, rows):
    """Only matched observations replace terms. Keep incompatible observations as diagnostics."""
    if measurement is None:
        return [], 0., None
    require(isinstance(measurement, dict)
            and not measurement.keys() - {"seconds", "source", "includes", *scope},
            "Unrecognized measured latency fields")
    includes = measurement.get("includes")
    require(isinstance(includes, list) and includes and all(isinstance(term, str) for term in includes)
            and len(set(includes)) == len(includes) and set(includes) <= {*TERMS, "processing"}
            and isinstance(measurement.get("source"), str) and measurement["source"].strip(),
            "Name the measured latency and the terms already included")
    measured = number(measurement.get("seconds"), "measured delay", 0)
    processing = "processing" in includes
    for key, actual in scope.items():
        if key not in measurement:
            if processing:
                return [], 0., f"Processing measurement lacks {key}"
            continue
        provided = measurement[key]
        if key == "hz":
            valid = (isinstance(provided, list)
                     and all(type(f) in (float, int) and 0 <= f <= scope["rate_hz"]/2 for f in provided)
                     and len(set(provided)) == len(provided) and set(actual) <= set(provided))
        elif key == "routes":
            valid = (isinstance(provided, list) and len(actual) == len(provided)
                     and all(isinstance(pair, list) and len(pair) == 2
                             and all(type(ch) is int for ch in pair) for pair in provided)
                     and sorted(provided) == sorted(actual))
        else:
            valid = type(provided) is type(actual) and provided == actual
        if not valid:
            return [], 0., f"Measured latency does not cover the current {key}"
    if processing and any(row["processing_s"] > measured + 1e-12 for row in rows):
        return [], 0., "Measured latency is shorter than the realized processing delay"
    return includes, measured, None


def latency_report(graph, hz, *, terms_s=None, measurement=None,
                   endpoints=("digital input", "listening point")):
    """Named contributions between fixed endpoints, with measured terms included once."""
    hz = [number(f, "latency frequency", 0, graph.rate_hz / 2) for f in hz]
    require(hz and len(set(hz)) == len(hz), "Specify distinct supported frequencies")
    terms = {} if terms_s is None else terms_s
    require(not terms.keys() - set(TERMS), "Unrecognized latency term")
    require(isinstance(endpoints, (tuple, list)) and len(endpoints) == 2
            and all(isinstance(s, str) and s.strip() for s in endpoints), "Name both endpoints")
    routes = graph.routes()
    scope = dict(graph=graph.binding, rate_hz=graph.rate_hz, endpoints=list(endpoints), hz=hz,
                 routes=[[source, r["output"]] for r in routes for source in r["inputs"]])
    transfer, explicit, filters = _moments(graph, np.asarray(hz))
    rows, totals, unsupported = [], [], []
    for route in routes:
        output = route["output"]
        if not route["linear"]:
            unsupported.append({"output": output, "reason": "No linear transfer"})
            continue
        for source in route["inputs"]:
            for index, frequency in enumerate(hz):
                h = transfer[index, output, source]
                if not np.isfinite(h) or abs(h) <= 1e-12:
                    unsupported.append({"output": output, "input": source, "hz": frequency,
                                        "reason": "Phase undefined at or below -240 dB"})
                    continue
                direct = float(np.real(explicit[index, output, source] / h))
                group = float(np.real(filters[index, output, source] / h))
                seconds = (direct + group) / graph.rate_hz
                rows.append({"output": output, "input": source, "hz": frequency,
                             "explicit_samples": direct, "filter_samples": group,
                             "processing_s": seconds})
    includes, external, withheld = _measurement(measurement, scope, rows)
    missing = []
    for key in TERMS:
        if key in includes:
            continue
        if terms.get(key) is None:
            missing.append(key)
        else:
            external += number(terms[key], key, 0)
    for row in rows:
        total = external + (0. if "processing" in includes else row["processing_s"])
        row["total_s"] = None if missing else total
        totals.append(total)
    return {"endpoints": list(endpoints), "rate_hz": graph.rate_hz, "hz": hz, "terms_s": terms,
            "measurement": measurement, "measurement_scope": scope, "measurement_applied": bool(includes),
            "withheld_measurement": withheld, "missing_terms": missing, "unsupported": unsupported,
            "rows": rows, "max_total_s": max(totals) if totals and not missing and not unsupported else None}


def processing_cost(graph):
    """Direct-form multiply-accumulate equivalent. Implementation scheduling is separate."""
    macs = 0
    delays = [0] * graph.inputs
    for stage in graph.stages:
        if stage.kind == "mixer":
            delays = [max((d for d, g in zip(delays, row) if g), default=0) for row in stage.matrix]
            macs += sum(bool(g) for row in stage.matrix for g in row)
        elif stage.kind == "delay":
            for ch in stage.channels:
                delays[ch] += stage.delay
        elif stage.kind in ("iir", "fir", "gain"):
            macs += len(stage.channels) * (len(stage.numerator) + len(stage.denominator) - 1)
    return {"macs_per_frame": macs, "macs_per_second": macs * graph.rate_hz,
            "longest_fir": max((len(s.numerator) for s in graph.stages if s.kind == "fir"), default=0),
            "explicit_delay_s": max(delays) / graph.rate_hz}
