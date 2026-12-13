# Independent detector trials

These are development observations from 13 December 2026. Use the
[replay environment](artifact-calibration.md#development-replay-on-13-december-2026)
from the checkout. Keep each generated pair and its results in its own
private directory. All seeds share one synthetic development group.
Use revision 1 class order and ten places across channels throughout
the individual trials. No human review, listening or holdout took place.

**Keep revision 1.** Take [family-first ranking](#general-shortlist)
forward for validation on its own. The [wider repeat search](#combined-repeat-search)
merits a separate coverage trial.

## Group burst onsets

Run the [grouping evaluator](../../evaluation/detectors.py) on each
[baseline trial](artifact-calibration.md#replay-revision-1).

```bash
"$python" -B -m evaluation.detectors group "$trial" > "$trial/groups.json"
```

Use the first five 1 ms cells at most, within the detected burst.
Stop at the first sample whose absolute level returns to or below the
larger flanking median RMS, subject to the scan floor. Include only
impulses wholly inside that onset on the same original channel and
demotion tier. Keep ringing and subsequent peaks separate. The highest
ranked member represents the group at its original position. Remove
the other members before taking ten. Only representatives and standalone
hits can earn shortlist credit. Full scoring and the control veto use
all the original records.

Check `grouped.scans` per member. Join each group's `member_keys` to
unchanged detail by scan ID. Compare `review_items` to the baseline
counts and keys. These are counts of possible decisions, with no
measurement of time saved.

| Seed | Marked records → review items | Group and representative | Visible matches before / after |
| --- | ---: | --- | ---: |
| 20261213 | 148 → 142 | Six impulses and a burst, channel 0 impulse at 168032 | 0 / 0 |
| 20261214 | 161 → 155 | Six impulses and a burst, channel 0 impulse at 168009 | 0 / 0 |
| 20261219 | 200 → 198 | Two impulses and a burst, channel 1 impulse at 168013 | 0 / 0 |
| 20261220 | 175 → 175 | No group | 0 / 0 |

Controls and full matches stayed unchanged on all four pairs.
Intentional gaps still occupied all ten places. A separate five-channel
check put pairs of peaks across the 12288 processing boundary and 13107
decoder boundary. Returns at 12299 and 13118 kept peaks at 12303 and
13122 separate. Reordering to channels 2 and 0 and changing the read
size preserved both groups, simultaneous channel 0 hits and all evidence.

## Rescan matched pairs

The [runner](../../evaluation/measure.py) accepts one named variant at a
time. Start from the same fixture and pass identical selection arguments
to both calls. Run this example in Bash. Freeze the [ranking reference](artifact-calibration.md#replay-review-orders)
on a separate seed. Reuse each baseline for grouping and review orders.

```bash
set -eu
python=~/.venvs/audio-investigation/bin/python
export OPENBLAS_NUM_THREADS=1
work=$(mktemp -d)
reference=$("$python" -IB evaluation/calibration.py --seed 20261216)
training=$("$python" -IB evaluation/measure.py "$reference")
"$python" -B -m evaluation.ranking freeze "$training" > "$work/frozen.json"
for seed in 20261213 20261214 20261219 20261220; do
    options=()
    if (( seed >= 20261219 )); then options+=(--sensitivity); fi
    fixture=$("$python" -IB evaluation/calibration.py --seed "$seed" "${options[@]}")
    trial=$("$python" -IB evaluation/measure.py "$fixture")
    printf '%s %s\n' "$seed" "$trial"
    "$python" -B -m evaluation.detectors group "$trial" > "$trial/groups.json"
    "$python" -B -m evaluation.ranking compare "$trial" "$work/frozen.json" > "$trial/general.json"
    for name in margin-21 adaptive residual repeat-32 repeat-512; do
        variant=$("$python" -IB evaluation/measure.py "$fixture" --variant "$name")
        "$python" -B -m evaluation.detectors compare "$trial" "$variant" > "$variant/comparison.json"
        printf '%s\n' "$variant/comparison.json"
    done
done
```

The [comparison](../../evaluation/detectors.py) checks the key, source,
selection, environment, settings and support before reporting. Read
`changes` as indices into the same mark list for full and top-ten gains
and losses. Check `baseline` and `variant` for the
[two-stage scores](artifact-calibration.md#score-the-search-and-shortlist-separately),
per-channel counts and trial digests. Retain both trial directories.

The [sensitivity set](../../evaluation/calibration.py) uses fresh noise
with nominal standard deviations σ of 0.002 and 0.04 FS. Each background
has ten single-sample impulses at ±3, ±5, ±7, ±9 and ±13σ, two 50 ms
steps at +9 and −13σ, a 5 ms burst bounded by ±17σ before addition and
a 3 kHz decay starting at 16σ. The other interventions and eligibility
rules are unchanged. Compare the same seed across settings.

## Raise the shared margin

Only `margin-21` changes the shared 18 dB setting to 21 dB. Each pair
of counts below goes from 18 to 21 dB. Channel 3 contains deliberate
attacks and pauses. Its totals include 15 gaps and two unflanked zero
runs in addition to the impulse column, on both copies.

| Seed | Channel 3 total | Channel 3 impulses | Quiet impulses | Dense impulses | Full matches | Eligible / all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261213 | 104 → 19 | 87 → 2 | 3 → 3 | 1 → 1 | 18 → 18 | 28 / 34 |
| 20261214 | 110 → 20 | 93 → 3 | 4 → 3 | 1 → 1 | 19 → 18 | 28 / 34 |
| 20261219 | 128 → 19 | 111 → 2 | 2 → 1 | 3 → 2 | 25 → 17 | 42 / 48 |
| 20261220 | 115 → 20 | 98 → 3 | 2 → 2 | 1 → 0 | 23 → 16 | 42 / 48 |

The second replay lost the quiet −0.02 FS impulse. Each fresh pair lost
both +9σ steps (4/4 steps became 2/4), both bursts and both ringing
marks (each 2/2 became 0/2). Seed 20261219 also lost quiet −13σ and
dense −9σ impulses, and 20261220 lost dense +13σ. Neither setting
flagged the two negative channels on any control. All top tens still
missed every mark. Lower intentional counts came at a recall cost.

## Look for weaker impulses

Run the [experimental screens](../../evaluation/impulses.py) separately.
Each adds a second pass for single-sample excursions. Keep the original
candidates, strengths and support. Skip occupied step and impulse joins,
including the return. The pinned ranker uses the extra method and
revision in `settings.impulse_trial` when binding the scan. The extra pass
retains occupied frames in memory, so use bounded study selections.

For each trial require the full 20 ms flanks outside the anchor's 1 ms
cell and one guard cell on either side. Use only differences or predictions
wholly within each flank. Floor the larger flank median at one native
code step for signed PCM or 10⁻¹² FS for floats. At frame f, require
both samples f−2 and f+1 to be within a quarter of the entry jump
of the level at f−1. Apply these rules before looking at labels.

- **Adaptive** keeps 18 dB in quiet passages. Where the larger median
  absolute first difference reaches 0.01 FS, accept additional impulses
  with both entry and return at least 14 dB above the reference. Rank
  by entry excess in dB within the existing class.
- **Residual** predicts the sample from the mean of the neighbors one
  frame either side. Require the absolute prediction error to clear
  the larger median absolute flank error by 18 dB. Rank new candidates
  by excess residual dB. Record the signed error and prediction.

These are full-detail counts. Each seed has 0.13333 eligible negative
channel-minutes for the whole impulse method. Deliberate attacks are
on channel 3. The first two seeds have five impulses per noise background,
the last two have ten. Compare with [18 dB](#raise-the-shared-margin).

| Seed | Trial | Quiet / dense hits | Added signed strengths | Clean alarms (per channel-minute) | Attack candidates |
| --- | --- | ---: | --- | ---: | ---: |
| 20261213 | Adaptive | 3 / 1 | None | 2 (15.0) | 239 |
| 20261213 | Residual | 3 / 1 | None | 0 (0) | 158 |
| 20261214 | Adaptive | 4 / 2 | Dense −0.2 FS | 1 (7.5) | 239 |
| 20261214 | Residual | 4 / 2 | Dense −0.2 FS | 0 (0) | 158 |
| 20261219 | Adaptive | 2 / 4 | Dense −7σ | 1 (7.5) | 237 |
| 20261219 | Residual | 3 / 3 | Quiet +9σ | 0 (0) | 159 |
| 20261220 | Adaptive | 2 / 4 | Dense ±5σ and +7σ | 1 (7.5) | 245 |
| 20261220 | Residual | 6 / 1 | Quiet +5σ, −7σ and ±9σ | 0 (0) | 169 |

Neither screen recovered ±3σ. No other family changed, no full match
was lost and no marks reached the ten. Matched impulse bias, median
and p90 absolute errors were zero frames by the exact-anchor rule.
An independent ±48-frame search found no offset impulse hits around
the marks, including misses. A reordered crop starting at 14380 left
the peak at 14401 outside the extra pass. The original search still
applied there. The small negative exposure gives little assurance about
rare alarms, and both screens flagged more impulses within the same
deliberate attacks.

## Extend repeat coverage

Keep 64, 128 and 256 frames in both trials. Each seed yielded the same
repeat counts on channels 0 and 1 together. Check the original intervals
in `previous_frames` and `repeated_frames` against the stored float bits.

| Search | Matches / eligible / all | New second witness on both channels | Still unsearched | Periodic hits per copy |
| --- | ---: | --- | --- | ---: |
| Revision 1 | 6 / 6 / 10 | — | 32 and 512 | 3 |
| `repeat-32` | 8 / 8 / 10 | [115213, 115245) | 512 | 3 |
| `repeat-512` | 8 / 8 / 10 | [153613, 154125) | 32 | 4 |

Both additions gained two eligible matches with zero frame error and
no losses. Full matches in seed order became 20/34, 21/34, 27/48 and
25/48. Each trial left two repeat exclusions and the two short
attenuations outside coverage. A 1024-frame reordered crop containing
exactly the two 512-frame blocks found both channels. Removing the
last frame left insufficient support. Existing native-word mismatch and
stored-float precision checks also passed.

The 64-frame periodic control also matched at 512. Its sustained match
stayed ambiguous and demoted. The longer search added three marked
review items and one clean item. The shorter search added two marked
items and no clean items. Silent blocks stayed suppressed. Neither
trial changed the ten or raised repeat alarms in the noise controls
(0.13329 and 0.13325 eligible channel-minutes per seed for 32 and 512
respectively).

### Resource observations

Elapsed seconds sum the two worker measurements per pair. Peak RSS
is the highest single worker in KiB across the four pairs. Storage
covers both detail files and the trial JSON, excluding audio and
scoring reports. These short single runs include timing variation.
Review effort remains unmeasured.

| Setting | Median seconds | Peak KiB | Trial storage KiB |
| --- | ---: | ---: | ---: |
| Revision 1 | 1.080 | 46400 | 263–322 |
| 21 dB | 1.012 | 46396 | 129–138 |
| Adaptive | 1.905 | 46132 | 514–534 |
| Residual | 1.988 | 46128 | 390–421 |
| Add 32 | 1.166 | 46440 | 265–323 |
| Add 512 | 1.096 | 46432 | 266–325 |

## Development choices

These are full matches summed over the four individual trials' seeds.
The totals describe one synthetic group. No trial produced duplicate
credit or a control coincidence. There were no keyed unflanked zero
runs, so their recall is unavailable.

| Family | All marks | Revision 1 or grouped | 21 dB | Adaptive | Residual | Add 32 | Add 512 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Impulse | 60 | 17 | 13 | 22 | 23 | 17 | 17 |
| Step | 8 | 8 | 4 | 8 | 8 | 8 | 8 |
| Burst | 8 | 6 | 2 | 6 | 6 | 6 | 6 |
| Ringing | 8 | 6 | 2 | 6 | 6 | 6 | 6 |
| Gap | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| Attenuation | 32 | 16 | 16 | 16 | 16 | 16 | 16 |
| Repeat | 40 | 24 | 24 | 24 | 24 | 32 | 32 |

Keep the 18 dB margin. The losses at 21 dB span four families.
Defer grouping pending measured review savings. Neither extra impulse
screen warrants a default change given the attack counts and scan cost.
The residual screen is the stronger research candidate on these seeds,
with six additional matches and no observed negative alarms. Its gains
on the fresh pairs were confined to quiet noise.

### Combined repeat search

The two additions recovered disjoint repeat lengths. Check the proposed
five-length search in a separate run. Reuse the Bash environment and
frozen ranking reference from [the individual trials](#rescan-matched-pairs).

```bash
for seed in 20261221 20261222; do
    fixture=$("$python" -IB evaluation/calibration.py --seed "$seed" --sensitivity)
    trial=$("$python" -IB evaluation/measure.py "$fixture")
    variant=$("$python" -IB evaluation/measure.py "$fixture" --variant repeat-both)
    "$python" -B -m evaluation.detectors compare "$trial" "$variant" > "$variant/comparison.json"
    "$python" -B -m evaluation.ranking compare "$trial" "$work/frozen.json" > "$trial/general.json"
    printf '%s\n' "$variant/comparison.json" "$trial/general.json"
done
```

The repeat trial found 10/10 instead of 6/10 on each pair. Both original
channels gained exact witnesses at 32 and 512. All earlier evidence
survived under the new scan IDs. Full recall rose from 26/48 to 30/48
and 25/48 to 29/48, leaving only two attenuations outside coverage on
each pair. One extra ambiguous periodic match per copy brought the
marked review lists from 170 to 175 and 189 to 194. Neither control
raised a negative alarm. Class order still surfaced zero marks.

The first paired scans took 1.353 → 2.116 and 1.148 → 2.238 seconds
for baseline → combined. Repeating with the variant first gave identical
records in 1.012 → 1.053 and 1.025 → 1.073 seconds in the same column
order. Workers peaked at 46500 KiB. Measure costs on longer recordings
before drawing a conclusion about runtime.

### General shortlist

On unchanged revision 1 detail, family first surfaced 4, 4, 4, 5, 5
and 4 marks in seed order. Class order surfaced zero throughout.
Frozen percentiles surfaced 2, 2, 2, 2, 1 and 1. Family first exposed
a repeat, attenuation, burst and ringing tail every time, plus a step
on seeds 20261220 and 20261221. It still missed the keyed impulses
and gaps in the ten. All full assignments stayed identical.

Propose one representative per family within each demotion tier for
the general shortlist comparison, with the original detection settings.
Evaluate repeat coverage independently. The release choice remains open
until authorized unseen sessions and timed reviews meet prospectively
fixed limits. These results establish neither audibility nor review time.
