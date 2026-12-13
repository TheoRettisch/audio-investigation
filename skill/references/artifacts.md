# Locate events on the original

Treat a reported time as a search hint. Confirm the [source clock, frame
bounds and channel numbering](signal-analysis.md#select-the-evidence).
Scan the requested channels separately. Opposite impulses can disappear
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

1. Check `support` for eligible anchors, full context and unused tails.
   Check `findings.total`, `by_channel`, `by_category` and `omitted`.
   Ranking favors certain classes, including active-flanked gaps, then
   strength within class. Intentional mutes can fill the default ten places.
   Rank gives review order only.
2. If the hint is missing, raise `--limit` on the same scan or check
   requested `--details NEW.json` locally. Its `records` include all hits
   in detection order. Filter by `source_index` and interval overlap.
   Changing the crop can change the baseline and cell grid. Keep each
   result with its own summary.
3. Check the original samples around the hint even if nothing qualified.
   Compare nearby attacks and a comparable passage chosen independently
   of the rankings. Check unflagged material too. Use the installed
   `~/.venvs/audio-investigation/bin/python -IB` for small crops.

```python
from audio_investigation import open_audio

with open_audio("events.wav") as source:
    view = source.select(59999, 60002, channels=[2, 0])
    samples = view.samples
print(view.channels, samples[:, 0])  # original channel 2
```

For example, a stronger jump at 61920 can hide an impulse at 60000.
If channel 2 reads 0.125, 0.375, 0.125 FS, report the +0.25 FS jump
and return, with the excursion at [60000, 60001), starting at 1.250 s.
That identifies a candidate. If competing attacks fit the hint, leave
the perceived click's onset unresolved.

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
on other requested channels. Count consecutive zeros. An aggregate count
cannot locate them. A `gap` has active flanks. A `zero_run` may follow a fade
or continue beyond the crop. Check `--min-gap-frames` for shorter mutes.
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

If useful, offer a [contextual or slowed solo](diagnostics.md#follow-a-detected-event)
using the chosen record and parent summary. Label it prompted. Report
missing margins and check mapped positions against the original.
If audio never arrives, identify the unheard view and interval and follow
[recovery](recovery.md). Missing delivery supplies no evidence of a signal
gap. Keep earlier judgments and [numerical coverage](signal-analysis.md#keep-listening-evidence-separate)
separate, even when the scan covered the whole recording.
