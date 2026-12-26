# Design

## Context

A reader verifies one complete file. It cannot infer whether a missing
interval was an edit or a failed write from the remaining samples.

## Goals / Non-Goals

Preserve the owner's timeline and reuse validated selections. Keep
partial data outside ordinary whole-file listening and recovery.

## Decisions

- Use an explicit revisioned descriptor and separate path bindings.
  A dense zero-filled array would turn missing frames into measurements.
  Keep both clocks and an integer offset for each run.
- Check aliasing on open handles by device and inode. Paths can alias and
  identical bytes in separate files alone do not prove aliasing.
- Intersect required coverage before selecting. A pilot in another run
  cannot establish the target's timing. Use independent state on each
  supported piece and reject windows that need unavailable context.

## Risks / Trade-offs

- A structurally valid declaration can go stale. Reopen files, preserve
  exclusions and verify native int16 samples and exported maps exactly.
- Validate a lost [12000, 12480) interval at 48 kHz against actual zeros
  and a −480 frame edited shift. Require zero lag on both intact runs.
  A one-frame context crossing must withhold the window. Include a clock
  reset, wrong rate or revision, alias, missing file and equal-size change.
