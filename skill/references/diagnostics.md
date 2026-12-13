# Investigate a passage

For measurements alone go directly to [signal analysis](signal-analysis.md).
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
- For a 48 kHz source try `"band_hz":[16500,17500],"shift_hz":-15000,"cue_hz":17000,"rate_hz":16000`.
  Filtering isolates the band before shifting. At normal speed 17 kHz
  becomes 2 kHz. In general use speed × (source Hz + shift Hz). Respect
  transition and anti-alias limits. Check a matched null and filter edges.
- Check applied linear gain with `coverage`. Processing may require
  attenuation for PCM16 headroom. Split items share gain. Use grouped
  preparation for level comparisons and preserve unmodified originals.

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
