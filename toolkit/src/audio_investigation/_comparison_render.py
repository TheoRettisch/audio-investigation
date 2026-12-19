"""Matched listening copies cropped from two independently verified originals."""

from contextlib import contextmanager, ExitStack
from fractions import Fraction
import math
from uuid import uuid4

from ._comparison import _ordered
from ._comparison_export import checked_view
from ._comparison_grid import NativeInterval, on_side, paired_interval
from ._formats import AudioError
from ._processing import _check_cue, _conversion
from ._render import PairedOutput, _destinations, _stage_group, publishing, requested_gain
from ._results import Investigation, integer_setting, memory_guard, strict_json
from .budget import MAX_SECONDS, MAX_WAV_BASE64, Size, split


def _settings(a, b, frames, rate, gain, cue):
    if not _ordered(frames) or len(frames) != 2:
        raise AudioError("invalid_analysis", "Supply excerpt_frames as an absolute A start and stop")
    first, stop = (integer_setting(i, "excerpt_frames", 0) for i in frames)
    if not a.start_frame <= first < stop <= a.stop_frame:
        raise AudioError("invalid_analysis", "excerpt_frames must be a nonempty interval within A")
    if rate is None:
        rate = min(24000, a.metadata.rate_hz, b.metadata.rate_hz)
    passbands = {}
    for side, selection in (("a", a), ("b", b)):
        with on_side(side.upper()):
            _, _, _, passbands[side] = _conversion(selection.metadata.rate_hz, rate, 1, 0, 0)
    common = min(passbands.values())
    return {
        "requested_a_frames": [first, stop], "rate_hz": rate, "speed": 1,
        "gain": requested_gain(gain), "cue_hz": _check_cue(cue, common),
        "passband_max_hz": passbands, "common_passband_max_hz": common,
    }


def _passage(a, b, export):
    interval = paired_interval(export["support"], export["timing"])
    first, stop = export["settings"]["requested_a_frames"]
    start = Fraction(first - a.start_frame, a.metadata.rate_hz)
    end = Fraction(stop - a.start_frame, a.metadata.rate_hz)
    contained = NativeInterval(
        max(start, interval.start), min(end, interval.stop), interval.delay, interval.timing,
    )
    bounds = contained.shared_frames(a, b)
    passage = export["passage"] = {"paired_interval": interval.summary()}
    for side, view, offset in (("a", a, 0), ("b", b, interval.delay)):
        requested = [view.start_frame + (t + offset) * view.metadata.rate_hz for t in (start, end)]
        member = passage[side] = {"requested_frames_ratio": [p.as_integer_ratio() for p in requested]}
        if bounds:
            lo, hi = bounds[side]
            member.update(
                actual_frames=[lo, hi],
                unavailable_prefix_frames_ratio=(lo - requested[0]).as_integer_ratio(),
                unavailable_suffix_frames_ratio=(requested[1] - hi).as_integer_ratio(),
            )
    if not bounds:
        reason = "no_overlap" if contained.start >= contained.stop else "no_shared_frame_interval"
        export.update(status="unavailable", reason=reason)
        return None

    passage.update(clipped_to_overlap=(contained.start, contained.stop) != (start, end),
                   rounded_inward=bounds["rounded_inward"])
    return [
        view._source.select(*bounds[side], [channel])
        for side, view, channel in zip(("a", "b"), (a, b), export["view_pair"])
    ]


def _verify(solos, renders, settings):
    rate = settings["rate_hz"]
    duration = Fraction(solos[0].frame_count, solos[0].metadata.rate_hz)
    expected = math.ceil(duration * rate)
    headroom = {}
    gains = set()
    for side, solo, render in zip(("A", "B"), solos, renders, strict=True):
        output = render["output"]
        mapping = render["mapping"]
        stages = {op["op"]: op for op in render["operations"]}
        gain = stages["gain"]
        gains.add((gain["applied_linear"], gain["protective_factor"]))
        headroom[side.lower()] = 1 - gain["encoded_peak_fs"]
        if (
            Fraction(solo.frame_count, solo.metadata.rate_hz) != duration
            or output["frame_count"] != expected or output["rate_hz"] != rate
            or output["channels"] != 1
            or stages["mix"]["outputs"][0][0]["source_channel"] != solo.channels[0]
            or stages["mix"]["outputs"][0][0]["weight"] != 1
            or gain["requested_linear"] != settings["gain"] or len(gains) != 1
            or mapping["source_start_frame"] != solo.start_frame
            or mapping["source_stop_frame"] != solo.stop_frame
            or mapping["content_start_output_frame"] != 0
            or mapping["content_stop_output_frame"] != expected
            or Fraction(*mapping["source_frames_per_output_frame"]) != Fraction(solo.metadata.rate_hz, rate)
        ):
            raise AudioError("invalid_render", f"{side}: listening copy disagrees with matched passage")
        with on_side(side):
            solo._source._check_open()
    return duration, headroom


def matched_passage(a, b, result, *, excerpt_frames, basis="original", view_pair=None,
                    rate_hz=None, gain=1, cue_hz=None):
    """Resolve both solos once, before any listening window subdivision."""
    if isinstance(basis, str) and basis in ("corrected", "gain_matched"):
        raise AudioError("invalid_analysis", f"{basis} is a numerical basis only")
    export = checked_view(a, b, result, basis, view_pair, method="render_comparison")
    export["settings"] = _settings(a, b, excerpt_frames, rate_hz, gain, cue_hz)
    if export.get("status") == "unavailable":
        return export, None
    return export, _passage(a, b, export)


def _windows(solos, rate, limit):
    # Split on simultaneous native boundaries so every subpassage retains
    # the same offset, even when one output frame spans fractional samples.
    if type(limit) is not int or limit < 1:
        raise AudioError("invalid_budget", "Supply a positive integer transport limit")
    clock = math.gcd(*(s.metadata.rate_hz for s in solos))
    count = solos[0].frame_count * clock // solos[0].metadata.rate_hz
    # Each complete base64 quartet carries three bytes of a mono PCM16 WAV.
    frames = min(MAX_SECONDS * rate, (min(limit, MAX_WAV_BASE64) // 4 * 3 - 44) // 2)
    length = frames * clock // rate
    if length >= count:
        yield from solos
        return
    if length < 2:
        raise AudioError("invalid_budget", "Cannot fit overlapping shared boundaries at this rate")
    overlap = max(1, min(length // 4, clock // 2))
    for window in split(uuid4().hex, 0, count, window_frames=length, overlap_frames=overlap):
        for solo in solos:
            step = solo.metadata.rate_hz // clock
            yield solo._source.select(
                solo.start_frame + window.start_frame * step,
                solo.start_frame + window.stop_frame * step, solo.channels,
            )


@contextmanager
def matched_copies(directory, solos, settings, limit):
    """Stage alternating A/B windows at one gain. Keep only a saved batch."""
    windows = list(_windows(solos, settings["rate_hz"], limit))
    items = [uuid4().hex for _ in windows]
    paths = _destinations(directory / f"{item}.wav" for item in items)
    with ExitStack() as stack:
        renders, files = _stage_group(
            stack, windows, paths, requested=settings["gain"], rate_hz=settings["rate_hz"],
            cue_hz=settings["cue_hz"],
        )
        for i in range(0, len(windows), 2):
            _verify(windows[i:i + 2], renders[i:i + 2], settings)
        for render in renders:
            if not Size.from_output(render["output"]).fits_recording(limit):
                raise AudioError("invalid_budget", "Choose a shorter matched passage")
        with publishing(files):
            yield items, renders


@memory_guard("matched excerpts")
def render_comparison(
    a, b, result, *, outputs, excerpt_frames, basis="original", view_pair=None,
    rate_hz=None, gain=1, cue_hz=None,
):
    """Prepare two mono PCM16 copies on the chosen timing basis, at one safe gain.

    Enter paired_output(path_a, path_b) before both open_audio contexts.
    excerpt_frames is an absolute half-open interval within selection A.
    """
    if not isinstance(outputs, PairedOutput):
        raise AudioError("invalid_render", "Supply an open paired_output for both WAVs")
    outputs.require_empty()
    export, solos = matched_passage(
        a, b, result, excerpt_frames=excerpt_frames, basis=basis, view_pair=view_pair,
        rate_hz=rate_hz, gain=gain, cue_hz=cue_hz,
    )
    if solos is None:
        return Investigation(strict_json(export))

    settings = export["settings"]
    renders = outputs.stage(solos, settings)
    duration, headroom = _verify(solos, renders, settings)
    export.update(
        status="completed", renders=dict(zip(("a", "b"), renders, strict=True)),
        source_duration_seconds_ratio=duration.as_integer_ratio(), encoded_headroom_fs=headroom,
        limitations=[
            "Only timing transfers to the originals. No analysis filter or gain fit is rendered.",
            "Passbands can roll off differently. Filter edges can include zero extension. "
            "Output length rounds up, with source coverage limited to the actual crops.",
            "Timing assumes stable nominal clocks. Preparation supplies no listening evidence.",
        ],
    )
    return outputs.finish(export)
