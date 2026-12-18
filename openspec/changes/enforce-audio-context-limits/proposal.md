# Proposal

## Why

The [Responses API audio guide](https://developers.openai.com/api/docs/guides/audio-understanding)
counts retained audio from earlier turns and tool results. The local ledger can
miss later audio from outside the skill, and a small WAV can exceed the
published duration limit.

## What Changes

- Apply the published recording, inline URL and estimated decoded limits as
  additional checks. Retain the 1 MiB payload cap and 20/25 MiB policy
  pending separate validation of the Codex audio path.
- **BREAKING** Direct construction of a listening `Size` requires the output
  sample rate to check duration. Forecast and render helpers provide it.
- Reconcile known outside audio across turns and stop when usage is unknown.
- Stop in the affected conversation on `audio_too_large`. Preserve pending
  items for isolated continuation and verify acoustic details from audio
  when summaries are insufficient.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `listening-budget` — Bound actual presentations and include outside audio.
- `listening-recovery` — Handle size failures and follow-ups after compaction.

## Impact

Changes affect the Python planner and conversation ledger, installed skill
helpers, instructions, focused tests and documentation. No uploads, new
dependencies, automatic conversations or changes to offline export.
