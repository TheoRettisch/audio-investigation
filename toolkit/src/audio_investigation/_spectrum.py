"""Source-bound spectral evidence, accumulated one complete slice at a time."""

import math

import numpy as np

from ._details import LocalOutput
from ._formats import AudioError
from ._levels import _level, _missing
from ._lines import LINE_LIMIT, LineSearch, prominence
from ._results import investigation_result, memory_guard
from ._spectral import SpectralGrid


def _power(name, units, value):
    db = f"{name}_db"
    level = {db: 10 * math.log10(value)} if value else _missing(db, "zero_power")
    return {f"{name}_{units}": value, **level}


def _bin(grid, index, peak, density):
    return {
        "bin": index, "frequency_hz": grid.hz(index),
        **_level("peak", peak[index]),
        **_power("density", "fs2_hz", density[index]),
    }


def _excluded_ranges(grid, mask):
    # Transitions into and out of exclusions give absolute half-open FFT bin ranges.
    excluded = ~mask[grid.first:grid.stop]
    edges = np.flatnonzero(np.diff(excluded, prepend=False, append=False))
    return (edges + grid.first).reshape(-1, 2).tolist()


def _accumulate(grid, search, details):
    band = slice(grid.first, grid.stop)
    if details is not None:
        details.record({
            "kind": "frequency_grid", "first_bin": grid.first,
            "frequency_hz": [grid.hz(k) for k in range(grid.first, grid.stop)],
        })
    mean = np.zeros((len(grid.selection.channels), grid.fft // 2 + 1))
    counts = np.zeros(mean.shape, dtype=np.int64)
    for count, (start, peaks, density) in enumerate(grid.spectra(), 1):
        mean += (density - mean) / count
        for channel, tally, peak, row in zip(grid.selection.channels, counts, peaks, density):
            prominent = search.prominent(row)
            for index in prominent:
                tally[index] += 1
            if details is not None:
                details.record({
                    "kind": "slice", "index": count - 1, "source_index": channel,
                    "start_frame": start, "stop_frame": start + grid.length,
                    "center_frame": start + grid.length / 2,
                    "peak_fs": peak[band].tolist(), "density_fs2_hz": row[band].tolist(),
                    "line_bins": [k for k in prominent if grid.first <= k < grid.stop],
                })
    if count != grid.count:
        raise ArithmeticError("incomplete spectrum")
    return mean, counts


def _channel(search, channel, peak, density, tally, details):
    grid = search.grid
    band = slice(grid.first, grid.stop)
    index = grid.first + int(np.argmax(density[band]))
    # With sub-Hz bins the density sum can overflow even when its integral fits.
    shift = math.frexp(density[index])[1]
    scaled = math.fsum(np.ldexp(density[band], -shift))
    power = math.ldexp(scaled * float(grid.spacing), shift)
    if density[index] and not power:
        raise ArithmeticError("band power underflow")
    item = {"source_index": channel, **_power("band_power", "fs2", power)}
    if power:
        item["strongest_bin"] = _bin(grid, index, peak, density)
    else:
        item.update(_missing("strongest_bin", "zero_power"))
    peaks = search.prominent(density)
    mask = search.background_mask(peaks)
    item["background"] = search.background(density, mask)
    indices = [k for k in peaks if grid.first <= k < grid.stop]
    if details is not None:
        details.record({
            "kind": "aggregate", "source_index": channel,
            "peak_fs": peak[band].tolist(), "density_fs2_hz": density[band].tolist(),
            "prominent_slices": tally[band].tolist(), "line_bins": indices,
            "background_excluded_bin_ranges": _excluded_ranges(grid, mask),
        })
    item["alias"] = search.alias(indices)
    for match in item["alias"].get("matches", []):
        k = match["bin"]
        match.update(_bin(grid, k, peak, density), prominent_slices=int(tally[k]))
    item["line_count"] = len(indices)
    item["omitted_lines"] = max(0, len(indices) - LINE_LIMIT)
    item["lines"] = []
    for k in indices[:LINE_LIMIT]:
        harmonic = search.harmonic(k, indices)
        item["lines"].append({
            **_bin(grid, k, peak, density),
            **prominence(density[k], peaks[k], tally[k], grid.count),
            "harmonic": harmonic,
            "interference_candidate": (
                k > 0 and grid.count >= 2 and int(tally[k]) / grid.count >= 0.8
                and harmonic["status"] in ("unmatched", "not_requested")
            ),
        })
    return item


def _measure(grid, search, details):
    if grid.reason:
        return [
            {"source_index": channel, "status": grid.reason, "alias": search.alias([])}
            for channel in grid.selection.channels
        ]
    mean, counts = _accumulate(grid, search, details)
    # peak^2 = density * ENBW * g at every bin. This gives the RMS across
    # slices without separately squaring (potentially very large) peaks.
    peak_scale = np.sqrt(grid.enbw * grid.factors())
    return [
        _channel(search, channel, np.sqrt(density) * peak_scale, density, tally, details)
        for channel, density, tally in zip(grid.selection.channels, mean, counts)
    ]


@memory_guard("spectral analysis")
def spectrum(
    selection, *, window="hann", window_frames=None, hop_frames=None, fft_frames=None,
    band_hz=None, fundamental_hz=None, test_alias_hz=None, details=None,
):
    """Measure one-sided spectra in selection order.

    Pass an open local_output as details to stream slices and aggregate bins.
    Enter that context before opening the recording.
    """
    if details is not None and not isinstance(details, LocalOutput):
        raise AudioError("invalid_analysis", "Supply an open local_output for spectrum details")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            grid = SpectralGrid(
                selection, window=window, window_frames=window_frames, hop_frames=hop_frames,
                fft_frames=fft_frames, band_hz=band_hz,
            )
            search = LineSearch(grid, fundamental_hz, test_alias_hz)
            findings = _measure(grid, search, details)
    except ArithmeticError as exc:
        raise AudioError("analysis_failed", f"Cannot represent spectral measurements: {exc}") from exc
    return investigation_result(
        selection, method="spectrum", revision=3,
        settings={
            **grid.settings(),
            **search.settings(),
            "averaging": "Equal slice weights, mean linear density and RMS of line peaks",
        },
        units={
            "peak_fs": "FS peak of an isolated coherent sinusoid",
            "peak_dbfs": "20 log10(peak / 1 FS)",
            "density_fs2_hz": "one-sided power density in FS²/Hz",
            "density_db": "10 log10(density / 1 FS²/Hz)",
            "band_power_fs2": "sum of band densities times bin spacing in Hz",
            "band_power_db": "10 log10(band power / 1 FS²)",
        },
        support=search.support(), findings=findings, output=details,
        limitations=grid.limitations() + [
            "Programme content and leakage affect background density. It is not a calibrated "
            "device noise floor. Weak tones and moving lines can miss the prominence criteria.",
            "Persistent lines can be intentional. Matches alone cannot establish interference, "
            "distortion or aliasing. An in-band tone and multiple folds can fit the same samples.",
        ],
    )
