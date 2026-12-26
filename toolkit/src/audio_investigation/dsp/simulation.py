"""Continuous block processing, bounded offline rendering and unshifted comparisons."""

from dataclasses import dataclass
import math

import numpy as np
from scipy import linalg, signal
import soundfile as sf

from .. import open_audio
from .._record_json import encode
from ._io import fresh_directory, identity, integer, number, read_bytes, require
from .artifacts import load_variant

MAX_VALUES = 8_000_000


def peak(array):
    return float(np.max(np.abs(array)))


def _samples(graph, values):
    data = np.asarray(values)
    require(data.ndim == 2 and len(data) and data.shape[1] == graph.inputs
            and data.dtype.kind in "iuf" and np.isfinite(data).all(),
            "Use a finite frame-by-input array in linear FS")
    return data.astype(float, copy=False)


def _radius(stage):
    return float(np.max(np.abs(np.roots(stage.denominator))))


def tail_length(graph):
    """Finite FIR/delay flush plus a conservative observation horizon for stable IIRs."""
    frames = 0
    for stage in graph.stages:
        frames += stage.delay + len(stage.numerator) - 1
        if stage.kind == "iir":
            radius = _radius(stage)
            require(radius < 1, f"Unstable recursive section {stage.name}")
            if radius:
                frames += math.ceil(math.log(1e-16) / math.log(radius))
    return frames


class Processor:
    """Zero-initialized float64 processing. Each process call continues the same clock."""

    def __init__(self, graph):
        require(not graph.unsupported, f"Unsupported processing: {graph.unsupported}")
        self.graph = graph
        self.frames = 0
        self._states = {}
        tail_length(graph)  # Reject unstable recursive sections before the first block.
        count = 0
        for index, stage in enumerate(graph.stages):
            size = max(stage.delay, len(stage.numerator) - 1, len(stage.denominator) - 1)
            if size:
                count += size * len(stage.channels)
                require(count <= MAX_VALUES, "DSP state exceeds offline memory budget")
                self._states[index] = np.zeros((size, len(stage.channels)))

    def process(self, samples, *, trace=None):
        data = _samples(self.graph, samples).copy()
        require(data.size <= MAX_VALUES, "Split the processing block")
        pending = {}
        with np.errstate(over="raise", invalid="raise"):
            for index, stage in enumerate(self.graph.stages):
                channels = stage.channels
                if stage.kind == "mixer":
                    data = data @ np.asarray(stage.matrix).T
                elif channels:
                    values = data[:, channels]
                    state = self._states.get(index)
                    if stage.kind == "delay" and stage.delay:
                        buffered = np.concatenate((state, values))
                        values = buffered[:len(data)]
                        pending[index] = buffered[len(data):].copy()
                    elif stage.kind == "fir" and len(stage.numerator) > 128:
                        total = signal.oaconvolve(values, np.asarray(stage.numerator)[:, None], axes=0)
                        total[:len(state)] += state
                        values = total[:len(data)]
                        pending[index] = total[len(data):].copy()
                    elif stage.kind in ("iir", "fir") and state is not None:
                        values, pending[index] = signal.lfilter(
                            stage.numerator, stage.denominator, values, axis=0, zi=state)
                    elif stage.kind == "fir":
                        values *= stage.numerator[0]
                    elif stage.kind == "gain":
                        values *= stage.gain
                    elif stage.kind == "limiter":
                        values = np.clip(values, -stage.gain, stage.gain)
                    else:
                        require(stage.kind == "delay", "Unknown processing stage")
                    data[:, channels] = values
                require(np.isfinite(data).all(), f"Nonfinite samples after {stage.name}")
                if trace is not None:
                    trace(index, data.copy())
        self._states.update(pending)
        self.frames += len(data)
        return data


def render(graph, samples, *, tail_frames=0, block_size=None, trace=None):
    """Simulate from rest, with an explicit number of subsequent zero-input clock ticks."""
    samples = _samples(graph, samples)
    frames = len(samples) + integer(tail_frames, "tail_frames", 0, MAX_VALUES)
    chunk = graph.block_size if block_size is None else integer(block_size, "block_size", 1, 65536)
    require(frames * max(graph.outputs, graph.inputs) <= MAX_VALUES, "Render exceeds offline budget")
    processor = Processor(graph)
    output = np.empty((frames, graph.outputs))
    for start in range(0, frames, chunk):
        stop = min(start + chunk, frames)
        block = samples[start:stop]
        if len(block) < stop - start:
            block = np.pad(block, ((0, stop - start - len(block)), (0, 0)))
        output[start:stop] = processor.process(block, trace=trace)
    return output


def reference_traces(graph, samples):
    """Independent finite-record oracle: explicit sums, convolution and triangular solve."""
    require(not graph.unsupported, "A complete reference needs supported processing")
    data = _samples(graph, samples).copy()
    for stage in graph.stages:
        if stage.kind == "mixer":
            mixed = np.zeros((len(data), len(stage.matrix)))
            for dest, row in enumerate(stage.matrix):
                for source, gain in enumerate(row):
                    mixed[:, dest] += gain * data[:, source]
            data = mixed
        else:
            for channel in stage.channels:
                x = data[:, channel]
                if stage.kind == "gain":
                    x *= stage.gain
                elif stage.kind == "delay" and stage.delay:
                    x[stage.delay:] = x[:-stage.delay].copy()
                    x[:stage.delay] = 0
                elif stage.kind == "limiter":
                    x[:] = np.sign(x) * np.minimum(stage.gain, abs(x))
                elif stage.kind in ("iir", "fir"):
                    conv = np.convolve if len(x) * len(stage.numerator) <= 5_000_000 else signal.fftconvolve
                    y = conv(x, stage.numerator)[:len(x)]
                    if stage.kind == "iir":
                        # A y = B x, with zero preceding samples. Independent of lfilter state.
                        diagonals = np.repeat(np.array(stage.denominator)[:, None], len(x), axis=1)
                        y = linalg.solve_banded((2, 0), diagonals, y)
                    x[:] = y
        yield data.copy()


def reference_output(graph, samples):
    result = samples
    for result in reference_traces(graph, samples):
        pass
    return result


@dataclass(frozen=True)
class Limits:
    absolute_fs: float = 1e-10
    timing_frames: int = 0
    peak_fs: float = 1.0

    def __post_init__(self):
        number(self.absolute_fs, "absolute_fs", 0, 1)
        integer(self.timing_frames, "timing_frames", 0)
        number(self.peak_fs, "peak_fs", 0)


def compare_samples(actual, expected, limits=Limits()):
    """No alignment, scaling or overlap trimming. Trace every channel, including silence."""
    require(actual.ndim == expected.ndim == 2 and actual.shape == expected.shape and len(actual),
            f"Frame or channel mismatch: {actual.shape} versus {expected.shape}")
    require(np.isfinite(actual).all() and np.isfinite(expected).all(), "Nonfinite comparison")
    channels = []
    for channel, (a, b) in enumerate(zip(actual.T, expected.T)):
        def onset(values):
            seen = np.flatnonzero(abs(values) > limits.absolute_fs)
            return int(seen[0]) if len(seen) else None

        start_a, start_b = onset(a), onset(b)
        offset = None if start_a is None or start_b is None else start_a - start_b
        timing = start_a == start_b if offset is None else abs(offset) <= limits.timing_frames
        err = peak(a - b)
        channels.append({"channel": channel, "peak_fs": peak(a), "expected_peak_fs": peak(b),
                         "absolute_error_fs": err, "onset": start_a, "expected_onset": start_b,
                         "offset_frames": offset, "timing_passed": bool(timing),
                         "passed": bool(timing and err <= limits.absolute_fs and peak(a) <= limits.peak_fs)})
    return {"passed": all(ch["passed"] for ch in channels), "frames": len(actual),
            "aligned": False, "channels": channels}


def read_recording(path, rate, channels):
    """Use the existing checked recording access and retain its native interval and limitations."""
    with open_audio(path) as source:
        selected = source.select()
        require(selected.metadata.rate_hz == rate and selected.metadata.channels == channels,
                "Recording rate or channel count mismatch")
        require(selected.frame_count * channels <= MAX_VALUES, "Recording exceeds offline budget")
        data = selected.samples
        info = selected.summary()
    return data, info


def render_recording(directory, rate, recording, output, *, tail_frames=None,
                     reference=None, limits=Limits()):
    """Write a fresh checked WAV and an absolute comparison against optional reference samples."""
    variant = load_variant(directory, rate)
    graph = variant.graph
    required = tail_length(graph)
    if tail_frames is None:
        tail_frames = required
    require(integer(tail_frames, "tail_frames", 0, MAX_VALUES) >= required,
            f"Tail length mismatch: need at least {required} zero-input frames")
    samples, source = read_recording(recording, rate, graph.inputs)
    peaks = {}

    def record_peak(index, block):
        values = np.max(abs(block), axis=0)
        key = str(index)
        peaks[key] = np.maximum(peaks.get(key, 0.), values).tolist()

    result = render(graph, samples, tail_frames=tail_frames, trace=record_peak)
    report = {"version": 1, "evidence": "simulated", "variant": variant.binding, "rate_hz": rate,
              "block_size": graph.block_size, "initial_state": "zero", "source": source,
              "tail_frames": tail_frames, "frames": len(result), "baseline_peak_fs": peak(samples),
              "output_peak_fs": peak(result), "stage_peaks_fs": peaks, "limits": vars(limits),
              "peak_passed": peak(result) <= limits.peak_fs and
              all(max(levels) <= limits.peak_fs for levels in peaks.values()), "reference": None}
    if result.shape[1] == samples.shape[1]:
        report["baseline_difference_fs"] = peak(result[:len(samples)] - samples)
    if reference is not None:
        expected, description = read_recording(reference, rate, graph.outputs)
        report["reference"] = {"source": description, **compare_samples(result, expected, limits)}
    report["passed"] = report["peak_passed"] and (reference is None or report["reference"]["passed"])
    with fresh_directory(output) as root:
        path = root / "simulated.wav"
        sf.write(path, result, rate, subtype="DOUBLE")
        decoded, read_rate = sf.read(path, always_2d=True)
        require(read_rate == rate and np.array_equal(decoded, result), "Rendered WAV did not verify")
        report["output"] = identity(read_bytes(path, 8 * MAX_VALUES + 4096))
        require(load_variant(directory, rate).binding == variant.binding, "Graph changed during rendering")
        (root / "report.json").write_bytes(encode(report))
    return report
