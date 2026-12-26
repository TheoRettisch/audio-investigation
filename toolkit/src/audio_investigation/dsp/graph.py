"""Typed ordered transfer graph, independent of the retained CamillaDSP syntax."""

from dataclasses import dataclass
from itertools import zip_longest
import math

import numpy as np
from scipy import signal

from .._record_json import fingerprint
from ._io import MAX_TAPS, identity, integer, number, require


@dataclass(frozen=True)
class Stage:
    name: str
    kind: str
    channels: tuple[int, ...]
    gain: float = 1.0                         # signed linear FS ratio
    delay: int = 0                            # samples on the graph clock
    numerator: tuple[float, ...] = (1.0,)
    denominator: tuple[float, ...] = (1.0,)
    matrix: tuple[tuple[float, ...], ...] = ()  # output by input
    unsupported: str = ""
    opaque_id: str = ""

    def describe(self, rate):
        description = dict(name=self.name, kind=self.kind, channels=list(self.channels))
        if self.unsupported:
            description.update(unsupported=self.unsupported, opaque_id=self.opaque_id)
        elif self.kind == "mixer":
            description["matrix"] = [list(row) for row in self.matrix]
        elif self.kind == "delay":
            description.update(samples=self.delay, seconds=self.delay / rate)
        elif self.kind == "fir":
            description.update(taps=len(self.numerator),
                               kernel=identity(np.asarray(self.numerator, dtype="<f8").tobytes()))
        elif self.kind == "iir":
            description.update(b=list(self.numerator), a=list(self.denominator))
        elif self.kind == "limiter":
            description["clip_fs"] = self.gain
        else:
            description["signed_linear"] = self.gain
        return description

    def response(self, hz, rate):
        require(not self.unsupported and self.kind not in ("mixer", "limiter"),
                f"No scalar linear transfer for {self.name}")
        if self.kind in ("iir", "fir"):
            return signal.freqz(self.numerator, self.denominator, worN=hz, fs=rate)[1]
        return self.gain * np.exp(-2j * np.pi * hz * self.delay / rate)


@dataclass(frozen=True)
class Graph:
    rate_hz: int
    inputs: int
    outputs: int
    block_size: int
    stages: tuple[Stage, ...]
    issues: tuple[str, ...] = ()

    @property
    def unsupported(self):
        return [*self.issues, *(f"{s.name}: {s.unsupported}" for s in self.stages if s.unsupported)]

    def describe(self):
        return {"rate_hz": self.rate_hz, "inputs": self.inputs, "outputs": self.outputs,
                "block_size": self.block_size, "unsupported": self.unsupported,
                "stages": [s.describe(self.rate_hz) for s in self.stages]}

    @property
    def binding(self):
        return fingerprint(self.describe())

    def routes(self):
        """Conservative per-output provenance, including silent and opaque paths."""
        sources = [[i] for i in range(self.inputs)]
        visited = [[] for _ in sources]
        for index, stage in enumerate(self.stages):
            if stage.kind == "mixer":
                dest = [[i for i, g in enumerate(row) if g] for row in stage.matrix]
                sources = [sorted({n for i in row for n in sources[i]}) for row in dest]
                visited = [sorted({n for i in row for n in visited[i]}) + [index] for row in dest]
            else:
                for i in stage.channels:
                    visited[i].append(index)
                    if stage.kind == "gain" and stage.gain == 0:
                        sources[i] = []
        return [
            {"output": o, "inputs": inputs, "stages": steps,
             "unsupported": [s for s in steps if self.stages[s].unsupported],
             "linear": not self.issues and not any(
                 self.stages[s].kind in ("limiter", "opaque") for s in steps)}
            for o, (inputs, steps) in enumerate(zip(sources, visited))
        ]

    def transfer(self, hz, *, outputs=None):
        """Complex contributions [frequency, output, input]. Sum coherently at fixed points."""
        hz = np.atleast_1d(np.asarray(hz, dtype=float))
        require(hz.ndim == 1 and len(hz) and np.all((0 <= hz) & (hz <= self.rate_hz / 2)),
                "Frequencies must lie on the supported physical band")
        selected = tuple(range(self.outputs)) if outputs is None else tuple(outputs)
        routes = self.routes()
        require(selected and len(set(selected)) == len(selected), "Select distinct outputs")
        for ch in selected:
            integer(ch, "output", 0, self.outputs - 1)
            require(routes[ch]["linear"], f"No supported linear transfer for output {ch}")
        width = max([self.inputs] + [len(s.matrix) for s in self.stages])
        require(len(hz) * width * self.inputs <= 4000000, "Split the frequency grid")
        matrix = np.tile(np.eye(self.inputs, dtype=complex), (len(hz), 1, 1))
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            for stage in self.stages:
                if stage.kind == "mixer":
                    matrix = np.asarray(stage.matrix) @ matrix
                elif stage.kind not in ("limiter", "opaque"):
                    matrix[:, stage.channels] *= stage.response(hz, self.rate_hz)[:, None, None]
        require(np.isfinite(matrix).all(), "Undefined transfer at the requested frequency")
        return matrix[:, selected]


def _flag(mapping, key):
    value = mapping.get(key)
    require(value is None or type(value) is bool, f"Expected a boolean for {key}")
    return value is True


def _gain(p):
    require(not p.keys() - {"gain", "scale", "inverted", "mute", "channel"},
            "Unrecognized gain parameters")
    scale = "dB" if p.get("scale") is None else p["scale"]
    require(scale in ("linear", "dB"), "Specify linear or dB gain")
    limit = 10 if scale == "linear" else 150
    value = number(p.get("gain", 0), "gain", -limit, limit)
    gain = value if scale == "linear" else 10 ** (value / 20)
    gain *= -1 if _flag(p, "inverted") else 1
    return 0.0 if _flag(p, "mute") else gain


def delay_seconds(p, rate):
    unit = "ms" if p.get("unit") is None else p["unit"]
    divisor = {"ms": 1000, "us": 1e6, "mm": 343000, "samples": rate}
    require(unit in divisor, "Unknown delay unit")
    return number(p["delay"], "delay", 0) / divisor[unit]


def _mixer(config, step, width):
    name = step["name"]
    node = config["mixers"][name]
    require(not node.keys() - {"description", "labels", "channels", "mapping"},
            "Unrecognized mixer parameters")
    require(integer(node["channels"]["in"], "mixer width", 1, 64) == width,
            f"Wrong input count for {name}")
    outputs = integer(node["channels"]["out"], "mixer outputs", 1, 64)
    matrix = [[0.] * width for _ in range(outputs)]
    mapped = set()
    for dest in node["mapping"]:
        require(not dest.keys() - {"dest", "mute", "sources"}, "Unsupported mixer mapping")
        out = integer(dest["dest"], "mixer destination", 0, outputs - 1)
        require(out not in mapped, "Duplicate mixer destination")
        mapped.add(out)
        used = set()
        for source in dest["sources"]:
            channel = integer(source["channel"], "mixer source", 0, width - 1)
            require(channel not in used, "Duplicate mixer source")
            used.add(channel)
            gain = _gain(source)
            if not _flag(dest, "mute"):
                matrix[out][channel] = gain
    return Stage(name, "mixer", tuple(range(outputs)), matrix=tuple(map(tuple, matrix)))


COEFFICIENTS = ("b0", "b1", "b2", "a1", "a2")


def _biquad(p, rate):
    kind = p["type"]
    if kind == "Free":
        require(set(p) == {"type", *COEFFICIENTS}, "Expected normalized biquad coefficients")
        return tuple(number(p[key], key) for key in COEFFICIENTS)
    require(kind in ("Lowpass", "Highpass", "Peaking", "Notch", "Bandpass", "Allpass"),
            f"Unsupported biquad {kind}")
    expected = {"type", "freq", "q"} | ({"gain"} if kind == "Peaking" else set())
    require(set(p) == expected, f"Unsupported parameters for {kind}, use Q")
    f = number(p["freq"], "frequency", 0, rate / 2)
    require(0 < f < rate / 2, "Biquad cutoff outside open design band")
    w = 2 * math.pi * f / rate
    c = math.cos(w)
    alpha = math.sin(w) / (2 * number(p["q"], "q", 1e-8, 1e8))
    a = 10 ** (number(p.get("gain", 0), "gain", -150, 150) / 40)
    # Normalized second-order sections, denominator 1 + a1 z^-1 + a2 z^-2.
    b = {
        "Lowpass": ((1 - c) / 2, 1 - c, (1 - c) / 2),
        "Highpass": ((1 + c) / 2, -1 - c, (1 + c) / 2),
        "Peaking": (1 + alpha * a, -2 * c, 1 - alpha * a),
        "Notch": (1, -2 * c, 1),
        "Bandpass": (alpha, 0, -alpha),
        "Allpass": (1 - alpha, -2 * c, 1 + alpha),
    }[kind]
    return tuple(v / (1 + alpha / a) for v in (*b, -2 * c, 1 - alpha / a))


def _filter(name, spec, channels, rate, kernels):
    kind = spec.get("type")
    require(not spec.keys() - {"type", "description", "parameters"}, "Unrecognized filter fields")
    p = spec.get("parameters", {})
    require(isinstance(p, dict), "Invalid filter parameters")
    if kind == "Gain":
        require("gain" in p and "channel" not in p, "Invalid gain")
        return Stage(name, "gain", channels, gain=_gain(p))
    if kind == "Delay":
        require(not p.keys() - {"delay", "unit", "subsample"} and not _flag(p, "subsample"),
                "Unsupported delay parameters or subsample delay")
        n = math.floor(delay_seconds(p, rate) * rate + 0.5)
        return Stage(name, "delay", channels, delay=integer(n, "delay samples", 0, 1000000))
    if kind == "Biquad":
        b0, b1, b2, a1, a2 = _biquad(p, rate)
        return Stage(name, "iir", channels, numerator=(b0, b1, b2), denominator=(1., a1, a2))
    if kind == "Conv":
        if p.get("type") == "Values" and set(p) == {"type", "values"}:
            values = p["values"]
        else:
            require(name in kernels, "Missing or unbound kernel")
            values = kernels[name]
        require(0 < len(values) <= MAX_TAPS, "Invalid kernel length")
        taps = tuple(number(x, "coefficient") for x in values)
        return Stage(name, "fir", channels, numerator=taps)
    if kind == "Limiter":
        require(not p.keys() - {"soft_clip", "clip_limit"} and not _flag(p, "soft_clip"),
                "Unsupported limiter parameters or soft clipping")
        clip = 10 ** (number(p["clip_limit"], "clip_limit", -150, 150) / 20)
        return Stage(name, "limiter", channels, gain=clip)
    raise ValueError(f"Unsupported filter type {kind}")


def parse_graph(config, *, kernels=None):
    """Compile known stages. Keep unsupported branches traceable without simulating them."""
    d = config["devices"]
    rate = integer(d["samplerate"], "samplerate")
    block = integer(d["chunksize"], "chunksize", 1, 65536)
    inputs = width = integer(d["capture"]["channels"], "capture channels", 1, 64)
    outputs = integer(d["playback"]["channels"], "playback channels", 1, 64)
    issues, stages = [], []
    if config.keys() - {"title", "description", "devices", "mixers", "filters", "processors", "pipeline"}:
        issues.append("Unrecognized top-level processing")
    if d.keys() - {"samplerate", "chunksize", "capture", "playback", "queuelimit", "silence_threshold",
                   "silence_timeout", "enable_rate_adjust", "target_level", "adjust_period", "resampler",
                   "capture_samplerate", "stop_on_rate_change", "rate_measure_interval", "volume_ramp_time",
                   "volume_limit", "multithreaded", "worker_threads"}:
        issues.append("Unrecognized processing device settings")
    if any(d["capture"].get(key) for key in ("skip_bytes", "read_bytes", "extra_samples")):
        issues.append("Unmodeled capture cropping or padding")
    if (d.get("capture_samplerate") not in (None, rate) or d.get("resampler") is not None
            or d.get("enable_rate_adjust") or d.get("silence_timeout")):
        issues.append("Unmodeled rate adjustment, resampling or silence handling")
    for step in config.get("pipeline") or []:
        kind = step["type"]
        if _flag(step, "bypassed"):
            continue
        if kind == "Mixer" and not step.keys() - {"name", "type", "bypassed", "description"}:
            stage = _mixer(config, step, width)
            if "$" in stage.name:
                issues.append("Unresolved mixer name token")
            stages.append(stage)
            width = len(stage.matrix)
            continue
        channels = tuple(range(width)) if step.get("channels") is None else tuple(step["channels"])
        for ch in channels:
            integer(ch, "filter channel", 0, width - 1)
        require(len(set(channels)) == len(channels), "Repeated filter channel")
        if kind != "Filter" or step.keys() - {"type", "names", "channels", "bypassed", "description"}:
            stages.append(Stage(step.get("name", kind), "opaque", tuple(range(width)),
                                unsupported=f"Unsupported pipeline step {kind}",
                                opaque_id=fingerprint({"step": step, "processors": config.get("processors")})))
            continue
        require(isinstance(step.get("names"), list), "Expected filter names")
        for name in step["names"]:
            require(type(name) is str and name, "Expected a filter name")
            spec = (config.get("filters") or {}).get(name)
            try:
                require(isinstance(spec, dict), "Missing filter definition")
                require("$" not in name, "Unresolved name token")
                stage = _filter(name, spec, channels, rate, kernels or {})
            except (ValueError, KeyError) as exc:
                stage = Stage(name, "opaque", channels, unsupported=str(exc), opaque_id=fingerprint(spec))
            stages.append(stage)
    require(width == outputs, "Playback channel count does not match the final mixer")
    require(len(stages) <= 1024, "Too many processing stages")
    return Graph(rate, inputs, outputs, block, tuple(stages), tuple(issues))


def inspect_graph(graph, hz=()):
    """Bounded route summary, with optional complex contribution at common frequencies."""
    routes = graph.routes()
    if len(hz):
        for route in routes:
            if route["linear"]:
                values = graph.transfer(hz, outputs=[route["output"]])[:, 0]
                route["contributions"] = [
                    {"hz": float(f), "real": row.real.tolist(), "imag": row.imag.tolist()}
                    for f, row in zip(hz, values)]
    return {**graph.describe(), "graph": graph.binding, "routes": routes,
            "evidence": "calculated", "live_apply": False}


def compare_graphs(before, after):
    """Compare actual stage parameters, order and effective input routes."""

    def path(graph, output):
        # Slice each mixer to the rows feeding this output. A change to one bass
        # row must not appear as a changed tweeter path through the same mixer.
        active = {output}
        result = []
        for stage in reversed(graph.stages):
            relevant = sorted(active.intersection(stage.channels))
            if not relevant:
                continue
            row = stage.describe(graph.rate_hz)
            row["channels"] = relevant
            if stage.kind == "mixer":
                row["matrix"] = [row["matrix"][i] for i in relevant]
                active = {i for gains in row["matrix"] for i, g in enumerate(gains) if g}
            result.append(row)
        return result[::-1]

    def paths(graph):
        return [path(graph, ch) for ch in range(graph.outputs)]

    left, right = paths(before), paths(after)
    return {"before": before.binding, "after": after.binding,
            "rates_hz": [before.rate_hz, after.rate_hz],
            "outputs": [{"channel": i, "before": a, "after": b}
                        for i, (a, b) in enumerate(zip_longest(left, right)) if a != b]}
