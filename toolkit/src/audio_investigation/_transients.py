"""Local audio evidence on a selection-relative grid, independent of decoder reads."""

from statistics import median

import numpy as np

from ._levels import _dbfs, _missing
from ._lines import LineSearch
from ._spectral import SpectralGrid


def milliseconds(rate, count):
    return max(1, (rate * count + 500) // 1000)


def chunks(selection, width):
    """Yield core offsets into a borrowed buffer with complete available flanks.

    Retain whole cells on both sides. Only the last core can have a partial cell.
    """
    # At most 20 event cells plus 20 recovery cells are needed on the right.
    # Leave room for the independently rounded difference flanks at low rates.
    core = 256 * width
    margin = 48 * width
    size = min(selection.frame_count, core + 2 * margin)
    origin = selection.start_frame
    first = used = 0
    for native, linear in selection._blocks():
        block = linear if native is None else native
        if not used:
            pending = np.empty((size, len(selection.channels)), dtype=block.dtype)
        while len(block):
            n = min(len(pending) - used, len(block))
            pending[used:used + n] = block[:n]
            block = block[n:]
            used += n
            if used >= first + core + margin:
                end = first + core
                yield origin, first, end, pending[:used]
                advance = end - margin
                used -= advance
                pending[:used] = pending[advance:advance + used]
                origin += advance
                first = margin
    if origin + used != selection.stop_frame:
        raise ArithmeticError("incomplete event scan")
    if used > first:
        yield origin, first, used, pending[:used]


def _rms(x, w):
    cells = x[:len(x) // w * w].reshape(-1, w)
    peak = np.max(np.abs(cells), axis=1)
    scaled = cells / np.where(peak, peak, 1)[:, None]
    result = peak * np.sqrt(np.mean(scaled * scaled, axis=1))
    if np.any((peak > 0) & (result == 0)):
        raise ArithmeticError("cell RMS underflow")
    return result


class Transients:
    def __init__(self, view, transient_db, min_gap, drop_db):
        self.view = view
        self.rate = view.metadata.rate_hz
        self.width = milliseconds(self.rate, 1)
        self.flank = milliseconds(self.rate, 20)
        self.floor = 1 / view._full_scale if view.metadata.encoding.startswith("s") else 1e-12
        self.transient_db = transient_db
        self.factor = 10 ** (transient_db / 20)
        self.next_join = view.start_frame + 1
        self.min_gap = min_gap
        self.zero = None
        self.drop_db = drop_db
        self.drop_factor = 10 ** (-drop_db / 20)
        self.next_drop = view.start_frame
        self.grid = SpectralGrid(view, window_frames=max(4, milliseconds(self.rate, 5)),
                                 hop_frames=self.width)
        self.lines = LineSearch(self.grid, None, None)

    def changes(self, origin, first, end, x):
        """Test each join once. A resolved return edge belongs to its excursion."""
        w = self.width
        differences = np.diff(x)
        magnitude = np.abs(differences)
        # Test all joins in a cell against the same guarded reference. Skip a
        # median only when even a perfectly silent reference would reject them.
        possible = np.flatnonzero(magnitude[max(0, first - 1):end - 1] >= self.floor * self.factor)
        possible += max(1, first)
        for cell in np.unique(possible // w):
            start = int(cell) * w
            before, after = max(0, start - w), min(len(x), start + 2 * w)
            left, right = max(0, before - self.flank), min(len(x), after + self.flank)
            references = []
            flags = []
            for side, a, b in (("left", left, before), ("right", after, right)):
                if b - a < self.flank:
                    flags.append(f"limited_{side}" if b - a >= 2 else f"missing_{side}")
                if b - a >= 2:
                    references.append(float(np.median(magnitude[a:b - 1])))
            if not references:
                continue
            baseline = max(references)
            scale = max(self.floor, baseline)
            threshold = scale * self.factor
            lo = max(1, start, self.next_join - origin)
            hi = min(end, start + w)
            for index in np.flatnonzero(magnitude[lo - 1:hi - 1] >= threshold):
                i = lo + int(index)
                if origin + i < self.next_join:
                    continue
                hit = self._change(x, i, threshold, origin + i == self.next_join)
                if hit is None:
                    continue
                category, stop, peak = hit
                self.next_join = origin + stop + (category == "impulse")
                jump = float(differences[i - 1])
                contrast = _dbfs(abs(jump)) - _dbfs(scale)
                returned = {}
                if category == "impulse":
                    returned = {"return_frame": origin + stop, "return_jump_fs": float(differences[stop - 1])}
                yield {
                    "category": category, "start_frame": origin + i, "stop_frame": origin + stop,
                    "anchor_frame": origin + i, "support_frames": [origin + left, origin + right],
                    "edge_flags": flags, "strength": contrast - self.transient_db,
                    "evidence": {
                        **returned,
                        "jump_fs": jump, "previous_fs": float(x[i - 1]), "sample_fs": float(x[i]),
                        "peak_frame": origin + peak, "peak_fs": float(x[peak]),
                        "flanks": [[origin + left, origin + before], [origin + after, origin + right]],
                        "median_difference_fs": baseline, "floor_fs": self.floor,
                        "threshold_fs": threshold, "contrast_db": contrast,
                        "timing": "observed excursion" if category == "impulse" else "first changed frame",
                    },
                }

    def _change(self, x, i, threshold, resolved):
        # A resolved return permits another peak immediately after the baseline
        # sample. Otherwise check the preceding difference for local stability.
        previous = x[i - 1]
        size = abs(x[i] - previous)
        tolerance = size / 4
        if not resolved and i > 1 and abs(x[i - 2] - previous) > tolerance:
            return
        delta = x[i:min(len(x), i + self.width + 1)] - previous
        returns = np.flatnonzero(np.abs(delta) <= tolerance)
        if len(returns):
            n = int(returns[0])
            if abs(delta[n] - delta[n - 1]) < threshold:
                return
            if np.any(np.abs(delta[:n] - delta[0]) > size / 2):
                return
            return "impulse", i + n, i + int(np.argmax(np.abs(delta[:n])))
        if np.median(np.abs(delta - delta[0])) <= tolerance:
            return "step", i + 1, i

    def _activity(self, origin, x, edge, left):
        w = self.width
        count = min(20, (edge if left else len(x) - edge) // w)
        start = edge - count * w if left else edge
        stop = start + count * w
        ref = {"frames": [origin + start, origin + stop], "cells": count}
        if not count:
            return {**ref, "active": False, **_missing("median_rms_fs", "no_complete_cell")}
        levels = _rms(x[start:stop], w)
        level = float(np.median(levels))
        adjacent = levels[-2:] if left else levels[:2]
        active = count >= 2 and level >= self.floor and bool(np.all(adjacent >= self.floor))
        return {**ref, "median_rms_fs": level, "active": active}

    def zeros(self, origin, first, end, x):
        # Only transitions matter. Carry the start and its reference through an
        # arbitrarily long run, including when the first nonzero is in a later core.
        mask = x[first:end] == 0
        edges = np.flatnonzero(np.diff(mask, prepend=self.zero is not None)) + first
        if origin + end == self.view.stop_frame and mask[-1]:
            edges = np.append(edges, end)
        edges = edges.tolist()
        for k, edge in enumerate(edges):
            if self.zero is None:
                left = None
                if k + 1 == len(edges) or edges[k + 1] - edge >= self.min_gap:
                    left = self._activity(origin, x, edge, True)
                self.zero = origin + edge, left
                continue
            start, left = self.zero
            self.zero = None
            stop = origin + edge
            if stop - start < self.min_gap:
                continue
            right = self._activity(origin, x, edge, False)
            flags = [
                f"limited_{side}" if ref["cells"] else f"missing_{side}"
                for side, ref in (("left", left), ("right", right)) if ref["cells"] < 20
            ]
            active = left["active"] and right["active"]
            yield {
                "category": "gap" if active else "zero_run",
                "start_frame": start, "stop_frame": stop, "anchor_frame": start,
                "support_frames": [left["frames"][0], right["frames"][1]],
                "edge_flags": flags, "strength": stop - start - self.min_gap,
                "evidence": {
                    "zero_frames": stop - start, "minimum_frames": self.min_gap,
                    "timing": "exact selected zeros", "left": left, "right": right,
                    "start_observed": start > self.view.start_frame,
                    "end_observed": stop < self.view.stop_frame,
                    "between_active_flanks": active,
                },
            }

    def envelope(self, origin, first, end, x):
        w = self.width
        levels = _rms(x, w)
        if len(levels) < 22:
            return
        references = np.median(np.lib.stride_tricks.sliding_window_view(levels, 20), axis=1)
        # Compare a potential onset to the preceding 20 cells, then verify
        # against the quieter of both flanks after finding the other edge.
        lo = max(first // w, 20)
        hi = min((end + w - 1) // w, len(levels) - 1)
        for i in range(lo, hi):
            left = float(references[i - 20])
            attack = max(self.floor, left) * self.factor
            if levels[i - 1] < attack <= min(levels[i], levels[i + 1]):
                tail = self._ringing(origin, x, i, left, attack)
                burst = self._burst(origin, levels, references, i, left, attack)
                if tail and burst:
                    tail["evidence"]["burst"] = burst["evidence"]
                    tail["support_frames"][1] = max(tail["support_frames"][1], burst["support_frames"][1])
                if tail or burst:
                    hit = tail or burst
                    hit["evidence"]["attack_cells_rms_fs"] = levels[i:i + 2].tolist()
                    yield hit
            # A rejected long run cannot supply a fresh onset on its low plateau.
            threshold = left * self.drop_factor
            if (origin + i * w < self.next_drop or not levels[i] or left < self.floor
                    or not (levels[i] <= threshold < levels[i - 1])):
                continue
            j = i + 1
            while j < len(levels) and j <= i + 20 and levels[j] <= threshold:
                j += 1
            if j - i < 2 or j - i > 20 or j + 20 > len(levels) or not levels[i:j].all():
                continue
            right = float(references[j])
            baseline = min(left, right)
            threshold = baseline * self.drop_factor
            if baseline < self.floor or levels[i:j].max() > threshold:
                continue
            self.next_drop = origin + j * w
            interior = float(np.median(levels[i:j]))
            reduction = _dbfs(baseline) - _dbfs(interior)
            # A partially attenuated boundary cell can fail the RMS test.
            # Extend only through contiguous low samples in that adjacent cell.
            a, b = i * w, j * w
            before = np.flatnonzero(np.abs(x[a - w:a]) > threshold)
            after = np.flatnonzero(np.abs(x[b:b + w]) > threshold)
            start = origin + a - w + (int(before[-1]) + 1 if len(before) else 0)
            stop = origin + b + (int(after[0]) if len(after) else w)
            support = [origin + a - 20 * w, origin + b + 20 * w]
            yield {
                "category": "attenuation", "start_frame": start, "stop_frame": stop,
                "anchor_frame": start, "support_frames": support,
                "edge_flags": [], "strength": reduction - self.drop_db,
                "evidence": {
                    "timing": "estimated edges", "edge_resolution_frames": w,
                    "interior_frames": [origin + a, origin + b], "median_rms_fs": interior,
                    "flanks": [[support[0], origin + a], [origin + b, support[1]]],
                    "flank_rms_fs": [left, right], "threshold_fs": threshold,
                    "reduction_db": reduction,
                },
            }

    def _burst(self, origin, levels, references, i, left, attack):
        j = i + 2
        while j < len(levels) and j <= i + 20 and levels[j] >= attack:
            j += 1
        if j - i > 20 or j + 20 > len(levels):
            return
        right = float(references[j])
        baseline = max(self.floor, left, right)
        level = float(np.median(levels[i:j]))
        if level < baseline * self.factor:
            return
        rise = _dbfs(level) - _dbfs(baseline)
        w = self.width
        a, b = origin + i * w, origin + j * w
        support = [a - 20 * w, b + 20 * w]
        return {
            "category": "burst", "start_frame": a, "stop_frame": b,
            "anchor_frame": a, "support_frames": support,
            "edge_flags": [], "strength": rise - self.transient_db,
            "evidence": {
                "timing": "estimated edges", "edge_resolution_frames": w,
                "flanks": [[support[0], a], [b, support[1]]], "flank_rms_fs": [left, right],
                "threshold_fs": baseline * self.factor, "median_rms_fs": level, "rise_db": rise,
            },
        }

    def _ringing(self, origin, x, i, left, attack):
        grid = self.grid
        w = self.width
        start = i * w
        stop = start + 10 * w + grid.length
        if stop > len(x):
            return
        windows = ((origin + k, x[k:k + grid.length, None])
                   for k in range(start, start + 11 * w, w))
        amplitudes = []
        bins = []
        for _, peak, density in grid.spectra(windows):
            k = int(density[0].argmax())
            if not k or 2 * k == grid.fft or k not in self.lines.prominent(density[0]):
                return
            bins.append(k)
            if (max(bins) - min(bins)) * grid.length > grid.null_native_bins * grid.fft:
                return
            amplitudes.append(float(peak[0, k]))
        decay = _dbfs(amplitudes[0]) - _dbfs(amplitudes[-1])
        falling = int(np.count_nonzero(np.diff(amplitudes) < 0))
        if decay < 6 or falling < 7:
            return
        a = origin + start
        return {
            "category": "ringing", "start_frame": a, "stop_frame": origin + stop,
            "anchor_frame": a, "support_frames": [a - 20 * w, origin + stop],
            "edge_flags": [], "strength": decay - 6,
            "evidence": {
                "timing": "estimated attack through last measured window", "edge_resolution_frames": w,
                "pre_attack_frames": [a - 20 * w, a], "pre_attack_rms_fs": left,
                "attack_threshold_fs": attack, "frequency_hz": grid.hz(median(bins)),
                "frequency_range_hz": [grid.hz(min(bins)), grid.hz(max(bins))],
                "tolerance_hz": float(grid.half_width), "first_peak_fs": amplitudes[0],
                "last_peak_fs": amplitudes[-1], "decay_db": decay, "decay_frames": 10 * w,
                "falling_hops": falling,
            },
        }
