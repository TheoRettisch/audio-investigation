# recording-alignment Specification

## Purpose

Establish when one timing offset can relate two selected passages, and
let a caller recover the original coordinates and limitations of that
relationship.

## Requirements

### Requirement: Define the timing origin and direction

The toolkit SHALL use each selection's first frame as its own elapsed
zero by default. For a common grid of R Hz, signed delay d pairs A index k
with B index k+d. Positive means B occurs later. Give d in grid frames
and d/R in seconds, both absolute source origins and the corresponding
difference in file times. Distinguish the assumed origin, a supplied shift
and an estimate. A recording offset alone SHALL NOT establish physical
latency or a shared capture clock.

#### Scenario: Unequal crop origins

- **WHEN** a landmark occurs at A frame 60000 and B frame 108120 in 48 kHz crops beginning at 48000 and 96000 respectively
- **THEN** the matching delay is +120 frames or +0.0025 s relative to crop starts, while the file times differ by +1.0025 s
- **AND** exchanging the inputs gives a delay of −120 frames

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
interval independently on each of the same two recordings, including an
explicit lead-in outside the target. Preserve the target selections. Report
the actual fit support, its relation to the targets, any reuse of material
under investigation and the assumptions needed to transfer a delay. Use
only the declared evidence. Apply at most one constant integer delay across
all mapped pairs.

#### Scenario: The suspected change moves

- **GIVEN** a broadband lead-in on a reference pair establishes a B delay of 120 frames and a later target impulse is 144 frames later in B than A relative to their selection starts
- **WHEN** the caller requests alignment using only that lead-in
- **THEN** all aligned pairs use +120 and the target retains a +24-frame discrepancy
- **AND** a simultaneous unchanged channel stays aligned without fitting either target separately

#### Scenario: The reference is part of the target

- **WHEN** an estimate uses the selected signal that also contains the suspected edit
- **THEN** the result identifies the overlap and warns that alignment can suppress the timing difference being investigated
- **AND** a failed independent reference never triggers a silent retry on the edit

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

On request the toolkit SHALL search a declared finite range of integer
lags on the comparison grid, accounting for both signs of correlation and
actual overlapping reference support. Report the range, resolution, method
and criteria, signed peak and plausible alternatives with scores, overlap
and separation. Identify omitted candidates and limits on timing precision.
Estimation alone SHALL leave the timing unchanged. Scores SHALL NOT be
presented as probabilities.

#### Scenario: A delayed inversion

- **WHEN** an aperiodic broadband reference is copied into B 37 frames later with inverted polarity and half the amplitude, with sufficient support throughout a ±100-frame search
- **THEN** the unique supported estimate is +37 with negative correlation, retaining its sign and a resolution of one grid frame
- **AND** an estimate-only request reports no applied shift or polarity change

### Requirement: Decline unsupported automatic alignment

The toolkit SHALL distinguish a supported estimate from ambiguous competing
lags, unreliable evidence and impossible estimation. Give reasons including
insufficient variation or support, a search boundary, weak similarity or
inconsistent local timing as applicable. Only an explicit alignment request
with a supported estimate can apply an estimated shift. Otherwise withhold
dependent results and preserve the original comparison. Never silently
select a tied peak or substitute zero.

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

- **WHEN** distinct informative regions support incompatible delays
- **THEN** the result reports the disagreement and withholds automatic alignment without warping time or silently choosing one region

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
