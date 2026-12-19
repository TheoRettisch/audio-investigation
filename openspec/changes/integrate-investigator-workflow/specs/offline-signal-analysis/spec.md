# Spec Delta

## ADDED Requirements

### Requirement: Compose installed investigation operations across interfaces

The installed Python and CLI operations SHALL exchange records, plans,
generated material with manifests, comparison results and verification
reports through their public formats. Preserve the selected prediction
revision, evidence identities, control relationships, settings, source
maps and per-check outcomes across interfaces. Support both direct and
planned checks without a project, Codex or a running service.

#### Scenario: Check an earlier plan with later evidence

- **GIVEN** a Python record with distinguishing marker predictions and a CLI plan citing it
- **WHEN** a caller generates variants, measures them separately, appends selected observations in Python and checks the plan against the extended record through the CLI
- **THEN** the report binds the original predictions to the later observations, actual control and variant identities and measured displacements
- **AND** Python can inspect the saved report with the same contrary findings and reasons without reopening the audio

#### Scenario: Cross a boundary with the wrong input

- **WHEN** a previously measured variant has been replaced at its original path or a raw input is supplied with a different interpretation
- **THEN** the dependent operation fails with the affected input identified, without publishing an update or modifying the existing evidence
- **AND** a separate direct check using only unchanged evidence remains available

### Requirement: Select an exact paired spectral observation

Both interfaces SHALL accept typed selections of B relative to A phase
in degrees and unitless magnitude-squared coherence from an explicitly
supplied comparison for records and verification. Bind the comparison
and method, ordered pair, unscaled timing basis, exact bin and grid.
Retain both original selections and maps, window settings, frequency,
averaging, excitation, coverage, timing uncertainty and limitations.
Recheck both sources before use.

#### Scenario: Order determines the phase sign

- **GIVEN** a common-clock comparison with B delayed by 12 frames at 48 kHz and supported phase of −90° at 1 kHz
- **WHEN** the caller selects that bin for the named ordered pair
- **THEN** the observation preserves −90° and the actual scope, and verification from the record agrees with verification from the same supplied result
- **AND** a reversed pair or a corrected view cannot borrow this value

#### Scenario: A bin falls outside the summary

- **WHEN** a requested bin is omitted from the bounded preview
- **THEN** the interfaces identify the missing detail and never substitute a nearby bin or infer a zero, failed prediction or unavailable measurement from omission
- **AND** an explicitly supplied matching detail file permits exact selection without importing the whole series into the record

#### Scenario: Ambiguous or conflicting detail

- **WHEN** the supplied detail has a different comparison identity, incompatible frequency grid, duplicate match or a value conflicting with the same preview entry
- **THEN** the selection fails without saving an observation or report

### Requirement: Check phase predictions on a circle

Direct and planned numerical checks of phase SHALL use a target angle
and an inclusive absolute tolerance in degrees from 0 through 180.
Compare the entire supported observation arc modulo one turn before
rounding. Report containment as met, disjoint arcs as contradicted
and partial overlap or missing required uncertainty as inconclusive.
Preserve the observation, criterion, uncertainty basis and control
results. Reject invalid units, non-finite angles and invalid tolerances.

#### Scenario: Observations cross the wrap

- **GIVEN** a phase prediction of +179° with tolerance 2° and valid controls and support
- **WHEN** three trials have justified observation arcs of −179° ± 0°, −179° ± 0.5° and −178° ± 0.5°
- **THEN** the outcomes are met at the boundary, inconclusive and contradicted respectively
- **AND** equivalent angles separated by a whole turn yield the same decision

#### Scenario: Uncertain timing affects the prediction

- **WHEN** a phase is reported on the selected grid but the prediction requires a physical timing bound that is unknown
- **THEN** the measured value and limitation remain visible and the check is inconclusive

### Requirement: Respect spectral support in predictions and controls

The toolkit SHALL apply ordinary inclusive interval checks to supported
coherence in [0, 1]. Keep phase and coherence availability separate.
Preserve the comparison's evidence limits for observations and controls.
Represent a reported unsupported quantity as a reasoned gap. Missing
support SHALL leave the dependent check inconclusive. A failed
required control SHALL invalidate its dependents without erasing
independent results.

#### Scenario: Coherence is measured but phase is withheld

- **WHEN** the supported coherence interval is [0.20, 0.25] against a required minimum of 0.80 and the comparison withholds phase
- **THEN** the coherence criterion is contradicted while a requested phase observation records the stated gap
- **AND** a phase prediction dependent on that coherence control is inconclusive with the failed control and missing phase both visible

#### Scenario: Only one window is available

- **WHEN** the requested bin is explicitly unsupported because there is only one window
- **THEN** neither quantity supplies a numerical verdict and a required coherence control is unresolved
- **AND** Python and the CLI distinguish this completed inconclusive check from a malformed selector
