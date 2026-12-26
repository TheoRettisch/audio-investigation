"""Thin offline DSP CLI. Argparse owns usage errors, the shared CLI owns JSON."""

import argparse
from pathlib import Path

from ._io import document, publish, require
from .artifacts import emit, import_config, load_variant, manifest_rates
from .eligibility import OPERATIONS
from .graph import compare_graphs, inspect_graph, parse_graph


def _graph(path, rate=None):
    if Path(path).is_dir():
        rates = manifest_rates(path)
        require(rate is not None or len(rates) == 1, "Specify --rate for a multi-rate set")
        variant = load_variant(path, rates[0] if rate is None else rate, diagnostic=True)
        return variant.graph, list(variant.problems)
    design = document(path) if str(path).endswith(".json") else import_config(path)
    graph = parse_graph(design.get("config", design))
    require(rate is None or graph.rate_hz == rate, "Configuration rate mismatch")
    return graph, []


def _import(args):
    kernels = {name: (int(rate), path) for name, rate, path in args.kernel}
    require(len(kernels) == len(args.kernel), "Repeated kernel name")
    design = import_config(args.source, kernels=kernels)
    return {**inspect_graph(parse_graph(design["config"])), "design": publish(args.output, design)}


def _emit(args):
    design = document(args.design)
    for name, seconds in args.delay:
        spec = design["config"]["filters"][name]
        require(spec["type"] == "Delay", f"{name} is not a delay")
        spec["parameters"] = {"unit": "ms", "delay": float(seconds) * 1000}
    return emit(design, args.directory, args.rates)


def _inspect(args):
    graph, problems = _graph(args.source, args.rate)
    return {**inspect_graph(graph, args.hz), "problems": problems}


def _diff(args):
    left, a = _graph(args.before, args.before_rate)
    right, b = _graph(args.after, args.after_rate)
    return {**compare_graphs(left, right), "problems": a + b}


def _limits(args):
    from .simulation import Limits
    return Limits(args.absolute_fs, args.timing_frames, args.peak_fs)


def _verify(args):
    from .verification import verify
    return verify(args.directory, rates=args.rates, hz=args.hz, limits=_limits(args),
                  transfer_limit=args.transfer_limit)


def _render(args):
    from .simulation import render_recording
    return render_recording(args.directory, args.rate, args.recording, args.output,
                            tail_frames=args.tail_frames, reference=args.reference,
                            limits=_limits(args))


def _engine(args):
    from .engine import compare_engine
    recordings = {int(rate): (audio, reference) for rate, audio, reference in args.recording}
    require(len(recordings) == len(args.recording), "Repeated recording rate")
    report = compare_engine(args.directory, args.output, executable=args.executable,
                            rates=args.rates, recordings=recordings, limits=_limits(args),
                            timeout_s=args.timeout_s)
    return {"status": report["status"], "binding": report["binding"], "backend": report["backend"],
            "report": str(Path(args.output) / "report.json"),
            "variants": {rate: {"status": row["status"], "reason": row.get("reason")}
                         for rate, row in report["variants"].items()}}


def _budget(args):
    from .equipment import gain_budget
    from .simulation import read_recording
    graph = load_variant(args.directory, args.rate).graph
    samples = None
    if args.recording:
        samples, _ = read_recording(args.recording, args.rate, graph.inputs)
    return gain_budget(graph, document(args.profile), samples=samples,
                       measured=document(args.measured) if args.measured else None,
                       requested_band_hz=args.band_hz)


def _rebalance(args):
    from .equipment import rebalance
    return rebalance(args.directory, args.output, document(args.profile), rates=args.rates)


def _decide(args):
    from .eligibility import decide
    kwargs = {name: document(getattr(args, name)) for name in ("profile", "evidence", "content", "prior")
              if getattr(args, name)}
    paths = _sources(args)
    checks = {rate: {"directory": path, "sources": paths} for rate, path in args.verification}
    require(len(checks) == len(args.verification), "Duplicate verification rate")
    result = decide(args.directory, args.operation, rates=args.rates, outputs=args.outputs,
                    control=args.control, verification=checks, **kwargs)
    if args.output:
        publish(args.output, result)
    return result


def _options(args):
    from .eligibility import screen
    candidates = dict(args.candidate)
    require(len(candidates) == len(args.candidate), "Duplicate candidate")
    return screen(candidates, args.baseline, rates=args.rates, profile=document(args.profile),
                  evidence=document(args.evidence) if args.evidence else None)


def _fit_request(args):
    request = document(args.request)
    if args.layout:
        from ..acoustics.spatial import Layout
        layout = Layout.load(args.layout)
        require(not {"hz", "observations"} & request.keys(),
                "The saved layout already supplies the fitting grid and rows")
        request.update(hz=layout.frequencies_hz, observations=layout.fit_rows())
    return request


def _design(args):
    from .design import design_filters
    report = design_filters(document(args.design), args.output, profile=document(args.profile),
                            **_fit_request(args))
    return {"selected": report["selected"], "selectable": report["selectable"],
            "report": str(Path(args.output) / "report.json"),
            "candidates": {name: {key: row[key] for key in ("status", "reasons", "rms_db",
                                                              "max_latency_s", "macs_per_frame")}
                           for name, row in report["candidates"].items()}}


def _crossover_emit(args):
    from .crossover import crossover_design
    request = document(args.request)
    design = crossover_design(document(args.design), **request)
    return emit(design, args.output, request["rates"])


def _crossover(args):
    from .crossover import evaluate_crossovers
    candidates = dict(args.candidate)
    require(len(candidates) == len(args.candidate), "Duplicate candidate")
    report = evaluate_crossovers(candidates, args.baseline, profile=document(args.profile),
                                 **document(args.request))
    if args.output:
        publish(args.output, report)
    return report


def _targets(args):
    from .targets import targets
    report = targets(directory=args.directory, profile=document(args.profile), **_fit_request(args))
    if args.output:
        publish(args.output, report)
    return report


def _take_options(cmd):
    for field in ("source", "quality"):
        cmd.add_argument("--" + field, nargs=2, action="append", default=[], metavar=("TAKE", "FILE"))


def _sources(args):
    paths = dict(args.source)
    quality = dict(args.quality)
    require(len(paths) == len(args.source) and len(quality) == len(args.quality)
            and quality.keys() <= paths.keys(), "Duplicate or unbound prediction source")
    return {name: {"path": path, "quality": quality[name]} if name in quality else path
            for name, path in paths.items()}


def _prediction(args):
    from .prediction import (
        freeze_prediction, reserve_prediction, review_prediction, revoke_control, verify_prediction,
    )
    if args.phase == "withdraw":
        return revoke_control(args.directory, args.control, args.reason, source=args.source)
    sources = _sources(args)
    if args.phase == "reserve":
        return reserve_prediction(args.directory, document(args.plan), sources=sources)
    locations = (args.directory, args.candidate, args.baseline)
    if args.phase == "freeze":
        return freeze_prediction(*locations, sources=sources)
    if args.phase == "verify":
        return verify_prediction(*locations, document(args.observations), sources=sources)
    return review_prediction(*locations, sources=sources)


def run(argv: list[str]):
    parser = argparse.ArgumentParser(prog="audio-investigation dsp")
    commands = parser.add_subparsers(required=True)
    cmd = commands.add_parser("import", help="Preserve CamillaDSP source in a new editable design")
    cmd.add_argument("source")
    cmd.add_argument("output")
    cmd.add_argument("--kernel", nargs=3, action="append", default=[], metavar=("NAME", "RATE", "FILE"))
    cmd.set_defaults(handle=_import)
    cmd = commands.add_parser("inspect", help="Trace config, design JSON or a reloaded emitted set")
    cmd.add_argument("source")
    cmd.add_argument("--rate", type=int)
    cmd.add_argument("--hz", nargs="+", type=float, default=[])
    cmd.set_defaults(handle=_inspect)
    cmd = commands.add_parser("diff", help="Compare ordered paths and realized coefficients")
    cmd.add_argument("before")
    cmd.add_argument("after")
    cmd.add_argument("--before-rate", type=int)
    cmd.add_argument("--after-rate", type=int)
    cmd.set_defaults(handle=_diff)
    cmd = commands.add_parser("emit", help="Emit independent file variants in a new directory")
    cmd.add_argument("design")
    cmd.add_argument("directory")
    cmd.add_argument("--rates", nargs="+", type=int)
    cmd.add_argument("--delay", nargs=2, action="append", default=[], metavar=("NAME", "SECONDS"))
    cmd.set_defaults(handle=_emit)
    for action, description, handler in [
            ("verify", "Probe every emitted rate numerically", _verify),
            ("render", "Simulate a saved recording and report unshifted error", _render)]:
        cmd = commands.add_parser(action, help=description)
        cmd.add_argument("directory")
        cmd.add_argument("--absolute-fs", type=float, default=1e-10)
        cmd.add_argument("--timing-frames", type=int, default=0)
        cmd.add_argument("--peak-fs", type=float, default=1)
        if action == "verify":
            cmd.add_argument("--rates", nargs="+", type=int)
            cmd.add_argument("--hz", nargs="+", type=float, default=[50, 1000, 10000])
            cmd.add_argument("--transfer-limit", type=float)
        else:
            cmd.add_argument("recording")
            cmd.add_argument("output")
            cmd.add_argument("--rate", type=int, required=True)
            cmd.add_argument("--reference")
            cmd.add_argument("--tail-frames", type=int, help="Zero-input suffix (default: full observation tail)")
        cmd.set_defaults(handle=handler)
    cmd = commands.add_parser("engine", help="Run pinned CamillaDSP on isolated file endpoints")
    cmd.add_argument("directory")
    cmd.add_argument("output")
    cmd.add_argument("--executable")
    cmd.add_argument("--rates", nargs="+", type=int)
    cmd.add_argument("--recording", nargs=3, action="append", default=[],
                     metavar=("RATE", "AUDIO", "REFERENCE"))
    cmd.add_argument("--absolute-fs", type=float, default=1e-10)
    cmd.add_argument("--timing-frames", type=int, default=0)
    cmd.add_argument("--peak-fs", type=float, default=1)
    cmd.add_argument("--timeout-s", type=float, default=15)
    cmd.set_defaults(handle=_engine)
    cmd = commands.add_parser("budget", help="Trace simultaneous margins, noise and protection")
    cmd.add_argument("directory")
    cmd.add_argument("profile")
    cmd.add_argument("--rate", type=int, required=True)
    cmd.add_argument("--recording")
    cmd.add_argument("--measured")
    cmd.add_argument("--band-hz", type=float, nargs=2)
    cmd.set_defaults(handle=_budget)
    cmd = commands.add_parser("rebalance", help="Propose and recheck a common input trim")
    cmd.add_argument("directory")
    cmd.add_argument("profile")
    cmd.add_argument("output")
    cmd.add_argument("--rates", type=int, nargs="+")
    cmd.set_defaults(handle=_rebalance)
    cmd = commands.add_parser("decide", help="Recheck the named DSP operation without dispatching it")
    cmd.add_argument("directory")
    cmd.add_argument("operation", choices=OPERATIONS)
    cmd.add_argument("--rates", nargs="+", type=int)
    cmd.add_argument("--outputs", nargs="+", type=int)
    for field in ("profile", "evidence", "content", "prior", "control", "output"):
        cmd.add_argument("--" + field)
    cmd.add_argument("--verification", nargs=2, action="append", default=[], metavar=("RATE", "DIRECTORY"))
    _take_options(cmd)
    cmd.set_defaults(handle=_decide)
    cmd = commands.add_parser("options", help="Keep baseline and exclude ineligible candidates")
    cmd.add_argument("profile")
    cmd.add_argument("--evidence", help="JSON evidence by candidate ID, including any engine requirements")
    cmd.add_argument("--baseline", required=True)
    cmd.add_argument("--rates", nargs="+", type=int, required=True)
    cmd.add_argument("--candidate", nargs=2, action="append", required=True, metavar=("ID", "DIRECTORY"))
    cmd.set_defaults(handle=_options)
    cmd = commands.add_parser("design", help="Compare emitted IIR, FIR, hybrid and unchanged options")
    cmd.add_argument("design")
    cmd.add_argument("profile")
    cmd.add_argument("request")
    cmd.add_argument("output")
    cmd.add_argument("--layout", help="A saved A07 layout, supplying only verified fitting rows")
    cmd.set_defaults(handle=_design)
    cmd = commands.add_parser("crossover-emit", help="Append independent crossover branch settings")
    cmd.add_argument("design")
    cmd.add_argument("request")
    cmd.add_argument("output")
    cmd.set_defaults(handle=_crossover_emit)
    cmd = commands.add_parser("crossover", help="Check all crossover groups at each fixed position")
    cmd.add_argument("profile")
    cmd.add_argument("request")
    cmd.add_argument("--baseline", required=True)
    cmd.add_argument("--candidate", nargs=2, action="append", required=True, metavar=("ID", "DIRECTORY"))
    cmd.add_argument("--output")
    cmd.set_defaults(handle=_crossover)
    cmd = commands.add_parser("targets", help="Compare detached target curves and compensation layers")
    cmd.add_argument("directory")
    cmd.add_argument("profile")
    cmd.add_argument("request")
    cmd.add_argument("--layout", help="A saved A07 layout, supplying only verified fitting rows")
    cmd.add_argument("--output")
    cmd.set_defaults(handle=_targets)
    for phase in ("reserve", "freeze", "verify", "review", "withdraw"):
        cmd = commands.add_parser("prediction-" + phase, help=phase.capitalize() + " an acoustic comparison")
        cmd.add_argument("directory")
        if phase == "withdraw":
            cmd.add_argument("control")
            cmd.add_argument("reason")
            cmd.add_argument("--source", required=True)
        else:
            _take_options(cmd)
            if phase == "reserve":
                cmd.add_argument("plan")
            else:
                cmd.add_argument("candidate")
                cmd.add_argument("baseline")
                if phase == "verify":
                    cmd.add_argument("observations")
        cmd.set_defaults(handle=_prediction, phase=phase)
    args = parser.parse_args(argv)
    try:
        return args.handle(args)
    except (TypeError, KeyError, AttributeError, IndexError, ArithmeticError) as exc:
        raise ValueError(f"Invalid DSP data: {exc}") from exc
