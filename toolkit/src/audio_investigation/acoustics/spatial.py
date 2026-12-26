"""A sequential, single-microphone planner with explicit placement and holdout roles."""

import math

import numpy as np

from .._details import publish_snapshot
from .._record_json import encode, fields, fingerprint, read_json, words
from ._common import integer, label, number, require, snapshot, vector, within_distance
from .exchange import AcousticData, _distinct_positions
from .quality import evidence_ids, verify


def _xyz(value):
    require(isinstance(value, list) and len(value) == 3, "Use three Cartesian coordinates in metres")
    return [float(number(v, "coordinate", -1000, 1000)) or 0.0 for v in value]


def _position_key(position):
    # Exclude display labels, filenames, profile and role from physical identity.
    return fingerprint(dict(frame=position["frame"], xyz_m=position["xyz_m"]))


def _observed_positions(position, confirmed, conditions):
    """Keep both witnesses when available, falling back to the requested point."""
    coordinates = [v for v in (confirmed, conditions.get("xyz_m")) if v is not None]
    return [dict(position=position["id"], frame=position.get("frame", conditions.get("frame")),
                 xyz_m=_xyz(x) if x is not None else None,
                 precision_m=number(position.get("precision_m", conditions.get("precision_m", 0)),
                                    "position precision", 0, 10))
            for x in coordinates or [position.get("xyz_m")]]


def _preset(layout):
    seats = ("driver", "passenger") if layout in ("front", "profiles") else ("driver",)
    points = []
    for seat in seats:
        center = 0 if seat == "driver" else 0.65
        offsets = [("center", 0, 0, 0)]
        if layout != "point":
            offsets.extend([("left", -0.08, 0, 0), ("right", 0.08, 0, 0), ("forward", 0, 0.07, 0),
                            ("up", 0, 0, 0.055), ("check", 0.035, 0.03, 0.025)])
        for name, x, y, z in offsets:
            points.append(dict(id=f"{seat}-{name}", seat=seat, center=name == "center",
                               role="verification" if name == "check" else "fit",
                               frame="driver-head", xyz_m=[center+x, y, z], precision_m=0.005,
                               orientation="forward"))
    return points


def _positions(points):
    positions = {}
    require(isinstance(points, list) and 1 <= len(points) <= 256, "Supply 1 to 256 sequential positions")
    for p in points:
        fields(p, "id seat role frame xyz_m precision_m orientation center")
        words(p, "id seat role frame orientation")
        require(p["id"] not in positions, "Position ID reused")
        require(p["seat"] in ("driver", "passenger"), "Only driver and front passenger seats are in scope")
        require(p["role"] in ("fit", "verification"), "Declare a fitting or verification role")
        require(type(p["center"]) is bool and not (p["center"] and p["role"] != "fit"),
                "Centers are fitting points")
        number(p["precision_m"], "position precision", 0, 10)
        p["xyz_m"] = _xyz(p["xyz_m"])
        for earlier in positions.values():
            require(earlier["frame"] == p["frame"], "Use one explicit coordinate frame per layout")
            require(not within_distance(earlier["xyz_m"], p["xyz_m"], earlier["precision_m"], p["precision_m"]),
                    "Overlapping placements cannot supply independent positions")
        positions[p["id"]] = dict(p, key=_position_key(p))
    for seat in {p["seat"] for p in points}:
        require(sum(p["center"] and p["seat"] == seat for p in points) == 1,
                "Specify one fitting center per seat")
    return positions


def _bands(quality, hz):
    result = []
    for f in hz:
        choices = [b for b in quality["bands"] if b["band_hz"][0] <= f <= b["band_hz"][1]]
        if not choices or any(b["uses"].get("tonal", {}).get("status") != "valid" for b in choices):
            result.append(None)
        else:
            result.append(max(b["uncertainty_db"] for b in choices))
    return result


def curve_id(hz, response_db):
    """Bind the exact grid and measured values before assessing the observations."""
    frequencies = vector(hz, "frequencies")
    response = vector(response_db, "response dB")
    require(frequencies[0] > 0 and np.all(np.diff(frequencies) > 0) and len(frequencies) == len(response),
            "Use matching measurements and ordered positive frequencies")
    return fingerprint(dict(hz=frequencies.tolist(), response_db=response.tolist()))


def _placement(conditions, position, confirmed):
    """Labels cannot override contradictory measured location evidence."""
    if "frame" in position:
        require(conditions.get("frame", position["frame"]) == position["frame"],
                "Measurement frame differs from placement")
    if "precision_m" in conditions:
        precision = number(conditions["precision_m"], "measurement precision", 0, 10)
        require(precision <= position.get("precision_m", precision),
                "Measurement precision is too coarse for placement")
    if "xyz_m" in conditions:
        measured = _xyz(conditions["xyz_m"])
        if "xyz_m" in position:
            tolerance = position.get("precision_m", 0)
            require(within_distance(measured, _xyz(position["xyz_m"]), tolerance),
                    "Measured coordinates differ from the planned placement")
            if confirmed is not None:
                require(within_distance(measured, _xyz(confirmed), tolerance),
                        "Measured coordinates differ from the confirmed placement")


def _binding(q, source, role, position, hz, response, confirmed=None):
    """Match the actual fitting source, conditions, and curve to the verified quality report."""
    conditions = q["policy"]["conditions"]
    require(conditions.get("position") == position["id"], "Quality report position differs from placement")
    require(conditions.get("seat", position["seat"]) == position["seat"], "Quality seat differs")
    require(conditions.get("orientation", position["orientation"]) == position["orientation"],
            "Quality orientation differs")
    require(not conditions.get("moving"), "Moving observations cannot establish a fixed position")
    _placement(conditions, position, confirmed)
    primary = [r for r in q["observations"] if r["source"] == source and r["role"] == role]
    require(len(primary) == 1 and all(r["role"] in (role, "repeat") for r in q["observations"]),
            "Wrong source or reserved role for this position")
    # Bind per-band levels to the curve handed to adaptation and EQ. Use an
    # explicit full-grid binding when observations use a finer measurement grid.
    provenance = primary[0].get("provenance", {})
    require(isinstance(provenance, dict), "Invalid response provenance")
    if "curve_id" in provenance:
        require(provenance["curve_id"] == curve_id(hz, response),
                "Response does not match the quality curve")
    else:
        for item in primary[0]["bands"]:
            lo, hi = item["band_hz"]
            values = [v for f, v in zip(hz, response) if lo <= f <= hi]
            if values and item.get("level_db") is not None:
                # A band RMS cannot establish a notch's location. Permuting
                # any two bins preserves power while reversing the correction.
                require(all(abs(v - item["level_db"]) <= 1e-8 for v in values),
                        "Response does not match measured band level. Bind the exact curve for resolved detail")
    return _bands(q, hz)


def fit_uncertainty(row, hz):
    """Check a fitting row and return its minimum scatter per frequency, or None off support."""
    require(isinstance(row, dict) and row.get("role") == "fit" and not row.get("moving"),
            "A fixed fitting observation is required")
    q = verify(row.get("quality"))
    conditions = q["policy"]["conditions"]
    position = dict(id=label(row.get("position"), "fitting position"),
                    seat=row.get("seat", conditions.get("seat", "driver")),
                    orientation=row.get("orientation", conditions.get("orientation")))
    if "xyz_m" in row:
        position.update(xyz_m=_xyz(row["xyz_m"]), frame=label(row.get("frame"), "coordinate frame"),
                        precision_m=number(row.get("precision_m"), "position precision", 0, 10))
    frequencies = vector(hz, "frequencies")
    require(frequencies[0] > 0 and np.all(np.diff(frequencies) > 0), "Use ordered positive frequencies")
    curve = vector(row.get("response_db"), "response dB")
    require(len(curve) == len(frequencies) and np.max(abs(curve)) <= 300,
            "Supply a complete response on the fitting grid")
    return _binding(q, label(row.get("source"), "fitting source"), "fit", position,
                    frequencies.tolist(), curve.tolist(), row.get("confirmed_xyz_m"))


def fit_positions(row):
    """Keep the plan and the observed coordinates as separate comparisons."""
    quality = row.get("quality")
    conditions = quality["policy"]["conditions"] if quality is not None else {}
    point = dict(row, id=row["position"])
    confirmed = row.get("confirmed_xyz_m")
    if confirmed is not None:
        require("xyz_m" in row and within_distance(_xyz(confirmed), _xyz(row["xyz_m"]), row["precision_m"]),
                "Confirmed coordinates exceed the declared precision")
    observed = _observed_positions(point, confirmed, conditions)
    nominal = _observed_positions(point, None, {})[0] if "xyz_m" in row else observed[0]
    return nominal, observed


def _series_key(q):
    """Changing the signal path or criteria between points confounds spatial variation."""
    policy = q["policy"]
    local = {"position", "seat", "temperature_c", "time_s", "xyz_m", "precision_m"}
    common = {k: v for k, v in policy["conditions"].items() if k not in local}
    return fingerprint(dict(policy, conditions=common))


def _uncertainty(rows):
    spread = np.ptp([r["response_db"] for r in rows], axis=0)
    return np.maximum(spread, np.max([r["scatter_db"] for r in rows], axis=0))


class Layout:
    """A replayable request/confirmation protocol. No operation moves or records a microphone."""

    def __init__(self, frequencies_hz, *, layout="driver", positions=None, max_takes=12,
                 center_repeats=2, spatial_threshold_db=1, adaptive=True):
        hz = vector(frequencies_hz, "frequencies")
        require(hz[0] > 0 and np.all(hz[1:] > hz[:-1]), "Use a positive increasing frequency grid")
        integer(max_takes, "observation budget", 1, 2048)
        integer(center_repeats, "center repeats", 2, 128)
        number(spatial_threshold_db, "spatial threshold", 0, 300)
        require(type(adaptive) is bool, "Declare adaptive placement explicitly")
        require(layout in ("point", "driver", "front", "profiles", "manual"), "Unknown layout")
        require((layout == "manual") == (positions is not None), "Use manual layout for explicit coordinates")
        points = snapshot(positions) if positions is not None else _preset(layout)
        self._positions = _positions(points)
        self._centers = [p for p in self._positions.values() if p["center"]]
        self._plan = dict(frequencies_hz=hz.tolist(), layout=layout,
                          positions=points if layout == "manual" else None, max_takes=max_takes,
                          center_repeats=center_repeats, spatial_threshold_db=spatial_threshold_db,
                          adaptive=adaptive)
        self._events = []
        self._taken = []
        self._pending = None
        self._frozen = None
        self._sealed = None
        self._released = {}
        self._consumed = {}
        self._moving = []
        self._used = set()
        self._restart = 0

    @property
    def frequencies_hz(self):
        return list(self._plan["frequencies_hz"])

    def _fit(self):
        return [r for r in self._taken[self._restart:] if r["role"] == "fit"]

    def _at(self, p):
        return [r for r in self._fit() if r["position"] == p["id"]]

    def _drift(self):
        fit = self._fit()
        if len({_series_key(row["quality"]) for row in fit}) > 1:
            return "Conditions, acquisition method or quality criteria changed. Check the setup"
        for row in fit:
            if None in row["scatter_db"]:
                return "Invalid or incomplete tonal support. Check the setup"
        for center in self._centers:
            rows = self._at(center)
            if len(rows) < 2:
                continue
            count = self._plan["center_repeats"]
            unchanged = np.array([r["response_db"] for r in rows[:count]])
            spread = np.ptp(unchanged, axis=0)
            bound = min(r["quality"]["policy"]["max_repeat_db"] for r in rows)
            if np.any(spread > bound + 1e-10):
                return f"Unchanged {center['seat']} center exceeds the repeat limit"
            allowance = _uncertainty(rows[:count])
            for revisit in rows[count:]:
                change = np.abs(np.asarray(revisit["response_db"]) - np.median(unchanged, axis=0))
                excess = change - allowance
                if excess.max() > 1e-10:
                    k = int(excess.argmax())
                    return (f"{center['id']} drift at {self.frequencies_hz[k]:g} Hz exceeds unchanged "
                            f"repeat variation by {excess[k]:.4g} dB")
        return None

    def _priority(self, candidate, center, visited):
        """Prefer unexplored space near large changes that exceed measured scatter."""
        points = [p for p in visited if p["seat"] == candidate["seat"]]
        reference = np.median([r["response_db"] for r in self._at(center)], axis=0)
        base = _uncertainty(self._at(center))
        radius = max(math.dist(p["xyz_m"], center["xyz_m"]) for p in [*points, candidate])
        nearest = min(math.dist(p["xyz_m"], candidate["xyz_m"]) for p in points)
        novelty = min(1, nearest / radius)
        scores = []
        for point in points:
            if point["center"]:
                continue
            measurement = self._at(point)[0]
            delta = abs(np.asarray(measurement["response_db"]) - reference)
            supported = np.maximum(0, delta - base - measurement["scatter_db"])
            distance = math.dist(point["xyz_m"], candidate["xyz_m"])
            scores.append(float(supported.max()) * novelty / (1 + distance / radius))
        return max(scores, default=0)

    def _choose(self):
        if self._sealed:
            return "stop", None, "Assessment sealed"
        remaining = self._plan["max_takes"] - len(self._taken)
        if self._frozen:
            recorded = {t["position"] for t in self._taken if t["role"] == "verification"}
            for p in self._positions.values():
                if p["role"] == "verification" and p["id"] not in recorded:
                    if not remaining:
                        return "stop", None, "Observation budget exhausted"
                    return "place", p, "Independent check for frozen candidate"
            return "stop", None, "Verification sequence complete"
        if reason := self._drift():
            return "check_setup", None, reason
        reserve = sum(p["role"] == "verification" for p in self._positions.values())
        if remaining <= reserve:
            return "stop", None, "Fitting budget exhausted"
        fit = self._fit()
        if fit:
            previous = self._positions[fit[-1]["position"]]
            if not previous["center"]:
                center = next(p for p in self._centers if p["seat"] == previous["seat"])
                return "place", center, "Return to center to check drift"
        for center in self._centers:
            count = len(self._at(center))
            if count < self._plan["center_repeats"]:
                return "place", center, "Repeat without moving" if count else "Establish center"
        if remaining - reserve < 2:
            return "stop", None, "Insufficient budget for another position and center revisit"
        visited = [p for p in self._positions.values() if self._at(p)]
        candidates = [p for p in self._positions.values() if p["role"] == "fit" and p not in visited]
        if not candidates:
            return "stop", None, "Fixed layout covered"
        if not self._plan["adaptive"]:
            return "place", candidates[0], "Next fixed position"
        scores = []
        for center in self._centers:
            seat = center["seat"]
            points = [p for p in candidates if p["seat"] == seat]
            if points and not any(p["seat"] == seat and not p["center"] for p in visited):
                return "place", points[0], "First spatial contrast with unchanged center"
            scores.extend((self._priority(p, center, visited), p) for p in points)
        score, p = max(scores, key=lambda pair: pair[0])
        if score <= self._plan["spatial_threshold_db"]:
            return "stop", None, "Spatial variation above uncertainty does not justify another move"
        return "place", p, f"Unvisited location near resolved variation, weighted contrast {score:.4g} dB"

    def next(self):
        """Offer exactly one placement or await measurement at the acknowledged point."""
        if self._pending:
            return dict(action="measure", position=snapshot(self._positions[self._pending["position_id"]]),
                        placement=snapshot(self._pending), reason="Placement confirmed, awaiting observation")
        action, position, reason = self._choose()
        return dict(action=action, position=snapshot(position), reason=reason)

    def _check_locations(self, point, confirmed, conditions):
        current = _observed_positions(point, confirmed, conditions)
        for row in self._taken[self._restart:]:
            earlier = self._positions[row["position"]]
            observed = _observed_positions(earlier, row["placement"]["xyz_m"],
                                           row["quality"]["policy"]["conditions"])
            if earlier["id"] == point["id"]:
                require(all(within_distance(a["xyz_m"], b["xyz_m"], point["precision_m"])
                            for a in current for b in observed), "Repeat exceeds the placement precision")
            else:
                require(all(_distinct_positions(a, b) for a in current for b in observed),
                        "Overlapping observed placements cannot supply independent positions")

    def confirm(self, position_id, *, time_s, temperature_c=None, xyz_m=None):
        request = self.next()
        require(request["action"] == "place" and request["position"]["id"] == position_id,
                "Only the pending placement can be confirmed")
        point = request["position"]
        number(time_s, "placement time", 0)
        if self._taken:
            require(time_s > self._taken[-1]["placement"]["time_s"], "Placement time must increase")
        if temperature_c is not None:
            number(temperature_c, "ambient temperature", -50, 60)
        if xyz_m is not None:
            xyz_m = _xyz(xyz_m)
            require(within_distance(xyz_m, point["xyz_m"], point["precision_m"]),
                    "Actual placement exceeds the declared precision")
            self._check_locations(point, xyz_m, {})
        self._pending = dict(position_id=position_id, time_s=time_s, temperature_c=temperature_c, xyz_m=xyz_m)
        self._events.append(dict(action="confirm", **self._pending))
        return self.next()

    def record(self, quality, response_db, *, source):
        require(self._pending is not None, "Confirm the requested placement before recording a result")
        label(source, "source revision")
        point = self._positions[self._pending["position_id"]]
        q = verify(quality)
        curve = vector(response_db, "response dB")
        require(len(curve) == len(self.frequencies_hz) and np.max(abs(curve)) <= 300,
                "Supply a complete response on the planned grid")
        scatter = _binding(q, source, point["role"], point, self.frequencies_hz, curve.tolist(),
                           self._pending["xyz_m"])
        conditions = q["policy"]["conditions"]
        self._check_locations(point, self._pending["xyz_m"], conditions)
        if conditions.get("temperature_c") is not None and self._pending["temperature_c"] is not None:
            require(conditions["temperature_c"] == self._pending["temperature_c"],
                    "Measurement temperature differs from placement")
        if point["role"] == "verification":
            require(_series_key(q) == _series_key(self._fit()[0]["quality"]),
                    "Verification acquisition or quality criteria differ from fitting")
        ids = {identity for item in q["observations"] for identity in evidence_ids(item)}
        require(not self._used.intersection(ids), "Evidence reused across placement observations")
        row = dict(position=point["id"], key=point["key"], role=point["role"], seat=point["seat"],
                   placement=self._pending, response_db=curve.tolist(), scatter_db=scatter,
                   quality=q, source=source)
        self._events.append(dict(action="record", quality=q, response_db=curve.tolist(), source=source))
        self._taken.append(row)
        self._used.update(ids)
        self._pending = None
        return self.next()

    def restart(self, reason):
        """After a setup check, start a new fitting series without erasing any spent budget."""
        require(self.next()["action"] == "check_setup", "No setup hold to resolve")
        self._events.append(dict(action="restart", reason=label(reason, "setup resolution")))
        self._restart = len(self._taken)
        return self.next()

    def _profiles(self):
        profiles = {"shared": [p["seat"] for p in self._centers]}
        if self._plan["layout"] == "profiles":
            profiles["solo"] = ["driver"]
        return profiles

    def fit_rows(self, *, profile="shared"):
        """One fixed uncontaminated row per observed position for downstream EQ."""
        require(not self._drift(), "Resolve the setup hold before fitting")
        fits = self._fit()
        require(not fits or self._positions[fits[-1]["position"]]["center"],
                "Await the center revisit before fitting the spatial contrast")
        profiles = self._profiles()
        require(profile in profiles, "Unknown profile")
        rows = []
        for point in self._positions.values():
            if point["seat"] not in profiles[profile]:
                continue
            takes = self._at(point)
            if not takes:
                continue
            scatter = _uncertainty(takes)
            primary = takes[0]
            rows.append(dict(position=point["id"], seat=point["seat"], role="fit",
                             xyz_m=point["xyz_m"], frame=point["frame"], precision_m=point["precision_m"],
                             orientation=point["orientation"], confirmed_xyz_m=primary["placement"]["xyz_m"],
                             response_db=primary["response_db"], scatter_db=scatter.tolist(),
                             quality=primary["quality"], source=primary["source"]))
        return snapshot(rows)

    def add_moving(self, trace: AcousticData):
        require(isinstance(trace, AcousticData) and trace.kind == "response" and trace.metadata.get("moving")
                and trace.phase_rad is None, "Use a moving magnitude average without phase")
        return self._moving_record(trace.summary()["id"], trace.hz.tolist(), trace.amplitude.tolist(),
                                   trace.metadata.get("position_notes"))

    def _moving_record(self, source, hz, amplitude, notes):
        label(source, "moving source")
        frequencies, levels = vector(hz), vector(amplitude)
        require(len(frequencies) == len(levels) and (levels >= 0).all() and (frequencies >= 0).all()
                and (np.diff(frequencies) > 0).all(), "Invalid moving magnitude grid")
        row = dict(source=source, hz=frequencies.tolist(), amplitude=levels.tolist(), notes=snapshot(notes))
        self._events.append(dict(action="moving", **row))
        self._moving.append(dict(row, role="trend", phase_available=False, fixed_location_credit=False))
        return self.next()

    def freeze(self, claim, candidate):
        require(not self._frozen and self._fit() and self.next()["action"] == "stop",
                "Complete the fitting sequence before freezing")
        require(any(p["role"] == "verification" for p in self._positions.values()),
                "No reserved positions in this layout")
        self._frozen = dict(claim=label(claim, "claim"), candidate=label(candidate, "candidate revision"))
        self._events.append(dict(action="freeze", **self._frozen))
        return self.next()

    def verification_rows(self, *, claim, candidate):
        require(self._frozen == dict(claim=claim, candidate=candidate), "Wrong frozen claim or revision")
        require(self.next()["action"] == "stop", "Await the end of the fixed verification sequence")
        return snapshot([r for r in self._taken if r["role"] == "verification"
                         and r["position"] not in self._consumed and None not in r["scatter_db"]])

    def seal(self, assessment):
        require(self._frozen and not self._sealed and self.next()["action"] == "stop",
                "Seal only the finished verification sequence")
        self._sealed = label(assessment, "frozen assessment")
        self._events.append(dict(action="seal", assessment=assessment))
        return self.next()

    def release(self, position_id, *, purpose, authorization):
        require(self._sealed and position_id not in self._released and
                any(t["position"] == position_id and t["role"] == "verification" for t in self._taken),
                "Release only a measured, reserved position after sealing the assessment")
        grant = dict(position_id=position_id, purpose=label(purpose, "release purpose"),
                     authorization=label(authorization, "owner release reference"))
        self._released[position_id] = grant
        self._events.append(dict(action="release", **grant))
        return self.next()

    def consume(self, position_id, *, purpose, revision):
        require(position_id in self._released and self._released[position_id]["purpose"] == purpose
                and position_id not in self._consumed, "A fresh purpose-specific release is required")
        usage = dict(position_id=position_id, purpose=purpose, revision=label(revision, "influenced revision"))
        self._consumed[position_id] = usage
        self._events.append(dict(action="consume", **usage))
        return self.next()

    def exploratory_row(self, position_id, *, purpose, revision):
        require(self._consumed.get(position_id) == dict(position_id=position_id, purpose=purpose,
                                                        revision=revision), "Release and record consumption first")
        row = next(r for r in self._taken if r["position"] == position_id)
        return snapshot(dict(row, role="exploration", independent=False))

    def summary(self):
        points = list(self._positions.values())
        fit = self._fit()
        observed = {r["position"] for r in self._taken}
        status = {}
        for center in self._centers:
            seat = center["seat"]
            locations = {r["key"] for r in fit if r["seat"] == seat and None not in r["scatter_db"]}
            verified = [r for r in self._taken if r["seat"] == seat and r["role"] == "verification"
                        and r["position"] not in self._consumed and None not in r["scatter_db"]]
            reserved = [p for p in points if p["seat"] == seat and p["role"] == "verification"]
            visits = len(self._at(center))
            status[seat] = dict(distinct_positions=len(locations), center_visits=visits,
                                reserved_count=len(reserved), independent_checks=len(verified) if self._sealed else None,
                                regional_support=bool(self._sealed and len(locations) >= 2 and
                                                      visits > self._plan["center_repeats"] and
                                                      len(verified) == len(reserved) and verified))
        # Never put reserved responses into the default consumer view or an
        # adaptive branch. Verification is bound to the exact frozen revision.
        observations = []
        for i, row in enumerate(self._taken):
            fields_ = ["position", "key", "seat", "role", "placement"]
            if row["role"] == "fit":
                fields_ += ["source", "response_db", "scatter_db"]
            observations.append(dict({k: row[k] for k in fields_}, retired=i < self._restart))
        result = dict(layout=self._plan["layout"], profiles=self._profiles(), frequencies_hz=self.frequencies_hz,
                      points=points, observations=observations, seats=status, moving=self._moving,
                      unvisited=[p["id"] for p in points if p["id"] not in observed],
                      remaining_takes=self._plan["max_takes"] - len(self._taken),
                      frozen=self._frozen, assessment=self._sealed, releases=list(self._released.values()),
                      consumed=list(self._consumed.values()),
                      needs_fresh_verification=[dict(**usage, key=self._positions[name]["key"])
                                                for name, usage in self._consumed.items()],
                      next=self.next())
        return snapshot(result)

    def apply(self, event):
        """Apply one explicit local event. Never dispatch a stored callable or path."""
        e = snapshot(event)
        require(isinstance(e, dict), "Supply a placement event")
        action = label(e.pop("action", None), "placement action")
        handlers = {"confirm": self.confirm, "record": self.record, "restart": self.restart,
                    "moving": self._moving_record, "freeze": self.freeze, "seal": self.seal,
                    "release": self.release, "consume": self.consume}
        require(action in handlers, "Unknown placement action")
        try:
            return handlers[action](**e)
        except TypeError as exc:
            raise ValueError(f"Incorrect fields for {action}: {exc}") from exc

    def to_dict(self):
        """Owner-private record. It contains protected verification observations."""
        state = dict(schema="acoustic-layout/1", plan=self._plan, positions_id=fingerprint(self._positions),
                     events=self._events, next=self.next())
        return snapshot(dict(state, id=fingerprint(state)))

    @classmethod
    def from_dict(cls, state):
        doc = snapshot(state)
        fields(doc, "schema plan positions_id events next id")
        require(doc["schema"] == "acoustic-layout/1" and isinstance(doc["events"], list),
                "Unknown or invalid layout format")
        fields(doc["plan"], "frequencies_hz layout positions max_takes center_repeats spatial_threshold_db adaptive")
        result = cls(**doc["plan"])
        for event in doc["events"]:
            result.apply(event)
        require(encode(result.to_dict()) == encode(doc), "Layout state or next placement changed")
        return result

    @classmethod
    def load(cls, path):
        return cls.from_dict(read_json(path))

    def save(self, path):
        publish_snapshot(path, encode(self.to_dict()))
