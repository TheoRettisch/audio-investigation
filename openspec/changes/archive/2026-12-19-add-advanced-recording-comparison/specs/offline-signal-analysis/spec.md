# Spec Delta

## ADDED Requirements

### Requirement: Select advanced timing explicitly

Python `compare` and the CLI SHALL accept equivalent `timing_model` and
`--timing-model` choices of `integer` (default), `fractional` and `drift`.
The last two require estimation or alignment and a finite lag search.
Drift also requires a positive `max_drift_ppm` or `--max-drift-ppm`.
Preserve integer defaults, supplied whole-frame delays and existing
reference and conversion rules. Bind the model, settings and method
revision to the comparison identity.

#### Scenario: Explicit drift with asymmetric inputs

- **WHEN** a caller supplies a WAV and described raw PCM with unequal crop origins, a reordered mapping, independent reference channels, `--align --timing-model drift --max-lag-frames 64 --max-drift-ppm 100`
- **THEN** the CLI uses the specified original indices, origins, bounds and model, and returns the same strict JSON summary as Python for the same request
- **AND** changing only the drift bound produces a different comparison identity

#### Scenario: Existing calls retain integer behavior

- **WHEN** a caller uses the existing estimate or alignment options with no new settings
- **THEN** the whole-frame search, refusal rules, timing fields, derived views and export choices retain their existing meaning without automatic drift fitting

#### Scenario: Conflicting options on flat input

- **WHEN** the caller combines a supplied integer lag with fractional estimation or requests drift without a valid rate bound
- **THEN** the toolkit reports invalid analysis before testing signal suitability and publishes no output

### Requirement: Expose corrected measurements and paired spectral evidence

Both interfaces SHALL expose `phase_coherence` or `--phase-coherence`
independently of timing searches, with a selectable band and window.
An applied advanced correction SHALL produce a separate `corrected`
view usable for measurements and named plots. Report estimated and
applied coefficients separately with units and reasons for absent
results. A valid request lacking evidence SHALL retain independent
results without silently changing basis.

#### Scenario: Unequal nominal rates

- **WHEN** phase and coherence are requested on unequal-rate recordings without explicit rate conversion
- **THEN** the result retains the native measurements and gives the missing common grid as the limitation
- **AND** explicit conversion permits analysis only on the supported shared grid

#### Scenario: A reference is inconclusive

- **WHEN** the caller requests drift alignment, phase and coherence, and a corrected waveform but competing offsets prevent correction
- **THEN** the command succeeds with the original comparison, available uncorrected spectral evidence, the timing limitation and an unavailable export
- **AND** no PNG or listening state is created

### Requirement: Keep the full diagnostics available on request

The comparison SHALL provide bounded summaries with counts, representative
observations, exclusions and omissions. On request through Python or
`compare --details` publish local JSON with the same comparison identity
and complete requested local timing and phase/coherence records, including
unsupported observations. Retain bounded working memory at fixed settings
and existing fresh-output and source-close guarantees.

#### Scenario: The conflict is outside the preview

- **WHEN** one informative window absent from the preview contradicts the drift fit
- **THEN** it still affects the timing decision and appears with both source locations and its discrepancy in requested detail
- **AND** the same analysis without detail has the same decision and comparison identity and creates no file

#### Scenario: A source fails its closing check

- **WHEN** a source validation error propagates after detail preparation
- **THEN** no detail file or success output is published and the existing error identifies the affected side

### Requirement: Keep advanced correction separate from listening copies

Matched WAV export and listening preparation SHALL retain their original,
common-rate and fixed integer alignment choices. Reject a request to render
the new corrected basis without rounding the model to whole frames,
substituting original timing, publishing either copy or adding listening
work. A numerical gain fit remains separate from listening gain.

#### Scenario: A corrected view exists only for analysis

- **WHEN** a supported fractional comparison is passed to matched preparation with `basis="corrected"`
- **THEN** the caller receives an invalid analysis error and neither member becomes a listening item
- **AND** an explicit original-basis request remains available with the original maps and shared protective gain

### Requirement: Explain the timing distinction in the skill

The skill SHALL distinguish gradual drift, local discrepancies and
uncertain correspondence. Preserve the baseline, explain the reference,
any fitting on the suspected effect and any withheld correction. Identify
the pair, timing and frequency support for phase or coherence claims.
Check local departures before describing stability over time.
Continue independent numerical work if listening is unavailable.

#### Scenario: Did an edit move or did the clocks drift

- **WHEN** the reference supports a gradual change and a mapped target retains an additional displacement
- **THEN** the answer gives the trend and remaining displacement separately, identifies both original locations and states the transfer assumption
- **AND** it leaves physical cause and audibility open without independent evidence

#### Scenario: A user asks whether two channels stay in phase

- **WHEN** the average angle is near zero but one excited window departs by half a turn
- **THEN** the skill reports the departure, location, window duration and gaps and withholds a claim of continuous agreement
