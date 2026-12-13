# Locate events on the original

Treat a reported time as a search hint. Confirm the [source clock, frame
bounds and channel numbering](signal-analysis.md#select-the-evidence).
Keep the requested channels together in one scan. The detector checks
each separately and ranks across them. Opposite impulses can disappear
in a mix. Include context on both sides within the authorized interval.
For a combined request save the [initial impression](presentation.md)
first where feasible. Keep all locations and plots out of concealed work.

## Where is the click?

Suppose the hint is near 1.25 s in a 48 kHz file. This example deliberately
limits the summary to one candidate across both channels.

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
"$tool" events events.wav --channels 2,0 --start-frame 48000 --stop-frame 76800 --limit 1
```

1. [Check the input](signal-analysis.md#check-the-result-before-combining-it)
   and `support` for the relevant detector's eligible anchors, context
   and unused tails. Compare `findings.total` with `by_channel`,
   `by_category` and `omitted`. The default ten places span all channels.
   Revision 1 prioritizes classes before strength within class. Intentional
   gaps can occupy all ten. Rank sets review order only.
2. If omissions matter, include `--details NEW.json` in private temporary
   space or raise `--limit`. Preserve the original crop, channel
   order and detector settings. A new crop can change the baseline and grid.
   Verify `findings.scan_id` across runs. The detail file contains
   `summary` and all `records` in detection order. Check that the record
   count equals `total` and exceeds the shortlist length by `omitted`.
   Filter by `source_index` and overlap with the hint region. Keep the
   chosen `hit` with its own `summary`. Use `scan_id` and event `key` together.
3. Distinguish a detected but omitted event, a searched region with no
   qualifying hit and an unsupported region. Check the original samples
   in all three cases. Use `~/.venvs/audio-investigation/bin/python -IB`
   for small crops.

```python
from audio_investigation import open_audio

with open_audio("events.wav") as source:
    view = source.select(59999, 60002, channels=[2, 0])
    words, samples = view.native, view.samples
    original = view.summary()
print(original["selection"], samples[:, 0])  # original channel 2, linear FS
if words is not None:
    print(words[:, 0])  # stored precision
```

Verify the reopened source against the scan. Use a matched, unaffected
control when available. Check correspondence first, then compare the same
source region and both flanks on the relevant channels. Report the jump
between adjacent samples separately from the difference against the control.
For MP3 only decoded values are available. For a requested
[waveform](spectra.md#choose-a-view) plot a tight interval around the
edge, preserving the original scan for ranking.

For example, a stronger jump at 61920 can hide an impulse at 60000.
If channel 2 reads 0.125, 0.375, 0.125 FS, report the +0.25 FS jump
and return, with the excursion at [60000, 60001), starting at 1.250 s.
That precision comes from the samples. If similar attacks also occur
in independently chosen, unflagged material, give the plausible regions
and consider intentional attacks. Ask for a narrower cue if it could
distinguish them. Otherwise stop with perception and cause unresolved.

## Choose the evidence

Read `settings` and each hit's `evidence`, `support_frames` and `edge_flags`.
Separate the observed `anchor_frame` from estimated extent and the wider
measurement interval. Revision 1 uses roughly 1 ms cells.

- **Impulse or step.** A prompt return suggests an excursion. A sustained
  step marks its first changed frame. Compare signed jumps with
  `threshold_fs`. The default `--transient-db 18` uses guarded local
  differences over up to 20 ms per side with a positive floor even on
  silence. Dense activity can mask a click. Try a lower margin on the
  same selection and controls, disclosing extra false alarms.
- **Burst or ringing.** Check a short energy rise against both flanks.
  For ringing look for a consistent decaying line across windows and
  compare the pre-attack [spectrum](spectra.md). Give the measured decay,
  frequency resolution and tail support. An attack or natural resonance
  can explain either finding.
- **Repeated sequence.** Use `--repeat-frames 64 128 256` or lengths
  relevant to the suspected block. Check both adjacent intervals and
  the comparison basis. MP3 gives decoded equality only. Periodicity or
  clipping can explain matches. Other lengths and near matches remain open.

## Was that a dropout?

```bash
~/.venvs/audio-investigation/bin/audio-investigation events mute.wav --channels 0,1
```

Check each flank's activity and RMS, observed edges and the same interval
on other requested channels and any corresponding control. Verify the
consecutive zeros and their neighbors directly. Report any missing flank.
An aggregate count cannot locate a run. A `gap` has active flanks.
A `zero_run` may follow a fade or continue beyond the crop. Check
`--min-gap-frames` for shorter mutes.
For nonzero `attenuation` give the contrast against the quieter flank,
estimated edges and cell uncertainty. The default `--drop-db 20` screen
needs 2–20 low cells and 20 complete cells on each side.

For example, “Channel 0 contains 480 consecutive zeros at [4800, 5280),
100–110 ms at 48 kHz. Both flanks measure 0.25 FS median cell RMS.
Channel 1 stays active. An intentional mute fits this 10 ms gap.
The recording alone cannot establish missing samples or a playback fault.”

Only use `--counter-channel I` for a selected signed PCM channel declared
to increment by one without wrap or reset. This replaces its audio checks.
A jump from 100 to 104 suggests missing values 101–103 under that assumption.
A reset contradicts it. Never move recorded frames or infer loss on another
channel from the counter alone.

## Follow up by ear

Stop once the file question is answered. For a requested listening check
or a remaining perceptual question, prepare a
[contextual or slowed solo](diagnostics.md#follow-a-detected-event)
using the chosen record and parent summary. Label it prompted. Report
missing margins and check mapped positions against the original.
If audio never arrives, identify the unheard view and interval and follow
[recovery](recovery.md). Missing delivery supplies no evidence of a signal
gap. Keep earlier judgments and [numerical coverage](signal-analysis.md#keep-listening-evidence-separate)
separate, even when the scan covered the whole recording.
