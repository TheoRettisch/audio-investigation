# Proposal

## Why

A listener can point to a rough time, and aggregate statistics can count
zeros, yet neither locates a brief interruption on a particular channel.
[Step 4 of release 0.1](../../../../docs/roadmap.md#recommended-openspec-sequence)
connects those questions to repeatable inspection of the supplied samples.

## What Changes

- Scan a whole recording or selected channels and frames for click-like
  impulses, steps, brief bursts, gaps, level dropouts and decaying ringing.
  Rank candidates for review with absolute bounds, measured evidence,
  local thresholds, uncertainty and actual search coverage.
- Check repeated sample sequences at native precision. Locate possible
  omissions at joins and quantify missing values only where an independent
  sequence expectation supports that inference.
- Examine spectra and their evolution in time. Identify lines, harmonic
  relationships, background density, possible interference and potential
  aliases. Explain how resolution, windowing and scaling affect each result.
- Produce waveform and spectrogram images on demand with shared source
  coordinates, labelled units and explicit limits on what an overview shows.
- Feed chosen candidates into existing excerpt preparation. Measure high
  bands on the original and use filtered, traceable listening transformations
  when useful. Keep first impressions, prompted judgments, detector output,
  measurements and possible explanations distinguishable.
- Extend the personal skill with specialist guidance loaded as needed.
  Verify localization, scale and mapping against generated markers, clean
  controls and ambiguous content. Account for false alarms and misses.

## Capabilities

### New Capabilities

- `artifact-candidates` — Event localization, ranked evidence and the
  limits of sample sequence checks within one recording.
- `spectral-analysis` — Source-rate spectra, time-frequency measurements,
  parameter disclosure and interpretation of spectral features.
- `signal-visualization` — Traceable waveform and spectrogram views of
  full recordings and selected regions.

### Modified Capabilities

- `offline-signal-analysis` — Add independent Python and thin CLI operations,
  bounded summaries, local outputs and skill routing for these investigations.
- `listening-excerpts` — Add a checked handoff from a candidate to a
  contextual source selection for existing listening transforms.

## Impact

Extend `toolkit/`, `skill/`, usage and evaluation guidance and focused
checks. Reuse NumPy, SciPy and the validated [source selection](../../../specs/source-selection/spec.md).
Propose headless Matplotlib for requested images. Preserve existing
`inspect`, `analyze` and `render` behavior, including the statistics memory
budget. Listening, accounting, concealment and recovery rules continue
unchanged. File work needs no project, presentation path, service or device.

Defer cross-recording comparison and alignment, clock-drift compensation,
advanced causal investigation, repair, acoustic tuning and live observation.
A candidate prioritizes review. Its rank cannot establish a fault or audibility.
