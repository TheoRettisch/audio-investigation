"""Command-line access to recording summaries, measurements and listening copies."""

import argparse
from contextlib import nullcontext
import json
import sys

from . import (
    AudioError, RawPCM, analyze, detect_events, local_output, open_audio, plot, render, spectrum,
)
from ._results import memory_guard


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


def _input_options(command):
    command.add_argument("path", metavar="PATH")
    command.add_argument("--start-frame", type=int, default=0, help="First frame (zero-based)")
    command.add_argument("--stop-frame", type=int, help="Exclusive end frame")
    command.add_argument("--channels", type=_channels, help="Ordered zero-based indices, e.g. 2,0")
    raw = command.add_argument_group("headerless PCM", "Supply all four fields for raw input.")
    raw.add_argument("--raw-rate-hz", type=int, help="Sample rate in Hz")
    raw.add_argument("--raw-channels", type=int, help="Stored channel count")
    raw.add_argument("--raw-format", help="s16, s24, s32, f32 or f64 followed by le or be")
    raw.add_argument("--raw-layout", help="interleaved")


def _spectral_options(command):
    command.add_argument("--window", metavar="hann|boxcar")
    command.add_argument("--window-frames", type=int, help="Complete observation length")
    command.add_argument("--hop-frames", type=int, help="Nominal step between windows")
    command.add_argument("--fft-frames", type=int, help="Transform length including zero padding")
    command.add_argument("--band-hz", type=float, nargs=2, metavar=("LOW", "HIGH"))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="audio-investigation")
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
    # argparse treats a separate -inf as an option. Keep non-finite values
    # on the same validation path as other numeric arguments.
    argv = list(sys.argv[1:] if argv is None else argv)
    nonfinite = ("-inf", "-infinity", "-nan")
    for i in range(len(argv) - 2, 0, -1):
        if argv[i] in ("--quiet-dbfs", "--fundamental-hz", "--test-alias-hz",
                       "--transient-db", "--drop-db"):
            if argv[i + 1].lower() in nonfinite:
                argv[i:i + 2] = [f"{argv[i]}={argv[i + 1]}"]
        elif argv[0] in ("spectrum", "plot") and argv[i] == "--band-hz":
            # Both signs are invalid. Multi-value options cannot use --flag=value.
            for j in range(i + 1, min(i + 3, len(argv))):
                if argv[j].lower() in nonfinite:
                    argv[j] = argv[j][1:]
    args = parser.parse_args(argv)

    fields = (args.raw_rate_hz, args.raw_channels, args.raw_format, args.raw_layout)
    description = RawPCM(*fields) if any(value is not None for value in fields) else None
    try:
        investigation = args.command in ("spectrum", "events", "plot")
        stage = nullcontext()
        if args.command == "plot":
            stage = local_output(args.output)
        elif investigation and args.details is not None:
            stage = local_output(args.details)
        with (
            memory_guard("recording access"),
            stage as output,
            open_audio(args.path, raw=description) as source,
        ):
            window = source.select(
                start_frame=args.start_frame, stop_frame=args.stop_frame, channels=args.channels
            )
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
                summary = render(
                    window, args.output, mix=args.weights or args.mix, rate_hz=args.rate_hz,
                    speed=args.speed, cue_hz=args.cue_hz, band_hz=args.band_hz,
                    shift_hz=args.shift_hz, gain=args.gain, leading_frames=args.leading_frames,
                    trailing_frames=args.trailing_frames,
                )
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
    except AudioError as exc:
        print(json.dumps({"code": exc.code, "message": exc.message}), file=sys.stderr)
        return 1

    print(payload)
    return 0
