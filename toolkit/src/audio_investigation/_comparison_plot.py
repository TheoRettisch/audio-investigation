"""Two bounded panels with one elapsed axis and separate source maps."""

from fractions import Fraction
import math

import numpy as np

from . import _plot as plot
from ._comparison_export import checked_view
from ._comparison_grid import Grid, on_side, paired_interval
from ._comparison_spectrum import spectral_settings
from ._correction import TimingMap, corrected_grid
from ._details import LocalOutput
from ._formats import AudioError
from ._results import Investigation, memory_guard, strict_json
from ._spectral import WindowGrid


class _Track:
    """One displayed solo. Window and column offsets count from its first displayed row."""

    def __init__(self, selection, channel, side, export, interval):
        self.channels = (channel,)
        solo = selection._source.select(selection.start_frame, selection.stop_frame, self.channels)
        support = export["support"]
        rate = support.get("grid_rate_hz", solo.metadata.rate_hz)
        ops = export["basis_operations"]
        filtered = any(op["op"] == "resample" for op in ops)
        self.filtered = filtered
        self.grid = Grid(solo, rate, filtered=filtered)
        self.rate = rate
        self.gain = 1.0
        self.zero = Fraction(0)
        if side == "b":
            self.zero = -interval.delay
            self.gain = next((op["factor"] for op in ops if op["op"] == "scale_b"), 1.0)
        self.end = self.zero + Fraction(solo.frame_count, solo.metadata.rate_hz)
        self.file_start = self.zero
        self.corrected = interval.corrected
        if self.corrected:
            self.grid = corrected_grid(self.grid, side, TimingMap.from_summary(support["model"]))
            ratio = self.grid.clock.ratio
            self.file_start /= ratio
            self.end /= ratio
            self.zero = Fraction(0)
        if export["basis"] == "original":
            self.start_frame, self.stop_frame = self.grid.valid
        else:
            self.start_frame, self.stop_frame = support[side]["paired_grid_frames"]
        self.frame_count = self.stop_frame - self.start_frame
        self.peak = 0.0
        self.peak_row = None

    def _blocks(self):
        for start in range(self.start_frame, self.stop_frame, self.grid.block_size):
            stop = min(start + self.grid.block_size, self.stop_frame)
            samples = self.grid.read(start, stop)
            if self.gain != 1:
                samples *= self.gain
            i = int(np.abs(samples).argmax())
            if abs(samples[i, 0]) > abs(self.peak):
                self.peak, self.peak_row = float(samples[i, 0]), start + i
            yield None, samples

    def elapsed(self, row):
        return float(self.zero + Fraction(row, self.rate))

    def axis(self, offsets):
        return self.elapsed(self.start_frame) + np.asarray(offsets) / self.rate

    def pixels(self, span):
        return max(1, math.floor(plot._COLUMNS * self.frame_count / (self.rate * span)))

    def summary(self):
        return {
            "source_index": self.channels[0], "source_rate_hz": self.grid.selection.metadata.rate_hz,
            "grid_origin_frame": self.grid.origin, "grid_rate_hz": self.rate,
            "source_frames_per_grid_frame": self.grid.step.as_integer_ratio(),
            "elapsed_origin_seconds_ratio": self.zero.as_integer_ratio(),
            "displayed_grid_frames": [self.start_frame, self.stop_frame],
            "displayed_source": self.grid.interval(self.start_frame, self.stop_frame),
            "gain_linear": self.gain,
            **({
                "source_frame_at_zero_ratio": self.grid.position(0).as_integer_ratio(),
                "file_start_elapsed_seconds_ratio": self.file_start.as_integer_ratio(),
                "file_stop_elapsed_seconds_ratio": self.end.as_integer_ratio(),
                "base_trim_grid_frames": self.grid.base.trim,
                "base_step_ratio": self.grid.base.step.as_integer_ratio(),
            } if self.corrected else {}),
        }


def _shade(axis, track, interval, bounds, *, density):
    # Spectrograms hide the axes frame, including its background.
    for first, stop in ((bounds[0], track.file_start), (track.end, bounds[1])):
        if first < stop:
            axis.axvspan(float(first), float(stop), color="#e0e6ea", lw=0, zorder=-2)
    lo, hi = map(track.elapsed, track.grid.valid)
    for first, stop in ((lo, float(interval.start)), (float(interval.stop), hi)):
        if first < stop:
            axis.axvspan(first, stop, color="#fae3c3", lw=0, zorder=-1)
            if density:
                # Mark unmatched native data without tinting its density scale.
                axis.axvspan(first, stop, ymin=1, ymax=1.015, color="#e79a28", lw=0, clip_on=False)
            axis.axvline(stop if first == lo else first, color="#b46c0b", lw=1, ls="--")
    for first, stop in ((float(track.file_start), lo), (hi, float(track.end))):
        if first < stop:
            axis.axvspan(first, stop, color="#aa97cf", lw=1, zorder=2)


def _canvas(export, tracks, interval, bounds, caption):
    labels = []
    for side, track in tracks.items():
        grid = track.grid
        info = grid.selection.metadata
        rate = f"{info.rate_hz} Hz"
        if track.filtered:
            rate += f" → {grid.rate} Hz filtered"
        labels.append(
            f"{side.upper()}   /   Channel {track.channels[0]}   /   "
            f"Origin {grid.origin} ({grid.origin / info.rate_hz:.6f} s)   /   "
            f"{rate}   /   Gain ×{track.gain:.6g}"
        )
    basis = export["basis"].replace("_", " ")
    timing = export["timing"].replace("_", " ")
    description = f"{basis}    /    {timing}    /    B delay {float(interval.delay) * 1000:+.6g} ms"
    if interval.corrected:
        support = export["support"]
        model = support["model"]
        start, stop = support["a"]["paired_grid_frames"]
        description = (
            f"{basis}   /   {timing}   /   B {model['offset_frames']:+.5g} frames"
            f"   /   {model['drift_ppm']:+.6g} ppm   /   A rows [{start}, {stop})"
            f"   /   Passband to {support['usable_passband_max_hz']:.6g} Hz"
        )
    canvas, panels = plot._panel_canvas(export["settings"]["kind"], caption, description, labels)
    for axis, track in zip(panels, tracks.values()):
        axis.set_xlim(*map(float, bounds))
        axis.tick_params(labelbottom=axis is panels[-1])
        _shade(axis, track, interval, bounds, density=export["settings"]["kind"] == "spectrogram")
    panels[-1].set_xlabel(
        "Elapsed time from A start (s)      ·      Amber = unmatched     /     "
        "Grey = unavailable     /     Purple = filter exclusion"
    )
    return canvas, panels


def _mapped(tracks, start, stop):
    return {side: track.grid.interval(start, stop) for side, track in tracks.items()}


def _waveform(export, tracks, interval, bounds):
    values = []
    for side, track in tracks.items():
        with on_side(side.upper()):
            edges = plot._edges(track.frame_count, track.pixels(bounds[1] - bounds[0]))
            low, high = plot._extrema(track, edges)
        samples = len(edges) - 1 == track.frame_count
        values.append((track.axis(edges), low[0], high[0], samples))
        panel = export["panels"][side]
        panel.update(
            columns=len(edges) - 1, frames_per_column=plot._widths(edges),
            reduction="samples" if samples else "signed_min_max",
            min_fs=float(low.min()), max_fs=float(high.max()),
        )
        row = track.peak_row
        if row is None:
            panel.update(peak=None, peak_reason="zero_amplitude")
        else:
            panel["peak"] = {
                "signed_fs": track.peak, "grid_frame": row, "elapsed_seconds": track.elapsed(row),
                "column": int(edges.searchsorted(row - track.start_frame, side="right")) - 1,
                **track.grid.interval(row, row + 1),
            }
        if interval.corrected and row is not None:
            panel["peak"]["paired_sources"] = _mapped(tracks, row, row + 1)
    limit = (max(abs(track.peak) for track in tracks.values()) or 1.0) * 1.08
    if not math.isfinite(2 * limit):
        raise ArithmeticError("waveform amplitude span exceeds binary64 range")
    export["settings"].update(
        limits_fs=[-limit, limit],
        column_edge_grid_frame="first + floor(i * (stop - first) / columns) on displayed_grid_frames",
    )
    export["limitations"].append("A reduced column alone cannot locate a precise onset.")
    caption = "Signed extrema per column or individual samples   /   Dot marks the first absolute peak"
    canvas, panels = _canvas(export, tracks, interval, bounds, caption)
    for axis, track, (x, lo, hi, samples) in zip(panels, tracks.values(), values):
        plot._draw_waveform(axis, x, lo, hi, limit, samples)
        if track.peak_row is not None:
            axis.plot(track.elapsed(track.peak_row), track.peak, "o", ms=5, color="#ab3754", zorder=4)
    return canvas


def _spectrogram(export, tracks, interval, bounds):
    settings = export["settings"]
    grids = {}
    for side, track in tracks.items():
        with on_side(side.upper()):
            grid = WindowGrid(track, track.rate, window_frames=settings["window_frames"][side],
                              band_hz=settings["band_hz"])
        grids[side] = grid
        export["panels"][side].update(
            spectrum=grid.settings(), grid_support=grid.support(), limitations=grid.limitations(),
        )
    for side, grid in grids.items():
        if grid.reason:
            export.update(status="unavailable", reason=grid.reason, side=side)
            return None

    meshes = []
    for side, grid in grids.items():
        track = tracks[side]
        with on_side(side.upper()):
            columns, x, rows, y, cells, (finding,) = plot._spectrogram_cells(
                grid, track.pixels(bounds[1] - bounds[0])
            )
        peak = finding["peak"]
        if peak:
            start, stop = peak.pop("start_frame"), peak.pop("stop_frame")
            peak.update(grid_frames=[start, stop], **track.grid.interval(start, stop))
            if interval.corrected:
                peak["paired_sources"] = _mapped(tracks, start, stop)
        if interval.corrected:
            last = track.stop_frame
            first_slice = int(columns[-2])
            start = min(track.start_frame + first_slice * grid.hop, last - grid.length)
            finding["last_column"] = {
                "grid_frames": [start, last], "paired_sources": _mapped(tracks, start, last),
            }
        export["panels"][side].update(
            **finding, column_slice_edges=columns.tolist(), row_bin_edges=rows.tolist(),
        )
        meshes.append((track.axis(x), y, cells[0]))
    ceiling = plot._ceiling(max(values.max() for _, _, values in meshes))
    settings.update(
        display_floor_db=plot._FLOOR_DB, color_limits_db=[plot._FLOOR_DB, ceiling],
        reduction="max_linear_density", density_db="10 log10(density / 1 FS²/Hz)",
        slice_start_grid_frame="min(first + i * hop_frames, stop - window_frames) on displayed_grid_frames",
        cell_bounds="Half-open slice and bin indices. Preserve occupied pixels and split empty "
                    "space at the nearest centers' midpoint where possible.",
    )
    export["limitations"].append(
        "Cells show maxima across whole windows and bins. The display floor includes zero power."
    )
    caption = (
        f"Hann {settings['window_ms']:g} ms   /   Half-window hop with final end coverage"
        f"   /   Peak density per cell   /   Floor {plot._FLOOR_DB} dB"
    )
    canvas, panels = _canvas(export, tracks, interval, bounds, caption)
    for axis, (x, y, values) in zip(panels, meshes):
        mesh = plot._draw_density(axis, x, y, values, settings["band_hz"], ceiling)
    plot._colorbar(canvas, panels, mesh)
    return canvas


@memory_guard("comparison plot")
def plot_comparison(
    a, b, result, *, kind, output, basis="original", view_pair=None, band_hz=None, window_ms=None,
):
    """Draw one mapped pair into an open local_output entered before both recordings."""
    export = checked_view(a, b, result, basis, view_pair, method="plot_comparison")
    if not isinstance(output, LocalOutput):
        raise AudioError("invalid_analysis", "Supply an open local_output for the PNG")
    output._require("empty")
    if not isinstance(kind, str) or kind not in ("waveform", "spectrogram"):
        raise AudioError("invalid_analysis", "Choose kind='waveform' or 'spectrogram'")
    settings = export["settings"] = {"kind": kind}
    if kind == "spectrogram":
        rates = {"a": a.metadata.rate_hz, "b": b.metadata.rate_hz}
        if basis != "original":
            rates = dict.fromkeys(rates, min(rates.values()))
        settings.update(spectral_settings(rates, band_hz, window_ms))
    elif band_hz is not None or window_ms is not None:
        raise AudioError("invalid_analysis", "Spectral options apply only to spectrograms")
    if export.get("status") == "unavailable":
        return Investigation(strict_json(export))

    interval = paired_interval(export["support"], export["timing"])
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            tracks = {
                side: _Track(view, channel, side, export, interval)
                for side, view, channel in zip(("a", "b"), (a, b), export["view_pair"])
            }
            bounds = (min(t.file_start for t in tracks.values()), max(t.end for t in tracks.values()))
            export.update(
                panels={side: track.summary() for side, track in tracks.items()},
                elapsed_seconds=list(map(float, bounds)), paired_interval=interval.summary(),
                limitations=["Timing assumes stable nominal clocks. Filtered peaks can move."],
            )
            if interval.corrected:
                export["limitations"] = [
                    *export["timing_limitations"],
                    "Corrected views use elapsed A time. Interpret only the common passband. "
                    "Filtered peaks and reduced cell maxima cannot establish exact onsets.",
                ]
                settings["source_map"] = (
                    "For both panels use source_frame_at_zero_ratio + k * source_frames_per_grid_frame. "
                    "Round nominal endpoints outward. For taps take ceil(first base position) - radius "
                    "through floor(last base position) + radius inclusive, then expand by base_trim_grid_frames "
                    "and round inward to native sample centers."
                )
                if kind == "spectrogram":
                    low, high = settings["band_hz"]
                    upper = min(high, export["support"]["usable_passband_max_hz"])
                    if low >= upper:
                        return Investigation(strict_json({**export, "status": "unavailable",
                                                          "reason": "outside_passband"}))
                    settings.update(requested_band_hz=[low, high], band_hz=[low, upper])
            draw = _waveform if kind == "waveform" else _spectrogram
            canvas = draw(export, tracks, interval, bounds)
        if canvas is None:
            return Investigation(strict_json(export))
        plot._save_png(canvas, output, settings)
    except (ArithmeticError, ValueError, RuntimeError) as exc:
        raise AudioError("analysis_failed", f"Cannot plot comparison {kind}: {exc}") from exc
    for side, selection in (("A", a), ("B", b)):
        with on_side(side):
            selection._source._check_open()
    return output.finish({**export, "status": "completed"})
