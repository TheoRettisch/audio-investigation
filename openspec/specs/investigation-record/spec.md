# investigation-record Specification

## Purpose

Let an analyst reconstruct what an investigation asked, what each
explanation predicted, which observations changed the assessment and
what remains uncertain when the record is used again.

## Requirements

### Requirement: Preserve the question and competing predictions

The toolkit SHALL support a record with a question, decision to inform,
requested depth, competing hypotheses and distinguishable predictions.
Identify each prediction's hypothesis, conditions and observable outcome.
Allow the question and predictions to be recorded before any observation.
Preserve the order of entry and whether relevant results were already
known when a prediction was made.

#### Scenario: Before examining a later marker

- **GIVEN** a 48 kHz recording and a question about a 10 ms interruption
- **WHEN** an analyst records predictions assuming common timing and no compensating edit
- **THEN** the record distinguishes a mute leaving a later marker in place from deleting 480 frames advancing it by 480 frames
- **AND** neither prediction counts as an observation or a conclusion

#### Scenario: An explanation follows the finding

- **WHEN** the analyst proposes a crop error after seeing the marker discrepancy
- **THEN** the record retains that prior knowledge and does not present the proposal as an independent prediction made before the measurement

### Requirement: Attribute selected findings to their actual scope

The toolkit SHALL accept selected findings from explicitly supplied
analysis, event, spectrum and comparison results. Derive values, units,
method and version, settings, source identities and interpretations,
ordered channels, absolute frame bounds, support and limitations from
the parent result. Retain the selected view and relevant transforms.
Reject inconsistent selectors, wrong bindings and unrequested views
without choosing another value.

#### Scenario: Channel order and silence

- **GIVEN** a measurement over [105600, 106080) with stored channels in order [2, 0], zero RMS on channel 2 and nonzero RMS on channel 0
- **WHEN** the caller selects RMS for source channel 2
- **THEN** the record carries zero linear FS on channel 2 over those 480 frames and preserves the reason for an absent finite dBFS value
- **AND** it gives no silence finding for channel 0 or the rest of the recording

#### Scenario: A derived comparison changes the interpretation

- **WHEN** a caller cites an aligned residual for one mapped pair
- **THEN** the record retains both sources, their selections, the ordered pair, comparison identity, original basis, applied timing and actual paired support
- **AND** an unavailable alignment cannot supply the residual from the unshifted pair

### Requirement: Distinguish missing evidence from invalid selection

The toolkit SHALL preserve a requested but explicitly unavailable
quantity as a gap with scope and reason. Retain measured zero as a
value. For preview omissions require matching detail where supported,
a fuller result or an explicit gap. Reject unresolved selectors without
inferring measurement failure or absence from omission.

#### Scenario: An aligned residual cannot be measured

- **WHEN** alignment was requested but the result explicitly withholds it for ambiguous timing
- **THEN** selecting the aligned residual records the timing gap without losing independent findings
- **AND** requesting that residual from an estimate-only result instead fails the update because alignment was never requested

#### Scenario: A scan omits a candidate

- **WHEN** a candidate key is absent from the supplied shortlist
- **THEN** the caller cannot cite a different candidate at the same rank or record absence of the defect from that omission
- **AND** an explicit gap may describe the missing detail without asserting that the scan found nothing

### Requirement: Cite the reported event even without a match

The toolkit SHALL resolve an event association by comparison, basis,
ordered pair, originating side, scan ID and candidate key. Require
both bound candidates for a measured displacement. Retain a reported
one-sided status, event, support and reason as a displacement gap.
Reject conflicting bindings. A possible partner or a missing preview
entry SHALL NOT establish an association.

#### Scenario: The other scan lacks context

- **WHEN** the caller selects the reported `unsupported` A impulse at frame 32 by its own scan and key
- **THEN** the record preserves that anchor, the search limitation and the missing displacement without requiring a B key
- **AND** an omitted example or a key from the wrong scan cannot establish that status

#### Scenario: Two counterparts are plausible

- **WHEN** a reported B event is `ambiguous` and lists possible partners
- **THEN** the record can cite its ambiguity without choosing a partner
- **AND** supplying a possible A key as a match fails, as does supplying only one identity for a measured match

### Requirement: Separate reports, observations and interpretations

The record SHALL distinguish imported measurements, attributed reports,
listening references, inferences and unresolved evidence gaps. Keep
conditions and coverage attached to their own observations. Free text,
a recording path, a prepared excerpt or a saved record alone SHALL NOT
create a toolkit measurement, listening judgment or verified cause.

#### Scenario: A listener describes a gap

- **WHEN** a user reports “the sound dropped out” and the only measurement is a run of zeros
- **THEN** the report retains its attribution, zeros remain a signal observation and the proposed playback failure remains an interpretation
- **AND** no model listening receipt is inferred

#### Scenario: The needed observation is missing

- **WHEN** timing ambiguity prevents locating a corresponding marker
- **THEN** the gap records what could not be measured and why
- **AND** it cannot be used as evidence that the marker did not move

### Requirement: Relate evidence to particular predictions

The toolkit SHALL let an analyst link an observation to one or more
predictions, recording the direction and reason for each assessment.
Distinguish support, contradiction and inconclusive evidence. Keep
contrary findings visible when the assessment changes. Do not assign
probabilities or infer confirmation from link counts.

#### Scenario: One finding bears on two alternatives

- **WHEN** an independently timed marker stays in place and the analyst assesses the mute and deletion predictions
- **THEN** the same observation can support the mute prediction and contradict simple deletion under their stated conditions
- **AND** a later conflicting marker remains visible with the earlier links and its own explanation

#### Scenario: An invalid control

- **WHEN** an observation identifies a failed timing control
- **THEN** the failure can explain an inconclusive assessment but cannot support or contradict a prediction that depends on the invalid timing

### Requirement: Preserve trial validity across assessments

For each trial and target observation the toolkit SHALL retain all
prediction, condition and criterion bindings, including unassessed uses.
Validate the complete set on update, export, load and reuse. Derive
validity per use from direct and indirect controls, evidence, outcomes
and reasons. Failed or unresolved controls SHALL block directional use
in dependent assessments and conclusions. Keep independent uses available.

#### Scenario: A failed control disappears from a proposed reassessment

- **GIVEN** a marker moved −480 frames but its required lead moved two frames instead of zero
- **WHEN** an exported record is reopened and an assessment cites only the marker to support deletion under the same conditions
- **THEN** the update fails even if the observation was relabeled, and the original invalid trial and control remain visible
- **AND** an inconclusive link retaining the trial and an independent zero count are still allowed

#### Scenario: Only one of two predictions has been assessed

- **GIVEN** mute and deletion use the same marker and both require a failed lead
- **WHEN** only mute is assessed and the record is saved and reopened
- **THEN** deletion remains unassessed with its own invalid trial binding and cannot gain support from the marker alone
- **AND** dropping a declared binding fails validation while a use with independent, satisfied requirements remains eligible

#### Scenario: A required control has no observation

- **WHEN** a required indirect control has an explicit evidence gap and none has failed
- **THEN** the trial remains unresolved with its reason and cannot support or contradict the prediction
- **AND** deleting the control reference or marking the trial valid without supporting evidence fails validation

### Requirement: Recover controlled observations across previews

The record SHALL validate and retain each supplied result's identity
and selector. Recover trial dependencies for the same prediction,
conditions and measurement across presentation changes, including
different comparison IDs caused by preview limits. Reject conflicting
evidence. Preserve distinct measurement settings and earlier history.

#### Scenario: A larger preview repeats a blocked marker

- **GIVEN** a failed lead and an unassessed deletion entry for the −480-frame marker in a comparison with limit 10
- **WHEN** a later assessment selects the same match from the other side using a comparison with limit 20 and a different ID
- **THEN** the record rejects marker-only support for deletion and retains the original trial
- **AND** an inconclusive citation can retain both results' provenance without counting the rerun as new evidence

### Requirement: Preserve each trial's input roles

The record SHALL bind each recording role to one source identity and
interpretation per trial across all targets and direct and indirect
controls. Preserve the role assignments and their uses on export.
Check consistency on update, load and reuse. Allow separately declared
roles for independent material and explicit gaps for missing evidence.

#### Scenario: An assessment borrows a different pair's lead

- **GIVEN** both marker and lead require the same reference and affected roles
- **WHEN** the marker uses A and B1 but a required control uses A and B2 with a different affected source identity
- **THEN** the record rejects the inconsistent trial even when both observations are individually valid
- **AND** a later update cannot rebind the affected role by using another source label

### Requirement: Retain revisions and the limits of a conclusion

A revision SHALL preserve prior entries, order and exact references.
Record what changed and why. Flag new evidence awaiting review. A
conclusion SHALL distinguish requested and achieved depth, including
an unresolved result. State the evidence, conditions, alternatives,
open questions and any useful next check.

#### Scenario: The fit originally used the suspected edit

- **WHEN** a new assessment uses an independent lead-in and supersedes the earlier assessment
- **THEN** both measurements, assumptions and interpretations remain recoverable with the reason for the change
- **AND** the original links still point to the earlier fit

#### Scenario: A conclusion predates new information

- **WHEN** an investigation seeking a mechanism locates a symptom and later acquires contrary evidence
- **THEN** the earlier conclusion remains scoped to localization and its original evidence
- **AND** the new material is identified as awaiting review until explicitly assessed

### Requirement: Scope a causal claim to the tested target

A claim of causal verification SHALL identify the target, distinguishing
prediction and direct evidence or controlled intervention testing it
under the stated conditions. The cited observation SHALL cover the target
of the claim.

#### Scenario: A reproduction explains only the control

- **WHEN** an analyst reproduces an interruption in a synthetic control but has no direct evidence or controlled test of the suspected cause in the supplied recording
- **THEN** the analyst can record the demonstrated mechanism for the control
- **AND** the reproduction alone cannot establish causal verification for the supplied recording

### Requirement: Exchange records explicitly through Python and the CLI

The installed Python API and thin CLI SHALL create, inspect, extend and
optionally export the same versioned local JSON record offline. Preserve
IDs, order, relationships and earlier revisions across both interfaces.
Reading a record SHALL require no original recordings and SHALL NOT
follow embedded paths, run analyses, retrieve other investigations or
create listening or persistent state.

#### Scenario: A portable round trip

- **WHEN** Python exports a record and the CLI inspects it from an unrelated directory while the recordings are unavailable
- **THEN** the same history, evidence limits and outstanding questions remain readable with source checks outstanding
- **AND** adding a new hypothesis and explicitly exporting to a fresh file preserves the original and allows Python to recover both versions

#### Scenario: An embedded reference points elsewhere

- **WHEN** a supplied record names another file or a listening checkpoint
- **THEN** inspection treats the reference as data and accesses only the record the caller supplied

### Requirement: Recheck each source before reusing evidence

Before combining prior recording evidence with new findings the toolkit
SHALL check each contributing source against explicitly supplied local
inputs. Verify bytes, interpretation, timeline, selection and applicable
pair or view binding. Identify missing or mismatched inputs and block
affected associations, including indirect citations. Preserve historical
entries and permit independent work. A successful identity check SHALL
NOT assert that an imported result was reproduced.

#### Scenario: The second recording changes

- **WHEN** A still matches but B is replaced at the same path and a new assessment relies on an earlier A/B finding
- **THEN** the association fails with B identified, even through an earlier assessment that cites the pair
- **AND** the history and separately checked A-only evidence remain usable

#### Scenario: The bytes match but the clock changes

- **WHEN** the same raw bytes are explicitly supplied at 44100 Hz for a finding recorded at 48000 Hz
- **THEN** reuse fails for an interpretation conflict even if all frame numbers still fit
- **AND** an identical recording explicitly relocated with the original interpretation can pass the check

### Requirement: Preserve the origin of a prepared variant

For prepared target and control uses the record SHALL preserve the
manifest and recipe identities, applicable plan, control and variant
identities, edit, source labels and relevant maps. Allow inspection
without external inputs. Reject new claims relying on a relationship
that cannot be validated in the current operation.

#### Scenario: Only the historical relationship is available

- **WHEN** an analyst opens and exports a saved trial without access to preparation validation
- **THEN** its preparation links survive inspection and export as history without opening referenced paths
- **AND** a new claim about what the mute removed fails even if the caller supplies a saved assertion of validation
- **AND** a separately checked measurement of the muted file alone remains usable

### Requirement: Reject inconsistent changes and protect saved records

The toolkit SHALL validate record versions, unique identities, references,
types and revision order before accepting a change. Reject invalid or
partial updates without mutating earlier state. Export only to a fresh
local destination after all necessary source checks and closes succeed.
Report actionable failures consistently through Python and the CLI.

#### Scenario: An assessment points to the wrong investigation

- **WHEN** a proposed update uses a stale parent revision or references a prediction outside this record
- **THEN** the update fails without changing the prior record or publishing any part of the update

#### Scenario: A record cannot be published

- **WHEN** a source fails its closing check or another writer has claimed the requested destination
- **THEN** the original and any other writer's file remain intact and no unfinished record survives
- **AND** the CLI exits nonzero with the error on stderr and no success output

### Requirement: Validate prepared interventions on record updates

The record SHALL accept a claim relying on a prepared intervention
only after validating its binding against an explicit manifest and
contributing sources. Check target and control uses on first citation
and every later use, including through assessments and conclusions.
Reject missing or conflicting inputs without publishing an update.
Preserve historical inspection and independent file measurements.

#### Scenario: A conclusion uses a prepared control indirectly

- **GIVEN** a verified trial whose timing control relies on a prepared variant
- **WHEN** the caller cites the report with the matching manifest, clean control, variant and any required parent recording
- **THEN** the record retains the validated relationship and the trial's input roles
- **AND** after reopening, a conclusion through that assessment succeeds with the matching inputs and no original report
- **AND** without the required manifest or clean control the same conclusion fails and the earlier assessment remains readable

#### Scenario: A different preparation yields identical bytes

- **WHEN** a caller supplies another manifest and clean control for the same muted bytes on citation or reuse
- **THEN** the record rejects the mismatched relationship even if the edit bounds and variant ID agree
- **AND** the saved history and independent file facts remain available
