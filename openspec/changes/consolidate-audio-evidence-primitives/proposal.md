# Proposal

## Why

Comparison and gain fitting intersect the same row ranges separately.
Checkpoint and coverage code depend on a renderer utility to identify
recordings, while scans and comparisons each remove paths themselves.

## What Changes

- Share lagged row intersection and the construction of contributing
  intervals and filter footprints. Keep independent timing references
  and gain references within paired coverage under their existing rules.
- Move the path-independent projection of recording metadata to the
  input or selection layer. Reuse it for checkpoint bindings, coverage,
  scan and comparison identities and render checksums.
- Preserve the distinct roles of recording identity, file location and
  listening view, including every submitted path in coverage provenance.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This refactor preserves the existing alignment, comparison, source
and listening contracts. It uses `skip_specs` and introduces no new
behavior or evidence format.

## Impact

Third in the review sequence and deferrable. Each extraction should
reduce duplication or remove a dependency on rendering. Defer either
part if it would complicate callers or require changing results.
Keep existing Python and CLI interfaces, method revisions, digest
inputs and saved investigations compatible. No schema migration or
new shared processing framework is planned.
