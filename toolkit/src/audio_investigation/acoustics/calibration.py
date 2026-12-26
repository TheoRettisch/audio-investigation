"""Relative and chain-scoped levels from supplied mono observations."""

import math

import numpy as np

from .._record_json import digest, encode, fields, fingerprint, words
from ._common import (
    band,
    db,
    integer,
    label,
    number,
    require,
    sample_digest,
    snapshot,
    vector,
)
from .exchange import AcousticData, _segments

_CAPTURE_FACTS = ("microphone", "interface", "input", "route", "orientation", "direction",
                  "gain_db", "pad_db", "phantom", "profile_sha256", "profile_column")


def weighting_gain(hz, weighting):
    """Amplitude response at physical frequencies, normalized to unity at 1 kHz."""
    f = vector(hz, "frequencies")
    require((f >= 0).all(), "Negative frequency")
    require(weighting in ("A", "C", "Z"), "Select A, C or Z weighting")
    if weighting == "Z":
        return np.ones_like(f)

    def gain(x):
        # IEC 61672 analog responses. Use first-order factors to avoid f**4.
        g = (x / np.hypot(x, 20.598997) * 12194.217 / np.hypot(x, 12194.217)) ** 2
        if weighting == "A":
            g *= x / np.hypot(x, 107.65265) * x / np.hypot(x, 737.86223)
        return g

    return gain(f) / gain(1000.0)


def _chain(chain):
    fields(chain, "microphone interface input route rate_hz gain_db pad_db phantom direction orientation",
           "profile_sha256 profile_column revision")
    words(chain, "microphone interface input route direction orientation")
    integer(chain["rate_hz"], "rate_hz", 1)
    number(chain["gain_db"], "preamp gain", -1000, 1000)
    number(chain["pad_db"], "positive pad attenuation", 0, 1000)
    require(type(chain["phantom"]) is bool, "Declare phantom state")
    if "profile_column" in chain or "profile_sha256" in chain:
        digest(chain.get("profile_sha256"), "profile_sha256")
        require(chain.get("profile_column") in ("response_db", "correction_db"), "Declare profile sign")
    return chain


def _chain_conflicts(metadata, chain):
    """Reconcile explicit capture facts with the selected acquisition chain."""
    if not isinstance(chain, dict):
        return []
    reasons = []
    for key in _CAPTURE_FACTS:
        value = metadata.get(key)
        if value is not None and (value != chain.get(key) or
                                  isinstance(value, bool) != isinstance(chain.get(key), bool)):
            reasons.append(f"Capture {key} differs from the acquisition chain")
    return reasons


def _correction(profile, chain, metadata, history, hz):
    require(isinstance(profile, AcousticData) and profile.kind == "calibration", "Supply a calibration table")
    _chain(chain)
    conflicts = _chain_conflicts(metadata, chain)
    require(not conflicts, ", ".join(conflicts))
    require(isinstance(history, list), "Confirm processing history before correction")
    for item in history:
        require(isinstance(item, dict) and item.get("op") in ("decode", "crop", "window", "unwrap",
                "select_channels", "gain", "rfft", "smooth", "delay", "transfer"),
                "Already corrected or unknown correction history")
    for key in ("microphone", "direction", "orientation"):
        require(profile.metadata.get(key) == chain[key], f"Profile {key} mismatch")
    identity = profile.summary()["source"].get("sha256")
    require(identity and identity == chain.get("profile_sha256") and profile.columns[1] == chain["profile_column"],
            "Profile digest or sign differs from the declared chain")
    require(len(hz) and hz[0] >= profile.hz[0] and hz[-1] <= profile.hz[-1],
            "Correction would extrapolate beyond profile support. Select a covered band")
    spans = profile.metadata.get("supported_hz")
    if spans is not None:
        # Exact knots need just that sample. Interpolation needs both neighbours
        # inside one supported interval, including at the declared band edges.
        groups = _segments(profile.hz, spans)
        left = np.searchsorted(profile.hz, hz, side="right") - 1
        right = np.searchsorted(profile.hz, hz, side="left")
        require((groups[left] == groups[right]).all(), "Cannot interpolate across a profile support gap")
    sign = 1 if profile.columns[1] == "correction_db" else -1
    delta = sign * np.interp(hz, profile.hz, profile.data[:, 1])
    op = dict(op="microphone_correction", profile_sha256=identity, sign=sign,
              interpolation="linear dB in Hz", chain=chain, profile_id=profile.summary()["id"])
    return delta, op


def correct(response: AcousticData, profile: AcousticData, *, chain) -> AcousticData:
    """Apply one magnitude correction to an explicitly uncorrected response."""
    require(isinstance(response, AcousticData) and response.kind == "response", "Supply a response table")
    chain = _chain(snapshot(chain))
    meta = response.metadata
    require(meta.get("chain") == chain, "Response chain is absent or mismatched")
    require(not response.rate_hz or response.rate_hz == chain["rate_hz"], "Response rate mismatch")
    delta, op = _correction(profile, chain, meta, meta.get("history"), response.hz)
    data = response.data.copy()
    if response.columns[1] in ("amplitude", "real"):
        count = 2 if response.columns[1] == "real" else 1
        with np.errstate(over="ignore", under="ignore"):
            data[:, 1:count+1] *= 10 ** (delta[:, None] / 20)
        require(not np.any((response.data != 0) & (data == 0)), "Correction underflow")
    else:
        data[:, 1] += delta
    meta["history"].append(op)
    return AcousticData("response", response.columns, data, metadata=meta,
                        source=dict(op=op, input=response.summary(), profile=profile.summary()))


def _check_scope(row, request, name, reasons):
    if row.get("chain", request["chain"]) != request["chain"]:
        reasons.append(f"{name} chain changed")
    if row.get("weighting") != request["weighting"] or row.get("band_hz") != request["band_hz"]:
        reasons.append(f"{name} weighting or bandwidth mismatch")
    if row.get("clipped") is not False:
        reasons.append(f"{name} clipping check failed or missing")


def _reference_offset(row, request, name, reasons):
    fields(row, "id dbfs spl_db weighting band_hz clipped", "chain")
    label(row["id"], "reference observation ID")
    _check_scope(row, request, name, reasons)
    level = number(row["dbfs"], "digital reference dBFS", -1000, 1000)
    if level >= 0:
        reasons.append(f"{name} at or above full scale")
    return number(row["spl_db"], "acoustic reference dB", -1000, 1000) - level


def _range(request, offset):
    """Bound a contiguous measured span. Never bridge a missing or failed step."""
    noise = request.get("noise_dbfs", [])
    require(isinstance(noise, list), "Supply noise_dbfs as repeated digital levels")
    for n in noise:
        number(n, "noise dBFS", -1000, 0)
    floor = max(noise) if len(noise) >= 2 else None
    steps = request.get("steps", [])
    require(isinstance(steps, list), "Supply ordered linearity steps")
    reports, passing = [], []
    stopped = False
    last = -math.inf
    for step in steps:
        fields(step, "spl_db readings_dbfs clipped", "chain")
        target = number(step["spl_db"], "reference SPL", -1000, 1000)
        require(target > last, "Level references must increase")
        last = target
        reads = step["readings_dbfs"]
        require(isinstance(reads, list), "Supply repeated reading levels")
        for value in reads:
            number(value, "reading dBFS", -1000, 1000)
        reasons = []
        if step.get("chain", request["chain"]) != request["chain"]:
            reasons.append("chain changed")
        if len(reads) < 2:
            reasons.append("repeat missing")
        if step["clipped"] is not False or any(v >= 0 for v in reads):
            reasons.append("clipping or unverified peak")
        if floor is None or any(v < floor + request["min_clearance_db"] for v in reads):
            reasons.append("noise floor or margin")
        residual = max(abs(v + offset - target) for v in reads) if offset is not None and reads else None
        if residual is None or residual > request["max_residual_db"]:
            reasons.append("unverified or nonlinear level")
        if stopped:
            reasons.append("outside contiguous linear span")
        if not reasons:
            passing.append((target, residual, max(reads) - min(reads)))
        elif passing:
            stopped = True
        reports.append(dict(spl_db=target, max_error_db=residual, reasons=reasons))
    usable = [passing[0][0], passing[-1][0]] if len(passing) >= 2 else None
    return dict(noise_floor_dbfs=floor, noise_statistic="highest of repeated quiet levels",
                usable_range_spl_db=usable, steps=reports,
                measured_error_db=max((p[1] for p in passing), default=None),
                repeat_span_db=max((p[2] for p in passing), default=None))


def calibrate(request: dict):
    """Derive a reproducible calibration or identify the next required observation.

    Inputs are supplied readings and scoped chain declarations. Re-evaluating the
    request after a failed post-check withholds absolute credit for the whole run.
    """
    r = snapshot(request)
    fields(r, "method reference chain weighting band_hz uncertainty_db max_drift_db "
           "max_residual_db min_clearance_db",
           "pre post sensitivity_dbv_pa volts_peak_fs noise_dbfs steps history")
    method = r["method"]
    require(method in ("meter", "calibrator", "sensitivity"), "Unknown calibration method")
    label(r["reference"], "reference identity")
    chain = _chain(r["chain"])
    band(r["band_hz"], chain["rate_hz"])
    require(r["weighting"] in ("A", "C", "Z"), "Select A, C or Z weighting")
    for field in ("uncertainty_db", "max_drift_db", "max_residual_db", "min_clearance_db"):
        number(r[field], field, 0, 1000)
    reasons = []
    history = r.get("history", [])
    require(isinstance(history, list), "Supply a level history list")
    for entry in history:
        fields(entry, "id chain", "level_dbfs")
        label(entry["id"], "history ID")
        if "level_dbfs" in entry:
            number(entry["level_dbfs"], "history dBFS")
        if entry["chain"] != chain:
            reasons.append(f"Revalidate after changed chain at {entry['id']}")
    offsets = {key: _reference_offset(r[key], r, key, reasons)
               for key in ("pre", "post") if r.get(key) is not None}
    if len(offsets) == 2 and r["pre"]["id"] == r["post"]["id"]:
        reasons.append("Pre and post checks need distinct observations")
    if method == "sensitivity":
        sensitivity, volts = r.get("sensitivity_dbv_pa"), r.get("volts_peak_fs")
        if sensitivity is None or volts is None:
            reasons.append("Supply microphone sensitivity and converter peak volts at unity FS")
            offset = None
        else:
            number(sensitivity, "sensitivity dBV/Pa", -1000, 1000)
            number(volts, "volts per FS peak", 1e-100, 1e100)
            offset = 20 * math.log10(volts / 20e-6) - sensitivity - chain["gain_db"] + chain["pad_db"]
    else:
        require("sensitivity_dbv_pa" not in r and "volts_peak_fs" not in r,
                "Use the sensitivity method for equipment data")
        for key in ("pre", "post"):
            if key not in offsets:
                reasons.append(f"Supply a matched {key} reference check")
        offset = offsets.get("pre")
    drift = offsets["post"] - offsets["pre"] if len(offsets) == 2 else None
    errors = [abs(o - offset) for o in offsets.values()] if offset is not None else []
    if drift is not None:
        errors.append(abs(drift))
    if max(errors, default=0) > r["max_drift_db"]:
        reasons.append("Reference drift or discrepancy exceeds the frozen limit")
    scope = _range(r, offset)
    missing = []
    if scope["noise_floor_dbfs"] is None:
        missing.append("Repeat quiet measurements for a noise bound")
    if scope["usable_range_spl_db"] is None:
        missing.append("Verify contiguous linear steps with repeated known levels")
    if r.get("steps") and scope["usable_range_spl_db"] is None:
        reasons.append("No verified span in supplied linearity checks")
    if reasons:
        scope["usable_range_spl_db"] = None
    status = "withheld" if reasons else "estimate" if method == "sensitivity" or missing else "calibrated"
    uncertainty = (r["uncertainty_db"] + max(errors, default=0) + (scope["measured_error_db"] or 0)
                   + (scope["repeat_span_db"] or 0))
    return dict(schema="level-calibration/1", id=fingerprint(r), request=r, status=status,
                offset_db=offset if not reasons else None, observed_offsets_db=offsets, drift_db=drift,
                uncertainty_db=uncertainty, reasons=reasons, limitations=missing,
                next_check=next(iter(reasons + missing), None), **scope)


def _absolute(calibration, chain, weighting, selected_band, peak, dbfs, correction):
    result = dict(absolute_status="withheld", spl_db=None, uncertainty_db=None,
                  calibration_id=None, reasons=[], reference_pa=20e-6)
    if calibration is None:
        result["reasons"] = ["No absolute calibration"]
        return result
    require(isinstance(calibration, dict) and "request" in calibration, "Supply a calibration record")
    verified = calibrate(calibration["request"])
    require(encode(verified) == encode(calibration), "Calibration record changed. Re-evaluate the observations")
    r = verified["request"]
    reasons = verified["reasons"].copy()
    if chain != r["chain"]:
        reasons.append("Acquisition chain changed or unknown. Revalidate")
    if selected_band != r["band_hz"] or weighting != r["weighting"]:
        reasons.append("Bandwidth or weighting differs from calibration")
    if (r["chain"].get("profile_sha256") != (correction or {}).get("profile_sha256")
            or correction and (not chain or correction.get("chain") != chain or
                               correction.get("sign") != (1 if chain.get("profile_column") == "correction_db" else -1))):
        reasons.append("Correction differs from calibration")
    if peak >= 1:
        reasons.append("Full scale reached. Check clipping")
    if dbfs is None:
        reasons.append("No finite digital level")
    else:
        floor = verified["noise_floor_dbfs"]
        if floor is not None and dbfs < floor + r["min_clearance_db"]:
            reasons.append("Insufficient clearance above measured floor")
    if not reasons:
        spl = dbfs + verified["offset_db"]
        limits = verified["usable_range_spl_db"]
        if limits and not limits[0] <= spl <= limits[1]:
            reasons.append("Outside the verified linear range")
        else:
            result.update(absolute_status=verified["status"], spl_db=spl,
                          uncertainty_db=verified["uncertainty_db"])
    return dict(result, calibration_id=verified["id"], reasons=reasons, limitations=verified["limitations"],
                noise_floor_dbfs=verified["noise_floor_dbfs"], usable_range_spl_db=verified["usable_range_spl_db"])


def _capture_limits(metadata, reading):
    """Check capture facts that a bare array and its sample digest cannot carry."""
    reasons = _chain_conflicts(metadata, reading.get("chain"))
    for key, field in (("calibration", "calibration_id"), ("weighting", "weighting")):
        if metadata.get(key) is not None and metadata[key] != reading.get(field):
            reasons.append(f"Capture {key} differs from the level reference")
    history = metadata.get("history")
    if history is not None:
        if any(item.get("op") not in {"decode", "select_channels", "crop", "microphone_correction"}
               for item in history):
            reasons.append("Unverified processing after capture. Revalidate the level")
        elif encode(history) != encode(reading.get("history") or []):
            reasons.append("Level witness omits or changes the capture history")
    return reasons


def level(samples, rate_hz, *, weighting="Z", band_hz=None, chain=None, calibration=None,
          profile=None, history=None):
    """One equivalent RMS level over the supplied mono aperture, with no resampling."""
    rate = integer(rate_hz, "rate_hz", 1)
    selected = band([0, rate / 2] if band_hz is None else band_hz, rate)
    meta = {}
    if isinstance(samples, AcousticData):
        require(samples.kind == "recording" and samples.rate_hz == rate, "Use a recording at its native rate")
        meta = samples.metadata
        endpoints = _segments(selected, meta.get("supported_hz"))
        require(endpoints[0] == endpoints[1] >= 0, "Level band exceeds recording support")
        if "chain" in meta:
            require(chain is None or chain == meta["chain"], "Audio and supplied chain disagree")
            chain = meta["chain"]
        if "history" in meta:
            require(history is None or history == meta["history"], "Audio and supplied history disagree")
            history = meta["history"]
        samples = samples.samples
    data = vector(samples)
    if chain is not None:
        chain = _chain(snapshot(chain))
    n = len(data)
    hz = np.arange(n // 2 + 1) * (rate / n)
    if n % 2 == 0:
        hz[-1] = rate / 2
    mask = (hz >= selected[0]) & (hz <= selected[1])
    require(mask.any(), "Selected band has no DFT bins")
    f = hz[mask]
    gains = weighting_gain(f, weighting)
    op = None
    if history is not None:
        history = snapshot(history)
        require(isinstance(history, list) and all(isinstance(item, dict) for item in history),
                "Supply a processing history list")
        applied = [item for item in history if item.get("op") == "microphone_correction"]
        require(len(applied) <= 1, "Multiple microphone corrections")
        if applied:
            op = applied[0]
    if profile is not None:
        require(chain and chain["rate_hz"] == rate, "Supply the current acquisition chain")
        delta, op = _correction(profile, chain, meta, history, f)
        endpoints = _segments(selected, profile.metadata.get("supported_hz"))
        require(endpoints[0] == endpoints[1] >= 0, "Level band exceeds profile support")
        gains *= 10 ** (delta / 20)
    peak = float(np.max(np.abs(data)))
    # Parseval on a rectangular aperture. Interior positive bins have partners.
    x = np.fft.rfft(data / (peak or 1.0)) / n
    factors = np.full(len(x), math.sqrt(2))
    factors[0] = 1
    if n % 2 == 0:
        factors[-1] = 1
    weighted = np.abs(x[mask]) * factors[mask] * gains
    rms = float(np.hypot.reduce(weighted)) * peak
    require(math.isfinite(rms), "Weighted level exceeds representable range")
    dbfs = db(rms)
    absolute = _absolute(calibration, chain, weighting, selected, peak, dbfs, op)
    reasons = _capture_limits(dict(meta, history=history),
                              dict(absolute, weighting=weighting, history=history, chain=chain))
    if reasons:
        absolute.update(absolute_status="withheld", spl_db=None, uncertainty_db=None)
        absolute["reasons"].extend(reasons)
    if chain and chain["rate_hz"] != rate:
        absolute.update(absolute_status="withheld", spl_db=None, uncertainty_db=None)
        absolute["reasons"].append("Capture rate differs from chain")
    return dict(schema="acoustic-level/1", method="whole aperture rectangular DFT, RMS re 1 FS",
                samples_sha256=sample_digest(data), frames=n, rate_hz=rate, chain=chain,
                weighting=weighting, band_hz=selected, occupied_grid_hz=[float(f[0]), float(f[-1])],
                bin_hz=rate / n, peak_fs=peak, rms_fs=rms, dbfs=dbfs, correction=op, history=history, **absolute)
