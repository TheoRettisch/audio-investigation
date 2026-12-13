# Artifact validation for release 0.1

**Frozen 13 December 2026, before holdout access.** This plan fixes the
two [development choices](detector-trials.md#development-choices).
Validation is outstanding. Keep revision 1 in use. These are prospective
engineering limits for screening, with no claim about audibility.

## Comparisons

Use [revision 1](artifact-calibration.md#replay-revision-1) at
`543520b8d6068f3c3ae076dafbbdff22c69d9f6d` as A. Keep 18 dB transients,
20 dB attenuation, a one-cell minimum zero run, 64/128/256-frame repeats,
no counter and class order. Use the [corrected evaluator](#evaluation-corrections-on-13-december-2026)
for A, B and C. Allow **ten places total** across channels. Compare each
proposal with A on the same selections, controls and injected copies.

| Proposal | Only change from A | Required mean paired gain |
| --- | --- | --- |
| B · General shortlist (`family_first`) | Reorder the same complete clean and marked detail. Within each demotion tier take the first member of each family in baseline order, then fill in baseline order. | **≥5 percentage points** in top-ten recall of all injections |
| C · Repeat coverage (`repeat-both`) | Rescan both copies with 32/64/128/256/512 frames in class order. | **≥20 percentage points** in full recall of all repeat injections |

Each margin corresponds to one additional match per recording on average
with equal session weights.
B requires identical scan IDs, full records and full assignments. C must
retain every prior full match, including the three existing lengths, and
find new exact witnesses at **each** added length in at least two sessions.
Keep hints, percentiles, grouping and sensitivity trials out of validation.
Neither comparison tests B and C together.

### Evaluation corrections on 13 December 2026

Use `evaluation/` at **`4ab6177d16ce0acf28724010d6409804d7c037de`**.
This commit supersedes the earlier evaluation reference `46fb3f1` and
includes the numerical checker. The corrections and accounting rules
below precede holdout access and preserve all numerical limits frozen
at `c2d3b8f`. The file identifiers below are Git blob IDs.

- `inventory.py` (`ccbaf6cf467c`) requires aliases of one SHA-256 digest
  to share a recording and session. `criteria.py` (`92e5bb7bc036`) rejects
  repeated source digests in the selected roster. Select each original
  and each digest at most once, even under different file IDs. Keep
  related takes in one session across the entire split history.
- `score.py` (`fc74fc195901`) counts every candidate on eligible known
  negatives as a false alarm in the untouched scan, including unflanked
  zero runs and ambiguous repeats. Recompute scores from verified scan
  detail when using earlier trials.

Before obtaining or opening audio, record permission for source access,
paired copies and concealed review. A metadata reservation alone grants
no such access. Save the plan and inventory digests, fixed roster,
scanner, evaluator and validation runner revisions privately. Keep the
development commands closed to the holdout.

## Coverage before a decision

1. Reserve the complete roster by [provenance](artifact-calibration.md#reserve-source-groups-before-tuning)
   before opening audio. Require authorization for the study, lossless
   originals and **at least four independent unseen real sessions**.
   Include both microphone and digital captures. Across the selections
   require speech, acoustic instruments, percussion, dense music, quiet,
   intentional silence, fades and sharp attacks at least once each.
   Report gaps by capture path. Multiple takes from one session count once.
   Document intentional silence within the selected frames and channels
   of an original. Quiet audio, padding and injected zero runs cannot
   establish intent.
2. Fix one selection per original, the channels, seeds, control labels,
   independent unmarked draws and injection keys before scanning. Preserve
   source coordinates and [verify both decoded copies](artifact-calibration.md#prepare-a-development-pair).
   Use the same 20 marks below across A, B and C (**80 minimum** across
   the study). Spread them across channels where available. Include
   weak and masked attacks, selection edges and read seams. Keep a zero
   run at a selection edge separate from two-sided gaps. Reserve at
   least one unmarked draw per selection.
3. Require at least **16 eligible marks per recording** under A, including
   every family and each original repeat length. C must also cover both
   added lengths. Require more than ten marked-scan candidates spanning
   at least two families under A in at least two sessions. Keep shorter
   lists in the analysis. Never select replacements based on scan results.
4. Require **≥1 eligible clean channel-minute per family per method**
   pooled from at least two sessions. Bind independent evidence for
   each negative interval to the source digest, original channel and
   half-open frame bounds. Exclude intentional, ambiguous and unlabeled
   material and known defects from [negative exposure](#alarm-and-duplicate-accounting).
   Report defects separately. Neither an unmarked draw nor a scan with
   no hits establishes a negative label.
   This minimum supports a paired check only. Rare alarm rates remain uncertain.

| Family | Injections per recording | Maximum absolute error on each credited match |
| --- | --- | --- |
| Impulse | 4, both signs at two strengths | 0 frames at anchor |
| Step | 2, opposite signs | 0 frames at anchor |
| Gap | 2 | 0 frames at either edge |
| Unflanked zero run | 1 | 0 frames at either edge |
| Attenuation | 2 | 2 ms per edge |
| Burst | 2 | 5 ms per edge and positive overlap |
| Ringing | 2 | 5 ms at onset and one reported resolution width |
| Repeat | 5, one nonperiodic pair per length | 0 frames on both witnesses |

## Scoring and family limits

Use the [two-stage scorer](artifact-calibration.md#score-the-search-and-shortlist-separately)
with the full control veto and independent one-to-one matching in the
global ten. Use **all keyed marks** in the relevant family or selection
as the recall denominator, including exclusions, misses and withheld
matches. Report eligible recall separately. B's primary denominator is
all 20 marks per recording. C's is all five repeats for both methods,
including the two lengths outside A's search. Check retention by mark
identity so a new match cannot conceal a lost one.

Apply the table's timing limits to proposed full and visible matches
after scoring. A badly localized overlapping burst fails the limit even
when it earned credit. Report no matches as unavailable for timing.

For each recall measure subtract A from the proposal **per recording**.
Average differences within session, then average the session means with
equal weight. Compare unrounded values. Show counts, exclusions, gains,
losses, ties and exceptions by recording, session and family. Require
no session to lose on the primary measure and at least two to improve.

Apply the family limits separately to all eight families, including rare
ones. A gain in one family cannot offset a failed limit in another.
For C also require a mean paired change of at least −5 percentage points
in overall top-ten recall.

| Measure | Inclusive limit for B and C relative to A |
| --- | --- |
| Full recall of all marks in the family | No loss of any previously matched mark |
| Top-ten recall of all marks in the family | Mean paired change ≥−5 percentage points |
| Clean alarms, full and top ten separately | Increase ≤0 alarms per eligible channel-minute, using total count divided by total exposure for each method |
| Duplicate hits, full and top ten separately | Increase ≤0 in total duplicate count |
| Localization | No credited match outside the table limits |

### Alarm and duplicate accounting

For each family and method, intersect the untouched scan's supported
anchors with independently labeled `negative` intervals on each original
channel. Count one hop per tested cell. Count overlapping support only
once per channel, including overlaps between repeat lengths. Divide each
recording's eligible channel-frames by its source rate and by 60, then
sum across recordings. Only sessions contributing positive exposure
count toward the minimum. Zero exposure leaves the rate unavailable.

For each policy, count alarms in the untouched scan's full detail and
global top ten separately. Use the candidate anchor, or the first
interior cell for attenuation. Divide each stage's total alarms by the
same pooled exposure for that method. Session weighting applies only
to recall differences.

An interval labeled `ambiguous` by an independent annotator supplies
no alarms. A repeat flagged as ambiguous by the detector on eligible
negative time counts once as an alarm at each stage where it appears.
The [detector uncertainty counts](artifact-calibration.md#score-the-search-and-shortlist-separately)
in `detector_ambiguous_by_kind` are subsets of `by_kind`. Never add them
to the totals or subtract them from alarms.

Count duplicate hits on the marked copy after each stage's assignment.
If an extra hit fits several credited marks, count it once against the
closest one by summed absolute timing error, breaking ties by mark index.
Keep withheld coincidences and other unmatched candidates separate.
Compare total duplicate counts per family and stage across the roster.

## Review and resource budgets

Use one model and interface for timed visual review as in the
[concealed pilot](artifact-calibration.md#time-a-concealed-visual-review).
Freeze the reviewer configuration and concealed assignment before scanning.
Randomize recording order once. Privately permute A, B and C into X, Y
and Z. Assign successive recordings XYZ, ZYX, YZX, XZY, ZXY, YXZ and
cycle. Review the first packet of every recording before moving to the
second pass, then the third. Use A's measured review once for both comparisons.
Keep keys and policy identities concealed until all responses are sealed.
Record recognition and possible carryover.

Show both common views with 20 ms of context per side. Describe the
change and request a measurement if unclear. **Review every visible item**
on each marked selection, stopping at ten or exhaustion. Time each decision
from presentation through response on a monotonic clock, including tool
latency. Exclude preparation, breaks and later follow-ups. Record positive
seconds, item keys, decisions, requests and stopping reason. Report items,
seconds and follow-ups by packet and family. Join by trial digest, marked
scan ID, policy and ordered keys. Empty, missing, partial or untimed packets
leave that comparison incomplete. Neither scan time nor card counts can
replace a clock observation. Even identical lists require separate
packets for A, B and C. Both comparisons require the baseline review.

Allow **≤90 active seconds per selection per policy**, including A.
Sum the observed item times within each packet. A complete packet over
budget fails the limit. Stopping early leaves missing evidence. The
pilot took 43.294 seconds for 12 model decisions. The ceiling allows an
average of nine seconds per item on a full list. Human review time and
listening remain separate and unmeasured unless independently observed.

Use the same WSL host, environment and thread settings. Alternate A-first
and C-first by recording. For each clean and marked worker allow **≤30 s**
through detail publication and **≤131072 KiB** peak RSS including imports.
For C also require the sum of both worker times per recording to be
**≤1.5 times** A's sum. B shares A's scans. Count those workers once in
study totals. Report offline replay cost and private storage separately.
Installed bounded storage still needs release verification.

## Decision

Keep the plan digest, dated inventory, versions, selections, keys, scan
evidence, raw times and reports outside the checkout. Run once. List
each measured value, limit and reason independently for B and C.

After verifying provenance, labels, interventions, scan detail and
concealed review bindings, use [`check_limits`](../../evaluation/criteria.py)
for the numerical decision. Pass the proposal name, the fixed list of
selected inventory rows and scores indexed by recording then policy
(`class_order`, `family_first`, `repeat-both`). Use the [scored orders](../../evaluation/ranking.py)
with each packet's [review summary](../../evaluation/review.py) in
`review`. Leave unobserved reviews missing. Never shrink the roster
to the available reports. The checker reads no recordings and cannot
establish authorization or verify the source of a score.

- **Insufficient evidence** if authorization, pairing, verification,
  coverage or any required observation is missing. Identify the shortfall.
- **Retain** if evidence is complete and any limit fails, including
  mixed session results or an over-budget pass.
- **Adopt** only for a complete comparison passing every limit. Report
  the general shortlist separately. If both qualify, prioritize B for the
  default and report C only under class order. Combining them requires
  independent validation.

The first two outcomes keep revision 1 for the affected choice. Tuning
after access requires a new plan and fresh unseen sessions. Keep an
unresolved general shortlist explicit in release verification.

Exercise the decision on simulated reports without any study files.

```bash
~/.venvs/audio-investigation/bin/python -B -m unittest evaluation.test_calibration.Acceptance
```
