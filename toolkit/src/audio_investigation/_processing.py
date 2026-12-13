"""Linear listening transforms on the selected source grid."""

from fractions import Fraction
import math
from numbers import Real

import numpy as np

from ._formats import AudioError


MAX_RATE_FACTOR = 4096
LOWPASS_ATTENUATION_DB = 90


def _finite(value, name):
    if isinstance(value, Real) and not isinstance(value, bool):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise AudioError("invalid_render", f"{name} must be a finite number")


def mix_operation(indices, roles, mix):
    """Describe the channel mapping without reading or transforming samples."""
    def contribution(index, weight):
        return {"source_channel": index, "role": roles[index], "weight": weight}

    if isinstance(mix, str):
        if mix == "keep":
            outputs = [[contribution(i, 1.0)] for i in indices]
            return {"op": "mix", "mode": mix, "outputs": outputs}
        if mix == "mono":
            weights = [1 / len(indices)] * len(indices)
        elif mix in ("mid", "side"):
            if len(indices) != 2:
                raise AudioError("invalid_render", f"Select exactly two channels for {mix}")
            weights = [0.5, 0.5 if mix == "mid" else -0.5]
        else:
            raise AudioError("invalid_render", "Choose keep, mono, mid, side or ordered weights")
    else:
        if (
            not isinstance(mix, (tuple, list, np.ndarray))
            or (isinstance(mix, np.ndarray) and mix.ndim != 1)
            or len(mix) != len(indices)
        ):
            raise AudioError("invalid_render", "Supply one weight per selected channel in order")
        weights = [_finite(w, "Mix weight") for w in mix]
        mix = "weighted"
    inputs = [contribution(i, w) for i, w in zip(indices, weights, strict=True)]
    return {"op": "mix", "mode": mix, "outputs": [inputs]}


def _mix(selection, mix):
    operation = mix_operation(selection.channels, selection.metadata.channel_roles, mix)
    if operation["mode"] == "keep":
        return selection.samples, operation
    weights = [entry["weight"] for entry in operation["outputs"][0]]
    with np.errstate(over="ignore", invalid="ignore"):
        samples = selection.samples @ np.array(weights)[:, None]
    if not np.isfinite(samples).all():
        raise AudioError("invalid_render", "Non-finite mix. Reduce the channel weights")
    return samples, operation


def _translate(samples, rate, band, shift, passband, cue):
    from scipy import signal

    if not isinstance(band, (tuple, list)) or len(band) != 2:
        raise AudioError("invalid_render", "Supply the lower and upper source band edges in Hz")
    low, high = (_finite(edge, "Band edge") for edge in band)
    transition = rate / 200
    if not (
        transition < low < high < rate / 2 - transition
        and transition < low + shift < high + shift < passband - transition
    ):
        raise AudioError(
            "invalid_render",
            f"Allow {transition:g} Hz transitions inside (0, {rate / 2:g}) Hz at input "
            f"and (0, {passband:g}) Hz after translation",
        )
    if cue is not None and not low <= cue <= high:
        raise AudioError("invalid_render", "Cue must lie in the isolated source band")

    taps, beta = signal.kaiserord(90, 2 * transition / rate)
    delay = taps // 2
    cutoff = (high - low + transition) / 2
    prototype = signal.firwin(2 * delay + 1, cutoff, window=("kaiser", beta), fs=rate)
    # Modulate the centered prototype to retain only the positive band.
    # Double its amplitude before taking the real part to restore both halves.
    offsets = np.arange(-delay, delay + 1)
    kernel = 2 * prototype * np.exp(1j * np.pi * (low + high) / rate * offsets)
    analytic = signal.oaconvolve(samples, kernel[:, None], mode="same", axes=0)
    oscillator = np.exp(2j * np.pi * shift / rate * np.arange(len(samples)))
    shifted = (analytic * oscillator[:, None]).real
    return shifted, {
        "op": "translate", "source_band_hz": [low, high], "shift_hz": shift,
        "phase_origin": "selection_start", "filter": {
            "type": "positive_band_fir", "rate_hz": rate, "transition_hz": transition,
            "prototype_cutoff_hz": cutoff, "kaiser_beta": beta, "taps": len(kernel),
            "extension": "zero", "delay_source_frames": delay,
            "trim_start_source_frames": delay, "trim_end_source_frames": delay,
        },
    }


def lowpass_fir(up, down, source_rate, limit, passband):
    """Return the scaled polyphase kernel and its design before edge handling."""
    from scipy import signal

    # Center an odd Kaiser FIR on an output sample, even for fractional ratios.
    design_rate = source_rate * up
    taps, beta = signal.kaiserord(LOWPASS_ATTENUATION_DB, 2 * (limit - passband) / design_rate)
    trim = math.ceil((taps - 1) / (2 * down))
    delay = trim * down
    cutoff = (passband + limit) / 2
    kernel = signal.firwin(2 * delay + 1, cutoff, window=("kaiser", beta), fs=design_rate)
    return kernel * up, {
        "type": "polyphase_lowpass", "rate_hz": design_rate, "cutoff_hz": cutoff,
        "kaiser_beta": beta, "taps": len(kernel),
        "delay_upsampled_frames": delay, "trim_start_output_frames": trim,
    }


def _resample(samples, up, down, source_rate, limit, passband, frames):
    from scipy import signal

    kernel, design = lowpass_fir(up, down, source_rate, limit, passband)
    trim = design["trim_start_output_frames"]
    filtered = signal.upfirdn(kernel, samples, up, down, axis=0, mode="constant")
    return filtered[trim:trim + frames], {
        **design, "extension": "zero",
        "trim_end_output_frames": len(filtered) - trim - frames,
    }


def _conversion(source_rate, rate, speed, leading, trailing):
    """Share the exact output ratio and usable bandwidth with the planner."""
    if rate is None:
        rate = source_rate
    if type(rate) is not int or rate <= 0:
        raise AudioError("invalid_render", "Output rate_hz must be a positive integer")
    if _finite(speed, "Speed") <= 0:
        raise AudioError("invalid_render", "Speed must be positive")
    if any(type(n) is not int or n < 0 for n in (leading, trailing)):
        raise AudioError("invalid_render", "Padding must use nonnegative integer frame counts")
    speed = Fraction(str(speed))
    ratio = Fraction(rate, source_rate) / speed
    up, down = ratio.numerator, ratio.denominator
    if max(up, down) > MAX_RATE_FACTOR:
        raise AudioError("invalid_render", f"Use a rate and speed with reduced factors up to {MAX_RATE_FACTOR}")
    limit = min(source_rate / 2, float(rate / (2 * speed)))
    passband = limit if up == down else 0.9 * limit
    return rate, ratio, limit, passband


def _check_cue(cue_hz, passband, shift=0):
    cue = None if cue_hz is None else _finite(cue_hz, "Cue Hz")
    if cue is not None and not 0 <= cue + shift < passband:
        raise AudioError(
            "invalid_render", f"Cue must fit below {passband:g} Hz before speed change"
        )

    return cue


def process(selection, *, mix, rate, speed, cue_hz, band_hz, shift_hz, leading, trailing):
    source_rate = selection.metadata.rate_hz
    rate, ratio, limit, passband = _conversion(source_rate, rate, speed, leading, trailing)
    up, down = ratio.numerator, ratio.denominator
    frames = math.ceil(selection.frame_count * ratio)
    channels = len(selection.channels) if isinstance(mix, str) and mix == "keep" else 1
    stride = 2 * channels
    if (
        stride > 65535 or rate * stride >= 2**32
        or (frames + leading + trailing) * stride + 36 >= 2**32
    ):
        raise AudioError("invalid_render", "Reduce rate, channels or length to fit PCM16 WAV")

    shift = _finite(shift_hz, "Shift Hz")
    if shift and band_hz is None:
        raise AudioError("invalid_render", "Supply a source band in Hz for frequency translation")
    cue = _check_cue(cue_hz, passband, shift)

    samples, mix_op = _mix(selection, mix)
    operations = [mix_op]
    if band_hz is not None:
        samples, translation = _translate(samples, source_rate, band_hz, shift, passband, cue)
        operations.append(translation)
    lowpass = None
    if up != down:
        samples, lowpass = _resample(samples, up, down, source_rate, limit, passband, frames)
    operations.append({
        "op": "resample", "source_rate_hz": source_rate, "output_rate_hz": rate,
        "speed": float(speed), "up": up, "down": down, "content_frames": frames,
        "passband_max_pre_speed_hz": passband, "nyquist_limit_pre_speed_hz": limit,
        "filter": lowpass, "residual_delay_output_frames": 0,
    })
    if leading or trailing:
        samples = np.pad(samples, ((leading, trailing), (0, 0)))
    operations.append({
        "op": "pad", "leading_output_frames": leading, "trailing_output_frames": trailing,
    })
    return samples, operations, rate
