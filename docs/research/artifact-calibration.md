# Calibrate artifact analysis

Use this offline study to decide whether to change a screening setting.
Start with the versioned defaults and one change at a time. Keep detector
checks in the toolkit and scoring checks alongside the evaluator. Run the
wider comparisons on demand, outside routine CI. Calibration requires no
listening attempts.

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

- Scan `clean.wav` and `marked.wav` with identical settings. Each has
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

## Replay revision 1

Run from the repository root in WSL with the editable toolkit and the
baseline Git object available locally. This loop generates a fresh private
directory for each seed and prints the two report paths.

```bash
set -eu
python=~/.venvs/audio-investigation/bin/python
export OPENBLAS_NUM_THREADS=1
for seed in 20261213 20261214; do
    fixture=$("$python" -IB evaluation/calibration.py --seed "$seed")
    trial=$("$python" -IB evaluation/measure.py "$fixture")
    "$python" -B -m evaluation.score "$trial" > "$trial/scores.json"
    printf '%s\n' "$trial/scores.json"
done
```

The [runner](../../evaluation/measure.py) loads the Python toolkit from a
temporary local Git archive of `543520b8d6068f3c3ae076dafbbdff22c69d9f6d`.
The virtual environment supplies dependencies and package version metadata.
Each member gets a fresh process with a limit of ten across all channels,
18 dB transient and 20 dB attenuation margins, a one-cell minimum zero run,
64/128/256-frame repeats and no counter. Elapsed seconds include opening,
validation, scanning, source close and detail publication. Peak RSS in KiB
covers the whole worker including imports.

Keep `trial.json`, `clean.json` and `marked.json` together under the
fixture directory. The trial records the key digest, selection, tolerances,
costs, summaries and detail digests. The [scorer](../../evaluation/score.py)
checks both WAVs, the key and each scan binding, then sorts full detail and
reproduces the summary candidates, totals and omissions. It reads one pair
into memory and allocates an assignment matrix for marks with compatible
hits. Limit the selection for dense material. The toolkit still streams detail.

To replay the last saved pair without scanning, compare the regenerated
report with the saved one. The second example runs a separate reordered
crop on the same fixture. Keep crop scores separate from the full runs.

```bash
"$python" -B -m evaluation.score "$trial" | cmp - "$trial/scores.json"
crop=$("$python" -IB evaluation/measure.py "$fixture" \
    --start-frame 4783 --stop-frame 185111 --channels 2 0)
"$python" -B -m evaluation.score "$crop" > "$crop/scores.json"
"$python" -B -m unittest evaluation.test_calibration
```

### Development replay on 13 December 2026

The full selections reproduced the original revision 1 observations. Both
seeds used the same synthetic backgrounds and count as development material.

| Observation | 20261213 | 20261214 |
| --- | ---: | ---: |
| Full matches / eligible marks | 18/28 | 19/28 |
| Full matches / all marks | 18/34 | 19/34 |
| Eligible misses | 10 | 9 |
| Matches among the ten visible candidates | 0 | 0 |
| Matched marks omitted from the ten | 18 | 19 |
| Impulses on quiet / dense noise | 3/5 and 1/5 | 4/5 and 1/5 |
| Channel 3 impulse candidates / all candidates on that channel | 87/104 | 93/110 |
| Marked scan candidates / omitted records | 148/138 | 161/151 |
| Elapsed seconds, clean / marked | 0.698 / 0.728 | 0.671 / 0.708 |
| Peak KiB, clean / marked | 45692 / 45700 | 45764 / 45720 |

In both runs the two 72-frame attenuations lacked two complete 48-frame
cells. The 32- and 512-frame repeats on both noise channels accounted for
the other four exclusions. The second seed added the −0.02 FS impulse on
quiet noise. All ten visible candidates in both scans of each pair were
intentional gaps on channel 3. No duplicate or control coincidence affected
credit. The two noise controls yielded zero alarms in only 0.132–0.133
channel-minutes per family. Review effort and audibility remain unmeasured.

Used Ubuntu 26.04 LTS on WSL2, Git 2.53.0, Python 3.14.4, toolkit
0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0 and libsndfile
1.2.2. Each private set occupied about 17 MiB including the spectral WAV.
Treat these observations as replay evidence only. Release criteria still
need independent recordings and timed review.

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

- Read `scores.json` per recording. Each `marks` row refers to an index
  in the independent key. Look up candidate keys under the corresponding
  clean or marked scan ID. Use `overall`, `by_family`, `by_background`
  and `by_strength` for recall and timing, and `candidates` for load,
  negative exposure and alarm rates. A null rate carries a reason.
- Determine [eligibility](../../evaluation/support.py) before matching.
  Keep the entire key for all-mark recall, including channels and frames
  outside a crop. Check supported joins and returns, zero-run minima,
  two cells on each side of a gap and both searched repeat witnesses.
  Count only complete attenuation and burst cells on the grid starting
  at the selection origin. Require 2–20 cells with 20 on each side.
  Check ringing against the supported attack cells. Weak marks within
  this geometry remain eligible regardless of measured level.
- Match only within a recording, original channel and family. Use exact
  anchors for isolated impulses and steps, exact runs for zeros and both
  witnesses for repeats. Allow 2 ms per attenuation edge, 5 ms at ringing
  onset plus one reported resolution width in frequency, and overlap for
  short bursts. Round time limits down to whole source frames. Declare
  any additional tolerances before the run.
- Match one to one, maximizing matches then minimizing total absolute
  timing error. Count extra hits on a matched mark as duplicates. Report
  other unmatched candidates separately. Use both edges for bursts and
  attenuation. Resolve ties in fixed mark-index and candidate-key order.
  Withhold credit at both stages when the full control also matches.
- Report detected / eligible marks by family, strength and background.
  Show marks outside support or unsearched lengths separately, and give
  detected / **all** marks too. That denominator makes a shorter search
  list's cost visible. Repeat matching on the top ten. A full-list hit
  lost from that list is a shortlist omission. Report signed bias and
  median and 90th percentile absolute error for matched anchors or edges.
  Signed errors are detected minus keyed frames, also shown in ms.
  Check `reassignments` when a visible hit matches a different mark.
- Divide false alarms on known negatives by the sum of eligible clean
  channel-minutes for that method. Show counts and exposure. With zero
  exposure the rate is unavailable. Report ambiguous intentional attacks,
  unlabeled real passages and candidate review time separately. An
  unmodified recording can already contain defects. In this fixture
  only channels 0 and 1 of the untouched copy supply negative time.
  Treat periodic material as ambiguous and the attacks, fade and silence
  as intentional. Intersect labeled negatives with supported anchors per
  channel, counting one hop per cell and merging overlapping repeat
  searches. Use the first interior cell for a refined attenuation onset.
  Count unmatched hits on the injected channels separately.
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
