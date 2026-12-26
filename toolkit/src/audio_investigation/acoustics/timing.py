"""Clock fits and conservative driver timing on original, unshifted responses."""

import math

import numpy as np

from .._alignment import MIN_STRENGTH, _MARGIN, _peaks
from .._record_json import fields, words
from ._common import band, integer, label, number, require, sample_digest, snapshot
from .exchange import (
    AcousticData, _phase_limit, _placement_difference, _reference_differences, _reference_issues, _reference_tap,
    _segments,
)


def clock_fit(markers, rate_hz, *, clock, reference_clock, reference_rate_hz=None,
              max_ppm=250, tolerance_frames=0.25):
    """Fit captured frame = offset + slope * reference frame on witnessed markers."""
    rate = integer(rate_hz, "rate_hz", 1)
    reference_rate = rate if reference_rate_hz is None else integer(reference_rate_hz, "reference_rate_hz", 1)
    label(clock, "capture clock")
    label(reference_clock, "reference clock")
    number(max_ppm, "maximum absolute ppm", 0, 100000)
    number(tolerance_frames, "marker tolerance", 0, 1000)
    pairs = snapshot(markers)
    require(isinstance(pairs, list) and len(pairs) >= 2, "Two corresponding markers are required")
    for pair in pairs:
        require(isinstance(pair, list) and len(pair) == 2, "Specify reference and capture marker frames")
        for value in pair:
            number(value, "marker frame", 0, 2**52)
    x, y = np.asarray(pairs, dtype=np.longdouble).T
    require((np.diff(x) > 0).all() and (np.diff(y) > 0).all(), "Markers must increase on both clocks")
    dx, dy = x - x.mean(), y - y.mean()
    slope = (dx @ dy) / (dx @ dx)
    offset = y.mean() - slope * x.mean()
    residual = dy - slope * dx
    ppm = float((slope * reference_rate / rate - 1) * 1e6)
    reasons = []
    if len(x) < 3:
        reasons.append("Two markers estimate rate but cannot check a jump")
    if abs(ppm) > max_ppm + 1e-9:
        reasons.append("Relative rate exceeds bound")
    jumps = np.flatnonzero(np.abs(np.diff(residual)) > 2 * tolerance_frames).tolist()
    if jumps or np.max(abs(residual)) > tolerance_frames:
        reasons.append("Clock discontinuity or nonsteady reference")
    return dict(clock=clock, reference_clock=reference_clock, rate_hz=rate, reference_rate_hz=reference_rate,
                markers=pairs, slope=float(slope), offset_frames=float(offset), rate_difference_ppm=ppm,
                offset_seconds=float(offset / rate), residual_frames=[float(v) for v in residual],
                jump_after_marker=jumps, max_ppm=max_ppm, tolerance_frames=tolerance_frames,
                stable=not reasons, reasons=reasons)


def arrivals(samples, *, floor_fs=1e-8, fraction=0.05):
    """Find signed local maxima above absolute, relative and robust background floors."""
    number(floor_fs, "arrival floor", 1e-100, 1)
    number(fraction, "arrival peak fraction", 0, 1)
    magnitude = abs(samples)
    background = np.median(magnitude)
    threshold = max(floor_fs, fraction * float(magnitude.max()),
                    float(background + 6 * np.median(abs(magnitude - background))))
    # Include frame zero and the last real sample. No artificial pre-roll.
    indices = np.flatnonzero((magnitude >= threshold)
                             & (magnitude > np.r_[-1, magnitude[:-1]])
                             & (magnitude >= np.r_[magnitude[1:], -1]))
    return indices, threshold


def _propagation(meta, timing, assumed):
    known = meta.get("temperature_c")
    temperature = number(assumed if known is None else known, "temperature °C", -50, 60)
    distance = timing.get("distance_m")
    speed = 331.3 + 0.606 * temperature
    seconds = None if distance is None else number(distance, "distance_m", 0, 1e6) / speed
    return dict(distance_m=distance, temperature_c=temperature, assumed=known is None,
                speed_m_s=speed, seconds=seconds, basis="modeled dry air, excluded from measured sum")


def _latency(timing, observed):
    """Optional upstream terms must form a single nonoverlapping chain ending at the tap."""
    terms = timing.get("upstream", [])
    require(isinstance(terms, list), "Supply ordered upstream terms")
    seen = set()
    prior = 0
    end = None
    for term in terms:
        fields(term, "start stop seconds")
        words(term, "start stop")
        if end is not None:
            require(end == term["start"], "Disconnected upstream delay chain")
        seen.add(term["start"])
        end = term["stop"]
        require(end not in seen and end != timing.get("endpoint"), "Repeated or already measured path")
        prior += number(term["seconds"], "upstream delay", 0, 1e6)
    require(end is None or end == timing.get("tap"), "Upstream terms must end at the measured tap")
    missing = timing.get("uncovered", ["Unspecified delays outside the measured endpoints"])
    require(isinstance(missing, list), "Supply uncovered delay terms")
    for entry in missing:
        label(entry, "unknown delay term")
    total = observed + prior if observed is not None and not missing else None
    return dict(start=terms[0]["start"] if terms else timing.get("tap"), stop=timing.get("endpoint"),
                upstream=terms, upstream_s=prior, measured_s=observed, uncovered=missing, total_s=total)


def source_origin(impulse):
    """Follow identity-preserving WAV extractions back to their native crop."""
    source = impulse.summary()["source"]
    first = 0
    while isinstance(source, dict) and isinstance(source.get("selection"), dict):
        first += integer(source["selection"].get("start_frame"), "source start")
        source = source.get("parent")
    return first


def _path(impulse, settings):
    require(isinstance(impulse, AcousticData) and impulse.kind == "impulse", "Supply a measured impulse")
    rate = impulse.rate_hz
    meta = impulse.metadata
    timing = meta.get("timing", {})
    reasons = _reference_issues(timing)
    try:
        _reference_tap(meta)
    except ValueError as exc:
        reasons.append(str(exc))
    kind = timing.get("kind")
    if not meta.get("time_reference") or meta.get("time_origin_s") is None or meta.get("peak_centered"):
        reasons.append("Common timing origin unavailable")
    phase_limit = _phase_limit(meta)
    if phase_limit:
        reasons.append(phase_limit)
    indices, threshold = arrivals(impulse.samples, floor_fs=settings["floor_fs"],
                                  fraction=settings["arrival_fraction"])
    first = int(indices[0]) if len(indices) else None
    start = source_origin(impulse)
    native = start + first if first is not None else None
    known = timing.get("known_arrival_frame")
    if known is not None:
        integer(known, "known arrival frame", start, start + len(impulse.samples) - 1)
        if native is None or abs(native - known) > settings["tolerance_frames"]:
            reasons.append("Observed arrival disagrees with known anchor")
    if first is None:
        reasons.append("No credible direct arrival")
    observed = None
    model = None
    if "markers" in timing:
        model = clock_fit(timing["markers"], rate, clock=timing.get("clock"),
                          reference_clock=timing.get("reference_clock"),
                          reference_rate_hz=timing.get("reference_rate_hz"),
                          max_ppm=settings["max_ppm"], tolerance_frames=settings["marker_tolerance_frames"])
        reasons.extend(model["reasons"])
    elif kind == "markers":
        reasons.append("Missing marker pairs")
    if first is not None and not reasons:
        if model:
            if not model["markers"][0][1] <= native <= model["markers"][-1][1]:
                reasons.append("Arrival lies outside observed clock map")
            else:
                # Markers belong to the original capture. Undo the nominal
                # crop offset before applying the fitted clock to the full span.
                mapped = (native - model["offset_frames"]) / model["slope"]
                observed = meta["time_origin_s"] - start / rate + mapped / model["reference_rate_hz"]
        else:
            observed = meta["time_origin_s"] + first / rate
    original = impulse.summary()
    electrical = timing.get("electrical")
    if electrical is not None:
        fields(electrical, "start stop seconds source")
        words(electrical, "start stop source")
        number(electrical["seconds"], "observed electrical delay", 0, 1e6)
        require(electrical["start"] != electrical["stop"], "Identify distinct electrical endpoints")
    return dict(source=original, samples_sha256=sample_digest(impulse.samples), rate_hz=rate,
                reference=timing, position=meta.get("position"), route=meta.get("route"),
                time_reference=meta.get("time_reference"), time_origin_s=meta.get("time_origin_s"),
                first_frame=first, source_frame=native,
                arrival_candidates=[int(i) for i in indices[:16]], omitted_arrivals=max(0, len(indices)-16),
                threshold_fs=threshold,
                polarity=int(np.sign(impulse.samples[first])) if first is not None and not phase_limit else None,
                elapsed_s=first / rate if first is not None else None, observed_delay_s=observed,
                electrical=electrical,
                electrical_delay_s=electrical["seconds"] if electrical else None,
                propagation=_propagation(meta, timing, settings["assumed_temperature_c"]),
                latency=_latency(timing, observed), clock_map=model, reasons=reasons)


def _group_delay(cross, hz, ok, segments):
    """Median relative phase slope by band, never unwrapping across a support gap."""
    valid = ok & (abs(cross) > abs(cross).max() * 1e-6)
    adjacent = valid[:-1] & valid[1:] & (np.diff(segments) == 0)
    slopes = -np.angle(cross[1:] * cross[:-1].conj()) / (2 * np.pi * np.diff(hz))
    rows = []
    indices = np.flatnonzero(adjacent)
    blocks = np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1)
    for group in (g for block in blocks for g in np.array_split(block, min(3, max(1, len(block)//2)))):
        if len(group) < 2:
            continue
        delays = slopes[group]
        rows.append(dict(band_hz=[float(hz[group[0]]), float(hz[group[-1]+1])],
                         median_s=float(np.median(delays)), range_s=[float(delays.min()), float(delays.max())],
                         interval_count=len(group)))
    return rows


def _correlation(left, right, settings):
    """Signed, band-restricted linear correlation with a bounded search."""
    from scipy.fft import irfft, next_fast_len, rfft

    n = len(left.samples)
    require(n == len(right.samples) and left.rate_hz == right.rate_hz,
            "Compare impulses on a common native rate with matching lengths")
    limit = integer(settings["max_lag_frames"], "max_lag_frames", 1, n // 2)
    rate = left.rate_hz
    lo, hi = band([0, rate / 2] if settings["band_hz"] is None else settings["band_hz"], rate)
    size = next_fast_len(2 * n - 1, real=True)
    hz = np.arange(size // 2 + 1) * (rate / size)
    segments = _segments(hz, left.metadata.get("supported_hz"), right.metadata.get("supported_hz"))
    ok = (hz >= lo) & (hz <= hi) & (segments >= 0)
    phase_limit = _phase_limit(left.metadata) or _phase_limit(right.metadata)
    if phase_limit:
        ok[:] = False
    x, y = [rfft(imp.samples / (np.max(abs(imp.samples)) or 1), size) * ok for imp in (left, right)]
    cross = x.conj() * y
    norms = [float(irfft(abs(v)**2, size)[0]) for v in (x, y)]
    reasons = []
    peaks = []
    omitted = 0
    width = None
    if not all(norms) or ok.sum() < 3:
        reasons.append(phase_limit or "Insufficient joint bandwidth or energy")
    else:
        lags = np.arange(-limit, limit + 1)
        scores = irfft(cross, size)[lags] / math.sqrt(norms[0] * norms[1])
        ordered = _peaks(scores)
        strongest = abs(scores[ordered[0]])
        competing = ordered[abs(scores[ordered]) >= strongest - settings["margin"] - 1e-12]
        near = np.abs(scores) >= strongest - settings["margin"] - 1e-12
        lower = upper = int(ordered[0])
        while lower and near[lower-1]:
            lower -= 1
        while upper + 1 < len(near) and near[upper+1]:
            upper += 1
        width = upper - lower + 1
        if width > 3:
            reasons.append("Correlation peak wider than three frames")
        if strongest < MIN_STRENGTH:
            reasons.append("Weak correlation")
        if len(competing) > 1:
            reasons.append("Competing delays or polarities")
        if abs(lags[ordered[0]]) == limit:
            reasons.append("Peak on lag search boundary")
        keep = min(128, max(8, len(competing)))
        omitted = max(0, len(ordered) - keep)
        for i in ordered[:keep]:
            lag = int(lags[i])
            frac = 0.0
            if 0 < i < len(lags)-1:
                a, b, c = scores[i-1:i+2]
                if a - 2*b + c:
                    frac = float(0.5 * (a-c) / (a - 2*b + c))
            peaks.append(dict(lag_frames=lag, fractional_frames=lag + frac, elapsed_s=(lag + frac) / rate,
                              polarity=int(np.sign(scores[i])), score=float(scores[i]), overlap_frames=n-abs(lag),
                              competitive=bool(abs(scores[i]) >= strongest - settings["margin"] - 1e-12)))
    return dict(method="linear cross-correlation normalized by full band energies, parabolic refinement",
                band_hz=[lo, hi], fft_frames=size, supported_bins=int(ok.sum()), peaks=peaks,
                peak_width_frames=width, omitted_peaks=omitted, relative_group_delay=_group_delay(cross, hz, ok, segments), reasons=reasons)


def _pair(left, right, settings):
    a, b = _path(left, settings), _path(right, settings)
    correlation = _correlation(left, right, settings)
    reasons = a["reasons"] + b["reasons"] + correlation["reasons"]
    refs = a["reference"], b["reference"]
    reasons.extend(_reference_differences(*refs, mapped=bool(a["clock_map"] and b["clock_map"])))
    if not a["time_reference"] or a["time_reference"] != b["time_reference"]:
        reasons.append("Common time reference not established")
    if difference := _placement_difference(left.metadata, right.metadata):
        reasons.append(difference)
    if (a["clock_map"] is None) != (b["clock_map"] is None):
        reasons.append("Unmatched clock maps")
    raw, observed, polarity = None, None, None
    if a["first_frame"] is not None and b["first_frame"] is not None:
        raw = b["first_frame"] - a["first_frame"]
        if a["polarity"] is not None and b["polarity"] is not None:
            polarity = b["polarity"] * a["polarity"]
        if correlation["peaks"]:
            best = correlation["peaks"][0]
            if abs(raw - best["fractional_frames"]) > settings["tolerance_frames"]:
                reasons.append("Correlation disagrees with first arrivals")
            if best["polarity"] != polarity:
                reasons.append("Correlation disagrees with arrival polarity")
    if a["observed_delay_s"] is not None and b["observed_delay_s"] is not None:
        observed = b["observed_delay_s"] - a["observed_delay_s"]
    return dict(left=a, right=b, correlation=correlation, raw_difference_frames=raw,
                difference_s=observed if not reasons else None,
                polarity=polarity, reasons=list(dict.fromkeys(reasons)))


def compare(left, right, *, max_lag_frames, band_hz=None, repeats=(), floor_fs=1e-8,
            arrival_fraction=0.05, margin=_MARGIN, tolerance_frames=1.0,
            assumed_temperature_c=20, max_ppm=250, marker_tolerance_frames=0.25):
    """Compare two impulse arrivals. Return a conditional proposal, never a modified signal."""
    number(margin, "competing peak margin", 0, 1)
    number(tolerance_frames, "arrival tolerance", 0, 1000)
    if band_hz is not None:
        band(band_hz, left.rate_hz)
    settings = dict(max_lag_frames=max_lag_frames, band_hz=list(band_hz) if band_hz is not None else None,
                    margin=margin, tolerance_frames=tolerance_frames, floor_fs=floor_fs,
                    arrival_fraction=arrival_fraction, assumed_temperature_c=assumed_temperature_c,
                    max_ppm=max_ppm, marker_tolerance_frames=marker_tolerance_frames,
                    minimum_strength=MIN_STRENGTH)
    pairs = [_pair(left, right, settings)]
    for x, y in repeats:
        require(x.rate_hz == left.rate_hz, "Repeat rate changed")
        pairs.append(_pair(x, y, settings))
    initial = pairs[0]
    differences, polarities, seen, reasons = [], set(), {}, []
    placements = []
    for pair in pairs:
        signature = tuple(pair[k]["samples_sha256"] for k in ("left", "right"))
        # A re-described observation cannot supply independent credit. Compare
        # its timing interpretation before dropping it from spread estimation.
        binding = [(pair[k]["time_origin_s"], pair[k]["clock_map"], pair[k]["reference"])
                   for k in ("left", "right")]
        pair["duplicate"] = signature in seen
        if seen.setdefault(signature, binding) != binding:
            reasons.append("Duplicate sample pair has conflicting timing evidence")
        compatible = True
        for key in ("left", "right"):
            a, b = pair[key], initial[key]
            if any(a[f] != b[f] for f in ("route", "time_reference", "position")):
                reasons.append("Repeat position, path or reference changed")
                compatible = False
            meta = a["source"]["metadata"]
            for prior in placements:
                if difference := _placement_difference(prior, meta):
                    reasons.append(f"Repeat placement changed. {difference}")
                    compatible = False
                    break
            for field in ("tap", "geometry", "kind", "endpoint", "upstream"):
                if a["reference"].get(field) != b["reference"].get(field):
                    reasons.append(f"Repeat {field} changed")
                    compatible = False
        placements.extend(pair[key]["source"]["metadata"] for key in ("left", "right"))
        reasons.extend(pair["reasons"])
        if compatible and not pair["duplicate"] and pair["difference_s"] is not None:
            differences.append(pair["difference_s"])
            polarities.add(pair["polarity"])
    spread = max(differences) - min(differences) if len(differences) >= 2 else None
    if spread is not None and spread * left.rate_hz > tolerance_frames:
        reasons.append("Repeat delay spread exceeds tolerance")
    if len(polarities) > 1:
        reasons.append("Repeat polarity differs")
    proposal = None
    delay = None
    if differences and not reasons:
        delay = float(np.median(differences))
        proposal = dict(delay_path="left" if delay > 0 else "right" if delay < 0 else None,
                        delay_s=abs(delay), relative_polarity=initial["polarity"],
                        basis="arrival confirmed by band correlation", applied=False)
    return dict(schema="acoustic-timing/1", sign="positive means right later", settings=settings,
                comparisons=pairs, rate_hz=left.rate_hz, repeat_spread_s=spread,
                distinct_supported_pairs=len(differences), relative_driver_delay_s=delay,
                uncertainty_s=max(1 / left.rate_hz, spread or 0) if differences else None,
                resolution_s=1 / left.rate_hz, applied_shift_frames=0, proposal=proposal,
                reasons=list(dict.fromkeys(reasons)),
                next_check="Repeat with a stable common broadband reference" if reasons else None)
