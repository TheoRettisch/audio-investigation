"""Additional one-sample screens, imported inside the pinned scan worker only."""

import math

import numpy as np

from audio_investigation._events import Scan, _rank
from audio_investigation._results import investigation_result
from audio_investigation._transients import chunks


def residuals(x):
    return x[1:-1] - (x[:-2] + x[2:]) / 2


def additional(x, origin, first, end, settings, occupied):
    """Use complete guarded flanks on the same cell grid as revision 1."""
    w, flank = settings["cell_frames"], settings["flank_frames"]
    floor, trial = settings["floor_fs"], settings["impulse_trial"]
    prediction = trial["name"] == "residual"
    if flank < (3 if prediction else 2):
        return
    measure = residuals if prediction else np.diff
    for start in range(first, end, w):
        a, b = start - w, start + 2 * w
        left, right = a - flank, b + flank
        if left < 0 or right > len(x):
            continue
        # A peak must return near its previous level after one sample.
        center = x[start:start + w]
        previous = x[start - 1:start + w - 1]
        following = x[start + 1:start + w + 1]
        entry = center - previous
        tolerance = np.abs(entry) / 4
        shape = ((np.abs(following - previous) <= tolerance)
                 & (np.abs(previous - x[start - 2:start + w - 2]) <= tolerance))
        if not np.any(shape & (np.abs(entry) >= floor)):
            continue
        reference = max(float(np.median(np.abs(measure(side))))
                        for side in (x[left:a], x[b:right]))
        if prediction:
            margin = trial["residual_db"]
            values = residuals(x[start - 1:start + w + 1])
        else:
            if reference < trial["active_fs"]:
                continue  # Keep the original quiet-background margin.
            margin = trial["active_db"]
            values = entry
        scale = max(floor, reference)
        threshold = scale * 10 ** (margin / 20)
        qualified = shape & (np.abs(values) >= threshold)
        if not prediction:
            qualified &= np.abs(following - center) >= threshold
        for i in np.flatnonzero(qualified).tolist():
            frame = origin + start + i
            if frame in occupied or frame + 1 in occupied:
                continue
            occupied.add(frame + 1)
            contrast = 20 * (math.log10(abs(values[i])) - math.log10(scale))
            evidence = dict(
                screen=trial["name"], timing="observed one-sample excursion",
                previous_fs=float(previous[i]), sample_fs=float(center[i]), jump_fs=float(entry[i]),
                return_frame=frame + 1, return_jump_fs=float(following[i] - center[i]),
                peak_frame=frame, peak_fs=float(center[i]),
                flanks=[[origin + left, origin + a], [origin + b, origin + right]],
                floor_fs=floor, threshold_fs=threshold, margin_db=margin, contrast_db=contrast,
            )
            if prediction:
                evidence.update(prediction_fs=float((previous[i] + following[i]) / 2),
                                residual_fs=float(values[i]), median_absolute_residual_fs=reference)
            else:
                evidence["median_difference_fs"] = reference
            yield dict(category="impulse", start_frame=frame, stop_frame=frame + 1,
                       anchor_frame=frame, support_frames=[origin + left, origin + right],
                       strength=contrast - margin, edge_flags=[], evidence=evidence)


class ImpulseScan(Scan):
    def events(self):
        # Preserve every existing detection. A return is already evidence for
        # its excursion and cannot be counted again, even across a read seam.
        occupied = {i: set() for i in self.audio}
        for hit in super().events():
            if hit["category"] in ("impulse", "step"):
                stop = hit["stop_frame"] + (hit["category"] == "impulse")
                occupied[hit["source_index"]].update(range(hit["start_frame"], stop))
            yield hit
        for origin, first, end, block in chunks(self.view, self.width):
            for index, native in zip(self.view.channels, block.T, strict=True):
                samples = self.view._linear(native)
                for hit in additional(samples, origin, first, end, self.settings, occupied[index]):
                    yield dict(source_index=index, **hit)


def detect(selection, *, impulse_trial, limit, details, **options):
    """Bind the extra method to the scan ID before the pinned ranker streams detail."""
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        scan = ImpulseScan(selection, **options)
        scan.settings["impulse_trial"] = impulse_trial
        findings = _rank(scan, limit, details)
    return investigation_result(
        selection, method="events", revision=1, settings=dict(scan.settings, limit=limit),
        support=scan.support, findings=findings, output=details,
        units=dict(frames="absolute half-open source intervals", fs="linear digital full scale",
                   db="20 log10 amplitude ratio", hz="cycles per source second"),
        limitations=["Development screen only. Extra impulses require complete guarded flanks. "
                     "Review candidates do not establish fault or audibility."],
    )
