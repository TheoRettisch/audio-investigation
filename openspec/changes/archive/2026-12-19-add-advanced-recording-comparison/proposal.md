# Proposal

## Why

At 48 kHz, a 50 ppm difference between recording clocks accumulates
24 frames in ten seconds. The [offline investigator](../../../../docs/roadmap.md#release-02--offline-investigator)
needs to distinguish that gradual change from a moved edit, even when
both occur and one whole-frame shift cannot align the recordings.

## What Changes

- Extend `compare` with optional fractional delay and steady relative
  clock drift. Show how the delay varies across the declared reference,
  where plausible alternatives compete and when one model cannot explain
  the observations. Withhold correction if a strong but ambiguous
  passage rules out the fit. Keep whole-frame behavior by default.
- On explicit request apply a supported timing model to all mapped
  channels together. Preserve the unmodified comparison, show which
  material established timing and trace residuals, event matches and
  corrected waveform or spectrogram plots to both originals. Distinguish
  displacement in A time from displacement in native B frames. Preserve
  existing comparison IDs and identify equivalent measurements across
  event preview limits.
- Compare phase and magnitude-squared coherence by frequency on mapped
  channels, including two channels of one recording. Identify the timing
  assumption, usable band and effective support. Check how much each
  observation contributes before accepting an aggregate. Check for
  local departures before describing stability over time.
- Demonstrate a moved edit alongside steady drift, an abrupt timing jump,
  inverted channels and unrelated noise. Keep unsupported timing visible
  without substituting a shift or treating a score as a probability.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `recording-alignment` — Extend the integer-only rule with explicit
  fractional and linear drift models, local evidence, refusal criteria
  and invertible source maps.
- `recording-comparison` — Measure corrected pairs, relate original
  events and report phase and coherence with their support.
- `signal-visualization` — Draw a corrected comparison using the same
  samples, timing and source coverage as the measurements.
- `offline-signal-analysis` — Expose the options and evidence through
  Python, the CLI and the existing comparison guidance. Keep the new
  corrections out of listening copies.

## Impact

Extend the [toolkit](../../../../toolkit/), [comparison guide](../../../../skill/references/comparison.md),
usage examples and focused checks. Use installed numerical dependencies.
Existing requests, including matched WAVs and listening handoffs, keep
their timing choices. No equipment, project setup or service is required.

Defer nonlinear time warping, transfer-function compensation, acoustic
path identification and physical latency claims. Investigation records,
stimulus generation and causal verification have separate roadmap steps.
The detector validation study and its reserved recordings stay independent.
