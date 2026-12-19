# Spec Delta

## ADDED Requirements

### Requirement: Choose an entry point and stop at the requested outcome

The installed skill SHALL accept a recording, an explicitly supplied
record or plan, or a request requiring no recording. Choose only the
steps needed for the decision. Honor planning, generation, inspection
and direct verification as separate objectives. A narrow question SHALL
remain answerable without starting a full investigation.

#### Scenario: A plan without a recording

- **WHEN** a user asks only how to test whether a longer mute would lose wanted music
- **THEN** the skill proposes a control, competing outcomes, checks for the transient and lost programme, validity conditions and a stopping point
- **AND** it creates no audio, runs no trial and requires no attachment or saved record

#### Scenario: Check an existing prediction

- **WHEN** the user supplies a record and fresh measurements with the necessary sources and asks whether they contradict a specific prediction
- **THEN** the skill checks that prediction directly and explains the result and material limits
- **AND** it requires no new plan, generated control, listening run or persistent update

### Requirement: Test useful alternatives within the offline request

For a causal investigation the skill SHALL first use supplied evidence,
then carry out a feasible, low-risk offline check when it could change
the decision and fits the request. This includes preparing temporary
controls and measuring them independently. Preserve the alternatives,
prior knowledge and prediction before the check. Keep control results
distinct from evidence on the target. Stop on reaching the objective
or exhausting useful authorized checks.

#### Scenario: A timing measurement might miss the difference

- **WHEN** a shared marker is available but the method's ability to distinguish a mute from a deletion on this material is in doubt
- **THEN** the skill can check known temporary variants of a copy against the clean control, then apply the validated method to the target if supported
- **AND** it reports any failed control, the target evidence, the requested and achieved depth and any remaining discriminator without altering the input

#### Scenario: The target lacks a reference

- **WHEN** temporary controls demonstrate a timing signature but no trustworthy correspondence exists for the supplied interruption
- **THEN** the skill explains the demonstrated mechanism, keeps the target alternatives open and identifies the needed timing evidence
- **AND** it neither treats the synthetic match as causal verification nor starts acquisition

#### Scenario: A drift fit could erase the evidence

- **WHEN** an independent pilot supports drift and the user asks for an estimate of whether a separate edit moved
- **THEN** the skill retains the unadjusted comparison, distinguishes the fitted trend from local evidence and explains what a correction would test
- **AND** it applies correction only on request and keeps any corrected measurements and plots separate from listening copies

#### Scenario: The average hides a reversal

- **WHEN** the user asks whether the channels stay in phase and one of 64 windows reverses despite high aggregate coherence
- **THEN** the skill reports the average and local departure with the affected interval, resolution and gaps
- **AND** it withholds continuous agreement even if a numerical check of the average passed

### Requirement: Keep the investigation under explicit user control

The skill SHALL use private temporary working files by default and
export only requested outputs to fresh destinations. Explain which
files are needed to reuse evidence. Continue from explicitly supplied
history without automatic lookup or cross-session memory. Clean up
only disposable working material while preserving originals, requested
outputs and dependencies of unfinished work.

#### Scenario: Save only the record

- **WHEN** the user requests the investigation record after checks using temporary variants
- **THEN** the skill saves the requested revision, identifies which observations depend on temporary files and explains the limits on later rechecking them
- **AND** it makes no additional durable copies and includes no private listening state

#### Scenario: Resuming with a different source

- **WHEN** a supplied history describes an earlier result and the current file at its path has changed
- **THEN** the skill can explain the historical assessment, identifies the blocked association and continues independent work
- **AND** it preserves the old conclusion and labels any new interpretation separately

#### Scenario: The earlier marker depended on a failed lead

- **WHEN** the user reopens a record without the original verification report and asks whether the stored marker proves deletion
- **THEN** the skill explains the failed lead and retains the measured displacement as historical even if only the competing mute prediction was assessed
- **AND** an unresolved control is distinguished from a failed one and neither permits a directional claim

#### Scenario: A saved intervention needs its control

- **WHEN** a user supplies a record and muted variant but the manifest or original control needed to check the intervention is missing
- **THEN** the skill identifies the missing input and attributes the earlier programme loss to the saved account
- **AND** it may measure the available file independently without inferring which material was removed

### Requirement: Protect listening across an investigation

The skill SHALL resolve concealment and recovery before opening sighted
investigation material. Preserve first impressions before diagnostic
clues where feasible and disclose prior exposure. Retain the shared
listening budget, receipts, matched answers and pending scope across
changes of method. Continue independent sighted checks where permitted
when presentation stops. No experiment artifact confers listening credit.

#### Scenario: Listen before checking a proposed fix

- **WHEN** a user requests an impression first and then an explanation of what a longer mute changed
- **THEN** the skill preserves the first answer before consulting the intervention key or numerical results where feasible
- **AND** it identifies the actual heard conditions, measures both effects and distinguishes mitigation, cause and unresolved audibility

#### Scenario: Delivery stops during a follow-up

- **WHEN** a comparison has two measured conditions but only the first has a matching delivered item and saved answer
- **THEN** the skill keeps that judgment and the measurements, identifies the unanswered condition and leaves the listening comparison open
- **AND** switching to verification cannot reset charges, replay answered items or bypass a hold

#### Scenario: A concealed continuation includes a record reference

- **WHEN** a listener receives a pending-only handoff alongside a reference to a diagnostic record
- **THEN** the listener uses only the permitted neutral handoff and opaque items, keeping predictions, mappings, earlier answers and intervention keys out of the listening context

### Requirement: Make the installed investigation reproducible

The installed guidance SHALL show how to follow a question from
prediction through a direct or planned check and a reasoned assessment
outside the checkout. Include expected outcomes, evidence limits,
temporary and saved inputs, and a way to review incomplete work.
Distinguish successful presentation, disabled presentation and
simulated interruptions in the review.

#### Scenario: Walk through the offline examples

- **WHEN** a user follows the installed examples without a presentation path
- **THEN** the examples show how to separate drift from an edit, interpret channel phase, distinguish a mute from a deletion, repeat a saved experiment and check for additional programme loss
- **AND** the user can identify which conclusions follow from measurements alone and what remains unheard

#### Scenario: Review delivery separately

- **WHEN** offline results agree and simulated recovery succeeds but current live delivery or isolated continuation has not been witnessed
- **THEN** the review identifies the missing evidence and leaves readiness outstanding
