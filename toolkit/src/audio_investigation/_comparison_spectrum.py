"""Compare native spectral evidence on the same elapsed support."""

from collections import Counter
from fractions import Fraction
import math

from ._comparison_grid import milliseconds_setting, native_intervals, on_side
from ._formats import AudioError
from ._levels import _missing
from ._spectral import WindowGrid, _band
from ._spectrum import spectrum


def spectrum_settings(a, b, requested, band, duration):
    if not isinstance(requested, bool):
        raise AudioError("invalid_analysis", "spectrum must be a boolean")
    if not requested:
        if band is not None or duration is not None:
            raise AudioError("invalid_analysis", "band_hz and window_ms require spectrum=True")
        return {"spectrum": False}
    rates = {"a": a.metadata.rate_hz, "b": b.metadata.rate_hz}
    return {"spectrum": True, **spectral_settings(rates, band, duration)}


def spectral_settings(rates, band, duration):
    """Choose one physical band and aperture on the two displayed clocks."""
    ms = 100.0 if duration is None else milliseconds_setting(duration, "window_ms")
    seconds = Fraction(str(ms)) / 1000
    lengths = {}
    for side, rate in rates.items():
        frames = math.floor(seconds * rate + Fraction(1, 2))
        if frames < 4:
            raise AudioError("invalid_analysis", f"{side.upper()}: window_ms needs at least four frames")
        lengths[side] = frames
    return {
        "band_hz": _band(band, min(rates.values())),
        "window_ms": ms, "window_frames": lengths,
    }


def _measure(view, side, settings):
    with on_side(side.upper()):
        result = spectrum(
            view, window_frames=settings["window_frames"][side], band_hz=settings["band_hz"],
        ).summary()
    low, high = settings["band_hz"]
    nyquist = view.metadata.rate_hz / 2
    return {
        "frames": [view.start_frame, view.stop_frame],
        "unexamined_bands_hz": [[lo, hi] for lo, hi in ((0, low), (high, nyquist)) if lo < hi],
        **{k: result[k] for k in ("method", "settings", "units", "support", "findings", "limitations")},
    }


def _incompatible(a, b):
    for side in (a, b):
        if side["support"]["status"] != "measured":
            return side["support"]["status"]
    x, y = a["settings"], b["settings"]
    fa, fb = x["rate_hz"], y["rate_hz"]
    if x["window_frames"] * fb != y["window_frames"] * fa:
        return "unequal_apertures"
    # Equal natural FFT spacing implies the same centers in the common
    # band, but only one side may give its last bin Nyquist weighting.
    left, right = a["support"], b["support"]
    if (left["bin_count"] != right["bin_count"] or
            (2 * left["last_bin"] == x["fft_frames"]) != (2 * right["last_bin"] == y["fft_frames"])):
        return "unequal_bin_coverage"
    # Equal spans and apertures fix the final placement. Only intermediate
    # starts depend on how each half-window hop rounded.
    if left["slice_count"] != right["slice_count"] or (
        left["slice_count"] > 2 and x["hop_frames"] * fb != y["hop_frames"] * fa
    ):
        return "unequal_averaging"
    return None


def _lines(left, right, tolerance, reason):
    """Relate only unambiguous peaks among the reported native lines."""
    edges = [(x, y) for x in left for y in right if abs(x - y) <= tolerance]
    counts_a = Counter(x for x, _ in edges)
    counts_b = Counter(y for _, y in edges)
    unique = [(x, y) for x, y in edges if counts_a[x] == counts_b[y] == 1]
    ambiguous = len(unique) < len(edges)
    return {
        "status": "ambiguous" if ambiguous else "matched" if unique else "unresolved",
        "matches": [{
            "a_hz": float(x), "b_hz": float(y), "frequency_difference_hz": float(x - y),
            **(_missing("peak_difference_db", reason) if reason else
               {"peak_difference_db": left[x] - right[y]}),
        } for x, y in unique],
        "unresolved_a_hz": sorted(map(float, left.keys() - {x for x, _ in unique})),
        "unresolved_b_hz": sorted(map(float, right.keys() - {y for _, y in unique})),
    }


def _pair(indices, left, right, tolerance, reason):
    result = {"source_indices": indices}
    levels = {}
    for side, scan, index in zip(("a", "b"), (left, right), indices):
        channel = next(c for c in scan["findings"] if c["source_index"] == index)
        if "status" in channel:
            result[side] = channel
        else:
            grid = scan["settings"]
            levels[side] = {
                WindowGrid.bin_center(line["bin"], grid["rate_hz"], grid["fft_frames"]): line["peak_dbfs"]
                for line in channel["lines"]
            }
            result[side] = {
                "band_power_fs2": channel["band_power_fs2"], "omitted_lines": channel["omitted_lines"],
                "lines": [{k: line[k] for k in ("frequency_hz", "peak_fs", "peak_dbfs")}
                          for line in channel["lines"]],
            }
    a, b = result["a"], result["b"]
    if "status" in a or "status" in b:
        return {**result, **_missing("band_power_difference_db", reason), **_missing("lines", reason)}
    if reason or not (a["band_power_fs2"] and b["band_power_fs2"]):
        result.update(_missing("band_power_difference_db", reason or "zero_power"))
    else:
        result["band_power_difference_db"] = 10 * (
            math.log10(a["band_power_fs2"]) - math.log10(b["band_power_fs2"])
        )
    if any("insufficient_line_context" in scan["support"] for scan in (left, right)):
        result.update(_missing("lines", "insufficient_line_context"))
    elif a["omitted_lines"] or b["omitted_lines"]:
        result["lines"] = {"status": "incomplete", **_missing("matches", "omitted_lines")}
    else:
        result["lines"] = _lines(levels["a"], levels["b"], tolerance, reason)
    return result


def compare_spectra(a, b, views, settings):
    if not settings["spectrum"]:
        return {"status": "not_requested"}
    sources = {"a": a, "b": b}
    full = {side: _measure(view, side, settings) for side, view in sources.items()}
    tolerance = max(
        WindowGrid.first_null(grid["window"], grid["rate_hz"], grid["window_frames"])
        for grid in (full["a"]["settings"], full["b"]["settings"])
    )
    bases = {}
    for name, interval in native_intervals(views):
        basis = bases[name] = interval.summary()
        bounds = interval.shared_frames(a, b)
        if bounds is None:
            reason = "unequal_native_durations" if interval.ratio != 1 else "no_shared_frame_interval"
            basis.update(_missing("pairs", reason))
            continue
        basis["rounded_inward"] = bounds["rounded_inward"]
        scans = {}
        for side, view in sources.items():
            scan = full[side]
            if bounds[side] != scan["frames"]:
                crop = view._source.select(*bounds[side], view.channels)
                scan = _measure(crop, side, settings)
            basis[side] = {"frames": scan["frames"], "support": scan["support"]}
            scans[side] = scan
        reason = _incompatible(scans["a"], scans["b"])
        basis["pairs"] = [
            _pair(p["source_indices"], scans["a"], scans["b"], tolerance, reason)
            for p in settings["pairs"]
        ]
    return {
        "status": "completed", "full": full, "bases": bases, "line_tolerance_hz": float(tolerance),
        "differences": "A minus B on native tracks. Band power is 10 log10(PA/PB) in dB.",
        "limitations": [
            "Frequency matches use the larger main-lobe half-width. Leakage, unresolved "
            "neighbors and omitted lines can hide components or bias their levels.",
            "Only equivalent windows, bin coverage and averaging support level differences. "
            "Unexamined bands and unmatched lines cannot establish absence or a transfer function.",
        ],
    }
