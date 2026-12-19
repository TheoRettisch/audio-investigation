"""Select one unscaled paired FFT bin and recheck its support without measuring samples."""

from collections import Counter
from fractions import Fraction
import json
import math

from ._coherence import _PREVIEW, _WEIGHTS, _Windows, phase_basis, phase_criteria, phase_metadata
from ._comparison_spectrum import spectral_settings
from ._findings import number, one
from ._record_json import bound, digest, encode, fields

METRICS = {"phase": ("phase_degrees", "degrees"), "coherence": ("coherence", "unitless")}


def _encoded(value):
    """Compare generated metadata after converting native tuples to JSON arrays."""
    return encode(json.loads(json.dumps(value, allow_nan=False)))


def check_grid(select, settings, rates):
    rate = min(rates.values())
    grid = spectral_settings(rates, settings["band_hz"], settings["window_ms"])
    n = min(grid["window_frames"].values())
    k = select["bin"]
    bound(type(k) is int and type(select["rate_hz"]) is int and type(select["fft_frames"]) is int
          and select["rate_hz"] == rate and select["fft_frames"] == n
          and all(encode(settings[key]) == _encoded(v) for key, v in grid.items()),
          "Wrong phase/coherence grid")
    hz = Fraction(k * rate, n)
    low, high = (Fraction(str(x)) for x in settings["band_hz"])
    bound(low <= hz <= high, "Bin outside requested band")
    if "frequency_hz" in select:
        bound(number(select["frequency_hz"]) == float(hz), "Different bin frequency")


def bin_range(settings, support):
    rate, n = support["rate_hz"], support["fft_frames"]
    low, high = (Fraction(str(x)) * n / rate for x in settings["band_hz"])
    bins = range(math.ceil(low), math.floor(high) + 1)
    bound(type(support["bin_count"]) is int and support["bin_count"] == len(bins),
          "Wrong phase bin count")
    return bins


def check_preview(pair, bins):
    fields(pair, "source_indices bins status status_counts omitted_bins")
    preview = pair["bins"]
    counts = pair["status_counts"]
    bound(pair["status"] == "completed" and isinstance(preview, list)
          and len(preview) == min(len(bins), _PREVIEW)
          and type(pair["omitted_bins"]) is int and pair["omitted_bins"] == len(bins) - len(preview)
          and counts.keys() <= {"measured", "coherence_only", "unavailable"}
          and all(type(n) is int and n > 0 for n in counts.values()) and sum(counts.values()) == len(bins)
          and Counter(r["status"] for r in preview) <= Counter(counts)
          and encode([r["bin"] for r in preview]) == encode(list(bins[:len(preview)])),
          "Inconsistent phase preview")


def check_bin(row, support, k):
    fields(row, "bin frequency_hz frequency_hz_ratio degrees_per_frame_error jointly_excited "
           "excluded_windows distinct_up_to_minimum coherence phase_degrees maximum_departure "
           "joint_shares dominant status reasons", "diagnostic_coherence")
    n = support["fft_frames"]
    hz = Fraction(k * support["rate_hz"], n)
    bound(type(row["bin"]) is int and row["bin"] == k and number(row["frequency_hz"]) == float(hz)
          and encode(row["frequency_hz_ratio"]) == encode(list(hz.as_integer_ratio()))
          and number(row["degrees_per_frame_error"]) == 360 * k / n, "Inconsistent phase bin or grid")
    joint, distinct = row["jointly_excited"], row["distinct_up_to_minimum"]
    count = support["window_count"]
    screens = phase_criteria()
    bound(type(joint) is int and type(distinct) is int and type(row["excluded_windows"]) is int
          and 0 <= distinct <= min(joint, screens["minimum_distinct"]) and 0 <= joint <= count
          and bool(joint) == bool(distinct) and row["excluded_windows"] == count - joint,
          "Inconsistent excited window counts")
    shares, dominant, reasons = row["joint_shares"], row["dominant"], row["reasons"]
    bound(shares.keys() == set(_WEIGHTS) and dominant.keys() <= shares.keys()
          and isinstance(reasons, list) and all(isinstance(s, str) and s for s in reasons),
          "Invalid contribution evidence")
    failures = set()
    if k == 0 or 2 * k == n:
        failures.add("dc_or_nyquist")
    elif float(hz) > support["usable_passband_max_hz"]:
        failures.add("outside_passband")
    if not joint:
        failures.add("no_joint_excitation")
    if distinct < screens["minimum_distinct"]:
        failures.add("insufficient_distinct_windows")
    for key, share in shares.items():
        if share is None:
            failures.add("zero_" + key)
        else:
            bound(0 <= number(share) <= 1, "Invalid joint contribution")
            # At a rounded boundary preserve the estimator's higher precision decision.
            threshold = screens["minimum_joint_share"]
            if share < threshold or share == threshold and "insufficient_joint_" + key in reasons:
                failures.add("insufficient_joint_" + key)
        if key in dominant:
            item = dominant[key]
            digest(item["fingerprint"], "dominant window fingerprint")
            bound(screens["maximum_fingerprint_share"] <= number(item["share"]) <= 1,
                  "Invalid dominant contribution")
            failures.add("dominant_" + key)
    coherence, phase, peak = row["coherence"], row["phase_degrees"], row["maximum_departure"]
    if failures:
        bound(row["status"] == "unavailable" and set(reasons) == failures
              and coherence is phase is peak is None, "Unsupported phase or coherence")
        if "diagnostic_coherence" in row:
            bound(0 <= number(row["diagnostic_coherence"]) <= 1, "Invalid diagnostic coherence")
        return
    gate = screens["minimum_coherence_for_phase"]
    bound(0 <= number(coherence) <= 1 and "diagnostic_coherence" not in row, "Invalid coherence")
    if phase is None:
        bound(coherence <= gate and row["status"] == "coherence_only" and reasons == ["low_coherence"]
              and peak is None, "Inconsistent withheld phase")
    else:
        bound(coherence >= gate and row["status"] == "measured" and not reasons
              and -180 < number(phase) <= 180 and 0 <= number(peak["degrees"]) <= 180
              and peak["examined_windows"] == joint and peak["excluded_windows"] == count - joint
              and peak["unexamined_tail_frames"] == support["unexamined_tail_frames"],
              "Inconsistent phase support or departure")


def select_phase(result, select, context, details=None):
    phase = result["phase_coherence"]
    name = select["basis"]
    view = context["views"][name]
    saved = context["phase_coherence"] = {k: v for k, v in phase.items() if k != "bases"}
    if phase["status"] == "unavailable":
        return {"gap": phase["reason"]}
    bound(encode(saved) == encode(phase_metadata()), "Inconsistent phase method or limitations")
    if view is None:
        bound(name not in phase["bases"], "Unexpected phase basis")
        return {"gap": context["views"][name + "_reason"]}
    basis = phase["bases"][name]
    saved["basis"] = {k: v for k, v in basis.items() if k != "pairs"}
    if view["pairs"] is None:
        return {"gap": basis["reason"]}
    pair = one(basis["pairs"], "source_indices", select["pair"])
    saved["pair"] = {k: v for k, v in pair.items() if k != "bins"}
    if pair["status"] == "unavailable":
        fields(pair, "source_indices bins status reason omitted_bins")
        bound(not pair["bins"] and pair["omitted_bins"] == 0, "Inconsistent unavailable bins")
        return {"gap": pair["reason"]}
    bins = bin_range(result["settings"], basis["support"])
    check_preview(pair, bins)
    if details is None:
        bound(select["bin"] < bins.start + len(pair["bins"]),
              "Bin omitted from preview. Supply matching result detail or declare a gap")
        saved["bin"] = one(pair["bins"], "bin", select["bin"])
    else:
        key = name, tuple(select["pair"]), select["bin"]
        bound(key in details, "Missing requested bin in detail")
        saved["bin"], saved["detail_sha256"] = details[key]
    return phase_value(saved, select)


def phase_value(saved, select):
    row = saved["bin"]
    check_bin(row, saved["basis"]["support"], select["bin"])
    if "detail_sha256" in saved:
        digest(saved["detail_sha256"], "comparison detail digest")
    key, unit = METRICS[select["metric"]]
    if row[key] is None:
        return {"gap": ", ".join(row["reasons"])}
    return {"value": row[key], "unit": unit}


def verify_phase(finding, select, grids, reason):
    """Rebuild the window and both native maps on the verified comparison grid."""
    name = select["basis"]
    phase = finding["phase_coherence"]
    view = finding["views"][name]
    if reason:
        bound(finding.get("gap") == reason and "bin" not in phase, "Inconsistent phase gap")
        if grids is None:
            bound(phase == {"status": "unavailable", "reason": reason}, "Wrong phase grid refusal")
        elif view is not None:
            bound(phase["basis"] == {"status": "unavailable", "reason": reason}, "Wrong phase refusal")
        return
    windows = _Windows(grids, finding["support"], finding["settings"])
    expected = phase_basis(windows, name, view, finding["timing"])
    pair = phase["pair"]
    bound(encode(phase["basis"]) == _encoded(expected)
          and encode(pair["source_indices"]) == encode(select["pair"]), "Different phase basis or support")
    if not windows.count:
        bound(pair["status"] == "unavailable" and pair["reason"] == finding.get("gap") == "insufficient_frames"
              and "bin" not in phase, "Inconsistent phase window gap")
        return
    row = phase["bin"]
    bound(pair["status"] == "completed" and pair["status_counts"][row["status"]] > 0,
          "Missing bin status")
    intervals = [v["first_window"] for v in row["dominant"].values()]
    if row["maximum_departure"]:
        intervals.append(row["maximum_departure"]["window"])
    for interval in intervals:
        i = interval["index"]
        bound(type(i) is int and 0 <= i < windows.count
              and encode(interval) == _encoded(windows.interval(i)),
              "Inconsistent phase window maps")
