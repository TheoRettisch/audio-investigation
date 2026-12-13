# Inspect frequencies and plot the original

For a frequency question use `spectrum` on the [original selection](signal-analysis.md#select-the-evidence).
For an image alone skip to [views](#choose-a-view). If listening is also
requested, preserve an [initial impression](presentation.md) before
examining clues where feasible. Identify any prior cueing. Keep plots
and measurements out of concealed listening.

## Is there a high whine?

Check each requested channel at source rate. For example, in a 48 kHz
recording with a suspected burst on channel 1, start with short windows.
Then measure a steady interior. Here channel 0 is a known control and
31 kHz is a proposed input frequency. Omit either without that context.

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
"$tool" spectrum clip.wav --channels 1 --start-frame 0 --stop-frame 14400 \
  --window-frames 480 --hop-frames 240 --band-hz 16000 18000
"$tool" spectrum clip.wav --channels 1,0 --start-frame 4800 --stop-frame 9600 \
  --window-frames 4800 --band-hz 12000 18000 --test-alias-hz 31000
```

| Periodic Hann at 48 kHz | Support per slice | Hop | Bin spacing | Equivalent noise bandwidth | Width between first nulls |
| --- | --- | --- | --- | --- | --- |
| 480 frames | 10 ms | 5 ms | 100 Hz | 150 Hz | 400 Hz |
| 4800 frames | 100 ms | 50 ms | 10 Hz | 15 Hz | 40 Hz |

Use shorter windows for changes, longer stationary passages to separate
close lines. A smaller hop samples time more often. Padding the second
FFT with `--fft-frames 19200` gives 2.5 Hz spacing but the same 40 Hz
lobe. Off-bin tones leak into neighbors and can bias peak levels.
Try another window length if leakage or resolution could change the
answer. Reserve `--window boxcar` for checks such as a known whole
number of cycles. It leaks more off-grid.

[Verify the source and channel](signal-analysis.md#check-the-result-before-combining-it)
across passes. Check `settings` and `support` for actual bounds, overlap
and slice count. Compare the same band and resolution on an independently
chosen control. Treat a channel as a control only with a reason to expect
comparable content there.
A shorter final hop gives the end more weight. Hann suppresses edges and
drops the first sample. Check endpoints on the original. A band without
bin centers or an explicit window longer than the selection gives
insufficient support. For time localization use a smaller crop or requested
`--details NEW.json` with per-slice absolute bounds and bin coordinates.
Keep arrays local and allow space for every slice.

## Interpret the evidence

- **Level and duration.** Read each channel's `lines`, contrast,
  `prominent_slices` and `omitted_lines`. A strongest bin alone need
  not be a distinct line. Compare exact-bin persistence with neighboring
  frequencies for drift. A single slice gives no persistence beyond it.
  `peak_fs` estimates coherent sine peak, aggregated by RMS across
  slices. A short burst can measure lower across the full selection.
  For example, 0.5 FS peak in the interior is −6.02 dBFS.
- **Background.** Compare like bands and settings in an independently
  chosen quiet passage. `density_fs2_hz` averages one-sided power density
  in linear units. The background is the band median after excluding DC
  and prominent lobes. It needs at least eight remaining native bin
  centers. Give the support or missing reason. Leakage and programme
  energy contribute, so a device noise floor remains unknown.
- **Interference.** If a fundamental is known, use e.g.
  `--fundamental-hz 500`. Check harmonic orders, offsets and ambiguous
  matches against the reported tolerance. A persistent unmatched 2130 Hz
  line warrants comparison across passages and channels. It could be
  intentional. Persistence alone cannot identify hum or distortion.
- **Aliasing.** At 48 kHz a hypothetical 31 kHz component folds to
  17 kHz. The second example tests that prediction within 20 Hz.
  A measured 17 kHz line also fits a genuine in-band tone. A matched
  13 kHz control alone gives `no_match`. Distinguish measured disagreement
  from an excluded band, ambiguity or insufficient support. If both
  origins still fit, a known input or a recording at another source rate
  could distinguish them. A second rendering of these samples cannot.

Stop when the measured line or requested view answers the question.

## When listening is requested

If presentation is unavailable, skip listening preparation, reservation
and attempts. Continue requested file work separately.
Give the measurements and identify the unheard view, for example “Channel
1 has a 17 kHz line over [4800, 9600). The requested mix over [0, 14400)
remains unheard because audio delivery was unavailable.” After a lost
dispatch use [recovery](recovery.md) and retain the charge.

For a prompted pass [translate the measured band](diagnostics.md#translate-a-measured-high-band).
Keep a normal-speed reference. The default 24 kHz copy cannot carry
17 kHz directly. Check transition room, encoded levels, an out-of-band
control, time mapping and filter edges. Only after confirmed receipt
and a saved answer attribute a new cue to that view. For example, if
only the translated solo revealed a beep, preserve the mix judgment
and report channel 1, 16.5–17.5 kHz, −15 kHz shift, half speed, 16 kHz
output and the control result. The 1 kHz copy does not establish direct
audibility. [Keep coverage separate](signal-analysis.md#keep-listening-evidence-separate).

## Choose a view

For a requested image run `plot` directly, without a separate scan,
listening run or ledger. Use the requested fresh PNG path or a temporary
directory outside the installation for a preview. Omit bounds and channels
for the full recording.

Choose **waveform** for polarity and edges. This example needs at least
three channels.

```bash
~/.venvs/audio-investigation/bin/audio-investigation plot events.wav --kind waveform --output edge.png \
  --channels 2,0 --start-frame 59996 --stop-frame 60005
```

Choose **spectrogram** for a changing line or decaying tail. This example
shows 16–18 kHz from 1 to 1.6 s on a 48 kHz source.

```bash
~/.venvs/audio-investigation/bin/audio-investigation plot clip.wav --kind spectrogram --output band.png \
  --channels 1 --start-frame 48000 --stop-frame 76800 \
  --window-frames 480 --hop-frames 240 --band-hz 16000 18000
```

Check [source selection](signal-analysis.md#check-the-result-before-combining-it),
`support.status`, actual reduction in `settings` and the file at `output`.
Show the requested image with source channels in panel order, absolute
time and relevant limits.
Keep the settings and source identity with the local result.

- Waveform columns retain both signed extrema in FS on a common scale.
  Zoom to at most 1000 frames for individual samples. A reduced column
  cannot locate an exact onset. Verify the [original samples](artifacts.md#where-is-the-click)
  before assigning a frame to an edge.
- Spectrograms use the [spectral grid](#is-there-a-high-whine). Each cell
  shows the maximum density across contributing slices and bins.
  Report grouping and shared
  dB limits relative to 1 FS²/Hz. Check the contributing windows before
  assigning times. This reduction biases background estimates upward.
  Zero power draws at the display floor. With insufficient support
  report the reason and expect no image.
