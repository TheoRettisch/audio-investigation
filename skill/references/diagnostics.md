# Investigate a passage

For file work alone choose [levels and counts](signal-analysis.md),
[event candidates](artifacts.md) or [spectra and views](spectra.md).
For listening use the shell array and steps in [presentation](presentation.md).
Keep the initial answer before inspecting markers or measurements when
possible. Record prior clues even if they came from the user. If the user
asks only for a particular view, go directly to it.

## Limit the selection

```bash
"${listen[@]}" prepare '{"path":"clip.wav","channels":[1],"seconds":["1.00001","1.59999"]}'
```

Indices start at zero. Confirm ambiguous numbering and speaker assignments.
Use decimal strings to preserve the requested times. The helper rounds the
start down and exclusive stop up on the source frame grid, then validates
the whole interval. At 48 kHz report channel 1, frames [48000, 76800), or
1.000–1.600 s. Alternatively specify `start_frame` and/or `stop_frame`.
MP3 starts on the decoder's emitted grid with uncertain encoder delay and
padding. Raw timing depends on the supplied clock.

## Prompted passes

Use the original path and the earlier run handle. Each preparation adds
new items, retaining earlier answers. Choose a meaningful condition.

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

request = dict(path="clip.wav", handle="RUN", candidate_binding=candidate_binding(summary, hit),
               before_frames=14400, after_frames=11999, speed=0.25,
               rate_hz=24000, leading_frames=2400)
```

Omit `handle` for a new run. Preparation marks the solo prompted. Omit
manual bounds, channels and mix. On a mismatch, check the recording,
clock and scan before trying again. A rank or displayed time cannot
recover the association. Source margins stop at the analyzed bounds.
For an impulse at [60000, 60001) inside [48000, 76800), this returns
[48000, 72000) with 2400 missing leading source frames.

Keep the returned `candidate` with the private scan. Check `event_frames`,
both margins and each item's `excerpts[ITEM].intersection_frames` and
`mapping`. A null intersection indicates context only. Use `Run.verify`
for the saved transforms. An overlap can contain the event twice. Count
its source coverage once per matching view and budget both copies.
Use only the [listener handoff](recovery.md#handoff-and-cleanup) for concealed work.

## Translate a measured high band

Keep the original and a normal-speed, unshifted reference at source rate.
Use [source spectra](spectra.md) to measure the original solo first in
a targeted pass. For example, check
the steady interior of a 48 kHz recording's burst at [2400, 12000).

```bash
~/.venvs/audio-investigation/bin/audio-investigation spectrum clip.wav \
  --channels 1 --start-frame 4800 --stop-frame 9600 --window-frames 4800 --band-hz 12000 18000
```

Check shorter windows around the burst for its extent and competing
lines. Preserve the measured frequency, level, channel and source bounds.

For a required 17 kHz cue, always supply `cue_hz`. A normal, unshifted
24 kHz copy fails the passband check (10.8 kHz). Keep the measurement
and offer a transformed pass if useful. With presentation available,
try this on the authorized passage with context on both sides.

```bash
"${listen[@]}" prepare '{"handle":"RUN","path":"clip.wav","channels":[1],"start_frame":0,"stop_frame":14400,"condition":"prompted translated solo","band_hz":[16500,17500],"shift_hz":-15000,"cue_hz":17000,"speed":0.5,"rate_hz":16000}'
```

Filtering isolates 16.5–17.5 kHz before the shift to 1.5–2.5 kHz.
Allow 240 Hz transitions inside the source Nyquist limit and between
zero and the 14.4 kHz pre-speed passband limit after shifting. Output
Hz equals speed × (source Hz + shift Hz), so 17 kHz becomes 1 kHz.
Reject an unsupported band or rate. Never rely on aliasing to move a cue.

Check the encoded interior against a matched control at common gain
using `render_group`. A 13 kHz tone could also land at 1 kHz through
an unwanted mixer image. For matched 0.5 FS peak bursts at unity gain,
project whole cycles at 1 kHz. Expect 0.5 FS within 1% on the probe
and below 0.0005 FS on the control. Inspect other peaks for unintended
images or folding. With no padding, source [2400, 12000) here maps to
output [1600, 8000). Allow the reported `filter_radius_source_frames`
and one output frame when checking the envelope. Check `filter_edge`
for zero extension. Disclose an edge-only cue, failed or missing control,
or unavailable presentation. Attribute any impression only to the
delivered view and leave direct audibility open.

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
