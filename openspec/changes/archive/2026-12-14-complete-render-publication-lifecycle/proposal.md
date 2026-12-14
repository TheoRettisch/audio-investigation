# Proposal

## Why

If a recording is replaced after encoding, Python can leave a WAV from
the old recording at the requested path even though `open_audio()` then
reports `io_error`. The CLI already waits for final source validation.

## What Changes

- Recheck every distinct open source after staging the whole group and
  before publishing the first file in `render()` or `render_group()`.
- Offer a public Python context for one or more copies that can wait for
  all source contexts to exit successfully before publishing.
- Document when each interface makes files available and what happens
  on late failure. Preserve shared gain, output order, provenance,
  refusal to overwrite and rollback of only the caller's own links.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `listening-excerpts` — Define the source checks and publication point
  for immediate and deferred Python WAV exports.

## Impact

First in the review sequence. Changes are local to the [renderer](../../../../toolkit/src/audio_investigation/_render.py),
public Python exports, toolkit examples and focused render tests. Reuse
the current source checks and publication machinery. Keep the CLI and
matched comparison exports compatible. Checkpoint-backed preparation
retains its own incremental registration and recovery boundaries.
