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

## Reserve source groups before tuning

Keep one complete, dated inventory in a private directory outside the
checkout. Record the owner's permission for the planned use there. Only
set `authorized` to true for material covered by that permission. Use
stable identifiers across study revisions. Include earlier development
sources when extending the inventory.

The [inventory check](../../evaluation/inventory.py) takes a JSON array
with one row per supplied file. Assign each file its own `id` and lowercase
`sha256`. Keep the same `recording` ID for all channels, crops, encodes,
controls and injections from one original. Give related takes the same
`session` ID. For an independent recording use its recording ID as the
session. A match on **any** of recording, session or file digest binds the
split. Changing the seed never frees a development group.

Set `split` to `development` or `holdout`. Reserve only previously unused
real groups with `unseen: true`, based on their entire history. Use the
owner's metadata and digests for the holdout. The check reads no audio
and cannot infer missing provenance. Save its report and keep the
inventory unchanged with the trial. Leave the holdout closed through
tuning and until the comparison plan is frozen.

Use `capture` values `microphone`, `digital` or `generated`. List known
`conditions` from `speech`, `acoustic_instruments`, `percussion`,
`dense_music`, `quiet`, `intentional_silence`, `fades` and `sharp_attacks`.
The report groups IDs by session and shows gaps per capture type and
split. Presence alone says nothing about duration or eligible negatives.

Run this example from the checkout. Use only the freshly generated
control as the original for the next pair.

```bash
set -eu
python=~/.venvs/audio-investigation/bin/python
study=$("$python" -IB evaluation/calibration.py --seed 20261215)
"$python" -B - "$study" <<'PY'
import json
from pathlib import Path
import sys
from evaluation.measure import digest

root = Path(sys.argv[1])
rows = [dict(id="noise", recording="synthetic-20261215",
             session="generated-noise-and-attacks", capture="generated",
             split="development", authorized=True, sha256=digest(root / "clean.wav"),
             conditions=["quiet", "intentional_silence", "fades", "sharp_attacks"])]
with (root / "inventory.json").open("x") as out:
    json.dump(rows, out, indent=2)
PY
"$python" -B -m evaluation.inventory "$study/inventory.json" > "$study/split.json"
printf '%s\n' "$study"
```

**Availability on 13 December 2026.** The new seed belongs to the same
development group as the two replay seeds. No real material was supplied
for this study. Both splits lack all eight conditions on both capture
paths and independently verified real defects. Zero unseen groups could
be reserved. Obtain and reserve those groups before tuning on real
material. Generated results cannot qualify a release change. A separate
split check rejected a WAV crop and FLAC re-encode with different digests
by recording ID and again by session alone.

## Prepare a development pair

Use the [preparer](../../evaluation/prepare.py) on one authorized lossless
WAV or FLAC at a time. It validates the full inventory before accessing
the selected source. Pass its development ID, original path and a private
JSON plan. Keep the original file and inventory with the study. Use
absolute, zero-based frames and original channel indices throughout.
For crops, pass bounds at scan time to keep this coordinate system.

Each plan lists channel backgrounds in file order. Give nonoverlapping
`control_regions` per channel with `channel`, `start`, exclusive `stop`
and `label`. Only `negative` on the untouched scan supplies exposure.
Use `intentional` for deliberate content, `ambiguous` for uncertain
patterns and `known_defect` with an independent `evidence` reference
for a documented defect. Leave gaps unlabeled or use `unlabeled`.
Read these categories separately in `candidates` → family → stage →
`clean.by_kind`. A candidate in a defect region still needs attribution.
Keep defect records out of injection recall and do not inject over them.

Continue the generated example. Its control regions come from the
original stimulus design. Only the new plan defines the interventions.

```bash
"$python" -B - "$study" <<'PY'
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
control = json.loads((root / "manifest.json").read_text())["events"]
marks = [
    dict(channel=0, family="impulse", start=4801, stop=4802, change_fs=-0.08),
    dict(channel=0, family="impulse", start=17088, stop=17089, change_fs=0.5),
    dict(channel=0, family="repeat", start=17883, stop=17947),
    dict(channel=1, family="impulse", start=28600, stop=28601, change_fs=-0.02),
    dict(channel=1, family="step", start=48000, stop=50400, change_fs=0.25),
    dict(channel=1, family="attenuation", start=67207, stop=67687, reduction_db=25),
    dict(channel=0, family="burst", start=96000, stop=96240, uniform_bound_fs=0.4),
    dict(channel=1, family="ringing", start=120000, stop=122400,
         frequency_hz=3000, decay_ms=10, peak_fs=0.5),
    dict(channel=1, family="gap", start=186672, stop=187152),
]
plan = dict(seed=413, channels=control["channels"], control_regions=control["control_regions"],
            passages=dict(seed=615, start=4800, stop=187200, channels=[0, 1], frames=2400),
            marks=marks)
with (root / "plan.json").open("x") as out:
    json.dump(plan, out, indent=2)
PY
pair=$("$python" -B -m evaluation.prepare "$study/inventory.json" noise \
    "$study/clean.wav" "$study/plan.json")
printf '%s\n' "$pair"
```

The first frame of each mark is its anchor. Use a signed offset for a
one-frame impulse or longer step. Use a positive dB reduction for a
nonzero attenuation, `gap` or `zero_run` for exact silence and `repeat`
for a copy of the preceding equal-length block. Keep both repeat blocks
free of other marks. A burst uses uniform noise seeded by the plan seed
and mark index. A ringing tail uses a signed initial peak and exponential
amplitude decay. The private key records the available preceding 20 ms
of original RMS, polarity where applicable, parameters and matching
tolerances before either scan.

Both WAVs retain the rate, frame grid, order, precision and gain. Check
the original metadata in the manifest for any channel roles. The new
WAVs use channel indices. PCM rounds to the nearest word with ties to
even. Clipping, marks lost entirely in quantization, a changed grid,
wrong interventions and differences anywhere else invalidate the pair.
The verifier decodes both copies, checks keyed samples including native
repeat equality, then compares every remaining word or float bit to the
original. The runner rechecks the saved digests before scanning. Allow
memory for whole recordings and a comparison mask, plus disk space for
two uncompressed copies and requested detail.

## Check passages outside the shortlist

Set `passages` before scanning. The preparer draws one window uniformly
among valid starts on each requested channel using its own seed. Bounds
and channel order default to the full recording. It excludes documented
defects, all injections and both repeat witnesses on that channel. If
there is no room, it reports the shortfall. Keep the saved
`events.unmarked.intervals` even if a candidate later overlaps a draw.

```bash
trial=$("$python" -IB evaluation/measure.py "$pair" \
    --start-frame 4800 --stop-frame 187200 --channels 1 0 3 2 4)
"$python" -B -m evaluation.score "$trial" > "$trial/scores.json"
printf '%s\n' "$trial"
```

Check each interval against the selection and **full** detail from
both scans. Look for intersections with candidate `support_frames` on
the same source channel. Keep unsearched time separate. An unflagged
window can reveal a miss and supplies no automatic negative credit.
Compare [both views](../../toolkit/README.md#plot-waveforms-and-spectrograms)
on identical crops of both copies. Check their digests, channel,
waveform limits and contributing spectral windows before interpreting
differences. Use the marked detail's summary and candidate together for
the [excerpt binding](../../toolkit/README.md#prepare-a-candidate-solo).

### Development checks on 13 December 2026

Used the [replay environment](#development-replay-on-13-december-2026)
with Matplotlib 3.11.2. The new pair, detail, scores, views and excerpt
took about 17 MiB outside the checkout. The five-channel control matched
the original bit for bit. All 6066 changed samples were within the nine
marked intervals on channels 0 and 1. Separate checks covered PCM16,
24-bit FLAC, PCM32 and both float widths. Changes to a single low bit
on a simultaneous channel, either repeat witness and a changed clock
each invalidated a pair.

Inspected these waveform and spectrogram crops at 48 kHz on both copies.
Checked each spectral maximum against the source samples with a periodic
Hann window of 240 frames and hop 60, except 64 and 16 for the repeat.

| Channel and view bounds | Source evidence |
| --- | --- |
| 0, [16608, 17568) | At the first processing boundary, frame 17088 rose from +0.000365 to +0.500365 FS. The broadband maximum came from [16968, 17208). Full detail found the impulse outside the ten. |
| 0, [17680, 18080) | The second block [17883, 17947) crossed the read boundary at 17907. The positive peak at 17837 recurred at 17901. Both spectrograms peaked in [17808, 17872). Stored float bits confirmed that only the marked copy repeated [17819, 17883) exactly. |
| 1, [119520, 122880) | The missed tail decayed from frame 120000. Its strongest spectral bin was 3 kHz in [119940, 120180). The control lacked that ridge. |
| 0, [158468, 160868) | This reserved draw had identical samples, a waveform maximum at 160558 and the same peak slice [158528, 158768) in both copies. Neither scan flagged this draw or channel 1's draw [183113, 185513). |

Bound the omitted impulse to the marked scan. With 3600 frames before
and 3599 after, the solo covered [13488, 20688) on original channel 0.
At quarter speed, 24 kHz and 1200 frames of leading silence, the decoded
15600-frame copy peaked at 8400. Output [8400, 8402) mapped to
[17088, 17089) and the padding mapped to no source. No presentation
or listening credit occurred. Audibility and human review time remain
unmeasured.

## Freeze the comparison

Use only [development groups](#reserve-source-groups-before-tuning)
to choose settings. Vary background, position, strength and duration.
Include weak or masked cases and marks near selection edges and read
boundaries. Repeat a development run with a fresh seed after tuning.
Keep recordings, keys, manifests, detail and results outside the
checkout. Reserve unseen groups for one final comparison against the
baseline. If they influence another adjustment, select a new holdout.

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
