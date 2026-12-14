# Spec Delta

## ADDED Requirements

### Requirement: Validate every open source before publishing listening copies

After preparing all copies and immediately before publishing any,
Python’s `render()` and `render_group()` SHALL revalidate each distinct
open source. A source change SHALL fail the call with `io_error` and
leave every destination unpublished. Successful calls SHALL publish
before returning, retaining the existing result shapes, order, common
gain and provenance. Their guarantee ends at publication.

#### Scenario: An input changes after the last sample read

- **WHEN** a caller renders a selection and the recording is replaced after encoding but before the final pre-publication check
- **THEN** the render call itself reports `io_error` and leaves no requested WAV or unfinished copy
- **AND** the replacement remains untouched

#### Scenario: Only the earlier source changes

- **GIVEN** a group with selections from two independently opened sources
- **WHEN** the first source changes while the last copy from the second source is being prepared
- **THEN** the group fails before either destination appears, even if the second source remains valid

### Requirement: Defer publication through source closure

Python SHALL offer a public output context for staging one copy or
a shared-gain group. When entered around the participating source
contexts, it SHALL keep all destinations unpublished until those
contexts and the output body finish successfully. A propagated error
SHALL cancel publication and release staging resources. Staged results
SHALL describe the same outputs as immediate rendering.

#### Scenario: A late source check fails

- **WHEN** a source changes after successful staging and its final validation error propagates through the output context
- **THEN** no group member is published and the caller receives the source error

#### Scenario: A group completes

- **WHEN** both sources close successfully after staging two selections at a common gain
- **THEN** neither destination exists before the output context exits and both verified WAVs are available on successful exit
- **AND** their order, encoded samples, mappings and checksums agree with the staged results

### Requirement: Protect destinations throughout WAV publication

Immediate and deferred exports SHALL refuse existing destinations,
source aliases and duplicate destinations. If publication fails partway
through a group, the renderer SHALL roll back only files it published
that still belong to that operation. It SHALL preserve other writers’
files and report the failure.

#### Scenario: Another writer claims the second path

- **WHEN** the first WAV has been published and another writer claims the second destination before the renderer can publish it
- **THEN** the other writer's file survives and the first WAV is removed if it still belongs to this export
- **AND** a replacement at the first path also survives rollback
