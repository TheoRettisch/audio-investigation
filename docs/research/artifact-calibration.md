# Calibrate artifact analysis

Use this offline study to decide whether to change a screening setting.
Start with the versioned defaults and one change at a time. Keep the
small deterministic checks in the toolkit. Run the wider comparisons
on demand, outside routine CI. Calibration requires no listening attempts.

## Generate a development set

From the checkout with the [editable toolkit](../../toolkit/README.md#install-in-wsl),
run the following command. Use `--seed` with a different nonnegative
integer for a repeat.

```bash
~/.venvs/audio-investigation/bin/python -IB evaluation/calibration.py --seed 20261213
```

The [generator](../../evaluation/calibration.py) prints a new private
temporary directory. Keep its `manifest.json` with the three WAVs until
review, then remove the temporary set. The manifest contains versions,
hashes, injected marks and a spectral comparison. It deliberately
contains no detections in the answer key.

- Once the event scanner is installed, scan `clean.wav` and `marked.wav`
  with identical settings. Each has
  four seconds at 48 kHz. Channels 0 and 1 have 17 marks each in the
  second copy on quieter and louder noise. Channels 2–4 contain unchanged
  periodic material, intentional attacks with a fade, and silence.
  Repeat marks identify the second block and the previous block's start.
  The 72-frame attenuation challenges the minimum-duration rule.
  Use the full selection for ranking and a separate crop for boundary
  checks. Four seconds can reveal failures but gives little exposure for
  estimating rare false alarms.
- `spectrum.wav` contains a 1 kHz reference, 1 kHz and 1030 Hz together
  over noise, a 20 ms 1 kHz burst and the noise alone. Check the reference
  against 0.5 FS peak and 0.125 FS² integrated power in each row of
  `spectrum.windows`. Compare the reported lines, background density and
  aggregate burst level across rows. For closer inspection use the
  individual slices from [spectral analysis](../../toolkit/README.md#measure-spectra-over-time).

## Freeze the comparison

1. Before scanning, split by **original recording or capture session**.
   Keep channels, crops, encodes, injections and controls from the same
   source together. Use development material to choose a setting. Reserve
   unseen recordings for one final comparison against the baseline.
   If they influence another adjustment, select a new holdout.
2. Start with generated silence, steady tones, seeded noise, sharp
   intentional attacks, fades, mutes and periodic passages. Later, with
   permission, evaluate speech, acoustic instruments, percussion, dense
   mixes and microphone and digital captures at their source. Keep
   recordings, keys, manifests, detail and results outside the checkout.
3. Save the seed, source digest, decoder, rate, selection, original channel,
   method revision, environment and effective options. For each event
   save the intended family, absolute half-open frame interval, anchor,
   sign, strength, local level and matching tolerance independently of
   detector output. Reserve random unmarked passages for inspection too.
4. Compare each untouched passage with a copy containing the marks. Keep
   the frame grid, gain and all unrelated samples identical. Verify the
   change after encoding, including any quantization. Vary the background,
   position, strength and duration across marks. Include weak or masked
   cases and marks near selection edges and read boundaries. Repeat a
   development run with a fresh seed after tuning.

## Compare settings

These are proposed trials. Use the same material and marks for every
setting. Retain all candidates in local detail so a ranking comparison
can use identical detections.

| Decision | Comparison | Discriminating evidence |
| --- | --- | --- |
| Transient sensitivity | 12, 15, **18**, 21, 24 dB above the local reference | Impulses on quiet and dense backgrounds versus intentional attacks. Include both polarities. |
| Nonzero attenuation | 12, **20**, 30 dB below the quieter active flank | Vary depth around each criterion and duration around the two-cell minimum. Keep exact mutes and fades separate. |
| Adjacent repeats | **64, 128, 256** frames, then add 32 or 512 separately | Inject off-grid nonperiodic copies of each length. Check one-bit mismatches, constant and periodic controls, extra review burden and scan cost. |
| Shortlist | **Current class order**, strength within family, or one per family before filling remaining places in current order | Use mixed passages with more than ten candidates, including strong late events. Compare the same ten-place budget. |
| Spectrum | 25, 50, **100**, 200 ms periodic Hann, half-window hop and no padding | On-bin amplitude and integrated power, off-bin leakage, separation of close lines, background support and dilution of a brief burst. Retain short attack windows for decay checks. |

For the strength comparison, order by the existing strength measure within
each family. Compare **within-family percentiles** across families using
the frozen development distributions. Retain the existing ambiguity and
edge demotions and deterministic tie order for all policies. Flag a
family with no calibration data. Comparing raw dB and frame counts as
one score would give the units an arbitrary influence.

## Score the search and shortlist separately

- Match only within a recording, original channel and family. Use exact
  anchors for isolated impulses and steps, exact runs for zeros and both
  witnesses for repeats. Allow 2 ms per attenuation edge, 5 ms at ringing
  onset plus one reported resolution width in frequency, and overlap for
  short bursts. Declare any additional tolerances before the run.
- Match one to one, maximizing matches then minimizing total absolute
  timing error. Count extra hits on a matched mark as duplicates. Report
  other unmatched candidates separately. Flag matches also present in
  the untouched passage for review before crediting detection.
- Report detected / eligible marks by family, strength and background.
  Show marks outside support or unsearched lengths separately, and give
  detected / **all** marks too. That denominator makes a shorter search
  list's cost visible. Repeat matching on the top ten. A full-list hit
  lost from that list is a shortlist omission. Report signed bias and
  median and 90th percentile absolute error for matched anchors or edges.
- Divide false alarms on known negatives by the sum of eligible clean
  channel-minutes for that method. Show counts and exposure. With zero
  exposure the rate is unavailable. Report ambiguous intentional attacks,
  unlabeled real passages and candidate review time separately. An
  unmodified recording can already contain defects.
- Record elapsed time and peak memory on the same host and selection.
  Check independently sampled unflagged passages for blind spots. Give
  per-recording results so one dense or long recording cannot decide
  the outcome alone.

## Decide whether to change a default

Before opening the holdout, record the proposed change, review budget
and acceptable tradeoffs by family. Prefer increased held-out recall
at comparable false-alarm and review cost, or lower cost at comparable
recall. Check that the shortlist still surfaces rarer families. Expand
repeat lengths only for useful additional matches. Keep spectral scaling
and source mapping correct for every choice. If better time and frequency
resolution favor different windows, give task-specific guidance.

Retain the baseline when evidence is mixed or only synthetic. For an
adopted change record the old and new values, method revision, tested
conditions, exceptions and rationale. Add a focused regression check only
for a reproducible failure that existing checks miss. Keep unresolved
[generalization questions](../open-questions.md#artifact-analysis) visible.
