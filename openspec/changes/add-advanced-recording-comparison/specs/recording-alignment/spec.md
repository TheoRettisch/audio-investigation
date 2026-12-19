# Spec Delta

## MODIFIED Requirements

### Requirement: Define the timing origin and direction

Each selection's first frame SHALL define elapsed zero by default.
On the R Hz comparison grid pair A index k with B index k+d(k).
Positive means B occurs later. Give delay in grid frames and seconds,
both source origins and the corresponding difference in file times.
Distinguish assumed origin, supplied shift and estimate. An offset or
trend alone SHALL NOT establish physical latency, clock ownership or
a shared capture clock.

#### Scenario: Unequal crop origins

- **WHEN** a landmark occurs at A frame 60000 and B frame 108120 in 48 kHz crops beginning at 48000 and 96000 respectively
- **THEN** the matching delay is +120 frames or +0.0025 s relative to crop starts, while the file times differ by +1.0025 s
- **AND** exchanging the inputs gives a delay of −120 frames

#### Scenario: Delay grows over time

- **GIVEN** equal nominal rates of 48000 Hz, an initial B delay of +0.5 frame and a relative rate of +50 ppm
- **WHEN** the caller inspects the timing model at A grid row 480000
- **THEN** the predicted delay is +24.5 frames and the nominal B row is 480024.5
- **AND** reversing the relationship uses the inverse map, including the reciprocal rate ratio

### Requirement: Keep the timing reference distinct from the question

The caller SHALL be able to specify a timing channel and absolute reference
interval independently on each recording, including a lead-in outside
the target. Preserve the target selections. Report actual fit support,
target overlap, reuse and transfer assumptions. Use only declared
evidence. Apply one common model across all pairs, a constant integer
delay unless fractional delay or steady drift is explicitly requested.

#### Scenario: The suspected change moves

- **GIVEN** a broadband lead-in on a reference pair establishes a B delay of 120 frames and a later target impulse is 144 frames later in B than A relative to their selection starts
- **WHEN** the caller requests alignment using only that lead-in
- **THEN** all aligned pairs use +120 and the target retains a +24-frame discrepancy
- **AND** a simultaneous unchanged channel stays aligned without fitting either target separately

#### Scenario: The reference is part of the target

- **WHEN** an estimate uses the selected signal that also contains the suspected edit
- **THEN** the result identifies the overlap and warns that alignment can suppress the timing difference being investigated
- **AND** a failed independent reference never triggers a silent retry on the edit

#### Scenario: An edit and a clock trend coexist

- **GIVEN** an independent timing track supports steady drift and a target marker in B moves another 24 source frames beyond the prediction
- **WHEN** the caller applies the drift estimate
- **THEN** the unchanged target aligns and the extra displacement remains measurable on the edited pair
- **AND** neither target contributes to the fit or receives its own correction

### Requirement: Estimate a bounded delay separately from applying it

On request the toolkit SHALL search a declared finite lag range,
using integer grid lags by default. Account for both correlation signs
and real overlapping support. Report range, resolution, method, criteria,
signed peak and plausible alternatives with scores, overlap and separation.
Identify omitted candidates and limits on timing precision. Estimation
alone SHALL leave the timing unchanged. Scores SHALL NOT be presented as
probabilities.

#### Scenario: A delayed inversion

- **WHEN** an aperiodic broadband reference is copied into B 37 frames later with inverted polarity and half the amplitude, with sufficient support throughout a ±100-frame search
- **THEN** the unique supported estimate is +37 with negative correlation, retaining its sign and a resolution of one grid frame
- **AND** an estimate-only request reports no applied shift or polarity change

#### Scenario: A fractional estimate alone

- **WHEN** a caller requests fractional estimation on a distinctive inverted copy delayed by half a frame
- **THEN** a supported result reports the positive fractional delay and negative correlation without changing samples, polarity or pairing
- **AND** a tie between neighboring integer samples of one resolved peak does not by itself establish two possible correspondences

### Requirement: Decline unsupported automatic alignment

The toolkit SHALL distinguish a supported estimate from ambiguous
competing lags, unreliable evidence and impossible estimation. Explain
insufficient variation or support, a search boundary, weak similarity
or inconsistent timing under the requested model as applicable. Apply
an estimate only on explicit request with support. Otherwise withhold
dependent results and preserve the original comparison. Never silently
select a tied peak, substitute zero or switch models.

#### Scenario: Periodic or repeated material

- **WHEN** a tone admits several equally good cycle offsets or repeated identical bursts admit two plausible placements
- **THEN** the result is ambiguous, identifies competing lags and withholds automatic alignment even if one peak has correlation magnitude one

#### Scenario: Featureless evidence

- **WHEN** either reference is constant, silent or too short for the declared minimum support
- **THEN** estimation is impossible for the stated reason with no inferred delay
- **AND** conversion ripple on an originally constant reference supplies no timing evidence

#### Scenario: Little comparable content

- **WHEN** unrelated passages have only weak similarities or the best supported peak is at the search limit
- **THEN** the result identifies unreliable evidence and the failed criterion without asserting unique correspondence

#### Scenario: Inconsistent timing over the reference

- **WHEN** distinct informative regions support incompatible delays under the requested model
- **THEN** the result reports the disagreement and withholds automatic alignment without warping time or silently choosing one region

#### Scenario: Abrupt reference change

- **GIVEN** informative reference windows either side of a step support different delays inconsistent with a steady trend
- **WHEN** steady drift correction is requested
- **THEN** the result exposes the disagreement and withholds correction even if most reference energy lies before the step
- **AND** it does not discard the quieter region, follow the jump or retry with a constant shift

## ADDED Requirements

### Requirement: Show local timing evidence

For fractional and drift requests the toolkit SHALL report local delays
over the declared reference with both source intervals, time anchors,
signed strengths, competing peaks, support and rejection reasons. Account
for all examined windows, unexamined margins and omissions. Retain the
observations when the global model fails. Local shifts SHALL NOT be
applied independently.

#### Scenario: A periodic middle passage

- **WHEN** distinctive material surrounds a periodic passage with several plausible lags
- **THEN** the local record identifies the competing lags and excludes that ambiguous observation from measured support
- **AND** an interpolated prediction there receives no credit as a measurement

### Requirement: Check whether ambiguous windows contradict the fit

Before accepting a fractional or drift estimate the toolkit SHALL
compare each strong ambiguous window with the predicted delay and
polarity using all plausible placements. Disclose the criteria and
withhold the correction and dependent results if none is compatible.
Identify the conflict even outside the preview. Compatible ambiguity
SHALL NOT supply fit support.

#### Scenario: Every plausible placement excludes the prediction

- **GIVEN** matching broadband flanks supporting zero delay and an interior 3 kHz passage at 48 kHz with a ±10-frame search
- **WHEN** B lags by four frames in the periodic passage and the peaks at ±4 exclude zero
- **THEN** the result exposes the contradiction and withholds alignment, dependent gain and corrected plots
- **AND** if the passage instead admits zero alongside ±8 frames it supplies neither a veto nor additional fit support

### Requirement: Establish support for one fractional or drift model

The toolkit SHALL estimate either one constant fractional delay or one
offset plus a constant relative rate in ppm. Report the fit span,
eligible and used windows, distribution over time, residual errors,
applicable bounds and timing uncertainty. Require replicated support,
consistent polarity and agreement with the model across informative
regions. Drift additionally requires a declared rate bound and enough
time separation to check the slope.

#### Scenario: No evidence of drift across the selection

- **WHEN** all usable reference material lies in one short burst
- **THEN** the result explains the inadequate span or replication and withholds drift correction even if the local correlation is perfect

#### Scenario: A steady change exceeds the requested rate bound

- **WHEN** reliable local offsets imply +80 ppm but the caller permits at most 50 ppm in magnitude
- **THEN** the result shows the exceeded bound and withholds correction without clamping the slope

#### Scenario: A reference ends before the target

- **WHEN** a drift fit is supported only on a lead-in disjoint in time from the entire target
- **THEN** the estimate and transfer limitation remain visible but the toolkit withholds a corrected target outside the supported time span
- **AND** a separately requested and supported constant fractional shift can transfer from a lead-in with its stability assumption disclosed

### Requirement: Preserve exact maps under correction

Every corrected comparison SHALL expose the coefficients actually used,
a monotone invertible map to each original and its valid range. Keep
fractional positions distinct from outward-rounded coverage, filter
footprints and fit uncertainty. Report rate conversion, interpolation,
bandwidth, delay compensation, excluded edges and unmatched ranges.
Exclude unsupported rows, padding and drift extrapolation.

#### Scenario: An interval grows on the B clock

- **GIVEN** equal 48 kHz rates, crop starts 48000 and 96000, and the applied relation B(k) = 96000 + 0.5 + 1.00005 k
- **WHEN** the caller maps corrected grid interval [480000, 480001) inside coverage
- **THEN** A covers [528000, 528001) and B runs from 576024.5 to 576025.50005, covered by [576024, 576026)
- **AND** processing the interval across a read boundary preserves both positions and the contributing filter support

#### Scenario: Interpolation needs unavailable neighbors

- **WHEN** nominal overlap exists but no complete corrected row has its full filter footprint inside both permitted selections
- **THEN** the corrected comparison and dependent plot are unavailable with the support reason and the uncorrected evidence remains available
