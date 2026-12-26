"""Frozen acoustic comparisons on one unshifted clock and independent saved takes."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy import signal

from .._record_json import digest as validate_digest, encode, fields, fingerprint, sequence, words
from ..acoustics._common import within_distance
from ..acoustics.exchange import (
    _distinct_positions, _metadata, _placement_difference, _reference_differences, _reference_tap,
    _spectral_limit, _supported_bins,
)
from ..acoustics.quality import covers, evidence_ids, verify as verify_quality
from ..acoustics.spatial import _placement, _positions
from ..acoustics.timing import arrivals
from ._io import document, fresh_directory, integer, number, publish, require
from .artifacts import load_variant
from .design import _curve, _grid
from .eligibility import decide
from .graph import Graph, compare_graphs
from .simulation import Limits, compare_samples, read_recording, render
from .verification import READ_ERRORS, sample_identity

_ARMS = ("baseline", "candidate")


def _record(kind, **values):
    doc = dict(kind=kind, version=1, **values)
    return dict(doc, id=fingerprint(doc))


def _read(directory, kind):
    row = document(Path(directory) / f"{kind}.json")
    require(row["kind"] == kind and type(row["version"]) is int and row["version"] == 1
            and row["id"] == fingerprint({k: v for k, v in row.items() if k != "id"}),
            f"Missing or changed {kind} record")
    return row


def _write(directory, row):
    publish(Path(directory) / (row["kind"] + ".json"), row)
    return row


def _names(values, name):
    require(values and all(type(v) is str and v.strip() for v in values)
            and len(set(values)) == len(values), f"Use distinct {name}")
    return set(values)


def _mask(plan, bands, *, partition=False):
    """Use a shared endpoint in the higher band only for disjoint score partitions."""
    hz = np.asarray(plan["hz"])
    previous = -1
    masks = []
    upper = plan["rate_hz"] / 2 if "rate_hz" in plan else 1e30
    for low, high in bands:
        require(previous <= number(low, "lower Hz", 0) < number(high, "upper Hz", 0, upper),
                "Use ordered, non-overlapping support")
        if low == previous:
            masks[-1] &= hz < low
        masks.append((low <= hz) & (hz <= high))
        previous = high
    if partition:
        require(masks and all(m.any() for m in masks) and np.logical_or.reduce(masks).all(),
                "Include every frequency in a nonempty comparison band")
        return masks
    return np.logical_or.reduce(masks) if masks else np.zeros(len(hz), dtype=bool)


def _groups(plan):
    return {**{k: [k] for k in plan["routes"]}, **plan["pairs"], "system": sorted(plan["routes"])}


def _validate(plan):
    fields(plan, "version claim origin rate_hz baseline hz bands_hz target_db gate_frames stimulus "
           "routes pairs conditions criteria positions fit models controls", "seats matched profile")
    integer(plan["version"], "prediction version", 1, 1)
    words(plan, "claim")
    validate_digest(plan["baseline"], "baseline")
    if "profile" in plan:
        validate_digest(plan["profile"], "equipment profile")
    require(plan["origin"] in ("simulated", "measured"), "Declare simulated or measured observations")
    require(type(plan.get("matched", False)) is bool, "Use a boolean matched-level option")
    conditions = plan["conditions"]
    words(conditions, "chain time_reference level_reference level_unit")
    number(conditions["level"], "reference level")
    number(conditions["temperature_c"], "temperature C", -100, 100)
    _names(sequence(plan["controls"], "controls"), "control identities")
    criteria = plan["criteria"]
    fields(criteria, "max_bias_db max_rms_db max_repeat_db min_benefit_db uncertainty_db "
           "floor_fs digital_limit_fs", "max_phase_deg")
    if "max_phase_deg" in criteria:
        number(criteria["max_phase_deg"], "phase limit", 0, 180)
    for field in ("max_bias_db", "max_rms_db", "max_repeat_db", "uncertainty_db"):
        number(criteria[field], field, 0, 300)
    number(criteria["min_benefit_db"], "minimum benefit", 1e-12, 300)
    number(criteria["floor_fs"], "spectral floor", 1e-15, 1)
    if criteria["digital_limit_fs"] is not None:
        number(criteria["digital_limit_fs"], "digital limit", 0, 1)
    rate = integer(plan["rate_hz"], "rate")
    hz = _grid(plan["hz"])
    require(hz[-1] <= rate / 2, "Unsupported prediction frequency")
    _curve(plan["target_db"], len(hz), "verification target")
    _mask(plan, plan["bands_hz"], partition=True)
    start, stop = plan["gate_frames"]
    integer(start, "gate start", 0)
    integer(stop, "gate stop", start + 1)
    require((stop - start) * len(hz) <= 8_000_000, "Split a large gated response")
    stimulus = [number(v, "impulse weight", -1, 1) for v in plan["stimulus"]]
    require(any(stimulus), "Use nonzero coherent excitation")
    routes, pairs = plan["routes"], plan["pairs"]
    _names([*routes, *pairs, "system"], "driver, pair and system roles")
    require(routes and len(set(routes.values())) == len(routes), "Use distinct outputs")
    for channel in routes.values():
        integer(channel, "output", 0, 63)
    for pair in pairs.values():
        require(isinstance(pair, list) and len(pair) == 2 and len(set(pair)) == 2
                and set(pair) <= routes.keys(), "Specify pairs of distinct drivers")

    # A07 identities exclude display labels, position role and equipment name.
    points = _positions(deepcopy(plan["positions"]))
    fit = {k for k, p in points.items() if p["role"] == "fit"}
    reserved = points.keys() - fit
    require(reserved and set(plan["fit"]) == fit and set(plan["models"]) == reserved,
            "Reserve complete positions independently of every fitting location")
    seats = {p["seat"] for p in points.values()}
    require(seats == {points[k]["seat"] for k in reserved}, "Reserve checks for every seat")
    if "seats" in plan:
        require(set(plan["seats"]) == seats, "Supply every seat's weight and limit")
        for options in plan["seats"].values():
            fields(options, "weight max_regression_db")
            number(options["weight"], "seat weight", 1e-12)
            number(options["max_regression_db"], "seat limit", 0, 300)
    sources = []
    for row in plan["fit"].values():
        fields(row, "source repeats conditions")
        require(encode(row["conditions"]) == encode(conditions), "Incompatible repeat conditions")
        sources.extend([row["source"], *sequence(row["repeats"], "unchanged controls")])
    for drivers in plan["models"].values():
        require(drivers.keys() == routes.keys(), "Incomplete model routes")
        for model in drivers.values():
            fields(model, "source tap support_hz")
            require(model["tap"] in ("post_dsp", "includes_baseline"), "Specify the measurement tap")
            _mask(plan, model["support_hz"])
            sources.append(model["source"])
    _names(sources, "fitting, repeat and model takes")
    return points


class _Takes:
    """Open only explicitly mapped sources at their authorized phase, once per assessment."""

    def __init__(self, plan, paths, expected=None):
        self.plan = plan
        self.paths = paths
        self.expected = expected
        self.records = {}
        self._files = set()
        self._digests = set()
        self._owners = {}
        self._placements = []
        self._reference = None
        self.origin_s = 0.

    def _claim(self, key, digest, identities):
        # A fitting repeat occurs twice by design, as an A06 row and its
        # actual WAV. Both must identify the same source, with no other owner.
        for identity in identities:
            require(self._owners.setdefault(identity, digest) == digest, f"Reused measured evidence for {key}")

    def placement(self, observed):
        # Two readings can each fall within the planned tolerance and still
        # disagree with one another. Compare every pair, including both arms.
        location = ("position", "frame", "xyz_m", "precision_m", "seat", "orientation")
        observed = {k: observed.get(k) for k in location}
        if observed in self._placements:
            return
        for earlier in self._placements:
            if earlier["position"] == observed["position"]:
                difference = _placement_difference(earlier, observed)
                require(not difference, difference)
            else:
                require(_distinct_positions(earlier, observed), "Overlapping measured placements")
        self._placements.append(observed)

    def _conditions(self, key, report, point, confirmed, samples):
        policy = report["policy"]
        rate = self.plan["rate_hz"]
        observed = _metadata({"rate_hz": rate, **policy["conditions"]})
        for name, value in {**self.plan["conditions"], "position": point["id"],
                            "orientation": point["orientation"], "seat": point["seat"]}.items():
            require(encode(observed.get(name)) == encode(value), f"Changed {key} {name}")
        require(all(observed.get(k) is not None for k in ("xyz_m", "frame", "precision_m")),
                f"Missing measured coordinates, frame or precision for {key}")
        _placement(observed, point, confirmed)
        reason = _spectral_limit(observed)
        require(not reason, reason)
        origin = observed.get("time_origin_s")
        require(origin is not None, f"Missing time origin for {key}")
        timing = observed.get("timing", {})
        require(observed["rate_hz"] == timing.get("reference_rate_hz", rate) == rate,
                f"Changed measurement rate for {key}")
        if timing.get("known_arrival_frame") is not None:
            anchor = integer(timing["known_arrival_frame"], "known arrival frame", 0, len(samples)-1)
            found = arrivals(samples)[0]
            require(len(found) and abs(found[0] - anchor) <= 1, f"Arrival disagrees with known anchor for {key}")
        tap = _reference_tap(observed)
        for row in report["observations"]:
            provenance = row.get("provenance", {})
            require(not provenance.get("timing_limits"), f"Unresolved transfer timing for {key}")
            grid = provenance.get("phase_grid")
            if grid:
                require(grid["rate_hz"] == rate and grid["time_reference"] == observed["time_reference"]
                        and tap in (None, grid["reference_tap"]), f"Conflicting transfer phase grid for {key}")
                tap = grid["reference_tap"]
        acquisition = {k: policy[k] for k in ("method", "control", "units")}
        acquisition.update(reference_tap=tap)
        for field in ("stimulus", "window", "smoothing", "calibration"):
            acquisition[field] = observed.get(field)
        if self._reference is None:
            self.origin_s = origin
            self._reference = (acquisition, timing)
        else:
            # G07 uses one frame gate. A phase rotation cannot put differently
            # cropped inputs onto the same absolute gate.
            previous, witness = self._reference
            require(origin == self.origin_s, f"Changed time origin for {key}")
            for name, value in acquisition.items():
                require(value == previous[name], f"Changed measurement {name} for {key}")
            differences = _reference_differences(witness, timing)
            require(not differences, ", ".join(differences))
        self.placement(observed)
        return observed

    def read(self, key, *, channels=1, point=None, role=None, confirmed=None):
        require(isinstance(key, str) and key.strip() and key not in self.records,
                f"Missing or reused take {key}")
        if self.expected is not None:
            require(key in self.expected, f"Original verification lacks {key}")
        path = self.paths[key]
        path = Path(path["path"] if isinstance(path, dict) else path)
        info = path.stat()
        location = (info.st_dev, info.st_ino)
        require(location not in self._files, f"File alias reused for {key}")
        self._files.add(location)
        values, summary = read_recording(path, self.plan["rate_hz"], channels)
        source = summary["source"]
        require(not source["lossy"] and len(values) >= self.plan["gate_frames"][1],
                f"Require a lossless, complete impulse for {key}")
        record = {k: source[k] for k in ("sha256", "rate_hz", "channels", "frame_count", "encoding")}
        digest = record["sha256"]
        if self.plan["origin"] == "measured":
            require(digest not in self._digests, f"Reused measured material for {key}")
            self._digests.add(digest)
            # Compare the complete decoded take, including samples outside
            # the gate. Treat both signs of silence as the same value.
            record["samples_sha256"] = sample_identity(values + 0.)["sha256"]
            self._claim(key, digest, (digest, record["samples_sha256"]))

        support = np.ones(len(self.plan["hz"]), dtype=bool)
        uncertainty = 0.
        if self.plan["origin"] == "measured" and role:
            supplied = self.paths[key]
            require(isinstance(supplied, dict) and "quality" in supplied,
                    f"Supply current measured quality for {key}")
            quality = supplied["quality"]
            report = verify_quality(quality if isinstance(quality, dict) else document(quality))
            record["quality"] = report["id"]
            primary = [r for r in report["observations"] if r["role"] != "repeat"]
            require(len(primary) == 1 and primary[0]["role"] == role and primary[0]["source"] == digest,
                    f"Unverified measured identity or use of {key}")
            for row in report["observations"]:
                self._claim(key, row["source"], evidence_ids(row))
            observed = self._conditions(key, report, point, confirmed, values[:, 0])
            record["time_origin_s"] = self.origin_s
            frequencies = np.asarray(self.plan["hz"])
            support &= _supported_bins(frequencies, observed.get("supported_hz"))
            for purpose in ("tonal", "alignment"):
                support &= [covers(report, purpose, hz, hz) for hz in self.plan["hz"]]
            # A broader A06 allowance cannot relax the frozen trial limit.
            for band in report["bands"]:
                span = band["repeat_span_db"]
                if span is None or span > self.plan["criteria"]["max_repeat_db"]:
                    low, high = band["band_hz"]
                    support &= (frequencies < low) | (frequencies > high)
            repeats = [r["source"] for r in report["observations"] if r["role"] == "repeat"]
            for other in repeats:
                validate_digest(other, "repeat identity")
                require(other not in self._digests, f"Reused measured control for {key}")
                if role != "fit":
                    self._digests.add(other)
            record["repeat_sources"] = sorted(repeats)
            uncertainty = max((b["uncertainty_db"] or 0. for b in report["bands"]), default=0.)

        if self.expected is not None:
            require(record == self.expected[key], f"Source changed at {key}")
        self.records[key] = record
        return values, support, uncertainty


def _spectrum(plan, impulse, origin_s):
    """DFT of a *processed* gated impulse. Preserve the actual start on the common clock."""
    start, stop = plan["gate_frames"]
    hz = np.asarray(plan["hz"])
    times = np.arange(start, stop) / plan["rate_hz"]
    result = np.empty(len(hz), dtype=complex)
    for i in range(0, len(hz), 8):
        exponent = (-2j * np.pi * hz[i:i+8, None]) * times
        result[i:i+8] = np.exp(exponent) @ impulse[start:stop]
    if origin_s:
        result *= np.exp(-2j * np.pi * hz * origin_s)
    require(np.isfinite(result).all(), "Nonfinite predicted or measured spectrum")
    return result


def _levels(plan, values):
    return [float(20 * np.log10(abs(v))) if abs(v) > plan["criteria"]["floor_fs"] else None
            for v in values]


def _reserve(plan, takes):
    points = _validate(plan)
    controls = {}
    uncertainty = plan["criteria"]["uncertainty_db"]
    for key, row in plan["fit"].items():
        levels, noise, reference, phase = [], 0., None, 0.
        for i, name in enumerate([row["source"], *row["repeats"]]):
            values, mask, error = takes.read(name, point=points[key], role="fit" if i == 0 else None)
            spectrum = _spectrum(plan, values[:, 0], takes.origin_s)
            if reference is None:
                reference = spectrum
            phase = max(phase, float(max(abs(np.angle(spectrum * reference.conj(), deg=True)))))
            current = _levels(plan, spectrum)
            require(mask.all() and None not in current, f"Unsupported unchanged control at {key}")
            noise = max(noise, error)
            levels.append(current)
        if plan["origin"] == "measured":
            actual = sorted(takes.records[k]["sha256"] for k in row["repeats"])
            require(actual == takes.records[row["source"]]["repeat_sources"],
                    f"Unverified measured repeats at {key}")
        if "max_phase_deg" in plan["criteria"]:
            require(phase <= plan["criteria"]["max_phase_deg"], f"Repeated phase mismatch at {key}")
        span = np.ptp(levels, axis=0)
        require(max(span) <= plan["criteria"]["max_repeat_db"], f"Unstable repeated control at {key}")
        controls[key] = {"levels_db": levels, "repeat_span_db": span.tolist(),
                         "max_phase_change_deg": phase, "uncertainty_db": noise}
        uncertainty = max(uncertainty, float(max(span)), noise)
    return _record("reservation", plan=plan, points=points, repeats=controls,
                   uncertainty_db=uncertainty, sources=deepcopy(takes.records))


def reserve_prediction(directory, plan, *, sources):
    """Reserve before fitting. Only consume the named fitting and unchanged-repeat WAVs."""
    plan = deepcopy(plan)
    with fresh_directory(directory) as stage:
        return _write(stage, _reserve(plan, _Takes(plan, sources)))


def _variant(directory, plan):
    rate = plan["rate_hz"]
    outputs = list(plan["routes"].values())
    decision = decide(directory, "prediction", rates=[rate], outputs=outputs)
    require(decision["status"] == "eligible", f"Unsupported prediction: {decision['reasons']}")
    variant = load_variant(directory, rate)
    require(variant.binding == decision["variants"][str(rate)]["binding"], "Graph changed during prediction")
    graph = variant.graph
    require(len(plan["stimulus"]) == graph.inputs and set(outputs) == set(range(graph.outputs)),
            "Map every input and output of the full-system comparison")
    return variant


def _digital(plan, graph):
    """Cold response on the source clock, including every sample before the gate."""
    x = np.asarray([plan["stimulus"]])
    return render(graph, x, tail_frames=plan["gate_frames"][1] - 1)


def _increment(graph, change, channel, data):
    if not change:
        return data
    before, after = change["before"], change["after"]
    # Reuse a measured path only when the exact realized path remains a prefix.
    # A changed upstream pole, mixer or delay would require an unproved inverse.
    if after[:len(before)] != before or any(s["kind"] == "mixer" for s in after[len(before):]):
        return None
    indices = graph.routes()[channel]["stages"][len(before):]
    suffix = tuple(replace(graph.stages[i], channels=(0,)) for i in indices)
    return render(Graph(graph.rate_hz, 1, 1, graph.block_size, suffix), data[:, None])[:, 0]


def _predict(plan, graph, changes, drivers, digital, origin_s):
    stop = plan["gate_frames"][1]
    paths = {}
    for role, (model, raw, support, noise) in drivers.items():
        channel = plan["routes"][role]
        if model["tap"] == "post_dsp":
            processed = signal.convolve(raw, digital[:, channel])[:stop]
        else:
            processed = _increment(graph, changes.get(channel), channel, raw)
        paths[role] = (processed, support, noise)
    groups = {}
    for group, names in _groups(plan).items():
        mask = np.logical_and.reduce([paths[name][1] for name in names])
        uncertainty = max(paths[name][2] for name in names)
        missing = [n for n in names if paths[n][0] is None]
        if missing:
            groups[group] = {"withheld": f"Unsupported inverse for {missing}",
                             "support": [False] * len(mask)}
            continue
        # Sum the physical impulses before applying the common absolute gate.
        total = sum(paths[name][0] for name in names)
        response = _spectrum(plan, total, origin_s)
        levels = _levels(plan, response)
        mask &= [v is not None for v in levels]
        groups[group] = {"support": mask.tolist(), "levels_db": levels,
                         "real": response.real.tolist(), "imag": response.imag.tolist(),
                         "uncertainty_db": uncertainty}
    return groups


def _freeze(reservation, candidate, baseline, takes):
    plan = reservation["plan"]
    require(_reserve(plan, takes)["id"] == reservation["id"], "Fitting or repeated source changed")
    variants = {arm: _variant(path, plan) for arm, path in zip(_ARMS, (baseline, candidate))}
    require(variants["baseline"].binding == plan["baseline"], "Reserved baseline changed")
    difference = compare_graphs(variants["baseline"].graph, variants["candidate"].graph)
    changes = {row["channel"]: row for row in difference["outputs"]}
    digital = {arm: _digital(plan, v.graph) for arm, v in variants.items()}
    predictions = {
        arm: {"variant": v.binding, "graph": v.graph.binding, "config": v.record["config"],
              "kernels": v.record["kernels"], "positions": {}}
        for arm, v in variants.items()}
    for key, rows in plan["models"].items():
        drivers = {}
        for role, model in rows.items():
            data, support, noise = takes.read(model["source"], point=reservation["points"][key],
                                              role="verification")
            support &= _mask(plan, model["support_hz"])
            drivers[role] = (model, data[:plan["gate_frames"][1], 0].copy(), support, noise)
        for arm, variant in variants.items():
            predictions[arm]["positions"][key] = _predict(
                plan, variant.graph, changes if arm == "candidate" else {}, drivers, digital[arm], takes.origin_s)
    frozen = _record("frozen", reservation=reservation["id"], graph_difference=difference,
                     predictions=predictions, sources=deepcopy(takes.records))
    return frozen, digital


def freeze_prediction(directory, candidate, baseline, *, sources):
    """Fix the graph pair and calculate reserved predictions before verification reads."""
    reservation = _read(directory, "reservation")
    takes = _Takes(reservation["plan"], sources)
    frozen, _ = _freeze(reservation, candidate, baseline, takes)
    return _write(directory, frozen)


def _stats(errors):
    v = np.asarray(errors, dtype=float)
    return {"bias_db": float(np.mean(v)), "rms_db": float(np.sqrt(np.mean(v**2))),
            "mean_absolute_db": float(np.mean(abs(v))), "max_absolute_db": float(max(abs(v)))}


def discrepancy(hz, bands_hz, predicted_db, observed_db, *, max_bias_db, max_rms_db, matched=False):
    """Absolute errors first. A secondary level fit never influences the acceptance tests."""
    grid = _grid(hz)
    n = len(grid)
    number(max_bias_db, "maximum bias", 0, 300)
    number(max_rms_db, "maximum RMS error", 0, 300)
    masks = _mask({"hz": hz}, bands_hz, partition=True)
    require(n == len(predicted_db) == len(observed_db), "Incomplete discrepancy grid")
    def _value(v):
        return number(v.item() if isinstance(v, np.generic) else v, "level dB")

    errors = [_value(b) - _value(a) if None not in (a, b) else None
              for a, b in zip(predicted_db, observed_db)]
    complete = None not in errors
    bands = []
    for bounds, mask in zip(bands_hz, masks):
        values = [e for e, used in zip(errors, mask) if used]
        valid = [e for e in values if e is not None]
        item = {"band_hz": bounds, "coverage": len(valid) / len(values), "status": "inconclusive"}
        if len(valid) == len(values):
            item.update(_stats(valid))
            passed = abs(item["bias_db"]) <= max_bias_db and item["rms_db"] <= max_rms_db
            item["status"] = "valid" if passed else "invalid"
        bands.append(item)
    absolute = _stats(errors) if complete else None
    secondary = None
    if matched and complete:
        offset = absolute["bias_db"]
        secondary = {"removed_db": offset, **_stats(np.asarray(errors) - offset)}
    return {"error_db": errors, "absolute": absolute, "matched": secondary, "bands": bands,
            "passed": all(item["status"] == "valid" for item in bands)}


def _validate_observations(plan, observations):
    fields(observations, "version claim origin controls runs")
    integer(observations["version"], "observation version", 1, 1)
    require(observations["claim"] == plan["claim"] and observations["origin"] == plan["origin"],
            "Wrong verification claim or evidence type")
    require(observations["runs"].keys() == set(_ARMS), "Verify candidate and baseline independently")
    require(observations["controls"].keys() == set(plan["controls"]), "Missing required verification control")
    for record in observations["controls"].values():
        fields(record, "source status revision")
        words(record, "source")
        integer(record["revision"], "control revision")
        require(record["status"] in ("passed", "failed", "pending"), "Unknown control outcome")
    labels = []
    for run in observations["runs"].values():
        fields(run, "variant conditions positions", "digital")
        require(run["positions"].keys() == plan["models"].keys(), "Verify each reserved position")
        if "digital" in run:
            require(plan["criteria"]["digital_limit_fs"] is not None, "Undeclared digital comparison")
            labels.append(run["digital"])
        for position in run["positions"].values():
            fields(position, "orientation xyz_m groups")
            require(position["groups"].keys() == _groups(plan).keys(),
                    "Supply independent solo, pair and system measurements")
            for actual in position["groups"].values():
                fields(actual, "source support_hz")
                labels.append(actual["source"])
    return _names(labels, "independent verification takes")


def _compare(plan, prediction, actual, point, takes, confirmed):
    require("withheld" not in prediction, prediction.get("withheld"))
    data, support, noise = takes.read(actual["source"], point=point, role="verification", confirmed=confirmed)
    support &= _mask(plan, actual["support_hz"])
    values = _spectrum(plan, data[:, 0], takes.origin_s)
    levels = _levels(plan, values)
    support &= [v is not None for v in levels]
    expected = np.asarray(prediction["real"]) + 1j * np.asarray(prediction["imag"])
    common = np.logical_and(prediction["support"], support)
    phase = np.angle(values * expected.conj(), deg=True)
    limits = plan["criteria"]
    errors = discrepancy(plan["hz"], plan["bands_hz"],
                         [v if ok else None for v, ok in zip(prediction["levels_db"], common)],
                         [v if ok else None for v, ok in zip(levels, common)],
                         max_bias_db=limits["max_bias_db"], max_rms_db=limits["max_rms_db"],
                         matched=plan.get("matched", False))
    if "max_phase_deg" in limits:
        errors["phase_passed"] = bool(common.all() and max(abs(phase)) <= limits["max_phase_deg"])
        errors["passed"] &= errors["phase_passed"]
    return {"source": actual["source"], "observed_db": levels, "observed_support": support.tolist(),
            "predicted_db": prediction["levels_db"], "predicted_support": prediction["support"],
            "unsupported_hz": [f for f, ok in zip(plan["hz"], common) if not ok],
            "phase_error_deg": [float(x) if ok else None for x, ok in zip(phase, common)],
            "uncertainty_db": noise + prediction["uncertainty_db"], **errors}


def _position(point, location):
    coords = [number(v, "placement", -1000, 1000) for v in location["xyz_m"]]
    require(len(coords) == 3 and within_distance(point["xyz_m"], coords, point["precision_m"])
            and location["orientation"] == point["orientation"], "Moved or reoriented verification point")


def _measurements(reservation, frozen, observations, digital, takes):
    plan = reservation["plan"]
    failures, missing, results = [], [], {}
    for control, row in observations["controls"].items():
        if row["status"] != "passed":
            (failures if row["status"] == "failed" else missing).append(f"{control} {row['status']}")
    for arm in _ARMS:
        run = observations["runs"][arm]
        predicted = frozen["predictions"][arm]
        result = {"observed_variant": run["variant"], "expected_variant": predicted["variant"],
                  "digital": None, "positions": {}}
        results[arm] = result
        if run["variant"] != predicted["variant"]:
            failures.append(f"{arm} observed graph differs from the frozen variant")
            continue
        if encode(run["conditions"]) != encode(plan["conditions"]):
            missing.append(f"{arm} measurement conditions changed")
            continue
        threshold = plan["criteria"]["digital_limit_fs"]
        if threshold is not None:
            try:
                expected = digital[arm]
                data, _, _ = takes.read(run["digital"], channels=expected.shape[1])
                result["digital"] = compare_samples(data[:len(expected)], expected, Limits(threshold))
                if not result["digital"]["passed"]:
                    failures.append(f"{arm} failed independent digital route check")
            except READ_ERRORS as exc:
                missing.append(f"{arm} digital check unavailable: {exc}")
        for key, location in run["positions"].items():
            point = reservation["points"][key]
            try:
                _position(point, location)
                if plan["origin"] == "measured":
                    takes.placement(dict(point, position=key, xyz_m=location["xyz_m"]))
            except READ_ERRORS as exc:
                missing.append(f"{arm} {key}: {exc}")
                continue
            groups = {}
            result["positions"][key] = groups
            for name, actual in location["groups"].items():
                prediction = predicted["positions"][key][name]
                try:
                    row = _compare(plan, prediction, actual, point, takes, location["xyz_m"])
                    if row["unsupported_hz"]:
                        missing.append(f"{arm} {key} {name} unequal or missing support")
                    elif not row["passed"]:
                        failures.append(f"{arm} {key} {name} outside prediction criteria")
                except READ_ERRORS as exc:
                    row = {"source": actual["source"], "passed": False, "withheld": str(exc)}
                    missing.append(f"{arm} {key} {name}: {exc}")
                groups[name] = row
    return results, failures, missing


def _benefit(reservation, results, verified):
    """Compare measured system errors to the fixed target only after per-seat limits."""
    plan = reservation["plan"]
    target = np.asarray(plan["target_db"])
    rows, seats, reasons = {}, {}, []
    threshold = plan["criteria"]["min_benefit_db"]
    if not verified:
        reasons.append("Prediction, source or control checks inconclusive or failed")
    for key in sorted(plan["models"]):
        pair = [results[arm]["positions"].get(key, {}).get("system") for arm in _ARMS]
        if not all(row and "observed_db" in row and not row["unsupported_hz"] for row in pair):
            reasons.append(f"Missing comparable system result at {key}")
            continue
        seat = reservation["points"][key]["seat"]
        before, after = [_stats(np.asarray(row["observed_db"]) - target)["rms_db"] for row in pair]
        error = reservation["uncertainty_db"] + sum(row["uncertainty_db"] for row in pair)
        rows[key] = {"seat": seat, "baseline_rms_db": before, "candidate_rms_db": after,
                     "change_db": before - after, "uncertainty_db": error,
                     "lower_bound_db": before - after - error}
    for seat in sorted({p["seat"] for p in reservation["points"].values()}):
        group = [k for k in rows if rows[k]["seat"] == seat]
        if not group:
            continue
        policy = plan.get("seats", {}).get(seat, {"weight": 1., "max_regression_db": 0.})
        worst = min(group, key=lambda k: rows[k]["lower_bound_db"])
        if rows[worst]["lower_bound_db"] < -policy["max_regression_db"]:
            upper = rows[worst]["change_db"] + rows[worst]["uncertainty_db"]
            state = "exceeded" if upper < -policy["max_regression_db"] else "unresolved"
            reasons.append(f"{seat} regression limit {state} at {worst}")
        metrics = {k: float(np.mean([rows[i][k] for i in group]))
                   for k in ("baseline_rms_db", "candidate_rms_db", "change_db",
                             "uncertainty_db", "lower_bound_db")}
        seats[seat] = {**policy, **metrics, "worst_position": worst,
                       "worst_lower_bound_db": rows[worst]["lower_bound_db"]}
    complete = len(rows) == len(plan["models"])
    worst = min(seats, key=lambda k: seats[k]["worst_lower_bound_db"]) if seats else None
    regional = {"change_db": None, "uncertainty_db": None, "lower_bound_db": None}
    if complete:
        for metric in regional:
            regional[metric] = float(np.average([row[metric] for row in seats.values()],
                                                weights=[row["weight"] for row in seats.values()]))
        if regional["lower_bound_db"] < threshold:
            reasons.append("Benefit below the prespecified minimum after uncertainty")
    return {"positions": rows, "seats": seats, "worst_seat": worst, **regional,
            "minimum_db": threshold, "benefit_supported": not reasons, "reasons": reasons}


def _assessment(reservation, frozen, consumed, digital, takes):
    plan = reservation["plan"]
    observations = consumed["observations"]
    labels = _validate_observations(plan, observations)
    require(not labels & frozen["sources"].keys(), "Verification reused fitting or model material")
    results, failures, missing = _measurements(reservation, frozen, observations, digital, takes)
    status = "disagreed" if failures else "withheld" if missing else "verified"
    return _record("assessment", claim=plan["claim"], origin=plan["origin"], rate_hz=plan["rate_hz"],
                   frozen=frozen["id"], consumed=consumed["id"], controls=observations["controls"],
                   sources=takes.records, graph_difference=frozen["graph_difference"],
                   comparisons=results, status=status, reasons=failures + missing,
                   benefit=_benefit(reservation, results, status == "verified"))


def _replay(directory, candidate, baseline, sources, expected=None):
    reservation = _read(directory, "reservation")
    previous = _read(directory, "frozen")
    takes = _Takes(reservation["plan"], sources, expected)
    current, digital = _freeze(reservation, candidate, baseline, takes)
    require(current["id"] == previous["id"], "Graph, kernels, reference or prediction source changed")
    return reservation, previous, digital, takes


def _present(directory, plan, assessment, *, original=None, stale=None):
    """Retain original observations. Late withdrawals change current credit only."""
    row = deepcopy(assessment)
    withdrawn = []
    for name in row["controls"]:
        kind = "withdrawal-" + fingerprint(name)
        if (Path(directory) / (kind + ".json")).exists():
            amendment = _read(directory, kind)
            require(amendment["control"] == name and amendment["consumed"] == row["consumed"],
                    "Changed verification control history")
            withdrawn.append(amendment)
    if withdrawn or stale:
        row["status"] = "withheld"
        if stale:
            row["reasons"].append(stale)
        row["reasons"].extend(f"{r['control']} withdrawn: {r['reason']}" for r in withdrawn)
        row["benefit"]["benefit_supported"] = False
        row["benefit"]["reasons"].append("Original verification no longer current")
    row["withdrawals"] = withdrawn
    row["assessment"] = original or row["id"]
    row["proof"] = {"source": row["assessment"], "claim": row["claim"], "origin": row["origin"],
                    "control": row["comparisons"]["baseline"]["expected_variant"],
                    "candidate": row["comparisons"]["candidate"]["expected_variant"],
                    "rate_hz": row["rate_hz"], "profile": plan.get("profile"),
                    "conditions": plan["conditions"], "hz": plan["hz"], "bands_hz": plan["bands_hz"],
                    "positions": sorted(plan["models"]), "independent": row["status"] == "verified",
                    "benefit_supported": row["benefit"]["benefit_supported"]}
    row["review_id"] = fingerprint(row)
    return row


def verify_prediction(directory, candidate, baseline, observations, *, sources):
    """Claim the entire reservation before reading any independent verification waveform."""
    require(not (Path(directory) / "consumed.json").exists(), "Reservation already consumed")
    reservation, frozen, digital, takes = _replay(directory, candidate, baseline, sources)
    plan = reservation["plan"]
    observations = deepcopy(observations)
    labels = _validate_observations(plan, observations)
    require(not labels & frozen["sources"].keys(), "Verification reused fitting or model material")
    # Exclusive publication is the release point. Concurrent or interrupted
    # consumers can never treat the same material as fresh verification.
    consumed = _write(directory, _record("consumed", frozen=frozen["id"], observations=observations,
                                         positions=sorted(plan["models"])))
    row = _write(directory, _assessment(reservation, frozen, consumed, digital, takes))
    return _present(directory, plan, row)


def review_prediction(directory, candidate, baseline, *, sources):
    """Recompute the original result with current bytes, controls and no new independent use."""
    prior = _read(directory, "assessment")
    consumed = _read(directory, "consumed")
    reservation = _read(directory, "reservation")
    plan = reservation["plan"]
    require(prior["consumed"] == consumed["id"] and consumed["frozen"] == prior["frozen"],
            "Mismatched verification history")
    try:
        reservation, frozen, digital, takes = _replay(directory, candidate, baseline, sources, prior["sources"])
        require(frozen["id"] == prior["frozen"], "Changed frozen prediction")
        current = _assessment(reservation, frozen, consumed, digital, takes)
    except READ_ERRORS as exc:
        return _present(directory, plan, prior, stale=f"Unable to verify current bindings: {exc}")
    stale = "Current replay differs from saved verification" if prior["id"] != current["id"] else None
    return _present(directory, plan, current, original=prior["id"], stale=stale)


def revoke_control(directory, control, reason, *, source):
    """Append a sticky control withdrawal while retaining original measurements and revisions."""
    consumed = _read(directory, "consumed")
    prior = consumed["observations"]["controls"][control]
    words({"source": source, "reason": reason}, "source reason")
    return _write(directory, _record("withdrawal-" + fingerprint(control), control=control, source=source,
                                     reason=reason, consumed=consumed["id"], revision=prior["revision"] + 1,
                                     previous=prior))


def verify_benefit(directory, candidate, baseline, *, sources, proof, rate, profile, band_hz=None):
    """Admission rechecks the owner-selected source mapping, never locators in an old report."""
    report = review_prediction(directory, candidate, baseline, sources=sources)
    require(encode(proof) == encode(report["proof"]) and report["status"] == "verified"
            and report["benefit"]["benefit_supported"] and report["graph_difference"]["outputs"],
            "Missing current independent benefit over the actual control")
    require(rate == proof["rate_hz"] and proof["profile"] == fingerprint(profile),
            "Benefit assessed for another rate or equipment profile")
    for key, value in profile["conditions"].items():
        require(encode(value) == encode(proof["conditions"].get(key)), f"Changed verification {key}")
    require(proof["origin"] == "measured" or profile["conditions"]["chain"] == "digital_virtual",
            "A simulation cannot verify benefit on physical equipment")
    if band_hz is not None:
        lower, upper = band_hz
        require(number(lower, "lower Hz", 0) < number(upper, "upper Hz", 0, rate / 2),
                "Invalid verification band")
        # The signed benefit and seat limits were evaluated on the *whole* frozen grid.
        # Coverage of a subinterval cannot transfer that result to a different objective.
        require(any(lower <= f <= upper for f in proof["hz"]), "No checked frequency in requested benefit band")
        require(all(lower <= f <= upper for f in proof["hz"]), "Requested band omits frozen scoring frequencies")
        covered = lower
        for low, high in proof["bands_hz"]:
            if low <= covered <= high:
                covered = high
        require(covered >= upper, "Insufficient verification coverage for requested benefit")
    return report["benefit"]
