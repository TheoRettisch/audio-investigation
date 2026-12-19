"""Select one comparison quantity and retain the chain back to both native grids."""

from fractions import Fraction
import json

from ._comparison import (
    _correspondence, _support, comparison_id, comparison_method, pairing_gap, residual_extremum,
)
from ._comparison_gain import gain_factor, gain_interval
from ._comparison_grid import Grid, overlap, paired_interval
from ._correction import TimingMap, corrected_grids, corrected_support, correction_operations
from ._findings import level, number, one, verify_event, verify_scan
from ._local_timing import _PHASES, _model
from ._phase_findings import METRICS, check_grid, phase_value, select_phase, verify_phase
from ._processing import MAX_RATE_FACTOR
from ._record_json import bound, encode, fields, words


def _json(value):
    return json.loads(json.dumps(value, allow_nan=False))


def _history(result, name):
    """Keep maps and operations, omitting unselected pairs and full-channel statistics."""
    views = {}
    while name != "inputs":
        bound(name not in views and name in ("original", "common_rate", "aligned", "corrected",
                                             "gain_matched"), "Invalid comparison ancestry")
        view = result["views"][name]
        if view is None:
            reason = result["views"][name + "_reason"]
            bound(reason and reason != "not_requested", f"Unrequested {name} view")
            views[name] = None
            views[name + "_reason"] = reason
            if name == "gain_matched":
                name = result["gain"]["parent"]
            elif name == "common_rate":
                name = "original"
            else:
                name = "common_rate" if "common_rate" in result["views"] else "original"
            continue
        saved = {k: view[k] for k in ("parent", "operations", "support")}
        if view["pairs"] is None:
            words(view, "pairs_reason")
            saved.update(pairs=None, pairs_reason=view["pairs_reason"])
        else:
            saved["pairs"] = []
            for pair in view["pairs"]:
                indices = [pair[s]["source_index"] for s in "ab"]
                bound(encode(indices) == encode(pair["source_indices"]), "Inconsistent residual channels")
                saved["pairs"].append({"source_indices": indices})
        views[name] = saved
        name = view["parent"]
    bound("original" in views, "Missing comparison origin")
    return views


def _scan(scan, view):
    bound(encode(scan["input"]) == encode(view), "Event scan input differs from comparison")
    return {**{k: scan[k] for k in ("method", "settings", "support", "units", "limitations")},
            **{k: scan["findings"][k] for k in ("scan_id", "total", "omitted")}}


def _association(result, select, context):
    events = result["events"]
    side = select["side"]
    bound(events["status"] == "completed" and side in ("a", "b"), "Expected completed event search and side a or b")
    scans = {s: _scan(events["scans"][s], result["inputs"][s]["input"]) for s in "ab"}
    basis = events["bases"][select["basis"]]
    pair = one(basis["pairs"], "source_indices", select["pair"])
    rows = [r for r in pair["examples"] if side in r and r[side]["key"] == select["key"]]
    bound(len(rows) == 1, "Need one displayed association. Supply a fuller result or declare a gap")
    row, = rows
    bound(type(pair["omitted"]) is int and pair["omitted"] >= 0
          and pair["total"] == pair["omitted"] + len(pair["examples"]), "Incorrect preview counts")
    context.update(scans=scans, association=row, total=pair["total"], omitted=pair["omitted"],
                   interval={k: v for k, v in basis.items() if k != "pairs"},
                   tolerance_seconds_ratio=events["tolerance_seconds_ratio"],
                   association_limitations=events["limitations"])
    return _association_value(context, select)


def _association_value(context, select):
    row, side = context["association"], select["side"]
    other = "b" if side == "a" else "a"
    bound(side in ("a", "b") and side in row
          and context["scans"][side]["scan_id"] == row[side]["scan_id"] == select["scan_id"]
          and row[side]["key"] == select["key"], "Association from wrong scan or key")
    if row["status"] == "matched":
        bound(other in row and select.get("other_scan_id") == row[other]["scan_id"]
              == context["scans"][other]["scan_id"]
              and select.get("other_key") == row[other]["key"], "Supply both matched event identities")
        return {"value": row["difference_seconds_ratio"], "unit": "seconds (B minus A)"}
    bound(row["status"] in ("unsupported", "ambiguous", "unmatched", "truncated", "out_of_overlap")
          and other not in row and "other_scan_id" not in select and "other_key" not in select
          and "difference_seconds_ratio" not in row, "One-sided association cannot supply a partner")
    return {"gap": row["status"]}


def _selector(result, select, inputs):
    settings = result["settings"]
    spectral = select.get("metric") in METRICS
    required = "comparison_id metric basis pair"
    if spectral:
        fields(select, required + " bin rate_hz fft_frames", "frequency_hz")
    elif select.get("metric") == "event":
        fields(select, required, "side scan_id key other_scan_id other_key")
    else:
        fields(select, required)
    words(select, "comparison_id metric basis")
    bound(comparison_id(inputs, settings, result["method"]) == result["comparison_id"]
          == select["comparison_id"], "Wrong comparison ID or result binding")
    pair = select["pair"]
    bound(isinstance(pair, list) and len(pair) == 2 and all(type(i) is int for i in pair),
          "Supply ordered pair of source indices")
    one(settings["pairs"], "source_indices", pair)
    metric, basis = select["metric"], select["basis"]
    mode = settings["timing"]
    advanced = settings.get("timing_model", "integer") != "integer"
    requested = {"original"}
    rates = [inputs[s]["input"]["source"]["rate_hz"] for s in "ab"]
    if settings["resample"] and rates[0] != rates[1]:
        requested.add("common_rate")
    if mode in ("align", "supplied"):
        requested.add("corrected" if advanced else "aligned")
    if settings["match_gain"] is not None:
        requested.add("gain_matched")
    bound(basis in requested, f"Unrequested comparison basis {basis}")
    bound(spectral or metric in ("timing", "residual_rms_fs", "residual_peak_fs", "event"),
          "Unknown comparison metric")
    if spectral:
        bound(settings.get("phase_coherence") is True and basis != "gain_matched"
              and not (basis == "original" and "common_rate" in requested),
              "Unrequested phase/coherence basis")
        check_grid(select, settings, dict(zip("ab", rates)))
    if metric == "event":
        words(select, "side scan_id key")
        bound(settings["events"] is True and basis in ("original", "aligned", "corrected"),
              "Unrequested event association")
    if metric == "timing":
        bound(mode != "none" and basis == ("common_rate" if "common_rate" in requested else "original"),
              "Timing needs a requested estimate or supplied lag on the base grid")


def _timing_value(settings, timing):
    advanced = settings.get("timing_model", "integer") != "integer"
    key = "estimated_model" if advanced else "estimated_lag_frames"
    if settings["timing"] == "supplied":
        key = "supplied_lag_frames"
    if timing[key] is None:
        words(timing, key + "_reason")
        return {"gap": timing[key + "_reason"]}
    return {"value": timing[key], "unit": "grid frames and ppm" if advanced else "grid frames"}


def check_comparison_selector(finding, select):
    inputs = {s: {"input": view} for s, view in zip("ab", finding["inputs"], strict=True)}
    _selector(finding, select, inputs)
    timing = finding["timing"]
    if timing["status"] == "supported":
        # A supplied summary cannot reduce the search step or change its clock.
        rate = min(view["source"]["rate_hz"] for view in finding["inputs"])
        advanced = finding["settings"].get("timing_model", "integer") != "integer"
        step = 1 / _PHASES if advanced else 1
        bound(type(timing["grid_rate_hz"]) is int and timing["grid_rate_hz"] == rate
              and number(timing["resolution_frames"]) == step
              and number(timing["resolution_seconds"]) == step / rate,
              "Inconsistent timing grid or resolution")
        if advanced:
            fit = timing["fit"]
            bound(number(fit["worst_residual_frames"]) == abs(number(fit["worst_window"]["residual_frames"])),
                  "Inconsistent timing scatter")
    metric, basis = select["metric"], select["basis"]
    view = finding["views"][basis]
    bound(encode(finding["support"]) == encode(view["support"] if view else None),
          "Inconsistent selected comparison support")
    if "target" in finding["timing"]:
        bound(encode(finding["timing"]["target"]["source_indices"]) == encode(select["pair"]),
              "Wrong timing target pair")
    if metric == "timing":
        expected = _timing_value(finding["settings"], finding["timing"])
    elif metric == "event":
        expected = _association_value(finding, select)
    elif metric in METRICS:
        phase = finding["phase_coherence"]
        if "bin" in phase:
            expected = phase_value(phase, select)
        else:
            gap = phase.get("pair", phase.get("basis", phase)).get("reason", finding["views"].get(basis + "_reason"))
            bound(bool(gap), "Missing phase bin or gap")
            expected = {"gap": gap}
    elif view is None or view["pairs"] is None:
        expected = {"gap": view["pairs_reason"] if view else finding["views"][basis + "_reason"]}
    else:
        one(view["pairs"], "source_indices", select["pair"])
        bound("value" in finding, "Missing measured residual")
        return
    bound(all(encode(finding.get(k)) == encode(v) for k, v in expected.items()),
          "Inconsistent selected comparison value or gap")


def select_comparison(result, select, details=None):
    _selector(result, select, result["inputs"])
    settings, pair = result["settings"], select["pair"]
    metric, basis = select["metric"], select["basis"]
    views = _history(result, basis)
    timing = {k: v for k, v in result["timing"].items() if k not in ("targets", "windows")}
    if "targets" in result["timing"]:
        timing["target"] = one(result["timing"]["targets"], "source_indices", pair)
    context = {"comparison_id": result["comparison_id"], "settings": settings, "units": result["units"],
               "views": views, "timing": timing, "support": views[basis]["support"] if views[basis] else None}
    if basis == "gain_matched":
        context["gain"] = result["gain"]
    if metric == "timing":
        return {**context, **_timing_value(settings, timing)}
    view = result["views"][basis]
    if metric == "event":
        context.update(_association(result, select, context))
        return context
    if metric in METRICS:
        context.update(select_phase(result, select, context, details))
        return context
    if view is None or view["pairs"] is None:
        return {**context, "gap": view["pairs_reason"] if view else views[basis + "_reason"]}
    selected = one(view["pairs"], "source_indices", pair)
    bound(selected["pair_count"] == context["support"]["pair_count"] > 0, "Inconsistent paired support")
    quantity = metric.removeprefix("residual_")
    residual = selected["residual"]
    return {**context, **level(residual, quantity, "linear FS", quantity.replace("_fs", "_dbfs")),
            "extremum": residual["extremum"]}


def _verify_association(selections, finding, select):
    basis = select["basis"]
    view = finding["views"][basis]
    timing = {"original": "selection_starts", "aligned": view["operations"][0].get("basis"),
              "corrected": finding["settings"].get("timing_model")}[basis]
    interval = paired_interval(view["support"], timing)
    tolerance = Fraction(str(finding["settings"]["event_tolerance_ms"])) / 1000
    bound(_json(interval.summary()) == finding["interval"]
          and list(tolerance.as_integer_ratio()) == finding["tolerance_seconds_ratio"],
          "Inconsistent association interval or tolerance")
    row = finding["association"]
    times = {}
    for side, selection, index in zip("ab", selections, select["pair"]):
        scan = finding["scans"][side]
        verify_scan(selection, scan)
        if side not in row:
            continue
        hit = row[side]
        verify_event(selection, scan, hit)
        bound(hit["source_index"] == index and hit["category"] == row["category"],
              "Event channel or category differs from association")
        native = Fraction(hit["anchor_frame"] - selection.start_frame, selection.metadata.rate_hz)
        times[side] = native if side == "a" else (native - interval.delay) / interval.ratio
    if row["status"] == "matched":
        difference = times["b"] - times["a"]
        bound(abs(difference) <= tolerance and list(difference.as_integer_ratio()) == finding["value"]
              and float(difference) == row["difference_seconds"], "Inconsistent signed event displacement")
        if interval.corrected:
            a, b = selections
            rate_b = b.metadata.rate_hz * interval.ratio
            predicted = b.start_frame + interval.delay * b.metadata.rate_hz + times["a"] * rate_b
            bound(row["observed_b_frame"] == row["b"]["anchor_frame"]
                  and row["predicted_b_frame_ratio"] == list(predicted.as_integer_ratio())
                  and row["difference_a_frames_ratio"] == list((difference * a.metadata.rate_hz).as_integer_ratio())
                  and row["difference_b_frames_ratio"] == list((difference * rate_b).as_integer_ratio()),
                  "Inconsistent corrected event displacement")


def _verify_timing(selections, settings, timing, grids, grid_reason):
    mode = settings["timing"]
    if mode == "none":
        bound(timing["status"] == "not_requested", "Unrequested timing estimate")
        return
    if mode == "supplied":
        bound(timing["status"] == "supplied" and type(settings["lag_frames"]) is int
              and timing["supplied_lag_frames"] == settings["lag_frames"], "Incorrect supplied lag")
        return

    bound(mode in ("estimate", "align"), "Unknown timing mode")
    kind = settings.get("timing_model", "integer")
    advanced = kind != "integer"
    estimate = "estimated_model" if advanced else "estimated_lag_frames"
    if grid_reason:
        bound(timing["status"] == "impossible" and timing[estimate] is None
              and timing[estimate + "_reason"] == grid_reason and timing["reasons"] == [grid_reason],
              "Timing unavailable on the requested grid")
        return
    bound(len(settings["reference"]) == 2, "Supply both timing references")
    for side, target, (channel, start, stop) in zip("ab", selections, settings["reference"]):
        target._source.select(start, stop, [channel])
        ref = timing["reference"][side]
        bound(ref["frames"] == [start, stop] and ref["source_index"] == channel
              and ref["origin_frame"] == target.start_frame, "Inconsistent timing reference")
    if timing["status"] != "supported":
        bound(timing["status"] in ("impossible", "unreliable", "ambiguous")
              and timing[estimate] is None and timing[estimate + "_reason"] == timing["reasons"][0]
              and timing[estimate + "_reason"] not in ("rate_mismatch", "unsupported_rate_ratio"),
              "Inconsistent unavailable timing")
    elif advanced:
        fit = timing["fit"]
        offset, ppm = number(fit["offset_frames"]), number(fit["drift_ppm"])
        bound(kind in ("fractional", "drift") and abs(ppm) <= settings.get("max_drift_ppm", 0)
              and 1 + ppm / 1e6 > 0, "Invalid fitted clock")
        expected = _json(_model(offset, ppm, kind, *grids, fit["supported_centers_grid_frames"]))
        bound(encode(timing[estimate]) == encode(expected)
              and (timing["applied_model"] is None or encode(timing["applied_model"]) == encode(expected))
              and all(encode(fit[k]) == encode(v) for k, v in expected.items()),
              "Inconsistent estimated model or exact timing map")
    else:
        bound(type(timing[estimate]) is int and timing[estimate] == timing["best"]["lag_frames"]
              and abs(timing[estimate]) <= settings["max_lag_frames"], "Inconsistent estimated lag")


def _check_view(views, name, parent, grids, support, operations, pairs):
    """Derive availability from the grid before trusting a reported gap."""
    view = views[name]
    reason = pairing_gap(grids, support)
    if reason:
        bound(view["pairs"] is None and view["pairs_reason"] == reason,
              f"Inconsistent {name} gap")
    else:
        bound(view["pairs"] is not None
              and encode([p["source_indices"] for p in view["pairs"]]) == encode(pairs),
              f"Inconsistent {name} pairs")
        pairing = {"model": support["model"]} if "model" in support else {"lag_frames": support["lag_frames"]}
        operations.append({"op": "pair_samples", "rate_hz": support["grid_rate_hz"], **pairing})
    bound(view["parent"] == parent and encode(view["operations"]) == encode(_json(operations))
          and encode(view["support"]) == encode(_json(support)), f"Inconsistent {name} support or operations")
    return reason


def _withheld(views, name, reason):
    bound(views[name] is None and views[name + "_reason"] == reason, f"Inconsistent withheld {name} view")


def _verify_shift(finding, parent, grids, grid_reason, pairs):
    settings, views, timing = finding["settings"], finding["views"], finding["timing"]
    advanced = settings.get("timing_model", "integer") != "integer"
    supplied = settings["timing"] == "supplied"
    name = "corrected" if advanced else "aligned"
    applied = "applied_model" if advanced else "applied_lag_frames"
    estimate = "estimated_model" if advanced else "estimated_lag_frames"
    shift = settings["lag_frames"] if supplied else timing[estimate]
    if grid_reason or shift is None:
        reason = grid_reason or timing[estimate + "_reason"]
        _withheld(views, name, reason)
    else:
        if advanced:
            grids = corrected_grids(grids, TimingMap.from_summary(shift))
            support = corrected_support(grids, shift)
            operations = correction_operations(grids, shift)
        else:
            support = overlap(*grids, shift)
            operations = [{"op": "assume_b_delay" if supplied else "apply_estimated_b_delay",
                           "lag_frames": shift, "basis": "supplied" if supplied else "estimated"}]
        reason = _check_view(views, name, parent, grids, support, operations, pairs)
    if reason:
        bound(timing[applied] is None and timing[applied + "_reason"] == reason,
              "Inconsistent withheld timing")
    else:
        bound(encode(timing[applied]) == encode(shift), "Inconsistent applied timing")
    return name, grids, reason


def _verify_gain(finding, parent, grids, reason, pairs):
    gain, views = finding["gain"], finding["views"]
    bound(gain["parent"] == parent, "Inconsistent gain parent")
    if not reason:
        base = views[parent]["support"]
        expected, interval = gain_interval(*grids, base, finding["settings"]["match_gain"])
        if interval:
            reference = gain["reference"]
            bound(reference["pair_count"] == interval[1] - interval[0], "Inconsistent gain support")
            expected.update(gain_factor(reference))
        bound(all(encode(gain[k]) == encode(v) for k, v in expected.items()),
              "Inconsistent gain reference or factor")
        reason = expected.get("factor_reason")
    if reason:
        bound(gain["status"] == "unavailable" and gain["factor"] is None
              and gain["factor_reason"] == reason, "Inconsistent gain gap")
        _withheld(views, "gain_matched", reason)
        return
    bound(gain["status"] == "applied", "Unavailable gain factor")
    support = base if "model" in base else overlap(*grids, base["lag_frames"])
    scale = {"op": "scale_b", "factor": gain["factor"], "gain_db": gain["gain_db"]}
    _check_view(views, "gain_matched", parent, grids, support, [scale], pairs)


def _verify_extremum(finding, grids, metric):
    peak, support = finding["extremum"], finding["support"]
    if peak is None:
        bound(finding["value"] == 0, "Nonzero residual without an extremum")
        return
    first = support["a"]["paired_grid_frames"][0]
    row = peak["a_map"]["grid_frame"] if "a_map" in peak else peak["a_frames"][0] - grids[0].origin
    offset = row - first
    signed = number(peak["signed_fs"])
    bound(type(row) is int and 0 <= offset < support["pair_count"] and signed != 0
          and (metric != "residual_peak_fs" or abs(signed) == finding["value"])
          and encode(peak) == encode(_json(residual_extremum(grids, support, offset, signed))),
          "Inconsistent residual extremum or source maps")


def verify_comparison(selections, finding, select):
    a, b = selections
    settings, views, timing = finding["settings"], finding["views"], finding["timing"]
    pairs = [p["source_indices"] for p in settings["pairs"]]
    mapping = _correspondence(a, b, pairs)
    bound(all(settings[k] == v for k, v in mapping.items()), "Inconsistent pair assignments")
    method = comparison_method(settings)
    bound(all(finding["method"][k] == v for k, v in method.items() if not k.endswith("_version")),
          "Unsupported comparison method")

    rate = min(a.metadata.rate_hz, b.metadata.rate_hz)
    ratio = Fraction(a.metadata.rate_hz, b.metadata.rate_hz)
    grids = [Grid(v, rate) for v in selections] if ratio == 1 else None
    parent = "original"
    operations = [{"op": "set_elapsed_zero", "a_frame": a.start_frame, "b_frame": b.start_frame}]
    reason = _check_view(views, parent, "inputs", grids, _support(a, b, grids), operations, pairs)
    grid_reason = reason
    if ratio != 1 and settings["resample"]:
        parent = "common_rate"
        if max(ratio.as_integer_ratio()) > MAX_RATE_FACTOR:
            grid_reason = reason = "unsupported_rate_ratio"
            if select["basis"] != "original":
                _withheld(views, parent, reason)
        else:
            grid_reason = None
            grids = [Grid(v, rate, filtered=True) for v in selections]
            if select["basis"] != "original":
                operations = [{"side": side, **grid.operation} for side, grid in zip("ab", grids)]
                reason = _check_view(views, parent, "original", grids, overlap(*grids, 0), operations, pairs)

    _verify_timing(selections, settings, timing, grids, grid_reason)
    if select["basis"] in ("aligned", "corrected", "gain_matched") and settings["timing"] in ("align", "supplied"):
        parent, grids, reason = _verify_shift(finding, parent, grids, grid_reason, pairs)
    if select["basis"] == "gain_matched":
        _verify_gain(finding, parent, grids, reason, pairs)
    if select["metric"] == "event":
        _verify_association(selections, finding, select)
    elif select["metric"] in METRICS:
        verify_phase(finding, select, grids, reason)
    elif select["metric"].startswith("residual_") and "value" in finding:
        _verify_extremum(finding, grids, select["metric"])
