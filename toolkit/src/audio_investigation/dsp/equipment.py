"""Sourced protection, measured restrictions and conservative simultaneous-source budgets."""

from copy import deepcopy
import math
from pathlib import Path

import numpy as np
from scipy import signal

from .._record_json import fingerprint
from ._io import MAX_TAPS, distinct_rates, document, integer, number, require
from .artifacts import emit, load_variant, manifest_rates
from .simulation import render


def virtual_profile(inputs=2, *, reserve_db=0., peak_fs=.25):
    """Explicit digital-only assumptions for generated fixtures. No analog claims."""
    integer(inputs, "inputs", 1, 64)
    number(reserve_db, "reserve_db", 0, 150)
    number(peak_fs, "peak_fs", 0)
    return {
        "version": 1, "id": "virtual-float", "revision": 1,
        "source": "declared file laboratory", "conditions": {"chain": "digital_virtual"},
        "inputs": [{"name": f"input-{i}", "peak_fs": peak_fs, "noise_rms_fs": None}
                   for i in range(inputs)],
        "reserve_db": reserve_db, "digital_limit_fs": 1.,
        "equipment": [], "restrictions": [], "preferences": {}, "protection": [],
        "platform": {"rates_hz": None, "precision": ["float32", "float64"],
                     "max_taps": MAX_TAPS, "max_macs_per_frame": 1000000,
                     "max_delay_s": 10., "pole_margin": 1e-6,
                     "max_latency_s": None, "latency_terms_s": {
                         "implementation": 0., "buffering": 0., "interface": 0., "propagation": 0.}},
    }


def _label(value, name):
    require(type(value) is str and value.strip(), f"Supply {name} and its provenance")
    return value


def _band(values):
    require(isinstance(values, (tuple, list)) and len(values) == 2, "Supply a [low, high] band")
    a, b = [number(v, "band_hz", 0) for v in values]
    require(a < b, "Reversed or empty band")
    return a, b


def _profile(profile, count):
    require(set(profile) == {"version", "id", "revision", "source", "conditions", "inputs",
                             "reserve_db", "digital_limit_fs", "equipment", "restrictions",
                             "preferences", "protection", "platform"}, "Invalid profile fields")
    integer(profile["version"], "profile version", 1, 1)
    integer(profile["revision"], "profile revision")
    for key in ("id", "source"):
        _label(profile[key], key)
    require(profile["conditions"]["chain"] in ("digital_virtual", "equipment"),
            "Identify the digital or equipment chain")
    require(isinstance(profile["preferences"], dict), "Invalid preferences")
    for key in ("inputs", "equipment", "restrictions", "protection"):
        require(isinstance(profile[key], list), f"Invalid {key} list")
    inputs = profile["inputs"]
    require(len(inputs) == count, "Specify a simultaneous bound for every active input")
    require(len({_label(row["name"], "input name") for row in inputs}) == count, "Repeated input")
    for row in inputs:
        require(not row.keys() - {"name", "peak_fs", "noise_rms_fs"}, "Unknown input bound")
        if row.get("peak_fs") is not None:
            number(row["peak_fs"], "input peak_fs", 0)
        if row.get("noise_rms_fs") is not None:
            number(row["noise_rms_fs"], "input noise", 0)
    number(profile["reserve_db"], "reserve_db", 0, 150)
    if profile["digital_limit_fs"] is not None:
        number(profile["digital_limit_fs"], "digital_limit_fs", 1e-15)
    return fingerprint(profile)


def _protection_depth(graph, channel, name, signature):
    """Count identical sections on each active path, without enumerating paths.

    None means no connected input. A negative count means mixed depths, for
    which no single output-wide protection rule can be inferred.
    """
    depth = [0] * graph.inputs
    for stage in graph.stages:
        if stage.kind == "mixer":
            mixed = []
            for row in stage.matrix:
                counts = {d for d, g in zip(depth, row) if g and d is not None}
                mixed.append(counts.pop() if len(counts) == 1 else -1 if counts else None)
            depth = mixed
        elif stage.name == name and fingerprint(stage.describe(graph.rate_hz)) == signature:
            for i in stage.channels:
                if depth[i] is not None and depth[i] >= 0:
                    depth[i] += 1
    return depth[channel]


def protect_output(directory, output, name, *, source="approved baseline", rates=None):
    """Freeze a sourced filter identity for every active path to one output, by rate."""
    rates = manifest_rates(directory) if rates is None else distinct_rates(rates)
    signatures = {}
    for rate in rates:
        graph = load_variant(directory, rate).graph
        integer(output, "protected output", 0, graph.outputs - 1)
        matches = {fingerprint(s.describe(rate)) for s in graph.stages
                   if s.name == name and s.kind in ("iir", "fir", "limiter", "gain")}
        require(len(matches) == 1, f"Missing or ambiguous protective stage {name}")
        signature = matches.pop()
        depth = _protection_depth(graph, output, name, signature)
        require(not graph.unsupported and depth is not None and depth > 0,
                f"Incomplete or ambiguous baseline protection for {name} on output {output}")
        signatures[str(rate)] = {"stage": signature, "sections": depth}
    return {"output": output, "name": _label(name, "name"), "source": _label(source, "source"),
            "signatures": signatures}


def _supported_restriction(row):
    """Use only the requested A06 purpose within demonstrated, unchanged conditions."""
    lo, hi = _band(row["band_hz"])
    purpose = _label(row["purpose"], "measurement purpose")
    from ..acoustics.quality import covers, verify
    report = verify(row["quality"])
    if purpose != "restriction" and not (purpose == "tonal" and row["unit"] == "Hz"):
        return False
    if report["policy"]["conditions"] != row["conditions"]:
        return False
    if (not any(item["source"] == row["source"] for item in report["observations"])
            or any(item["role"] == "verification" for item in report["observations"])):
        return False
    return covers(report, purpose, lo, hi)


def intersect_limits(profile):
    """Hard ranges use pessimistic endpoints. Measurements can shrink but never extend one."""
    rules, sources, issues, withheld = {}, [], [], []
    if profile["conditions"]["chain"] == "equipment" and not profile["equipment"]:
        issues.append("Unspecified equipment chain")
    for component in profile["equipment"]:
        name = _label(component["id"], "component id")
        require(name not in sources, "Duplicate equipment ID")
        sources.append(name)
        require(not component.keys() - {"kind", "id", "revision", "source", "conditions", "limits",
                                        "volts_peak_per_fs", "precision_bits", "noise_rms_fs"},
                "Unrecognized equipment constraint")
        require(component["kind"] in {"driver", "enclosure", "amplifier", "converter",
                                      "microphone", "dsp"}, "Unknown equipment class")
        integer(component["revision"], "equipment revision")
        _label(component["source"], "equipment source")
        if "precision_bits" in component:
            if component["precision_bits"] is None:
                issues.append(f"{name} precision unknown")
            else:
                integer(component["precision_bits"], "precision bits", 2, 64)
        if component.get("noise_rms_fs") is not None:
            number(component["noise_rms_fs"], "equipment noise", 0)
        if component.get("volts_peak_per_fs") is not None:
            number(component["volts_peak_per_fs"], "volts_peak_per_fs", 1e-15)
        if component["conditions"] != profile["conditions"]:
            issues.append(f"{name} conditions differ")
        require(isinstance(component["limits"], list), "Specify mandatory limits")
        if not component["limits"]:
            issues.append(f"{name} has no declared operating limits")
        for rule in component["limits"]:
            key = _label(rule["id"], "limit id")
            require(key not in rules and not rule.keys() - {"id", "node", "channel", "unit", "lower",
                                                            "upper", "uncertainty"},
                    "Repeated rule or unrecognized mandatory field")
            _label(rule["node"], "signal node")
            integer(rule["channel"], "channel", 0, 63)
            require(rule["unit"] in ("FS_peak", "V_peak", "Hz", "FS_rms_noise"),
                    "Unsupported equipment unit")
            error = number(rule["uncertainty"], "uncertainty", 0)
            lower = 0.
            if rule["unit"] == "Hz":
                if rule.get("lower") is None:
                    issues.append(f"{key} mandatory lower limit unknown")
                    lower = None
                else:
                    lower = number(rule["lower"], "lower", 0) + error
            else:
                require("lower" not in rule, "Only bands have a lower endpoint")
            upper = rule.get("upper")
            if upper is None:
                issues.append(f"{key} mandatory upper limit unknown")
            else:
                upper = number(upper, "upper", 0) - error
            rules[key] = {**rule, "lower": lower, "upper": upper, "component": name, "tightened_by": []}
    for observation in profile["restrictions"]:
        key = observation["rule"]
        revision = _label(observation["source"], "measurement source")
        require(key in rules and rules[key]["unit"] == observation["unit"], "Restriction rule mismatch")
        if observation["conditions"] != profile["conditions"] or not _supported_restriction(observation):
            withheld.append({"source": revision, "reason": "Missing compatible measurement support"})
            continue
        row = rules[key]
        error = number(observation["uncertainty"], "measurement uncertainty", 0)
        upper = number(observation["upper"], "measurement upper", 0) - error
        if row["upper"] is not None and upper < row["upper"]:
            row["upper"] = upper
            row["tightened_by"].append(revision)
        if row["unit"] == "Hz":
            lower = number(observation["lower"], "measurement lower", 0) + error
            if row["lower"] is not None and lower > row["lower"]:
                row["lower"] = lower
                if revision not in row["tightened_by"]:
                    row["tightened_by"].append(revision)
    return {"rules": list(rules.values()), "unresolved": issues, "withheld_measurements": withheld}


def _absolute_gain(stage):
    """Bound the operator on arbitrary bounded inputs, not only steady sinusoids."""
    if stage.kind == "fir":
        return math.fsum(abs(x) for x in stage.numerator)
    if stage.kind != "iir":
        return abs(stage.gain) if stage.kind == "gain" else 1.
    poles = abs(np.roots(stage.denominator))
    radius = float(max(poles))
    require(radius < 1, f"Unstable stage {stage.name}")
    n = 8 if not radius else min(65536, max(8, math.ceil(math.log(1e-14) / math.log(radius))))
    impulse = np.zeros(n + 1)
    impulse[0] = 1.
    h = signal.lfilter(stage.numerator, stage.denominator, impulse)
    # The remaining impulse starts with h[n], h[n+1] and obeys the homogeneous
    # recurrence. Its numerator is h[n] - a2 h[n-1] z^-1. Bound each factor
    # 1/(1-p z^-1) by its geometric absolute sum instead of dropping the tail.
    rest = (abs(h[n]) + abs(stage.denominator[2] * h[n - 1])) / np.prod(1 - poles)
    return float(np.sum(abs(h[:n])) + rest)


def _propagate(stage, values, *, noise=False):
    if stage.kind == "mixer":
        totals = []
        for row in stage.matrix:
            active = [(abs(g), v) for g, v in zip(row, values) if g]
            totals.append(None if any(v is None for _, v in active) else math.fsum(g*v for g, v in active))
        return totals
    updated = list(values)
    gain = _absolute_gain(stage)
    for i in stage.channels:
        if values[i] is None:
            updated[i] = 0. if gain == 0 else None
        elif stage.kind == "limiter" and not noise:
            updated[i] = min(values[i], stage.gain)
        else:
            updated[i] *= gain
    return updated


def _margin(ceiling, value):
    if ceiling is None or value is None or value == 0 or ceiling <= 0:
        return None
    return 20 * math.log10(ceiling / value)


def _signal_peaks(graph, samples):
    if samples is None:
        return {}
    peaks = {"input": np.max(abs(np.asarray(samples)), axis=0).tolist()}

    def observe(index, data):
        key = f"stage:{index}"
        peaks[key] = np.maximum(peaks.get(key, 0), np.max(abs(data), axis=0)).tolist()

    result = render(graph, samples, trace=observe)
    peaks["output"] = np.max(abs(result), axis=0).tolist()
    return peaks


def _upper_sum(terms):
    """Round positive additions upwards when a small quantization term would otherwise vanish."""
    total = math.fsum(terms)
    return math.nextafter(total, math.inf) if math.fsum([*terms, -total]) > 0 else total


def _accumulate(names, components, ambiguous, peak, noise):
    """A component contributes once at a given channel regardless of how many limits name it."""
    quantizers, contributions = [], {}
    for key in sorted(names):
        device = components[key]
        contributions[key] = device.get("noise_rms_fs")
        if key in ambiguous:
            # The rules do not identify where these errors enter the signal path.
            noise = None
            if device.get("precision_bits") is not None:
                peak = None
            continue
        bits = device.get("precision_bits")
        if bits is not None:
            step = 2 ** (1 - bits)
            quantizers.append(dict(component=key, bits=bits, step_fs=step, half_step_fs=step/2,
                                   uniform_error_rms_fs=step / math.sqrt(12)))
    precision = None
    rounding = [q["half_step_fs"] for q in quantizers]
    if quantizers:
        coarse = min(quantizers, key=lambda q: q["bits"])
        precision = dict(bits=coarse["bits"], step_fs=coarse["step_fs"], half_step_fs=coarse["half_step_fs"],
                         rounding_bound_fs=_upper_sum(rounding), components=quantizers,
                         uniform_error_rms_fs=math.hypot(*(q["uniform_error_rms_fs"] for q in quantizers)))
        if peak is not None:
            peak = _upper_sum([peak, *rounding])
    additions = [noise, *contributions.values(), *rounding]
    noise = None if None in additions else _upper_sum(additions)
    return peak, noise, precision, contributions


def gain_budget(graph, profile, *, samples=None, measured=None, requested_band_hz=None):
    """Report simultaneous bounds, simulated examples and measured peaks independently."""
    profile_id = _profile(profile, graph.inputs)
    require(not graph.unsupported, f"Unsupported stages: {graph.unsupported}")
    limits = intersect_limits(profile)
    issues, violations, trace, reductions = list(limits["unresolved"]), [], [], [0.]
    for control in profile["protection"]:
        require(set(control) == {"name", "output", "source", "signatures"}, "Invalid protection rule")
        _label(control["source"], "protection source")
        channel = integer(control["output"], "protected output", 0, graph.outputs - 1)
        key = str(graph.rate_hz)
        name = control["name"]
        if key not in control["signatures"]:
            issues.append(f"No {graph.rate_hz} Hz protection binding for {name}")
            continue
        required = control["signatures"][key]
        if isinstance(required, str):
            issues.append(f"Rebind protection {name} from the approved baseline to verify section count")
            continue
        require(isinstance(required, dict) and set(required) == {"stage", "sections"}, "Invalid protection binding")
        count = integer(required["sections"], "required sections", 1)
        if _protection_depth(graph, channel, name, required["stage"]) != count:
            violations.append(f"Missing, changed or bypassed protection {name} on output {channel}")
    ceiling = profile["digital_limit_fs"]
    if ceiling is None:
        issues.append("Unknown digital ceiling")
    reserve = profile["reserve_db"]
    derate = 10 ** (-reserve / 20)
    examples = _signal_peaks(graph, samples)
    peaks = [row.get("peak_fs") for row in profile["inputs"]]
    noise = [row.get("noise_rms_fs") for row in profile["inputs"]]
    if any(v is None for v in peaks):
        issues.append("Unknown simultaneous input bound")
    readings = {}
    if measured is not None:
        require(isinstance(measured, dict) and set(measured) == {"source", "graph", "conditions", "peaks_fs"},
                "Invalid measured peak fields")
        _label(measured["source"], "measured level source")
        require(measured["graph"] == graph.binding
                and fingerprint(measured["conditions"]) == fingerprint(profile["conditions"]),
                "Measured peak context mismatch")
        readings = measured["peaks_fs"]
        require(isinstance(readings, dict) and readings and all(isinstance(k, str) for k in readings),
                "Supply measured peaks by trace node")
    components = {item["id"]: item for item in profile["equipment"]}
    found = set()
    band = None if requested_band_hz is None else _band(requested_band_hz)
    require(band is None or band[1] <= graph.rate_hz/2, "Requested band exceeds the Nyquist frequency")
    ambiguous = {key for key, device in components.items()
                 if len({r["node"] for r in device["limits"]}) > 1
                 and (device.get("precision_bits") is not None or device.get("noise_rms_fs"))}
    for key in sorted(ambiguous):
        issues.append(f"Ambiguous component placement for {key}")

    def inspect(node, name):
        target = [ceiling] * len(peaks)
        precision = [None] * len(peaks)
        sources = [None] * len(peaks)
        devices = [set() for _ in peaks]
        applicable = []
        for rule in limits["rules"]:
            named = node.startswith("stage:") and rule["node"] == f"stage:{name}"
            if named:
                require(sum(s.name == name for s in graph.stages) == 1, "Ambiguous equipment stage")
            elif node.startswith("stage:") or rule["node"] != node:
                continue
            channel = integer(rule["channel"], "limit channel", 0, len(peaks) - 1)
            devices[channel].add(rule["component"])
            found.add(rule["id"])
            applicable.append(rule)

        # Bound all colocated effects before testing even the first rule. Unspecified
        # component noise follows nonzero routes until a required limit calls for it.
        for channel, names in enumerate(devices):
            peaks[channel], noise[channel], precision[channel], sources[channel] = _accumulate(
                names, components, ambiguous, peaks[channel], noise[channel])
        for rule in applicable:
            key, unit, channel = rule["id"], rule["unit"], rule["channel"]
            upper, lower = rule["upper"], rule["lower"]
            if upper is not None and lower is not None and upper < lower:
                violations.append(f"Conflicting mandatory limits for {key}")
                continue
            if unit == "Hz":
                if band is None:
                    issues.append(f"No requested operating band for {key}")
                elif (lower is not None and band[0] < lower) or (upper is not None and band[1] > upper):
                    violations.append(f"{key} outside mandatory operating band")
                continue
            if upper is None:
                continue
            if unit == "FS_rms_noise":
                if noise[channel] is None:
                    issues.append(f"Unknown noise at {key}")
                elif noise[channel] > upper:
                    violations.append(f"Noise exceeds {key}")
                continue
            if unit == "V_peak":
                sensitivity = components[rule["component"]].get("volts_peak_per_fs")
                if sensitivity is None:
                    issues.append(f"Unknown analog sensitivity at {key}")
                    continue
                upper /= sensitivity
            target[channel] = upper if target[channel] is None else min(target[channel], upper)

        margin = [_margin(limit, value) for limit, value in zip(target, peaks)]
        observed = None
        if node in readings:
            values = readings[node]
            require(isinstance(values, list) and len(values) == len(peaks), f"Measured peak count mismatch at {node}")
            observed = [number(v, "measured peak", 0) for v in values]
        for channel, (limit, value, headroom) in enumerate(zip(target, peaks, margin)):
            if limit is not None and value is not None and value > limit * derate:
                violations.append(f"{node}[{channel}] exceeds simultaneous bound with reserve")
                if node != "input" and headroom is not None:
                    reductions.append(headroom - reserve)
            for label, levels in (("simulated", examples.get(node)), ("measured", observed)):
                if levels is None:
                    continue
                if (node == "input" and profile["inputs"][channel].get("peak_fs") is not None
                        and levels[channel] > profile["inputs"][channel]["peak_fs"]):
                    violations.append(f"input[{channel}] {label} exceeds declared input bound")
                elif label == "measured" and value is not None and levels[channel] > value:
                    # A local ceiling can still pass while the bound used downstream is false.
                    violations.append(f"{node}[{channel}] measured peak exceeds calculated simultaneous bound")
                if limit is not None and levels[channel] > limit * derate:
                    violations.append(f"{node}[{channel}] {label} peak exceeds limit with reserve")
        trace.append({"node": node, "name": name, "bound_fs": peaks.copy(), "ceiling_fs": target,
                      "headroom_db": margin, "after_reserve_db": [
                          h - reserve if h is not None else None for h in margin],
                      "noise_bound_rms_fs": noise.copy(), "precision": precision,
                      "component_noise_rms_fs": sources,
                      "simulated_peaks_fs": examples.get(node), "measured_peaks_fs": observed})

    inspect("input", "input")
    for index, stage in enumerate(graph.stages):
        peaks = _propagate(stage, peaks)
        noise = _propagate(stage, noise, noise=True)
        require(all(v is None or math.isfinite(v) for v in peaks + noise), "Nonfinite gain bound")
        inspect(f"stage:{index}", stage.name)
    inspect("output", "output")
    for key in sorted(readings.keys() - {row["node"] for row in trace}):
        violations.append(f"Unknown measured peak node {key!r}. Use input, stage:INDEX or output")
    for key in sorted({r["id"] for r in limits["rules"]} - found):
        issues.append(f"Mandatory endpoint {key} absent")
    status = "blocked" if violations else "unresolved" if issues else "eligible"
    return {"version": 1, "scope": "gain_and_protection", "status": status, "graph": graph.binding, "profile": profile_id,
            "inputs": profile["inputs"], "assumption": "arbitrary simultaneous peaks, zero initial state",
            "reserve_db": reserve, "trace": trace, "limits": limits,
            "violations": violations, "unresolved": issues, "measurement": measured,
            "proposed_common_gain_db": min(reductions)}


def rebalance(directory, output, profile, *, rates=None):
    """Propose attenuation before the first sum and recheck all stages after serialization."""
    rates = manifest_rates(directory) if rates is None else distinct_rates(rates)
    before = {str(r): gain_budget(load_variant(directory, r).graph, profile) for r in rates}
    gain = min(row["proposed_common_gain_db"] for row in before.values())
    require(-150 < gain < 0, "No common attenuation proposal within the supported range")
    # Round attenuation outward so the regenerated gain preserves the requested reserve.
    gain = math.floor((gain - 1e-10) * 1e6) / 1e6
    design = deepcopy(document(Path(directory) / "design.json"))
    cfg = design["config"]
    name = "common input trim"
    if cfg.get("filters") is None:
        cfg["filters"] = {}
    require(name not in cfg["filters"], "Input trim already exists")
    cfg["filters"][name] = {"type": "Gain", "parameters": {"gain": gain}}
    cfg["pipeline"].insert(0, {"type": "Filter", "names": [name]})
    manifest = emit(design, output, rates)
    after = {str(r): gain_budget(load_variant(output, r).graph, profile) for r in rates}
    return {"gain_db": gain, "before": before, "after": after, "manifest": manifest,
            "all_margins_met": all(row["status"] == "eligible" for row in after.values())}
