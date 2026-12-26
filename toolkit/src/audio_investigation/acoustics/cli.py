"""CLI adapters for the offline acoustic operations."""

import argparse

from .._details import publish_snapshot
from .._record_json import encode, fields, read_json
from . import calibration, exchange, excitation, measurements, products, timing, reflections, quality, spatial
from ._common import require


def _audio_options(parser):
    parser.add_argument("--channel", type=int, default=0, help="Zero-based source channel")
    parser.add_argument("--start-frame", type=int, default=0)
    parser.add_argument("--stop-frame", type=int)
    parser.add_argument("--metadata", help="Explicit JSON interpretation or exported WAV metadata")


def _audio(args, *, kind="recording"):
    return exchange.read_audio(
        args.path, kind=kind, channel=args.channel, start_frame=args.start_frame,
        stop_frame=args.stop_frame, metadata=read_json(args.metadata) if args.metadata else None,
    )


def _exchange(args):
    if args.kind in ("recording", "impulse"):
        require(not args.columns and not args.layout, "Table options require a text input")
        data = _audio(args, kind=args.kind)
        output = exchange.write_audio(data, args.output) if args.output else None
    else:
        require(args.channel == 0 and args.start_frame == 0 and args.stop_frame is None,
                "Channel and frame selection require audio")
        require(not args.layout or args.output, "Supply --output for table export")
        data = exchange.read_table(
            args.path, kind=args.kind, metadata=read_json(args.metadata) if args.metadata else None,
            columns=args.columns.split(",") if args.columns else None,
        )
        output = exchange.write_table(data, args.output, layout=args.layout or "csv") if args.output else None
    return {**data.summary(), "output": output}


def _calibrate(args):
    record = calibration.calibrate(read_json(args.request))
    if args.output:
        publish_snapshot(args.output, encode(record))
    return record


def _profile_options(parser):
    parser.add_argument("--chain", help="Current acquisition chain JSON")
    parser.add_argument("--profile", help="Microphone frequency table")
    parser.add_argument("--profile-metadata", help="Profile orientation and microphone binding JSON")


def _profile(args):
    require(not args.profile_metadata or args.profile, "Profile metadata requires a profile")
    if args.profile:
        return exchange.read_table(args.profile, kind="calibration",
                                   metadata=read_json(args.profile_metadata) if args.profile_metadata else None)


def _correct(args):
    require(args.chain and args.profile, "Supply --chain and --profile for correction")
    data = exchange.read_table(args.path, metadata=read_json(args.metadata) if args.metadata else None)
    result = calibration.correct(data, _profile(args), chain=read_json(args.chain))
    return dict(result.summary(), output=exchange.write_table(result, args.output))


def _level(args):
    audio = _audio(args)
    chain = read_json(args.chain) if args.chain else None
    result = calibration.level(
        audio, audio.rate_hz, weighting=args.weighting, band_hz=args.band_hz, chain=chain,
        calibration=read_json(args.calibration) if args.calibration else None,
        profile=_profile(args),
    )
    return dict(result, source=audio.summary())


def _generate(args):
    control = excitation.generate(read_json(args.recipe))
    summary = control.summary()
    if args.output:
        summary["output"] = exchange.write_audio(control, args.output)
    return summary


def _estimate(args):
    measured = _audio(args)
    if args.recipe:
        reference = excitation.generate(read_json(args.recipe))
    elif args.reference:
        reference = exchange.read_audio(
            args.reference, metadata=read_json(args.reference_metadata) if args.reference_metadata else None,
        )
    else:
        require(args.reference_channel != args.channel, "Select a separate reference channel")
        reference = exchange.read_audio(args.path, channel=args.reference_channel,
                                        start_frame=args.start_frame, stop_frame=args.stop_frame)
        require(reference.summary()["source"]["source"]["sha256"] ==
                measured.summary()["source"]["source"]["sha256"], "Source changed between channels")
    require(not args.reference_metadata or args.reference, "Use --reference-metadata with --reference")
    result = measurements.estimate(
        reference, measured, measured.rate_hz, family=args.family, window_frames=args.window_frames,
        band_hz=args.band_hz, time_reference=args.time_reference, independent=args.independent,
        repeat_conditions=read_json(args.repeat_conditions) if args.repeat_conditions else None,
        min_excitation_fs=args.min_excitation_fs,
    )
    return dict(result.summary(), output=result.save(args.output) if args.output else None)


def _products(args):
    control = excitation.generate(read_json(args.recipe))
    clean = exchange.read_audio(args.clean) if args.clean else None
    return products.characterize(control, _audio(args), clean=clean, floor_fs=args.floor_fs,
                                 compression_db=args.compression_db)


def _moving(args):
    data = _audio(args)
    view = measurements.moving_average(data, data.rate_hz, window_frames=args.window_frames,
                                       position_notes=args.position_notes)
    return dict(view.summary(), output=exchange.write_table(view, args.output) if args.output else None)


def _clock(args):
    return timing.clock_fit(read_json(args.markers), args.rate_hz, clock=args.clock,
                            reference_clock=args.reference_clock, reference_rate_hz=args.reference_rate_hz,
                            max_ppm=args.max_ppm, tolerance_frames=args.tolerance_frames)


def _timing(args):
    def pair(a, b, am, bm):
        return (exchange.read_audio(a, kind="impulse", metadata=read_json(am) if am else None),
                exchange.read_audio(b, kind="impulse", metadata=read_json(bm) if bm else None))

    return timing.compare(
        *pair(args.left, args.right, args.left_metadata, args.right_metadata),
        repeats=[pair(*r) for r in args.repeat], band_hz=args.band_hz, max_lag_frames=args.max_lag_frames,
        assumed_temperature_c=args.assumed_temperature_c, tolerance_frames=args.tolerance_frames,
        arrival_fraction=args.arrival_fraction, floor_fs=args.floor_fs, margin=args.margin,
        max_ppm=args.max_ppm, marker_tolerance_frames=args.marker_tolerance_frames,
    )


def _reflections(args):
    require(not args.plot or args.output, "Supply --output to save requested plots")
    studies = []
    for path, metadata in [(args.path, args.metadata), *args.position]:
        signal = exchange.read_audio(path, kind="impulse", channel=args.channel, start_frame=args.start_frame,
                                     stop_frame=args.stop_frame, metadata=read_json(metadata) if metadata else None)
        studies.append(reflections.analyze(
            signal, anchor_frame=args.anchor_frame, direct_frames=args.direct_frames,
            gate_frames=args.gate_frames, shape=args.shape, cycles=args.cycles, band_hz=args.band_hz,
            waterfall_frames=args.waterfall_frames, hop_frames=args.hop_frames,
            separation_frames=args.separation_frames, floor_fs=args.floor_fs, max_bins=args.max_bins,
        ))
    options = dict(peaks=args.peak_hz, dips=args.dip_hz, min_contrast_db=args.min_contrast_db,
                   tolerance_hz=args.tolerance_hz)
    report = reflections.investigate(studies, **options)
    if args.output:
        report["output"] = reflections.save(studies, args.output, plot=args.plot, **options)
    return report


def _quality(args):
    doc = read_json(args.document)
    if args.reopen:
        result = quality.verify(doc, current_sources=args.current_source, policy_id=args.policy_id)
    else:
        require(not args.current_source and not args.policy_id, "Current bindings require --reopen")
        fields(doc, "policy observations", "purposes")
        result = quality.assess(**doc)
    if args.changes:
        decision = quality.compare(result, read_json(args.changes), purpose=args.purpose)
    else:
        decision = None
    if args.output:
        publish_snapshot(args.output, encode(result))
    return dict(result, comparison=decision) if decision else result


def _layout(args):
    doc = read_json(args.document)
    if isinstance(doc, dict) and "schema" in doc:
        plan = spatial.Layout.from_dict(doc)
    else:
        fields(doc, "frequencies_hz", "layout positions max_takes center_repeats spatial_threshold_db adaptive")
        plan = spatial.Layout(**doc)
    require(not (args.event or args.moving) or args.output, "Supply --output to retain the layout history")
    if args.event:
        plan.apply(read_json(args.event))
    if args.moving:
        plan.add_moving(exchange.read_table(args.moving))
    result = plan.summary()
    if args.fit_rows:
        result["fit_rows"] = plan.fit_rows(profile=args.profile or "shared")
    else:
        require(not args.profile, "Profile selection requires --fit-rows")
    if args.output:
        plan.save(args.output)
    return result


def run(argv: list[str]):
    parser = argparse.ArgumentParser(prog="audio-investigation acoustics", allow_abbrev=False)
    commands = parser.add_subparsers(required=True)

    table = commands.add_parser("exchange", help="Inspect or export one acoustic source", allow_abbrev=False)
    table.add_argument("kind", choices=exchange.KINDS)
    table.add_argument("path")
    table.add_argument("--columns", help="Comma-separated units for a headerless table")
    table.add_argument("--output", help="New table file or new WAV directory")
    table.add_argument("--layout", choices=["csv", "tsv", "space", "rew"])
    _audio_options(table)
    table.set_defaults(handler=_exchange)

    cal = commands.add_parser("calibrate", help="Evaluate supplied calibration checks", allow_abbrev=False)
    cal.add_argument("request")
    cal.add_argument("--output", help="New calibration JSON")
    cal.set_defaults(handler=_calibrate)

    level = commands.add_parser("level", help="Measure relative or calibrated RMS", allow_abbrev=False)
    level.add_argument("path")
    level.add_argument("--weighting", choices=["A", "C", "Z"], default="Z")
    level.add_argument("--band-hz", nargs=2, type=float)
    level.add_argument("--calibration", help="Saved calibrate output")
    _audio_options(level)
    _profile_options(level)
    level.set_defaults(handler=_level)

    correction = commands.add_parser("correct", help="Apply a bound microphone profile", allow_abbrev=False)
    correction.add_argument("path")
    correction.add_argument("--metadata", help="Explicit response interpretation JSON")
    correction.add_argument("--output", required=True, help="New response table")
    _profile_options(correction)
    correction.set_defaults(handler=_correct)

    gen = commands.add_parser("generate", help="Inspect or generate an acoustic recipe", allow_abbrev=False)
    gen.add_argument("recipe")
    gen.add_argument("--output", help="New control WAV and metadata directory")
    gen.set_defaults(handler=_generate)

    estimate = commands.add_parser("estimate", help="Estimate a transfer and impulse", allow_abbrev=False)
    estimate.add_argument("path", help="Measured recording")
    _audio_options(estimate)
    ref = estimate.add_mutually_exclusive_group(required=True)
    ref.add_argument("--recipe", help="Replay a generated reference")
    ref.add_argument("--reference", help="Explicit separate reference recording")
    ref.add_argument("--reference-channel", type=int, help="Synchronous electrical channel in the same file")
    estimate.add_argument("--reference-metadata")
    estimate.add_argument("--time-reference", help="Name the established common time base")
    estimate.add_argument("--family", choices=["log_sweep", "noise", "programme", "mls"])
    estimate.add_argument("--window-frames", type=int)
    estimate.add_argument("--band-hz", nargs=2, type=float)
    estimate.add_argument("--min-excitation-fs", type=float, default=1e-8)
    estimate.add_argument("--independent", action="store_true", help="Attest disjoint independent observations")
    estimate.add_argument("--repeat-conditions", help="JSON array of conditions for each repeated window")
    estimate.add_argument("--output", help="New measurement directory")
    estimate.set_defaults(handler=_estimate)

    lines = commands.add_parser("products", help="Analyze tone, burst and level trials", allow_abbrev=False)
    lines.add_argument("path")
    _audio_options(lines)
    lines.add_argument("--recipe", required=True)
    lines.add_argument("--clean", help="Matched clean recording, defaults to dry reference")
    lines.add_argument("--floor-fs", type=float, default=1e-10)
    lines.add_argument("--compression-db", type=float, default=0.5)
    lines.set_defaults(handler=_products)

    moving = commands.add_parser("moving", help="Average moving microphone magnitudes", allow_abbrev=False)
    moving.add_argument("path")
    _audio_options(moving)
    moving.add_argument("--window-frames", type=int, required=True)
    moving.add_argument("--position-notes")
    moving.add_argument("--output", help="New magnitude table")
    moving.set_defaults(handler=_moving)

    clock = commands.add_parser("clock", help="Fit an independent marker clock", allow_abbrev=False)
    clock.add_argument("markers", help="JSON list of [reference, capture] frames")
    clock.add_argument("--rate-hz", type=int, required=True)
    clock.add_argument("--reference-rate-hz", type=int)
    clock.add_argument("--clock", required=True)
    clock.add_argument("--reference-clock", required=True)
    clock.add_argument("--max-ppm", type=float, default=250)
    clock.add_argument("--tolerance-frames", type=float, default=0.25)
    clock.set_defaults(handler=_clock)

    pair = commands.add_parser("timing", help="Compare unshifted impulse arrivals", allow_abbrev=False)
    pair.add_argument("left")
    pair.add_argument("right")
    pair.add_argument("--left-metadata")
    pair.add_argument("--right-metadata")
    pair.add_argument("--max-lag-frames", type=int, required=True)
    pair.add_argument("--band-hz", nargs=2, type=float)
    pair.add_argument("--repeat", action="append", nargs=4, default=[],
                      metavar=("LEFT", "RIGHT", "LEFT_JSON", "RIGHT_JSON"))
    pair.add_argument("--assumed-temperature-c", type=float, default=20)
    pair.add_argument("--tolerance-frames", type=float, default=1)
    pair.add_argument("--floor-fs", type=float, default=1e-8)
    pair.add_argument("--arrival-fraction", type=float, default=0.05)
    pair.add_argument("--margin", type=float, default=0.05)
    pair.add_argument("--max-ppm", type=float, default=250)
    pair.add_argument("--marker-tolerance-frames", type=float, default=0.25)
    pair.set_defaults(handler=_timing)

    views = commands.add_parser("reflections", help="Compare aligned acoustic views", allow_abbrev=False)
    views.add_argument("path")
    _audio_options(views)
    views.add_argument("--position", nargs=2, action="append", default=[], metavar=("WAV", "METADATA"))
    views.add_argument("--anchor-frame", type=int)
    views.add_argument("--direct-frames", type=int, required=True)
    views.add_argument("--gate-frames", type=int, nargs="+", required=True)
    views.add_argument("--cycles", type=float, default=6)
    views.add_argument("--shape", choices=["rectangular", "cosine_end"], default="rectangular")
    views.add_argument("--band-hz", nargs=2, type=float)
    views.add_argument("--waterfall-frames", type=int)
    views.add_argument("--hop-frames", type=int)
    views.add_argument("--separation-frames", type=int, default=3)
    views.add_argument("--floor-fs", type=float, default=1e-8)
    views.add_argument("--max-bins", type=int, default=4096)
    views.add_argument("--peak-hz", nargs=2, type=float, action="append", default=[])
    views.add_argument("--dip-hz", nargs=2, type=float, action="append", default=[])
    views.add_argument("--min-contrast-db", type=float, default=3)
    views.add_argument("--tolerance-hz", type=float, default=0)
    views.add_argument("--output", help="New directory for CSVs, report and requested figures")
    views.add_argument("--plot", action="store_true")
    views.set_defaults(handler=_reflections)

    assessment = commands.add_parser("quality", help="Assess support by band and purpose", allow_abbrev=False)
    assessment.add_argument("document", help="Assessment request or saved report")
    assessment.add_argument("--reopen", action="store_true")
    assessment.add_argument("--current-source", action="append", help="Current owner revision, repeat as needed")
    assessment.add_argument("--policy-id", help="Expected frozen policy digest")
    assessment.add_argument("--changes", help="JSON list of measured dB benefit by band")
    assessment.add_argument("--purpose", choices=quality.PURPOSES, default="tonal")
    assessment.add_argument("--output", help="New quality report JSON")
    assessment.set_defaults(handler=_quality)

    layout = commands.add_parser("layout", help="Inspect or advance one microphone layout", allow_abbrev=False)
    layout.add_argument("document", help="Initial layout JSON or saved private layout")
    action = layout.add_mutually_exclusive_group()
    action.add_argument("--event", help="One explicit placement, observation or role event JSON")
    action.add_argument("--moving", help="Magnitude table from the moving command")
    layout.add_argument("--fit-rows", action="store_true", help="Include eligible fixed fitting rows")
    layout.add_argument("--profile", choices=["shared", "solo"], help="Profile for fitting rows")
    layout.add_argument("--output", help="New owner-private layout snapshot JSON")
    layout.set_defaults(handler=_layout)

    args = parser.parse_args(argv)
    return args.handler(args)
