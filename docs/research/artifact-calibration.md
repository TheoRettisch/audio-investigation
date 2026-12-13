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

After the [evaluation corrections](artifact-trial-plan.md#evaluation-corrections-on-13-december-2026),
we rescored 28 paired scans across the six [development seeds](detector-trials.md#general-shortlist)
in the same environment. All 44 ranking, grouping and detector reports
agreed with `46fb3f1` on every existing field. The ambiguous repeats and
unflanked zero runs on these controls fell outside known negative regions.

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
split. Changing the seed never frees a development group. Within a split,
aliases of the same file may have different IDs but must share a recording
and session. Select each original and each source digest at most once for
the validation roster.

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

**Generated study on 13 December 2026.** The new seed belongs to the same
development group as the two replay seeds. That study had no real
recordings or unseen groups. A separate split check rejected a WAV crop
and FLAC re-encode with different digests by recording ID and again by
session alone. See the [later inventory check](#holdout-status-on-13-december-2026)
for the real recording reservations.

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

For release 0.1 use the [trial plan frozen on 13 December 2026](artifact-trial-plan.md).
It selects two independent comparisons from the development work below.
The preparation and replay examples here remain restricted to development.

Use only [development groups](#reserve-source-groups-before-tuning)
to choose settings. Vary background, position, strength and duration.
Include weak or masked cases and marks near selection edges and read
boundaries. Repeat a development run with a fresh seed after tuning.
Keep recordings, keys, manifests, detail and results outside the
checkout. Reserve unseen groups for one final comparison against the
baseline. If they influence another adjustment, select a new holdout.

### Holdout status on 13 December 2026

**Validation remains outstanding** for both the general shortlist and
the expanded repeat search. The private inventory reserved 12 unseen
sessions by provenance and published SHA-256 digest. Access was limited
to metadata. No holdout audio was downloaded or opened.

The nine microphone and three digital sessions together list seven of
the [eight required conditions](artifact-trial-plan.md#coverage-before-a-decision).
Neither capture path documents intentional silence. The inventory also
supplies no independently labeled negative intervals from which to
establish one eligible clean channel-minute per family and method
across at least two sessions.

Checking the complete roster with no validation reports returned
**insufficient evidence** for each proposal. Without authorized access
to the lossless sources, there are no verified holdout pairs, timed
reviews or worker measurements. Counts and paired differences by
recording, session and family are unavailable. The reservation alone
cannot establish four qualifying sessions, 20 verified marks per
recording with at least 16 eligible, or mixed lists longer than ten
in at least two sessions. The one-time comparison has not started.

Three development sessions supplied a separate rehearsal with verified
copies and timed visual reviews. The private report keeps those paired
counts, differences and costs separate from validation. The controls
were unlabeled, so false-alarm rates remain unavailable.

### Release decisions on 13 December 2026

**Keep revision 1 for release 0.1.** Neither proposal qualified. The
[development gains](detector-trials.md#general-shortlist) remain provisional.
The [holdout shortfalls](#holdout-status-on-13-december-2026) leave the
paired gains unavailable, including for individual sessions and families.

| Comparison with revision 1 | Frozen requirements | Holdout decision |
| --- | --- | --- |
| B · General shortlist | Gain ≥5 percentage points in top-ten recall of all injections with identical scans, full detail and assignments | **Insufficient evidence.** No paired lists or measured gain. Keep class order and ten places across channels. The best general order remains unresolved. |
| C · Repeat coverage | Gain ≥20 percentage points in full recall of all repeat injections, recover exact 32- and 512-frame repeats in at least two sessions per length and lose ≤5 points in overall top-ten recall | **Insufficient evidence.** No verified witnesses or measured changes in recall. Keep 64, 128 and 256 frames. |

Neither comparison has measurements for the remaining [frozen limits](artifact-trial-plan.md#scoring-and-family-limits).
Both need at least two improving sessions and none losing on the primary
measure. Each family must keep every full match, lose at most five points
in mean top-ten recall and meet its localization limits. Neither alarm
rate nor duplicate count may rise at either stage. The 90 active seconds
per selection and policy, 30 seconds and 131072 KiB per worker, and C's
1.5× paired scan time ceiling all remain untested on the holdout.

With complete evidence, a losing session blocks adoption even at the
required mean gain. With missing evidence, keep the same defaults and
leave validation open. If results inform retuning, preserve the original
inventory and plan privately. In the next inventory carry every opened
session and its derivatives as development material. [Check the split](#reserve-source-groups-before-tuning)
against that history and freeze a new plan for fresh unseen sessions.
The check relies on the supplied provenance and cannot detect omitted history.

## Compare settings

The [independent detector trials](detector-trials.md) cover grouping,
sensitivity and repeats. The broader proposals below use the same
material and marks for every setting. Retain all candidates in local
detail so a ranking comparison can use identical detections.

| Decision | Comparison | Discriminating evidence |
| --- | --- | --- |
| Transient sensitivity | 12, 15, **18**, 21, 24 dB above the local reference | Impulses on quiet and dense backgrounds versus intentional attacks. Include both polarities. |
| Nonzero attenuation | 12, **20**, 30 dB below the quieter active flank | Vary depth around each criterion and duration around the two-cell minimum. Keep exact mutes and fades separate. |
| Adjacent repeats | **64, 128, 256** frames, then add 32 or 512 separately | Inject off-grid nonperiodic copies of each length. Check one-bit mismatches, constant and periodic controls, extra review burden and scan cost. |
| Shortlist | **Current class order**, strength within family, or one per family before filling remaining places in current order | Use mixed passages with more than ten candidates, including strong late events. Compare the same ten-place budget. |
| Spectrum | 25, 50, **100**, 200 ms periodic Hann, half-window hop and no padding | On-bin amplitude and integrated power, off-bin leakage, separation of close lines, background support and dilution of a brief burst. Retain short attack windows for decay checks. |

## Replay review orders

Fix the question independently before opening a key. For “Where are
the clicks on channel 0?” use the impulse family and original channel
index 0. Keep the hint file with the trial. Freeze the strength reference
once on separate development scans. The [ranking evaluator](../../evaluation/ranking.py)
accepts one or more verified trial directories for `freeze`. It pools
the candidate strengths from both members, including demoted hits, by
family. No injection labels enter the order.

```bash
set -eu
python=~/.venvs/audio-investigation/bin/python
export OPENBLAS_NUM_THREADS=1
work=$(mktemp -d)
printf '%s\n' '{"family":"impulse","channel":0}' > "$work/question.json"
reference=$("$python" -IB evaluation/calibration.py --seed 20261216)
training=$("$python" -IB evaluation/measure.py "$reference")
"$python" -B -m evaluation.ranking freeze "$training" > "$work/frozen.json"
sha256sum "$work/question.json" "$work/frozen.json" > "$work/fixed.sha256"
for seed in 20261213 20261214; do
    fixture=$("$python" -IB evaluation/calibration.py --seed "$seed")
    trial=$("$python" -IB evaluation/measure.py "$fixture")
    "$python" -B -m evaluation.ranking compare "$trial" "$work/frozen.json" > "$trial/general.json"
    "$python" -B -m evaluation.ranking question "$trial" "$work/question.json" > "$trial/targeted.json"
    narrow=$("$python" -IB evaluation/measure.py "$fixture" \
        --channels 0 --start-frame 2400 --stop-frame 64000)
    "$python" -B -m evaluation.ranking question "$narrow" "$work/question.json" > "$narrow/targeted.json"
    "$python" -B -m evaluation.ranking compare "$trial" "$work/frozen.json" | cmp - "$trial/general.json"
    printf '%s\n' "$trial" "$narrow"
done
sha256sum --check "$work/fixed.sha256"
```

Each order uses the same full records on each side. Finish each
demotion tier before the next, keeping revision 1 order for ties.
Take the first ten across all channels only after ordering. Smaller
limits use the same prefix. Check `top_ten_keys` against the scan ID
and compare [scores](#score-the-search-and-shortlist-separately) by
recording, family and mark.

- **Class order** reproduces the saved summary.
- **Family first** takes the first occurrence of each family in baseline
  order within the tier, then all remaining records in baseline order.
- **Percentiles** rank higher fractions first. Count reference values
  below the candidate strength plus half the ties, divided by the family
  count. Families in `uncalibrated_families` follow calibrated candidates
  in the same tier in baseline order. Check the sample counts before
  interpreting extremes. A single value offers little discrimination.
- **Question first** moves hits matching both hints to the front of
  their tier. Compare `targeted` → policy → `relevant` for the same
  family and channel under both orders. Keep the entire global ten
  for matching before counting relevant marks. The digest identifies
  the hint used. Its independent origin needs a study record. A narrower
  scan changes support and has its own trial and scan IDs. Neither
  targeted result contributes to `general`.

### Development orders on 13 December 2026

Used the [replay environment](#development-replay-on-13-december-2026).
Both scans of seed 20261216 together supplied 343 strengths, including
only one step and one burst. All eight audio families had a reference.
A separate reference restricted to channels 3 and 4 flagged attenuation,
burst, repeat, ringing and step as missing.

| Seed | Full matches | General top ten, class / family first / percentiles | Channel 0 impulse matches in ten, class / question first | Narrow scan, class / question first |
| --- | ---: | ---: | ---: | ---: |
| 20261213 | 18/34 | 0 / 4 / 2 | 0 / 1 of 5 | 3 / 3 of 5 |
| 20261214 | 19/34 | 0 / 4 / 2 | 0 / 1 of 5 | 4 / 4 of 5 |

Full assignments and demotions stayed identical. Family first surfaced
one repeat, attenuation, ringing tail and burst per seed. The percentile
order surfaced a burst and an impulse. The [earlier study](../../openspec/changes/archive/2026-12-13-calibrate-audio-artifact-detection/design.md#context)
reported one percentile match on the first seed. Its exact reference
and tie convention were unspecified. The figures here use the frozen
reference and midranks above. Both general reports replayed byte for
byte after the question and crop trials. The synthetic gains remain
provisional. Keep revision 1 pending independent validation.

## Time a concealed visual review

Use the [pilot coordinator](../../evaluation/review.py) on two fresh
development recordings. Set `first` and `second` to their private trial
directories from `measure.py`. Keep the keys, scan details, scores and
`plan.json` with the coordinator. Only present the contents of `cards/`
to the reviewer. No audio presentation is required.

```bash
pilot=$("$python" -B -m evaluation.review prepare "$first" "$second")
printf '%s\n' "$pilot/cards/order.json"
```

1. Follow the opaque packet IDs in `order.json`. One recording starts
   with a randomly assigned policy and the other with the opposite one.
   Repeat both in the same recording order with policies exchanged.
   Separate the passes and note any recognition or inferred policy.
2. Read each `<packet>.json` in order. Show one item's source channel,
   event bounds and both `<id>-waveform.png` and `<id>-spectrogram.png`
   together. Each solo uses the checked scan binding and 20 ms on each
   side subject to the scan bounds. The spectrogram uses a 5 ms Hann
   window and quarter-window hop. Keep the same task and stop rule
   across policies. In this pilot, describe the visible change, request
   a measurement if unclear and stop after three items or exhaustion.
3. Use a monotonic timer from presentation to recorded decision per
   item. Exclude preparation, breaks and later checks. Save the raw
   times privately. In `responses.json` key each pass by packet ID.
   Record `reviewer` (`human` or `model`), `stopping_reason` and an
   ordered `items` array. Each examined item needs its opaque `id`,
   positive `active_seconds`, a `decision` and a requested `follow_up`
   measurement or JSON null. Omit an unobserved packet. Freeze the
   responses before opening the plan or following up.

```bash
"$python" -B -m evaluation.review report "$pilot" "$pilot/responses.json" > "$pilot/reviews.json"
```

Join the report by trial digest, marked scan ID and policy. It counts
only the reviewed prefix, with seconds, items examined and requested
follow-ups per pass and family. Repeated scan costs describe one shared
scan. An absent review leaves null measurements and `not_observed`, as
does scoring alone. Keep human and model times separate. A missing
human measurement cannot satisfy a human review budget.

### Visual pilot on 13 December 2026

Used the same environment with Matplotlib 3.11.2. Prepared two verified
four-second development pairs from the noise channels of seeds 20261217
and 20261218. Mixed deliberate gaps, repeats and impulses with independent
injections of all three kinds. The 40 cards and logs used about 5.3 MiB.
The model reviewed the first three cards of each packet under the rule
above. Timing includes response and tool latency. The policy mapping and
answer keys stayed concealed through the last decision. The first card
of each recording was recognizable on repeat and family mix could
suggest the policy.

| Pass | Seed | Order | Seconds by family | Total seconds | Follow-ups |
| --- | --- | --- | --- | ---: | ---: |
| 1 | 20261217 | Class | Three gaps 11.666 | 11.666 | 0 |
| 2 | 20261218 | Family first | Gap 3.474, repeat 3.528, impulse 2.970 | 9.973 | 1 |
| 3 | 20261217 | Family first | Gap 3.370, repeat 5.183, impulse 3.489 | 12.042 | 1 |
| 4 | 20261218 | Class | Three gaps 9.613 | 9.613 | 0 |

The 12 decisions took 43.294 seconds by the raw clock intervals.
The two marked scans took 0.325 and 0.323 seconds respectively.
Replaying with no responses left all four review times unavailable.
Both requested native comparisons confirmed an adjacent repeat on
channel 1 only in the injected copy. At quarter speed, 24 kHz and
240 leading silent frames, output [2160, 2672) mapped to source
[14914, 15170) on seed 20261218 and [2160, 2416) to [77814, 77942)
on seed 20261217. No listening occurred. Human effort, full-list review
time and audibility remain unmeasured.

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
  channel-minutes for that method. Count every hit on eligible negative
  time in the untouched copy, including unflanked zero runs and repeats
  with ambiguity flags. Show counts and exposure. With zero exposure the
  rate is unavailable.
- Read `by_kind` for each copy at each stage. The `ambiguous` category
  comes from independent control labels. The separate
  `detector_ambiguous_by_kind` counts the subset of each category the
  scanner flags as uncertain. These hits already contribute to the total.
  Keep intentional content, unlabeled passages and review time separate.
  An unmodified recording can already contain defects. In this fixture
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

Apply the [frozen limits](artifact-trial-plan.md#decision) to each
comparison separately. Prefer increased held-out recall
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
