# Spec Delta

## ADDED Requirements

### Requirement: Stop the affected conversation on audio size failure

On an observed `audio_too_large` the skill SHALL stop further listening in
that conversation, preserve existing evidence and keep every possible
call charged. Continuation SHALL require a verified isolated conversation
with fewer or shorter clips and fresh accounting. The skill SHALL NOT
automatically start a chat or delegate.

#### Scenario: An oversized request interrupts delivery

- **WHEN** a size error occurs after dispatch
- **THEN** the attempt remains charged without a judgment and the conversation cannot offer or dispatch another item after recording the error
- **AND** an isolated continuation can recover eligible pending work without inheriting audio or replaying answered items

### Requirement: Verify acoustic details after compaction

The skill SHALL distinguish timestamped findings from available audio.
If a new sighted question requires acoustic detail lost or uncertain after
compaction, it SHALL present just the relevant segment as a new prompted
pass with fresh accounting or disclose that the detail remains unverified.

#### Scenario: A summary lacks the sound behind a quote

- **WHEN** the user asks about background noise during a previously judged phrase and only notes remain
- **THEN** the skill uses source times to target the new question, preserves the initial judgment and makes no new listening claim without confirmed audio and a matched answer
