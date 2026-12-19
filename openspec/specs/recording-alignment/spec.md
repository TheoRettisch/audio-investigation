# recording-alignment Specification

## Purpose

Establish when one timing offset can relate two selected passages, and
let a caller recover the original coordinates and limitations of that
relationship.

## Requirements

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

### Requirement: Make sample-rate conversion an explicit comparison

For unequal rates the toolkit SHALL require explicit conversion for
samplewise alignment and residuals. Use a separate comparison at the lower
nominal rate with anti-alias filtering. Preserve its zero-shift result
before any timing adjustment. Disclose input and output rates, exact ratio,
usable bandwidth, filter support, extension, delay and compensation. Exclude
unsupported edges. If conversion lacks support retain native evidence and
state the limitation.

#### Scenario: A high component could masquerade as a shared cue

- **WHEN** A at 48 kHz and B at 96 kHz contain the same 2 kHz probe and B also contains a 46 kHz component
- **THEN** the 48 kHz comparison suppresses the fold onto 2 kHz within the stated rejection tolerance and identifies the excluded band
- **AND** the original B measurement still includes the high component

#### Scenario: Too little material for the filter

- **WHEN** no converted sample has full filter support inside a selected interval
- **THEN** the converted pair and derived delay are unavailable with the edge exclusions, without treating padded values as evidence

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

### Requirement: Limit the alignment claim to the evidence

The toolkit SHALL report support for timing on the reference separately
from similarity on each mapped target. Identify any transfer of timing
outside the fitted interval or to other channels. Keep measurements on
the transferred grid conditional on that assumption. A supported offset
alone SHALL NOT establish shared content, a common event or stable timing
throughout the recordings.

#### Scenario: Common timing track but different takes

- **WHEN** external reference tracks within A and B support one offset but a mapped pair contains independent signals with weak correlation at that offset
- **THEN** the result retains the reference estimate and the pair's measured residual while flagging weak similarity on the pair
- **AND** a coincident attack cannot establish the same performance, a new defect or a polarity change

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

### Requirement: Account for overlap at each shift

For every applied or caller-supplied shift the toolkit SHALL report the
actual paired range, contributing source intervals, sample count and
unmatched leading and trailing regions on both sides. Exclude padding,
invalid filter support and samples beyond either stop without wrapping.
A supplied offset SHALL remain a conditional comparison even when an
estimate would be inconclusive. Empty overlap SHALL yield no paired
measurements, plots or excerpts on that basis.

#### Scenario: A positive shift loses both ends

- **WHEN** A has 1000 frames and B has 900 at the same rate and the caller supplies +100
- **THEN** A [0, 800) pairs with B [100, 900), leaving B [0, 100) and A [800, 1000) unmatched
- **AND** the supplied shift carries no claim of independent verification

#### Scenario: A shift reaches the exclusive stop

- **WHEN** the supplied delay equals B's length on the common grid
- **THEN** all target material is unpaired on that basis and the original zero-shift result remains available

### Requirement: Map derived positions to both sources

Every derived time or interval SHALL retain an invertible nominal time
map to each contributing source with channel, rate, crop, grid origin,
shift and any residual filter delay. Give exact fractional positions and
outward-rounded half-open frame bounds confined to the source selection.
Distinguish nominal coverage, filter footprint, rounding and timing
uncertainty. Retain raw interpretation and decoded timeline caveats.

#### Scenario: A converted residual peak

- **GIVEN** A begins at 44100 at 44.1 kHz and B at 96000 at 48 kHz, with delay +441 on the 44.1 kHz grid
- **WHEN** an interior residual spans grid indices [4410, 4411) relative to A's start
- **THEN** nominal source bounds are A [48510, 48511) and B [101280, 101282) after outward rounding
- **AND** the next B position is exactly 101280 + 160/147 before rounding, with filter support reported separately

#### Scenario: A decoded landmark

- **WHEN** one aligned selection is MP3
- **THEN** all of its coordinates identify the decoder's emitted frames and disclose uncertainty about encoder delay and padding before decoding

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
