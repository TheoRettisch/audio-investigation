# Design

## Context

The [proposal](proposal.md) follows the synthetic study of 13 December 2026.
The [generator](../../../../evaluation/calibration.py) and
[protocol](../../../../docs/research/artifact-calibration.md) are in the
repository. The study's `measure.py` and `score.py` were temporary. The
following observations explain the trials and give a way to check a replay.

| Revision 1 at 48 kHz | Seed 20261213 | Seed 20261214 |
| --- | --- | --- |
| Full recall among eligible marks | 18/28 | 19/28 |
| Full recall among all marks | 18/34 | 19/34 |
| Marks in ten places, class order / percentiles / one per family first | 0 / 1 / 4 | 0 / 2 / 4 |
| Impulse candidates on the intentional channel | 87 | 93 |
| Impulses found against dense noise | 1/5 | 1/5 |

Two 72-frame attenuations lacked two complete 48-frame cells. Four
repeats used unsearched lengths of 32 or 512 frames. Both seeds used
the same background types. Review time and audibility were unmeasured.
These observations set no release thresholds.

## Goals / Non-Goals

- Make the [calibration results](specs/artifact-calibration/spec.md)
  reproducible from independent labels and ordinary scan outputs.
  Identify whether the intervention changed coverage, detection,
  prioritization or time spent reviewing.
- Keep experiments out of routine scans and CI. No public calibration
  command, learned fault classifier, new listening path, hardware access
  or collection of project evidence in this repository.

## Decisions

### 1. Separate scanning from scoring

Add a runner and scorer beside the generator. Recreate the useful parts
of the temporary scripts from the protocol if the originals expire.
Pin the [revision 1 settings](../../../../toolkit/README.md#choose-sensitivity-and-check-support)
and baseline code (`543520b`) explicitly. Recording only
the installed package version would allow a later editable install to
change the reference. Retain a reproducible way to run that revision
on fresh inputs without maintaining a second detector implementation.

Keep three kinds of records in a private study directory.

- **Trial manifest and key.** Identify source and session, split, control
  and injection digests, interpretation and selection, intervention,
  seed, environment and the independent mark and tolerance records.
- **Measurements.** Use the installed Python scan with requested full
  local detail for each pair and setting. Capture effective settings,
  support, revision, source binding, totals and summary. Measure elapsed
  time through publication and peak process memory on the same host.
- **Scores and decision.** Link outcomes to the manifest and to scan ID
  plus candidate key. Check the bindings, complete record count and
  reproduced baseline order before comparison. Store per-mark outcomes,
  aggregate tables, review observations and reasons for the decision.

Reuse a scan for ranking. Rescan both members for detection changes.
Bound study batches by recording or selection and disclose evaluation
storage. A scorer can read local detail without expanding the toolkit's
bounded summary or requiring evaluation files at runtime.

### 2. Split before choosing settings

Use a private source inventory to reserve complete unseen recordings
or capture sessions before development. Group related takes, channels,
crops, encodes and derivatives together even when hashes differ. Verify
the split by provenance as well as digest. Keep validation material
closed until the comparison plan is fixed.

Seek authorized speech, acoustic instruments, percussion, dense music,
quiet passages, intentional silence, fades and sharp attacks across
microphone recordings and digital captures. Record missing conditions.
Keep independently documented real defects in their own results.
Unlabeled passages cannot establish negative exposure.

Use the same lossless frame grid and gain for each untouched control
and injected copy. Verify the decoded intervention and unchanged samples
elsewhere, including other channels and native repeat witnesses. Key
absolute half-open bounds, anchor, family, channel, polarity, strength,
local reference and tolerance before scanning. Vary duration, masking,
position, selection edges and read seams. Sample unmarked regions
independently so review can expose blind spots outside the candidate list.

### 3. Compare one intervention at a time

Start with mixed selections containing more than ten candidates. Keep
the same global limit, demotion tiers and deterministic ties. Within a
tier, try the highest baseline candidate of each as-yet unrepresented
family in baseline order, then fill from the remaining candidates in
that order. Truncate only after defining the order. A shorter limit
must be a prefix. Compare also with within-family strength percentiles
frozen on development data. Flag unsupported families and specify their
fallback order in advance. Raw dB, frame counts and word values have
incompatible scales.

| Trial | Isolated change | Check |
| --- | --- | --- |
| Targeted review | Prioritize candidates consistent with a question fixed independently of the key, such as a click on a stated channel | Compare both orders for that question on identical detail. Keep targeted rescans separate. |
| Transient grouping | Associate related hits within a same-channel burst using a declared time bound and a representative | Retain member keys, count only the displayed candidate for top-ten credit and preserve separately resolved peaks and ringing evidence. |
| Sensitivity | Compare 18 and 21 dB first, then a locally adaptive margin and a prediction residual in separate trials | Check weak impulses of both signs, intentional attacks and effects on steps, bursts and ringing that share the margin. |
| Repeat coverage | Add 32 or 512 separately to 64, 128 and 256 frames | Compare new verified witnesses against periodic ambiguity, review time, scan time and memory. |

On seed 20261213, 21 dB retained 18 detected marks while reducing
**all** intentional-channel candidates from 104 to 19. The 87 impulse
candidates above are a subset of 104. Recheck on fresh development
material. For the adaptive trial vary the margin with local activity.
For the residual trial compare a sample to a prediction from neighboring
samples and scale the error against local residuals. Freeze context,
floors and thresholds on development data. Evaluate any proposed
combination separately before considering it for release.

### 4. Score two stages against one key

Use the [family matching rules](../../../../docs/research/artifact-calibration.md#score-the-search-and-shortlist-separately).
Derive frame tolerances from source rate and frequency tolerance from
reported resolution. Match exact impulse and step anchors, exact zero
runs, both repeat intervals, both attenuation edges within 2 ms, ringing
onset within 5 ms and one resolution width, and overlapping bursts.
Declare rules for additional labels before scoring.

Use one-to-one assignment over compatible records, maximizing count
before minimizing total absolute timing error. A greedy nearest hit
can consume the only match for another mark. Check each injection
against the full untouched scan, even when scoring the shortlist.
Withhold credit for unresolved coincidences and show their count.
Rematch the ten visible candidates separately. Track omissions by mark
and disclose ambiguous reassignments. Extra matches to a credited mark
are duplicates. Impulses within a marked burst are other review items.

Compute eligibility from source channels, support, selection-relative
cell alignment, required flanks, duration and searched lengths. Keep
subthreshold marks eligible. Give both recall denominators, counts,
signed timing bias, median and p90 absolute errors by family, recording,
background and strength or duration. Use detected minus keyed frames
for signed error and show corresponding times. Report a missing or zero
denominator as unavailable with a reason.

For false alarms intersect method support with known negative regions
on each original channel. Sum eligible durations in channel-minutes,
accounting for hop size and overlapping support once per method.
Report counts and exposure alongside rates. Tabulate intentional,
ambiguous, unlabeled and duplicate candidates separately, retaining
their cost. Short clean runs give weak evidence about rare alarms.

### 5. Measure review and decide before release

Pilot a consistent review procedure on development selections. Hide
the answer key and policy identity, balance review order, and record
items examined, active seconds, follow-ups and stopping reason. Use
the same decision task, context and available views for both orders.
Inspect waveform and spectrogram evidence and trace selected candidates
to contextual excerpts. Record time per selection and by family.
Keep scan time, listening attempts and human review time distinct.
A missing presentation leaves audibility unresolved. Numerical scoring
requires no listening.

Before opening validation material, freeze one proposed policy per
comparison, required backgrounds and families, minimum independent
sessions, marks and negative exposure, numeric cost ceilings, allowed
per-family losses and minimum worthwhile gain. Use the development
pilot to set a review budget in active seconds per selection. Fix the
aggregation and required measures. Do not tune limits on validation data.

| Decision | Proposed acceptance rule on the same unseen recordings |
| --- | --- |
| General shortlist for 0.1 | Increase mean paired top-ten recall against **all** marks by at least the frozen positive margin at ten places. Keep full detections identical. |
| Targeted review | Increase top-ten recall of the requested event family in the stated scope by the declared margin, using identical detections and hints. |
| Sensitivity or coverage | Increase all-mark full recall in the target family by the declared margin. Preserve shortlist utility within its declared tolerance. |
| Grouping or specificity | Reduce measured review effort by the declared margin while preserving full and top-ten recall within their declared tolerances. |
| Every adoption | Meet the required coverage and all family limits on recall, false alarms, duplicates and localization, plus review-time and resource budgets. Check rare families individually. |

Compute recall per recording first. Average the paired differences
within each session, then give each independent session equal weight.
Show underlying counts, wins, losses and exceptions. A single long
recording could otherwise
dominate the decision. Keep natural defects separate from injections.
An improvement on targeted questions alone cannot qualify the default.

Report **adopt**, **retain** or **insufficient evidence** with each
criterion's measured value and limit. Keep revision 1 for mixed results,
missing authorization, inadequate coverage or unavailable required costs.
Carry an unresolved shortlist into release verification explicitly.
Further tuning after seeing validation results requires a fresh holdout.

## Risks / Trade-offs

- Family representation can displace a stronger second event → Inspect
  per-family losses and targeted cases under the same ten-place budget.
- A reviewer can remember a repeated passage → Balance order, separate
  repeat reviews and report possible carryover.
- A promising offline policy can require all records in memory → Check
  bounded selection before adoption. Family representatives and a
  bounded heap of remaining candidates suffice for the diversity trial.

## Migration Plan

Keep trial policies in evaluation until qualified. For an accepted
change, publish the chosen revision and effective priority or detector
settings consistently through Python, CLI and skill guidance. Preserve
source-bound detail, deterministic prefixes, exact omissions and the
checked excerpt handoff. Compare installed results to the frozen trial.
Document old and new behavior, tested conditions and limitations.
If verification fails, retain or restore the baseline policy and its
matching metadata. Never reinterpret old scan keys under a new revision.
