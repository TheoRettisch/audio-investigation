# experiment-plan Specification

## Purpose

Let an analyst specify which offline observation would separate competing
explanations and preserve the conditions for repeating that check.

## Requirements

### Requirement: Describe the decision and the discriminating check

An experiment plan SHALL identify the question, decision, alternatives,
predictions, proposed check and rationale. Specify what varies, what
stays fixed, control material, observation method, target, units, usable
support and expected outcomes for each prediction. State applicable
tolerances, assumptions, invalid trials and when to stop. Require an
explicit reason when a needed control or observation is unavailable.

#### Scenario: An identical block could have two origins

- **WHEN** an analyst plans to distinguish duplication from replacement of the next 480 frames at 48 kHz
- **THEN** the plan records a shared lead-in and a later independent marker, the common clock assumption and the expected marker shifts of +480 and zero frames respectively
- **AND** it preserves an exact frame criterion for synthetic copies and identifies an ambiguous lead-in as a reason to withhold an interpretation

#### Scenario: An apparent fix can remove wanted material

- **WHEN** the proposed check compares a short mute with a longer mute
- **THEN** the plan can specify the same unmodified passage as a control, the two durations, a transient measurement and a separate measure of lost programme material
- **AND** it records what would stop further testing and what remains unresolved without listening

#### Scenario: A trial has no validity rule

- **WHEN** an otherwise complete request omits invalid trial conditions or refers to an unknown prediction
- **THEN** the toolkit identifies the missing or inconsistent part and does not issue a complete plan

### Requirement: Preserve separate criteria for shared measurements

The plan SHALL bind each criterion by ID to a prediction, check,
condition, method, target, metric, units, timing basis and required
support as applicable. Preserve prior knowledge separately for the
prediction, method and limits. Support exact values, inclusive bounds,
targets with absolute tolerance and qualitative outcomes. Retain all
bindings in the plan identity for use without interpreting prose.

#### Scenario: One marker tests two predictions

- **WHEN** a caller plans one original-grid marker check on equal 48 kHz inputs with an 11 ms association search
- **THEN** separate criteria bind the mute prediction to exactly zero frames and deletion to exactly −480 frames
- **AND** the search tolerance cannot become either prediction's tolerance, and a qualitative listening question requires no numerical limit

#### Scenario: The two clocks advance at different rates

- **WHEN** a planned event displacement in frames uses drift correction or different nominal rates
- **THEN** the plan requires the native A or B frame domain and changing it changes the plan identity
- **AND** a seconds criterion uses elapsed A time

### Requirement: Declare shared recording roles

The plan SHALL identify ordered input roles for recording measurements
and their controls, including when files are unavailable. Reuse a role
for the same required input within a trial. Declare separate roles
for independent material. Preserve role assignments, common timeline
constraints and check-specific scopes in the plan identity.

#### Scenario: An earlier marker tests timing on the affected pair

- **WHEN** a caller plans lead and late measurements on the same pair and a baseline on a separate recording
- **THEN** both measurements require the same ordered reference and affected roles at their own intervals and the baseline identifies its own role
- **AND** conflicting assignments of one role to different planned variants in the same trial prevent issuing the plan

### Requirement: Keep equivalent checks together for selection

The plan SHALL identify all prediction checks for the same measurement
under the same trial conditions before any subset is selected. Preserve
each check, prediction, criterion and control dependency. Differences
in names, presentation, reporting units or acceptance rules alone
SHALL NOT split that set. An explicit selection must include the
entire set or leave it out.

#### Scenario: Two check IDs refer to one marker

- **GIVEN** separate `late_mute` and `late_delete` declarations for the same late marker on the same pair with the same search settings
- **WHEN** the saved plan is reopened and a caller selects only `late_mute`
- **THEN** selection fails identifying the missing `late_delete` check
- **AND** selecting both retains their separate criteria and shared lead without requiring an unrelated zero count

### Requirement: Declare control dependencies before testing

Each criterion SHALL name its required controls or state why none
applies. Give each control its own ID, observation method, required
support, outcome criterion and prerequisites. Validate units, limits
and dependencies without requiring observations. Reject unknown or
circular references and a target serving as its own independent control.

#### Scenario: Two outcomes depend on one timing control

- **WHEN** both marker criteria require an earlier lead with zero displacement
- **THEN** resolving the check returns both prediction and criterion IDs with their own dependencies and the shared control's distinct scope and exact limit across export and inspection
- **AND** an unavailable lead can be a declared prerequisite, while a dangling control ID or inverted acceptance range prevents issuing the plan

### Requirement: Keep the plan prospective and portable

The installed Python API and CLI SHALL create, inspect and explicitly
export the same versioned local JSON plan offline. Allow a plan without
recordings, a recipe or a saved investigation. Preserve expected outcomes
separately from observations. Planning and inspection SHALL NOT follow
embedded paths, execute trial steps, generate audio, add evidence or
create persistent state by default.

#### Scenario: Plan a check on existing material

- **WHEN** a caller plans a comparison of two saved recordings before either is available
- **THEN** the plan identifies the required inputs and prerequisites and can be inspected without access to them
- **AND** no stimulus, measurement, listening state or inferred outcome is created

#### Scenario: Transfer a plan between interfaces

- **WHEN** a Python caller saves a plan to a fresh file and the CLI opens it in an unrelated directory
- **THEN** the same plan identity, conditions, ordered checks, outcome criteria and limitations survive
- **AND** exporting a changed plan leaves the earlier file intact and distinguishes the two versions

### Requirement: Bind optional investigation references to the selected history

A plan SHALL support explicit references to predictions from a supplied
investigation snapshot. Validate the record identity, revision,
fingerprint, prediction IDs and corresponding hypotheses. Retain the
prediction contents, conditions and prior knowledge. Keep the saved
record read-only. Distinguish inspection of a historical reference from
a checked association with a supplied snapshot.

#### Scenario: A different branch has the same revision number

- **WHEN** the analyst checks the plan against another snapshot with the same record ID and revision but different predictions
- **THEN** the association fails even when the prediction IDs match
- **AND** the original plan remains readable without claiming that the current investigation matches it

#### Scenario: The prediction followed an observation

- **WHEN** a plan cites a prediction written after inspecting an earlier interruption
- **THEN** the plan retains that history and can specify a fresh check without turning the earlier observation into a prospective trial

### Requirement: Keep the prepared materials tied to the plan

A plan MAY include a stimulus recipe. When present the toolkit SHALL
validate the declared control and named variants against the planned
conditions and retain the complete recipe. Preparing from a plan SHALL
use that recipe and identify the exact plan in the preparation result.
Reject conflicting overrides and attempts to generate from a plan
without a recipe. Preparation alone SHALL NOT count as a completed trial.

#### Scenario: Two durations share the same control

- **WHEN** a plan specifies two mute variants of 240 and 480 frames starting at the same position
- **THEN** preparation binds each to the named condition and the same control, preserving the planned durations
- **AND** using a third duration requires a distinct recipe and cannot be reported as preparation of the unchanged plan

#### Scenario: The variant alone cannot identify the plan

- **WHEN** two plans mute the same frames of controls differing only within those frames
- **THEN** preparation identifies each plan, recipe, control and variant even if the resulting muted files are identical
- **AND** a later caller can resolve the planned condition to the correct manifest member without using its path as identity

#### Scenario: No synthetic test is needed

- **WHEN** a caller requests generation from a plan that only specifies measurements of existing material
- **THEN** the operation explains the absence of a recipe and produces no substitute stimulus
