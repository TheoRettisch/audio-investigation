"""Read local observations without inferring their clocks, units or calibration."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile

import numpy as np

from .._details import publish_snapshot
from .._input import open_audio
from .._record_json import encode, fields, fingerprint, _object
from .._stimulus_wav import staged_wav
from ..stimuli import _destination, _publish
from ._common import band, integer, label, number, require, snapshot, within_distance

_TABLES = {
    "response": ("amplitude", "magnitude_db", "magnitude_dbfs", "spl_db"),
    "target": ("target_db", "target_spl_db"),
    "calibration": ("correction_db", "response_db"),
}
_LEVELS = {
    "amplitude": "linear ratio", "real": "linear ratio", "magnitude_db": "relative dB",
    "magnitude_dbfs": "dBFS", "spl_db": "reported SPL dB re 20 uPa",
    "response_db": "microphone response dB", "correction_db": "additive correction dB",
    "target_db": "relative dB", "target_spl_db": "target SPL dB re 20 uPa",
    "tap": "linear FIR", "b0": "normalized SOS", "sample_fs": "linear FS",
}
_AUDIO = ("recording", "impulse")
KINDS = (*_TABLES, "coefficients", *_AUDIO)
_DELIMITERS = {"csv": ",", "tsv": "\t", "space": " ", "rew": " "}
_REW = re.compile(
    r"freq(?:uency)?\s*\(hz\)[\s,;]+spl\s*\(db\)"
    r"(?:[\s,;]+phase\s*\((degrees|deg|°)\))?", re.I
)
_MARKER = "acoustic-v1 "


def _metadata(value):
    meta = snapshot({} if value is None else value)
    require(isinstance(meta, dict), "Acoustic metadata must be an object")
    for key in ("time_reference", "level_reference", "position", "orientation", "seat", "frame", "window",
                "smoothing", "calibration", "route", "repeat", "stimulus", "reference_tap"):
        if meta.get(key) is not None:
            label(meta[key], key)
    if "timing" in meta:
        # Validate before export. An incomplete witness limits later claims,
        # while a malformed one cannot be preserved as a usable interpretation.
        require(isinstance(meta["timing"], dict), "Supply a timing object")
        _reference_issues(meta["timing"])
    if meta.get("xyz_m") is not None:
        xyz = meta["xyz_m"]
        require(isinstance(xyz, list) and len(xyz) == 3, "Use three Cartesian coordinates in metres")
        for value in xyz:
            number(value, "coordinate", -1000, 1000)
    if meta.get("precision_m") is not None:
        number(meta["precision_m"], "position precision", 0, 10)
    if meta.get("rate_hz") is not None:
        integer(meta["rate_hz"], "rate_hz", 1)
    if meta.get("time_origin_s") is not None:
        number(meta["time_origin_s"], "time_origin_s")
    for key in ("phase_measured", "peak_centered", "moving"):
        if key in meta:
            require(type(meta[key]) is bool, f"Supply a boolean {key}")
    if meta.get("history") is not None:
        require(isinstance(meta["history"], list), "Supply a processing history list")
        for item in meta["history"]:
            require(isinstance(item, dict), "Each history item needs an op")
            label(item.get("op"), "history op")
    if "supported_hz" in meta:
        spans = meta["supported_hz"]
        require(isinstance(spans, list) and spans, "Missing spectral support")
        previous = -1
        for span in spans:
            lo, hi = band(span, meta.get("rate_hz"))
            require(lo > previous, "Spectral support must be ordered and disjoint")
            previous = hi
    if meta.get("source_channel") is not None:
        integer(meta["source_channel"], "source_channel")
    if meta.get("source_frames") is not None:
        frames = meta["source_frames"]
        require(isinstance(frames, list) and len(frames) == 2, "Supply source frame bounds")
        integer(frames[1], "stop frame", integer(frames[0], "start frame") + 1)
    return meta


def _envelope(doc, kind, digest):
    fields(doc, "kind metadata source payload_sha256")
    require(kind == doc["kind"], "Acoustic kind disagrees with exported data")
    require(digest == doc["payload_sha256"], "Data no longer matches acoustic metadata")
    require(isinstance(doc["source"], dict), "Missing acoustic source descriptor")
    return _metadata(doc["metadata"]), doc["source"]


def _segments(hz, *supports):
    """Joint interval ID at each frequency. An unsupported point has ID -1.

    Each component index increases monotonically. Their sum changes across
    every gap, even if a coarse grid samples neither side of its interior.
    """
    group = np.zeros(len(hz), dtype=np.int64)
    valid = np.ones(len(hz), dtype=bool)
    for spans in supports:
        if spans is not None:
            edges = np.asarray(spans)
            which = np.searchsorted(edges[:, 0], hz, side="right") - 1
            valid &= (which >= 0) & (hz <= edges[which, 1])
            group += which
    group[~valid] = -1
    return group


def _supported_bins(hz, spans):
    return _segments(hz, spans) >= 0


def _layout(kind, columns, data, meta):
    require(data.ndim == 2 and len(data) and data.shape[1] == len(columns)
            and np.isfinite(data).all(), "Supply complete finite acoustic rows")
    if kind in _AUDIO:
        require(columns == ("sample_fs",), "Expected a mono recording")
        integer(meta.get("rate_hz"), "rate_hz", 1)
        return
    if kind == "coefficients":
        require(columns in (("index", "tap"), ("index", "b0", "b1", "b2", "a1", "a2")),
                "Use indexed FIR taps or normalized SOS rows")
        require(np.array_equal(data[:, 0], np.arange(len(data))), "Index must start at zero and be consecutive")
        integer(meta.get("rate_hz"), "coefficient rate_hz", 1)
        return
    require(kind in _TABLES and len(columns) in (2, 3) and columns[0] == "hz",
            "Declare Hz and level units in a supported acoustic header")
    if kind != "response" or columns != ("hz", "real", "imag"):
        require(columns[1] in _TABLES[kind] and
                (len(columns) == 2 or (kind == "response" and columns[2] in ("phase_deg", "phase_rad"))),
                f"Incompatible or undeclared units for {kind}")
    if columns[1] == "amplitude":
        require(np.min(data[:, 1]) >= 0, "A linear magnitude cannot be negative")
    elif columns[1].endswith(("_db", "_dbfs")):
        with np.errstate(over="ignore", under="ignore"):
            ratios = np.power(10., data[:, 1] / 20)
        require(np.isfinite(ratios).all() and (ratios > 0).all(), "Unrepresentable amplitude")
    elif columns[1] == "real":
        with np.errstate(over="ignore"):
            require(np.isfinite(np.hypot(data[:, 1], data[:, 2])).all(), "Unrepresentable amplitude")
    grid = data[:, 0]
    require(grid[0] >= 0 and np.all(grid[1:] > grid[:-1]), "Hz must increase strictly without duplicates")
    require(_supported_bins(grid, meta.get("supported_hz")).all(), "Table exceeds declared spectral support")
    if meta.get("rate_hz"):
        require(grid[-1] <= meta["rate_hz"] / 2, "Frequency above declared Nyquist")


@dataclass(frozen=True, init=False, eq=False)
class AcousticData:
    """One immutable observation. Summary and metadata are detached on access."""

    kind: str
    columns: tuple[str, ...]
    data: np.ndarray
    _binding: bytes

    def __init__(self, kind: str, columns, data, *, metadata=None, source: dict):
        require(isinstance(kind, str) and kind in KINDS, "Unknown acoustic kind")
        meta = _metadata(metadata)
        columns = tuple(columns)
        values = np.asarray(data)
        require(values.dtype.kind in "fiu", "Acoustic values must be real numbers")
        values = values.astype("<f8", copy=False)
        _layout(kind, columns, values, meta)
        payload = values.tobytes()
        require(isinstance(source, dict) and source, "Supply acoustic source provenance")
        binding = dict(kind=kind, metadata=meta, source=source, payload_sha256=sha256(payload).hexdigest())
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "columns", columns)
        object.__setattr__(self, "data", np.frombuffer(payload, dtype="<f8").reshape(values.shape))
        object.__setattr__(self, "_binding", encode(binding))

    @property
    def metadata(self):
        return json.loads(self._binding)["metadata"]

    @property
    def rate_hz(self):
        return self.metadata.get("rate_hz")

    @property
    def samples(self):
        require(self.kind in _AUDIO, "Select a recording or impulse")
        return self.data[:, 0]

    @property
    def hz(self):
        require(self.kind in _TABLES, "A frequency table is required")
        return self.data[:, 0]

    @property
    def amplitude(self):
        """Linear amplitude in the table's reported reference."""
        require(self.kind in _TABLES, "A frequency table is required")
        if self.columns[1] == "real":
            return np.hypot(self.data[:, 1], self.data[:, 2])
        if self.columns[1] == "amplitude":
            return self.data[:, 1]
        return 10 ** (self.data[:, 1] / 20)

    @property
    def phase_rad(self):
        if self.kind != "response" or len(self.columns) != 3 or _phase_limit(self.metadata):
            return None
        if self.columns[1] == "real":
            return np.arctan2(self.data[:, 2], self.data[:, 1])
        return np.deg2rad(self.data[:, 2]) if self.columns[2] == "phase_deg" else self.data[:, 2]

    def supported_bins(self, hz):
        """Mask an arbitrary analysis grid by the declared spectral support."""
        return _supported_bins(hz, self.metadata.get("supported_hz"))

    def response(self):
        """Unsmoothed one-sided DFT, with local sample zero and no centering."""
        require(self.kind == "impulse", "Supply an impulse response")
        z = np.fft.rfft(self.samples)
        hz = np.arange(len(z)) * (self.rate_hz / len(self.samples))
        if not len(self.samples) % 2:
            hz[-1] = self.rate_hz / 2
        mask = self.supported_bins(hz)
        require(mask.any(), "No response bins within the declared spectral support")
        if _phase_limit(self.metadata):
            return AcousticData("response", ("hz", "amplitude"), np.column_stack((hz[mask], abs(z[mask]))),
                                metadata=dict(self.metadata, phase_measured=False),
                                source={"op": "rfft", "input": self.summary()})
        data = np.column_stack((hz[mask], z.real[mask], z.imag[mask]))
        return AcousticData("response", ("hz", "real", "imag"), data,
                            metadata=self.metadata, source={"op": "rfft", "input": self.summary()})

    def complex_values(self, *, common=False):
        """Return local complex values or explicitly refer them to the shared time origin."""
        if self.kind == "impulse":
            return self.response().complex_values(common=common)
        phase = self.phase_rad
        require(phase is not None, _phase_limit(self.metadata) or "Measured phase unavailable")
        if self.columns[1] == "real":
            z = self.data[:, 1] + 1j * self.data[:, 2]
        else:
            z = self.amplitude * np.exp(1j * phase)
        if common:
            reason = self._timing_limit()
            require(not reason, reason)
            z *= np.exp(-2j * np.pi * self.hz * self.metadata["time_origin_s"])
        require(np.isfinite(z).all(), "Unrepresentable complex response")
        return z

    def _timing_limit(self):
        meta = self.metadata
        if meta.get("peak_centered"):
            return "Independent peak centering lost the original timing"
        if meta.get("time_origin_s") is None or not meta.get("time_reference"):
            return "Missing time origin or common timing reference"
        limit = _spectral_limit(meta)
        if not limit and self.kind != "impulse" and self.phase_rad is None:
            return "Measured phase unavailable"
        return limit

    def summary(self):
        doc = json.loads(self._binding)
        meta = doc["metadata"]
        scale = _LEVELS[self.columns[-1] if self.kind in _AUDIO else self.columns[1]]
        response = self.kind in ("response", "impulse")
        phase = response and not _phase_limit(meta) and (self.kind == "impulse" or self.phase_rad is not None)
        timing = self._timing_limit() if response else "Requires a response"

        def support(reason):
            return {"available": reason is None, "reason": reason}

        uses = {
            "magnitude": support(None if response or self.kind in _TABLES else "Requires spectral analysis"),
            "phase": support(None if phase else _phase_limit(meta) or "Measured phase unavailable"),
            "relative_delay": support(timing),
            "coherent_sum": support(timing or (None if meta.get("level_reference") else "Missing level reference")),
            "absolute_spl": support("Requires a chain-matched level check"),
        }
        if self.kind == "response" and phase:
            uses["phase"]["undefined_at_zero_magnitude_bins"] = int(np.sum(self.amplitude == 0))
        if self.kind in _TABLES:
            doc.update(grid_hz=[float(self.hz[0]), float(self.hz[-1])])
        return dict(doc, schema="acoustic-exchange/1", rows=len(self.data), columns=list(self.columns),
                    level=scale, support=uses, id=fingerprint(dict(doc, columns=list(self.columns))))


def _reference_issues(timing):
    """Reference requirements shared by time-domain and spectral comparison."""
    fields(timing, "", "kind tap clock epoch stable endpoint geometry markers reference_clock "
           "reference_rate_hz distance_m upstream uncovered known_arrival_frame electrical")
    kind = timing.get("kind")
    require(kind in (None, "electrical", "acoustic", "markers"), "Unknown timing reference kind")
    reasons = []
    for key in ("tap", "endpoint", "clock", "epoch"):
        if timing.get(key) is None:
            reasons.append(f"Missing {key}")
        else:
            label(timing[key], key)
    if kind is None or timing.get("stable") is not True:
        reasons.append("Reference stability unverified")
    if timing.get("tap") == timing.get("endpoint"):
        reasons.append("Indistinct endpoints")
    if kind == "acoustic" and not timing.get("geometry"):
        reasons.append("Missing acoustic reference geometry")
    return reasons


def _reference_tap(meta):
    """Resolve the observed tap without letting one declaration erase another."""
    timing = meta.get("timing") or {}
    tap = timing.get("tap")
    declared = meta.get("reference_tap")
    if declared is not None and tap is not None and declared != tap:
        raise ValueError("Conflicting reference tap")
    return declared if declared is not None else tap


def _phase_limit(meta):
    """Local phase support is distinct from a shared clock or file origin."""
    if meta.get("moving"):
        return "Moving acquisition supplies only magnitude trends"
    if meta.get("phase_measured") is False:
        return "Measured phase unavailable"
    return None


def _spectral_limit(meta):
    reason = _phase_limit(meta)
    if reason:
        return reason
    if meta.get("peak_centered"):
        return "Independent peak centering lost the original timing"
    try:
        _reference_tap(meta)
    except ValueError as exc:
        return str(exc)
    if "timing" in meta:
        reasons = _reference_issues(meta["timing"])
        if reasons:
            return reasons[0]
        if meta["timing"]["kind"] == "markers" or "markers" in meta["timing"]:
            return "Raw spectra require a common clock, compare mapped arrivals separately"
    return None


def _placement_difference(left, right):
    """Check two fixed observations, without inventing coordinates for a named point."""
    if not left.get("position") or left.get("position") != right.get("position"):
        return "Different or unknown measurement position"
    for key in ("seat", "frame", "orientation"):
        if left.get(key) != right.get(key):
            return f"Missing or mismatched {key}"
    a, b = left.get("xyz_m"), right.get("xyz_m")
    if a is not None or b is not None:
        if a is None or b is None or not left.get("frame"):
            return "Missing coordinates or common placement frame"
        # Each reading must lie within the other's declared placement tolerance.
        if not within_distance(a, b, min(v.get("precision_m") or 0 for v in (left, right))):
            return "Mismatched measurement coordinates"
    return None


def _distinct_positions(left, right):
    """A second label cannot establish a second point inside the same uncertainty region."""
    if any(v.get("moving") or not v.get("position") for v in (left, right)):
        return False
    if left["position"] == right["position"] or left.get("frame") != right.get("frame"):
        return False
    a, b = left.get("xyz_m"), right.get("xyz_m")
    if a is None and b is None:
        return True
    return bool(left.get("frame") and a is not None and b is not None and
                not within_distance(a, b, left.get("precision_m") or 0, right.get("precision_m") or 0))


def _reference_differences(left, right, *, mapped=False):
    reasons = []
    for field in ("kind", "tap", "endpoint", "geometry", "reference_clock", "reference_rate_hz"):
        if left.get(field) != right.get(field):
            reasons.append(f"Changed reference {field}")
    if not mapped and any(left.get(k) != right.get(k) for k in ("clock", "epoch")):
        reasons.append("Independent clocks or epochs need matched marker evidence")
    if left.get("upstream", []) != right.get("upstream", []):
        reasons.append("Different upstream processing")
    return reasons


def coherent_pair(left: AcousticData, right: AcousticData):
    """Require common conditions before supplying contributions for a coherent sum."""
    a, b = [v.response() if v.kind == "impulse" else v for v in (left, right)]
    first, second = a.summary(), b.summary()
    for item in (first, second):
        support = item["support"]["coherent_sum"]
        require(support["available"], support["reason"])
    require(first["level"] == second["level"], "Mismatched level units")
    x, y = first["metadata"], second["metadata"]
    for key in ("time_reference", "level_reference"):
        require(x.get(key) and x[key] == y.get(key), f"Missing or mismatched {key}")
    require(_reference_tap(x) == _reference_tap(y), "Changed reference tap")
    difference = _placement_difference(x, y)
    require(not difference, difference)
    # A phase rotation for the file origin does not correct a clock map,
    # or compensate a moved acoustic reference.
    differences = _reference_differences(x.get("timing", {}), y.get("timing", {}))
    require(not differences, ", ".join(differences))
    require(np.array_equal(a.hz, b.hz), "Coherent prediction requires a shared Hz grid")
    return a.complex_values(common=True), b.complex_values(common=True)


def _tokens(line):
    delimiters = [d for d in (",", ";") if d in line]
    require(len(delimiters) <= 1, "Use a single delimiter")
    return [v.strip() for v in line.split(delimiters[0] if delimiters else None)]


def read_table(path, *, kind="response", metadata=None, columns=None) -> AcousticData:
    """Read one UTF-8 table. Headerless data requires an explicit column declaration."""
    require(isinstance(kind, str) and kind in (*_TABLES, "coefficients"), "Unsupported table kind")
    if Path(path).exists():
        require(Path(path).is_file(), "Supply a regular acoustic table file")
    raw = Path(path).read_bytes()
    source = dict(path=str(path), sha256=sha256(raw).hexdigest(), size_bytes=len(raw), comments=[])
    header, saved, rows, rew = None, None, [], False
    if columns is not None:
        columns = tuple(columns)
    for index, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        comment = line.startswith(("*", "#"))
        if comment:
            line = line[1:].strip()
            if line.startswith(_MARKER):
                require(saved is None and not rows, "Duplicate or late metadata")
                saved = json.loads(line[len(_MARKER):], object_pairs_hook=_object)
                continue
        matched = _REW.fullmatch(line)
        if matched:
            require(header is None and not rows, "Duplicate or late header")
            header = ("hz", "spl_db", "phase_deg") if matched[1] else ("hz", "spl_db")
            rew = True
        elif comment:
            require(not re.match(r"freq(?:uency)?\s*\(", line, re.I), "Unsupported frequency header")
            source["comments"].append(line)
        elif not rows and line[0].isalpha():
            require(header is None, "Duplicate header")
            header = tuple(s.lower() for s in _tokens(line))
        else:
            require(header or columns, "Declare units with a header or columns")
            fields_ = _tokens(line)
            require(len(fields_) == len(header or columns), f"Wrong column count on line {index}")
            try:
                rows.append([float(s) for s in fields_])
            except ValueError as exc:
                raise ValueError(f"Invalid number on acoustic table line {index}") from exc
    require(rows, "No acoustic data rows")
    require(not (header and columns) or header == columns, "Declared columns conflict with header")
    columns = header or columns
    data = np.asarray(rows, dtype="<f8")
    if saved is not None:
        require(metadata is None, "Cannot override an exported interpretation")
        require(isinstance(saved, dict) and saved.pop("columns", None) == list(columns),
                "Exported column binding changed")
        metadata, source["parent"] = _envelope(saved, kind, sha256(data.tobytes()).hexdigest())
    meta = _metadata(metadata)
    if rew and len(columns) == 3 and not np.any(data[:, 2]) and "phase_measured" not in meta:
        # REW also writes an all-zero column for a measurement without phase.
        meta["phase_measured"] = False
        source["limitation"] = "All-zero REW phase may be a placeholder"
    if meta.get("phase_measured") and kind == "response":
        require(len(columns) == 3, "Missing declared phase column")
    return AcousticData(kind, columns, data, metadata=meta, source=source)


def write_table(table: AcousticData, path, *, layout="csv"):
    """Export a new, recoverable table without following any embedded paths."""
    require(table.kind not in _AUDIO and layout in _DELIMITERS, "Invalid table layout")
    delimiter = _DELIMITERS[layout]
    doc = dict(json.loads(table._binding), columns=list(table.columns))
    if layout == "rew":
        require(table.columns in (("hz", "spl_db"), ("hz", "spl_db", "phase_deg")),
                "REW export requires SPL dB and optional degrees")
        header = "* Freq(Hz) SPL(dB)"
        if len(table.columns) == 3:
            header += " Phase(degrees)"
            doc["metadata"].setdefault("phase_measured", True)
    else:
        header = delimiter.join(table.columns)
    lines = ["* " + _MARKER + encode(doc).decode(), header]
    lines.extend(delimiter.join(format(v, ".17g") for v in row) for row in table.data)
    payload = ("\n".join(lines) + "\n").encode()
    publish_snapshot(path, payload)
    return dict(path=str(path), sha256=sha256(payload).hexdigest(), size_bytes=len(payload), layout=layout)


def read_audio(path, *, kind="recording", channel=0, start_frame=0, stop_frame=None,
               metadata=None, raw=None) -> AcousticData:
    """Capture a single explicitly selected channel on the native source timeline."""
    require(kind in _AUDIO, "Use recording or impulse for audio")
    with open_audio(path, raw=raw) as recording:
        selected = recording.select(start_frame, stop_frame, [channel])
        source = selected.summary()
        source["size_bytes"] = Path(path).stat().st_size
        rate = recording.metadata.rate_hz
        if isinstance(metadata, dict) and metadata.get("schema") == "acoustic-wav/1":
            saved = snapshot(metadata)
            del saved["schema"]
            meta, source["parent"] = _envelope(saved, kind, recording.metadata.sha256)
        else:
            meta = _metadata(metadata)
        require(meta.get("rate_hz", rate) == rate, "Conflicting audio sample rate")
        meta["rate_hz"] = rate
        if meta.get("time_origin_s") is not None:
            meta["time_origin_s"] += selected.start_frame / rate
        return AcousticData(kind, ("sample_fs",), selected.samples, metadata=meta, source=source)


def write_audio(audio: AcousticData, directory):
    """Export an IEEE float64 mono WAV and an explicitly supplied, bound sidecar."""
    require(audio.kind in _AUDIO, "Audio export requires a recording or impulse")
    dest = _destination(directory)
    with tempfile.TemporaryDirectory(dir=dest.parent, ignore_cleanup_errors=True) as root:
        wav, sidecar = Path(root) / "samples.wav", Path(root) / "metadata.json"
        with staged_wav(wav, audio.rate_hz, 1, len(audio.samples), lambda: iter((audio.data,))) as (_, result):
            doc = dict(json.loads(audio._binding), schema="acoustic-wav/1", payload_sha256=result["sha256"])
            sidecar.write_bytes(encode(doc))
        _publish(dest, [wav, sidecar])
    return {"wav": str(dest / wav.name), "metadata": str(dest / sidecar.name), **result}
