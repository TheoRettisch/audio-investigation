# Proposal

## Why

Aligning two cuts on the suspected click can hide a timing change, just
as normalizing each recording can hide a level change. [Step 5 of release
0.1](../../../../docs/roadmap.md#recommended-openspec-sequence) gives the
offline analyst a way to show what changed, where and under which
assumptions, even when the recordings cannot be synchronized reliably.

## What Changes

- Compare two supplied recordings or independent source-frame selections.
  Identify the channels being paired, their roles, any unmapped channels
  and the portions of each selection without a counterpart.
- Always return the original comparison at the recorded rates and levels.
  Keep separate results for explicit rate conversion, a fixed timing shift
  and optional gain matching. Trace every observation to the contributing
  source frames, channels and ordered operations.
- Estimate a single signed delay within a stated search range. Support an
  independent lead-in or reference channel. Show competing offsets, support
  and uncertainty. Withhold automatic alignment when evidence is ambiguous,
  weak, inconsistent or missing.
- Measure signed correlation, relative polarity evidence, level differences
  and localized residuals over actual overlap. Compare signal statistics,
  spectral features and event candidates with their measurement and search
  limits. Keep explanations and questions of audibility separate.
- Offer comparative waveforms, spectrograms and matched listening excerpts
  on demand through Python, a thin CLI and the existing personal skill.
- Verify with independently constructed recordings, known differences,
  untouched controls and cases where choosing a delay would mislead.

## Capabilities

### New Capabilities

- `recording-comparison` — Channel correspondence, original and derived
  results, overlap measurements, gain matching and comparison of spectral
  and event evidence.
- `recording-alignment` — Timing references, common sample grids, delay
  estimates, reliability decisions and mapping to both source timelines.

### Modified Capabilities

- `offline-signal-analysis` — Add standalone comparison operations, concise
  results, output handling and proportionate skill guidance.
- `signal-visualization` — Show two recordings on comparable scales with
  explicit time origins, transformations and missing coverage.
- `listening-excerpts` — Prepare a checked pair of excerpts on a declared
  timing basis with shared gain and independent source maps.

## Impact

Extend `toolkit/`, `skill/`, usage guidance and focused checks. Reuse existing
input, statistics, spectral, event, plotting and rendering code and installed
dependencies. Preserve single-recording commands, listening safeguards and
the detector defaults. The separate [validation study](../../validate-audio-artifact-detection/proposal.md)
does not gate this work or supply recordings for it.

Limit 0.1 to a constant whole-frame offset on one comparison grid. Defer
fractional-delay fitting, clock-drift compensation, time-varying alignment,
transfer-function compensation and advanced causal verification. No hardware,
project adapters, services or new listening application are required.
