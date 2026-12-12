"""Programme power weights and native-rate K-weighting."""

from collections.abc import Sequence
from numbers import Integral, Real

import numpy as np

from ._formats import AudioError


def _assignments(pairs, channels):
    remaining = set(channels)
    assigned = {}
    try:
        for pair in pairs:
            if not isinstance(pair, (Sequence, np.ndarray)) or isinstance(pair, (bytes, bytearray)):
                raise TypeError
            index, weight = pair
            if not isinstance(index, Integral) or isinstance(index, bool):
                raise AudioError("invalid_analysis", "Loudness indices must be integers")
            index = int(index)
            if index not in remaining:
                raise AudioError(
                    "invalid_analysis", f"Repeated or unselected loudness index {index}"
                )
            if (
                not isinstance(weight, Real) or isinstance(weight, bool)
                or float(weight) not in (0, 1, 1.41)
            ):
                raise AudioError(
                    "invalid_analysis", f"Use power weight 0, 1 or 1.41 for channel {index}"
                )
            assigned[index] = float(weight)
            remaining.remove(index)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AudioError(
            "invalid_analysis", "Supply loudness_weights as (source index, power weight) pairs"
        ) from exc
    if remaining:
        raise AudioError("invalid_analysis", f"Missing loudness weights for {sorted(remaining)}")
    return assigned


def _position(role, source_channels, both_sides):
    if role is None:
        if source_channels == 1:
            return 1.0, "assumed_mono"
        if source_channels == 2:
            return 1.0, "assumed_stereo"
        return None, "unknown_role"
    if role == "low_frequency":
        return 0.0, "declared_lfe"
    if role in ("side_left", "side_right"):
        return 1.41, "assumed_side_surround"
    if role in ("back_left", "back_right"):
        if both_sides:
            return 1.0, "assumed_distinct_rear"
        return None, "ambiguous_back"
    # The remaining supported WAVE positions are fronts, back centre and tops.
    return 1.0, "nominal_position"


def programme_channels(selection, pairs):
    roles = selection.metadata.channel_roles
    both_sides = "side_left" in roles and "side_right" in roles
    assigned = _assignments(pairs, selection.channels) if pairs is not None else None
    channels = []
    for index in selection.channels:
        role = roles[index]
        weight, basis = _position(role, len(roles), both_sides)
        if assigned is not None:
            allowed = (1, 1.41) if weight is None else (weight,)
            if role is not None and assigned[index] not in allowed:
                raise AudioError(
                    "invalid_analysis", f"Loudness weight conflicts with channel {index} ({role})"
                )
            weight, basis = assigned[index], "caller"
        channels.append({
            "source_index": index,
            "role": role,
            "power_weight": weight,
            "basis": basis,
            "excluded": weight == 0,
        })
    return channels


# ITU-R BS.1770-5 Annex 1, Tables 1 and 2. Each row is b0,b1,b2,a0,a1,a2.
_K48 = np.array([
    [1.53512485958697, -2.69169618940638, 1.19839281085285,
     1.0, -1.69065929318241, 0.73248077421585],
    [1.0, -2.0, 1.0, 1.0, -1.99004745483398, 0.99007225036621],
])


def _gain997(sections, rate):
    delay = np.exp(-2j * np.pi * 997 / rate)
    terms = np.array([1, delay, delay**2])
    return abs(np.prod((sections[:, :3] @ terms) / (sections[:, 3:] @ terms)))


def k_sections(rate):
    sections = _K48.copy()
    if rate != 48000:
        # Map each conjugate pair separately. The second numerator already
        # has the required double zero at DC at every sampling rate.
        for polynomial in (sections[0, :3], sections[0, 3:], sections[1, 3:]):
            roots = np.roots(polynomial)
            polynomial[:] = np.poly(np.exp(np.log(roots) * (48000 / rate)))
        sections[0, :3] *= _gain997(_K48, 48000) / _gain997(sections, rate)

    if not np.isfinite(sections).all() or any(
        np.max(np.abs(np.roots(row[3:]))) >= 1 for row in sections
    ):
        raise ArithmeticError(f"Invalid or unstable K-weighting filter at {rate} Hz")
    return sections


class KFilter:
    def __init__(self, rate, channels):
        self.sections = k_sections(rate)
        self.state = np.zeros((len(self.sections), 2, channels))

    def update(self, samples):
        from scipy.signal import sosfilt

        weighted, self.state = sosfilt(self.sections, samples, axis=0, zi=self.state)
        if not np.isfinite(weighted).all() or not np.isfinite(self.state).all():
            raise ArithmeticError("Non-finite K-weighting output or state")
        return weighted
