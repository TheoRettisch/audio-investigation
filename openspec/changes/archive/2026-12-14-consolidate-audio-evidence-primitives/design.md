# Design

## Context

The mixed-rate gain and alias-coverage defects are already fixed.
[Grid](../../../../toolkit/src/audio_investigation/_comparison_grid.py)
owns selection phase, valid rows and filter footprints. Gain fitting
repeats the lag intersection in `overlap()`. A separate dependency
runs from coverage and checkpoints to the renderer for dropping paths
from source metadata. See the [proposal](proposal.md) for scope.

## Goals / Non-Goals

Reduce the number of places that encode the same arithmetic or metadata
rule. Preserve the [alignment](../../../specs/recording-alignment/spec.md),
[comparison](../../../specs/recording-comparison/spec.md) and
[recovery](../../../specs/listening-recovery/spec.md) contracts. Keep
the existing module boundaries, numerical methods, saved data and
caller-specific validation. Each extraction can stand on its own.

## Decisions

### Share interval arithmetic while keeping reference selection local

Extract the intersection of valid A and B row ranges at lag `d` into
`_comparison_grid.py`. For ranges `[a0, a1)` and `[b0, b1)`, use
`[max(a0, b0 - d), min(a1, b1 - d))` on A. Translate both ends by
`+d` for B. Empty intersections contribute zero pairs and no footprint.

Use this operation in ordinary `overlap()` and in `fit_gain()` after the
reference restrictions. Centralize the pairing of contributing rows
and their `Grid.interval()` summaries, reusing `Grid.footprint()` and
the existing rational positions. Keep the public support and gain
report shapes distinct, including empty spans, rounded nominal bounds,
filter frames, pair counts and unmatched regions.

- [Timing](../../../../toolkit/src/audio_investigation/_comparison.py)
  selects each reference independently on the original recording.
  Retain the target phase origin, including negative rows for lead-ins,
  and report any reuse of the target. Leave lag search and its batched
  correlation calculations alone.
- [Gain](../../../../toolkit/src/audio_investigation/_comparison_gain.py)
  keeps the parent shift and phase. Check the inward-rounded request
  against paired target rows before restricting filter support. Where
  filtered, use `Grid.within()` with the original fractional boundaries
  on A and the shifted boundaries on B. Keep
  `insufficient_paired_coverage`, `insufficient_filter_support`,
  `zero_amplitude` and `unrepresentable_gain` distinct. Preserve pooled
  levels on the remaining intervals.

A single reference object would have to permit out-of-target timing
material while preventing that same choice for gain. Keeping these
checks with their callers avoids a new mode switch.

### Separate recording metadata from locators and listening views

Add a small non-mutating projection in `_selection.py` beside source
summaries. Return the supplied source fields except the top-level
`path`. Retain the supplied-byte digest, wrapper, complete raw or
container interpretation, clock, roles, precision, frame count, timeline
and decoder versions. A whitelist risks silently losing interpretation
fields. A digest alone conflates identical raw bytes on different clocks.

| Consumer | Preserve alongside the shared projection |
| --- | --- |
| `_checkpoint.py` | Resolved locator and encoded identity per binding, including previously completed work. Keep render verification with the renderer. |
| `_coverage.py` | All submitted `source_paths`, verified channel contributions, transforms, condition and comparison identity, basis, pair and side. Union only equivalent views. |
| `_events.py` | Selection summary, detector revision and settings excluding display limit. Keep candidate path and source checks on reopening. |
| `_comparison.py` | Ordered source and selection bindings on both sides, settings and method identity. Keep export validation. |
| `_render.py` | Selection, operations, mapping and the output descriptor without its own path. Keep output handling local to rendering. |

Keep each caller's existing container shapes, JSON encoding and digest
order. Continue to require locators wherever reopening or validation
depends on them. Excluding a path from a digest grants no permission to
reuse changed inputs. Leave the independent frozen evaluator intact.

## Risks / Trade-offs

- Rounding before lag translation can change the last valid row → check
  fractional mapping, both rate orders and flanking energy isolation
  against existing independent expectations.
- Readers and writers could drift together and still pass round trips
  → compare representative pre- and post-extraction identifiers and a
  saved render using the same inputs, settings and method revisions.
  Keep temporary evidence outside the checkout.
- A helper could cost more than it saves → defer an extraction if it
  requires a common report schema or caller-specific flags to work.

## Migration Plan

Take the compatibility baseline immediately before this refactor so any
earlier [analysis corrections](../2026-12-14-align-audio-analysis-boundary-decisions/proposal.md)
are already reflected. Apply and verify each extraction independently.
Defer or revert the affected extraction on unexplained differences.
No rehashing of stored evidence, method bump or checkpoint migration
is part of this work.
