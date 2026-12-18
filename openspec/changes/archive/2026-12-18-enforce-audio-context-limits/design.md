# Design

## Context

The skill emits PCM16 WAV data URLs through Codex. The linked Responses API
guide describes retained audio including tool results, but this interface
does not expose server decoding, retention or automatic context enumeration.

## Goals / Non-Goals

Bound the actual delivered copy and keep the existing conservative local
allowance. Leave original recordings, offline exports, API uploads and
live qualification outside this change.

## Decisions

- Carry the output rate through forecasts, verified sizes and handoffs.
  Compare integer frames against duration and include the URL prefix only
  in the inline check. Use the same limits for direct windows, simultaneous
  matched boundaries and complete concealed pairs. A transport cap alone
  misses very low rates.
- Apply the 64 MiB ceiling to the existing float32 estimate. PCM16 file
  bytes and token usage do not establish server accounting.
- Record a cumulative outside byte total after initialization, excluding
  initial reconciled usage and skill attempts. Require an explicit ledger
  binding, reject decreases and recheck reserved work before dispatch.
  A cumulative report tolerates repeated calls without storing source IDs.
- Persist a conversation hold on an observed size error. Support both
  immediate caller errors and later reports by the listener. Keep ordinary
  failure recovery available for unrelated errors. Preserve older ledgers
  with zero additional outside usage and no recorded size failure.

## Risks / Trade-offs

- The listener must identify outside audio and uncertainty. Require a check
  before each pass and after compaction. Treat missing information as a hold.
- Conservative estimates can defer usable work. Keep live compaction and
  decoder validation open and never reclaim capacity based on a summary.
