"""Detached target grids, scoped confirmations and distinct compensation layers."""

import numpy as np

from .._record_json import fingerprint
from ._io import integer, number, require
from .design import _curve, _grid, _support
from .eligibility import decide


def _on_grid(item, hz, refinement):
    """A detached confirmation names each frequency, even for relative loudness."""
    grid = item.get("hz")
    if (not isinstance(grid, list) or not all(type(f) in (float, int) for f in grid)
            or grid != hz.tolist()):
        return False
    if refinement:
        curves = [item.get("adjustment_db")]
    else:
        curves = [item["override_db"]] if "override_db" in item else []
        if "levels" in item:
            levels = item["levels"]
            if not isinstance(levels, list) or len(levels) < 2 or not all(isinstance(r, dict) for r in levels):
                return False
            curves.extend(r.get("adjustment_db") for r in levels)
    return bool(curves) and all(isinstance(c, list) and len(c) == len(grid) for c in curves)


def _confirmed(items, context, hz, *, refinement=False):
    """Review only supplied revisions. Withdrawal must not resurrect a previous setting."""
    current, rejected = {}, []
    for item in items:
        key = item["id"]
        require(type(key) is str and key, "Name each confirmation")
        revision = integer(item["revision"], "confirmation revision")
        old = current.get(key)
        require(old is None or old["revision"] != revision, "Ambiguous confirmation revision")
        if old is None or revision > old["revision"]:
            current[key] = item
    accepted = []
    for key, item in current.items():
        permitted = (item.get("confirmed") is True and item.get("allow", True) is True
                     and item.get("deny", False) is False and item.get("expired", False) is False
                     and item.get("inferred", False) is False and item.get("source")
                     and item.get("confirmation") and fingerprint(item.get("context")) == fingerprint(context))
        if not permitted:
            rejected.append({"id": key, "revision": item["revision"],
                             "reason": "Incompatible scope or no active confirmation"})
        elif not _on_grid(item, hz, refinement):
            rejected.append({"id": key, "revision": item["revision"],
                             "reason": "Missing or incompatible confirmed frequency grid"})
        elif "target_binding" in item and item["target_binding"] != fingerprint(
                {k: v for k, v in item.items() if k != "target_binding"}):
            rejected.append({"id": key, "revision": item["revision"],
                             "reason": "Changed target after confirmation"})
        else:
            accepted.append(item)
    return accepted, rejected


def _interpolate(knots, setting, count, reference=None):
    require(len(knots) >= 2, "Supply at least two observed settings")
    x = [number(row["setting"], "observed setting") for row in knots]
    require(all(b > a for a, b in zip(x, x[1:])), "Order settings strictly")
    y = [_curve(row["adjustment_db"], count, "adjustment") for row in knots]
    if reference is not None:
        require(reference in x and not y[x.index(reference)].any(), "Require identity at reference gain")
    if not x[0] <= setting <= x[-1]:
        return None
    i = max(0, int(np.searchsorted(x, setting)) - 1)
    amount = (setting - x[i]) / (x[i+1] - x[i])
    return y[i] * (1 - amount) + y[i+1] * amount


def _layer(method, values, reason=None):
    return {"method": method, "status": "withheld" if reason else "off" if method == "off" else "active",
            "adjustment_db": values.tolist(), "reason": reason}


def _loudness(level, method, profile, fixed, continuous, count):
    require(method in ("auto", "fixed", "continuous", "personalized", "off"), "Unknown loudness method")
    zero = np.zeros(count)
    if method == "off":
        return _layer(method, zero)
    if not level:
        return _layer(method, zero, "Missing relative or calibrated setting")
    unit = level["unit"]
    require(unit in ("relative", "SPL"), "Specify relative or SPL level units")
    if unit == "SPL" and not level.get("calibration"):
        return _layer(method, zero, "Missing SPL calibration revision")
    value = number(level["setting"], "setting")
    reference = number(level["reference"], "reference level")
    if method == "auto":
        method = "personalized" if profile and profile.get("levels") else "continuous" if continuous else "fixed"
    settings = {"personalized": profile, "fixed": fixed, "continuous": continuous}[method]
    if not settings or settings.get("unit", "relative") != unit:
        return _layer(method, zero, "Missing compatible level evidence")
    if method == "personalized":
        if not settings.get("levels"):
            return _layer(method, zero, "Missing confirmed level series")
        adjustment = _interpolate(settings["levels"], value, count, reference)
    else:
        lo, hi = [number(v, "level range") for v in settings["range"]]
        require(lo <= reference <= hi, "Reference outside compensation domain")
        adjustment = None
        if lo <= value <= hi:
            if value == reference:
                adjustment = zero
            elif method == "fixed":
                adjustment = _curve(settings["adjustment_db"], count, "fixed adjustment")
            else:
                slope = _curve(settings["db_per_unit"], count, "continuous adjustment")
                adjustment = slope * (reference - value)
    if adjustment is None:
        return _layer(method, zero, "Outside observed level range")
    return _layer(method, adjustment)


def _environment(settings, enabled, count):
    zero = np.zeros(count)
    if not enabled:
        return _layer("off", zero)
    if not settings or not settings.get("source") or settings.get("background_db") is None:
        return _layer("environment", zero, "Missing background spectrum")
    observed = _curve(settings["background_db"], count, "background spectrum")
    reference = _curve(settings["reference_db"], count, "reference spectrum")
    amount = number(settings["masking_fraction"], "masking fraction", 0, 1)
    delta = amount * np.maximum(0, observed - reference)
    if settings.get("hvac"):
        hvac = settings["hvac"]
        require(hvac.get("state"), "Identify the HVAC condition")
        delta += _curve(hvac["adjustment_db"], count, "HVAC layer")
    if settings.get("telemetry"):
        telemetry = settings["telemetry"]
        require(telemetry.get("unit") and telemetry.get("source"), "Identify telemetry units and source")
        contribution = _interpolate(telemetry["levels"], number(telemetry["setting"], "telemetry"), count)
        if contribution is None:
            return _layer("environment", zero, "Outside telemetry support")
        delta += contribution
    cap = number(settings["max_db"], "environmental maximum", 0, 60)
    return _layer("environment", np.clip(delta, -cap, cap))


def _margins(directory, profile, rates, band, evidence):
    if directory is None or profile is None:
        return None, None
    policy = dict(evidence or {})
    if any(rule["unit"] == "Hz" for item in profile["equipment"] for rule in item["limits"]):
        require(policy.get("band_hz", band) == band, "Conflicting target and equipment bands")
        policy["band_hz"] = band
    result = decide(directory, "optimization", profile=profile, rates=rates, evidence=policy)
    available = []
    if result["status"] == "eligible":
        for row in result["variants"].values():
            output = row["gain"]["trace"][-1]
            available.extend(m for m in output["after_reserve_db"] if m is not None)
    return result, min(available) if available else None


def targets(hz, observations, *, context, directory=None, profile=None, rates=None,
            references=None, custom=None, selected="baseline", confirmations=(), refinements=(),
            level=None, loudness="auto", fixed=None, continuous=None,
            environment=None, apply_environment=True, max_boost_db=3., max_cut_db=6.,
            band_hz=None, evidence=None):
    """Compare proposed physical targets. A selected curve must still pass actual filter design."""
    hz = _grid(hz)
    count = len(hz)
    require(isinstance(context, dict) and all(isinstance(context.get(k), str) and context[k].strip()
                                             for k in ("equipment", "seat")),
            "Specify the equipment, seat and applicable context")
    require(any(row.get("seat") == context["seat"] for row in observations),
            "No fitting data for this context's seat")
    require(type(apply_environment) is bool, "Use a boolean environment switch")
    values, scatter, support = _support(observations, hz)
    lo, hi = (float(hz[0]), float(hz[-1])) if band_hz is None else band_hz
    require(number(lo, "lower Hz", 0) < number(hi, "upper Hz"), "Invalid target band")
    number(max_boost_db, "max_boost_db", 0, 60)
    number(max_cut_db, "max_cut_db", 0, 60)
    admission, margin = _margins(directory, profile, rates, [lo, hi], evidence)
    unchanged = np.median(values, axis=0)
    active = support & (lo <= hz) & (hz <= hi)
    # The design grid must lie inside the open band for every requested
    # emitted variant. Keep the requested values visible when unsupported.
    excluded = {}
    if admission:
        for rate in admission["rates"]:
            outside = hz >= rate / 2
            excluded[str(rate)] = hz[outside].tolist()
            active &= ~outside
    stable = np.ptp(values, axis=0) <= np.maximum(1.5, 3 * scatter.max(axis=0))
    allowance = min(max_boost_db, max(0, margin or 0))
    minimum = np.max(values + scatter - max_cut_db, axis=0)
    maximum = np.min(values - scatter + allowance, axis=0)
    baseline = np.where(active & stable & (minimum <= maximum),
                        np.clip(np.zeros(count), minimum, maximum), unchanged)
    curves = {"unchanged": unchanged, "neutral": np.zeros(count), "baseline": baseline}
    for namespace, named in (("reference", references), ("custom", custom)):
        for name, curve in (named or {}).items():
            require(name, "Name each supplied reference or custom target")
            curves[f"{namespace}:{name}"] = _curve(curve, count, name)
    confirmations, refinements = tuple(confirmations), tuple(refinements)
    require({item["id"] for item in confirmations}.isdisjoint(item["id"] for item in refinements),
            "Do not reuse a target confirmation as a refinement")
    accepted, rejected = _confirmed(confirmations, context, hz)
    listening, skipped = _confirmed(refinements, context, hz, refinement=True)
    rejected.extend(skipped)
    if listening:
        refined = baseline.copy()
        for row in listening:
            refined += _curve(row["adjustment_db"], count, "listening refinement")
        curves["refined"] = refined
    confirmed = accepted[0] if len(accepted) == 1 else None
    if confirmed and "override_db" in confirmed:
        curves["personalized"] = curves.get("refined", baseline) + _curve(
            confirmed["override_db"], count, "confirmed target override")
    volume = _loudness(level, loudness, confirmed, fixed, continuous, count)
    noise = _environment(environment, apply_environment, count)
    both = np.asarray(volume["adjustment_db"]) + np.asarray(noise["adjustment_db"])
    candidates = {}
    for key, curve in curves.items():
        combined = curve.copy() if key == "unchanged" else curve + both
        delta = combined - unchanged
        violations = []
        if np.any((~active) & (abs(delta) > 1e-12)):
            violations.append("Adjustment outside supported operating band")
        if np.any((~stable) & (delta > 1e-12)):
            violations.append("Unresolved spatial deficit")
        if np.any(delta > max_boost_db + 1e-12) or np.any(delta < -max_cut_db - 1e-12):
            violations.append("Combined target exceeds hard correction range")
        gain = max(0., float(np.max(delta)))
        if margin is not None and gain > margin + 1e-12:
            violations.append("Combined target consumes the original reserve")
        if admission is None or admission["status"] != "eligible" or margin is None:
            violations.append("Unverified baseline protection or output margin")
        candidates[key] = {"target_db": curve.tolist(), "combined_db": combined.tolist(),
                           "max_required_boost_db": gain, "reasons": violations,
                           "status": "blocked" if violations else "candidate_for_design"}
    selectable = [k for k, item in candidates.items() if not item["reasons"]]
    reason = None
    if selected not in candidates:
        reason = "Requested profile unavailable or ambiguous"
    elif selected not in selectable:
        reason = "Requested target violates active constraints"
    fallback = "baseline" if "baseline" in selectable else "unchanged" if "unchanged" in selectable else None
    return {"version": 1, "hz": hz.tolist(), "context": context, "observations": fingerprint(observations),
            "band_hz": [lo, hi], "support": active.tolist(), "excluded_by_rate_hz": excluded,
            "references": candidates,
            "level": level, "loudness": volume, "environment": noise,
            "environment_revision": fingerprint(environment) if apply_environment else None,
            "confirmations": [fingerprint(item) for item in accepted + listening],
            "withheld": rejected, "protection": admission, "available_boost_db": margin,
            "requested": selected, "selected": selected if not reason else fallback,
            "reason": reason, "selectable": selectable, "operation": "target_comparison_only"}
