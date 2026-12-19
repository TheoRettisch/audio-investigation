"""Resolve typed selectors against supplied summaries without measuring audio."""

from contextlib import ExitStack, contextmanager
import json

from ._analysis import Analysis
from ._events import _scan_id, check_candidate
from ._formats import AudioError, RawPCM
from ._input import open_audio
from ._record_json import bound, digest, encode, fields, fingerprint, require, sequence, words
from ._results import Investigation
from ._selection import source_identity
from ._spectral import WindowGrid


def labels(entry):
    source = entry["source"]
    if entry["operation"] == "compare":
        require(isinstance(source, list) and len(source) == 2, "Supply source as [A, B] labels")
        require(all(isinstance(x, str) and x.strip() for x in source), "Invalid source labels")
        return source
    words(entry, "source")
    return [source]


def inputs(entry):
    return zip(labels(entry), entry["finding"]["inputs"], strict=True)


def _without_path(view):
    return {**view, "source": source_identity(view["source"])}


def identity(entry, *, endpoint=None):
    """Match the measurement independently of local labels and presentation choices."""
    finding = entry["finding"]
    settings = finding["settings"]
    select = entry["select"]
    operation = entry["operation"]
    if operation == "analyze":
        settings = {}  # Window thresholds and loudness weights do not change sample levels.
    elif operation == "events":
        settings = {}  # The scan ID already covers all detector settings except the limit.
    elif operation == "compare":
        select = {k: select[k] for k in ("metric", "pair", "basis")}
        relevant = set()
        if select["metric"] == "timing" or select["basis"] in ("aligned", "corrected", "gain_matched"):
            relevant.update(("timing", "lag_frames", "reference", "max_lag_frames", "timing_model",
                             "max_drift_ppm", "resample"))
        if select["basis"] == "gain_matched":
            relevant.add("match_gain")
        if select["metric"] == "event":
            relevant.add("event_tolerance_ms")
            row = finding["association"]
            if endpoint:
                select["endpoint"] = [endpoint, row[endpoint]["key"]]
                select["scans"] = [finding["scans"][s]["scan_id"] for s in "ab"]
            else:
                select["events"] = {s: [row[s]["scan_id"], row[s]["key"]] for s in "ab" if s in row}
        settings = {k: settings[k] for k in relevant if k in settings}
    views = [_without_path(v) for v in finding["inputs"]]
    return encode([operation, views, finding["method"]["revision"], settings, select, finding["support"]])


def _binding(entry, finding):
    return fingerprint([entry["operation"], entry["source"], entry["select"], finding])


def one(rows, key, value):
    matches = [row for row in rows if row[key] == value]
    bound(len(matches) == 1, f"Need one {key}={value}. Supply a fuller result or declare a gap")
    return matches[0]


def number(value):
    bound(type(value) in (int, float), "Expected a finite measured number")
    return value


def level(row, metric, unit, log=None):
    value = number(row[metric])
    bound(metric == "dc_fs" or value >= 0, f"Negative {metric}")
    result = {"value": value, "unit": unit}
    if log:
        reading = row[log]
        if reading is None:
            words(row, log + "_reason")
            bound(value == 0, "Missing logarithmic reading for nonzero level")
            result[log + "_reason"] = row[log + "_reason"]
        else:
            bound(value > 0, "Finite logarithmic reading for zero")
            number(reading)
        result[log] = reading
    return result


def _channel(result, select, analysis):
    fields(select, "metric source_index")
    index, metric = select["source_index"], select["metric"]
    view = result["input"]
    scope = view["selection"]
    rows = result["channels" if analysis else "findings"]
    bound(type(index) is int and index in scope["channels"], "Unselected source_index")
    bound(encode([x["source_index"] for x in rows]) == encode(scope["channels"]),
          "Result channels differ from input order")
    row = one(rows, "source_index", index)
    if analysis:
        bound(metric in ("peak_fs", "rms_fs", "dc_fs", "zero_count"), "Unknown analyze metric")
        method = result["method"]
        bound("name" not in method and method["amplitude"] == "linear FS"
              and method["rms"] and method["level"] and "loudness" in result,
              "Expected an analyze summary")
        bound(row["sample_count"] == scope["frame_count"]
              and row["role"] == view["source"]["channel_roles"][index],
              "Analysis support or channel role differs")
        context = {"support": scope, "settings": {"rms_windows": result["rms_windows"]},
                   "units": view["units"]}
        if metric == "zero_count":
            bound(type(row[metric]) is int and 0 <= row[metric] <= scope["frame_count"],
                  "Invalid zero count")
            return {**context, "value": row[metric], "unit": "frames"}
        log = None if metric == "dc_fs" else metric.replace("_fs", "_dbfs")
        return {**context, **level(row, metric, method["amplitude"], log)}

    bound(metric in ("band_power_fs2", "strongest_bin"), "Unknown spectrum metric")
    context = {k: result[k] for k in ("support", "settings", "units")}
    support = result["support"]
    if support["status"] != "measured":
        bound(row["status"] == support["status"] and row["status"] in
              ("insufficient_frames", "no_bin_centers"), "Missing spectral support")
        return {**context, "gap": row["status"]}
    if metric == "band_power_fs2":
        words(result["units"], "band_power_fs2 band_power_db")
        return {**context, **level(row, metric, "FS²", "band_power_db")}
    peak = row[metric]
    if peak is None:
        bound(row["strongest_bin_reason"] == "zero_power" and row["band_power_fs2"] == 0,
              "Unexplained missing strongest bin")
        return {**context, "gap": row["strongest_bin_reason"]}
    bound(type(peak["bin"]) is int and support["first_bin"] <= peak["bin"] <= support["last_bin"]
          and peak["frequency_hz"] == peak["bin"] * result["settings"]["rate_hz"]
          / result["settings"]["fft_frames"], "Strongest bin outside spectrum")
    number(peak["peak_fs"])
    number(peak["density_fs2_hz"])
    return {**context, "value": peak, "unit": "Hz, FS peak, FS²/Hz"}


def _event(result, select):
    fields(select, "scan_id key")
    words(select, "scan_id key")
    findings = result["findings"]
    bound(findings["scan_id"] == select["scan_id"], "Wrong event scan")
    candidate = one(findings["candidates"], "key", select["key"])
    bound(findings["total"] == findings["omitted"] + len(findings["candidates"])
          and findings["omitted"] >= 0, "Inconsistent event preview counts")
    return {"value": candidate, "unit": "source frames", "scan_id": findings["scan_id"],
            "total": findings["total"], "omitted": findings["omitted"],
            **{k: result[k] for k in ("settings", "support", "units")}}


def verify_scan(view, scan):
    _check_method("events", scan["method"])
    bound(_scan_id(view, scan["settings"]) == scan["scan_id"], "Wrong event scan")
    support = scan["support"]
    bound(support["source_indices"] == list(view.channels)
          and support["start_frame"] == view.start_frame and support["stop_frame"] == view.stop_frame
          and type(scan["omitted"]) is int and 0 <= scan["omitted"] <= scan["total"],
          "Incorrect event scan coverage")


def verify_event(view, scan, hit):
    check_candidate(view, {**scan, "candidate": hit})
    bound(hit["anchor_seconds"] == hit["anchor_frame"] / view.metadata.rate_hz
          and isinstance(hit["evidence"], dict) and hit["evidence"], "Incorrect event coverage or anchor")


@contextmanager
def _selection_errors():
    try:
        yield
    except (KeyError, ValueError, TypeError, IndexError, AttributeError, ArithmeticError) as exc:
        raise AudioError("invalid_selection", f"Malformed result or selection: {exc}") from exc


def _check_method(operation, method):
    words(method, "toolkit_version python_version numpy_version scipy_version")
    revision = method["revision"]
    versions = {"analyze": (5,), "spectrum": (3,), "events": (2,), "compare": (6, 7)}
    bound(type(revision) is int and revision in versions.get(operation, ()),
          f"Unsupported {operation} method revision {revision}")
    if operation != "analyze":
        bound(method["name"] == operation, f"Expected {operation} result")


def capture(entry, results):
    """Only requests, never caller-assembled findings, can enter a new revision."""
    fields(entry, "id kind operation result source select conditions", "supersedes change_reason")
    words(entry, "operation result conditions")
    operation, name = entry["operation"], entry["result"]
    labels(entry)
    bound(name in results, f"Supply result {name}")
    result = results[name]
    if isinstance(result, (Analysis, Investigation)):
        result = result.summary()
    result_id = fingerprint(result)
    with _selection_errors():
        method = result["method"]
        _check_method(operation, method)
        if operation == "compare":
            from ._comparison_findings import select_comparison

            views = [result["inputs"][s]["input"] for s in "ab"]
            selected = select_comparison(result, entry["select"])
        else:
            views = [result["input"]]
            selected = (_event(result, entry["select"]) if operation == "events"
                        else _channel(result, entry["select"], operation == "analyze"))
        finding = {"inputs": views, "method": method, "limitations": result["limitations"],
                   "result_fingerprint": result_id, "provenance": "imported", **selected}
        return {**entry, "finding": finding, "binding": _binding(entry, finding)}


def register(entry, sources, values):
    fields(entry, "id kind operation result source select conditions finding binding")
    words(entry, "operation result conditions")
    finding = entry["finding"]
    require(isinstance(finding, dict) and finding.get("provenance") == "imported",
            "Expected an imported finding")
    digest(finding.get("result_fingerprint"), "result fingerprint")
    bound(entry["binding"] == _binding(entry, finding), "Changed finding or selector")
    require(isinstance(entry["select"], dict) and isinstance(finding.get("method"), dict)
            and isinstance(finding.get("settings"), dict) and isinstance(finding.get("units"), dict)
            and ("value" in finding) != ("gap" in finding), "Incomplete imported finding")
    if "gap" in finding:
        words(finding, "gap")
    else:
        words(finding, "unit")
    with _selection_errors():
        for notes in (finding["limitations"], finding.get("association_limitations", []),
                      finding.get("timing", {}).get("limitations", [])):
            require(all(isinstance(note, str) for note in sequence(notes, "limitations", empty=True)),
                    "Expected text limitations")
        for label, view in inputs(entry):
            source = source_identity(view["source"])
            digest(source["sha256"], "recording digest")
            require(isinstance(view["selection"], dict) and isinstance(view["limitations"], list),
                    "Incomplete recording selection")
            bound(sources.setdefault(label, source) == source, f"Conflicting source label {label}")
        key = identity(entry)
        value = encode({k: finding[k] for k in ("value", "gap", "unit") if k in finding})
        bound(values.setdefault(key, value) == value, "Conflicting values for equivalent evidence")
        if "association" in finding:
            # One originating event cannot change partner or status in a longer preview.
            row = finding["association"]
            for side in "ab":
                if side in row:
                    endpoint = identity(entry, endpoint=side)
                    bound(values.setdefault(endpoint, key) == key, "Conflicting event associations")


@contextmanager
def _open(label, key, sources):
    # Tag errors on entry or close only. Exceptions from another source pass through.
    checking = True
    try:
        bound(label in sources, f"Supply source {label}")
        path, raw = sources[label], None
        if isinstance(path, tuple):
            bound(len(path) == 2, "Supply (path, RawPCM) for raw sources")
            path, raw = path
            bound(isinstance(raw, RawPCM), "Supply a complete RawPCM description")
        with open_audio(path, raw=raw) as source:
            checking = False
            yield source
            checking = True
    except (OSError, ValueError, TypeError) as exc:
        if not checking:
            raise
        raise AudioError("io_error", f"Source {label}, entry {key}: {exc}") from exc
    except AudioError as exc:
        if not checking:
            raise
        raise AudioError(exc.code, f"Source {label}, entry {key}: {exc}") from exc


def _verify(entry, selections):
    finding = entry["finding"]
    _check_method(entry["operation"], finding["method"])
    if entry["operation"] == "compare":
        from ._comparison_findings import verify_comparison

        verify_comparison(selections, finding, entry["select"])
    if entry["operation"] == "events":
        verify_scan(selections[0], finding)
        verify_event(selections[0], finding, finding["value"])
    if entry["operation"] == "spectrum":
        view, = selections
        settings = finding["settings"]
        grid = WindowGrid(view, view.metadata.rate_hz, **{
            k: settings[k] for k in ("window", "window_frames", "hop_frames", "fft_frames", "band_hz")
        })
        for actual, expected in ((settings, grid.settings()), (finding["support"], grid.support())):
            bound(all(actual[k] == json.loads(json.dumps(v)) for k, v in expected.items()),
                  "Inconsistent spectrum settings or support")


def check_sources(entries, sources):
    """Reconstruct selections without reading samples or following any stored path."""
    opened = {}
    with _selection_errors(), ExitStack() as stack:
        for entry in entries:
            key = entry["id"]
            selections = []
            for label, saved in inputs(entry):
                if label not in opened:
                    opened[label] = stack.enter_context(_open(label, key, sources))
                scope = saved["selection"]
                try:
                    view = opened[label].select(scope["start_frame"], scope["stop_frame"], scope["channels"])
                    bound(encode(_without_path(view.summary())) == encode(_without_path(saved)),
                          "Recording, interpretation or selection differs")
                except AudioError as exc:
                    raise AudioError(exc.code, f"Source {label}, entry {key}: {exc}") from exc
                selections.append(view)
            try:
                with _selection_errors():
                    _verify(entry, selections)
            except AudioError as exc:
                raise AudioError(exc.code, f"Sources {labels(entry)}, entry {key}: {exc}") from exc
    return list(opened)
