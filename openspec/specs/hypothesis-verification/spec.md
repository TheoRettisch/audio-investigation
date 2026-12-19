# hypothesis-verification Specification

## Purpose

Compare recorded predictions with observations under explicit conditions
so an analyst can see which results agree, which conflict and which
questions the evidence cannot resolve.

## Requirements

### Requirement: Check a saved plan or a recorded prediction directly

The toolkit SHALL support verification from a supplied experiment plan
or directly from an investigation record without requiring a plan. Bind
each check to the chosen document, hypothesis, prediction, condition,
method and criterion. Preserve prior knowledge and when the criterion
was defined. Distinguish later interpretations from recorded limits.
Never infer a numerical threshold from prose or a measured outcome.

#### Scenario: The plan supplies competing criteria on a shared check

- **WHEN** a caller selects the marker check with exact zero and −480-frame criteria and a required common lead
- **THEN** the verifier consumes both criteria and the lead's distinct scope and limit from the plan without restating them
- **AND** neither selecting a subset nor supplying a replacement criterion can remove the required lead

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

### Requirement: Check the entire selection before evaluation

The verifier SHALL resolve equivalent prediction checks from the full
declarations before filtering by check ID. Reject a partial set even
when equivalence emerges only after resolving input aliases. Preserve
each selected check's criteria and all prerequisites in the expected
trial membership. Keep unrelated exclusions explicit.

#### Scenario: An excluded check uses the same marker

- **GIVEN** separate mute and deletion checks on the same measurement under the same conditions, both requiring the lead
- **WHEN** a caller requests only the mute check
- **THEN** the request fails identifying the missing deletion check before publishing a report
- **AND** selecting both while omitting an independent check retains both rows and their lead even if only mute is later assessed

### Requirement: Use the same declarations for direct and planned checks

The verifier SHALL accept the experiment plan's criterion and control
format for direct checks. Validate limits, method, units, timing basis,
support and dependencies consistently. Preserve prior knowledge for
each prediction, method and criterion. Keep qualitative outcomes for
attributed review.

#### Scenario: A direct check follows a planned test

- **WHEN** a caller supplies the same criteria and evidence directly against the same recorded predictions
- **THEN** the numerical outcomes agree and the report distinguishes separately supplied criteria from those bound to a plan
- **AND** a missing required dependency fails validation on either route
- **AND** reusing a recorded trial directly cannot discard a required control by renaming the target observation

#### Scenario: A direct retry requests more event examples

- **GIVEN** a failed timing control on a recorded marker measured at preview limit 10
- **WHEN** a direct check uses the identical marker at limit 20 with a new comparison ID
- **THEN** supplying the same control retains the invalid trial and omitting it fails validation
- **AND** using the second preview as an independent control for the first fails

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

### Requirement: Bind each recording role once per trial

For planned and direct checks the verifier SHALL resolve each required
recording role consistently across all targets and transitive controls
of a trial. Check each observation against its ordered inputs, shared
origins and declared scope. Preserve the resolved assignments in reports
and cited record entries. Reject conflicting bindings before evaluation.
Keep explicit gaps distinct from conflicts.

#### Scenario: A different comparison has a passing lead

- **GIVEN** A/B1 has a −480-frame marker and +2-frame lead while A/B2 has a zero-shift lead
- **WHEN** a request combines the A/B1 marker with the A/B2 lead for the same reference and affected roles
- **THEN** the verifier identifies the conflicting affected role and publishes no report even if both comparisons pass individual source checks
- **AND** using the actual A/B1 lead produces an invalid trial with the measured marker still visible

#### Scenario: A separate recording is intentional

- **WHEN** a trial declares a distinct baseline role and a different trial supplies another pair for the same role names
- **THEN** the separate baseline and the second trial are eligible under their own bindings without changing the first pair

### Requirement: Verify prepared relationships on citation and reuse

For each claim relying on a prepared intervention the toolkit SHALL
validate an explicitly supplied manifest, the clean control, variant
and applicable source mappings. Preserve the binding for both target
and control uses in the report and cited trial entries. Recheck it on
citation and subsequent use, including indirect use. Reject missing
or incompatible inputs without publishing a dependent result. Keep
historical inspection and independent file measurements available.

#### Scenario: Another control yields identical muted bytes

- **GIVEN** a report attributes programme loss to a mute of one clean control
- **WHEN** a caller supplies a manifest and control for another preparation that produced an identical muted file
- **THEN** the association fails even if the variant ID and edit bounds agree
- **AND** the correctly bound files may move together without changing the relationship

### Requirement: Identify the clock of an event displacement

The toolkit SHALL use signed elapsed A seconds for matched event
displacement. For frame criteria on drift-corrected or unequal-rate
pairs require an explicit native A or B domain, even if both nominal
rates match under drift. Convert the value and its uncertainty to that
domain before comparison. Retain the exact time ratio, applied map and
both source anchors. Keep association tolerance independent of limits.

#### Scenario: An exact marker displacement on drifting clocks

- **GIVEN** 48 kHz sources, exact B row = 0.5 + 1.00005 times A row and exact matched digital anchors at A 470000 and B 470048
- **WHEN** a valid trial tests an exact +24-frame criterion in each domain
- **THEN** B meets the criterion and A contradicts it at 24 / 1.00005 frames, with displacement 24 / (48000 × 1.00005) seconds on A
- **AND** omitting the frame domain fails the request without a numerical verdict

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

### Requirement: Preserve the validity of cited verification rows

The toolkit SHALL validate the cited report and row. Import all rows
for its trial and target together, preserving each prediction, condition,
criterion, prerequisite chain, evidence links, reasons, validity and
outcome. Reject incomplete or conflicting citations. Write only requested
assessments. Invalid or unresolved uses and inconclusive results permit
only inconclusive links.

#### Scenario: The marker agrees but the lead fails

- **WHEN** a caller cites the marker row from a report where the required lead failed and another prerequisite was unresolved
- **THEN** the trial remains invalid with both reasons and the measured marker after record export and reopening without the report
- **AND** a fingerprint alone, a missing control binding or an attempt to support deletion from that row fails the update without partial changes

#### Scenario: The analyst cites only the mute row

- **GIVEN** the same −480-frame observation tests mute and deletion in one trial and both criteria require a lead that failed
- **WHEN** an analyst cites just the mute row and reopens the record without the report
- **THEN** the unassessed deletion entry retains its own criterion and failed lead, preventing marker-only support or a direct retry omitting that control
- **AND** an incomplete set of observation or prerequisite bindings or a changed trial role rejects the entire citation
- **AND** another criterion with independent satisfied requirements retains its own validity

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

### Requirement: Apply record selection rules to predictions and controls

The verifier SHALL reject invalid or misbound selectors and unrequested
views. Treat explicitly unavailable requested findings and declared
gaps as inconclusive with reasons. Require matching detail where
supported, a fuller result or an explicit gap for an omitted preview
item. A measured zero remains eligible for evaluation.

#### Scenario: The requested basis is missing

- **WHEN** the requested alignment was withheld for ambiguous timing
- **THEN** the aligned residual yields an inconclusive row with the timing reason, while an independent linear zero can meet an exact criterion despite an undefined logarithmic value
- **AND** selecting that residual from an estimate-only result fails the request

#### Scenario: The lead is present on only one side

- **WHEN** the lead's reported association is `unsupported` and the caller identifies the originating side, scan and event within the requested comparison, pair and basis
- **THEN** the control retains the reported reason as a displacement gap, its validity remains unresolved and the dependent prediction is inconclusive
- **AND** a claimed displacement using a guessed counterpart fails validation

#### Scenario: A shortlist omits a candidate

- **WHEN** the supplied preview lacks the selected candidate and the caller supplies neither further evidence nor an explicit gap
- **THEN** selection fails with guidance and no negative detection or unavailable measurement is inferred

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
