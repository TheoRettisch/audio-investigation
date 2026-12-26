# Proposal

## Why

A plausible filter curve can hide wrong routing, inadequate headroom,
a changed delay or repeated use of the same evidence. Check the actual
emitted files before drawing conclusions about a design.

## What Changes

- Trace, emit, simulate and budget rate-specific graphs (G01–G03).
- Compare against a pinned file engine and assess eligibility for a
  stated operation without performing it (G08–G09).
- Evaluate filters, crossovers, targets and independently checked
  predictions from supplied files (G04–G07).

## Capabilities

### New Capabilities

- `offline-dsp` — Compare proposals against a preserved, independently
  checked baseline under explicit constraints.

### Modified Capabilities

None.

## Impact

Add `audio_investigation.dsp`, the `dsp` commands and optional PyYAML.
Use saved acoustic evidence. Restrict engine use to the verified external
binary and file endpoints. No devices, sessions, campaigns or deployment.
