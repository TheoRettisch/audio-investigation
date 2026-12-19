"""Paired periodic-Hann analysis on each unscaled timing basis."""

from collections import Counter
from fractions import Fraction
import hashlib
import math

import numpy as np

from ._comparison_grid import paired_blocks
from ._correction import TimingMap, corrected_grids
from ._spectral import WindowGrid


PHASE_REVISION = 2
_MIN_DISTINCT = 8
_GATE = Fraction(4, 5)
_WEIGHTS = ("a_power", "b_power", "cross_magnitude")
_PREVIEW = 10


def phase_criteria():
    return {
        "provisional": True, "exclude_dc_and_nyquist": True,
        "minimum_distinct": _MIN_DISTINCT, "minimum_coherence_for_phase": float(_GATE),
        "excitation": "power > 1e-8 times each side's strongest usable positive bin",
        "minimum_joint_share": .9, "maximum_fingerprint_share": .5,
        "fingerprint": "SHA-256 of ordered unscaled paired binary64 arrays, without location",
    }


class _Windows:
    def __init__(self, grids, support, settings):
        self.grids = grids
        self.rate = grids[0].rate
        self.lag = support.get("lag_frames", 0)
        self.start, end = support["a"]["paired_grid_frames"]
        self.n = min(settings["window_frames"].values())
        self.count, self.tail = divmod(end - self.start, self.n)
        self.spacing = WindowGrid.bin_center(1, self.rate, self.n)
        low, high = (Fraction(str(x)) for x in settings["band_hz"])
        self.first = math.ceil(low / self.spacing)
        self.stop = math.floor(high / self.spacing) + 1
        self.limit = Fraction(self.rate, 2)
        if "model" in support:
            clock = TimingMap.from_summary(support["model"])
            self.limit *= min(1, clock.ratio) * Fraction(85, 100)
        elif grids[0].kernel is not None:
            self.limit *= Fraction(9, 10)
        self.last_usable = min((self.n - 1) // 2, math.floor(self.limit / self.spacing))

    def interval(self, index, length=1):
        first = self.start + index * self.n
        end = first + length * self.n
        return {
            "index": index, "a_grid_frames": [first, end],
            "a": self.grids[0].interval(first, end),
            "b": self.grids[1].interval(first + self.lag, end + self.lag),
        }

    def summary(self):
        return {
            "rate_hz": self.rate, "usable_passband_max_hz": float(self.limit),
            "first_grid_frame": self.start, "window_frames": self.n,
            "hop_frames": self.n, "fft_frames": self.n, "window_seconds": self.n / self.rate,
            "window_count": self.count, "unexamined_tail_frames": self.tail,
            "examined": self.interval(0, self.count) if self.count else None,
            "first_window": self.interval(0) if self.count else None,
            "bin_spacing_hz_ratio": self.spacing.as_integer_ratio(),
            "main_lobe_width_hz": float(4 * self.spacing),
            "bin_count": self.stop - self.first,
        }

    def spectra(self, columns):
        """One paired buffer per window. Extended precision keeps common scales across both passes."""
        from scipy.fft import rfft

        taper = np.hanning(self.n + 1)[:-1]
        samples = np.empty((2, self.n))
        for index in range(self.count):
            first = self.start + index * self.n
            filled = 0
            for x, y in paired_blocks(*self.grids, first, first + self.n, self.lag):
                samples[0, filled:filled + len(x)] = x[:, columns[0]]
                samples[1, filled:filled + len(x)] = y[:, columns[1]]
                filled += len(x)
            identity = hashlib.sha256(samples).hexdigest().encode()
            centered = samples.astype(np.longdouble)
            # Remove a common origin first so even nonzero constants become
            # exact zeros and cannot excite the first bin through the taper.
            centered -= centered[:, :1]
            centered -= centered.mean(axis=1, keepdims=True)
            transform = rfft(centered * taper)
            power = np.abs(transform) ** 2
            strongest = power[:, 1:self.last_usable + 1].max(axis=1, initial=0)
            x, y = transform[:, self.first:self.stop]
            p, q = power[:, self.first:self.stop]
            cross = x.conj() * y
            weights = np.array([p, q, np.abs(cross)])
            eligible = (p * 10**8 > strongest[0]) & (q * 10**8 > strongest[1])
            bins = np.arange(self.first, self.stop)
            eligible &= (bins > 0) & (bins <= self.last_usable)
            yield index, identity, (x, y), cross, weights, eligible


class _PhaseCheck:
    """Recheck a close decision exactly from the FFT coefficients during replay."""

    def __init__(self):
        self.p = self.q = self.real = self.imag = 0

    def add(self, x, y):
        a, b, c, d = (Fraction(*v.as_integer_ratio()) for v in (x.real, x.imag, y.real, y.imag))
        self.p += a * a + b * b
        self.q += c * c + d * d
        self.real += a * c + b * d
        self.imag += a * d - b * c

    def below_gate(self):
        return self.real ** 2 + self.imag ** 2 < _GATE * self.p * self.q


class _Aggregate:
    """Bound distinct identities per bin and find possible weighted majorities."""

    def __init__(self, size):
        self.cross = np.zeros(size, dtype=np.clongdouble)
        self.total = np.zeros((3, size), dtype=np.longdouble)
        self.joint = np.zeros_like(self.total)
        self.count = np.zeros(size, dtype=int)
        self.distinct = np.zeros(size, dtype=int)
        self.seen = np.zeros((_MIN_DISTINCT, size), dtype="S64")
        self.candidate = np.zeros((3, size), dtype="S64")
        self.balance = np.zeros_like(self.total)

    def add(self, identity, cross, weights, eligible):
        self.cross += cross
        self.total += weights
        self.count += eligible
        pending = eligible & (self.distinct < _MIN_DISTINCT)
        if pending.any():
            fresh = pending & ~(self.seen == identity).any(axis=0)
            self.seen[self.distinct[fresh], fresh] = identity
            self.distinct += fresh
        active = weights * eligible
        self.joint += active
        # Cancel equal weight of unlike identities. Any strict majority
        # must survive. Replay verifies the actual share, including repeats.
        self.balance += np.where(self.candidate == identity, active, -active)
        replace = self.balance < 0
        self.candidate[replace] = identity
        np.abs(self.balance, out=self.balance)

    def verify(self, windows, columns):
        # Compare before division or conversion to binary64. The proximity
        # test only selects bins for exact replay, never relaxes the gate.
        left = _GATE.denominator * np.abs(self.cross) ** 2
        right = _GATE.numerator * self.total[0] * self.total[1]
        self.below_gate = left < right
        close = (self.distinct >= _MIN_DISTINCT) & (np.abs(left - right) <= 1e-12 * right)
        checks = {j: _PhaseCheck() for j in np.flatnonzero(close)}
        self.verified = np.zeros_like(self.total)
        self.excluded = np.zeros_like(self.total)
        self.others = np.zeros_like(self.total)
        self.first = np.full(self.total.shape, -1, dtype=int)
        self.angle = np.angle(self.cross, deg=True)
        self.departure = np.full_like(self.angle, -1.0)
        self.location = np.zeros(self.angle.shape, dtype=int)
        for index, identity, (x, y), cross, weights, eligible in windows.spectra(columns):
            for j, check in checks.items():
                check.add(x[j], y[j])
            matches = (self.candidate == identity) & eligible
            self.verified += weights * matches
            self.excluded += weights * ~eligible
            self.others += weights * (eligible & ~matches)
            self.first[matches & (self.first < 0)] = index
            distance = np.abs((np.angle(cross, deg=True) - self.angle + 180) % 360 - 180)
            update = eligible & (distance > self.departure)
            self.departure[update] = distance[update]
            self.location[update] = index
        for j, check in checks.items():
            self.below_gate[j] = check.below_gate()

    def contributions(self, windows, j):
        shares, dominant, failures = {}, {}, []
        for i, key in enumerate(_WEIGHTS):
            total, joint, candidate = self.total[i, j], self.joint[i, j], self.verified[i, j]
            shares[key] = float(joint / total) if total else None
            if not total:
                failures.append(f"zero_{key}")
            # Compare independently accumulated complements from replay.
            # No rounding of shares or subtraction of nearly equal totals.
            elif joint < 9 * self.excluded[i, j]:
                failures.append(f"insufficient_joint_{key}")
            if candidate > self.others[i, j]:
                dominant[key] = {
                    "share": float(candidate / joint),
                    "fingerprint": self.candidate[i, j].decode(),
                    "first_window": windows.interval(int(self.first[i, j])),
                }
                failures.append(f"dominant_{key}")
        return {"joint_shares": shares, "dominant": dominant}, failures

    def bin(self, windows, j):
        k = windows.first + j
        hz = windows.spacing * k
        joint = int(self.count[j])
        record = {
            "bin": k, "frequency_hz": float(hz), "frequency_hz_ratio": hz.as_integer_ratio(),
            "degrees_per_frame_error": float(360 * hz / windows.rate),
            "jointly_excited": joint, "excluded_windows": windows.count - joint,
            "distinct_up_to_minimum": int(self.distinct[j]),
            "coherence": None, "phase_degrees": None, "maximum_departure": None,
        }
        contribution, failures = self.contributions(windows, j)
        reasons = []
        if not 0 < k <= windows.last_usable:
            reasons.append("dc_or_nyquist" if k == 0 or 2 * k == windows.n else "outside_passband")
        if not joint:
            reasons.append("no_joint_excitation")
        if self.distinct[j] < _MIN_DISTINCT:
            reasons.append("insufficient_distinct_windows")
        else:
            p, q = self.total[:2, j]
            coherence = abs(self.cross[j]) ** 2 / (p * q)
            if not np.isfinite(coherence) or coherence > 1 + 1e-12:
                raise ArithmeticError("invalid magnitude-squared coherence")
            coherence = min(coherence, 1)
            if failures:
                record["diagnostic_coherence"] = float(coherence)
            else:
                record["coherence"] = float(coherence)
                if self.below_gate[j]:
                    reasons.append("low_coherence")
                else:
                    angle = float(self.angle[j])
                    record["phase_degrees"] = 180.0 if angle == -180 else angle
                    record["maximum_departure"] = {
                        "degrees": float(self.departure[j]),
                        "window": windows.interval(int(self.location[j])),
                        "examined_windows": joint, "excluded_windows": windows.count - joint,
                        "unexamined_tail_frames": windows.tail,
                    }
        status = "unavailable" if record["coherence"] is None else (
            "coherence_only" if record["phase_degrees"] is None else "measured")
        return {**record, **contribution, "status": status, "reasons": reasons + failures}


def _pair(windows, basis, indices, details):
    result = {"source_indices": indices, "bins": []}
    size = windows.stop - windows.first
    if not windows.count or not size:
        reason = "insufficient_frames" if not windows.count else "no_bin_centers"
        return {**result, "status": "unavailable", "reason": reason, "omitted_bins": 0}
    columns = [grid.selection.channels.index(i) for grid, i in zip(windows.grids, indices)]
    aggregate = _Aggregate(size)
    for _, identity, _, cross, weights, eligible in windows.spectra(columns):
        aggregate.add(identity, cross, weights, eligible)
    aggregate.verify(windows, columns)
    counts = Counter()
    for j in range(size):
        record = aggregate.bin(windows, j)
        counts[record["status"]] += 1
        if j < _PREVIEW:
            result["bins"].append(record)
        if details:
            details.record({"type": "phase_bin", "basis": basis, "source_indices": indices, **record})
    return {
        **result, "status": "completed", "status_counts": counts,
        "omitted_bins": size - len(result["bins"]),
    }


def phase_basis(windows, name, view, timing):
    support = view["support"]
    shifted = name in ("aligned", "corrected")
    basis = {
        "support": windows.summary(),
        "timing": view["operations"][0]["basis"] if shifted else "selection_starts",
    }
    if shifted and timing["status"] == "supported":
        basis.update(reference=timing["reference"], resolution_frames=timing["resolution_frames"],
                     transfer_assumptions=timing["limitations"])
        if name == "corrected":
            basis.update(model=timing["applied_model"],
                         rms_scatter_frames=timing["fit"]["rms_residual_frames"])
    if "lag_frames" in support:
        basis["lag_frames"] = support["lag_frames"]
    return basis


def phase_comparison(grids, parent, views, settings, timing, details):
    if grids is None:
        return {"status": "unavailable", "reason": views.get("common_rate_reason", "rate_mismatch")}
    bases = {}
    for name in (parent, "aligned", "corrected"):
        view = views.get(name)
        if not view:
            continue
        if not view["pairs"]:
            bases[name] = {"status": "unavailable", "reason": view["pairs_reason"]}
            continue
        support = view["support"]
        readers = grids
        if name == "corrected":
            readers = corrected_grids(grids, TimingMap.from_summary(support["model"]))
        windows = _Windows(readers, support, settings)
        bases[name] = {
            **phase_basis(windows, name, view, timing),
            "pairs": [_pair(windows, name, pair["source_indices"], details) for pair in settings["pairs"]],
        }
    return {"bases": bases, **phase_metadata()}


def phase_metadata():
    return {
        "status": "completed", "revision": PHASE_REVISION,
        "method": "Mean removal, periodic Hann, disjoint complete windows, natural FFT. "
                  "C = sum(conj(A) B), coherence = |C|² / (sum |A|² sum |B|²) over all windows. "
                  "Phase is arg(C) in degrees (-180,180], B relative to A.",
        "criteria": phase_criteria(),
        "limitations": [
            "Each basis assumes its own timing. Error e seconds rotates phase by 360 f e degrees. "
            "Without credible timing leave physical phase unresolved.",
            "Exact repeats count once toward replication. Distinct windows may be dependent. "
            "Coherence alone cannot establish synchrony, cause or audibility.",
            "Departure compares jointly excited windows to the aggregate. Finer variation, "
            "excluded windows and continuous stability remain unresolved.",
        ],
    }
