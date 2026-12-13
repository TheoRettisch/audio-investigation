# Investigate a passage

## Save a copy

For a requested WAV use `render` directly, even without audio delivery.
Choose a new path in an existing directory. Use the same [source selection
and raw options](signal-analysis.md#select-the-evidence) as `inspect`.
For example, save a half-speed solo from 1 to 1.6 s of a 48 kHz source.

```bash
~/.venvs/audio-investigation/bin/audio-investigation render clip.wav \
  --channels 1 --start-frame 48000 --stop-frame 76800 \
  --speed 0.5 --rate-hz 24000 --output slow.wav
```

Select one index for a solo. By default `render` averages the selected
channels at the source rate and normal speed. Use `--mix keep` to retain
separate channels in order. Check `input.selection`, mix, speed, rate,
applied gain and any other `operations` against the request. Verify the
WAV at `output.path` and use `mapping` for source times. Here 28,800
mono PCM16 frames last 1.2 s and the pitch halves.

Return the path, actual source scope and changes. For [matched copies](comparison.md#export-a-view-or-matched-copies)
use `compare`. Exports alone need no `prepare`, run, ledger or presentation
and support no listening claim. Keep requested files separate from temporary
run data.

## Prompted passes

For listening check [presentation](presentation.md) first. Use its shell
array only when audio can reach the model. Preserve any initial answer
before inspecting markers or measurements where feasible. Disclose prior
clues. For a requested transformation alone go directly to that condition.

Use the [original selection](presentation.md#limit-the-selection) and
the earlier run handle after reconciliation. Each preparation adds new
items, retaining earlier answers. Omit `handle` for a new request.
[Check the source](signal-analysis.md#check-the-result-before-combining-it)
and verify the saved mix, gain, rate, speed and mapping before dispatch.
Choose a change that can answer the remaining question. Use the same
processing and common gain on a matched control. Stop if a new pass
would only repeat the evidence.

For a suspected late event, try placing its center **0.75 s into a
prompted copy** with real context afterward. This is provisional. At
48 kHz and normal speed without padding, start 36000 frames before the
center. At quarter speed use 9000 frames instead. Subtract any leading
padding time from the target before converting to source frames. Stay
inside the authorized interval, preserve the event and report any missing
margin. Check the actual position in each rendered split. Synthetic
padding cannot replace missing source context.

```bash
"${listen[@]}" prepare '{"handle":"RUN","path":"clip.wav","channels":[1],"seconds":["1.00001","1.59999"],"condition":"prompted slow solo","speed":0.25,"leading_frames":2400}'
```

- Check cancellation with separate solos and two ordered indices A,B.
  `"mix":"mid"` averages them and `"mix":"side"` gives (A−B)/2.
  Stereo delivery alone cannot establish independent channel perception.
- Quarter speed quadruples duration and divides pitch by four. A rate
  change alone preserves in-band pitch. Check bandwidth before lowering
  `rate_hz`. Use `cue_hz` for a required original frequency.
- Check applied linear gain with `coverage`. Processing may require
  attenuation for PCM16 headroom. Split items share gain. Use grouped
  preparation for level comparisons and preserve unmodified originals.

## Follow a detected event

For a sighted follow-up, [check the candidate on the source](artifacts.md).
Pair the chosen shortlist or detail record
`hit` with its parent event `summary`. Use the same recording and include
the original `raw` description for headerless samples. With the installed
Python, pass this private request to the `prepare` action as JSON.

```python
from audio_investigation import candidate_binding

request = dict(path=summary["input"]["source"]["path"], handle="RUN",
               candidate_binding=candidate_binding(summary, hit),
               before_frames=14400, after_frames=11999, speed=0.25,
               rate_hz=24000, leading_frames=2400)
```

Omit `handle` for a new run. Preparation marks the solo prompted. Omit
manual bounds, channels and mix. Use the original path and interpretation.
The helper checks the binding without rerunning the detector. On changed
bytes, clock or scan, stop reuse. Preserve the earlier finding and resolve
the mismatch before proceeding. Never substitute a nearby time or rank.
Source margins stop at the analyzed bounds.
For the [impulse](artifacts.md#where-is-the-click) at [60000, 60001)
inside [48000, 76800), this returns
[48000, 72000) with 2400 missing leading source frames.

Keep the original scan detail private. In the returned `candidate`, match
`scan_id`, `key`, `source_index` and `event_frames` to the hit. Check actual
and missing margins, the returned solo selection and each item's
`excerpts[ITEM].intersection_frames` and `mapping`. A null intersection
indicates context only. If the response was lost,
[private sighted review](recovery.md#private-sighted-review) recovers
each saved render's `candidate`, including `intersection_frames`, alongside
its `mapping`. Check for unsaved windows. [Map the event back](#map-a-rough-location)
with the verified render. An overlap can contain the event twice. Count
its source coverage once per matching view and budget both copies.
Use only the [listener handoff](recovery.md#handoff-and-cleanup) for concealed work.

## Translate a measured high band

Keep the original as the normal-speed, unshifted reference. For a targeted
investigation use [short windows](spectra.md#is-there-a-high-whine) on the
requested channel to locate the band. If asked, show the original
[spectrogram](spectra.md#choose-a-view) first. Check a steady interior
for competing lines and record the frequency, level, source and support.
Here a burst spans [2400, 12000) at 48 kHz on channel 1. Include
channel 0 only if it supplies a matched control.

```bash
~/.venvs/audio-investigation/bin/audio-investigation spectrum clip.wav \
  --channels 1,0 --start-frame 4800 --stop-frame 9600 --window-frames 4800 --band-hz 12000 18000
```

Use the **original** measured frequency as `cue_hz` in `prepare`. A
required 17 kHz line rules out a normal, unshifted 24 kHz copy (10.8 kHz
passband). Stop that plan before any attempt. Keep the measurement and
leave direct listening open. For a requested translation with presentation
available, include real context on both sides of the burst.

```bash
"${listen[@]}" prepare '{"handle":"RUN","path":"clip.wav","channels":[1],"start_frame":0,"stop_frame":14400,"condition":"prompted translated solo","band_hz":[16500,17500],"shift_hz":-15000,"cue_hz":17000,"speed":0.5,"rate_hz":16000}'
```

Filtering isolates 16.5–17.5 kHz before the shift to 1.5–2.5 kHz.
The helper plans for the shifted 2 kHz cue and passes the original
17 kHz to the renderer for the source band check.
Allow 240 Hz transitions inside the source Nyquist limit and between
zero and the 14.4 kHz pre-speed passband limit after shifting. Output
Hz equals speed × (source Hz + shift Hz), so 17 kHz becomes 1 kHz.
Reject an unsupported band or rate. Never rely on aliasing to move a cue.

Before interpreting a cue, use `Run.verify` to check the saved source,
solo, `translate` then `resample` operations, applied gain and encoded WAV.
With no padding the 9600 output frames include the burst at [1600, 8000).
Check that `map_interval(copy, 1600, 8000)` returns [2400, 12000).
Allow the reported `filter_radius_source_frames` and one output frame
when checking the envelope. Inspect `filter_edge` for zero extension.

An unwanted mixer image could also bring 13 kHz to 1 kHz. For a matched
13 kHz control, check both solos together at common gain. Measure 1 kHz
over 200 complete cycles in the encoded interior [3200, 6400).

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import soundfile as sf
from audio_investigation import open_audio, render_group

with TemporaryDirectory() as work, open_audio("clip.wav") as source:
    probe, control = render_group([
        (source.select(0, 14400, [1]), Path(work) / "probe.wav"),
        (source.select(0, 14400, [0]), Path(work) / "control.wav"),
    ], band_hz=[16500, 17500], shift_hz=-15000, cue_hz=17000,
       speed=0.5, rate_hz=16000)
    for result in (probe, control):
        x, rate = sf.read(result["output"]["path"], start=3200, stop=6400)
        print(rate, 2 * abs(np.fft.rfft(x)[200]) / len(x))  # 16 kHz, peak FS
```

Match the probe's output SHA-256 to the prepared WAV before using this
check. For matched 0.5 FS peak bursts at unity gain, expect 0.5 FS
within 1% on the probe and below 0.0005 FS on the control. Inspect
other peaks for unintended images or folding. Disclose an edge-only cue,
failed or missing control, or unavailable presentation. Attribute a new
impression only to the delivered and judged view. Leave direct audibility open.

## Map a rough location

Use the installed Python after a sighted response. With the slow example,
0.1 s of leading padding precedes the passage. At 24 kHz, output frame
26400 (1.1 s) maps to source frame 60000 (1.25 s).

```python
from audio_investigation import map_position, map_interval
from audio_investigation.recovery import Run

with Run.open("RUN") as run:
    copy = run.verify("ITEM")
    print(map_position(copy, 26400))
    print(map_interval(copy, 0, 2400))  # padding only, no source
```

Filter delay is compensated. Check edge flags and rounding. Label a split
heard only in the slowed solo as a prompted impression, preserve the
earlier description and use the mapped time as a search region. For exact
claims independently locate events on the original samples or leave them
unresolved. Before recording numerical coverage, [match the original
view and interval](signal-analysis.md#keep-listening-evidence-separate).
Describe what was heard under each condition, measured on the source,
inferred and left open. File validation and a listening copy's protective
peak check do not establish a source fault.
