"""Command-line access to recording summaries, measurements and listening copies."""

import argparse
from contextlib import contextmanager, ExitStack, nullcontext
from importlib import import_module
import json
import sys

from . import (
    AudioError, ExperimentPlan, InvestigationRecord, RawPCM, analyze, compare, detect_events,
    generate_stimuli, local_output, open_audio, paired_output, plot, plot_comparison,
    render_comparison, spectrum,
)
from ._comparison_grid import on_side
from ._recipe import read_document
from ._record_json import read_json, require
from ._render import staged_group
from ._results import memory_guard, strict_json
from .verification import VerificationReport, verification_errors, verify_predictions


def _channels(value):
    try:
        return [int(index) for index in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected comma-separated channel indices") from exc


def _loudness_weights(value):
    pairs = []
    try:
        for entry in value.split(","):
            index, weight = entry.split("=")
            pairs.append((int(index), float(weight)))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected index=weight pairs, e.g. 0=1,2=1.41") from exc
    return pairs


def _input_options(command, side=""):
    prefix = f"--{side}-" if side else "--"
    command.add_argument(side or "path", metavar=side.upper() or "PATH")
    command.add_argument(prefix + "start-frame", type=int, default=0, help="First frame (zero-based)")
    command.add_argument(prefix + "stop-frame", type=int, help="Exclusive end frame")
    command.add_argument(prefix + "channels", type=_channels, help="Ordered zero-based indices, e.g. 2,0")
    _raw_options(command, side)


def _raw_options(command, side=""):
    prefix = f"--{side}-" if side else "--"
    title = f"{side.upper()} headerless PCM" if side else "headerless PCM"
    raw = command.add_argument_group(title, "Supply all four fields for raw input.")
    raw.add_argument(prefix + "raw-rate-hz", type=int, help="Sample rate in Hz")
    raw.add_argument(prefix + "raw-channels", type=int, help="Stored channel count")
    raw.add_argument(prefix + "raw-format", help="s16, s24, s32, f32 or f64 followed by le or be")
    raw.add_argument(prefix + "raw-layout", help="interleaved")


def _raw(args, side=""):
    prefix = f"{side}_" if side else ""
    fields = [getattr(args, prefix + "raw_" + key) for key in ("rate_hz", "channels", "format", "layout")]
    return RawPCM(*fields) if any(value is not None for value in fields) else None


@contextmanager
def _selection(args, side=""):
    prefix = f"{side}_" if side else ""
    # Label only this input's errors, including the final source check.
    with ExitStack() as stack:
        with on_side(side.upper()) if side else nullcontext():
            source = stack.enter_context(open_audio(getattr(args, side or "path"), raw=_raw(args, side)))
            selection = source.select(
                start_frame=getattr(args, prefix + "start_frame"),
                stop_frame=getattr(args, prefix + "stop_frame"),
                channels=getattr(args, prefix + "channels"),
            )
        yield selection
        with on_side(side.upper()) if side else nullcontext():
            stack.close()


def _comparison_options(command):
    _input_options(command, "a")
    _input_options(command, "b")
    command.add_argument("--pair", type=int, nargs=2, action="append", metavar=("I", "J"),
                         help="Map source channel I in A to J in B (repeatable)")
    timing = command.add_argument_group("timing and numerical gain")
    timing.add_argument("--estimate", action="store_true", help="Search without shifting")
    timing.add_argument("--align", action="store_true", help="Apply a supported estimate")
    timing.add_argument("--timing-model", default="integer", help="integer (default), fractional or drift")
    timing.add_argument("--max-drift-ppm", type=float, help="Positive bound for drift searches")
    timing.add_argument("--max-lag-frames", type=int, help="Search radius in comparison frames")
    timing.add_argument("--reference", type=int, nargs=6, metavar=("I", "A0", "A1", "J", "B0", "B1"),
                        help="Reference channels and absolute half-open source intervals")
    timing.add_argument("--lag-frames", type=int, help="Supplied grid delay (positive for later B)")
    timing.add_argument("--resample", action="store_true", help="Compare at the lower rate if different")
    timing.add_argument("--match-gain", type=int, nargs=4, metavar=("I", "J", "FIRST", "STOP"),
                        help="Fit B on one mapped pair and absolute A interval")
    evidence = command.add_argument_group("spectra and event candidates")
    evidence.add_argument("--spectrum", action="store_true")
    evidence.add_argument("--phase-coherence", action="store_true", help="B relative to A on paired grids")
    evidence.add_argument("--band-hz", type=float, nargs=2, metavar=("LOW", "HIGH"))
    evidence.add_argument("--window-ms", type=float, help="Spectrum or spectrogram aperture")
    evidence.add_argument("--events", action="store_true")
    evidence.add_argument("--event-tolerance-ms", type=float)
    evidence.add_argument("--limit", type=int, help="Event example count")
    export = command.add_argument_group("one optional export")
    export.add_argument("--details", metavar="NEW.json", help="All advanced timing windows or phase bins")
    export.add_argument("--basis", help="original (default), common_rate, aligned, corrected or gain_matched "
                                        "(last two for plots only)")
    export.add_argument("--view-pair", nargs=2, type=int, metavar=("I", "J"))
    export.add_argument("--plot", metavar="waveform|spectrogram")
    export.add_argument("--output", metavar="NEW.png")
    export.add_argument("--excerpts", nargs=2, metavar=("NEW_A.wav", "NEW_B.wav"))
    export.add_argument("--excerpt-frames", type=int, nargs=2, metavar=("FIRST", "STOP"),
                        help="Absolute half-open A interval")
    export.add_argument("--rate-hz", type=int, help="Common output rate")
    export.add_argument("--gain", type=float, help="Shared linear listening gain")
    export.add_argument("--cue-hz", type=float, help="Required frequency in both copies")


def _comparison_output(args):
    if sum(v is not None for v in (args.plot, args.excerpts, args.details)) > 1:
        raise AudioError("invalid_analysis", "Choose one of --plot, --excerpts or --details")
    if (args.plot is None) != (args.output is None):
        raise AudioError("invalid_analysis", "Supply --plot and --output together")
    if args.excerpts is not None:
        if args.excerpt_frames is None:
            raise AudioError("invalid_analysis", "--excerpts requires --excerpt-frames")
        return paired_output(*args.excerpts)
    if any(v is not None for v in (args.excerpt_frames, args.rate_hz, args.gain, args.cue_hz)):
        raise AudioError("invalid_analysis", "Listening copy settings require --excerpts")
    if args.plot is not None:
        return local_output(args.output)
    if args.basis is not None or args.view_pair is not None:
        raise AudioError("invalid_analysis", "--basis and --view-pair require --plot or --excerpts")
    if args.details is not None:
        return local_output(args.details)
    return nullcontext()


def _comparison(args):
    if args.align and args.estimate:
        raise AudioError("invalid_analysis", "Choose either --align or --estimate")
    timing = "align" if args.align else "estimate" if args.estimate else "none"
    ref = args.reference
    spectral = dict(band_hz=args.band_hz, window_ms=args.window_ms)
    with _comparison_output(args) as output, _selection(args, "a") as a, _selection(args, "b") as b:
        result = compare(
            a, b, pairs=args.pair, timing=timing, max_lag_frames=args.max_lag_frames,
            reference=(ref[:3], ref[3:]) if ref else None, lag_frames=args.lag_frames,
            timing_model=args.timing_model, max_drift_ppm=args.max_drift_ppm,
            phase_coherence=args.phase_coherence, details=output if args.details is not None else None,
            resample=args.resample, match_gain=args.match_gain, spectrum=args.spectrum,
            events=args.events, event_tolerance_ms=args.event_tolerance_ms, limit=args.limit,
            **(spectral if args.spectrum or args.phase_coherence or args.plot != "spectrogram" else {}),
        )
        if output is None or args.details is not None:
            return result.payload
        view = dict(basis="original" if args.basis is None else args.basis, view_pair=args.view_pair)
        if args.plot is not None:
            export = plot_comparison(
                a, b, result, kind=args.plot, output=output, **view,
                **(spectral if args.plot == "spectrogram" else {}),
            )
        else:
            export = render_comparison(
                a, b, result, outputs=output, excerpt_frames=args.excerpt_frames,
                rate_hz=args.rate_hz, gain=1 if args.gain is None else args.gain,
                cue_hz=args.cue_hz, **view,
            )
        return strict_json({**result.summary(), "export": export.summary()})


def _spectral_options(command):
    command.add_argument("--window", metavar="hann|boxcar")
    command.add_argument("--window-frames", type=int, help="Complete observation length")
    command.add_argument("--hop-frames", type=int, help="Nominal step between windows")
    command.add_argument("--fft-frames", type=int, help="Transform length including zero padding")
    command.add_argument("--band-hz", type=float, nargs=2, metavar=("LOW", "HIGH"))


def _record_options(commands):
    group = commands.add_parser("investigation", help="Keep a local investigation record", allow_abbrev=False)
    actions = group.add_subparsers(dest="action", required=True)
    for action in ("create", "show", "extend"):
        cmd = actions.add_parser(action, allow_abbrev=False)
        if action != "create":
            cmd.add_argument("record", metavar="RECORD.json")
        if action != "show":
            cmd.add_argument("request", metavar="REQUEST.json" if action == "create" else "UPDATE.json")
            cmd.add_argument("--output", metavar="NEW.json")
        cmd.add_argument("--full", action="store_true", help="Print the full snapshot")
        if action == "extend":
            _evidence_options(cmd)


def _evidence_options(cmd):
    cmd.add_argument("--result", nargs=2, action="append", metavar=("NAME", "JSON"))
    cmd.add_argument("--result-detail", nargs=2, action="append", metavar=("NAME", "PATH"))
    cmd.add_argument("--source", nargs=2, action="append", metavar=("ID", "PATH"))
    cmd.add_argument("--raw", nargs=5, action="append",
                     metavar=("ID", "RATE", "CHANNELS", "FORMAT", "LAYOUT"))
    cmd.add_argument("--manifest", nargs=2, action="append", metavar=("NAME", "FILE"))


def _named(items, option):
    values = {}
    for key, *args in items or []:
        require(key.strip() and key not in values, f"Supply a unique name for {option}: {key}")
        values[key] = args[0] if len(args) == 1 else args
    return values


def _evidence(args):
    sources = _named(args.source, "--source")
    for label, (rate, count, encoding, layout) in _named(args.raw, "--raw").items():
        require(label in sources, f"Missing --source for --raw {label}")
        try:
            raw = RawPCM(int(rate), int(count), encoding, layout)
        except ValueError as exc:
            raise AudioError("invalid_raw", f"{label}: raw rate and channel count must be integers") from exc
        sources[label] = (sources[label], raw)
    results = {name: read_json(path) for name, path in _named(args.result, "--result").items()}
    return dict(results=results, result_details=_named(args.result_detail, "--result-detail"),
                sources=sources, manifests=_named(args.manifest, "--manifest"))


def _record(args):
    if args.action == "create":
        record = InvestigationRecord.create(read_json(args.request))
    else:
        record = InvestigationRecord.load(args.record)
    if args.action == "extend":
        record = record.extend(read_json(args.request), **_evidence(args))
    payload = strict_json(record.to_dict() if args.full else record.summary())
    if args.action != "show" and args.output is not None:
        record.save(args.output)
    return payload


def _verify_options(commands):
    group = commands.add_parser("verify", help="Check predictions or inspect a report", allow_abbrev=False)
    actions = group.add_subparsers(dest="action", required=True)
    for action in ("check", "show"):
        cmd = actions.add_parser(action, allow_abbrev=False)
        cmd.add_argument("document", metavar="REQUEST.json" if action == "check" else "REPORT.json")
        cmd.add_argument("--full", action="store_true")
        if action == "check":
            cmd.add_argument("--record", metavar="RECORD.json")
            cmd.add_argument("--plan", metavar="PLAN.json")
            cmd.add_argument("--previous", metavar="REPORT.json")
            cmd.add_argument("--output", metavar="NEW.json")
            _evidence_options(cmd)


def _verify(args):
    if args.action == "show":
        report = VerificationReport.load(args.document)
    else:
        plan = ExperimentPlan.load(args.plan) if args.plan is not None else None
        record = InvestigationRecord.load(args.record) if args.record is not None else None
        previous = VerificationReport.load(args.previous) if args.previous is not None else None
        with verification_errors():
            request = read_json(args.document)
            options = _evidence(args)
        report = verify_predictions(request, plan=plan, record=record, previous=previous, **options)
    payload = strict_json(report.to_dict() if args.full else report.summary())
    if args.action == "check" and args.output is not None:
        report.save(args.output)
    return payload


def _experiment_options(commands):
    group = commands.add_parser("experiment", help="Plan checks or prepare offline stimuli",
                                allow_abbrev=False)
    actions = group.add_subparsers(dest="action", required=True)
    for action in ("plan", "show"):
        cmd = actions.add_parser(action, allow_abbrev=False)
        cmd.add_argument("document", metavar="REQUEST.json" if action == "plan" else "PLAN.json")
        cmd.add_argument("--investigation", metavar="RECORD.json")
        cmd.add_argument("--full", action="store_true", help="Print the complete plan")
        if action == "plan":
            cmd.add_argument("--output", metavar="NEW.json")
    generate = actions.add_parser("generate", allow_abbrev=False)
    choice = generate.add_mutually_exclusive_group(required=True)
    choice.add_argument("--plan", metavar="PLAN.json")
    choice.add_argument("--recipe", metavar="RECIPE.json")
    generate.add_argument("--output-dir", required=True, help="New directory for WAVs and manifest")
    generate.add_argument("--source", metavar="PATH")
    _raw_options(generate)


def _experiment(args):
    if args.action == "generate":
        request = ExperimentPlan.load(args.plan) if args.plan is not None else read_document(args.recipe)
        return strict_json(generate_stimuli(request, args.output_dir, source=args.source, raw=_raw(args)))
    record = InvestigationRecord.load(args.investigation) if args.investigation is not None else None
    if args.action == "plan":
        plan = ExperimentPlan.create(read_document(args.document), investigation=record)
    else:
        plan = ExperimentPlan.load(args.document)
    result = plan.to_dict() if args.full else plan.summary()
    if record is not None:
        link = plan.check_record(record)
        if not args.full:
            result["investigation"] = link
    payload = strict_json(result)
    if args.action == "plan" and args.output is not None:
        plan.save(args.output)
    return payload


# Only the selected file group loads its parser and numerical dependencies.
_FILE_GROUPS = {
    "coverage": ("recording", "Verify and examine incomplete recordings"),
    "acoustics": ("acoustics.cli", "Exchange and assess saved acoustic measurements"),
    "dsp": ("dsp.cli", "Inspect, design and verify offline processing graphs"),
}


def _file_command(command, argv):
    module, _ = _FILE_GROUPS[command]
    try:
        handler = import_module(f".{module}", __package__)
        return strict_json(handler.run(argv))
    except ModuleNotFoundError as exc:
        raise AudioError("unavailable_capability", f"{command} requires {exc.name}") from exc
    except OSError as exc:
        raise AudioError("io_error", str(exc)) from exc
    except (TypeError, KeyError, AttributeError, IndexError, ArithmeticError, RecursionError) as exc:
        raise AudioError("invalid_request", f"Invalid {command} data: {exc}") from exc
    except ValueError as exc:
        # The YAML reader adds the exact installation hint to the import failure.
        code = "unavailable_capability" if isinstance(exc.__cause__, ImportError) else "invalid_request"
        raise AudioError(code, str(exc)) from exc


class _InstalledVersion(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        from importlib.metadata import version

        print(f"{parser.prog} {version('audio-investigation')}")
        parser.exit()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if argv and argv[0] in _FILE_GROUPS:
            with memory_guard(argv[0]):
                payload = _file_command(argv[0], argv[1:])
        else:
            with memory_guard("recording access"):
                payload = _ordinary(argv)
    except AudioError as exc:
        print(json.dumps({"code": exc.code, "message": exc.message}), file=sys.stderr)
        return 1

    print(payload)
    return 0


def _ordinary(argv):
    parser = argparse.ArgumentParser(prog="audio-investigation", allow_abbrev=False)
    parser.add_argument("--version", action=_InstalledVersion, nargs=0, help="Show the installed version")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser(
        "inspect", help="Print a recording summary as JSON", allow_abbrev=False
    )
    _input_options(inspect)
    analysis = commands.add_parser(
        "analyze", help="Measure the original selection and print JSON", allow_abbrev=False
    )
    _input_options(analysis)
    analysis.add_argument("--quiet-dbfs", type=float, help="Count RMS windows at or below this level")
    analysis.add_argument(
        "--loudness-weights", type=_loudness_weights, action="extend", metavar="I=G,J=G,...",
        help="Power weights by source index (0 for LFE, 1 or 1.41)",
    )
    analysis.add_argument("--details", metavar="PATH", help="Write windows and blocks to new JSON")
    events = commands.add_parser(
        "events", help="Rank source-rate event candidates and print JSON", allow_abbrev=False
    )
    _input_options(events)
    events.add_argument("--limit", type=int, default=10, help="Global shortlist size (default 10)")
    events.add_argument("--transient-db", type=float, default=18, help="Jump and attack margin")
    events.add_argument("--drop-db", type=float, default=20, help="Minimum RMS attenuation")
    events.add_argument("--min-gap-frames", type=int, help="Minimum exact zero run (default 1 ms)")
    events.add_argument("--repeat-frames", type=int, nargs="+", action="extend",
                        help="Adjacent block lengths (default 64 128 256)")
    events.add_argument("--counter-channel", type=int, help="Selected signed PCM +1 counter index")
    events.add_argument("--details", metavar="PATH", help="Stream all event candidates to new JSON")
    spectra = commands.add_parser(
        "spectrum", help="Measure source-rate spectra and print JSON", allow_abbrev=False
    )
    _input_options(spectra)
    _spectral_options(spectra)
    spectra.add_argument("--fundamental-hz", type=float, help="Reference for harmonic matches")
    spectra.add_argument("--test-alias-hz", type=float, help="Hypothetical frequency above Nyquist")
    spectra.add_argument("--details", metavar="PATH", help="Stream all spectral slices to new JSON")
    chart = commands.add_parser(
        "plot", help="Write a source-aligned PNG and print JSON", allow_abbrev=False,
    )
    _input_options(chart)
    chart.add_argument("--kind", required=True, metavar="waveform|spectrogram")
    chart.add_argument("--output", required=True, help="New PNG path")
    _spectral_options(chart.add_argument_group("spectrogram only"))
    copy = commands.add_parser(
        "render", help="Write a listening WAV and print its provenance", allow_abbrev=False
    )
    _input_options(copy)
    copy.add_argument("--output", required=True, help="New PCM16 WAV path")
    view = copy.add_mutually_exclusive_group()
    view.add_argument("--mix", choices=("mono", "keep", "mid", "side"), default="mono")
    view.add_argument("--weights", type=float, nargs="+", help="One per selected channel in order")
    copy.add_argument("--rate-hz", type=int, help="Output rate (default source rate)")
    copy.add_argument("--speed", type=float, default=1, help="Source seconds per output second")
    copy.add_argument("--cue-hz", type=float, help="Source frequency that must remain in band")
    copy.add_argument("--band-hz", type=float, nargs=2, metavar=("LOW", "HIGH"))
    copy.add_argument("--shift-hz", type=float, default=0, help="Signed shift before speed change")
    copy.add_argument("--gain", type=float, default=1, help="Requested linear gain")
    copy.add_argument("--leading-frames", type=int, default=0, help="Leading zeros at output rate")
    copy.add_argument("--trailing-frames", type=int, default=0, help="Trailing zeros at output rate")
    comparison = commands.add_parser(
        "compare", help="Compare two selections and print JSON", allow_abbrev=False,
    )
    _comparison_options(comparison)
    _record_options(commands)
    _verify_options(commands)
    _experiment_options(commands)
    for name, (_, description) in _FILE_GROUPS.items():
        commands.add_parser(name, help=description, add_help=False)
    # argparse treats a separate -inf as an option. Keep non-finite values
    # on the same validation path as other numeric arguments.
    nonfinite = ("-inf", "-infinity", "-nan")
    numeric = ("--quiet-dbfs", "--fundamental-hz", "--test-alias-hz", "--transient-db", "--drop-db")
    if argv and argv[0] == "compare":
        numeric = ("--window-ms", "--event-tolerance-ms", "--gain", "--cue-hz", "--max-drift-ppm")
    for i in range(len(argv) - 2, 0, -1):
        if argv[i] in numeric:
            if argv[i + 1].lower() in nonfinite:
                argv[i:i + 2] = [f"{argv[i]}={argv[i + 1]}"]
        elif argv[0] in ("spectrum", "plot", "compare") and argv[i] == "--band-hz":
            # Both signs are invalid. Multi-value options cannot use --flag=value.
            for j in range(i + 1, min(i + 3, len(argv))):
                if argv[j].lower() in nonfinite:
                    argv[j] = argv[j][1:]
    args = parser.parse_args(argv)

    if args.command == "investigation":
        return _record(args)
    if args.command == "verify":
        return _verify(args)
    if args.command == "experiment":
        return _experiment(args)
    return _comparison(args) if args.command == "compare" else _single(args)


def _single(args):
    investigation = args.command in ("spectrum", "events", "plot")
    stage = nullcontext()
    if args.command == "plot":
        stage = local_output(args.output)
    elif investigation and args.details is not None:
        stage = local_output(args.details)
    with ExitStack() as outputs, stage as output, _selection(args) as window:
        if args.command == "inspect":
            summary = window.summary()
        elif args.command == "analyze":
            result = analyze(
                window, quiet_dbfs=args.quiet_dbfs, loudness_weights=args.loudness_weights
            )
        elif args.command == "events":
            payload = detect_events(
                window, limit=args.limit, transient_db=args.transient_db, drop_db=args.drop_db,
                min_gap_frames=args.min_gap_frames, repeat_frames=args.repeat_frames or (64, 128, 256),
                counter_channel=args.counter_channel, details=output,
            ).payload
        elif args.command in ("spectrum", "plot"):
            grid = dict(
                window_frames=args.window_frames, hop_frames=args.hop_frames,
                fft_frames=args.fft_frames, band_hz=args.band_hz,
            )
            if args.window is not None:
                grid["window"] = args.window
            # The result is already serialized before either context exits.
            if args.command == "plot":
                payload = plot(window, kind=args.kind, output=output, **grid).payload
            else:
                payload = spectrum(
                    window, fundamental_hz=args.fundamental_hz, test_alias_hz=args.test_alias_hz,
                    details=output, **grid,
                ).payload
        else:
            # The output stack exits after the selection's final identity check.
            summary, = outputs.enter_context(staged_group(
                [(window, args.output)], mix=args.weights or args.mix, rate_hz=args.rate_hz,
                speed=args.speed, cue_hz=args.cue_hz, band_hz=args.band_hz,
                shift_hz=args.shift_hz, gain=args.gain, leading_frames=args.leading_frames,
                trailing_frames=args.trailing_frames,
            ))
            return strict_json(summary)
    # Finish source validation and buffer stdout before publishing any detail.
    with memory_guard("summary serialization"):
        export = args.command == "analyze" and args.details is not None
        if args.command == "analyze":
            summary = result.summary()
            if export:
                summary["details"] = args.details
        if not investigation:
            payload = json.dumps(summary, allow_nan=False)
    if export:
        result.write_details(args.details)
    return payload
