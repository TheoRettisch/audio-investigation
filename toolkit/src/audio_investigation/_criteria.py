"""Shared prospective checks, outcomes and control dependencies, version 1."""

from fractions import Fraction

from ._formats import AudioError
from ._recipe import channels, indexed, integer, interval, number
from ._record_json import digest, encode, fields, require, sequence, words


def knowledge(row):
    require(row["prior_knowledge"] in ("before_check", "after_result", "unknown"),
            "Invalid prior_knowledge")
    if row["prior_knowledge"] == "after_result" or "clues" in row:
        words(row, "clues")
    if "attribution" in row:
        words(row, "attribution")


def names(items, field, *, empty=True):
    sequence(items, field, empty=empty)
    require(all(isinstance(x, str) and x.strip() for x in items)
            and len(set(items)) == len(items), f"Invalid or duplicate {field}")
    return items


def _outcome(outcome, check):
    if check["method"] == "qualitative":
        require(isinstance(outcome, str) and outcome.strip(), "Supply a qualitative outcome")
        return
    require(isinstance(outcome, dict) and outcome, "Supply numerical limits")
    for key, value in outcome.items():
        number(value, key)
    if check["metric"] == "phase":
        fields(outcome, "target absolute_tolerance")
        require(0 <= outcome["absolute_tolerance"] <= 180, "Phase tolerance must be in [0, 180] degrees")
        return
    if "exact" in outcome:
        fields(outcome, "exact")
    elif "target" in outcome:
        fields(outcome, "target absolute_tolerance")
        tolerance = outcome["absolute_tolerance"]
        require(tolerance >= 0, "Negative absolute_tolerance")
        number(abs(outcome["target"]) + tolerance, "tolerance endpoint")
    else:
        fields(outcome, "", "lower upper")
        if len(outcome) == 2:
            require(outcome["lower"] <= outcome["upper"], "Inverted bounds")
    if check["metric"] == "coherence":
        if "target" in outcome:
            target, tolerance = (Fraction(str(outcome[k])) for k in ("target", "absolute_tolerance"))
            endpoints = (target - tolerance, target + tolerance)
        else:
            endpoints = outcome.values()
        require(all(0 <= n <= 1 for n in endpoints), "Coherence limits must be in [0, 1]")


def _role_constraints(roles, checks, recipe_grid):
    # Collect all declarations before checking any use, even a prerequisite
    # appearing later in the document. Intervals belong to uses, not roles.
    constraints = "member rate_hz frame_count channels sha256"
    for role in roles.values():
        fields(role, "id origin", constraints)
        words(role, "origin")
    for check in checks.values():
        for view in sequence(check.get("inputs"), "inputs", empty=True):
            fields(view, "role frames channels", "member marker")
            words(view, "role")
            key = view["role"]
            require(key in roles, f"Unknown input role {key}")
            if "member" in view:
                require(roles[key].setdefault("member", view["member"]) == view["member"],
                        f"Conflicting member for role {key}")
    member_digests = {}
    for key, role in roles.items():
        if "member" in role:
            words(role, "member")
            member = role["member"]
            require(recipe_grid and member in recipe_grid[2], f"Unknown recipe member {member}")
            rate, count, sizes = recipe_grid
            for field, value in (("rate_hz", rate), ("channels", count), ("frame_count", sizes[member])):
                require(role.setdefault(field, value) == value, f"Conflicting {field} for role {key}")
        for field in ("rate_hz", "frame_count", "channels"):
            if field in role:
                integer(role[field], field, 1)
        if "sha256" in role:
            digest(role["sha256"], "role sha256")
            if "member" in role:
                require(member_digests.setdefault(role["member"], role["sha256"]) == role["sha256"],
                        f"Conflicting sha256 for recipe member {role['member']} at role {key}")


_METRICS = {
    "analyze": {"peak_fs": ("linear FS",), "rms_fs": ("linear FS",),
                "dc_fs": ("linear FS",), "zero_count": ("frames",)},
    "events": {"anchor": ("frames",)},
    "spectrum": {"band_power_fs2": ("FS²",), "strongest_bin": ("Hz",)},
    "compare": {"event_displacement": ("frames", "seconds"), "lag": ("frames",),
                "phase": ("degrees",), "coherence": ("unitless",),
                "residual_peak_fs": ("linear FS",), "residual_rms_fs": ("linear FS",)},
}


def _comparison(check, roles):
    settings = check["settings"]
    inputs = check["inputs"]
    metric, basis = check["metric"], check["basis"]
    rates = [roles[v["role"]].get("rate_hz") for v in inputs]
    require(len(inputs) == 2, "Supply the ordered comparison pair")
    same_rate = rates[0] is not None and rates[0] == rates[1]
    require(basis in ("original", "common_rate", "aligned", "corrected", "gain_matched"),
            f"Invalid comparison basis {basis}")
    event = metric == "event_displacement"
    needs_timing = basis in ("aligned", "corrected") or metric == "lag"
    allows_timing = needs_timing or basis == "gain_matched"
    options = "limit"
    if event:
        require(basis in ("original", "aligned", "corrected"), "Invalid event basis")
        options += " event_tolerance_ms"
    if allows_timing:
        options += " timing_model reference lag_frames max_lag_frames max_drift_ppm"
    if basis == "gain_matched":
        options += " match_gain"
    effective = {}
    required = ""
    if metric in ("phase", "coherence"):
        require(basis != "gain_matched", "Specify an unscaled phase/coherence basis")
        required = "bin rate_hz fft_frames"
        options += " frequency_hz"
        if metric == "phase":
            options += " physical_timing"
            require(type(settings.get("physical_timing", False)) is bool, "Invalid physical_timing")
        k = integer(settings.get("bin"), "bin")
        rate = integer(settings.get("rate_hz"), "rate_hz", 1)
        n = integer(settings.get("fft_frames"), "fft_frames", 4)
        require(2 * k <= n and (None in rates or rate == min(rates)), "Invalid phase/coherence grid")
        if "frequency_hz" in settings:
            require(number(settings["frequency_hz"], "frequency_hz") == k * rate / n,
                    "Different bin frequency")
        effective.update(bin=k, rate_hz=rate, fft_frames=n)
    fields(settings, required, options + " resample")
    if event:
        tolerance = number(settings.get("event_tolerance_ms", 1), "event_tolerance_ms")
        require(tolerance >= 0, "Invalid event_tolerance_ms")
        effective["event_tolerance_ms"] = tolerance
        # A constant fractional offset leaves the frame scales equal.
        if check["unit"] == "frames" and ("frame_domain" in check or not same_rate
                or settings.get("timing_model") == "drift"):
            require(check.get("frame_domain") in ("a_native", "b_native"),
                    "Specify frame_domain a_native or b_native")
    resample = settings.get("resample", False)
    require(type(resample) is bool, "Invalid resample")
    # compare() stays on the native grid when the rates already match.
    if not same_rate and (allows_timing or basis == "common_rate"):
        effective["resample"] = resample
    if allows_timing:
        model = settings.get("timing_model", "integer")
        require(model in ("integer", "fractional", "drift"), "Invalid timing_model")
        require(basis != "corrected" or model != "integer", "Specify fractional or drift correction")
        require(basis != "aligned" or model == "integer", "Use corrected for fractional or drift timing")
        effective["timing_model"] = model
        # A gain fit may use the base grid directly, with no timing search.
        search = model != "integer" or "reference" in settings or "max_lag_frames" in settings
        if "lag_frames" in settings:
            require(type(settings["lag_frames"]) is int and not search,
                    "Invalid or conflicting supplied lag_frames")
            effective["lag_frames"] = settings["lag_frames"]
        elif needs_timing or search:
            effective["max_lag_frames"] = integer(settings.get("max_lag_frames"), "max_lag_frames", 1)
            reference = settings.get("reference", [[v["channels"][0], *v["frames"]] for v in inputs])
            require(len(sequence(reference, "reference")) == 2, "Supply two timing references")
            for ref, view in zip(reference, inputs):
                require(len(sequence(ref, "reference")) == 3, "Supply channel, start and stop")
                role = roles[view["role"]]
                channels([ref[0]], role.get("channels"))
                interval(ref[1], ref[2], role.get("frame_count"))
            effective["reference"] = reference
        if model == "drift" or "max_drift_ppm" in settings:
            ppm = number(settings.get("max_drift_ppm"), "max_drift_ppm")
            require(model == "drift" and 0 < ppm < 1000000, "Invalid max_drift_ppm")
            effective["max_drift_ppm"] = ppm
    if basis == "gain_matched":
        gain = sequence(settings.get("match_gain"), "match_gain")
        require(len(gain) == 4 and all(type(n) is int for n in gain)
                and all(gain[i] in v["channels"] for i, v in enumerate(inputs))
                and inputs[0]["frames"][0] <= gain[2] < gain[3] <= inputs[0]["frames"][1],
                "Invalid gain pair or interval")
        effective["match_gain"] = gain
    return effective


def _settings(check, roles):
    method, settings = check["method"], check["settings"]
    if method == "qualitative":
        fields(settings, "")
        for key in ("metric", "unit", "basis", "frame_domain"):
            require(key not in check, f"Unexpected qualitative {key}")
        return {}
    words(check, "metric unit basis")
    metric, unit = check["metric"], check["unit"]
    require(metric in _METRICS.get(method, {}), f"Unknown method or metric {method}/{metric}")
    require(unit in _METRICS[method][metric], f"Incompatible unit {unit} for {metric}")
    if metric != "event_displacement" or unit != "frames":
        require("frame_domain" not in check, "Unexpected frame_domain")
    if "limit" in settings:
        integer(settings["limit"], "limit", 1)
    if method == "compare":
        return _comparison(check, roles)
    require(len(check["inputs"]) == 1 and check["basis"] == "native",
            f"Supply one native input for {method}")
    if method != "spectrum":
        fields(settings, "", "limit" if method == "events" else "")
        return {}
    fields(settings, "band_hz window window_frames hop_frames fft_frames")
    view = check["inputs"][0]
    rate = roles[view["role"]].get("rate_hz")
    band = sequence(settings["band_hz"], "band_hz")
    require(len(band) == 2, "Supply two band edges")
    low, high = (number(v, "band_hz") for v in band)
    require(0 <= low < high and (rate is None or 2 * high <= rate), "Invalid band_hz")
    width = integer(settings["window_frames"], "window_frames", 4)
    require(settings["window"] in ("hann", "boxcar")
            and integer(settings["hop_frames"], "hop_frames", 1) <= width
            and integer(settings["fft_frames"], "fft_frames", width)
            and view["frames"][1] - view["frames"][0] >= width, "Invalid window support")
    return {**settings, "band_hz": [low, high]}


def _measurement(check, conditions, roles, aliases=None):
    text = ("condition rationale control_material varied fixed procedure assumptions invalid_if "
            "stop_when target method support")
    fields(check, "id inputs settings prerequisites prior_knowledge " + text,
           "metric unit basis frame_domain clues attribution")
    words(check, text)
    knowledge(check)
    names(check["prerequisites"], "prerequisites")
    require(check["condition"] in conditions, f"Unknown condition {check['condition']}")
    scopes = []
    for view in check["inputs"]:
        key = view["role"]
        role = roles[key]
        scope = sequence(view["frames"], "frames")
        require(len(scope) == 2, "Supply two frame bounds")
        interval(*scope, role.get("frame_count"))
        channels(view["channels"], role.get("channels"))
        marker = view.get("marker", scope)
        if "marker" in view:
            require(check.get("metric") in ("anchor", "event_displacement")
                    and len(sequence(marker, "marker")) == 2, "Invalid marker scope")
            interval(*marker, scope[1])
            require(marker[0] >= scope[0], "Marker outside native selection")
        # Different roles can already be known to use the very same prepared file.
        source = f"member:{role['member']}" if "member" in role else f"role:{key}"
        scopes.append([(aliases or {}).get(key, source), scope, view["channels"], marker])
    if aliases is None:
        require(len({v[0] for v in scopes}) == len(scopes), "Repeated input role")
    require(isinstance(check["settings"], dict), "Expected settings object")
    settings = _settings(check, roles)
    # Numerical targets are defined by their scopes and metric. Prose labels,
    # presentation limits and reporting conversions cannot split one observation.
    target = check.get("metric", check["target"])
    return encode([conditions[check["condition"]]["description"], scopes, target,
                   check["method"], settings, check.get("basis")])


class Declarations:
    """Resolve the complete graph before selecting any prediction checks."""

    def __init__(self, data, recipe_grid):
        self.checks = indexed(data["checks"], "checks")
        self.criteria = indexed(data["criteria"], "criteria")
        self.controls = indexed(data["controls"], "controls", empty=True)
        predictions = indexed(data["predictions"], "predictions")
        self.conditions = conditions = indexed(data["conditions"], "conditions")
        for condition in conditions.values():
            fields(condition, "id description")
            words(condition, "description")
        roles = indexed(data["roles"], "roles", empty=True)
        self.roles = {key: role.copy() for key, role in roles.items()}
        _role_constraints(self.roles, self.checks, recipe_grid)
        self.keys = {}
        for key, check in self.checks.items():
            try:
                self.keys[key] = _measurement(check, conditions, self.roles)
            except AudioError as exc:
                raise AudioError(exc.code, f"Check {key}: {exc}") from exc

        self.dependencies = {}
        for group in (self.controls, self.criteria):
            for key, row in group.items():
                target = group is self.criteria
                text = "check " + ("prediction" if target else "rationale")
                fields(row, "id outcome controls prior_knowledge " + text,
                       "clues attribution" + (" no_controls" if target else ""))
                words(row, text)
                knowledge(row)
                check = row["check"]
                require(check in self.checks, f"Unknown check {check}")
                _outcome(row["outcome"], self.checks[check])
                deps = names(row["controls"], "controls")
                require(self.controls.keys() >= set(deps), f"Unknown controls in {key}: {deps}")
                if target:
                    require(row["prediction"] in predictions, f"Unknown prediction in {key}")
                    if not deps:
                        words(row, "no_controls")
                    else:
                        require("no_controls" not in row, "Unexpected no_controls")
        pending = self.controls.copy()
        while pending:
            ready = [k for k, row in pending.items() if self.dependencies.keys() >= set(row["controls"])]
            require(ready, "Cyclic control dependencies")
            for key in ready:
                self.dependencies[key] = self._closure(pending.pop(key))
        for row in self.criteria.values():
            self._closure(row)
        self.targets = {row["check"] for row in self.criteria.values()}
        used = self.targets | {row["check"] for row in self.controls.values()}
        require(used == self.checks.keys(), "Every check needs an outcome")
        require({row["prediction"] for row in self.criteria.values()} == predictions.keys(),
                "Every prediction needs a criterion")

    def _closure(self, row):
        deps = set(row["controls"])
        for key in row["controls"]:
            deps.update(self.dependencies[key])
        require(all(self.keys[row["check"]] != self.keys[self.controls[k]["check"]] for k in deps),
                f"{row['id']} would use its own measurement as a control")
        return deps

    def bound_keys(self, assignments):
        """Repeat grouping with actual clocks and path-independent input identities."""
        roles = {key: role.copy() for key, role in self.roles.items()}
        aliases = {}
        for key, binding in assignments.items():
            identity = binding["identity"]
            roles[key]["rate_hz"] = identity["rate_hz"]
            aliases[key] = identity
        return {key: _measurement(check, self.conditions, roles, aliases)
                for key, check in self.checks.items()}

    def resolve(self, selected):
        if selected is None:
            targets = self.targets
            controls = self.controls.keys()
        else:
            targets = set(names(selected, "checks", empty=False))
            require(targets <= self.targets, f"Unknown prediction checks: {sorted(targets - self.targets)}")
            keys = {self.keys[k] for k in targets}
            missing = sorted(k for k in self.targets - targets if self.keys[k] in keys)
            require(not missing, f"Missing equivalent checks: {missing}")
            controls = set()
            for row in self.criteria.values():
                if row["check"] in targets:
                    controls.update(self._closure(row))
        keep = targets | {self.controls[k]["check"] for k in controls}
        return {
            "checks": [v for k, v in self.checks.items() if k in keep],
            "criteria": [v for v in self.criteria.values() if v["check"] in targets],
            "controls": [v for k, v in self.controls.items() if k in controls],
            "roles": list(self.roles.values()),
            "excluded": [k for k in self.checks if k not in keep],
        }
