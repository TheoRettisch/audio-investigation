"""Aligned acoustic views, energy-time evidence and conditional feature tracks."""

import csv
from dataclasses import dataclass
from hashlib import file_digest
from itertools import combinations
import math
from pathlib import Path
import tempfile

import numpy as np

from .._record_json import encode
from ..stimuli import _destination, _publish
from ._common import band, db, integer, number, phase_floor, require, snapshot
from .exchange import AcousticData, _distinct_positions, _phase_limit, _segments
from .measurements import _ranges
from .timing import arrivals, source_origin


@dataclass(frozen=True, eq=False)
class View:
    start_frame: int
    frames: np.ndarray
    resolution_hz: np.ndarray
    hz: np.ndarray
    values: np.ndarray
    group_delay_s: np.ma.MaskedArray
    excess_phase_rad: np.ma.MaskedArray
    support: dict


@dataclass(frozen=True, eq=False)
class Diagnostics:
    info: dict
    energy_fs2: np.ndarray
    remaining_fs2: np.ndarray
    views: dict[str, View]
    waterfall: list[View]

    def summary(self):
        return snapshot(self.info)


def _taper(n, shape):
    weights = np.ones(n)
    if shape == "cosine_end":
        ramp = max(1, n // 8)
        weights[-ramp:] = np.sin(np.arange(ramp)[::-1] * (np.pi / (2 * ramp)))**2
    return weights


def _static(signal, start, n, grid, *, phase):
    rate, size, offset = grid["rate"], grid["size"], grid["offset_s"] + start / grid["rate"]
    hz, bins = grid["hz"], grid["bins"]
    weights = _taper(n, grid["shape"])
    resolution = float(rate * np.sum(weights**2) / weights.sum()**2)
    full = np.fft.rfft(signal[start:start+n] * weights, size)
    values = full[bins] * np.exp(-2j * np.pi * hz * offset)
    good = grid["covered"] & (hz >= resolution)
    gd = np.ma.masked_all(len(hz))
    excess = np.ma.masked_all(len(hz))
    if phase:
        # Twice the selected length avoids an ambiguous single-bin phase jump
        # for a pure delay anywhere in the gate. Restore the time origin once.
        amplitude = abs(full)
        floor = phase_floor(amplitude.max())
        strong = (amplitude > floor) & grid["all_covered"]
        adjacent = strong[:-1] & strong[1:] & (np.diff(grid["segments"]) == 0)
        valid = good & (bins > 0) & (bins < len(full)-1)
        k = bins[valid]
        valid[valid] &= adjacent[k-1] & adjacent[k]
        phase_step = np.angle(full[1:] * full[:-1].conj())
        k = bins[valid]
        gd[valid] = offset - (phase_step[k-1] + phase_step[k]) * size / (4 * np.pi * rate)
        if grid["all_covered"].all() and grid["segments"][-1] == grid["segments"][0] and amplitude.max() > floor:
            # Even-length real cepstrum, preserving DC and Nyquist quefrency.
            cepstrum = np.fft.irfft(np.log(np.maximum(amplitude, floor)), size)
            cepstrum[1:size//2] *= 2
            cepstrum[size//2+1:] = 0
            minimum_phase = np.fft.rfft(cepstrum).imag
            valid = good & strong[bins]
            excess[valid] = np.angle(values[valid] * np.exp(-1j * minimum_phase[bins[valid]]))
    return _view(grid, start, np.full(len(hz), n), np.full(len(hz), resolution), values, good, gd, excess)


def _cycle(signal, start, cycles, grid):
    hz, rate = grid["hz"], grid["rate"]
    available = len(signal) - start
    lengths = np.zeros(len(hz), dtype=int)
    resolutions = np.zeros(len(hz))
    values = np.zeros(len(hz), dtype=complex)
    offset = grid["offset_s"] + start / rate
    good = np.zeros(len(hz), dtype=bool)
    for i in np.flatnonzero(grid["covered"] & (hz > 0)):
        length = math.ceil(cycles * rate / hz[i])
        if length > available:
            continue
        taper = _taper(length, grid["shape"])
        resolutions[i] = rate * np.sum(taper**2) / taper.sum()**2
        if resolutions[i] > hz[i]:
            continue
        t = offset + np.arange(length) / rate
        values[i] = np.sum(signal[start:start+length] * taper * np.exp(-2j * np.pi * hz[i] * t))
        lengths[i] = length
        good[i] = True
    # A phase derivative between differently windowed responses has no single
    # fixed-system interpretation. Keep the complex data, withhold derivatives.
    missing = np.ma.masked_all(len(hz))
    return _view(grid, start, lengths, resolutions, values, good, missing, missing)


def _view(grid, start, lengths, resolution, values, ok, gd, excess):
    require(np.isfinite(values[ok]).all(), "Nonfinite spectral view")
    first = start + grid["native_start"]
    if not grid["phase"]:
        values = abs(values)
    support = dict(start_frame=first, phase_available=grid["phase"], supported_hz=_ranges(ok, grid["hz"], grid["segments"][grid["bins"]]),
                   bins=int(ok.sum()), excluded_bins=int((~ok).sum()),
                   group_delay_bins=int(gd.count()), excess_phase_bins=int(excess.count()),
                   resolution_hz=[float(resolution[ok].min()), float(resolution[ok].max())] if ok.any() else None,
                   window_frames=[int(lengths[ok].min()), int(lengths[ok].max())] if ok.any() else None)
    return View(first, lengths[ok], resolution[ok], grid["hz"][ok], values[ok], gd[ok], excess[ok], support)


def _energy_events(samples, first, anchor, direct_frames, separation, floor_fs):
    peaks, threshold = arrivals(samples, floor_fs=floor_fs)
    rows = []
    for i in peaks[:32]:
        rows.append(dict(frame=first + int(i), offset_frames=int(i-peaks[0]),
                         value_fs=float(samples[i]), energy_ratio=float((samples[i]/samples[peaks[0]])**2)))
    reason = None
    if not len(peaks):
        reason = "No credible arrival"
    elif not anchor <= peaks[0] < anchor + direct_frames:
        reason = "First arrival outside requested direct gate"
    else:
        center = int(peaks[0])
        lo = max(0, center - separation + 1)
        hi = min(len(samples), center + separation)
        if np.count_nonzero(abs(samples[lo:hi]) >= threshold) > 1:
            reason = "Unresolved overlap near the first arrival"
        elif len(peaks) > 1 and peaks[1] < anchor + direct_frames:
            reason = "Direct gate also contains a later candidate"
    return dict(peaks=rows, threshold_fs=threshold, omitted=max(0, len(peaks)-len(rows)),
                separation_frames=separation, isolated_candidate=reason is None, reason=reason)


def analyze(impulse: AcousticData, *, direct_frames, gate_frames, anchor_frame=None, cycles=6,
            shape="rectangular", band_hz=None, waterfall_frames=None, hop_frames=None,
            separation_frames=3, floor_fs=1e-8, max_bins=4096):
    """Derive complementary views without moving the stimulus reference."""
    require(isinstance(impulse, AcousticData) and impulse.kind == "impulse", "Supply a measured impulse")
    rate, x = impulse.rate_hz, impulse.samples
    n = integer(len(x), "impulse length", 8, 2**20)
    first = source_origin(impulse)
    anchor = first if anchor_frame is None else integer(anchor_frame, "anchor_frame", first, first+n-4)
    start = anchor - first
    direct = integer(direct_frames, "direct_frames", 4, n-start)
    require(isinstance(gate_frames, (list, tuple)) and 1 <= len(gate_frames) <= 16,
            "Specify one to sixteen comparison gates")
    gates = [integer(v, "gate_frames", 4, n-start) for v in gate_frames]
    require(len(set([direct, *gates])) == len(gates)+1, "Use distinct gate lengths")
    integer(separation_frames, "separation_frames", 2, n)
    number(cycles, "cycle count", 1, 64)
    integer(max_bins, "max_bins", 16, 16384)
    require(shape in ("rectangular", "cosine_end"), "Choose rectangular or cosine_end")
    width = max(4, n//4) if waterfall_frames is None else integer(waterfall_frames, "waterfall_frames", 4, n)
    hop = max(1, width//2) if hop_frames is None else integer(hop_frames, "hop_frames", 1, width)
    starts = range(0, n-width+1, hop)
    require(len(starts) <= 64, "Increase waterfall hop, at most 64 complete slices")
    lo, hi = band([0, rate / 2] if band_hz is None else band_hz, rate)
    hz = np.arange(n+1) * (rate / (2*n))
    hz[-1] = rate / 2
    native = np.flatnonzero((hz >= lo) & (hz <= hi) & (np.arange(n+1) % 2 == 0))
    require(native.size, "No native frequency centers in requested band")
    stride = math.ceil(len(native) / max_bins)
    bins = native[::stride]
    meta = impulse.metadata
    segments = _segments(hz, meta.get("supported_hz"))
    covered = segments >= 0
    phase = _phase_limit(meta) is None
    grid = dict(rate=rate, phase=phase, size=2*n, offset_s=meta.get("time_origin_s") or 0, native_start=first,
                bins=bins, hz=hz[bins], covered=covered[bins], all_covered=covered, shape=shape,
                segments=segments)
    views = {"direct": _static(x, start, direct, grid, phase=phase)}
    for g in gates:
        views[f"gate-{g}"] = _static(x, start, g, grid, phase=phase)
    views["cycles"] = _cycle(x, start, cycles, grid)
    views["steady"] = _static(x, 0, n, grid, phase=phase)
    waterfall = [_static(x, offset, width, grid, phase=False) for offset in starts]
    energy = x**2
    decay = np.cumsum(energy[::-1])[::-1]
    require(np.isfinite(decay).all(), "Nonfinite energy decay")
    events = _energy_events(x, first, start, direct, separation_frames, floor_fs)
    if meta.get("moving"):
        events.update(isolated_candidate=False, reason=_phase_limit(meta))
    details = dict(schema="acoustic-views/1", source=impulse.summary(), rate_hz=rate,
                   time_origin_s=meta.get("time_origin_s"), time_reference=meta.get("time_reference"),
                   position=meta.get("position"), frames=[first, first+n], anchor_frame=anchor,
                   shape=shape, cycles=cycles, band_hz=[lo, hi], native_bin_hz=rate/n,
                   bin_stride=stride, direct_frames=direct, gate_frames=gates, arrivals=events,
                   resolution="equivalent noise bandwidth, one ENBW required",
                   views={key: row.support for key, row in views.items()},
                   waterfall=dict(slice_count=len(starts), first_frame=first, window_frames=width,
                                  hop_frames=hop, support=waterfall[0].support,
                                  unused_tail_frames=n-starts[-1]-width),
                   end_energy_share=float(decay[-max(1, n//20)]/decay[0]) if decay[0] else None,
                   limitations=["No background subtraction or extrapolation of the recorded tail",
                                "Only fixed gates with joint spectral support yield phase derivatives",
                                "Excess phase uses a floored real-cepstral minimum-phase model",
                                "No reflecting surface or physical cause established"])
    return Diagnostics(details, energy, decay, views, waterfall)


def _feature(view, kind, limits, contrast_db):
    """Strongest interior feature against a median within the requested band."""
    lo, hi = limits
    mask = (view.hz >= lo) & (view.hz <= hi)
    hz, values = view.hz[mask], abs(view.values[mask])
    if len(hz) < 3 or hz[-1] - hz[0] < 2 * view.resolution_hz[mask].min():
        return dict(status="unresolved", reason="Insufficient gate resolution")
    if len(view.support["supported_hz"]) > 1 and not any(
        a <= hz[0] and b >= hz[-1] for a, b in view.support["supported_hz"]
    ):
        return dict(status="unresolved", reason="Discontinuous band support")
    i = int(np.argmax(values) if kind == "peak" else np.argmin(values))
    baseline = float(np.median(values))
    value = float(values[i])
    if not baseline:
        return dict(status="unresolved", reason="No positive magnitude reference")
    deviation = db(value / baseline)
    sign = 1 if kind == "peak" else -1
    if i == 0 or i == len(hz)-1 or (deviation is not None and sign * deviation < contrast_db):
        return dict(status="absent", reason="No interior feature reaches the contrast threshold")
    return dict(status="candidate", hz=float(hz[i]), amplitude=value, deviation_db=deviation,
                zero=value == 0, resolution_hz=float(view.resolution_hz[mask][i]))


def _persistence(result, frequency):
    rows = []
    for view in result.waterfall:
        if not len(view.hz) or not any(a <= frequency <= b for a, b in view.support["supported_hz"]):
            continue
        i = int(np.argmin(abs(view.hz - frequency)))
        rows.append(dict(start_frame=view.start_frame, hz=float(view.hz[i]), amplitude=float(abs(view.values[i]))))
    if not rows:
        return dict(slices=[], decaying_candidate=False, reason="Insufficient waterfall support")
    meta = result.info["source"]["metadata"]
    if meta.get("moving"):
        return dict(slices=rows, decaying_candidate=False, reason=_phase_limit(meta))
    peak = max(row["amplitude"] for row in rows)
    keep = [r for r in rows if r["amplitude"] > max(1e-14, peak*1e-6)]
    span = db(keep[-1]["amplitude"] / keep[0]["amplitude"]) if len(keep) > 1 else None
    falling = len(keep) >= 3 and span <= -6 and all(
        a["amplitude"] >= b["amplitude"] for a, b in zip(keep, keep[1:]))
    return dict(slices=rows, change_db=span, decaying_candidate=falling,
                reason="At least three falling slices and 6 dB decline" if falling else "Decay unestablished")


def investigate(results, *, peaks=(), dips=(), min_contrast_db=3, tolerance_hz=0):
    """Track specified bands across windows and distinct fixed positions."""
    require(isinstance(results, (list, tuple)) and results, "Supply at least one set of diagnostics")
    number(min_contrast_db, "feature contrast", 0.01, 1000)
    number(tolerance_hz, "frequency tolerance", 0)
    first = results[0].info
    for result in results[1:]:
        require(all(result.info[key] == first[key] for key in
                    ("anchor_frame", "frames", "rate_hz", "shape", "cycles", "band_hz", "direct_frames",
                     "gate_frames", "bin_stride", "time_reference", "time_origin_s")),
                "Use the same reference, native grid, anchor and gate definitions across positions")
    tracks = []
    regions = [("peak", p) for p in peaks] + [("dip", d) for d in dips]
    if not regions:
        regions = [("peak", first["band_hz"]), ("dip", first["band_hz"])]
    for kind, requested in regions:
        limits = band(requested, first["rate_hz"])
        rows, candidates, resolution = [], [], []
        for result in results:
            record = {key: _feature(view, kind, limits, min_contrast_db) for key, view in result.views.items()}
            base = record["steady"]
            row = dict(position=result.info["position"], source=result.info["source"]["id"], views=record)
            if base["status"] == "candidate":
                frequency = base["hz"]
                if kind == "peak":
                    row["waterfall"] = _persistence(result, frequency)
                placement = result.info["source"]["metadata"]
                if row["position"] and not placement.get("moving"):
                    candidates.append((placement, frequency))
                    resolution.append(base["resolution_hz"])
                usable = [v for k, v in record.items() if k != "steady" and v["status"] != "unresolved"]
                row["window_sensitive"] = any(
                    v["status"] != "candidate" or abs(v["hz"]-frequency) >
                    max(tolerance_hz, v["resolution_hz"], base["resolution_hz"]) for v in usable
                ) if usable else None
            else:
                row["window_sensitive"] = None
            rows.append(row)
        # A renamed repeat or overlapping placement can expose disagreement
        # within a location, but cannot demonstrate movement between points.
        spread = None
        threshold = max([tolerance_hz, *resolution])
        inconsistent = False
        for (a, f), (b, g) in combinations(candidates, 2):
            if _distinct_positions(a, b):
                spread = max(spread or 0, abs(f-g))
            elif abs(f-g) > threshold:
                inconsistent = True
        if spread is None:
            found = any(r["views"]["steady"]["status"] == "candidate" for r in rows)
            status = "insufficient positions" if found else "no supported candidate"
        elif inconsistent:
            status = "inconsistent support"
        elif spread > threshold:
            status = "moving"
        elif len(candidates) < len(rows):
            status = "inconsistent support"
        elif any(r["window_sensitive"] for r in rows):
            status = "window sensitive"
        elif any(r["window_sensitive"] is None for r in rows):
            status = "unresolved across gates"
        else:
            status = "persistent"
        tracks.append(dict(kind=kind, band_hz=limits, pattern=status, observations=rows,
                           spread_hz=spread, tolerance_hz=threshold))
    return dict(schema="acoustic-investigation/1", positions=[r.summary() for r in results],
                min_contrast_db=min_contrast_db, tracks=tracks, physical_cause=None,
                next_check="Repeat unchanged center and a shifted position. Compare a longer gate and each solo")


def _plot(result, path):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    info = result.info
    figure = Figure(figsize=(11, 7), dpi=120, layout="constrained")
    canvas = FigureCanvasAgg(figure)
    ((energy, decay), (response, waterfall)) = figure.subplots(2, 2)
    first, stop = info["frames"]
    frames = np.arange(first, stop)
    anchor = info["anchor_frame"]
    figure.suptitle(f"{info['position'] or 'Position unknown'}   ·   {info['rate_hz']} Hz   ·   "
                    f"Frames [{first}, {stop})   ·   Anchor {anchor}")
    for ax, values, title in ((energy, result.energy_fs2, "Sample energy (FS²)"),
                              (decay, result.remaining_fs2, "Remaining energy (FS² sum)")):
        ax.plot(frames, values, color="#175E81", linewidth=1)
        ax.axvline(anchor, color="#B05527", linestyle="--")
        ax.set(xlabel="Native frame", ylabel=title)
    # Preserve the full decay axis while resolving the direct region separately.
    early = max(first, anchor - info["direct_frames"])
    late = min(stop, anchor + 8 * info["direct_frames"])
    energy.set_xlim(early, late)
    energy.set_xlabel("Native frame near gate anchor")
    for name, view in result.views.items():
        for j, (lo, hi) in enumerate(view.support["supported_hz"]):
            use = (view.hz >= lo) & (view.hz <= hi)
            response.plot(view.hz[use], 20*np.log10(np.maximum(abs(view.values[use]), 1e-6)),
                          label=name if not j else None, linewidth=1)
    response.set(xlabel="Frequency (Hz)", ylabel="Magnitude dB re 1 (floor −120)")
    if response.lines:
        response.legend(fontsize=8)
    slices = result.waterfall
    grid = slices[0]
    hop = info["waterfall"]["hop_frames"]
    for lo, hi in grid.support["supported_hz"]:
        # Draw separately so unsupported holes never receive interpolated power.
        mask = (grid.hz >= lo) & (grid.hz <= hi)
        block = np.stack([abs(v.values[mask]) for v in slices])
        spacing = info["native_bin_hz"] * info["bin_stride"]
        waterfall.imshow(20 * np.log10(np.maximum(block, 1e-6)), cmap="viridis", vmin=-120, vmax=30,
                         interpolation="nearest", aspect="auto", origin="lower",
                         extent=[lo-spacing/2, hi+spacing/2, first-hop/2, slices[-1].start_frame+hop/2])
    if waterfall.images:
        figure.colorbar(waterfall.images[0], ax=waterfall, label="dB re 1")
    else:
        waterfall.text(0.5, 0.5, "No supported slices", transform=waterfall.transAxes, ha="center")
    waterfall.set_yticks([s.start_frame for s in slices[::math.ceil(len(slices)/8)]])
    waterfall.set(xlabel="Frequency (Hz)", ylabel="Slice start frame")
    for ax in figure.axes[:4]:
        ax.grid(alpha=0.15)
    binding = {key: info[key] for key in ("anchor_frame", "frames", "rate_hz", "shape", "time_reference")}
    binding["source_id"] = info["source"]["id"]
    binding["energy_plot_frames"] = [early, late]
    canvas.print_png(path, metadata={"Description": encode(binding).decode()})


def save(results, directory, *, plot=False, **settings):
    """Publish CSV data, diagnostic findings and requested headless figures together."""
    study = investigate(results, **settings)
    dest = _destination(directory)
    with tempfile.TemporaryDirectory(dir=dest.parent, ignore_cleanup_errors=True) as root:
        paths = []
        for i, result in enumerate(results, 1):
            stage = Path(root)
            energy = stage / f"position-{i}-energy.csv"
            with energy.open("x", encoding="utf-8", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(("frame", "energy_fs2", "remaining_fs2"))
                writer.writerows(zip(range(*result.info["frames"]), result.energy_fs2, result.remaining_fs2))
            views = stage / f"position-{i}-spectra.csv"
            with views.open("x", encoding="utf-8", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(("view", "start_frame", "frames", "hz", "resolution_hz",
                                 "real", "imag", "group_delay_s", "excess_phase_rad", "amplitude"))
                for key, view in [*result.views.items(), *(("waterfall", v) for v in result.waterfall)]:
                    if view.support["phase_available"]:
                        real, imag = view.values.real, view.values.imag
                    else:
                        real = imag = np.ma.masked_all(len(view.hz))
                    cols = (view.frames, view.hz, view.resolution_hz, real, imag,
                            view.group_delay_s, view.excess_phase_rad, abs(view.values))
                    for row in zip(*cols):
                        writer.writerow([key, view.start_frame, *("" if np.ma.is_masked(v) else v for v in row)])
            paths.extend([energy, views])
            if plot:
                image = stage / f"position-{i}.png"
                _plot(result, image)
                paths.append(image)
        members = {}
        for path in paths:
            with path.open("rb") as file:
                members[path.name] = dict(sha256=file_digest(file, "sha256").hexdigest(),
                                          size_bytes=path.stat().st_size)
        manifest = Path(root) / "views.json"
        manifest.write_bytes(encode(dict(study, files=members)))
        _publish(dest, [*paths, manifest])
    return dict(directory=str(dest), manifest=str(dest / manifest.name), files=members)
