# native-listening Specification

## Purpose

Let a user ask Codex for an impression of a supplied recording and understand
which parts of the answer come from direct listening.

## Requirements

### Requirement: Route the question through one personal skill

The installed `audio-investigation` skill SHALL work on a readable local
recording from any directory without a project, device or local service.
Its entry point SHALL select a method and load only the guidance needed for
that request. Simple impressions SHALL have a short path to presentation and
an answer without requiring analysis, plots or a report.

#### Scenario: An unfamiliar short recording

- **WHEN** the user asks “What do you hear?” about a supported recording that fits in one presentation
- **THEN** the skill requests the full recording at normal speed and gives a concise impression after receipt
- **AND** the user needs no project setup, diagnostic procedure or comparison protocol

#### Scenario: The user limits the request

- **WHEN** the user asks to hear just channel 1 in an indicated passage
- **THEN** the skill presents that selection and limits its answer to the requested view

### Requirement: Deliver actual audio to the model

The skill SHALL send the validated listening copy through an available
model-facing Codex audio interface under a reserved attempt. It SHALL
verify the complete intended payload before submission and require
identifiable audio in the listening context as evidence of receipt.
Preparation, a path, text, successful submission or playback to a device
alone SHALL NOT count as receipt.

#### Scenario: The transport loses a payload

- **WHEN** a transfer returns only nine of ten expected payloads before any native call
- **THEN** the skill rejects the incomplete transfer before presentation, records the affected attempts as unpresented and leaves all ten unanswered

#### Scenario: Delivery cannot be identified within a group

- **WHEN** the interface can establish receipt of a single audio item but cannot identify multiple items individually
- **THEN** the skill presents one item per isolated call result and binds receipt only to the sole outstanding attempt for that result

### Requirement: Disclose missing or partial listening

The skill SHALL say when listening is unavailable, blocked or incomplete
and identify the affected scope. It SHALL limit listening claims to matched
judgments, distinguish delivery problems from signal defects and report
any available numerical evidence separately. It SHALL NOT invent a
negative finding or a listening impression from a missing response.

#### Scenario: The interface provides only text

- **WHEN** the source can be read but there is no native audio path
- **THEN** the answer states that the recording was not heard and leaves the listening question unresolved even if file information is available

#### Scenario: A middle passage does not arrive

- **WHEN** the first and last passages have judgments and the intervening passage lacks a receipt
- **THEN** the skill reports the remaining uncovered interval and makes no claim of silence, a dropout or uninterrupted sound there

### Requirement: Separate first impressions from diagnostic follow-up

For diagnosis the skill SHALL preserve a first impression before inspecting
diagnostic evidence where feasible, disclose prior cues and label prompted
or transformed passes separately. It SHALL distinguish what was heard,
measured on original samples, inferred and unresolved, including the
conditions and coverage relevant to the question. Model judgments alone
SHALL NOT establish exact timing, cause, human audibility or preference.

#### Scenario: A transient becomes apparent after slowing

- **WHEN** only a slowed single-channel follow-up suggests two clicks
- **THEN** the answer preserves the earlier impression, identifies the channel and speed, and treats mapped estimates as approximate search regions
- **AND** exact onset frames remain unresolved unless independently established on the source

#### Scenario: A clue came first

- **WHEN** the listener has already seen a suspect time or numerical result
- **THEN** the skill identifies the pass as prompted and separates the prior evidence from the listening response

### Requirement: Protect blinded comparisons

A blind pass SHALL use shuffled opaque identities, comparable preparation,
an obvious positive and an indistinguishable control. Only the neutral
question, trial structure, opaque references and necessary audio SHALL
reach the listener. If identities, expectations, measurements, prior
answers or the key are exposed, the skill SHALL disclose the limitation
and withhold a blind claim.

#### Scenario: Compare two versions without identifying them

- **WHEN** the user wants to know whether two versions sound different under concealment
- **THEN** the listener judges randomized pairs including a clear difference and a matched identical pair without seeing labels, revealing paths, mappings or feedback
- **AND** the original versions remain available for independent review

#### Scenario: An incomplete comparison

- **WHEN** only one member of a requested pair reaches the listener
- **THEN** the comparison remains unanswered even if the single member can be described

#### Scenario: The current conversation has seen the key

- **WHEN** the comparison mapping is already visible in the conversation
- **THEN** the skill offers a concealed handoff to a clean conversation or describes a pass here as sighted

### Requirement: Record judgments before feedback

For controlled trials the skill SHALL save the description, class or
uncertain choice, confidence and rough time when applicable as separate
fields before feedback. The key and joined results SHALL stay outside the
listening context. Review SHALL preserve misses, false alarms, uncertainty
and unanswered trials as distinct outcomes.

#### Scenario: A listener is unsure

- **WHEN** a received trial elicits an uncertain response with no time estimate
- **THEN** the judgment retains that uncertainty and absent estimate before scoring and remains distinct from an undelivered trial
