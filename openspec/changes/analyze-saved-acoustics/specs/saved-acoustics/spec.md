# Spec Delta

## Purpose

Use saved acoustic evidence to quantify what is known at a particular
frequency, position and level and what would require another observation.

## ADDED Requirements

### Requirement: Preserve measurement meaning on exchange

Supported WAV and tabular exchanges SHALL preserve identity, channels
and native bounds where available, units, clock, phase convention, prior
processing, calibration and limitations. Reject ambiguous units and
inconsistent grids. Missing evidence SHALL remain distinct from zero.

#### Scenario: An export wraps phase and centers each driver separately

- **WHEN** a caller exchanges magnitude and wrapped degrees on an increasing Hz grid
- **THEN** complex values remain recoverable on supported bins, but the missing common origin prevents relative delay and coherent summation

### Requirement: Qualify calibration and correction

A level SHALL identify its relative or absolute reference, weighting
(A, C or Z), bandwidth and applicable uncertainty. Bind microphone,
orientation, chain settings, level history, calibration method and
pre/post checks. Apply a supported profile once and within its range.
Distinguish estimated levels from calibrated SPL.

#### Scenario: The input gain changes after calibration

- **WHEN** the current chain no longer matches but an otherwise identical signal doubles in amplitude
- **THEN** the relative change is 6.0206 dB within 0.0001 dB and calibrated SPL is withheld

### Requirement: Establish excitation and independent support

Reproducible file trials SHALL retain signal family, levels, rate, bounds,
repetitions and controls. Support sweeps, dual-channel references including
qualified noise and programme, sequences, stepped and multiple tones,
two-tone, burst and level trials. Restrict transfer to excited bins and
impulse and phase claims to usable timing. Require comparable independent
repeats for scatter and sufficient independent averages for coherence.

#### Scenario: Only one sweep has usable reference energy

- **WHEN** one timed sweep supports inversion and a second has no energy in the requested bin
- **THEN** the supported response and impulse remain available without repeat scatter or single-window coherence

#### Scenario: The microphone moves

- **WHEN** a moving recording supports a magnitude average
- **THEN** report that tonal trend and withhold fixed-position phase and arrival

### Requirement: Bound nonlinear conclusions

Products and level trials SHALL identify input conditions, harmonics,
intermodulation, transient behavior, compression, aliasing and unresolved
floors as applicable. Preserve clean controls and unsupported products.

#### Scenario: A chain compresses only on the last step

- **WHEN** a level sweep and burst are compared with the clean response
- **THEN** the departure is localized to the affected level and the clean control remains distinct
- **AND** products outside usable support are unavailable even if a folded line is visible

### Requirement: Keep clocks, arrivals and physical endpoints distinct

Timing SHALL retain native positions, sign, units, tap, marker fit, drift,
repeat spread, electrical or stable acoustic references, plausible delays
and polarities. Separate first, strongest and correlation estimates from
modeled travel and frequency-dependent delay. Count common latency once
in a supported total and cancel it in relative delay only.

#### Scenario: An echo is louder than the direct path

- **WHEN** a later peak dominates or a periodic signal permits two delays one cycle apart
- **THEN** alternatives remain visible and unresolved disagreement prevents automatic alignment
- **AND** changing assumed temperature can change modeled travel without moving the observed peaks

### Requirement: Show window dependence and alternatives

Direct, gated, frequency-dependent, steady, energy-time, decay, waterfall,
group delay and excess-phase views SHALL retain their reference, gate
shape, anchor, resolution and limits. Compare competing reflection and
resonance explanations across gates and positions.

#### Scenario: A short gate excludes the low band

- **WHEN** early arrivals overlap and only the longer view resolves bass
- **THEN** keep the long result, exclude unsupported short bins and make no claim of an isolated path or a particular reflecting surface
- **AND** distinguish persistent peaks from moving dips and identify a useful discriminator

### Requirement: Decide quality by band and purpose

The assessment SHALL retain controls, coverage, repeat variation,
uncertainty and next checks per band and purpose. Distinguish valid,
limited, inconclusive and invalid evidence. Require a prespecified
meaningful difference and adequate precision for an improvement claim.

#### Scenario: Unstable timing and repeatable magnitude

- **WHEN** the magnitude repeats but timing fails and a proposed benefit is below repeat scatter
- **THEN** preserve supported magnitude, withhold alignment and leave improvement unresolved

### Requirement: Plan one microphone position at a time

Manual and predefined layouts SHALL record independent point, seat,
orientation, placement precision and confirmation. Explain adaptive moves
and stop at the information or budget limit. Separate same-point repeats,
approximate moves and returns. Protect whole held-out points from fitting.

#### Scenario: A return to center differs from unchanged repeats

- **WHEN** the center change exceeds the declared tolerance
- **THEN** request a setup check before treating the shift as spatial variation

#### Scenario: A reserved point is used to tune

- **WHEN** several repeats share one center and the only other point influenced the correction
- **THEN** count the center once for spatial support and require fresh independent positions for regional verification
