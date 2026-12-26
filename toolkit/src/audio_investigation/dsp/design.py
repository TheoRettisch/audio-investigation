"""Evidence-limited EQ generation and comparison on common physical support."""

from copy import deepcopy
from dataclasses import replace
from itertools import combinations
import math

import numpy as np
from scipy import signal

from .._record_json import encode, fingerprint
from ._io import distinct_rates, fresh_directory, integer, number, require
from .artifacts import emit, load_variant
from .eligibility import decide
from .graph import Graph
from .latency import latency_report, processing_cost
from .simulation import render, tail_length
from .verification import READ_ERRORS, physical_comparison

FAMILIES = ("iir", "linear", "minimum", "mixed", "hybrid")
POLICIES = {
    # strength of supported cuts, strength of supported boosts, maximum bell count
    "conservative": (.5, 0., 1),
    "evidence": (.85, .5, 3),
    "aggressive": (1., 1., 6),
}


def _grid(hz):
    frequencies = np.asarray(hz, dtype=float)
    require(frequencies.ndim == 1 and 2 <= len(frequencies) <= 256
            and np.isfinite(frequencies).all() and frequencies[0] > 0
            and np.all(np.diff(frequencies) > 0), "Use 2 to 256 strictly increasing positive frequencies")
    return frequencies


def _curve(values, count, label):
    curve = np.asarray(values, dtype=float)
    require(curve.shape == (count,) and np.all(np.isfinite(curve)) and np.max(abs(curve)) <= 300,
            f"Missing or nonfinite {label} on the common frequency grid")
    return curve


def _support(rows, hz):
    from ..acoustics.exchange import _distinct_positions
    from ..acoustics.quality import evidence_ids
    from ..acoustics.spatial import fit_positions, fit_uncertainty

    require(rows, "Supply fixed positions with repeat or modeled uncertainty")
    common = np.ones(len(hz), dtype=bool)
    positions, sources = set(), set()
    locations = []
    values, scatter = [], []
    for row in rows:
        require(row["role"] == "fit" and row["position"] and row["position"] not in positions
                and row["source"] and row["source"] not in sources,
                "Use one independent fitting row per fixed position")
        require(not row.get("diagnostic_inverse") and not row.get("moving"),
                "Diagnostic inverses and moving measurements are excluded from EQ design")
        positions.add(row["position"])
        identities = {row["source"]}
        spread = _curve(row["scatter_db"], len(hz), "repeat scatter")
        require(np.min(spread) >= 0, "Negative uncertainty")
        if row.get("quality") is not None:
            minimum = fit_uncertainty(row, hz)
            for observation in row["quality"]["observations"]:
                identities.update(evidence_ids(observation))
            common &= [v is not None for v in minimum]
            require(all(v is None or s + 1e-12 >= v for s, v in zip(spread, minimum)),
                    "Reported scatter understates verified measurement uncertainty")
        else:
            require(row.get("model") and row["model"].strip(), "A06 quality or explicit model required")
        require(not identities.intersection(sources), "Evidence reused across fitting positions")
        sources.update(identities)
        nominal, current = fit_positions(row)
        require(all(_distinct_positions(nominal, planned)
                    and all(_distinct_positions(a, b) for a in current for b in observed)
                    for planned, observed in locations),
                "Overlapping or incompatible fitting positions")
        locations.append((nominal, current))
        values.append(_curve(row["response_db"], len(hz), "response"))
        scatter.append(spread)
    require(common.any(), "No common tonal support")
    return np.asarray(values), np.asarray(scatter), common


def correction(hz, target_db, observations, *, mode="evidence", max_boost_db=3., max_cut_db=6.,
               band_hz=None):
    """Preserve the requested curve. Correct only stable deviations above uncertainty."""
    hz = _grid(hz)
    target = _curve(target_db, len(hz), "target")
    measured, scatter, support = _support(observations, hz)
    number(max_boost_db, "max_boost_db", 0, 60)
    number(max_cut_db, "max_cut_db", 0, 60)
    require(mode in POLICIES, "Unknown correction mode")
    cut, boost, _ = POLICIES[mode]
    lo, hi = (hz[0], hz[-1]) if band_hz is None else band_hz
    require(np.isfinite([lo, hi]).all() and 0 < lo < hi, "Invalid correction band")
    grid = []
    for i, freq in enumerate(hz):
        residuals = target[i] - measured[:, i]
        uncertainty = scatter[:, i]
        amount = 0.
        if not support[i]:
            reason = "missing_support"
        elif not lo <= freq <= hi:
            reason = "outside_band"
        elif np.ptp(residuals) > max(1.5, 3 * max(uncertainty)):
            reason = "spatial_variation"
        elif np.all(residuals < -uncertainty):
            amount = max(-max_cut_db, cut * float(max(residuals + uncertainty)))
            reason = "persistent_peak"
        elif np.all(residuals > uncertainty):
            amount = min(max_boost_db, boost * float(min(residuals - uncertainty)))
            reason = "repeatable_deficit"
        else:
            reason = "unresolved_or_inconsistent"
        grid.append({"hz": float(freq), "requested_db": float(target[i]),
                     "adjustment_db": float(amount), "reason": reason, "supported": bool(support[i])})
    return grid


def _bells(hz, adjustment, count, boost, cut):
    """Approximate separated local extrema with Q from their half-height width."""
    remaining = {1: float(boost), -1: float(cut)}
    candidates = []
    for i, value in enumerate(adjustment):
        if abs(value) <= 1e-9:
            continue
        if i and abs(value) < abs(adjustment[i-1]):
            continue
        if i + 1 < len(hz) and abs(value) <= abs(adjustment[i+1]):
            continue
        candidates.append(i)
    for i in sorted(candidates, key=lambda j: -abs(adjustment[j]))[:count]:
        sign = 1 if adjustment[i] > 0 else -1
        amount = min(remaining[sign], abs(adjustment[i]))
        if amount == 0:
            continue
        remaining[sign] -= amount
        lo, hi = i, i
        while lo and sign * adjustment[lo-1] > .5 * amount:
            lo -= 1
        while hi + 1 < len(hz) and sign * adjustment[hi+1] > .5 * amount:
            hi += 1
        low = math.sqrt(hz[lo] * hz[lo-1]) if lo else hz[lo] ** 1.5 / math.sqrt(hz[1])
        high = math.sqrt(hz[hi] * hz[hi+1]) if hi + 1 < len(hz) else hz[hi] ** 1.5 / math.sqrt(hz[-2])
        yield {"type": "Biquad", "parameters": {
            "type": "Peaking", "q": float(np.clip(hz[i] / (high - low), .3, 12.)),
            "freq": float(hz[i]), "gain": float(sign * amount)}}


def _fir(family, hz, adjustment, rate, taps):
    frequencies = np.r_[0., hz, rate / 2]
    amplitudes = np.r_[1., 10 ** (adjustment / 20), 1.]
    if family == "linear":
        return signal.firwin2(taps, frequencies, amplitudes, fs=rate, window="hann")
    if family == "mixed":
        # Split the spectral correction in dB. Only one factor has symmetric phase.
        symmetric = 2 * (taps // 4) + 1
        return np.convolve(_fir("linear", hz, adjustment / 2, rate, symmetric),
                           _fir("minimum", hz, adjustment / 2, rate, taps - symmetric + 1))
    # Causal real cepstrum of a positive log-magnitude spectrum. Truncate and
    # taper the final quarter of the response to control finite-length ripple.
    n = 1 << (16 * taps - 1).bit_length()
    amplitude = np.interp(np.fft.rfftfreq(n, 1 / rate), frequencies, amplitudes)
    cepstrum = np.fft.irfft(np.log(amplitude))
    cepstrum[1:n//2] *= 2
    cepstrum[n//2+1:] = 0
    impulse = np.fft.irfft(np.exp(np.fft.rfft(cepstrum)))[:taps]
    width = taps // 4
    impulse[-width:] *= np.hanning(2 * width)[width:]
    return impulse


def _variant_design(design, family, hz, adjustment, rates, taps, mode, boost, cut, channels):
    draft = deepcopy(design)
    config = draft["config"]
    if config.get("filters") is None:
        config["filters"] = {}
    if config.get("pipeline") is None:
        config["pipeline"] = []
    names = []

    def add(spec):
        name = f"proposal eq {len(names)}"
        require(name not in config["filters"], f"Reserved proposal name already used: {name}")
        names.append(name)
        config["filters"][name] = spec
        return name

    scale = .5 if family == "hybrid" else 1.
    if family in ("iir", "hybrid"):
        for spec in _bells(hz, adjustment * scale, POLICIES[mode][2], boost * scale, cut * scale):
            add(spec)
    if family not in ("unchanged", "iir") and np.any(adjustment):
        name = None
        for rate in rates:
            values = _fir(family, hz, adjustment * scale, rate, taps)
            spec = {"type": "Conv", "parameters": {"type": "Values", "values": values.tolist()}}
            if name is None:
                name = add(spec)
            revision = draft.setdefault("rate_filters", {}).setdefault(
                str(rate), {"rate_hz": rate, "filters": {}})
            revision["filters"][name] = spec
    if names:
        config["pipeline"].append({"type": "Filter", "channels": channels, "names": names})
    return draft, names


def _effect(graph, names, hz):
    """Inspect only newly added processing. Measurements already include the baseline."""
    stages = tuple(s for s in graph.stages if s.name in names)
    require(len(stages) == len(names), "Missing or ambiguous proposed stage")
    require(not any(s.unsupported for s in stages), "Unsupported added processing")
    # Each selected output receives this same cascade.
    scalar = Graph(graph.rate_hz, 1, 1, graph.block_size,
                   tuple(replace(s, channels=(0,)) for s in stages))
    n = tail_length(scalar) + 1
    impulse = render(scalar, np.ones((1, 1)), tail_frames=n - 1)[:, 0]
    energy = float(np.dot(impulse, impulse))
    main = int(np.argmax(abs(impulse)))
    pre = float(np.dot(impulse[:main], impulse[:main]))
    transfer = scalar.transfer(hz)[:, 0, 0]
    dense = np.linspace(0, graph.rate_hz / 2, max(8193, 8 * n + 1))
    spectrum = np.ones(len(dense), dtype=complex)
    for stage in stages:
        if stage.kind == "fir":
            spectrum *= np.fft.rfft(stage.numerator, n=2 * (len(dense) - 1))
        else:
            spectrum *= stage.response(dense, graph.rate_hz)
    require(np.min(abs(spectrum)) > 0 and np.min(abs(transfer)) > 0,
            "Zero in proposed equalization response")
    db = 20 * np.log10(abs(transfer))
    return {"adjustment_db": db.tolist(), "phase_deg": np.angle(transfer, deg=True).tolist(),
            "observed_taps": len(impulse), "main_sample": main, "pre_energy_fraction": pre / energy,
            "symmetric": bool(np.allclose(impulse, impulse[::-1], atol=1e-12, rtol=0)),
            "peak_gain_db": float(20 * np.log10(np.max(abs(spectrum)))),
            "lowest_gain_db": float(20 * np.log10(np.min(abs(spectrum)))),
            "screen_bins": len(dense)}


def _metrics(graph, names, hz, target, observations, supported, platform, boost, cut):
    effect = _effect(graph, names, hz)
    latency = latency_report(graph, hz.tolist(), terms_s=platform["latency_terms_s"],
                             measurement=platform.get("measured_latency"),
                             endpoints=platform.get("endpoints", ["digital input", "listening point"]))
    reasons = []
    if effect["peak_gain_db"] > boost + 1e-9 or effect["lowest_gain_db"] < -cut - 1e-9:
        reasons.append("Realized correction outside fixed gain limits")
    if platform["max_latency_s"] is not None and (latency["max_total_s"] is None
            or latency["max_total_s"] > platform["max_latency_s"] + 1e-15):
        reasons.append("Unknown or excessive design-band latency")
    positions = []
    for row in observations:
        predicted = np.asarray(row["response_db"]) + np.asarray(effect["adjustment_db"])
        error = predicted - target
        positions.append({"position": row["position"], "seat": row["seat"], "source": row["source"],
                          "predicted_db": predicted[supported].tolist(),
                          "error_db": error[supported].tolist(),
                          "rms_db": float(np.sqrt(np.mean(error[supported] ** 2)))})
    return {"effect": effect, "positions": positions, "latency": latency,
            "cost": processing_cost(graph), "reasons": reasons}


def design_filters(design, directory, rates, profile, hz, target_db, observations, *,
                   families=FAMILIES, mode="evidence", max_boost_db=3., max_cut_db=6., taps=481,
                   channels=None, band_hz=None, evidence=None, equivalence_db=.1):
    """Emit, reparse and screen each family and the unchanged option under identical policy."""
    rates = distinct_rates(rates)
    require(families and len(set(families)) == len(families) and set(families) <= set(FAMILIES),
            "Choose distinct permitted filter families")
    require(integer(taps, "FIR taps", 9, 16385) % 2, "Use an odd tap count")
    number(equivalence_db, "equivalence_db", 0, 60)
    grid = correction(hz, target_db, observations, mode=mode, max_boost_db=max_boost_db,
                      max_cut_db=max_cut_db, band_hz=band_hz)
    hz, target = _grid(hz), _curve(target_db, len(grid), "target")
    supported = np.array([row["supported"] for row in grid])
    adjustment = np.array([row["adjustment_db"] for row in grid])
    count = design["config"]["devices"]["playback"]["channels"]
    if channels is None:
        channels = list(range(count))
    require(channels and len(channels) == len(set(channels)), "Specify distinct output channels")
    for ch in channels:
        integer(ch, "channel", 0, count - 1)
    evidence = {} if evidence is None else deepcopy(evidence)
    operating = [float(hz[0]), float(hz[-1])] if band_hz is None else list(band_hz)
    if "band_hz" in evidence:
        require(evidence["band_hz"] == operating, "Inconsistent declared correction band")
    if any(rule["unit"] == "Hz" for item in profile["equipment"] for rule in item["limits"]):
        evidence["band_hz"] = operating
    viable = [r for r in rates if hz[-1] < r / 2]
    require(viable, "No intended rate supports the requested design band")
    rows = {}
    with fresh_directory(directory) as root:
        for family in ("unchanged", *families):
            draft, names = _variant_design(design, family, hz, adjustment, viable, taps, mode,
                                           max_boost_db, max_cut_db, channels)
            folder = root / family
            emit(draft, folder, viable)
            decision = decide(folder, "optimization", rates=rates, profile=profile, evidence=evidence)
            reasons = list(decision["reasons"])
            if family != "unchanged" and not names:
                reasons.append("No distinct correction above uncertainty")
            variants, graphs, pairs = {}, [], []
            for rate in rates:
                if rate not in viable:
                    reasons.append(f"{rate} Hz cannot realize the requested frequency grid")
                    continue
                try:
                    graph = load_variant(folder, rate).graph
                    variants[str(rate)] = item = _metrics(graph, names, hz, target, observations,
                                                         supported, profile["platform"],
                                                         max_boost_db, max_cut_db)
                    reasons.extend(f"{rate} Hz: {r}" for r in item["reasons"])
                    graphs.append(graph)
                except READ_ERRORS as exc:
                    reasons.append(f"{rate} Hz: {exc}")
            for a, b in combinations(graphs, 2):
                pairs.append(physical_comparison(a, b, hz.tolist()))
                if not pairs[-1]["passed"]:
                    reasons.append("Inconsistent routes or physical delays")
            scores = [p["rms_db"] for v in variants.values() for p in v["positions"]]
            times = [v["latency"]["max_total_s"] for v in variants.values()]
            status = decision["status"]
            if status == "eligible" and reasons:
                status = "blocked"
            rows[family] = {
                "decision": decision, "variants": variants, "status": status, "reasons": reasons,
                "comparisons": pairs,
                "rms_db": float(np.sqrt(np.mean(np.square(scores)))) if scores else None,
                "max_latency_s": max(times) if times and None not in times else None,
                "macs_per_frame": max((v["cost"]["macs_per_frame"] for v in variants.values()), default=0)}
        eligible = [name for name, row in rows.items() if row["status"] == "eligible"]
        selected = None
        if eligible:
            best = min(rows[k]["rms_db"] for k in eligible)
            group = [k for k in eligible if rows[k]["rms_db"] <= best + equivalence_db]
            selected = min(group, key=lambda k: (rows[k]["macs_per_frame"], k != "unchanged",
                                                rows[k]["rms_db"]))
        report = {"version": 1, "evidence": "simulated", "mode": mode, "families": list(families),
                  "rates": rates, "channels": channels, "target": grid, "support_hz": hz[supported].tolist(),
                  "max_cut_db": max_cut_db, "max_boost_db": max_boost_db, "band_hz": operating,
                  "observations": fingerprint(observations), "candidates": rows,
                  "equivalence_db": equivalence_db, "selectable": eligible, "selected": selected}
        (root / "report.json").write_bytes(encode(report))
    return report
