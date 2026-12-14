"""Bounded, source-aligned PNG views of an open selection."""

from bisect import bisect_left
from importlib.metadata import version
import math

import numpy as np

from ._details import LocalOutput
from ._formats import AudioError
from ._levels import _missing
from ._results import investigation_result, memory_guard
from ._selection import Selection
from ._spectral import SpectralGrid
from ._spectrum import _power


_WIDTH = 1280
_COLUMNS = 1000
_ROWS = 240
_PITCH = _ROWS + 60
_MAX_PANELS = 64
_FLOOR_DB = -120


def _time_axis(panels, selection):
    # Draw in frame offsets. Only the tick labels need absolute clock conversions.
    count, start = selection.frame_count, selection.start_frame
    rate = selection.metadata.rate_hz
    ticks = _edges(count, 10 if count <= 10 else 8)
    if count <= _COLUMNS:
        labels = [str(start + int(t)) for t in ticks]
        title = f"Source frame  ·  start at {start / rate:.9f} s"
    else:
        digits = max(3, math.ceil(math.log10(8 * rate / count)) + 1)
        labels = [f"{(start + int(t)) / rate:.{digits}f}" for t in ticks]
        title = "Source time (s)"
    for axis in panels:
        axis.set_xticks(ticks, labels)
        axis.set_xlim(0, count)
        axis.tick_params(labelbottom=axis is panels[-1])
    panels[-1].set_xlabel(title)


def _panel_canvas(kind, caption, info, labels):
    # Attach Agg directly, without pyplot or changing the caller's backend.
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    # Whole and quarter inches avoid truncating a row on conversion back to pixels.
    height = 125 + _PITCH * len(labels)
    figure = Figure(figsize=(_WIDTH / 100, height / 100), dpi=100, facecolor="white")
    canvas = FigureCanvasAgg(figure)
    figure.text(0.04, 1 - 37 / height, kind.capitalize(), size=17, weight="bold", color="#17324a")
    figure.text(
        0.96, 1 - 35 / height,
        info,
        ha="right", color="#44596d",
    )
    figure.text(0.04, 1 - 65 / height, caption, color="#44596d")
    panels = []
    for i, label in enumerate(labels):
        bottom = height - 116 - _ROWS - i * _PITCH
        axis = figure.add_axes((104 / _WIDTH, bottom / height, _COLUMNS / _WIDTH, _ROWS / height))
        axis.set_title(label, loc="left", size=10, weight="bold", color="#17324a")
        axis.spines[["left", "right"]].set_visible(False)
        axis.tick_params(labelsize=9, colors="#44596d")
        panels.append(axis)
    return canvas, panels


def _canvas(selection, kind, caption):
    info = selection.metadata
    labels = []
    for channel in selection.channels:
        role = info.channel_roles[channel]
        labels.append(f"Channel {channel}" + (f"  ·  {role}" if role else ""))
    description = (
        f"SHA-256 {info.sha256[:12]}    /    {info.rate_hz} Hz    /    "
        f"Frames [{selection.start_frame}, {selection.stop_frame})"
    )
    canvas, panels = _panel_canvas(kind, caption, description, labels)
    _time_axis(panels, selection)
    return canvas, panels


def _edges(count, limit):
    groups = min(count, limit)
    return np.array([i * count // groups for i in range(groups + 1)])


def _widths(edges):
    sizes = np.diff(edges)
    return [int(sizes.min()), int(sizes.max())]


def _extrema(selection, edges):
    """Accumulate both signs even if a column straddles multiple checked reads."""
    low = np.full((len(edges) - 1, len(selection.channels)), np.inf)
    high = np.full_like(low, -np.inf)
    column = offset = 0
    for _, block in selection._blocks():
        while len(block):
            part = block[:edges[column + 1] - offset]
            low[column] = np.minimum(low[column], part.min(axis=0))
            high[column] = np.maximum(high[column], part.max(axis=0))
            offset += len(part)
            if offset == edges[column + 1]:
                column += 1
            block = block[len(part):]
    return low.T, high.T


def _draw_waveform(axis, edges, lo, hi, limit, samples):
    axis.set_ylabel("Amplitude (FS)")
    axis.set_ylim(-limit, limit)
    axis.set_axisbelow(True)
    axis.grid(color="#dce4ea")
    color = "#006b78"
    if samples:
        axis.plot(edges[:-1], lo, ".-", color=color, lw=0.9,
                  ms=6 if len(lo) <= 150 else 2, clip_on=False, zorder=3)
    else:
        centers = (edges[:-1] + edges[1:]) / 2
        axis.vlines(centers, lo, hi, color=color, lw=1, snap=False)
        # Zero-length vertical strokes disappear on constant passages.
        axis.plot(centers, lo, ".", color=color, ms=1.5)


def _waveform(selection):
    edges = _edges(selection.frame_count, _COLUMNS)
    columns = len(edges) - 1
    samples = columns == selection.frame_count
    low, high = _extrema(selection, edges)
    limit = (float(max(abs(low.min()), abs(high.max()))) or 1.0) * 1.08
    if not math.isfinite(2 * limit):
        raise ArithmeticError("waveform amplitude span exceeds binary64 range")
    widths = _widths(edges)
    span = str(widths[0]) if widths[0] == widths[1] else f"{widths[0]}–{widths[1]}"
    caption = "Individual samples" if samples else (
        f"Signed minimum and maximum   /   {columns} columns   /   "
        f"{span} frames per column"
    )
    canvas, panels = _canvas(selection, "waveform", caption)
    findings = []
    for axis, channel, lo, hi in zip(panels, selection.channels, low, high):
        _draw_waveform(axis, edges, lo, hi, limit, samples)
        findings.append({
            "source_index": channel, "min_fs": float(lo.min()), "max_fs": float(hi.max()),
            "min_column": int(lo.argmin()), "max_column": int(hi.argmax()),
        })
    return canvas, dict(
        settings={
            "reduction": "samples" if samples else "signed_min_max",
            "columns": columns, "frames_per_column": widths,
            "column_edge_frame": "start_frame + floor(i * frame_count / columns)",
            "limits_fs": [-limit, limit],
        },
        units={"amplitude": "signed linear FS"},
        support={
            "status": "measured", "source_indices": selection.channels,
            "start_frame": selection.start_frame, "stop_frame": selection.stop_frame,
        },
        findings=findings,
        limitations=[] if samples else [
            "Column bounds are half-open. Inspect the individual samples to locate an onset."
        ],
    )


def _cells(indices, center, lower, upper, pixels):
    """Combine centers in the same pixel. Never allocate a full source axis."""
    cuts = [indices.start]
    boundaries = [lower]
    previous_end = lower
    for i in range(1, pixels + 1):
        edge = lower + i * (upper - lower) / pixels
        stop = indices.stop if i == pixels else indices.start + bisect_left(indices, edge, key=center)
        first = cuts[-1]
        if stop == first:
            continue
        if first != indices.start:
            # Only split empty space. A midpoint inside an occupied pixel
            # can round onto its other edge and erase its peak in the PNG.
            midpoint = (center(first - 1) + center(first)) / 2
            pixel_start = lower + (i - 1) * (upper - lower) / pixels
            boundaries.append(max(previous_end, min(midpoint, pixel_start)))
        previous_end = edge
        cuts.append(stop)
    return np.array(cuts), [*boundaries, upper]


def _peak_density(grid, columns, rows):
    channels = grid.selection.channels
    cells = np.zeros((len(channels), len(columns) - 1, len(rows) - 1))
    starts = rows[:-1] - grid.first
    maxima = np.zeros(len(channels))
    peaks = [_missing("peak", "zero_power") for _ in channels]
    column = 0
    for i, (start, _, density) in enumerate(grid.spectra()):
        if i == columns[column + 1]:
            column += 1
        band = density[:, grid.first:grid.stop]
        reduced = np.maximum.reduceat(band, starts, axis=1)
        target = cells[:, column, :]
        np.maximum(target, reduced, out=target)
        # Keep one unreduced witness per channel for checking the image.
        for c in np.flatnonzero(reduced.max(axis=1) > maxima):
            k = grid.first + int(band[c].argmax())
            maxima[c] = density[c, k]
            peaks[c] = {"peak": {
                "slice": i, "start_frame": start, "stop_frame": start + grid.length,
                "bin": k, "frequency_hz": grid.hz(k),
                "column": column, "row": int(rows.searchsorted(k, side="right")) - 1,
            }}
    if i + 1 != grid.count:
        raise ArithmeticError("incomplete spectrogram")
    findings = [
        {"source_index": channel, **_power("max_density", "fs2_hz", value), **peak}
        for channel, value, peak in zip(channels, maxima, peaks)
    ]
    return cells, findings


def _spectrogram_cells(grid, pixels):
    def center(index):
        # The last complete slice can be closer than one nominal hop.
        return min(index * grid.hop, grid.selection.frame_count - grid.length) + grid.length / 2

    columns, x = _cells(range(grid.count), center, 0, grid.selection.frame_count, pixels)
    rows, y = _cells(range(grid.first, grid.stop), grid.hz, *grid.band, _ROWS)
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        cells, findings = _peak_density(grid, columns, rows)
    return columns, x, rows, y, cells, findings


def _ceiling(maximum):
    return max(0, math.ceil(math.log10(maximum)) * 10) if maximum else 0


def _draw_density(axis, x, y, values, band, ceiling):
    levels = np.full_like(values, _FLOOR_DB / 10)
    np.log10(values, out=levels, where=values > 0)
    # A frame stroke can completely cover a one-pixel Nyquist row.
    axis.set_frame_on(False)
    mesh = axis.pcolormesh(x, y, 10 * levels.T, cmap="magma", vmin=_FLOOR_DB, vmax=ceiling)
    axis.set_yticks(np.linspace(*band, 5))
    axis.ticklabel_format(axis="y", useOffset=False)
    axis.set_ylim(*band)
    axis.set_ylabel("Frequency (Hz)")
    return mesh


def _colorbar(canvas, panels, mesh):
    figure = canvas.figure
    first, last = panels[0].get_position(), panels[-1].get_position()
    bar = figure.add_axes((0.89, last.y0, 0.018, first.y1 - last.y0))
    figure.colorbar(mesh, cax=bar, label="Power density (dB re 1 FS²/Hz)")


def _spectrogram(grid):
    selection = grid.selection
    settings = grid.settings()
    limitations = grid.limitations()
    result = dict(
        settings=settings, support=grid.support(), limitations=limitations,
        units={
            "frequency": "Hz", "density_fs2_hz": "one-sided power density in FS²/Hz",
            "density_db": "10 log10(density / 1 FS²/Hz)",
        },
    )
    if grid.reason:
        result["findings"] = [{"source_index": c, "status": grid.reason} for c in selection.channels]
        return None, result

    columns, x, rows, y, cells, result["findings"] = _spectrogram_cells(grid, _COLUMNS)
    ceiling = _ceiling(cells.max())
    settings.update(
        reduction="max_linear_density", columns=len(columns) - 1, rows=len(rows) - 1,
        slices_per_column=_widths(columns), bins_per_row=_widths(rows),
        grouping=(
            "Group centers in equal intervals over the selection (panel_width_pixels) and "
            "band (panel_height_pixels), left inclusive, final upper edge included. "
            "Number occupied groups from zero in increasing order. Preserve occupied pixels "
            "and split empty space at the nearest centers' midpoint where possible."
        ),
        display_floor_db=_FLOOR_DB, color_limits_db=[_FLOOR_DB, ceiling],
    )
    limitations.append(
        "Cells show maxima over contributing windows and bins. Peak reduction biases "
        "background estimates upward. Color below the display floor includes zero power."
    )
    hop = str(grid.hop) + (f" (last {grid.extra_hop})" if grid.extra_hop else "")
    caption = (
        f"{grid.window.capitalize()} {grid.length} frames   /   Hop {hop} frames   /   "
        f"{grid.count} × {grid.stop - grid.first} (slices × bins)   /   "
        f"Peak density per cell   /   Display floor {_FLOOR_DB} dB"
    )
    canvas, panels = _canvas(selection, "spectrogram", caption)
    for axis, values in zip(panels, cells):
        mesh = _draw_density(axis, x, y, values, grid.band, ceiling)
    _colorbar(canvas, panels, mesh)
    return canvas, result


def _save_png(canvas, output, settings):
    width, height = canvas.get_width_height()
    settings.update(
        renderer="Matplotlib Agg", matplotlib_version=version("matplotlib"),
        width_pixels=width, height_pixels=height,
        panel_width_pixels=_COLUMNS, panel_height_pixels=_ROWS,
    )
    with output.image() as stream:
        canvas.print_png(stream)


@memory_guard("plotting")
def plot(
    selection, *, kind, output, window=None, window_frames=None, hop_frames=None,
    fft_frames=None, band_hz=None,
):
    """Draw a waveform or spectrogram into a new PNG via an open local_output.

    Enter the output context before opening the recording. Insufficient spectral
    support leaves the stage unfinished and the summary without an output path.
    """
    if not isinstance(selection, Selection):
        raise AudioError("invalid_selection", "Supply a selection from source.select()")
    selection._source._check_open()
    if not isinstance(output, LocalOutput):
        raise AudioError("invalid_analysis", "Supply an open local_output for the PNG")
    output._require("empty")
    if not isinstance(kind, str) or kind not in ("waveform", "spectrogram"):
        raise AudioError("invalid_analysis", "Choose kind='waveform' or 'spectrogram'")
    if kind == "waveform" and any(
        arg is not None for arg in (window, window_frames, hop_frames, fft_frames, band_hz)
    ):
        raise AudioError("invalid_analysis", "Spectral options apply only to spectrograms")
    if len(selection.channels) > _MAX_PANELS:
        raise AudioError("resource_exhausted", f"Plot too tall. Select at most {_MAX_PANELS} channels.")
    try:
        if kind == "waveform":
            canvas, result = _waveform(selection)
        else:
            grid = SpectralGrid(
                selection, window="hann" if window is None else window, window_frames=window_frames,
                hop_frames=hop_frames, fft_frames=fft_frames, band_hz=band_hz,
            )
            canvas, result = _spectrogram(grid)
        result["settings"]["kind"] = kind
        if canvas is not None:
            _save_png(canvas, output, result["settings"])
    except (ArithmeticError, ValueError, RuntimeError) as exc:
        raise AudioError("analysis_failed", f"Cannot plot {kind}: {exc}") from exc
    return investigation_result(
        selection, method="plot", revision=3, **result, output=output if canvas is not None else None,
    )
