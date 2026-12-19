"""Select one comparison quantity and retain the chain back to both native grids."""

from fractions import Fraction
import json

from ._comparison import _correspondence, _support, comparison_id, comparison_method
from ._comparison_export import _verify_correction
from ._comparison_grid import Grid, overlap, paired_interval
from ._findings import level, one, verify_event, verify_scan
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
            saved["pairs"] = [{"source_indices": p["source_indices"]} for p in view["pairs"]]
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
    other = "b" if side == "a" else "a"
    bound(events["status"] == "completed" and side in ("a", "b"), "Expected completed event search and side a or b")
    scans = {s: _scan(events["scans"][s], result["inputs"][s]["input"]) for s in "ab"}
    bound(scans[side]["scan_id"] == select["scan_id"], "Wrong originating scan")
    basis = events["bases"][select["basis"]]
    pair = one(basis["pairs"], "source_indices", select["pair"])
    rows = [r for r in pair["examples"] if side in r and r[side]["key"] == select["key"]]
    bound(len(rows) == 1, "Need one displayed association. Supply a fuller result or declare a gap")
    row, = rows
    bound(row[side]["scan_id"] == select["scan_id"], "Association from wrong scan")
    bound(type(pair["omitted"]) is int and pair["omitted"] >= 0
          and pair["total"] == pair["omitted"] + len(pair["examples"]), "Incorrect preview counts")
    context.update(scans=scans, association=row, total=pair["total"], omitted=pair["omitted"],
                   interval={k: v for k, v in basis.items() if k != "pairs"},
                   tolerance_seconds_ratio=events["tolerance_seconds_ratio"],
                   association_limitations=events["limitations"])
    if row["status"] == "matched":
        bound(other in row and select.get("other_scan_id") == row[other]["scan_id"]
              and select.get("other_key") == row[other]["key"], "Supply both matched event identities")
        return {"value": row["difference_seconds_ratio"], "unit": "seconds (B minus A)"}
    bound(row["status"] in ("unsupported", "ambiguous", "unmatched", "truncated", "out_of_overlap")
          and other not in row and "other_scan_id" not in select and "other_key" not in select
          and "difference_seconds_ratio" not in row, "One-sided association cannot supply a partner")
    return {"gap": row["status"]}


def select_comparison(result, select):
    settings, method = result["settings"], result["method"]
    fields(select, "comparison_id metric basis pair", "side scan_id key other_scan_id other_key"
           if select.get("metric") == "event" else "")
    words(select, "comparison_id metric basis")
    bound(comparison_id(result["inputs"], settings, method) == result["comparison_id"]
          == select["comparison_id"], "Wrong comparison ID or result binding")
    pair = select["pair"]
    bound(isinstance(pair, list) and len(pair) == 2 and all(type(i) is int for i in pair),
          "Supply ordered pair of source indices")
    one(settings["pairs"], "source_indices", pair)
    metric, basis = select["metric"], select["basis"]
    mode = settings["timing"]
    advanced = settings.get("timing_model", "integer") != "integer"
    requested = {"original"}
    if settings["resample"] and "common_rate" in result["views"]:
        requested.add("common_rate")
    if mode in ("align", "supplied"):
        requested.add("corrected" if advanced else "aligned")
    if settings["match_gain"] is not None:
        requested.add("gain_matched")
    bound(basis in requested, f"Unrequested comparison basis {basis}")
    bound(metric in ("timing", "residual_rms_fs", "residual_peak_fs", "event"),
          "Unknown comparison metric")
    if metric == "event":
        words(select, "side scan_id key")
        bound(settings["events"] is True and basis in ("original", "aligned", "corrected"),
              "Unrequested event association")
    views = _history(result, basis)
    timing = {k: v for k, v in result["timing"].items() if k not in ("targets", "windows")}
    if "targets" in result["timing"]:
        timing["target"] = one(result["timing"]["targets"], "source_indices", pair)
    context = {"comparison_id": result["comparison_id"], "settings": settings, "units": result["units"],
               "views": views, "timing": timing, "support": views[basis]["support"] if views[basis] else None}
    if basis == "gain_matched":
        context["gain"] = result["gain"]
    if metric == "timing":
        bound(mode != "none" and basis == ("common_rate" if "common_rate" in result["views"] else "original"),
              "Timing needs a requested estimate or supplied lag on the base grid")
        key = "estimated_model" if advanced else "estimated_lag_frames"
        if mode == "supplied":
            key = "supplied_lag_frames"
        if timing[key] is None:
            words(timing, key + "_reason")
            return {**context, "gap": timing[key + "_reason"]}
        return {**context, "value": timing[key], "unit": "grid frames and ppm" if advanced else "grid frames"}
    view = result["views"][basis]
    if metric == "event":
        context.update(_association(result, select, context))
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


def _verify_timing(selections, settings, timing, views):
    mode = settings["timing"]
    if mode == "none":
        bound(timing["status"] == "not_requested", "Unrequested timing estimate")
        return
    advanced = settings.get("timing_model", "integer") != "integer"
    basis = "corrected" if advanced else "aligned"
    applied = "applied_model" if advanced else "applied_lag_frames"
    if mode == "supplied":
        bound(timing["status"] == "supplied" and type(settings["lag_frames"]) is int
              and timing["supplied_lag_frames"] == settings["lag_frames"], "Incorrect supplied lag")
    else:
        bound(mode in ("estimate", "align"), "Unknown timing mode")
        estimate = "estimated_model" if advanced else "estimated_lag_frames"
        if timing["status"] == "supported":
            if advanced:
                model, fit = timing[estimate], timing["fit"]
                bound(model["kind"] == settings["timing_model"] and model["offset_frames"] == fit["offset_frames"]
                      and model["drift_ppm"] == fit["drift_ppm"], "Inconsistent estimated model")
            else:
                bound(type(timing[estimate]) is int and timing[estimate] == timing["best"]["lag_frames"]
                      and abs(timing[estimate]) <= settings["max_lag_frames"], "Inconsistent estimated lag")
        else:
            bound(timing["status"] in ("impossible", "unreliable", "ambiguous")
                  and timing[estimate] is None and timing[estimate + "_reason"] in timing["reasons"],
                  "Inconsistent unavailable timing")
        if "reference" in timing:
            bound(len(settings["reference"]) == 2, "Supply both timing references")
            for side, target, (channel, start, stop) in zip("ab", selections, settings["reference"]):
                target._source.select(start, stop, [channel])
                ref = timing["reference"][side]
                bound(ref["frames"] == [start, stop] and ref["source_index"] == channel
                      and ref["origin_frame"] == target.start_frame, "Inconsistent timing reference")
        else:
            bound(timing["status"] == "impossible" and timing[estimate + "_reason"] in
                  ("rate_mismatch", "unsupported_rate_ratio"), "Missing timing reference")
    if basis in views and views[basis] is None:
        bound(timing[applied] is None and timing[applied + "_reason"] == views[basis + "_reason"],
              "Inconsistent withheld view")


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
    mixed = a.metadata.rate_hz != b.metadata.rate_hz
    grids = None if mixed else [Grid(v, rate) for v in selections]
    original = views["original"]
    ops = [{"op": "set_elapsed_zero", "a_frame": a.start_frame, "b_frame": b.start_frame}]
    pairing = {"op": "pair_samples", "rate_hz": rate, "lag_frames": 0}
    if grids:
        ops.append(pairing)
    bound(original["parent"] == "inputs" and original["operations"] == ops
          and original["support"] == _json(_support(a, b, grids)), "Inconsistent original comparison maps")
    _verify_timing(selections, settings, timing, views)
    parent = "original"
    if views.get("common_rate"):
        bound(mixed and settings["resample"]
              and max(Fraction(a.metadata.rate_hz, b.metadata.rate_hz).as_integer_ratio()) <= MAX_RATE_FACTOR,
              "Invalid common rate")
        grids = [Grid(v, rate, filtered=True) for v in selections]
        view = views["common_rate"]
        operations = [{"side": side, **grid.operation} for side, grid in zip("ab", grids)]
        if view["pairs"]:
            operations.append(pairing)
        bound(view["parent"] == parent and view["support"] == _json(overlap(*grids, 0))
              and view["operations"] == _json(operations), "Inconsistent common rate maps")
        parent = "common_rate"
    for name in ("original", "common_rate", "aligned", "corrected", "gain_matched"):
        if views.get(name) and views[name]["pairs"] is not None:
            bound([p["source_indices"] for p in views[name]["pairs"]] == pairs, "Inconsistent view pairs")
    if views.get("aligned"):
        view = views["aligned"]
        supplied = settings["timing"] == "supplied"
        lag = settings["lag_frames"] if supplied else timing["estimated_lag_frames"]
        operations = [{"op": "assume_b_delay" if supplied else "apply_estimated_b_delay",
                       "lag_frames": lag, "basis": "supplied" if supplied else "estimated"}]
        if view["pairs"]:
            operations.append({**pairing, "lag_frames": lag})
        bound(type(lag) is int and view["parent"] == parent and view["operations"] == operations
              and view["support"] == _json(overlap(*grids, lag))
              and (not view["pairs"] or timing["applied_lag_frames"] == lag),
              "Inconsistent applied delay or aligned support")
        parent = "aligned"
    if views.get("corrected") and views["corrected"]["pairs"]:
        _verify_correction(a, b, finding, select["basis"] if views.get("gain_matched") else "corrected")
    elif views.get("gain_matched"):
        gain, view = finding["gain"], views["gain_matched"]
        lag = views[parent]["support"]["lag_frames"]
        scale = {"op": "scale_b", "factor": gain["factor"], "gain_db": gain["gain_db"]}
        bound(view["parent"] == gain["parent"] == parent and view["support"] == _json(overlap(*grids, lag))
              and view["operations"] == [scale, {**pairing, "lag_frames": lag}], "Inconsistent gain view")
    if select["metric"] == "event":
        _verify_association(selections, finding, select)
