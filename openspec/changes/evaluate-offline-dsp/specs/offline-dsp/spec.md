# Spec Delta

## Purpose

Check proposed digital processing against emitted files, physical units,
hard limits and independent saved evidence before comparing alternatives.

## ADDED Requirements

### Requirement: Preserve and bind the actual graph

Import and inspection SHALL preserve supported CamillaDSP source, stage
order, routes, gains, units, dependencies, coefficient identities and
opaque stages. Diff against the original. Emit independent rate variants
with realized delay and kernel bindings. Withhold affected validation for
unsupported processing or incompatible dependencies.

#### Scenario: An edit changes routing beside an opaque stage

- **WHEN** a caller changes a bass route with an unsupported stage on another path
- **THEN** the diff identifies the edit, original bytes remain recoverable and the full graph stays unverified

#### Scenario: A kernel belongs to a different rate

- **WHEN** a 96 kHz variant references a 48 kHz kernel
- **THEN** that variant fails the dependency check and the independent valid variant remains identifiable

### Requirement: Exercise emitted paths numerically

Simulation and saved renders SHALL record initial conditions, probes,
latency, scope and tails. Test every input, sum and output including
silence, concurrent and opposite signals. Compare unshifted outputs and
physical delays in seconds and responses at common Hz across rates.
Expose unsupported states, paths and bands.

#### Scenario: A polarity swap in an average

- **WHEN** identical and then opposite inputs drive a nominal average with one source inverted
- **THEN** cancellation and reinforcement exchange places and the route discrepancy is detectable

#### Scenario: Identical sample delays serve different rates

- **WHEN** 240 samples are used at 48 and 96 kHz
- **THEN** distinguish 5 ms from 2.5 ms even if both files parse

### Requirement: Apply constraints throughout the path

A budget SHALL bind sourced equipment limits, protected stages, input
bounds, analog and digital assumptions, concurrent peaks, precision,
noise and margins. Measurements may tighten hard limits. Recheck trim
proposals for channel balance, gain and protection at each rate.

#### Scenario: Attenuation follows an overloaded sum

- **WHEN** simultaneous unit inputs feed an unscaled sum limited to unity
- **THEN** report the intermediate excess of 6.0206 dB within 0.0001 dB even when later attenuation protects the final output
- **AND** removing a required high-pass still excludes the candidate regardless of its target error

### Requirement: Compare an explicit file engine independently

Only an explicitly supplied, recognized binary and verified file endpoints
SHALL be used. Record binary identity and version, emitted configuration,
kernels, rate, endpoints, probes, state, outputs and predeclared limits.
Keep numerical, engine and physical evidence separate. Missing or
incompatible evidence stays outstanding. A measured violation fails.

#### Scenario: A block shift hides a mismatch

- **WHEN** a response agrees only after shifting by one block
- **THEN** the unshifted timing check fails and both traces remain available

#### Scenario: A rate or probe is missing

- **WHEN** one rate passes but another cannot run or lacks a required probe
- **THEN** retain the passing result without admitting the joint set

#### Scenario: The backend or endpoint is unsafe

- **WHEN** a device endpoint or unknown executable is supplied
- **THEN** refuse the device render and never run an unrecognized program, even to identify it

### Requirement: Recompute advisory eligibility

Each decision SHALL name operation, graph, rates, bindings, limits,
evidence revisions and reasons. Recheck before selection, including the
baseline. Missing mandatory evidence, stale inputs, unstable emitted
coefficients, failed routing, protection, budgets or applicable engine
failures SHALL prevent dependent use. Require current authority evidence
for playback or application and independent benefit for recommendation.
No decision authorizes or executes an action.

#### Scenario: Evidence changes after ranking

- **WHEN** a replaced kernel, a rounded unstable pole at one rate or an earlier failed engine result affects the winner
- **THEN** exclude the affected option from the joint choice even after a later pass and retain separately supported inspection or partial prediction

#### Scenario: The unchanged graph fails too

- **WHEN** no candidate satisfies the limits
- **THEN** retain the baseline as evidence, label incomplete exports and report no eligible choice

### Requirement: Compare constrained filter families

Design SHALL compare unchanged, IIR, minimum-, linear- and mixed-phase FIR
and hybrid options under the allowed technologies and correction policy.
Enforce gain, protection, latency and resource limits on each realized
variant in conservative and aggressive modes. Keep unknown latency terms
visible and compare over shared support.

#### Scenario: A deep notch moves but a peak persists

- **WHEN** a default design evaluates a regional fit
- **THEN** avoid boosting the mobile null and evaluate attenuation of the persistent peak

#### Scenario: A use case allows only IIR

- **WHEN** a previous solution used a symmetric 481-tap FIR
- **THEN** exclude that solution and retain its filter delay of 240 samples separately from unknown total latency

### Requirement: Evaluate coherent crossover evidence

Support conventional Linkwitz–Riley, Butterworth, Bessel and custom filters
and exploratory asymmetric slopes, gaps, overlap, mixed implementations,
all-pass and joint changes. Acoustic ranking SHALL require comparable
fixed measurements. Report sums, signed loss relative to in-phase addition,
coverage and worst dip over the same declared band at each position.
Keep per-seat timing, balance, phase and reflection differences visible.

#### Scenario: Phase changes the sum

- **WHEN** equal contributions differ by 120 degrees
- **THEN** the amplitude equals one contribution with a signed loss of −6.0206 dB within 0.0001 dB
- **AND** distinguish cancellation, silence, measurement floor and missing overlap

#### Scenario: A center improvement hurts another position

- **WHEN** a subwoofer adjustment also changes a neighboring crossover or front sum
- **THEN** show affected sides, combined and adjacent results without a subjective imaging or preference claim

### Requirement: Combine only supported target adjustments

Keep neutral, established, custom, feasible baseline and alternative
targets explicit. Context-specific overrides SHALL require compatible
confirmed inputs. Distinguish relative settings, fixed or continuous
level compensation, environmental masking and protection. Check the
combined settings once against hard limits. Never discover preferences.

#### Scenario: A supplied target belongs to another seat

- **WHEN** the current seat lacks compatible confirmation and noise data and only relative volume is known
- **THEN** retain baseline and reference curves, label relative adjustments, omit the unverified override and masking and refuse duplicate compensation

### Requirement: Test a frozen prediction on independent evidence

Predictions SHALL bind fit inputs, independent positions, exact graph,
conditions, processing order, support, controls, tolerances and uncertainty.
Count each filter and delay once. Keep signed bias, absolute and RMS error
and counterevidence. Recheck withdrawn controls, missing bands and reuse
before assessing agreement or benefit.

#### Scenario: A measurement already includes a protection stage

- **WHEN** predicting the unchanged graph
- **THEN** include the stage once and exclude unsupported inverse bands

#### Scenario: Opposed errors hide in an average

- **WHEN** two equal bands miss by +2 and −2 dB
- **THEN** retain 2 dB RMS and absolute error despite zero mean bias and apply the frozen limits per band
- **AND** a failed control, reused position or stale source cannot establish independent benefit
