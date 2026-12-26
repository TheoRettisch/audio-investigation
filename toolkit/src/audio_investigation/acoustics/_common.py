"""Validation shared by the independent offline acoustic operations."""

from fractions import Fraction
from hashlib import sha256
import json
import math

import numpy as np

from .._formats import AudioError
from .._record_json import encode


def require(condition, message):
    if not condition:
        raise AudioError("invalid_acoustics", message)


def number(value, name, minimum=-math.inf, maximum=math.inf):
    require(type(value) in (float, int) and -1e308 <= value <= 1e308
            and minimum <= value <= maximum, f"Invalid {name}: {value!r}")
    return value


def integer(value, name, minimum=0, maximum=2**63 - 1):
    require(type(value) is int and minimum <= value <= maximum,
            f"Supply an integer {name} between {minimum} and {maximum}")
    return value


def label(value, name):
    require(isinstance(value, str) and value.strip(), f"Supply a nonempty {name}")
    return value


def band(value, rate_hz=None):
    require(isinstance(value, (tuple, list)) and len(value) == 2, "Supply two band edges in Hz")
    lo = number(value[0], "lower frequency", 0)
    hi = number(value[1], "upper frequency", lo, rate_hz / 2 if rate_hz else math.inf)
    return [lo, hi]


def within_distance(left, right, *tolerances):
    """Closed distance check in the decimal coordinates of the saved records."""
    distance, limit = math.dist(left, right), math.fsum(tolerances)
    # Most pairs are clearly distinct. Near a rounding boundary compare
    # squared distances exactly, so translating two points cannot change a
    # touching pair into a fresh holdout or reject a valid endpoint.
    scale = max(map(abs, (*left, *right, limit)))
    if abs(distance - limit) > 8 * math.ulp(scale):
        return distance < limit
    squared = sum((Fraction(str(a)) - Fraction(str(b))) ** 2 for a, b in zip(left, right, strict=True))
    return squared <= sum(Fraction(str(v)) for v in tolerances) ** 2


def vector(values, name="samples"):
    try:
        data = np.asarray(values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AudioError("invalid_acoustics", f"Invalid {name}") from exc
    require(data.ndim == 1 and len(data) and data.dtype.kind in "fiu",
            f"Supply a nonempty vector of real {name}")
    data = data.astype(np.float64, copy=False)
    require(np.isfinite(data).all(), f"Nonfinite {name}")
    return data


def sample_digest(values):
    """Digest of mono binary64 little-endian samples, independent of container."""
    return sha256(np.asarray(values, dtype="<f8").tobytes()).hexdigest()


def snapshot(value):
    """Detach caller-owned JSON, rejecting nonfinite values and non-JSON types."""
    return json.loads(encode(value))


def db(value):
    """Amplitude dB. The caller retains zero in linear units."""
    return 20 * math.log10(value) if value > 0 else None


def phase_floor(peak):
    """Absolute and relative numerical screen for phase near spectral cancellation."""
    return max(1e-14, float(peak) * 1e-8)
