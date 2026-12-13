# artifact-calibration Specification

## Purpose

Measure which events a scan finds, which reach a reviewer, and whether
a change helps on unfamiliar recordings at an acceptable review cost.

## Requirements

### Requirement: Reproduce a paired baseline

Offline evaluation SHALL support replaying revision 1 and comparing a
declared variant on the same selections and independent marks. Retain
source and derivative digests, interpretation, decoder, rate, channels,
absolute frame bounds, seed where applicable, versions, effective
settings, method revision, search support, summary and complete candidate
evidence. Reject inconsistent inputs before reporting comparative scores.

#### Scenario: Replay a saved scan

- **WHEN** the evaluator replays the baseline order on complete detail
- **THEN** the ordered candidate keys, total and omissions agree with the recorded summary
- **AND** a missing record or detail from a different selection invalidates the comparison

### Requirement: Protect controls and unseen recordings

Use only authorized material and keep recordings, keys and results in
private workspaces outside the checkout. Evaluation SHALL preserve
originals and verify injections against untouched counterparts. Group
all channels, crops, encodes, controls and derivatives by original
recording or shared capture session before tuning. Material used for
development SHALL NOT count as unseen validation.

#### Scenario: A derivative crosses the split

- **WHEN** a development crop and a proposed holdout encode share a session
- **THEN** the evaluator rejects the split even if their file digests differ
- **AND** a fresh injection seed on that session supplies development evidence only

#### Scenario: A copy changes outside a mark

- **WHEN** decoding the injected copy reveals a changed gain, frame grid or unrelated sample
- **THEN** the pair is excluded with a reason and the original remains available

### Requirement: Attribute matches to the right event

The evaluator SHALL match independently keyed marks one to one within
recording, source channel and family under declared tolerances. Maximize
the match count, then minimize summed absolute timing error with
deterministic ties. Flag coincidences in the untouched control before
crediting injections. Separate duplicate hits, other unmatched candidates
and independently verified real defects.

#### Scenario: Two nearby bursts compete for a hit

- **GIVEN** burst marks [100, 130) and [140, 170) on channel 2
- **WHEN** candidates on that channel span [110, 150), [100, 130) and [102, 128)
- **THEN** the exact candidate matches the first mark and the spanning one matches the second
- **AND** the third is a duplicate while an impulse inside either burst earns no burst credit

#### Scenario: A repeat predates the injection

- **WHEN** both adjacent witnesses match the key in the untouched scan as well as the injected scan
- **THEN** the coincidence remains visible and receives no automatic injection credit

### Requirement: Separate coverage, detection and review order

The evaluator SHALL score full detail and the global top ten independently
by recording and family. Report recall against eligible marks and all
marks, unsupported reasons, eligible misses, shortlist omissions,
duplicates and signed and absolute localization errors. Determine
eligibility from configured search support and mark geometry independently
of whether a candidate cleared a threshold.

#### Scenario: A longer search and a better order solve different problems

- **GIVEN** four marks comprising a found impulse, a found gap, a weak missed impulse and an unsearched 512-frame repeat
- **WHEN** only the gap reaches the ten places
- **THEN** full recall is 2/3 eligible and 2/4 overall, and shortlist recall is 1/3 and 1/4
- **AND** the found impulse is a shortlist omission, the weak one a detector miss and the repeat outside coverage

### Requirement: Compare review policies fairly

Ranking trials SHALL reuse identical full detections and a single
ten-place budget across channels. Compare baseline order with family
representation while preserving demotions, deterministic ties and
source evidence. Score priorities derived from a stated question
separately from general screening. No ranking policy SHALL use validation
labels to select, group or order candidates.

#### Scenario: One family would occupy every place

- **GIVEN** twelve gaps and a later impulse with equal context quality and no ambiguity
- **WHEN** the baseline and one-per-family policies rank the same records
- **THEN** the baseline returns ten gaps and the alternative returns nine gaps and the impulse
- **AND** all thirteen records remain available with the same measurements

#### Scenario: A targeted question supplies a channel and event type

- **WHEN** a trial prioritizes possible clicks on the named channel
- **THEN** it records the supplied hint and scores relevant marks against the same question under each policy
- **AND** targeted gains cannot substitute for general top-ten recall

### Requirement: Isolate changes to detection and grouping

The evaluator SHALL compare changes to grouping, sensitivity and search
lengths separately on fixed material with a common ranking policy.
Report gains and losses by background, strength or duration and family.
Grouping for review SHALL retain the source evidence for each member
and preserve distinct resolved events on each original channel.

#### Scenario: An attack produces several kinds of evidence

- **WHEN** several impulse candidates coincide with a burst and a separate peak follows a return to baseline
- **THEN** a grouped review reports its member keys and the later peak remains independently reviewable
- **AND** a single displayed representative cannot earn multiple shortlist matches

#### Scenario: A trial searches an additional length

- **WHEN** a 32-frame repeat becomes searchable while a 512-frame repeat remains outside the search
- **THEN** the first joins the eligible set, the second retains its exclusion reason and the all-mark denominator stays fixed

### Requirement: Measure false alarms and review effort separately

For each method the evaluator SHALL report false alarms on known negatives,
eligible clean channel-minutes and the resulting rate. Account separately
for intentional and ambiguous content, unlabeled passages and all review
items. Record actual review time and items examined under a common
procedure, identifying missing observations. Report scan time and peak
memory separately from review effort.

#### Scenario: Intentional attacks and limited clean exposure

- **WHEN** a method gives one alarm on each of two clean channels with 30 eligible seconds apiece and many intentional attacks elsewhere
- **THEN** two alarms across one channel-minute give two per channel-minute and the intentional candidates contribute to review load separately
- **AND** a method with zero eligible clean exposure has an unavailable rate

#### Scenario: Only the scanner was timed

- **WHEN** a comparison records ten candidates and scan duration without a timed review
- **THEN** actual review effort remains unmeasured and cannot satisfy a time budget

### Requirement: Qualify changes on held-out evidence

Before validation the comparison SHALL fix the baseline, variant, target
improvement, required coverage, per-family tolerances and review budget.
Adoption requires the specified gain on unseen real recordings and all
limits met. A general ranking change SHALL improve top-ten recall with
unchanged full detections. Report the shortlist outcome separately from
other experiments. Preserve the baseline for insufficient or mixed evidence.

#### Scenario: A different review order meets the frozen limits

- **GIVEN** a trial requiring a five percentage point gain in top-ten recall and at most 90 active review seconds per selection
- **WHEN** the same detections on unseen recordings yield a six percentage point gain, every review takes at most 85 seconds and all coverage and family limits pass
- **THEN** the report qualifies the ranking policy and attributes the gain to review order alone

#### Scenario: A gain comes at excessive cost

- **WHEN** overall held-out recall improves but review time exceeds its limit or a protected family falls below its agreed floor
- **THEN** the decision retains the baseline and identifies the failed criterion
- **AND** tuning in response requires a fresh holdout for another validation

#### Scenario: Only development evidence is available

- **WHEN** a policy surfaces more marked events on two synthetic seeds without an authorized real holdout
- **THEN** the report records the gain as provisional and leaves the release shortlist question unresolved
