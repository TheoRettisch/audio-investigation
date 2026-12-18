# Spec Delta

## ADDED Requirements

### Requirement: Enforce recording and request limits alongside local policy

Each native listening copy SHALL fit 20 minutes and a 50 MiB inline WAV
data URL including prefix and base64. Projected audio SHALL fit 64 MiB
using the local decoded estimate. The skill SHALL retain the stricter
1 MiB base64 cap, ordinary threshold below 20 MiB and ceiling of 25 MiB
for finishing and retries pending Codex validation.

#### Scenario: A small recording runs long

- **WHEN** a low-rate copy exceeds 20 minutes by one output frame including padding
- **THEN** the skill splits the passage with overlap or holds an indivisible trial
- **AND** an existing overlong copy cannot be offered for dispatch or reserved

#### Scenario: A larger custom policy cannot relax published limits

- **WHEN** an inline payload fits a custom transport limit but the complete URL exceeds 50 MiB or projected decoded usage exceeds 64 MiB
- **THEN** the planner defers the item even for a retry
- **AND** equality at a published limit is allowed if all other limits permit it

### Requirement: Include outside audio across turns

Before further presentation the skill SHALL account for known user audio
and other tool results retained in context, excluding charges already
represented. It SHALL preserve cumulative obligations through compaction,
block presentation on uncertainty and respect newly reported usage even
for outstanding reservations.

#### Scenario: New audio follows a prior reservation

- **WHEN** later audio brings a reserved ordinary call to exactly 20 MiB and the same usage is reported again
- **THEN** the outside audio counts once across runs and dispatch is withheld

#### Scenario: Compaction obscures usage

- **WHEN** the ledger survives but the amount of additional audio in context is unknown
- **THEN** listening pauses for reconciliation or a verified isolated conversation and independent permitted file work remains available
