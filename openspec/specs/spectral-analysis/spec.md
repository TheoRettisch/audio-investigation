# spectral-analysis Specification

## Purpose

Measure frequency content and its variation in time on the original
recording, with enough context to judge resolution and plausible origins.

## Requirements

### Requirement: Measure spectra on a reproducible source grid

The toolkit SHALL provide a spectrum aggregated over time and short-time
spectra per selected source channel without mixing or resampling. Give
absolute frame support for every time slice, its time reference, frequency
coordinates in Hz, sample rate, selected band, window placement and
effective coverage including any exceptional final hop. Exclude samples
outside the selection and distinguish insufficient support from silence.

#### Scenario: A tone changes during a crop

- **GIVEN** channel 2 at 48 kHz contains 1 kHz over [48000, 52800) and 3 kHz over [52800, 57600) with a stronger decoy outside
- **WHEN** the crop [48000, 57600) uses 2400-frame nonoverlapping windows
- **THEN** four slices start at 48000, 50400, 52800 and 55200 and their dominant lines are respectively 1000, 1000, 3000 and 3000 Hz within one bin
- **AND** both lines appear in the aggregate without the decoy

#### Scenario: The requested aperture exceeds available audio

- **WHEN** 479 frames are selected with an explicit 480-frame window
- **THEN** the measurement reports insufficient support, no complete slice and no inferred floor or absent tone
- **AND** no implicit extension or shorter observation satisfies that request

### Requirement: Select and disclose resolving power

The toolkit SHALL allow selection of window family and length, hop, FFT
length and frequency range. Report effective values, overlap, detrending,
edge treatment, padding, averaging, bin spacing and a window-dependent
measure of resolution. Defaults SHALL account for source rate and available
duration. Distinguish time sampling from temporal support and frequency
sampling from ability to resolve nearby components.

#### Scenario: Denser bins without a longer observation

- **WHEN** 4800 source frames at 48 kHz use a periodic Hann window and the FFT length rises from 4800 to 19200
- **THEN** spacing changes from 10 Hz to 2.5 Hz, while the 100 ms support and 15 Hz equivalent noise bandwidth remain unchanged
- **AND** a 5 Hz separation alone does not justify identifying two resolved peaks with either grid

#### Scenario: A request crosses Nyquist

- **WHEN** the requested upper band edge exceeds half the recorded rate, the transform is shorter than the window or the hop is zero
- **THEN** the request fails as invalid analysis without silently changing any parameter

### Requirement: Give calibrated digital amplitude and power density

The toolkit SHALL distinguish line amplitude in FS from one-sided power
spectral density in FS²/Hz. Report the reference, logarithmic convention,
window normalization and treatment of DC and Nyquist. Combine powers
in linear units before logarithmic display. Preserve true zeros and
identify leakage or amplitude uncertainty for unresolved or off-bin peaks.

#### Scenario: A resolved sinusoid

- **WHEN** an isolated 1 kHz sine of 0.5 FS peak fills a 4800-frame periodic Hann window at 48 kHz on its natural FFT grid
- **THEN** the line reads 0.5 FS peak or about −6.0206 dBFS and the density integrated over all bins is 0.125 FS²
- **AND** increasing only FFT padding preserves that integrated power

#### Scenario: The two endpoints have no reflected partner

- **WHEN** a rectangular window of even length covers alternating values 0.375 and 0.125 FS with no detrending or padding
- **THEN** the DC amplitude is 0.25 FS and the Nyquist amplitude is 0.125 FS
- **AND** all-zero input gives zero linear power, no prominent peaks and no fabricated finite dB level

### Requirement: Assess harmonic relationships and interference candidates

The toolkit SHALL locate prominent lines with levels, local contrast and
persistence over time. With a supplied fundamental, report resolved
harmonic matches, orders, offsets and tolerance in Hz tied to the
observation. Distinguish unmatched lines and ambiguous matches. Flag
possible narrowband interference with supporting measurements, without
asserting a device fault, distortion or the origin of a tone.

#### Scenario: An unrelated persistent line

- **GIVEN** 1 s of stationary tones at 500, 1000, 1500 and 2130 Hz, all well above background at 48 kHz
- **WHEN** the caller specifies 500 Hz as the reference and 100 ms Hann windows with 10 Hz bin spacing
- **THEN** the first three lines match orders 1, 2 and 3 and the 2130 Hz line remains separate with its observed support and level
- **AND** persistence invites checking for interference while an intentional tone remains possible

### Requirement: Qualify estimates of the noise floor

The toolkit SHALL estimate a representative background density per channel
in a stated band and time interval. Disclose the statistic, units,
averaging, treatment of strong lines, included support and sensitivity to
leakage or programme content. Withhold unsupported estimates with a reason.
A recording's background estimate SHALL NOT imply a calibrated device
noise floor.

#### Scenario: A narrow line rises over a background

- **WHEN** the same broadband noise is measured with and without a strong resolved tone in the band
- **THEN** the analysis distinguishes the line from the background and identifies which bins contributed to the estimate
- **AND** doubling the entire waveform at unchanged settings raises a supported density estimate by approximately 6.02 dB

#### Scenario: No background bins remain

- **WHEN** the selected band contains only the excluded main lobe of a tone
- **THEN** the floor is unavailable for insufficient background support and the measured line remains reportable

### Requirement: Test possible folding against an explicit hypothesis

For a proposed above-Nyquist component the toolkit SHALL relate its
predicted fold at the specified source rate to observed lines, report the
assumption, match tolerance and contrary or insufficient evidence. Keep
measured frequencies distinct from hypothetical input frequencies. A
matching line alone SHALL NOT establish aliasing or a unique original.

#### Scenario: Two sources could produce the same line

- **WHEN** a caller tests a possible 31000 Hz component against a measured 17000 Hz line sampled at 48000 Hz
- **THEN** the analysis gives the predicted 17000 Hz fold and leaves a genuine in-band tone as an alternative
- **AND** a matched control containing only 13000 Hz at adequate resolution offers no matching line at the predicted frequency

### Requirement: Decide frequency boundaries before rounding measurements

The toolkit SHALL use exact bin centers and window-dependent first-null
distances for inclusive band, harmonic and folding decisions. Interpret
validated Hz settings consistently by their decimal values. Apply the
same band limits to native centers counted toward background support.
FFT padding SHALL change the spacing of sampled frequencies without
narrowing the resolving width or adding independent native centers.

#### Scenario: An edge coincides only with the displayed value

- **GIVEN** a 1323-frame window at 44100 Hz without padding and no excluded lines
- **WHEN** the requested band runs from 33.333333333333336 Hz to 100 Hz inclusive
- **THEN** bin 1 at exactly 100/3 Hz falls below the lower edge and bin 3 at exactly 100 Hz is included
- **AND** bins 2 and 3 supply two in-band centers for both the spectrum and the background count

#### Scenario: Symmetric lines meet a fractional tolerance

- **GIVEN** a 1323-frame Hann window at 44100 Hz with prominent lines at native bins 28 and 32
- **WHEN** the caller tests a 1000 Hz fundamental and a 43100 Hz hypothesis that folds to 1000 Hz
- **THEN** both lines are exactly 200/3 Hz from the target and qualify for each frequency test, leaving the associations ambiguous
- **AND** moving a target slightly above 1000 Hz puts only the lower line outside that tolerance

#### Scenario: Padding samples a narrow background more densely

- **WHEN** a caller pads the transform while keeping the same window and a band containing too few native centers for a background estimate
- **THEN** the extra FFT bins alone cannot qualify the estimate and the first-null half-width in Hz is unchanged
