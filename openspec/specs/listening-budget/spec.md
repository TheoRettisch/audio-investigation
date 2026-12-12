# listening-budget Specification

## Purpose

Bound the audio sent to a conversation and make the cost of overlapping,
failed and repeated presentations visible independently of token usage.

## Requirements

### Requirement: Share one allowance across a conversation

All listening runs in the same conversation SHALL use one ledger,
independent of token counts, compaction, working directory and project.
It SHALL retain only opaque references, policy, costs and accounting
status outside the repository and installation. Unknown prior usage SHALL
block presentation unless reconciled or a fresh isolated conversation is
verified. Starting a new run SHALL NOT create new capacity.

#### Scenario: Another investigation follows compaction

- **WHEN** an earlier investigation has spent 13 MiB and has 1 MiB reserved, then a different project requests 12 MiB after compaction under a 25 MiB ceiling
- **THEN** the projection is 26 MiB and the new batch cannot proceed intact even if ample tokens remain
- **AND** the ledger exposes no project paths, source content, keys or judgments

#### Scenario: A ledger is missing

- **WHEN** a continuing conversation cannot recover its usage and isolation has not been established
- **THEN** presentation pauses with an explanation and offline preparation remains available

### Requirement: Estimate from the actual presentation

The planner SHALL account in integer bytes using rendered frames ×
rendered channels × 4 as a float32-equivalent estimate, with 1 MiB equal
to 1,048,576 bytes. It SHALL recheck actual rendered dimensions before
reservation, including speed changes, padding, overlap and repeats.
File bytes, decoded PCM bytes and encoded transport size when available
SHALL be recorded separately from the estimate.

#### Scenario: Encoding is smaller than the estimate

- **WHEN** a rendered mono PCM16 item contains 86400 frames including padding
- **THEN** the item costs 345600 estimated bytes and has 172800 PCM bytes regardless of file headers or transport encoding
- **AND** presenting it twice incurs two such charges

### Requirement: Apply an explicit provisional policy before presentation

The planner SHALL project settled charges plus outstanding reservations
plus proposed items without double counting. It SHALL enforce a recorded,
adjustable ordinary threshold and ceiling, reserve the upper range for
finishing work and necessary retries, and hold any excess before calling.
The estimate and thresholds SHALL be identified as planning assumptions
independent of service limits and model capabilities.

#### Scenario: Check both boundaries of an example policy

- **GIVEN** a policy with an ordinary threshold of 20 MiB and ceiling of 25 MiB
- **WHEN** a proposed total is just below 20 MiB, exactly 20 MiB, exactly 25 MiB or above 25 MiB
- **THEN** the first permits ordinary work, the next two permit only finishing or necessary retry work and the last precludes submission even for a retry
- **AND** rounding displayed MiB cannot admit an overrun

#### Scenario: Concurrent reservations would overcommit the allowance

- **WHEN** two requests each fit the remaining budget but their sum exceeds the ceiling
- **THEN** reserving one prevents the other from spending the same capacity

### Requirement: Replan large recordings and batches

The planner SHALL offer only fitting subsets, checkpoint the rest and
preserve the requested coverage. For an oversized item it SHALL support
bounded overlapping excerpts with no gaps in the plan or a filtered lower
rate that preserves the requested cue. It SHALL recheck rendered costs,
retain outstanding source intervals and stop when no suitable item fits.

#### Scenario: One item cannot fit even in a fresh conversation

- **GIVEN** a 25 MiB ceiling and a five-minute mono recording requiring 24 kHz presentation
- **WHEN** the complete item would cost 28800000 estimated bytes
- **THEN** the planner splits it with overlap, includes the final source frame and defers the remainder for continuation
- **AND** it charges every repeated frame and does not silently reduce the required bandwidth

#### Scenario: A transport batch grows during rendering

- **WHEN** added padding makes the last item exceed the available allowance
- **THEN** only an eligible subset can be reserved and the last item stays pending

### Requirement: Settle each attempt once at the native call

The skill SHALL record and reserve each item under a unique attempt ID
before invoking the native path. It SHALL charge the full reservation once
if the call ran or could have run, even on failure, interruption or missing
receipt. Only affirmative evidence of no call SHALL release a reservation.
Every failure and retry SHALL remain traceable. Reconciliation SHALL be
idempotent.

#### Scenario: Failure before submission

- **WHEN** a checked transfer is rejected with evidence that the native call never ran
- **THEN** the failed attempt remains recorded with zero cost and the reservation is released

#### Scenario: The call fails or its outcome is unknown

- **WHEN** the call throws, its receipt is ambiguous or an interruption obscures whether it ran
- **THEN** its full cost remains counted once through repeated recovery and a retry needs its own reservation

#### Scenario: Reservation cannot be recorded

- **WHEN** the ledger cannot durably reserve an attempt
- **THEN** the skill withholds the native call and reports the accounting failure
