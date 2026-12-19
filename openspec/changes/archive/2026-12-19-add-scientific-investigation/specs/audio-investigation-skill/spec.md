# Spec Delta

## ADDED Requirements

### Requirement: Frame a substantial causal investigation

For a substantial investigation the skill SHALL establish the question,
the decision a finding could change and the requested depth. Start with
available evidence, consider plausible alternatives including measurement
or playback artifacts and record distinguishing predictions and assumptions.
Aim for mechanism identification by default on root-cause requests.
Keep the record temporary unless the user requests an export.

#### Scenario: An interruption could have several causes

- **WHEN** a user asks why an interruption occurred and supplies an affected recording and a control
- **THEN** the skill considers competing explanations and records what would distinguish them before inspecting new decisive evidence where feasible
- **AND** it distinguishes the initial report from measured timing and identifies prior clues

#### Scenario: A measurement answers the question

- **WHEN** the user asks only how many frames in a selection are exactly zero
- **THEN** the skill returns the scoped count without requiring a hypothesis, investigation file or listening run

### Requirement: Explain an assessment and its limits

The skill SHALL distinguish heard, measured, inferred and unresolved
findings, including contrary evidence and changes in method. Identify the
depth reached and relevant conditions. Reserve causal verification for
direct evidence or a controlled intervention testing a distinguishing
prediction. Stop when the objective is met or further permitted work is
unlikely to change the decision. Identify the most useful missing check
when it matters.

#### Scenario: The apparent mechanism changes

- **WHEN** a different timing reference challenges the first account of a moved edit
- **THEN** the answer explains what changed, preserves the earlier result and its limitations and states which alternatives remain credible
- **AND** the analyst can trace each interpretation to its own evidence

#### Scenario: Mitigation with an unresolved cause

- **WHEN** a longer mute removes a measured transient and suppresses additional programme material
- **THEN** the answer gives both effects and leaves mechanism and audibility open without sufficient independent evidence
- **AND** a missing listening presentation does not prevent the numerical answer

### Requirement: Reuse saved history within its evidence boundaries

The skill SHALL open investigation history only for an explicit sighted
request. Distinguish reviewing an earlier account from using its findings
with new evidence. Check affected sources and disclose unverified links.
Keep model listening claims tied to matched saved judgments and their
actual presentation conditions. Keep records, hypotheses and prior
answers outside concealed passes and neutral continuation handoffs.

#### Scenario: A follow-up lacks one original

- **WHEN** a user supplies a saved comparison record and asks whether a new measurement changes its conclusion but one original is inaccessible
- **THEN** the skill attributes the earlier account to the record, identifies the blocked comparison and continues supported independent work
- **AND** it grants no new measurement or listening coverage from the saved account

#### Scenario: A blind pass follows a diagnosis

- **WHEN** a concealed listening request arrives with a saved investigation record
- **THEN** the listener follows the protected handoff without reading the record, revealing the predictions or importing earlier answers
- **AND** if the listener already knows the diagnostic history the skill discloses the exposure and withholds a blind claim
