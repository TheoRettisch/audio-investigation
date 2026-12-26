# Design

## Context

A design is only one representation. The emitted graph, coefficient
files and intended rates determine what can actually be checked.

## Goals / Non-Goals

Use a bounded, documented CamillaDSP subset. Preserve unsupported details
for diagnosis. Exclude live execution, preference lookup and campaigns.

## Decisions

- Keep original bytes and reload each emitted variant. Comparing only
  the design would miss rounding, route edits and wrong-rate dependencies.
  Simulate from declared state through tails. Bound simultaneous peaks
  even for independently generated signals.
- Require actual execution for engine evidence. Admit only CamillaDSP
  4.1.3 (05e9cfc), SHA-256
  `f9c7136b596af608e9b2abfcc1eadfd1118269571a4f6f8ec4de4d3d61393cb6`,
  explicit executable and isolated file endpoints. Keep every failure
  even if a later comparison passes.
- Recheck binding and constraints for each operation. Explicit authority
  evidence is only an input to a decision. Provide no dispatch.
- Compare alternatives and unchanged control with the same limits.
  Reserve positions before fitting and freeze predictions before
  comparison. Reopen all supplied inputs on review. Keep signed and
  absolute discrepancies because opposite offsets can cancel.

## Risks / Trade-offs

- Qualify 44.1, 48, 96 and 192 kHz with respective delay onsets 221,
  240, 480 and 960 frames. Require per-input impulses, silence, opposing,
  concurrent, sweep, transient, sustained and recorded probes at each rate.
  From zero state check the signed average, three taps, half-pole and
  mute over every unshifted frame including the tail. Require zero timing
  tolerance, maximum error ≤1e−10 FS and peak ≤0.75 FS. A one-block shift,
  rejected configuration, omitted rate or incomplete probe set cannot pass.
- Check 481-tap symmetric latency exactly in samples, 120° summation and
  simultaneous gain within 0.0001 dB, and ±2 dB opposed discrepancies
  within 1e−7 dB. Check silence, missing overlap, polarity, reused fits,
  withdrawn controls, double compensation, infeasible baseline and
  changed kernels separately. No physical qualification follows.
