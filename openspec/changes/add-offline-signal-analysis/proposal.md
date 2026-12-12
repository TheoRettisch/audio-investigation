# Proposal

## Why

A listening copy can hide an overload, cancel a channel or omit a passage.
Someone investigating a supplied recording needs repeatable measurements
of the original selection, even when Codex cannot hear it.

## What Changes

- Add a public Python analysis operation and a thin
  `audio-investigation analyze PATH` command for whole recordings,
  source-frame intervals and ordered channels. Report the recording
  characteristics and exact scope alongside the measurements.
- Measure sample peak, RMS, DC offset, clipping indicators, digital silence,
  optional thresholded quiet, dynamics and interchannel relationships.
  Distinguish native integer limits from nominal floating full scale.
- Estimate gated integrated loudness for supported rates and channel
  assignments. Expose assumptions, units, excluded material and reasons a
  result is unavailable. Preserve valid measurements on short, silent or
  ambiguously labelled selections.
- Return a compact summary with optional local detail. Add on-demand
  guidance to the existing skill for choosing and explaining measurements,
  including when requested listening is unavailable.
- Check known signals independently and verify actual Python, CLI and skill
  selections, reported units and interpretation.

## Capabilities

### New Capabilities

- `signal-statistics` — Per-channel levels, sample limits, silence,
  short-window dynamics and simultaneous channel relationships.
- `integrated-loudness` — Weighting, gating, scope and limits of a loudness
  estimate for one source selection.
- `offline-signal-analysis` — Standalone Python and CLI access, traceable
  summaries, local detail and use through the personal skill.

### Modified Capabilities

## Impact

[Roadmap step 3](../../../docs/roadmap.md#recommended-openspec-sequence)
extends `toolkit/`, `skill/`, usage guidance and focused verification. Use
the existing NumPy and SciPy dependencies. Keep external meters available
for verification without adding runtime requirements.

Reuse [recording input](../../specs/recording-input/spec.md) and
[source selection](../../specs/source-selection/spec.md) unchanged.
Preserve `inspect`, `render`, native presentation, blind passes, accounting
and recovery. No new decoder, project setup, service or hardware is needed.
Event detection, spectra, visualization, recording alignment, acoustic
measurement and DSP design stay with later changes.
