# signal-statistics Specification

## Purpose

Measure the levels and relationships of the original selected channels
with enough information to interpret digital limits, silence and dynamics.

## Requirements

### Requirement: Measure each selected channel at the source rate

For every selected channel in order, the toolkit SHALL report its source
index and role, absolute sample peak, RMS including DC and signed arithmetic
mean (DC offset) in linear FS across all selected frames. It SHALL use
the foundation's binary64 values without gain, resampling, mixing or
clamping. Peak and RMS SHALL also use 20 log10 of amplitude relative to
1 FS in dBFS, with no sine correction. Sample peaks SHALL be identified
separately from true peaks.

#### Scenario: Programme loudness is unavailable

- **WHEN** a valid selection has an unsupported loudness clock, unresolved assignments or only excluded channels
- **THEN** all applicable signal statistics still cover every selected channel and frame at the recorded rate
- **AND** supplying valid loudness assignments changes neither these measurements nor the source roles

#### Scenario: An offset and one negative excursion

- **WHEN** a channel contains only [−1, 0.5, 0.5, 0.5] FS
- **THEN** its peak is 1 FS or 0 dBFS, its RMS is √7/4 FS and its DC offset is +0.125 FS

#### Scenario: A full-scale sine

- **WHEN** a channel repeats [0, 1, 0, −1] FS for an integer number of cycles
- **THEN** the peak is 0 dBFS and RMS is approximately −3.0103 dBFS

#### Scenario: Only the final sample is selected

- **WHEN** the last frame of a float recording is selected alone and reads −1.25 FS
- **THEN** peak and RMS are both 1.25 FS (about +1.9382 dBFS) and DC is −1.25 FS

### Requirement: Report representation-specific clipping evidence

For signed B-bit PCM the toolkit SHALL count samples at each native
endpoint, −2^(B−1) and 2^(B−1)−1, separately per channel. For float and
decoded MP3 it SHALL distinguish counts at |x| = 1 FS and |x| > 1 FS
from unavailable integer rail counts. It SHALL identify these as
indicators only. Counts alone SHALL establish neither the presence nor
absence of prior clipping, intersample overload or audible distortion.

#### Scenario: The positive rail is below unity

- **WHEN** packed signed 24-bit values are [8388606, 8388607, 8388607, −8388608]
- **THEN** two samples reach the upper endpoint and one reaches the lower endpoint
- **AND** rounding the near-rail sample for display does not change those counts

#### Scenario: A float crosses the reference

- **WHEN** the channel contains [−1.25, 1, −1, 0.999] FS
- **THEN** two samples are at nominal full scale and one exceeds it, with no claim of saturation

### Requirement: Quantify exact digital silence

The toolkit SHALL count zero-valued samples per channel and frames where
all selected channels are simultaneously zero, with the selected frame
count as denominator. Only an entirely zero extent SHALL qualify as
digitally silent for that view. No epsilon, noise floor or loudness gate
SHALL substitute for zero. Aggregate counts SHALL NOT imply a contiguous
gap, dropout or perceptual silence.

#### Scenario: Two channels are quiet at different times

- **WHEN** the selected channels contain [0, 0, 1] and [1, 0, 0] in signed PCM words
- **THEN** each has two zeros out of three frames, only one frame is jointly zero and neither channel is digitally silent

#### Scenario: A silent channel

- **WHEN** all samples on a channel are zero
- **THEN** its linear peak, RMS and DC are zero, and its logarithmic levels indicate zero amplitude without a finite dB floor

### Requirement: Distinguish quiet windows from zeros

On request the toolkit SHALL report per-channel counts of complete
windows with RMS at or below a caller-supplied finite threshold in dBFS,
including zero windows. Use consecutive rectangular windows of
max(1, round-half-up(rate_hz / 10)) frames from the selection start.
Report the threshold, actual width, complete count and unused tail length.
Without a threshold the toolkit SHALL make no threshold-based finding.

#### Scenario: A quiet crop ends mid-window

- **WHEN** a 48 kHz crop has 4800 frames at 0.125 FS, 4800 at 0.25 FS and 12 zeros, with a threshold of −15 dBFS
- **THEN** one of two windows is quiet and 12 frames are excluded from that count
- **AND** all 9612 frames contribute to full-interval RMS and zero counts

#### Scenario: Fixed windows at a fractional tenth of a second

- **WHEN** 6615 frames are selected at 11025 Hz
- **THEN** five complete 1103-frame windows leave 1100 frames unused for window statistics, independently of the loudness block grid

### Requirement: Distinguish crest factor from variation over time

The toolkit SHALL report per-channel crest factor in dB (peak level
minus RMS level) and a descriptive dynamic range in dB (P90 minus P10
of window RMS levels). Use the same complete windows as for quiet counts,
including zeros and independent of the quiet threshold. Report the count
and both percentiles at exact one-based ranks ceil(p × count) when at
least ten windows exist. Otherwise report insufficient support. With a
zero reference, give the reason and no finite ratio.

#### Scenario: Two sustained levels

- **WHEN** five complete windows have constant magnitude 0.125 FS and five have constant magnitude 0.5 FS
- **THEN** the window spread is about 12.0412 dB and the whole-selection crest factor is about 2.7470 dB

#### Scenario: Nearest ranks across read boundaries

- **WHEN** twelve complete windows in arbitrary order have distinct RMS values 1/16 through 12/16 FS in steps of 1/16
- **THEN** P10 and P90 are 2/16 and 11/16 FS and the spread is about 14.8073 dB regardless of read boundaries
- **AND** any requested window detail retains the original time order

#### Scenario: A short or silent lower tail

- **WHEN** there are only nine windows, or the tenth percentile is zero with ten or more windows
- **THEN** the spread is unavailable with the corresponding reason, while a nonzero selection still has a crest factor

### Requirement: Compare simultaneous samples by source channel

The toolkit SHALL compare the first selected channel A with each other
selected channel B, reporting both indices, signed RMS level difference
(A minus B in dB) and dimensionless zero-lag Pearson correlation after
subtracting each mean. A zero RMS makes the difference unavailable.
Fewer than two frames or a constant channel makes correlation unavailable.
Mono SHALL yield no pairs. No alignment or physical polarity conclusion
SHALL be implicit.

#### Scenario: A quieter inverted reference

- **WHEN** selection [2, 0] has a varying signal on channel 2 equal to −0.5 times channel 0
- **THEN** pair (2, 0) has correlation −1 and a difference of approximately −6.0206 dB
- **AND** reversing the selection reverses only the sign of the level difference among these two measurements

#### Scenario: A constant is not an uncorrelated signal

- **WHEN** channel A is a nonzero constant and channel B varies with the same RMS
- **THEN** their difference is 0 dB and correlation is undefined due to zero variance
