# Design

## Context

Saved data may have lost calibration, timing or repeat identity. Use
the base numerical stack and keep source coordinates through exchange.

## Goals / Non-Goals

Answer by band, position and intended use. Keep hardware control,
physical attribution and preference collection outside the analysis.

## Decisions

- Separate exchange from calibration. Check channel, profile, orientation,
  processing and reference before making an absolute claim. A reported
  SPL column or matching filename alone cannot supply that evidence.
- Estimate transfer from qualified excitation. Keep frequency support
  and independent window counts with the result, since a global count
  can hide an unexcited bin. Distinguish moving magnitudes from fixed phase.
- Preserve competing timing references before gating, then feed repeat
  dispersion into quality and sequential placement. A single global
  quality score would conflate tonal support with alignment.

## Risks / Trade-offs

- Use synthetic controls before interpretation. Recover wrapped complex
  values within 1e−14, a 0.5 gain and sequence impulse within 1e−10,
  and a doubled level within 0.0001 dB of 6.0206 dB. Check A/C weighting
  within 0.1 dB at the reference frequencies. Withhold uncalibrated SPL.
- Check 50 ppm drift and 24 frames at 48 kHz (0.5 ms) within 1e−7 in
  ppm and seconds respectively. Preserve clock jumps, a louder echo and
  periodic ambiguity. Check a 1200 Hz resonance within 2 Hz and square-law
  products of 0.03 and 0.015 FS within 1e−7 FS against a clean control.
- Require explicit absence for unsupported outputs. Reused windows or
  points cannot supply independent scatter, coherence or regional proof.
  Keep unresolved changes below repeat dispersion out of rankings.
