# Measure the original recording

Use the installed toolkit from any directory. For format, rate or duration
alone use `inspect`. For levels, counts and loudness use `analyze` directly
on the supplied path. To locate a gap or transient use [events](artifacts.md).
For frequency questions or requested plots use [spectra and views](spectra.md).
Run only the relevant operation. Skip listening preparation and budget checks.

## Select the evidence

The same selection options apply to `inspect`, `analyze`, `events`,
`spectrum` and `plot`. Confirm ambiguous channel numbering, roles and
time origins. Omitted options select the whole file in stored order.
Preserve the requested order of distinct zero-based source channels.
Use absolute frames [start, stop).

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
"$tool" analyze clip.wav --channels 2 --start-frame 48000 --stop-frame 76800
"$tool" analyze capture.pcm --raw-rate-hz 48000 --raw-channels 3 \
  --raw-format s16le --raw-layout interleaved --channels 2,0
```

Use the raw example only for confirmed headerless, interleaved three-channel
48 kHz signed 16-bit little-endian PCM. Supply all four raw options to
the chosen operation. Stored order alone gives no speaker assignments.

For seconds, use the same [covering interval](presentation.md#limit-the-selection).
Check that start precedes stop before rounding. Multiply exact decimal
fractions by the source rate, floor the start and ceil the exclusive stop.
Let the toolkit validate the bounds. Never trim or substitute a channel.
For example, use `~/.venvs/audio-investigation/bin/python -IB` to retrieve
just the requested fields, especially for wide recordings.

```python
from fractions import Fraction
from math import ceil, floor
from audio_investigation import analyze, open_audio

with open_audio("clip.wav") as source:
    rate = source.metadata.rate_hz
    start, stop = Fraction("1.00001"), Fraction("1.59999")
    view = source.select(floor(start * rate), ceil(stop * rate), channels=[2])
    summary = analyze(view).summary()

channel, = summary["channels"]
print(rate, summary["input"]["selection"], summary["input"]["limitations"])
print(channel["source_index"], channel["rms_dbfs"], channel.get("rms_dbfs_reason"))
print(summary["method"]["rms"], summary["method"]["level"])
```

Answer from the returned source, selection, channel indices and units.
Flag material limitations such as raw clock assumptions or MP3 decoded
frames with uncertain encoder delay and padding. Explain a null value
using its reason. A measured zero is valid. On failure give the actionable
error and leave the failed measurement open.

Return only relevant findings. Keep full JSON, windows and blocks local.
For requested statistics detail use `analyze` with `--details NEW_PATH`
or `result.write_details(path)` after source close. For events or spectra
request detail during the scan. Choose a new local file outside the
installation, preserve existing files and give the path after successful export.

## Choose the measurement

- **Level and headroom.** Give sample peak for the largest magnitude,
  RMS including DC for sustained level and signed mean in FS for offset.
  A short crop can bias the mean. Peak and RMS use
  `20 log10(amplitude / 1 FS)` in dBFS, with no sine correction. A unity-peak
  sine reads about −3.01 dBFS RMS. Sample headroom is 0 dBFS minus sample
  peak level. Intersample peaks remain unknown.
- **Clipping.** Report native signed PCM lower and upper endpoint counts
  separately per channel out of the selected frames. The upper endpoint
  is one code below +1 FS. For float or decoded MP3 distinguish magnitudes
  at unity from those above it. Hits and their absence cannot settle prior
  clipping, cause or audible distortion.
- **Silence or quiet.** Give exact per-channel zeros and simultaneous
  `joint_zero_frames` over the selected frame count. Only all zeros establish
  digital silence throughout that view. Counts cannot locate a gap. For
  quiet ask for a meaningful finite `--quiet-dbfs` threshold or label an
  example as conditional. Count complete windows at or below it, including
  zero windows. Report width, count and unused tail from `rms_windows`.
- **Dynamics.** Crest is sample peak minus overall RMS in dB. For variation
  over time give P10, P90 and their spread (P90 minus P10 in dB) over all
  complete consecutive nominal 100 ms RMS windows from the crop start.
  Include zeros regardless of quiet threshold. Nearest ranks need at least
  ten windows. A zero P10 leaves no finite spread. The tail still contributes
  to overall levels. Crop placement matters and rare excursions may be missed.
  Device dynamic range and EBU Loudness Range are separate questions.
- **Cancellation.** Select the intended pair A,B. Read the RMS difference
  (A minus B in dB) and mean-centred zero-lag Pearson correlation. Zero
  RMS prevents a level ratio and constant channels prevent correlation.
  Strong negative correlation at similar levels suggests checking a sum.
  It cannot establish wiring, delay or what a mix sounds like.

## Interpret integrated loudness

Identify the programme subset first. Use `loudness.integrated_lufs` for
that selection. Report the source indices, power weights, assumptions and
exclusions. The meter sums K-weighted powers without downmixing. It starts
at rest at the crop and gates complete overlapping 400 ms blocks. Give
the candidate bounds and unused tail from `loudness.blocks` and the number
of survivors from `loudness.final_count`. Energy above 20 kHz can affect
the estimate. Avoid compliance and audibility claims.

If LUFS is unavailable, still give requested levels and explain
`integrated_lufs_reason`. Distinguish a rate outside 8000–1048575 Hz,
missing assignments, all channels excluded, no complete block and no gate
survivors. A failed gate can accompany nonzero samples.

For `missing_assignment`, name `unresolved_indices` and ask which tracks
form the programme and where they play. Unknown mono/stereo sources assume
unit weights. Unknowns on larger sources need assignments even for a solo.
Back left/right without both sides need confirmation as surrounds or true
rears. Never guess from levels, filenames or track order.

If confirmed as front 0 and side surround 2, add
`--loudness-weights 0=1,2=1.41` to the raw example. Supply one weight per
selected source index. Use 1 for fronts or true rears, 1.41 for surrounds
and 0 only for LFE. Respect fixed roles. Leave microphone, reference and
unrelated driver feeds outside the programme selection.

## Keep listening evidence separate

For a combined request preserve the [initial impression](presentation.md)
before looking at measurements where feasible. Disclose prior clues and
label later passes as prompted. With missing delivery state the exact
unheard scope even for measured digital silence. Measurements never create
a receipt, charge or judgment, release an existing charge or fill a listening
gap. Keep them outside [concealed listening](pairs.md) and its handoff.

Leave checkpoints unchanged by default. For an existing sighted run only,
compare `run.verify(item)` with the successful analysis. Match source digest,
interpretation (including raw settings and timeline), ordered channel
contributions and actual absolute interval. Use
`run.examined(item, start, stop)` only for a verified matching view and a
measured interval contained in that item. Respect each metric's actual
coverage. Report unmatched work separately. Never credit a solo to a mix,
another channel or a protected pair. A plot or whole-file validation alone
earns no credit. Report scanned, judged, unheard and unexamined intervals
separately by source, channel and view.
