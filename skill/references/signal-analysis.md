# Measure the original recording

Use the installed toolkit from any directory. For format, rate or duration
alone use `inspect`. For levels, counts and loudness use `analyze` directly
on the supplied path. To locate a gap or transient use [events](artifacts.md).
For frequency questions or requested plots use [spectra and views](spectra.md).
Run only the relevant operation. Skip listening preparation and budget checks.

## Select the evidence

Use the [shared source coordinates](presentation.md#limit-the-selection)
for `inspect`, `analyze`, `events`, `spectrum`, `plot` and `render`. If
“track 2” might mean stored index 1 or 2, clarify before selecting it.
You can still give a WAV's rate and channel count. Keep unknown speaker
roles separate from numbering.

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
"$tool" analyze clip.wav --channels 2 --start-frame 48000 --stop-frame 76800
"$tool" analyze capture.pcm --raw-rate-hz 48000 --raw-channels 3 \
  --raw-format s16le --raw-layout interleaved --channels 2,0
```

For headerless PCM require all four raw options. Confirm rate, channel
count and interleaving. For format use signed `s16`, packed `s24`, `s32`
or floating-point `f32`, `f64` with a byte order suffix (`le` or `be`).
Ask for missing fields. Never guess from a filename, pad an incomplete
frame or reinterpret a failed container as raw.

For seconds use `~/.venvs/audio-investigation/bin/python -IB` to convert
on the open source and retrieve just the requested fields.

```python
from fractions import Fraction
from math import ceil, floor
from audio_investigation import analyze, open_audio

with open_audio("clip.wav") as source:
    rate = source.metadata.rate_hz
    start, stop = Fraction("1.00001"), Fraction("1.59999")
    if start >= stop:
        raise ValueError("Supply an increasing time range")
    view = source.select(floor(start * rate), ceil(stop * rate), channels=[2])
    summary = analyze(view).summary()

channel, = summary["channels"]
print(rate, summary["input"]["selection"], summary["input"]["limitations"])
print(channel["source_index"], channel["rms_dbfs"], channel.get("rms_dbfs_reason"))
print(summary["method"]["rms"], summary["method"]["level"])
```

## Check the result before combining it

Check the request against `source`, `selection`, `units` and `limitations`
from `inspect` or the operation's `input`. For a follow-up compare SHA-256,
wrapper, format, encoding, full raw description if used, decoder and
version, timeline, rate, frame count and roles with the earlier evidence.
Verify the actual absolute bounds and ordered channels for each view.
Column j maps to `selection.channels[j]`. Read measurements by `source_index`.

A matching path or digest alone is insufficient. The same raw bytes at
another rate describe a different clock. On a conflict, keep the earlier
result, explain what changed and stop the affected association until the
source and interpretation are confirmed. Keep independent findings separate.

- On a failed command use the error on stderr. For `decoder_unavailable`
  on standalone MP3, name the missing host tool (`ffprobe` or `ffmpeg` on
  PATH). Withhold MP3 findings and still give requested levels on a readable
  WAV. For decoded MP3 disclose uncertain pre-encoding time.
- On success explain an unavailable **requested** metric from its reason
  and give the supported results. Zero RMS is a measurement even when
  its dBFS value is null. Unknown programme roles can block LUFS while
  leaving individual levels available.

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

For example, “I couldn't distinguish a tone in the 24 kHz mono mix over
1–1.6 s. Original channel 2 measured −9.03 dBFS RMS relative to 1 FS
over 1.2–1.3 s. I haven't heard that solo.” Preserve a negative or
uncertain answer even if measurements suggest a cue. Explain relevant
bandwidth or cancellation limits. Leave the reason for a discrepancy
open unless a control distinguishes it.

Leave checkpoints unchanged by default. Never prepare a listening item
just to record a measurement. For an existing sighted run, `run.examined`
checks the item and containment but receives no analysis result. Before
using it, verify all three points.

1. Compare `run.verify(item)["input"]` with the successful measurement's
   [source and interpretation](#check-the-result-before-combining-it).
   Even identical RMS values can come from different files.
2. Check the saved `mix` operation's `outputs` against the measured
   channel contributions, including order and weights. Measuring every
   input separately still gives no level for their sum. Keep controls,
   other channels, comparison sides and transformed observations separate.
3. Use only actual support on the original clock within this item.
   Overall RMS includes the tail. A window statistic covers complete
   windows only. Distinguish candidate loudness blocks from gate survivors.
   Exclude unsupported regions. An unavailable metric, plot, protective
   peak check or whole-file validation alone earns no credit.

For the example at 48 kHz, only a verified channel 2 solo containing the
measured interval could receive `run.examined(solo_id, 57600, 62400)`.
If only the mix exists, report the solo result separately. Check
`run.coverage()` by source, view and condition. Read `numerical` directly.
`unexamined` means neither presented nor numerically examined, so it
can be empty even when nothing was measured. Report unheard and unanswered
scope independently.
