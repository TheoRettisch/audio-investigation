# Proposal

## Why

Adjacent stored samples can straddle a writer loss. A whole-file scan
would misplace later events and could report an edge that never occurred.

## What Changes

- Verify an owner's channel maps against explicitly bound local payloads.
- Analyze, compare and prepare independent, mapped intervals. Retain the
  reasons for withheld data and the original source clock.

## Capabilities

### New Capabilities

- `recording-coverage` — Verified native support for partial recordings (F09).

### Modified Capabilities

None.

## Impact

Add `audio_investigation.recording` and the `coverage` commands. Keep
file identity for alias detection private to the open reader. Reuse
the existing decoders, selections and offline measurements. Keep the
released listening caller and its accounting unchanged.
