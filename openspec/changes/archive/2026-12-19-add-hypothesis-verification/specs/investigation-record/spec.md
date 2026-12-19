# Spec Delta

## ADDED Requirements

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
