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
- Estimate gated integrated loudness at integer source rates from 8,000
  through 1,048,575 Hz. Cover speech, music and high-rate captures,
  including multichannel programmes with known speaker assignments.
  Let callers supply loudness weights by source index when roles are
  unclear. Preserve declared roles, exclusions and assumptions.
- Distinguish a rate outside the meter profile from missing channel
  information, insufficient duration and empty gates. Keep all applicable
  signal statistics available in each case.
- Scan long recordings in bounded sample blocks. Retain compact statistics
  for exact ranks, gating and optional streamed local detail after source
  close. Keep the default summary small and avoid analysis scratch files.
- Add on-demand guidance to the existing skill for choosing and explaining
  measurements, including when requested listening is unavailable.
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

[Roadmap step 3](../../../../docs/roadmap.md#recommended-openspec-sequence)
extends `toolkit/`, `skill/`, usage guidance and focused verification. Use
the existing NumPy and SciPy dependencies. Keep external meters available
for verification without adding runtime requirements.

Reuse [recording input](../../../specs/recording-input/spec.md) and
[source selection](../../../specs/source-selection/spec.md) unchanged.
Decoder limits and temporary storage for wrapped inputs and MP3 still
apply. The loudness estimate provides no compliance or audibility claim.
Preserve `inspect`, `render`, native presentation, blind passes, accounting
and recovery. No new decoder, project setup, service or hardware is needed.
Event detection, spectra, visualization, recording alignment, acoustic
measurement and DSP design stay with later changes.
