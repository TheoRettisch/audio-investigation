"""Indexed harmonic, intermodulation, level and transient measurements."""

import math

import numpy as np

from ._common import db, number, require
from .excitation import NONLINEAR, _tone_bin, replay
from .measurements import _input, _joint


def _lines(samples):
    amplitudes = np.abs(np.fft.rfft(samples)) / len(samples)
    amplitudes[1:(-1 if len(samples) % 2 == 0 else None)] *= 2
    require(np.isfinite(amplitudes).all(), "Nonfinite spectral amplitudes")
    return amplitudes


def _rms(x):
    return float(np.hypot.reduce(x)) / math.sqrt(len(x)) if len(x) else None


def _burst(x, tail, start):
    magnitude = np.abs(x)
    peak = float(np.max(magnitude))
    above = np.flatnonzero(magnitude >= peak / 10) if peak else []
    width = max(1, len(x) // 4)
    return dict(peak_fs=peak, peak_frame=start + int(np.argmax(magnitude)) if peak else None,
                tenth_peak_frame=start + int(above[0]) if len(above) else None,
                edge_frames=width, attack_rms_fs=_rms(x[:width]), end_rms_fs=_rms(x[-width:]),
                tail_rms_fs=_rms(tail))


def _products(row, x, y, clean, rate, floor, segments):
    source, measured, control = map(_lines, (x, y, clean))
    carriers = []
    occupied = {p["bin"] for p in row["products"]}
    for hz in row["frequencies_hz"]:
        k = _tone_bin(hz, rate, len(x))
        occupied.add(k)
        signal = float(measured[k])
        nominal = float(source[k])
        baseline = float(control[k])
        gain = db(signal / nominal) if segments[k] >= 0 and nominal > floor and signal > floor else None
        control_gain = db(baseline / nominal) if segments[k] >= 0 and nominal > floor and baseline > floor else None
        carriers.append(dict(hz=hz, source_fs=nominal, measured_fs=signal, control_fs=baseline,
                             gain_db=gain, control_gain_db=control_gain))
    excited = all(c["gain_db"] is not None and c["control_gain_db"] is not None for c in carriers)
    products = []
    for product in row["products"]:
        if not product["supported"]:
            products.append(dict(product, status="excluded"))
            continue
        k = product["bin"]
        if segments[k] < 0:
            products.append(dict(product, supported=False, status="excluded",
                                 reason="Outside joint recording support"))
            continue
        neighbours = [i for i in range(max(0, k-3), min(len(measured), k+4))
                      if i not in occupied and segments[i] == segments[k]]
        # Include measured local spill, known source leakage and the matched clean
        # line. A visible line is evidence of a component, not its physical cause.
        nearby = max((float(measured[i]) for i in neighbours), default=None)
        threshold = max(floor, float(source[k]), float(control[k]), nearby or 0)
        observed = float(measured[k])
        reason = None
        if not excited:
            reason = "Fundamental unresolved in test or control"
        elif not neighbours:
            reason = "No local background bins"
        elif observed <= 2 * threshold:
            reason = "Below twice the leakage, control or noise bound"
        products.append(dict(product, measured_fs=observed, control_fs=float(control[k]),
                             input_fs=float(source[k]), neighbour_peak_fs=nearby,
                             floor_fs=threshold, reason=reason,
                             status="resolved_line" if reason is None else "unresolved"))
    return dict(fundamentals=carriers, products=products, measured_dc_fs=float(np.mean(y)),
                control_dc_fs=float(np.mean(clean)), bin_hz=rate / len(y))


def characterize(excitation, measured, *, clean=None, floor_fs=1e-10, compression_db=0.5):
    """Compare matched rectangular steps against a supplied or digital dry control."""
    number(floor_fs, "product floor", 1e-100, 1)
    number(compression_db, "compression threshold", 1e-12, 1000)
    meta = replay(excitation)
    family = meta["recipe"]["family"]
    require(family in NONLINEAR, "Use a stepped, tone, burst or level excitation")
    rate = excitation.rate_hz
    x = excitation.samples
    y, mic = _input(measured, rate)
    c, control = _input(excitation if clean is None else clean, rate)
    require(len(x) == len(y) == len(c), "Match excitation, response, control and tail bounds")
    results = []
    first_gain = {}
    if family != "burst":
        n = meta["recipe"]["frames"]
        grid = np.arange(n//2+1) * (rate / n)
        if not n % 2:
            grid[-1] = rate / 2
        segments = _joint(grid, excitation.summary(), mic, control)
    for step in meta["windows"]:
        start, stop, end = step["start_frame"], step["stop_frame"], step["tail_stop_frame"]
        row = dict(repeat=step["repeat"], frames=[start, stop], tail_frames=[stop, end],
                   input_peak_fs=step["peak_fs"], input_rms_fs=step["rms_fs"],
                   observed_rms_fs=_rms(y[start:stop]), full_scale_reached=bool(np.max(abs(y[start:end])) >= 1))
        if family == "burst":
            row.update(measured=_burst(y[start:stop], y[stop:end], start),
                       control=_burst(c[start:stop], c[stop:end], start))
        else:
            row.update(_products(step, x[start:stop], y[start:stop], c[start:stop], rate, floor_fs, segments))
            if family == "level_sweep":
                carrier = row["fundamentals"][0]
                gain, base = carrier["gain_db"], carrier["control_gain_db"]
                deviation = gain - base if gain is not None and base is not None else None
                reference = first_gain.setdefault(step["repeat"], deviation)
                if deviation is None or reference is None:
                    row.update(change_db=None, level_effect="unresolved")
                else:
                    change = deviation - reference
                    effect = ("compression" if change <= -compression_db else
                              "expansion" if change >= compression_db else "within bound")
                    row.update(change_db=change, level_effect=effect)
        results.append(row)
    return dict(schema="acoustic-products/1", recipe_id=meta["recipe_id"], family=family,
                excitation=excitation.summary(), measured=mic, control=control, rate_hz=rate,
                control_type="digital dry" if clean is None else "matched recording",
                window="recipe frames, rectangular, aligned to supplied sources", floor_fs=floor_fs,
                compression_db=compression_db, windows=results)
