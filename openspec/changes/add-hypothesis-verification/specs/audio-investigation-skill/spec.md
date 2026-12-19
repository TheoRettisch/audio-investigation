# Spec Delta

## ADDED Requirements

### Requirement: Review the prediction in its original conditions

The skill SHALL compare each relevant observation with the recorded
prediction, assumptions, competing explanations and validity conditions.
Use a saved plan when supplied or check a prediction directly. Separate
numerical results from the analyst's assessment. Explain contrary evidence,
missing support and confidence in terms of actual evidence and limitations.
Preserve simple measurement and listening requests on their existing paths.

#### Scenario: An apparent contradiction depends on a failed control

- **WHEN** a later marker moves but the assumed common timing reference also shifts unexpectedly
- **THEN** the skill explains why the marker cannot decide between the proposed edits and identifies the timing evidence needed
- **AND** it keeps valid observations on other channels available

#### Scenario: Two mechanisms predict the same line

- **WHEN** a measured line at 17 kHz on a 48 kHz recording fits both an in-band tone and a proposed fold of 31 kHz
- **THEN** the skill explains why a matching frequency cannot choose between them and names an independent observation that would discriminate

### Requirement: Test a revised method on fresh material

When results conflict the skill SHALL revisit control validity, coverage,
timing, processing and prior exposure as applicable. Preserve the earlier
analysis and explain the change. Establish the revised criteria before
checking fresh material when available. Disclose reuse or uncertain
independence and withhold independent confirmation where unsupported.

#### Scenario: The suspected edit biased alignment

- **WHEN** changing the reference reverses an earlier result and the same recording is available under two names
- **THEN** the skill identifies the rerun as reanalysis, retains both outcomes and seeks an independent check where permitted
- **AND** if none is available it names the missing material and limits the claim

#### Scenario: A reserved trial disagrees

- **WHEN** the revised method succeeds on the development example and fails a valid check on reserved material
- **THEN** the answer includes the failed prediction and explains what it changes
- **AND** any further adjustment informed by that trial requires new evidence for independent confirmation

### Requirement: Match the conclusion to the target and stop deliberately

The skill SHALL distinguish localization, mechanism identification,
causal verification and unresolved work. Pursue verification when
practical, warranted and authorized. Require direct evidence or a
controlled intervention testing a distinguishing prediction on the
claimed target. Separate mitigation, cost and audibility. Stop when the
objective is met or further permitted work is unlikely to change the
decision. State any useful next check.

#### Scenario: A controlled result establishes a limited cause

- **WHEN** a known deletion alone advances a marker by exactly 480 frames on a verified control pair and competing predictions are excluded for that pair
- **THEN** the skill can attribute that displacement to the controlled deletion under the tested conditions
- **AND** a similar displacement in a supplied recording leaves the cause there open without target-specific evidence

#### Scenario: The numerical symptom is mitigated

- **WHEN** a longer mute suppresses the measured transient and removes 192 additional frames of known programme content at 48 kHz while presentation is unavailable
- **THEN** the answer reports the suppression and 4 ms of programme loss separately from the original mechanism and unanswered listening question
- **AND** it gives the requested and achieved depth without creating a listening claim or continuing beyond the decision

#### Scenario: A useful next test would require equipment

- **WHEN** further file checks cannot distinguish faults upstream and downstream of a missing observation point
- **THEN** the skill states which simultaneous observation could distinguish them and ends the affected investigation without operating hardware
