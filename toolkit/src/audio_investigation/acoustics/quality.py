"""Purpose-specific acoustic evidence and comparisons against fixed limits."""

from decimal import Decimal
import math

import numpy as np

from .._record_json import encode, fields, fingerprint, words
from ._common import band, db, integer, label, number, phase_floor, require, snapshot, vector
from .exchange import _metadata, _spectral_limit

PURPOSES = ("tonal", "alignment", "absolute", "distortion", "restriction")
_CHECKS = ("clipped", "chain_ok", "environment_ok", "control_ok", "absolute_ok", "timing_ok",
           "phase_ok", "products_ok", "independent")
_SEVERITY = ("valid", "limited", "inconclusive", "invalid")
# Compare angular margins to a nanodegree so FFT roundoff cannot split an
# exact boundary. Even the longest DFT gives >85,000 such units per frame.
_ANGLE_DECIMALS = 9


def freeze(policy):
    """Expand engineering defaults before evaluating any observations."""
    p = snapshot(policy)
    fields(p, "bands_hz conditions method control minimum_change_db max_repeat_db",
           "units min_coverage min_snr_db min_coherence min_observations max_phase_deg")
    words(p, "method control")
    require(isinstance(p["conditions"], dict) and p["conditions"], "Declare measurement conditions")
    _metadata({k: p["conditions"][k] for k in ("rate_hz", "supported_hz", "phase_measured", "moving",
                                              "peak_centered", "reference_tap", "timing") if k in p["conditions"]})
    require(isinstance(p["bands_hz"], list) and p["bands_hz"], "Declare requested bands")
    last = -1
    for boundaries in p["bands_hz"]:
        lo, hi = band(boundaries)
        require(lo >= last and lo < hi, "Use ordered, non-overlapping Hz bands")
        last = hi
    require(p.setdefault("units", "dB") in ("dB", "dBFS", "SPL", "relative_dB"), "Unknown level units")
    number(p["minimum_change_db"], "minimum meaningful change dB", 1e-12, 1000)
    number(p["max_repeat_db"], "maximum unchanged repeat range dB", 0, 1000)
    if "max_phase_deg" in p:
        number(p["max_phase_deg"], "maximum repeat phase spread in degrees", 0, 90)
    number(p.setdefault("min_coverage", 1), "minimum coverage", 0, 1)
    integer(p.setdefault("min_observations", 2), "minimum independent observations", 2)
    if p.setdefault("min_snr_db", None) is not None:
        number(p["min_snr_db"], "minimum SNR")
    if p.setdefault("min_coherence", None) is not None:
        number(p["min_coherence"], "minimum coherence", 0, 1)
    return p


def _bin_limits(limits, rate, n):
    lo, hi = limits
    return math.ceil(Decimal(str(lo)) * n / rate), math.floor(Decimal(str(hi)) * n / rate)


def _phase_identity(row):
    provenance = row["provenance"]
    return fingerprint([row["method"], row["control"], row["conditions"], row.get("evidence_id"),
                        provenance.get("transfer_id"), provenance.get("phase_grid"),
                        [[b["band_hz"], b.get("phase")] for b in row["bands"]]])


def _validate_phase(phase, limits, grid, windows):
    require(grid and windows, "Missing transfer phase grid")
    fields(phase, "angles_rad steps_rad first_step_bin")
    n = grid["dft_frames"]
    first, last = _bin_limits(band(limits, grid["rate_hz"]), grid["rate_hz"], n)
    step = phase["first_step_bin"]
    if step is not None:
        earliest = max(0, first-1) if first == last else first
        integer(step, "phase increment bin", earliest, min(first, n//2-1))
    for key, size in (("angles_rad", last - first + 1), ("steps_rad", max(1, last - first))):
        if key == "steps_rad" and step is None:
            require(phase[key] == [] and first == last, "Missing adjacent phase evidence")
            continue
        series = phase[key]
        require(isinstance(series, list) and len(series) == (3 if len(windows) > 1 else 1),
                "Missing transfer window phase bounds")
        for values in series:
            angle = vector(values, "phase")
            require(len(angle) == size and np.all(abs(angle) <= 2 * np.pi), "Invalid transfer phase grid")


def _validate(rows, policy):
    require(isinstance(rows, list), "Supply an observation list")
    for row in rows:
        fields(row, "source role conditions method control bands",
               " ".join((*_CHECKS, "units", "evidence_id", "window_ids", "provenance")))
        words(row, "source method control")
        if "evidence_id" in row:
            label(row["evidence_id"], "evidence_id")
        if "window_ids" in row:
            windows = row["window_ids"]
            require(isinstance(windows, list) and all(isinstance(v, str) and v for v in windows)
                    and windows == sorted(set(windows)) and row.get("evidence_id") == fingerprint(windows),
                    "Changed transfer window identity")
        require(row["role"] in ("fit", "repeat", "verification"), "Unknown measurement role")
        require(isinstance(row["conditions"], dict), "Supply observed conditions")
        for key in _CHECKS:
            require(row.get(key) is None or type(row[key]) is bool, f"Use true, false or null for {key}")
        require(isinstance(row["bands"], list), "Supply observed bands")
        provenance = row.get("provenance", {})
        require(isinstance(provenance, dict), "Supply observation provenance as an object")
        grid = provenance.get("phase_grid")
        if grid is not None or "phase_evidence_id" in provenance:
            fields(grid, "rate_hz dft_frames time_reference reference_tap")
            integer(grid["rate_hz"], "rate_hz", 1)
            integer(grid["dft_frames"], "dft_frames", 4, 2**22)
            label(grid["time_reference"], "time reference")
            require("window_ids" in row, "Missing transfer window identity")
        seen = set()
        for item in row["bands"]:
            fields(item, "band_hz", "level_db coverage excited coherence snr_db uncertainty_db "
                   "absolute_ok timing_ok phase_ok products_ok continuous window_range_db absolute phase")
            bounds = item.get("window_range_db")
            if bounds is not None:
                require(isinstance(bounds, list) and len(bounds) == 2, "Supply two repeat levels in dB")
                low, high = bounds
                number(low, "minimum repeat level")
                require(number(high, "maximum repeat level") >= low, "Invalid repeat range")
            if "absolute" in item:
                reading = item["absolute"]
                fields(reading, "calibration_id weighting spl_db uncertainty_db")
                label(reading["calibration_id"], "calibration revision")
                require(reading["weighting"] in ("A", "C", "Z"), "Invalid SPL weighting")
                number(reading["spl_db"], "SPL")
                number(reading["uncertainty_db"], "SPL uncertainty", 0)
            for key in ("absolute_ok", "timing_ok", "phase_ok", "products_ok", "continuous"):
                require(item.get(key) is None or type(item[key]) is bool, f"Use true, false or null for {key}")
            limits = tuple(band(item["band_hz"]))
            require(item["band_hz"] in policy["bands_hz"] and limits not in seen,
                    "Unrequested or duplicate measurement band")
            seen.add(limits)
            if "phase" in item:
                _validate_phase(item["phase"], limits, grid, row.get("window_ids"))
            for key in ("coverage", "coherence"):
                if item.get(key) is not None:
                    number(item[key], key, 0, 1)
            for key in ("level_db", "snr_db", "uncertainty_db"):
                if item.get(key) is not None:
                    number(item[key], key, 0 if key == "uncertainty_db" else -10000, 10000)
            require(item.get("excited") is None or type(item["excited"]) is bool, "Declare excitation")
        if grid is not None:
            require(provenance.get("phase_evidence_id") == _phase_identity(row), "Changed transfer phase evidence")


def _span_deg(items, key):
    """Conservative circular span, exact within the allowed short arc."""
    from .measurements import _wrapped

    # Track both ends so repeats on opposite sides of the primary cannot
    # each use the entire allowance. A wide local span must survive
    # rewrapping its endpoints relative to another take.
    anchor = np.asarray(items[0]["phase"][key][0])
    low, high, within = np.zeros((3, len(anchor)))
    for item in items:
        series = item["phase"][key]
        if len(series) == 3:
            within = np.maximum(within, np.subtract(series[2], series[1]))
        for angle in series:
            delta = _wrapped(np.asarray(angle) - anchor)
            low = np.minimum(low, delta)
            high = np.maximum(high, delta)
    return np.minimum(180., np.degrees(np.maximum(high - low, within)))


def _repeat_phase(p, rows, items, limits, failures):
    """Bound unshifted phase at each native bin, including retained windows."""
    grids = [row.get("provenance", {}).get("phase_grid") for row in rows]
    if "max_phase_deg" not in p and not any("window_ids" in row or "transfer_id" in row.get("provenance", {})
                                            for row in rows):
        return {}  # Entirely external observations use the owner's phase and timing checks.
    retry = "Check polarity and repeat with a stable common timing reference"
    if not rows or not all(grids) or not all("phase" in item for item in items):
        failures.append(("inconclusive", "Missing complete repeat phase evidence", retry))
        return {}
    grid = grids[0]
    if any(encode(g) != encode(grid) for g in grids[1:]):
        failures.append(("invalid", "Repeat timing reference or phase grid changed", retry))
        return {}

    spread = _span_deg(items, "angles_rad")
    rate, n = grid["rate_hz"], grid["dft_frames"]
    first, last = _bin_limits(limits, rate, n)
    bins = np.arange(first, last + 1)
    # A04's one-frame repeat tolerance expressed in phase. Also require
    # positive projection, regardless of frequency or a supplied looser cap.
    bound = np.minimum(p.get("max_phase_deg", 90.), 360. * bins / n)
    if np.any(np.round(spread, _ANGLE_DECIMALS) >= 90):
        failures.append(("invalid", "Repeat phase reaches quadrature or opposing polarity", retry))
    elif np.any(np.round(spread - bound, _ANGLE_DECIMALS) > 0):
        failures.append(("inconclusive", "Repeat phase variation exceeds bound", retry))
    # A whole cycle can disappear at a single frequency. A pure delay of
    # one frame rotates adjacent DFT bins by 360/n degrees, even at a wrap.
    starts = {item["phase"]["first_step_bin"] for item in items}
    delay = None
    if None in starts or len(starts) != 1:
        failures.append(("inconclusive", "Missing common adjacent phase support", retry))
    else:
        step = float(_span_deg(items, "steps_rad").max())
        delay = step * n / 360
        if round(step - 360 / n, _ANGLE_DECIMALS) > 0:
            failures.append(("inconclusive", "Repeat group-delay variation exceeds one frame", retry))
    worst = int(np.argmax(spread - bound))
    return dict(phase_span_upper_deg=float(spread.max()), group_delay_span_upper_frames=delay,
                phase_check_hz=float(bins[worst]) * rate / n,
                phase_span_at_check_deg=float(spread[worst]), phase_limit_at_check_deg=float(bound[worst]))


def evidence_ids(row):
    """Names and physical observation identities that cannot count as a fresh take."""
    return {row["source"], row.get("evidence_id", row["source"]), *row.get("window_ids", [])}


def _assess_band(p, rows, limits, purposes):
    issues = []
    conditions = p["conditions"]
    rate = conditions.get("rate_hz")
    intervals = conditions.get("supported_hz")
    if rate and limits[1] > rate / 2:
        issues.append(("invalid", "Band exceeds the declared Nyquist frequency", "Use the native sample rate"))
    if intervals is not None and not any(a <= limits[0] <= limits[1] <= b for a, b in intervals):
        issues.append(("limited", "Band exceeds continuous declared support", "Split or remeasure the band"))
    levels, uncertainties, support, ids = [], [], [], set()
    bounds, absolute = [], []
    roles = {row["role"] for row in rows}
    if "verification" in roles and "fit" in roles:
        issues.append(("invalid", "Fit and verification roles mixed", "Separate verification observations"))
    if not ({"verification", "fit"} & roles):
        issues.append(("inconclusive", "Missing primary observation", "Acquire an identified baseline"))
    items = []
    for row in rows:
        name = row["source"]
        members = evidence_ids(row)
        duplicate = bool(members & ids)
        ids.update(members)
        if duplicate or row.get("independent") is False:
            issues.append(("limited", f"{name} dependent observation", "Acquire a fresh independent repeat"))
        for key in ("method", "control", "conditions", "units"):
            if encode(row.get(key, "dB")) != encode(p[key]):
                issues.append(("invalid", f"{name} {key} mismatch", "Repeat under the frozen conditions"))
        item = next((b for b in row["bands"] if b["band_hz"] == limits), {})
        items.append(item)
        coverage = item.get("coverage")
        support.append(dict(source=name, coverage=coverage, excited=item.get("excited"),
                            level_db=item.get("level_db"), role=row["role"]))
        if coverage is None or coverage == 0:
            issues.append(("inconclusive", f"{name} missing band", "Measure the missing band"))
        elif coverage < p["min_coverage"]:
            issues.append(("inconclusive", f"{name} insufficient coverage", "Recover missing support"))
        elif coverage < 1:
            issues.append(("limited", f"{name} partial coverage", "Restrict the claim or repeat the band"))
        if item.get("continuous") is False:
            issues.append(("limited", f"{name} discontinuous support", "Split or remeasure the requested band"))
        if item.get("excited") is not True:
            issues.append(("inconclusive", f"{name} excitation unverified", "Check the reference spectrum"))
        if item.get("level_db") is None:
            issues.append(("inconclusive", f"{name} unavailable level", "Recover a supported level"))
        elif not duplicate and row.get("independent") is not False:
            level = Decimal(str(item["level_db"]))
            levels.append(level)
            bounds.append(level)
            if "window_range_db" in item:
                if item["window_range_db"] is None:
                    issues.append(("inconclusive", f"{name} unverified repeated windows",
                                   "Supply independent complete unchanged windows"))
                else:
                    bounds.extend(Decimal(str(v)) for v in item["window_range_db"])
            if "absolute" in item:
                absolute.append(item["absolute"])
            uncertainties.append(Decimal(str(item.get("uncertainty_db") or 0)))
        if p["min_snr_db"] is not None:
            if item.get("snr_db") is None or item["snr_db"] < p["min_snr_db"]:
                issues.append(("inconclusive", f"{name} inadequate SNR", "Check the measured floor"))
        if p["min_coherence"] is not None:
            if item.get("coherence") is None or item["coherence"] < p["min_coherence"]:
                issues.append(("inconclusive", f"{name} inadequate coherence", "Obtain independent averages"))
    spread = max(bounds) - min(bounds) if len(levels) >= 2 else None
    if len(levels) < p["min_observations"] or "repeat" not in roles:
        issues.append(("inconclusive", "Insufficient unchanged repeats", "Repeat without moving the microphone"))
    elif spread > Decimal(str(p["max_repeat_db"])):
        issues.append(("inconclusive", "Repeat variation exceeds bound", "Check drift and repeat unchanged"))
    uses = {}
    for purpose in purposes:
        checks = {"clipped": False, "control_ok": True, "chain_ok": True, "environment_ok": True}
        if purpose == "alignment":
            checks.update(timing_ok=True, phase_ok=True)
        if purpose in ("absolute", "restriction"):
            checks.update(absolute_ok=True)
        if purpose == "distortion":
            checks.update(products_ok=True)
        failures = issues.copy()
        specific = {}
        if purpose == "alignment":
            if reason := _spectral_limit(conditions):
                failures.append(("invalid", reason, "Reestablish a common timing reference"))
            if len(levels) >= 2 and "repeat" in roles:
                specific = _repeat_phase(p, rows, items, limits, failures)
        if purpose in ("absolute", "restriction") and absolute:
            if (len(absolute) != len(levels) or
                    len({(a["calibration_id"], a["weighting"]) for a in absolute}) != 1):
                failures.append(("invalid", "Calibration revision or weighting differs",
                                 "Repeat with the same verified SPL reference"))
            if len(absolute) >= 2:
                values = [Decimal(str(a["spl_db"])) for a in absolute]
                variation = max(values) - min(values)
                if variation > Decimal(str(p["max_repeat_db"])):
                    failures.append(("inconclusive", "SPL repeat variation exceeds bound",
                                     "Repeat at a verified unchanged sound level"))
                error = max(Decimal(str(a["uncertainty_db"])) for a in absolute)
                specific = dict(repeat_span_db=float(variation),
                                uncertainty_db=float(variation + error + max(uncertainties)))
        for row, item in zip(rows, items):
            for check, expected in checks.items():
                value = row.get(check, item.get(check))
                if check in item and value is expected:
                    value = item[check]
                if value is not expected:
                    state = "inconclusive" if value is None else "invalid"
                    reason = "missing" if state == "inconclusive" else "failed"
                    failures.append((state, f"{row['source']} {check} {reason}", f"Recheck {check}"))
        failures.sort(key=lambda i: _SEVERITY.index(i[0]), reverse=True)
        uses[purpose] = dict(**specific, status=failures[0][0] if failures else "valid",
                             reasons=list(dict.fromkeys(item[1] for item in failures)),
                             next_check=failures[0][2] if failures else None)
    return dict(band_hz=limits, uses=uses, support=support, independent_count=len(levels),
                repeat_span_db=float(spread) if spread is not None else None,
                uncertainty_db=float(spread + max(uncertainties)) if spread is not None else None)


def assess(policy, observations, *, purposes=("tonal", "alignment")):
    """Retain every requested band. Only valid support enters the eligible lists."""
    p = freeze(policy)
    rows = snapshot(observations)
    _validate(rows, p)
    require(isinstance(purposes, (list, tuple)) and purposes and all(k in PURPOSES for k in purposes)
            and len(set(purposes)) == len(purposes), "Supply distinct supported purposes")
    bands = [_assess_band(p, rows, limits, purposes) for limits in p["bands_hz"]]
    masks = {k: [row["uses"][k]["status"] == "valid" for row in bands] for k in purposes}
    eligible = {k: [row["band_hz"] for row, good in zip(bands, mask) if good] for k, mask in masks.items()}
    result = dict(schema="acoustic-quality/1", policy=p, policy_id=fingerprint(p),
                  purposes=list(purposes), observations=rows, bands=bands, masks=masks, eligible=eligible)
    return dict(result, id=fingerprint(result))


def verify(report, *, current_sources=None, policy_id=None):
    """Recompute all decisions before use. Source currency comes from the current owner."""
    require(isinstance(report, dict) and all(k in report for k in ("policy", "observations", "purposes")),
            "Supply an acoustic quality report")
    actual = assess(report["policy"], report["observations"], purposes=report["purposes"])
    require(encode(actual) == encode(report), "Acoustic quality report or eligibility changed")
    if policy_id is not None:
        require(policy_id == actual["policy_id"], "Acoustic criteria changed")
    if current_sources is not None:
        require(isinstance(current_sources, (list, tuple, set)) and
                all(row["source"] in current_sources for row in actual["observations"]),
                "Stale acoustic source revision")
    return actual


def covers(verified, purpose, low, high):
    """Require continuous valid closed bands, including both sides of any shared edge."""
    cursor = low
    seen = False
    for row in verified["bands"]:
        left, right = row["band_hz"]
        if right < low or left > high:
            continue
        if left > cursor or row["uses"].get(purpose, {}).get("status") != "valid":
            return False
        seen = True
        cursor = right
    return seen and low <= high <= cursor


def compare(report, changes, *, purpose="tonal"):
    """Test positive benefits in dB. A threshold exactly reached after uncertainty qualifies."""
    q = verify(report)
    require(purpose in q["purposes"], "Purpose was not assessed")
    require(isinstance(changes, list), "Supply identified comparison bands")
    threshold = Decimal(str(q["policy"]["minimum_change_db"]))
    seen, decisions = {}, []
    for change in changes:
        fields(change, "band_hz benefit_db", "uncertainty_db")
        limits = tuple(band(change["band_hz"]))
        require(change["band_hz"] in q["policy"]["bands_hz"] and limits not in seen,
                "Unrequested or duplicate change band")
        number(change["benefit_db"], "observed benefit", -10000, 10000)
        number(change.get("uncertainty_db", 0), "additional uncertainty", 0, 10000)
        seen[limits] = change
    for i, row in enumerate(q["bands"]):
        change = seen.get(tuple(row["band_hz"]))
        lower = None
        use = row["uses"][purpose]
        check = use["next_check"]
        if not change:
            check = "Obtain the missing comparison"
        elif q["masks"][purpose][i]:
            lower = (Decimal(str(change["benefit_db"])) - Decimal(str(use.get("uncertainty_db", row["uncertainty_db"])))
                     - Decimal(str(change.get("uncertainty_db", 0))))
            if lower < threshold:
                check = "Repeat matched trials to resolve the proposed benefit"
        decisions.append(dict(band_hz=row["band_hz"], observation=change,
                              repeat_span_db=use.get("repeat_span_db", row["repeat_span_db"]), support=row["support"],
                              lower_bound_db=float(lower) if lower is not None else None,
                              decision="resolvable improvement" if lower is not None and lower >= threshold
                              else "unresolved", next_check=check))
    return dict(quality_id=q["id"], purpose=purpose, minimum_change_db=float(threshold), bands=decisions)


def _phase_evidence(transfer, keep, adjacent, first_bin, repeated):
    """Keep H1 and original-window bounds on the exact native support."""
    from .measurements import _wrapped

    bins = np.flatnonzero(keep)
    angles = np.angle(transfer.gain.data[bins])
    evidence = dict(angles_rad=[angles.tolist()], steps_rad=[], first_step_bin=None)
    if repeated:
        evidence["angles_rad"].extend(v[bins].tolist() for v in transfer.window_phase_rad)
    if len(bins) == 1:
        # A single-bin question (e.g. acquisition at a layout frequency)
        # needs one contiguous neighbor to test for a whole-cycle slip.
        index = bins[0]
        for i in (index, index - 1):
            if 0 <= i < len(adjacent) and adjacent[i]:
                bins = np.array([i, i + 1])
                angles = np.angle(transfer.gain.data[bins])
                break
        else:
            return evidence
    evidence["first_step_bin"] = int(first_bin + bins[0])
    evidence["steps_rad"].append(_wrapped(np.diff(angles)).tolist())
    if repeated:
        evidence["steps_rad"].extend(v[bins[:-1]].tolist() for v in transfer.window_steps_rad)
    return evidence


def observe_transfer(transfer, bands_hz, *, source, role, conditions, chain_ok, environment_ok,
                     control_ok, timing_ok=None, views=None, absolute_level=None):
    """Derive coverage, level and witness identity from the actual A03 result.

    Optional A05 steady support and A02 absolute checks must belong to this
    observation. A level check covers only its own band, never a different bin.
    """
    from .measurements import Transfer, _joint, _ranges
    from .reflections import Diagnostics

    require(isinstance(transfer, Transfer), "Supply a measured transfer")
    info = transfer.summary()
    rate = info["rate_hz"]
    ref = info["reference"]
    mic = info["measured"]
    excitation = ref.get("metadata", {}).get("excitation", {})
    method = fingerprint({k: info[k] for k in (
        "family", "method", "versions", "window", "rate_hz", "hz_grid", "band_hz", "min_excitation_fs"
    )})
    control = excitation.get("recipe_id") or ref.get("payload_sha256") or ref.get("sha256")
    retained = [row for row in info["observations"] if not row.get("excluded") and row["usable_bins"]]
    members = sorted(row["pair_sha256"] for row in retained)
    evidence = fingerprint(members)
    actual = snapshot(conditions)
    require(isinstance(actual, dict), "Supply take conditions")
    for key, value in info["conditions"].items():
        require(key not in actual or encode(actual[key]) == encode(value),
                f"Declared and measured {key} differ")
        actual[key] = value
    require(actual.get("rate_hz", rate) == rate, "Declared rate differs from measured transfer")
    _metadata({"rate_hz": rate, **actual})
    timing = actual.get("timing", {})
    taps = [m["reference_tap"] for m in (actual, ref.get("metadata", {}), mic.get("metadata", {}))
            if m.get("reference_tap") is not None]
    timing_limits = list(info["timing_limits"])
    if reason := _spectral_limit(actual):
        timing_limits.append(reason)
    if timing.get("tap"):
        taps.append(timing["tap"])
    if actual.get("time_reference") not in (None, info["time_reference"]) or any(t != taps[0] for t in taps):
        timing_limits.append("Conflicting timing reference or tap")
    if timing.get("known_arrival_frame") is not None:
        from .timing import arrivals
        known = integer(timing["known_arrival_frame"], "known arrival frame")
        observed = arrivals(transfer.impulse.samples)[0] if transfer.impulse is not None else []
        if not len(observed) or abs(observed[0] - known) > 1:
            timing_limits.append("Observed arrival disagrees with known anchor")
    if timing_limits:
        timing_ok = False
    valid = ~np.ma.getmaskarray(transfer.gain)
    segments = _joint(transfer.hz, ref, mic, conditions=info["conditions"])
    require(_ranges(valid, transfer.hz, segments) == info["supported_hz"], "Changed transfer support")
    # Narrowing the diagnostic view cannot lower the original numerical floor.
    peak = abs(transfer.gain.data[valid]).max(initial=0.)
    if transfer.window_gains is not None:
        peak = max(peak, transfer.window_gains[1][valid].max(initial=0.))
    floor = phase_floor(peak)
    # A later take declaration can narrow the observed band. Check the
    # original transfer and its numerical floor before applying that limit.
    if "supported_hz" in actual and "supported_hz" not in info["conditions"]:
        segments = _joint(transfer.hz, ref, mic, conditions=actual)
        valid &= segments >= 0
    provenance = dict(method=info["method"], reference=control, input=mic.get("id") or mic.get("sha256"),
                      transfer_id=fingerprint(info), window=info["window"], phase_floor=floor,
                      timing_limits=list(dict.fromkeys(timing_limits)))
    if views is not None:
        require(isinstance(views, Diagnostics) and transfer.impulse is not None, "Supply the matching impulse views")
        measured = transfer.impulse.summary()
        require(all(views.info["source"][key] == measured[key] for key in ("payload_sha256", "metadata")),
                "Diagnostic input differs from measured impulse")
        available = np.zeros(len(valid), dtype=bool)
        for lo, hi in views.views["steady"].support["supported_hz"]:
            available |= (transfer.hz >= lo) & (transfer.hz <= hi)
        valid &= available
        provenance.update(views_id=fingerprint(views.info))
    if absolute_level is not None:
        require(isinstance(absolute_level, dict) and absolute_level.get("schema") == "acoustic-level/1"
                and absolute_level.get("samples_sha256") == (mic.get("payload_sha256") or mic.get("sha256"))
                and absolute_level.get("rate_hz") == rate and absolute_level.get("chain") == actual.get("chain"),
                "Absolute level does not match the measured samples and chain")
        from .calibration import _capture_limits
        # A matching capture declaration cannot erase a contradictory
        # operator history or gain (or vice versa) for the same samples.
        constraints = _capture_limits(actual, absolute_level)
        constraints.extend(_capture_limits(mic.get("metadata", {}), absolute_level))
        provenance.update(level_id=fingerprint(absolute_level),
                          level_limits=list(dict.fromkeys(constraints)))
    strong = valid & (abs(transfer.gain.data) > floor) & (transfer.count == len(retained))
    if len(retained) > 1:
        strong &= transfer.window_gains[0] > floor
    adjacent = strong[:-1] & strong[1:] & (np.diff(segments) == 0)
    rows = []
    n = info["hz_grid"]["dft_frames"]
    if info["phase_available"] and not timing_limits:
        provenance["phase_grid"] = dict(rate_hz=rate, dft_frames=n, time_reference=info["time_reference"],
                                        reference_tap=taps[0] if taps else None)
    indices = np.arange(len(transfer.hz)) + info["hz_grid"]["first_bin"]
    for limits in bands_hz:
        lo, hi = band(limits, rate)
        first, last = _bin_limits(limits, rate, n)
        keep = valid & (indices >= first) & (indices <= last)
        count = int(keep.sum())
        coverage = count / (last - first + 1) if last >= first else 0
        # Counting excited DFT points alone misses declared gaps narrower
        # than a bin, and cannot witness a band edge outside the stimulus.
        left, right = _joint(np.array([lo, hi]), ref, mic, conditions=actual)
        continuous = left >= 0 and left == right and info["band_hz"][0] <= lo <= hi <= info["band_hz"][1]
        if info["family"] == "log_sweep" and excitation:
            start, end = sorted(excitation["recipe"]["frequencies_hz"])
            continuous = continuous and start <= lo <= hi <= end
        magnitudes = abs(transfer.gain.data[keep])
        value = db(float(np.hypot.reduce(magnitudes)) / math.sqrt(count)) if count else None
        coherence = transfer.coherence[keep]
        compatible = (absolute_level is not None and not provenance["level_limits"]
                      and absolute_level.get("band_hz") == limits and
                      absolute_level.get("absolute_status") == "calibrated" and
                      absolute_level.get("spl_db") is not None and absolute_level.get("calibration_id") is not None)
        item = dict(band_hz=limits, coverage=coverage, continuous=bool(continuous),
                    excited=count > 0, level_db=value,
                    coherence=float(coherence.min()) if count and coherence.count() == count else None,
                    phase_ok=bool(info["phase_available"] and count and strong[keep].all()),
                    absolute_ok=compatible, uncertainty_db=0)
        if compatible:
            item["absolute"] = {key: absolute_level[key] for key in
                                ("calibration_id", "weighting", "spl_db", "uncertainty_db")}
        if len(retained) > 1:
            item["window_range_db"] = None
            if (count and info["independent"] and info["comparable_conditions"]
                    and np.all(transfer.count[keep] == len(retained))):
                # The per-bin envelopes bound every observed window's band RMS,
                # even if the noisiest bin changes between windows.
                extrema = [db(float(np.hypot.reduce(v[keep])) / math.sqrt(count))
                           for v in transfer.window_gains]
                if None not in extrema:
                    item["window_range_db"] = extrema
        if ("phase_grid" in provenance and item["phase_ok"] and coverage == 1 and continuous
                and (len(retained) == 1 or item["window_range_db"] is not None)):
            item["phase"] = _phase_evidence(transfer, keep, adjacent, info["hz_grid"]["first_bin"], len(retained) > 1)
        rows.append(item)
    observation = dict(source=source, role=role, evidence_id=evidence, window_ids=members,
                       conditions=actual, method=method,
                       control=control, clipped=any(row["clipped"] for row in info["observations"]),
                       chain_ok=chain_ok, environment_ok=environment_ok,
                       control_ok=False if any(row.get("excluded") == "Repeat conditions changed"
                                               for row in info["observations"]) else control_ok,
                       timing_ok=timing_ok, phase_ok=info["phase_available"], bands=rows, provenance=provenance)
    if "phase_grid" in provenance:
        provenance["phase_evidence_id"] = _phase_identity(observation)
    return observation
