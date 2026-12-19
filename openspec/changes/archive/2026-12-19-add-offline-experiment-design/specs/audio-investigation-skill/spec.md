# Spec Delta

## ADDED Requirements

### Requirement: Choose an informative offline experiment

The skill SHALL start with the decision and existing evidence. Prefer
a low-risk check that separates plausible explanations. Explain the
choice in terms of expected discrimination, information, cost, risk and
repeatability as relevant. State the control, variables, method, expected
observations, invalid conditions and stopping point. Honor requests for
planning alone and identify any prerequisite beyond the offline scope.

#### Scenario: An independent reference is already available

- **WHEN** a user asks how to distinguish a mute from a deletion and has supplied a corresponding passage with a shared lead-in and later marker
- **THEN** the skill proposes checking marker displacement using the unaffected reference and explains what would invalidate that check
- **AND** a planning-only request generates no audio and performs no trial

#### Scenario: The decision requires a fresh capture

- **WHEN** testing the proposed device mechanism requires an input-side recording that is missing
- **THEN** the skill identifies what should be observed and what the available files can still establish
- **AND** it does not probe equipment, play a stimulus or start acquisition

### Requirement: Prepare only the requested material and explain its limits

The skill SHALL support direct offline stimulus requests and controlled
variants of synthetic signals or selected passages. Resolve material
ambiguities before generation. Report the control, actual changes,
coordinates and limitations proportionately. Keep plans and intervention
keys out of concealed listening. Preparation SHALL NOT grant listening
credit or verify the cause of an unrelated recording.

#### Scenario: A repeat could change the duration

- **WHEN** the user wants a copy with a repeated passage and the intended effect on subsequent timing is unclear
- **THEN** the skill distinguishes insertion from overwrite and resolves which is wanted before preparing that copy
- **AND** it preserves an independent control and identifies the timing effect of the chosen operation

#### Scenario: Only channel markers were requested

- **WHEN** a user requests a short offline WAV identifying three channels
- **THEN** the skill prepares the requested markers, gives the channel and frame key and identifies the new files
- **AND** it requires no causal investigation, listening attempt or persistent memory

#### Scenario: A synthetic click resembles the report

- **WHEN** an injected click produces a similar waveform to a reported event
- **THEN** the skill distinguishes the known injection from the observation on the supplied recording and states what evidence would discriminate causes there
- **AND** it leaves audibility open without a relevant listening judgment
