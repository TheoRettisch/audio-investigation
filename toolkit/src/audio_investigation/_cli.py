"""Command-line access to recording summaries."""

import argparse
import json
import sys

from . import AudioError, RawPCM, open_audio


def _channels(value):
    try:
        return [int(index) for index in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected comma-separated channel indices") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(prog="audio-investigation")
    commands = parser.add_subparsers(required=True)
    inspect = commands.add_parser(
        "inspect", help="Print a recording summary as JSON", allow_abbrev=False
    )
    inspect.add_argument("path", metavar="PATH")
    inspect.add_argument("--start-frame", type=int, default=0, help="First frame (zero-based)")
    inspect.add_argument("--stop-frame", type=int, help="Exclusive end frame")
    inspect.add_argument("--channels", type=_channels, help="Ordered zero-based indices, e.g. 2,0")
    raw = inspect.add_argument_group("headerless PCM", "Supply all four fields for raw input.")
    raw.add_argument("--raw-rate-hz", type=int, help="Sample rate in Hz")
    raw.add_argument("--raw-channels", type=int, help="Stored channel count")
    raw.add_argument("--raw-format", help="s16, s24, s32, f32 or f64 followed by le or be")
    raw.add_argument("--raw-layout", help="interleaved")
    args = parser.parse_args(argv)

    fields = (args.raw_rate_hz, args.raw_channels, args.raw_format, args.raw_layout)
    description = RawPCM(*fields) if any(value is not None for value in fields) else None
    try:
        with open_audio(args.path, raw=description) as source:
            summary = source.select(
                start_frame=args.start_frame, stop_frame=args.stop_frame, channels=args.channels
            ).summary()
    except AudioError as exc:
        print(json.dumps({"code": exc.code, "message": exc.message}), file=sys.stderr)
        return 1

    print(json.dumps(summary, allow_nan=False))
    return 0
