# Spec Delta

## ADDED Requirements

### Requirement: Check the reservation before accessing holdout audio

The evaluator SHALL check readiness from metadata alone. Before acquiring,
hashing or decoding reserved audio it SHALL require documented permission
for the planned use, an independent unseen roster of lossless sources,
the complete split history, evidence for the required conditions and
planned negative intervals, and a frozen plan identifying the scanner,
corrected evaluator and accounting rules. Report unmet prerequisites
and leave the holdout closed.

#### Scenario: Permission covers inventory only

- **WHEN** a reservation supplies published digests and permission to inspect metadata only
- **THEN** the report identifies missing study authorization without fetching or reading any recording
- **AND** neither comparison qualifies

#### Scenario: Two reserved entries have the same digest

- **WHEN** aliases disagree on the original or session, or both enter the selected roster
- **THEN** validation stops before source access even if the file names differ
- **AND** consistent aliases in the inventory can supply only one selection

### Requirement: Substantiate control labels independently

The evaluator SHALL bind independent evidence for intentional silence and
negative intervals to the selected source, channel and absolute half-open
frames before scanning. Only supported negative time on the untouched
copy SHALL supply exposure. Count overlapping support once per channel,
family and method. Count every candidate there as an alarm at each stage
where it appears. Report detector uncertainty as a subset of the counts.

#### Scenario: A selection contains deliberate silence

- **WHEN** a source record documents a deliberate pause within a selected channel
- **THEN** the pause supplies intentional-silence coverage and no negative exposure
- **AND** quiet passages, injected zeros and unflagged draws alone establish neither intent nor a negative label

#### Scenario: Uncertainty and control labels differ

- **WHEN** an ambiguous repeat appears in full detail on a known negative but misses the global ten
- **THEN** it contributes one full alarm and zero visible alarms against the same eligible time
- **AND** an independently ambiguous region supplies neither alarms nor exposure

### Requirement: Isolate a single validation run

Only a dedicated holdout path SHALL execute the frozen comparisons.
Development preparation, measurement and replay SHALL reject holdout
inputs. Bind the run to the fixed roster, versions, selections, controls,
draws, keys and reviewer assignment. Verify decoded pairs and full scan
evidence before use. Preserve opened groups and completed observations
across interruptions. Never replace a selection based on results.

#### Scenario: A reserved pair reaches a development command

- **WHEN** a development scan or replay receives a holdout manifest
- **THEN** it refuses before reading either audio copy or using the pair for tuning

#### Scenario: The two changes share a baseline

- **WHEN** the validation run compares family-first ranking and expanded repeat coverage
- **THEN** ranking reuses both baseline scans, all records and full assignments
- **AND** only the repeat comparison rescans both copies with the two added lengths in class order
- **AND** a different selection, changed key or incomplete detail invalidates the affected comparison

#### Scenario: A scan finishes before an interruption

- **WHEN** work resumes with matching frozen inputs and a verified completed scan
- **THEN** the evaluator reuses that scan and its original cost
- **AND** an unverifiable observation remains missing and the opened session cannot enter a fresh unseen roster

### Requirement: Bind concealed reviews to the visible candidates

Validation SHALL follow a concealed, counterbalanced assignment fixed
before scanning. Review every visible marked candidate in order with
common views and one fixed model and interface. Measure each decision
on a monotonic clock. Keep keys, scores and policy identities private
until responses are sealed. Verify the trial digest, marked scan ID,
policy and ordered candidate keys for each packet before crediting time.

#### Scenario: Two policies produce the same visible keys

- **WHEN** baseline and family-first packets show the same candidates in the same order
- **THEN** each requires its own observed decisions and positive times
- **AND** only the single baseline review is shared across the two comparisons

#### Scenario: A reviewer stops at the pilot limit

- **WHEN** the reviewer times three decisions for a packet of ten
- **THEN** the report retains the observed effort and marks the packet incomplete
- **AND** extrapolation or scan time cannot supply the remaining decisions

### Requirement: Report separate paired validation decisions

The evaluator SHALL compare each proposal with the shared baseline on
the entire frozen roster using the predeclared limits and aggregation.
Report paired counts and differences by recording, session and family,
with the observed value or shortfall, limit and reason for each decision.
Missing required evidence SHALL take precedence over failed limits.
Qualification of either policy SHALL NOT qualify their combination.

#### Scenario: Only the expanded search lacks evidence

- **WHEN** the repeat comparison lacks one timed packet and the ranking comparison is complete
- **THEN** the repeat decision is insufficient evidence without dropping that recording
- **AND** the ranking decision still uses every recording and all its own limits

#### Scenario: A complete comparison exceeds its review budget

- **WHEN** one complete packet exceeds the frozen ceiling despite a passing mean gain
- **THEN** the decision retains the baseline for that comparison and reports the measured excess
