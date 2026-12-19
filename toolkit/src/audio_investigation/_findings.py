"""Resolve typed selectors against supplied summaries without measuring audio."""

from contextlib import ExitStack, contextmanager
import json
import math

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
        if select["metric"] in ("phase", "coherence"):
            select.update({k: entry["select"][k] for k in ("bin", "rate_hz", "fft_frames")})
        relevant = set()
        if select["metric"] == "timing" or select["basis"] in ("aligned", "corrected", "gain_matched"):
            relevant.update(("timing", "lag_frames", "reference", "max_lag_frames", "timing_model",
                             "max_drift_ppm"))
            a, b = finding["inputs"]
            if a["source"]["rate_hz"] != b["source"]["rate_hz"]:
                relevant.add("resample")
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
    result = {"value": row[metric], "unit": unit}
    if log:
        result[log] = row[log]
        if row[log] is None:
            result[log + "_reason"] = row[log + "_reason"]
    return result


def _check_level(finding, metric):
    power = metric == "band_power_fs2"
    log = "band_power_db" if power else metric.replace("_fs", "_dbfs")
    bound(finding["unit"] == ("FS²" if power else "linear FS"), "Inconsistent level unit")
    value = number(finding["value"])
    if value == 0:
        reason = "zero_power" if power else "zero_amplitude"
        bound(finding[log] is None and finding[log + "_reason"] == reason, "Inconsistent zero level")
    else:
        bound(value > 0 and math.isclose(number(finding[log]), (10 if power else 20) * math.log10(value),
                                        rel_tol=1e-12, abs_tol=1e-12),
              "Conflicting linear and logarithmic levels")


def _channel_selector(select, scope, analysis):
    fields(select, "metric source_index")
    index, metric = select["source_index"], select["metric"]
    bound(type(index) is int and index in scope["channels"], "Unselected source_index")
    if analysis:
        bound(metric in ("peak_fs", "rms_fs", "dc_fs", "zero_count"), "Unknown analyze metric")
    else:
        bound(metric in ("band_power_fs2", "strongest_bin"), "Unknown spectrum metric")
    return index, metric


def _channel(result, select, analysis):
    view = result["input"]
    scope = view["selection"]
    index, metric = _channel_selector(select, scope, analysis)
    rows = result["channels" if analysis else "findings"]
    bound(encode([x["source_index"] for x in rows]) == encode(scope["channels"]),
          "Result channels differ from input order")
    row = one(rows, "source_index", index)
    if analysis:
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
            return {**context, "value": row[metric], "unit": "frames"}
        log = None if metric == "dc_fs" else metric.replace("_fs", "_dbfs")
        return {**context, **level(row, metric, method["amplitude"], log)}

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
    return {**context, "value": peak, "unit": "Hz, FS peak, FS²/Hz"}


def _check_bin(peak, support, settings):
    bound(type(peak["bin"]) is int and support["first_bin"] <= peak["bin"] <= support["last_bin"]
          and peak["frequency_hz"] == peak["bin"] * settings["rate_hz"]
          / settings["fft_frames"], "Strongest bin outside spectrum")
    number(peak["peak_fs"])
    number(peak["density_fs2_hz"])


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


def capture(entry, results, details):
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
            selected = select_comparison(result, entry["select"], details.get(name))
        else:
            views = [result["input"]]
            selected = (_event(result, entry["select"]) if operation == "events"
                        else _channel(result, entry["select"], operation == "analyze"))
        finding = {"inputs": views, "method": method, "limitations": result["limitations"],
                   "result_fingerprint": result_id, "provenance": "imported", **selected}
        return {**entry, "finding": finding, "binding": _binding(entry, finding)}


def _check_channel(finding, select, analysis):
    view, = finding["inputs"]
    scope = view["selection"]
    _, metric = _channel_selector(select, scope, analysis)
    support = finding["support"]
    if analysis:
        bound(encode(support) == encode(scope) and finding["units"] == view["units"]
              and "value" in finding, "Inconsistent analysis support or units")
        if metric == "zero_count":
            bound(type(finding["value"]) is int and 0 <= finding["value"] <= scope["frame_count"]
                  and finding["unit"] == "frames", "Invalid zero count")
        elif metric == "dc_fs":
            number(finding["value"])
            bound(finding["unit"] == "linear FS", "Invalid DC units")
        else:
            _check_level(finding, metric)
        return

    bound(encode(support["source_indices"]) == encode(scope["channels"]), "Inconsistent spectrum channels")
    if support["status"] != "measured":
        bound(finding.get("gap") == support["status"], "Inconsistent spectrum gap")
    elif metric == "band_power_fs2":
        _check_level(finding, metric)
    elif "gap" in finding:
        bound(finding["gap"] == "zero_power", "Unknown strongest bin gap")
    else:
        _check_bin(finding["value"], support, finding["settings"])


def _check_selector(entry):
    """Recheck the selector against the saved evidence, without opening a path."""
    finding, select = entry["finding"], entry["select"]
    operation = entry["operation"]
    if operation == "compare":
        from ._comparison_findings import check_comparison_selector

        check_comparison_selector(finding, select)
        if "value" in finding and select["metric"].startswith("residual_"):
            _check_level(finding, select["metric"].removeprefix("residual_"))
    elif operation == "events":
        fields(select, "scan_id key")
        words(select, "scan_id key")
        hit = finding["value"]
        bound(select["scan_id"] == finding["scan_id"] == hit["scan_id"]
              and select["key"] == hit["key"], "Wrong saved event scan or key")
    else:
        bound(operation in ("analyze", "spectrum"), "Unsupported measurement operation")
        _check_channel(finding, select, operation == "analyze")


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
        _check_selector(entry)
        key = identity(entry)
        value = encode({k: v for k, v in finding.items() if k in ("value", "gap", "unit", "extremum")
                        or k.endswith(("_dbfs", "_db", "_dbfs_reason", "_db_reason"))})
        bound(values.setdefault(key, value) == value, "Conflicting values for equivalent evidence")
        if "bin" in finding.get("phase_coherence", {}):
            # Both quantities must describe the very same supported aggregate.
            shared = identity({**entry, "select": {**entry["select"], "metric": "phase"}})
            row = encode(finding["phase_coherence"]["bin"])
            bound(values.setdefault(("bin", shared), row) == row, "Conflicting paired spectral evidence")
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


def check_sources(entries, sources, *, preparations=(), identities=None):
    """Reconstruct selections without reading samples or following any stored path."""
    opened = {}
    with _selection_errors(), ExitStack() as stack:
        def recording(label, key):
            if label not in opened:
                opened[label] = stack.enter_context(_open(label, key, sources))
            return opened[label]

        for entry in entries:
            key = entry["id"]
            selections = []
            for label, saved in inputs(entry):
                scope = saved["selection"]
                try:
                    view = recording(label, key).select(scope["start_frame"], scope["stop_frame"], scope["channels"])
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
        for link in preparations:
            from ._preparation import check_files

            check_files(link, recording)
        if identities is not None:
            for label in identities:
                source = recording(label, "trial role")
                identities[label] = source_identity(source.select().summary()["source"])
    return list(opened)
