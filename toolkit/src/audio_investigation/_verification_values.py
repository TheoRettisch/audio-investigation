"""Bind a scalar to its actual support, then compare inclusive exact intervals."""

from fractions import Fraction
from itertools import product

from ._criteria import _settings
from ._recipe import number
from ._record_json import bound, fields, require, words


def _decimal(value):
    return Fraction(str(value))


def ratio(value):
    return list(value.as_integer_ratio())


def limits(outcome):
    if "exact" in outcome:
        lower = upper = target = _decimal(outcome["exact"])
    elif "target" in outcome:
        target = _decimal(outcome["target"])
        tolerance = _decimal(outcome["absolute_tolerance"])
        lower, upper = target - tolerance, target + tolerance
    else:
        target = None
        lower = _decimal(outcome["lower"]) if "lower" in outcome else None
        upper = _decimal(outcome["upper"]) if "upper" in outcome else None
    return lower, upper, target


def compare_interval(observed, outcome):
    low, high = observed
    lower, upper, _ = limits(outcome)
    if (lower is not None and high < lower) or (upper is not None and low > upper):
        return "contradicted", "Observation interval disjoint from limits"
    if (lower is not None and low < lower) or (upper is not None and high > upper):
        return "inconclusive", "Observation interval crosses a limit"
    return "met", "Observation interval inside inclusive limits"


def angular_difference(value, target):
    return (value - target + 180) % 360 - 180


def compare_phase(observed, outcome):
    """Keep the arc continuous until after computing its midpoint and width."""
    low, high = observed
    half = Fraction(high - low, 2)
    distance = abs(angular_difference(low + half, _decimal(outcome["target"])))
    tolerance = _decimal(outcome["absolute_tolerance"])
    if tolerance == 180 or distance + half <= tolerance:
        return "met", "Phase arc inside inclusive tolerance"
    if half < 180 and distance > tolerance + half:
        return "contradicted", "Phase arc disjoint from tolerance"
    return "inconclusive", "Phase arc overlaps a tolerance boundary"


def _event_scope(hit, view, gaps):
    left, right = view.get("marker", view["frames"])
    bound(left <= hit["anchor_frame"] < right, f"Event outside marker [{left}, {right})")
    # Short flanks affect detector sensitivity but do not erase an observed
    # digital excursion. A clipped extent or ambiguous anchor does.
    evidence = hit["evidence"]
    if evidence.get("ambiguity") or not all(evidence.get(k, True) for k in ("start_observed", "end_observed")):
        gaps.append("Incomplete or ambiguous event")


def _scope(check, entry, roles):
    finding, selector = entry["finding"], entry["select"]
    method, metric = check["method"], check["metric"]
    bound(method == entry["operation"], "Wrong observation method")
    expected = {"event_displacement": "event", "lag": "timing"}.get(metric, metric)
    if method != "events":
        bound(selector["metric"] == expected, f"Expected {expected} selector")
    gaps = []
    channels = []
    for declared, actual in zip(check["inputs"], finding["inputs"], strict=True):
        scope = actual["selection"]
        bound(scope["channels"] == declared["channels"], f"Wrong channel order for {declared['role']}")
        channels.append(declared["channels"][0])
        left, right = declared["frames"]
        start, stop = scope["start_frame"], scope["stop_frame"]
        bound(left <= start < stop <= right, f"Selection outside required [{left}, {right})")
        if start > left:
            gaps.append(f"{declared['role']} missing [{left}, {start})")
        if stop < right:
            gaps.append(f"{declared['role']} missing [{stop}, {right})")
    if method == "compare":
        bound(selector["pair"] == channels, "Wrong ordered pair")
        bound(selector["basis"] == check["basis"], f"Expected {check['basis']} basis")
        settings = finding["settings"]
        if metric == "lag":
            bound(settings["timing"] in ("estimate", "align"), "A supplied lag is not an estimate")
        if check["basis"] == "gain_matched":
            timed = any(k in check["settings"] for k in ("lag_frames", "max_lag_frames", "reference"))
            bound(timed == (settings["timing"] in ("supplied", "align")), "Different gain timing basis")
        if metric == "event_displacement":
            for side, view in zip("ab", check["inputs"]):
                if side in finding["association"]:
                    _event_scope(finding["association"][side], view, gaps)
        if metric.startswith("residual") and "value" in finding:
            for side, view in zip("ab", check["inputs"]):
                support = finding["support"][side]
                left, right = view["frames"]
                start, stop = (Fraction(*support["paired_" + k + "_frame_ratio"]) for k in ("start", "stop"))
                if start > left or stop < right:
                    gaps.append(f"{side} paired support [{start}, {stop}) within [{left}, {right})")
        if check["basis"] in ("aligned", "corrected", "gain_matched") and settings["timing"] == "align":
            for ref, view in zip(settings["reference"], check["inputs"]):
                start, stop = view.get("marker", view["frames"])
                if ref[0] == view["channels"][0] and ref[1] < stop and start < ref[2]:
                    gaps.append("Timing fit reuses target samples")
                    break
    elif method == "events":
        hit = finding["value"]
        bound(hit["source_index"] == channels[0], "Wrong event channel")
        _event_scope(hit, check["inputs"][0], gaps)
    else:
        bound(selector["source_index"] == channels[0], "Wrong selected channel")
    actual_roles = {view["role"]: dict(roles[view["role"]], rate_hz=saved["source"]["rate_hz"])
                    for view, saved in zip(check["inputs"], finding["inputs"])}
    for key, value in _settings(check, actual_roles).items():
        if metric in ("phase", "coherence") and key in ("bin", "rate_hz", "fft_frames"):
            actual = selector[key]
        else:
            actual = finding["settings"].get(key, "integer" if key == "timing_model" else None)
        bound(actual == value, f"Different {key} setting")
    if "gap" in finding:
        gaps.append(finding["gap"])
    return gaps


def displacement(seconds, fa, fb, rate, domain, elapsed_a, errors, rate_error):
    """Propagate B-time error and uncertainty in the B/A slope at the A anchor."""
    def convert(offset, slope):
        if domain == "b_native":
            return offset * fb
        return offset / slope * (fa if domain == "a_native" else 1)

    delta = seconds * rate
    require(rate > rate_error >= 0, "Invalid clock rate uncertainty")
    endpoints = [convert(delta + error - change * elapsed_a, rate + change)
                 for error, change in product(errors, (-rate_error, rate_error))]
    return convert(delta, rate), (min(endpoints), max(endpoints))


def _errors(error, drift, phase):
    if error is None:
        return (Fraction(0), Fraction(0)), Fraction(0)
    fields(error, "minus plus reason" + (" rate_ppm" if drift else ""), "timing_seconds" if phase else "")
    words(error, "reason")
    for key in ("minus", "plus", "rate_ppm") if drift else ("minus", "plus"):
        require(number(error[key], key) >= 0, "Negative uncertainty")
    return (-_decimal(error["minus"]), _decimal(error["plus"])), _decimal(error.get("rate_ppm", 0)) / 10**6


def _timing_floor(timing):
    return max(_decimal(timing["resolution_frames"]) / 2,
               _decimal(timing.get("fit", {}).get("worst_residual_frames", 0)))


def observe(check, entry, roles, error=None):
    if entry["kind"] == "gap":
        require(error is None, "A gap has no uncertainty interval")
        return {"reasons": [entry["reason"]]}
    if check["method"] == "qualitative":
        require(error is None and entry["kind"] in ("report", "listening"),
                "Qualitative checks need attributed observations or gaps")
        return {"reasons": []}

    finding, metric = entry["finding"], check["metric"]
    reasons = _scope(check, entry, roles)
    result = {"unit": check["unit"], "reasons": reasons}
    if "gap" in finding:
        require(error is None, "A gap has no uncertainty interval")
        return result

    event = metric == "event_displacement"
    timing = finding.get("timing", {})
    estimated = metric == "lag" or (event and check["basis"] != "original"
                                     and timing.get("status") != "supplied")
    drift = event and check["settings"].get("timing_model") == "drift"
    errors, rate_error = _errors(error, drift, metric == "phase")
    unknown = estimated and (error is None or min(-errors[0], errors[1]) <= 0 or drift and not rate_error)
    if estimated:
        # Grid spacing and observed scatter impose floors, never an accuracy guarantee.
        floor = _timing_floor(timing)
        if event:
            floor /= timing["grid_rate_hz"]
        errors = (min(-floor, errors[0]), max(floor, errors[1]))
    if metric == "phase":
        if check["settings"].get("physical_timing") and "timing_seconds" not in (error or {}):
            result["value_ratio"] = ratio(_decimal(finding["value"]))
            if error:
                result["uncertainty_basis"] = error
            reasons.append("Missing justified physical timing uncertainty")
            return result
        seconds = (error or {}).get("timing_seconds", 0)
        require(number(seconds, "timing_seconds") >= 0, "Negative timing uncertainty")
        bound_seconds = _decimal(seconds)
        if check["basis"] in ("aligned", "corrected") and timing["status"] == "supported":
            bound_seconds = max(bound_seconds, _timing_floor(timing) / timing["grid_rate_hz"])
        hz = Fraction(*finding["phase_coherence"]["bin"]["frequency_hz_ratio"])
        rotation = 360 * hz * bound_seconds
        errors = (errors[0] - rotation, errors[1] + rotation)
        result["timing_degrees_ratio"] = ratio(rotation)
    value = finding["value"]
    if event:
        a, b = finding["inputs"]
        fa, fb = a["source"]["rate_hz"], b["source"]["rate_hz"]
        rate = Fraction(*finding["interval"].get("b_rate_ratio", [1, 1]))
        domain = None
        if check["unit"] == "frames":
            require("frame_domain" in check or fa == fb and not drift, "Specify frame_domain")
            domain = result["frame_domain"] = check.get("frame_domain", "a_native")
        anchor = finding["association"]["a"]["anchor_frame"]
        elapsed = Fraction(anchor - a["selection"]["start_frame"], fa)
        value, interval = displacement(Fraction(*value), fa, fb, rate, domain, elapsed, errors, rate_error)
    else:
        if metric == "strongest_bin":
            settings = finding["settings"]
            value = Fraction(value["bin"] * settings["rate_hz"], settings["fft_frames"])
        elif metric == "anchor":
            value = Fraction(value["anchor_frame"])
        elif metric == "lag" and isinstance(value, dict):
            value = Fraction(*value["offset_frames_ratio"])
        else:
            value = _decimal(value)
        interval = tuple(value + error for error in errors)
        if metric == "coherence":
            interval = max(0, interval[0]), min(1, interval[1])

    result["value_ratio"] = ratio(value)
    if unknown:
        reasons.append("Missing justified timing or rate uncertainty")
    else:
        result["interval_ratios"] = [ratio(v) for v in interval]
        result["uncertainty_basis"] = error or "Digital quantity on the specified grid"
    return result
