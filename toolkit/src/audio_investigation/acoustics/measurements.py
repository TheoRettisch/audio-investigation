"""Acoustic transfer, impulse and moving-microphone magnitude measurements."""

from dataclasses import dataclass
from hashlib import file_digest
import math
from pathlib import Path
import tempfile

import numpy as np

from .._record_json import encode, fingerprint
from .._results import method_versions
from ..stimuli import _destination, _publish
from ._common import band, integer, label, number, require, sample_digest, snapshot, vector
from .calibration import _CAPTURE_FACTS
from .exchange import (
    AcousticData, _metadata, _reference_differences, _reference_tap, _segments, _spectral_limit,
    write_audio, write_table,
)
from .excitation import TRANSFER, replay


def _input(value, rate):
    if isinstance(value, AcousticData):
        require(value.kind == "recording" and value.rate_hz == rate,
                "Supply a recording at the same sample rate")
        return value.samples, value.summary()
    x = vector(value)
    return x, dict(sha256=sample_digest(x), encoding="mono f64le", rate_hz=rate, frames=[0, len(x)])


def _windows(length, generated, settings):
    if generated:
        require(settings is None, "Use the recipe windows for this excitation")
        tail = generated["recipe"]["family"] == "log_sweep"
        spans = [(row["start_frame"], row["tail_stop_frame" if tail else "stop_frame"])
                 for row in generated["windows"]]
    else:
        n = length if settings is None else integer(settings, "window_frames", 4, length)
        require(length // n <= 8192, "Reduce the number of apertures per estimate")
        spans = [(i, i+n) for i in range(0, length-n+1, n)]
    require(spans and 4 <= spans[0][1] - spans[0][0] <= 2**22, "Use 4 to 4194304 samples per DFT")
    return spans


@dataclass(frozen=True, eq=False)
class Transfer:
    """The full native bin grid and explicit masks. Only supported rows enter a table."""

    info: dict
    hz: np.ndarray
    gain: np.ma.MaskedArray
    repeat_sd_db: np.ma.MaskedArray
    coherence: np.ma.MaskedArray
    count: np.ndarray
    reference_rms_fs: np.ndarray
    impulse: AcousticData | None
    window_gains: tuple[np.ndarray, np.ndarray] | None = None
    window_phase_rad: tuple[np.ndarray, np.ndarray] | None = None
    window_steps_rad: tuple[np.ndarray, np.ndarray] | None = None

    def _identity(self):
        # A frozen dataclass alone does not freeze array contents, masks or
        # the timing declarations. Bind both components of the complex gain.
        info = {k: v for k, v in self.info.items() if k != "measurement_id"}
        series = [self.hz, self.count, self.reference_rms_fs, self.gain.data.real, self.gain.data.imag,
                  np.ma.getmaskarray(self.gain), self.coherence.data, np.ma.getmaskarray(self.coherence),
                  self.repeat_sd_db.data, np.ma.getmaskarray(self.repeat_sd_db),
                  *(self.window_gains or ()), *(self.window_phase_rad or ()), *(self.window_steps_rad or ())]
        return fingerprint([info, self.impulse.summary()["id"] if self.impulse else None,
                            [[list(a.shape), sample_digest(a)] for a in series]])

    def summary(self):
        require(self.info.get("measurement_id") == self._identity(), "Changed measured transfer")
        return snapshot(self.info)

    def table(self):
        info = self.summary()
        ok = ~np.ma.getmaskarray(self.gain)
        require(ok.any(), "No excited bins to export")
        values = self.gain.data[ok]
        if info["time_reference"]:
            columns = ("hz", "real", "imag")
            data = np.column_stack((self.hz[ok], values.real, values.imag))
        else:
            columns = ("hz", "amplitude")
            data = np.column_stack((self.hz[ok], np.abs(values)))
        meta = _result_metadata(info)
        return AcousticData("response", columns, data, metadata=meta, source=info)

    def save(self, directory):
        """Publish the complete bin mask, supported table and optional band-limited IR."""
        dest = _destination(directory)
        with tempfile.TemporaryDirectory(dir=dest.parent, ignore_cleanup_errors=True) as root:
            stage = Path(root)
            grid = stage / "support.csv"
            with grid.open("x", encoding="utf-8") as file:
                file.write("hz,excited_count,reference_rms_fs,repeat_sd_db,coherence\n")
                for f, n, x, scatter, coherence in zip(
                    self.hz, self.count, self.reference_rms_fs, self.repeat_sd_db, self.coherence
                ):
                    row = (f, n, x, scatter, coherence)
                    file.write(",".join("" if np.ma.is_masked(v) else str(v) for v in row) + "\n")
            paths = [grid]
            if self.gain.count():
                write_table(self.table(), stage / "transfer.csv")
                paths.append(stage / "transfer.csv")
            if self.impulse is not None:
                write_audio(self.impulse, stage / "ir")
                paths.extend([stage / "ir" / name for name in ("samples.wav", "metadata.json")])
            manifest = stage / "measurement.json"

            members = {}
            for path in paths:
                with path.open("rb") as file:
                    members[path.name] = dict(sha256=file_digest(file, "sha256").hexdigest(),
                                              size_bytes=path.stat().st_size)
            manifest.write_bytes(encode(dict(self.summary(), files=members)))
            _publish(dest, [*paths, manifest])
        return dict(directory=str(dest), manifest=str(dest / manifest.name), files=members)


def _support(mask, reason):
    n = int(np.count_nonzero(mask))
    return dict(bins=n, excluded=len(mask)-n, reason=reason if n < len(mask) else None)


def _conditions(mic, repeated):
    observed = mic.get("metadata", {})
    keys = ("position", "orientation", "route", "chain", "calibration", "temperature_c", "timing",
            "seat", "frame", "xyz_m", "precision_m", "moving")
    result = dict(repeated or {})
    repeated_facts = result.keys() & {*_CAPTURE_FACTS, "weighting", "history", "reference_tap"}
    for key in sorted(set(keys) | repeated_facts):
        if key in observed:
            require(key not in result or encode(result[key]) == encode(observed[key]),
                    f"Repeated and measured {key} differ")
            result[key] = observed[key]
    return result


def _result_metadata(info):
    observed = info["measured"].get("metadata", {})
    facts = {**observed, **info["conditions"]}
    keys = (*_CAPTURE_FACTS, "position", "chain", "calibration", "weighting", "level_reference", "stimulus",
            "repeat", "temperature_c", "reference_tap", "timing", "seat", "frame", "xyz_m", "precision_m", "moving")
    meta = {key: facts[key] for key in keys if key in facts}
    if facts.get("history") is not None:
        meta["history"] = [*facts["history"], {"op": "transfer", "method": info["method"]}]
    return dict(meta, rate_hz=info["rate_hz"], time_reference=info["time_reference"],
                time_origin_s=0 if info["time_reference"] else None,
                supported_hz=info["supported_hz"], window=info["window"])


def _impulse(z, active, n, info):
    if not info["time_reference"]:
        return None, "No common timing reference"
    if np.count_nonzero(active) < 3:
        return None, "Insufficient excited bandwidth for inversion"
    # Zero here defines the synthesis band. It is never exported as observed gain.
    samples = np.fft.irfft(np.where(active, z, 0), n=n)
    meta = dict(_result_metadata(info), band_limited=not bool(active.all()))
    return AcousticData("impulse", ("sample_fs",), samples[:, None],
                        metadata=meta, source=info), None


def _ranges(mask, hz, segments=None):
    if segments is None:
        segments = np.zeros(len(hz), dtype=int)
    require(not (mask & (segments < 0)).any(), "Bins outside joint spectral support")
    gaps = segments[1:] != segments[:-1]
    starts = np.flatnonzero(mask & np.r_[True, gaps | ~mask[:-1]])
    ends = np.flatnonzero(mask & np.r_[gaps | ~mask[1:], True])
    return [[float(hz[i]), float(hz[j])] for i, j in zip(starts, ends, strict=True)]


def _joint(hz, *observations, conditions=None):
    support = (source.get("metadata", {}).get("supported_hz") for source in observations)
    return _segments(hz, *support, (conditions or {}).get("supported_hz"))


def _wrapped(radians):
    return (radians + np.pi) % (2 * np.pi) - np.pi


def _extend_phase(state, angle, use):
    """Track extrema about the first supported observation, independently per bin."""
    anchor, low, high = state
    first = use & np.isnan(anchor)
    anchor[first] = angle[first]
    offset = _wrapped(angle[use] - anchor[use])
    low[use] = np.minimum(low[use], offset)
    high[use] = np.maximum(high[use], offset)


def _phase_bounds(state, selected):
    anchor, low, high = state[:, selected]
    anchor[np.isnan(anchor)] = 0  # Masked, never used for phase evidence.
    return anchor + low, anchor + high


def estimate(reference, measured, rate_hz, *, family=None, window_frames=None, band_hz=None,
             time_reference=None, independent=False, repeat_conditions=None, min_excitation_fs=1e-8):
    """Estimate H1 from a synchronous pair or a declared, generated acoustic control.

    The caller must attest independence. Repeat scatter also needs one matching
    condition record per disjoint window. Exact duplicate pairs never add credit.
    """
    rate = integer(rate_hz, "rate_hz", 1)
    x, ref = _input(reference, rate)
    y, mic = _input(measured, rate)
    require(len(x) == len(y), "Reference and response need identical frame support including the tail")
    generated = None
    if isinstance(reference, AcousticData) and "excitation" in reference.metadata:
        generated = replay(reference)
        actual = generated["recipe"]["family"]
        require(family in (None, actual) and actual in TRANSFER, "Use the declared transfer recipe")
        family = actual
    else:
        family = "programme" if family is None else family
        require(family in ("programme", "noise", "log_sweep"), "MLS requires its verified recipe")
    if time_reference is not None:
        label(time_reference, "time reference")
        if any(source.get("metadata", {}).get("phase_measured") is False for source in (ref, mic)):
            time_reference = None
    if time_reference is not None:
        for source in (ref, mic):
            meta = source.get("metadata", {})
            require(not meta.get("peak_centered") and meta.get("time_reference") in (None, time_reference),
                    "Incompatible time reference or independent centering")
        start_x = ref.get("metadata", {}).get("time_origin_s")
        start_y = mic.get("metadata", {}).get("time_origin_s")
        if start_x is not None and start_y is not None:
            require(start_x == start_y, "Pair selections must have aligned physical time origins")
    require(type(independent) is bool, "Declare independent observations explicitly")
    number(min_excitation_fs, "excitation floor", 1e-100, 1)
    spans = _windows(len(x), generated, window_frames)
    n = spans[0][1] - spans[0][0]
    conditions = snapshot(repeat_conditions)
    if conditions is not None:
        require(isinstance(conditions, list) and len(conditions) == len(spans) and
                all(isinstance(c, dict) and c for c in conditions), "Supply conditions for every repeat")
        for condition in conditions:
            require(condition.get("rate_hz", rate) == rate, "Repeat rate differs from recording")
            _metadata({"rate_hz": rate, **condition})
    comparable = bool(conditions) and all(encode(c) == encode(conditions[0]) for c in conditions)
    # Changed windows are excluded below. Preserve the actual retained
    # position and timing even when the caller supplied plain sample arrays.
    facts = _conditions(mic, conditions[0] if conditions else None)
    require(facts.get("time_reference") in (None, time_reference) or time_reference is None,
            "Repeated window has a different time reference")
    reference_meta = ref.get("metadata", {})
    reasons = []
    taps = set()
    for side in (reference_meta, mic.get("metadata", {}), facts):
        reason = _spectral_limit(side)
        if reason:
            reasons.append(reason)
        elif tap := _reference_tap(side):
            taps.add(label(tap, "reference tap"))
    if len(taps) > 1:
        reasons.append("Changed reference tap")
    elif taps and "reference_tap" in reference_meta and "timing" not in facts:
        facts.setdefault("reference_tap", reference_meta["reference_tap"])
    if "timing" in reference_meta:
        if "timing" in facts:
            reasons.extend(_reference_differences(reference_meta["timing"], facts["timing"]))
        else:
            facts["timing"] = reference_meta["timing"]
    if reference_meta.get("moving"):
        facts["moving"] = True
    if reasons:
        time_reference = None
    timing_limits = list(dict.fromkeys(reasons))
    selected = band([0, rate / 2] if band_hz is None else band_hz, rate)
    hz = np.arange(n // 2 + 1) * (rate / n)
    if not n % 2:
        hz[-1] = rate / 2
    chosen = (hz >= selected[0]) & (hz <= selected[1])
    require(chosen.any(), "No frequency bins in requested band")
    segments = _joint(hz, ref, mic, conditions=facts)
    excited = chosen & (segments >= 0)
    if family == "log_sweep":
        if generated:
            f0, f1 = sorted(generated["recipe"]["frequencies_hz"])
        else:
            require(band_hz is not None, "Supply the swept frequency range for a recorded sweep")
            f0, f1 = selected
        excited &= (hz >= f0) & (hz <= f1)
    taper = np.hanning(n + 1)[:-1] if family in ("noise", "programme") else np.ones(n)
    window = "periodic Hann" if family in ("noise", "programme") else "rectangular"
    normalization = taper.sum()
    count = np.zeros(len(hz), dtype=np.int64)
    px, py, max_x, max_y, log_mean, log_m2 = np.zeros((6, len(hz)))
    cross = np.zeros(len(hz), dtype=complex)
    logs = np.zeros_like(count)
    # Keep linear extrema independently of the H1 average. A mean and SD
    # cannot recover a worst-case unchanged repeat range.
    limits = None
    if len(spans) > 1:
        limits = np.full(len(hz), np.inf), np.zeros(len(hz))
        if time_reference:
            angles = np.zeros((3, len(hz)))
            steps = np.zeros((3, len(hz)-1))
            angles[0] = steps[0] = np.nan
            contiguous = np.diff(segments) == 0
    observed = set()
    rows = []
    for index, (start, stop) in enumerate(spans):
        a, b = x[start:stop], y[start:stop]
        signature = fingerprint([sample_digest(a), sample_digest(b)])
        row = dict(index=index, frames=[start, stop], pair_sha256=signature,
                   condition=conditions[index] if conditions else None,
                   duplicate=signature in observed, clipped=bool(np.max(np.abs(b)) >= 1))
        rows.append(row)
        if conditions and encode(conditions[index]) != encode(conditions[0]):
            row["excluded"] = "Repeat conditions changed"
            continue
        if row["duplicate"]:
            row["excluded"] = "Duplicate paired samples"
            continue
        observed.add(signature)
        fx = np.fft.rfft(a * taper) / normalization
        fy = np.fft.rfft(b * taper) / normalization
        # A periodic MLS has known, weak DC. Do not lose that bin in exact inversion.
        floor = max(min_excitation_fs, 0 if family == "mls" else np.max(abs(fx)) * 1e-4)
        use = excited & (abs(fx) >= floor)
        row.update(usable_bins=int(use.sum()), excitation_floor_fs=float(floor))
        count += use
        if limits is not None:
            low, high = limits
            gain = abs(fy[use]) / abs(fx[use])
            low[use] = np.minimum(low[use], gain)
            high[use] = np.maximum(high[use], gain)
        ax = np.where(use, abs(fx)**2, 0)
        by = np.where(use, abs(fy)**2, 0)
        xy = np.where(use, fx.conj() * fy, 0)
        if limits is not None and time_reference:
            # H1 can hide a contrary low-energy window. Compute each phase
            # increment within the same window and uninterrupted support.
            angle = np.angle(xy)
            _extend_phase(angles, angle, use)
            adjacent = use[:-1] & use[1:] & contiguous
            _extend_phase(steps, _wrapped(np.diff(angle)), adjacent)
        px += ax
        py += by
        cross += xy
        max_x = np.maximum(max_x, ax)
        max_y = np.maximum(max_y, by)
        logarithmic = use & (abs(fy) > 0)
        logs += logarithmic
        mag = 20 * (np.log10(abs(fy[logarithmic])) - np.log10(abs(fx[logarithmic])))
        delta = mag - log_mean[logarithmic]
        log_mean[logarithmic] += delta / logs[logarithmic]
        log_m2[logarithmic] += delta * (mag - log_mean[logarithmic])

    require(np.isfinite(px).all() and np.isfinite(py).all() and np.isfinite(cross).all(),
            "Nonfinite spectral powers")
    valid = (count > 0) & (px > 0)
    z = np.zeros_like(cross)
    if time_reference:
        # H1 is averaged cross power divided by averaged input power. For a
        # single sweep this is spectral deconvolution. For the MLS it divides
        # circular cross-correlation by its known autocorrelation spectrum.
        z[valid] = cross[valid] / px[valid]
    else:
        z[valid] = np.sqrt(py[valid] / px[valid])
    if family == "mls":
        method = "periodic MLS correlation, autocorrelation removed"
    elif family == "log_sweep":
        method = "sweep inversion, H1 over distinct repeats"
    else:
        method = "H1, mean cross power over mean reference power"
    if not time_reference:
        method = "RMS spectral ratio only, no synchronized phase"
    scatter_ok = independent & comparable & (logs >= 2) & (logs == count)
    scatter = np.sqrt(np.maximum(log_m2, 0) / np.maximum(1, logs - 1))
    # Eight distinct pairs and no single-window majority in either power
    # keep coherence independent of the ability to invert one valid sweep.
    coherence_ok = (independent & bool(time_reference) & (count >= 8) & (py > 0)
                    & (2 * max_x <= px) & (2 * max_y <= py))
    denominator = np.sqrt(px) * np.sqrt(py)
    coherence = np.zeros_like(px)
    coherence[coherence_ok] = np.minimum(1, (abs(cross[coherence_ok]) / denominator[coherence_ok])**2)
    require(np.isfinite(z).all() and np.isfinite(coherence).all(), "Unrepresentable transfer")
    rms = np.sqrt(px / np.maximum(count, 1))
    rms[1:(-1 if n % 2 == 0 else None)] *= math.sqrt(2)
    grid = dict(bin_hz=rate / n, first_bin=int(np.flatnonzero(chosen)[0]), dft_frames=n)
    info = dict(schema="acoustic-transfer/1", rate_hz=rate, family=family, method=method,
                versions=method_versions(5), window=window, band_hz=selected, hz_grid=grid,
                conditions=facts, timing_limits=timing_limits,
                reference=ref, measured=mic, time_reference=time_reference, observations=rows,
                independent=independent, comparable_conditions=comparable,
                min_excitation_fs=min_excitation_fs, unused_tail_frames=len(x)-spans[-1][1],
                coherence_minimum_independent=8, phase_available=bool(time_reference and valid.any()),
                transfer=_support(valid[chosen], "Outside joint support or excitation, silent or weak reference"),
                repeat_sd_db=_support(scatter_ok[chosen], "Need independent nonzero unchanged repeats"),
                coherence=_support(coherence_ok[chosen], "Need synchronized independent, balanced observations"))
    selected_hz = hz[chosen]
    info["supported_hz"] = _ranges(valid[chosen], selected_hz, segments[chosen])
    phases = increments = None
    if limits is not None:
        low, high = limits
        low[~valid] = 0
        require(np.isfinite(low).all() and np.isfinite(high).all(), "Unrepresentable window gain")
        limits = low[chosen], high[chosen]
        info["window_gain_bounds"] = [sample_digest(series) for series in limits]
        if time_reference:
            phases = _phase_bounds(angles, chosen)
            increments = _phase_bounds(steps, chosen[:-1] & chosen[1:])
    impulse, reason = _impulse(z, valid, n, info)
    info["impulse"] = dict(available=impulse is not None, reason=reason,
                           circular_frames=n, band_limited=not bool(valid.all()))
    result = Transfer(info, selected_hz, np.ma.array(z[chosen], mask=~valid[chosen]),
                      np.ma.array(scatter[chosen], mask=~scatter_ok[chosen]),
                      np.ma.array(coherence[chosen], mask=~coherence_ok[chosen]),
                      count[chosen], rms[chosen], impulse, limits, phases, increments)
    info["measurement_id"] = result._identity()
    return result


def moving_average(measured, rate_hz, *, window_frames, position_notes=None):
    """Power-average complete, nonoverlapping apertures for a tonal trend only."""
    rate = integer(rate_hz, "rate_hz", 1)
    data, source = _input(measured, rate)
    n = integer(window_frames, "window_frames", 4, len(data))
    count, unused = divmod(len(data), n)
    require(count >= 2, "A moving average needs at least two complete windows")
    taper = np.hanning(n+1)[:-1]
    total = np.zeros(n // 2 + 1)
    for i in range(count):
        total += abs(np.fft.rfft(data[i*n:(i+1)*n] * taper))**2
    amplitude = np.sqrt(total / count) / taper.sum()
    amplitude[1:(-1 if n % 2 == 0 else None)] *= 2
    hz = np.arange(len(amplitude)) * (rate / n)
    if not n % 2:
        hz[-1] = rate / 2
    # The result is a digital line magnitude, not a transfer relative to an
    # unknown source. A linear FS reference is carried in the metadata.
    meta = dict(rate_hz=rate, level_reference="1 FS peak", phase_measured=False,
                window="periodic Hann", moving=True, position_notes=position_notes)
    result = dict(op="moving magnitude average", method="power average of line amplitudes",
                  window_frames=n, count=count, unused_tail_frames=unused, input=source,
                  limitation="Tonal trend only. No fixed position, phase or coherent summation")
    if isinstance(measured, AcousticData) and "supported_hz" in measured.metadata:
        keep = measured.supported_bins(hz)
        require(keep.any(), "No moving-average bins inside recording support")
        meta["supported_hz"] = measured.metadata["supported_hz"]
        hz, amplitude = hz[keep], amplitude[keep]
    return AcousticData("response", ["hz", "amplitude"], np.column_stack((hz, amplitude)),
                        source=result, metadata=meta)
