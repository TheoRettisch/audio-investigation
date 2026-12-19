# Spec Delta

## Purpose

Compare recorded predictions with observations under explicit conditions
so an analyst can see which results agree, which conflict and which
questions the evidence cannot resolve.

## ADDED Requirements

### Requirement: Check a saved plan or a recorded prediction directly

The toolkit SHALL support verification from a supplied experiment plan
or directly from an investigation record without requiring a plan. Bind
each check to the chosen document, hypothesis, prediction, condition,
method and criterion. Preserve prior knowledge and when the criterion
was defined. Distinguish later interpretations from recorded limits.
Never infer a numerical threshold from prose or a measured outcome.

#### Scenario: An existing plan already specifies the tolerance

- **WHEN** a caller supplies a plan with a required interval of 479 through 481 frames
- **THEN** the check retains that interval, its units, measurement method, trial conditions and plan identity
- **AND** an attempt to substitute a more permissive limit under the same plan fails

#### Scenario: Direct evidence predates a formal experiment

- **WHEN** an analyst checks a recorded prediction against a later observation without creating an experiment plan
- **THEN** the report identifies the prediction revision and the observation and preserves their order
- **AND** a numerical criterion first supplied after the observation is labeled retrospective even if it is met

#### Scenario: A standalone plan uses new results

- **WHEN** a plan contains its own predictions and the caller supplies the requested measurements and sources
- **THEN** the toolkit evaluates the checks without requiring an investigation record or a generated stimulus

### Requirement: Keep prediction history stable across revisions

For a plan citing a saved investigation the toolkit SHALL verify the
exact referenced snapshot before associating later entries from a
supplied record. Accept a matching history extended with new evidence.
Preserve the prediction as originally cited and identify later revisions.
Reject a conflicting history even when the visible IDs agree.

#### Scenario: New evidence follows the plan

- **GIVEN** a plan linked to revision 2 and a supplied revision 4 that retains revision 2 unchanged
- **WHEN** a check cites the original prediction and an observation entered in revision 3
- **THEN** the check uses the revision 2 prediction even if revision 4 revised it
- **AND** the report identifies the newer statement without silently changing the tested prediction

#### Scenario: A different branch reuses the same IDs

- **WHEN** the history through the linked revision has different contents under the same record and prediction IDs
- **THEN** the association fails without producing or saving a result for the conflicting history

### Requirement: Attribute every observation to its measured scope

The toolkit SHALL use selected toolkit findings and recorded observations
with their original provenance. Before reuse check the contributing
sources, interpretation, channel order, bounds, method, units, timing
basis, transforms and usable support. Bind prepared variants to their
actual files and control. A recipe, proposed outcome or manifest SHALL
NOT stand in for a measurement of the predicted effect.

#### Scenario: The alignment concealed the change

- **WHEN** a check requires an unadjusted pair but a supplied residual comes from a fit over the suspected edit
- **THEN** the toolkit rejects the incompatible binding and identifies the basis conflict
- **AND** it does not transfer the fitted value to the original pair

#### Scenario: A cropped measurement misses the final frame

- **WHEN** the correctly identified result reports usable coverage ending one frame before the required stop
- **THEN** the check is inconclusive with the missing extent identified even if the available samples meet the target

#### Scenario: A prepared variant is replaced

- **WHEN** the path for the longer mute now contains another recording with the same duration
- **THEN** the changed identity blocks its association even when the manifest still gives the expected edit bounds
- **AND** the original report remains readable and a separate check on unchanged material can proceed

### Requirement: Evaluate required controls before using a result

The toolkit SHALL evaluate numerical controls against their own declared
criteria and coverage. Identify which checks depend on each control.
A failed control invalidates those trials. An absent, unsupported or
uncertain control leaves their validity unresolved. Neither supplies
directional evidence. Preserve control findings and any independent
checks. Retain the attribution of qualitative validity judgments.

#### Scenario: An unstable lead-in

- **WHEN** an unchanged timing control requires zero shift and the measured lead-in moves by two frames
- **THEN** the marker comparison is inconclusive because the timing control failed, even if the marker matches one prediction
- **AND** a separate zero count that does not require that control remains eligible

#### Scenario: A control was never measured

- **WHEN** the target is silent and no observation establishes the required active baseline
- **THEN** the report distinguishes the missing control from a measured failed control and withholds a claim of suppression

### Requirement: Compare numerical observations against explicit limits

For a valid check the toolkit SHALL compare the full supported observation
interval with the declared inclusive limits in matching units. Report
the criterion met for containment, contradicted for disjoint intervals
and inconclusive for partial overlap or unknown required uncertainty.
Preserve the observed value, uncertainty basis, limits and reason. Compare
before display rounding. Keep measured zero distinct from a missing result.

#### Scenario: A tolerance boundary is inclusive

- **GIVEN** a required shift of 480 ± 1 frames
- **WHEN** usable measurement intervals are [479, 481], [481, 482] and [482, 482] frames in independent trials
- **THEN** the results are met, inconclusive and contradicted respectively
- **AND** no shortened interval or rounded midpoint replaces the measured support

#### Scenario: An observation is unavailable

- **WHEN** an event is missing from a shortlist, a logarithmic value is undefined or the timing reference is ambiguous
- **THEN** no zero or negative detection is inferred from that absence
- **AND** an independently measured linear zero can still meet an exact zero criterion

### Requirement: Preserve separate results and analyst judgment

The toolkit SHALL account for each selected check, prediction and trial,
including unmet prerequisites, conflicting outcomes and qualitative
questions. Evaluate shared evidence separately against competing
predictions. Keep untested scope visible. Leave qualitative assessment,
confidence and causal conclusions to the analyst. Do not rank causes,
vote across trials or assign probabilities from scores or counts.

#### Scenario: A marker distinguishes two explanations

- **WHEN** a valid check on a 48 kHz pair finds an exact shift of −480 frames against predictions of zero for muting and −480 for deletion
- **THEN** that observation meets the deletion criterion and contradicts the mute criterion under the stated assumptions
- **AND** neither result automatically establishes which device or operation caused the interruption

#### Scenario: A longer mute has a cost

- **WHEN** a longer mute meets the peak limit but violates a required programme preservation limit and presentation is unavailable
- **THEN** the report retains both numerical results and the unanswered listening question
- **AND** it issues no overall verdict that the problem is fixed

### Requirement: Distinguish reanalysis from a fresh check

On amendment the toolkit SHALL retain the previous report identity,
changed method or criteria, rationale and contrary outcomes. Identify
material used to develop the revision and the declared basis for any
independence claim. Distinguish known reuse, documented fresh material
and unknown provenance. A changed path, transformation or new measurement
of the same material SHALL NOT by itself count as fresh confirmation.

#### Scenario: A revised timing reference reverses the result

- **WHEN** the analyst replaces a fit over the edit with an independent lead-in and reruns the same pair
- **THEN** the new report preserves the original conflicting result and marks the rerun as reanalysis
- **AND** a subsequent trial on material reserved from method selection retains its own outcome even when it contradicts the revision

#### Scenario: A renamed crop shares its parent

- **WHEN** a newly exported crop has a different file digest but records the same passage used to choose a threshold
- **THEN** the check exposes the shared source and cannot present the crop as an independent trial

### Requirement: Exchange reports through Python and the CLI offline

The installed interfaces SHALL return equivalent strict JSON results
and optionally export a versioned report to a fresh local path after
all required source checks and closes succeed. Inspection SHALL access
only the supplied report. Preserve prior documents and listening state.
Distinguish a completed inconclusive check from a malformed request,
misbound input, resource failure or failed publication.

#### Scenario: Review an earlier conflict

- **WHEN** Python exports a report with conflicting trials and the CLI inspects it elsewhere with no recordings available
- **THEN** the history, observed values, criteria, reasons, source references and outstanding questions remain readable as historical evidence
- **AND** no measurement, current source match or new hearing is credited

#### Scenario: A trial cannot decide

- **WHEN** valid inputs establish insufficient coverage
- **THEN** the CLI exits zero with the same inconclusive result and coverage reason as Python

#### Scenario: Publication fails late

- **WHEN** a source fails its closing check or another writer claims the destination
- **THEN** the CLI exits nonzero with the error on stderr, no success output and no partial report
- **AND** original files and the other writer's output are unchanged
