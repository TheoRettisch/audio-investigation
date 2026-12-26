"""Coherent acoustic crossover comparison and per-rate electrical implementations."""

from copy import deepcopy
from itertools import combinations
import math

import numpy as np
from scipy import signal

from ..acoustics.exchange import (
    AcousticData, _distinct_positions, _metadata, _placement_difference, _reference_tap, _spectral_limit,
    coherent_pair,
)
from ..acoustics.quality import covers, evidence_ids, verify
from ..acoustics.spatial import _placement
from .._record_json import fingerprint
from ._io import distinct_rates, integer, number, require
from .artifacts import load_variant
from .design import _grid
from .eligibility import decide
from .verification import READ_ERRORS


def _db(amplitude):
    return 20 * math.log10(float(amplitude)) if amplitude > 0 else None


def summation(hz, first, second, *, band_hz=None, floor=1e-10, overlap_db=20.):
    """Signed loss to perfect in-phase addition on a common physical grid."""
    frequencies = np.asarray(hz, dtype=float)
    a, b = np.asarray(first, dtype=complex), np.asarray(second, dtype=complex)
    require(frequencies.ndim == 1 and len(frequencies) and a.shape == b.shape == frequencies.shape
            and np.all(np.diff(frequencies) > 0) and frequencies[0] >= 0
            and all(np.isfinite(v).all() for v in (frequencies, a, b)), "Invalid coherent grid")
    number(floor, "floor", 0)
    number(overlap_db, "overlap_db", 0)
    low, high = (frequencies[0], frequencies[-1]) if band_hz is None else band_hz
    require(0 <= low <= high, "Invalid overlap band")
    rows = []
    for frequency, x, y in zip(frequencies, a, b):
        if not low <= frequency <= high:
            continue
        left, right, total = abs(x), abs(y), abs(x+y)
        balance = None if not left or not right else _db(right / left)
        phase = None if balance is None else float(np.angle(y / x, deg=True))
        status = "usable"
        if left == right == 0:
            status = "silent"
        elif not left or not right:
            status = "missing_path"
        elif min(left, right) <= floor or abs(balance) > overlap_db:
            status = "no_overlap"
        elif total == 0:
            status = "cancelled"
        elif total <= floor:
            status = "below_floor"
        rows.append({"hz": float(frequency), "status": status, "amplitude": float(total),
                     "sum_db": _db(total), "loss_db": _db(total / (left + right)) if status == "usable" else None,
                     "balance_db": balance, "second_relative_phase_deg": phase})
    require(rows, "No supplied grid points in crossover band")
    usable = [row for row in rows if row["status"] == "usable"]
    coverage = len(usable) / len(rows)
    worst = min(rows, key=lambda row: row["amplitude"])
    if len(usable) == len(rows) and len(rows) >= 3:
        radians = np.unwrap(np.deg2rad([r["second_relative_phase_deg"] for r in rows]))
        slope = np.gradient(radians, [r["hz"] for r in rows]) / (-2 * np.pi)
        for row, delay in zip(rows, slope):
            row["apparent_relative_delay_s"] = float(delay)
    return {"band_hz": [float(low), float(high)], "floor": floor, "overlap_db": overlap_db,
            "rows": rows, "coverage": coverage, "worst_dip": worst,
            "worst_loss_db": min((item["loss_db"] for item in usable), default=None),
            "complete": bool(coverage == 1 and frequencies[0] <= low and frequencies[-1] >= high)}


def _sections(settings, rate):
    require(not settings.keys() - {"family", "order", "side", "cutoff_hz", "implementation", "taps",
                                   "filters", "rate_hz", "by_rate", "delay_s", "invert", "allpass"},
            "Unknown crossover setting")
    family = settings.get("family")
    if family == "custom":
        if "by_rate" in settings:
            sections = deepcopy(settings["by_rate"][str(rate)])
        else:
            require(settings["rate_hz"] == rate, "Custom filter rate mismatch")
            sections = deepcopy(settings["filters"])
        require(isinstance(sections, list) and sections, "Declare custom CamillaDSP filter sections")
    elif family:
        require(family in ("linkwitz_riley", "butterworth", "bessel"), "Unsupported crossover family")
        side = settings["side"]
        require(side in ("lowpass", "highpass"), "Choose lowpass or highpass")
        fc = number(settings["cutoff_hz"], "cutoff_hz", .001, rate / 2)
        require(fc < rate / 2, "Cutoff at Nyquist")
        order = integer(settings["order"], "order", 1, 16)
        if family == "linkwitz_riley":
            require(order % 2 == 0, "Linkwitz–Riley needs an even order")
            sos = np.tile(signal.butter(order // 2, fc, btype=side, fs=rate, output="sos"), (2, 1))
        elif family == "butterworth":
            sos = signal.butter(order, fc, btype=side, fs=rate, output="sos")
        else:
            sos = signal.bessel(order, fc, btype=side, fs=rate, output="sos", norm="mag")
        implementation = settings.get("implementation", "iir")
        require(implementation in ("iir", "fir"), "Choose FIR or IIR")
        if implementation == "fir":
            taps = integer(settings["taps"], "taps", 9, 16385)
            require(taps % 2, "Use an odd crossover tap count")
            hz = np.linspace(0, rate / 2, max(1025, taps * 2 + 1))
            response = signal.freqz_sos if hasattr(signal, "freqz_sos") else signal.sosfreqz
            magnitude = abs(response(sos, worN=hz, fs=rate)[1])
            kernel = signal.firwin2(taps, hz, magnitude, fs=rate)
            sections = [{"type": "Conv", "parameters": {"type": "Values", "values": kernel.tolist()}}]
        else:
            sections = []
            for b0, b1, b2, a0, a1, a2 in sos.tolist():
                coefficients = {"type": "Free", "b0": b0/a0, "b1": b1/a0, "b2": b2/a0,
                                "a1": a1/a0, "a2": a2/a0}
                sections.append({"type": "Biquad", "parameters": coefficients})
    else:
        sections = []
    for correction in settings.get("allpass", []):
        sections.append({"type": "Biquad", "parameters": {
            "type": "Allpass", "freq": correction["hz"], "q": correction["q"]}})
    if "delay_s" in settings:
        delay = number(settings["delay_s"], "driver delay", 0)
        sections.append({"type": "Delay", "parameters": {"unit": "ms", "delay": delay * 1000}})
    if "invert" in settings:
        require(type(settings["invert"]) is bool, "Use a boolean polarity choice")
        sections.append({"type": "Gain", "parameters": {"gain": 0., "inverted": settings["invert"]}})
    require(sections, "Empty crossover setting")
    return sections


def crossover_design(design, rates, routes, settings):
    """Append independent driver settings. Different cutoffs make overlap or a gap explicit."""
    rates = distinct_rates(rates)
    draft = deepcopy(design)
    config = draft["config"]
    require(settings and settings.keys() <= routes.keys(), "Unknown or missing adjustment route")
    require(len(set(routes.values())) == len(routes), "Use distinct driver outputs")
    if config.get("filters") is None:
        config["filters"] = {}
    if config.get("pipeline") is None:
        config["pipeline"] = []
    for role, choice in settings.items():
        channel = integer(routes[role], "driver output", 0, config["devices"]["playback"]["channels"] - 1)
        names = []
        for rate in rates:
            sections = _sections(choice, rate)
            if not names:
                names = [f"crossover {role} {i}" for i in range(len(sections))]
                require(not config["filters"].keys() & set(names), "Repeated driver adjustment")
                config["filters"].update(zip(names, sections))
            require(len(names) == len(sections), "Rate implementations need the same stage roles")
            revision = draft.setdefault("rate_filters", {}).setdefault(
                str(rate), {"rate_hz": rate, "filters": {}})
            revision["filters"].update(zip(names, sections))
        config["pipeline"].append({"type": "Filter", "channels": [channel], "names": names})
    return draft


def _table(value, hz):
    if isinstance(value, AcousticData):
        return value
    return AcousticData("response", ("hz", "real", "imag"),
                        np.column_stack((hz, value["real"], value["imag"])),
                        metadata=value["metadata"], source={"id": value["source"]})


def _measured(point, role, table):
    quality = verify(point["quality"][role])
    require(all(o["role"] != "verification" for o in quality["observations"]),
            "Reserved alignment data cannot be used for fitting")
    sources = [o["source"] for o in quality["observations"] if o["role"] == "fit"]
    require(sources == [table.summary()["id"]], "Unverified crossover response")
    conditions = quality["policy"]["conditions"]
    metadata = table.metadata
    require(conditions.get("position") == point["position"] and not conditions.get("moving")
            and conditions.get("seat", point["seat"]) == point["seat"], "Quality position mismatch")
    require(not _spectral_limit(conditions), "Quality lacks shared phase support")
    if _reference_tap(conditions) is not None:
        require(_reference_tap(conditions) == _reference_tap(metadata), "Quality reference tap mismatch")
    for key in ("stimulus", "window", "orientation", "time_reference", "level_reference", "time_origin_s",
                "timing", "route", "frame", "xyz_m", "precision_m"):
        if key in conditions:
            require(conditions[key] == metadata.get(key), f"Quality {key} mismatch")
    return quality


def _position(point, routes, hz, electrical, groups, floor, overlap_db, owners):
    """Consume only fixed, downstream driver responses under a declared coherent stimulus."""
    require(point["role"] == "fit" and point["tap"] == "post_dsp" and not point.get("moving"),
            "Require fixed fitting paths referenced downstream of active processing")
    location = ("position", "frame", "xyz_m", "precision_m", "seat", "orientation")
    planned = _metadata({k: point[k] for k in location if k in point})
    tables = {name: _table(data, hz) for name, data in point["responses"].items() if name in routes}
    metadata = {name: table.metadata for name, table in tables.items()}
    eligible, reports = {}, {}
    if "quality" in point:
        require(not point.get("model"), "Choose measured responses or a model")
    else:
        require(isinstance(point.get("model"), str) and point["model"].strip(),
                "Supply alignment quality or a declared acoustic model")
    results = {}
    for key, group in groups.items():
        first, second = group["first"], group["second"]
        require(first and second and len(set(first + second)) == len(first + second)
                and set(first + second) <= routes.keys(), "Groups require disjoint driver sets")
        try:
            low, high = group["band_hz"]
            claims = {}
            for name in first + second:
                meta = metadata[name]
                _placement(meta, planned, None)
                for field in ("seat", "orientation"):
                    if field in planned and field in meta:
                        require(meta[field] == planned[field], f"Mismatched {field} for {name}")
                spans = meta.get("supported_hz")
                require(spans is None or any(a <= low <= high <= b for a, b in spans),
                        f"Interrupted spectral support at {key}, {name}")
                if "quality" in point:
                    if meta.get("route") in routes:
                        require(meta["route"] == name, f"Response names another driver path at {name}")
                    if name not in eligible:
                        eligible[name] = _measured(point, name, tables[name])
                        reports[name] = eligible[name]["id"]
                    require(covers(eligible[name], "alignment", low, high),
                            f"Missing alignment support at {key}, {name}")
                    # The same driver may contribute to several sums at a
                    # point. A second driver or point needs independent takes.
                    owner = (point["position"], name)
                    for observation in eligible[name]["observations"]:
                        for identity in evidence_ids(observation):
                            require(owners.get(identity, owner) == owner and claims.get(identity, owner) == owner,
                                    "Reused measured response across driver paths or positions")
                            claims[identity] = owner
            contributions = {}
            reference = tables[first[0]]
            ref = metadata[first[0]]
            require(np.array_equal(reference.hz, hz) and ref["position"] == point["position"],
                    "Mismatched position or response grid")
            for name in first + second:
                response = tables[name]
                _, values = coherent_pair(reference, response)
                for condition in ("stimulus", "window"):
                    require(metadata[name].get(condition) == ref.get(condition),
                            f"Changed {condition}")
                contributions[name] = values * electrical[name]
            # The reference may lie between two mutually incompatible locations.
            for a, b in combinations(first[1:] + second, 2):
                difference = _placement_difference(metadata[a], metadata[b])
                require(not difference, difference)
            pair = summation(hz, sum(contributions[name] for name in first),
                             sum(contributions[name] for name in second), band_hz=[low, high],
                             floor=floor, overlap_db=overlap_db)
            pair["placements"] = {
                name: {**planned, **{k: v for k, v in metadata[name].items() if k in location}}
                for name in first + second}
            owners.update(claims)
        except READ_ERRORS as exc:
            results[key] = {"complete": False, "withheld": str(exc)}
            continue
        reflections = point.get("early_reflection_s", {})
        pair["reflection_asymmetry_s"] = None
        if key in reflections:
            a, b = reflections[key]
            pair["reflection_asymmetry_s"] = number(b, "second reflection", 0) - number(a, "first reflection", 0)
        results[key] = pair
    return {"position": point["position"], "seat": point["seat"], "groups": results,
            "model": point.get("model"), "quality": reports,
            "sources": {name: row.summary()["id"] for name, row in tables.items()}}


def evaluate_crossovers(candidates, baseline, rates, profile, hz, routes, groups, points, *,
                        stimulus, mode="acoustic", floor=1e-10, overlap_db=20., evidence=None):
    """Evaluate every side and front-sum integration after every proposed change."""
    require(mode in ("acoustic", "conventional", "exploratory"), "Unknown crossover mode")
    require(baseline in candidates and groups and routes and len(set(routes.values())) == len(routes),
            "Supply the unchanged baseline, crossover groups and distinct drivers")
    rates = distinct_rates(rates)
    hz = _grid(hz)
    require(len({p["position"] for p in points}) == len(points), "Repeated crossover position")
    source = np.asarray(stimulus, dtype=float)
    require(source.ndim == 1 and np.isfinite(source).all() and np.any(source),
            "Declare the coherent input weights")
    rows = {}
    for name, directory in candidates.items():
        decision = decide(directory, "optimization", rates=rates, profile=profile,
                          evidence=(evidence or {}).get(name))
        reasons, variants, losses, metrics = list(decision["reasons"]), {}, [], {}
        for rate in rates:
            try:
                variant = load_variant(directory, rate)
                require(variant.binding == decision["variants"][str(rate)]["binding"],
                        "Graph changed after crossover admission")
                graph = variant.graph
                require(source.size == graph.inputs, "Wrong stimulus mapping")
                feeds = graph.transfer(hz) @ source
                electrical = {role: feeds[:, integer(ch, "driver route", 0, graph.outputs - 1)]
                              for role, ch in routes.items()}
                data = {"electrical": {k: {"real": v.real.tolist(), "imag": v.imag.tolist()}
                                       for k, v in electrical.items()}, "positions": []}
                variants[str(rate)] = data
                owners = {}
                for point in points:
                    try:
                        value = _position(point, routes, hz, electrical, groups, floor, overlap_db, owners)
                    except READ_ERRORS as exc:
                        reasons.append(f"{rate} Hz, {point['position']}: {exc}")
                        data["positions"].append({"position": point["position"], "withheld": str(exc)})
                        continue
                    data["positions"].append(value)
                    used = {}
                    for key, pair in value["groups"].items():
                        metrics[(str(rate), point["position"], key)] = pair
                        if pair["complete"]:
                            used.update(pair["placements"])
                            losses.extend(-r["loss_db"] for r in pair["rows"])
                        else:
                            reason = pair.get("withheld", "incomplete overlap")
                            reasons.append(f"{rate} Hz, {point['position']}, {key}: {reason}")
                    # Disjoint groups can each be coherent at different points.
                    # Preserve those results without admitting a joint fit.
                    for a, b in combinations(used.values(), 2):
                        if issue := _placement_difference(a, b):
                            reasons.append(f"{rate} Hz, {point['position']}: {issue} across groups")
                            break
            except READ_ERRORS as exc:
                reasons.append(f"{rate} Hz: {exc}")
        if not points or not losses:
            reasons.append("No coherent fixed-position comparison")
        rows[name] = {"decision": decision, "variants": variants, "reasons": reasons, "_metrics": metrics,
                      "worst_loss_db": -max(losses) if losses else None,
                      "mean_loss_db": -float(np.mean(losses)) if losses else None}
    reference = rows[baseline]["_metrics"]
    for name, row in rows.items():
        effects, spreads = [], []
        metrics = row.pop("_metrics")
        for (rate, position, key), observed in metrics.items():
            previous = reference.get((rate, position, key))
            before = previous["worst_loss_db"] if previous and previous["complete"] else None
            after = observed["worst_loss_db"] if observed["complete"] else None
            change = None if before is None or after is None else after - before
            effects.append({"rate_hz": int(rate), "position": position, "group": key,
                            "before_db": before, "after_db": after, "change_db": change})
            if mode == "acoustic" and change is not None and change < -1e-9:
                row["reasons"].append(f"Lost prior alignment at {position}, {key}")
        for key in groups:
            for rate in rates:
                pairs = [p for (r, _, group), p in metrics.items()
                         if group == key and r == str(rate) and p["complete"]]
                if any(not _distinct_positions(a, b) for left, right in combinations(pairs, 2)
                       for a in left["placements"].values() for b in right["placements"].values()):
                    row["reasons"].append(f"{rate} Hz, {key}: overlapping or incompatible placements")
                    continue
                values = [p["worst_loss_db"] for p in pairs]
                if len(values) >= 2:
                    spreads.append({"group": key, "rate_hz": rate, "position_spread_db": max(values)-min(values)})
        row.update(effects=effects, movement=spreads, status="eligible" if not row["reasons"] else "blocked")
    eligible = [name for name, row in rows.items() if not row["reasons"]]
    selected = None
    if mode != "conventional" and eligible:
        selected = max(eligible, key=lambda k: (rows[k]["worst_loss_db"], rows[k]["mean_loss_db"], k == baseline))
    return {"version": 1, "mode": mode, "rates": rates, "hz": hz.tolist(), "routes": routes,
            "groups": groups, "stimulus": source.tolist(), "profile": fingerprint(profile),
            "baseline": baseline, "candidates": rows, "selectable": eligible, "selected": selected,
            "requires_listening": ["imaging", "focus", "depth", "width", "height", "separation",
                                   "localization", "preference"]}
