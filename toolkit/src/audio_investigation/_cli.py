"""Command-line access to recording summaries, measurements and listening copies."""

import argparse
import json
import sys

from . import AudioError, RawPCM, analyze, open_audio, render
from ._analysis import memory_guard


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
    # argparse treats a separate -inf as an option. Keep signed non-finite
    # thresholds on the same validation path as other numeric arguments.
    argv = list(sys.argv[1:] if argv is None else argv)
    for i in range(len(argv) - 2, 0, -1):
        if argv[i] == "--quiet-dbfs" and argv[i + 1].lower() in ("-inf", "-infinity", "-nan"):
            argv[i:i + 2] = [f"--quiet-dbfs={argv[i + 1]}"]
    args = parser.parse_args(argv)

    fields = (args.raw_rate_hz, args.raw_channels, args.raw_format, args.raw_layout)
    description = RawPCM(*fields) if any(value is not None for value in fields) else None
    try:
        with memory_guard("recording access"), open_audio(args.path, raw=description) as source:
            window = source.select(
                start_frame=args.start_frame, stop_frame=args.stop_frame, channels=args.channels
            )
            if args.command == "inspect":
                summary = window.summary()
            elif args.command == "analyze":
                result = analyze(
                    window, quiet_dbfs=args.quiet_dbfs, loudness_weights=args.loudness_weights
                )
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
            payload = json.dumps(summary, allow_nan=False)
        if export:
            result.write_details(args.details)
    except AudioError as exc:
        print(json.dumps({"code": exc.code, "message": exc.message}), file=sys.stderr)
        return 1

    print(payload)
    return 0
