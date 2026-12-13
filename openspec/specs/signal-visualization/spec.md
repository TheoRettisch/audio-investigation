# signal-visualization Specification

## Purpose

Let an analyst inspect waveform shape and spectral changes at a useful
scale and trace the visible features back to the selected evidence.

## Requirements

### Requirement: Show complete and selected views on demand

On explicit request the toolkit SHALL produce a local waveform or
spectrogram image without a display server. Support the entire recording
by default and validated intervals and ordered channel subsets. Identify
each channel, label absolute source time with units and retain the exact
frame extent, source identity, clock, decoder caveats and view settings
with the result. Use a common time axis for matching selections.

#### Scenario: Zooming in does not move the event

- **WHEN** a marker at frame 60000 in a 48 kHz three-channel recording is viewed in the full waveform and in both views of [48000, 76800) with channels [2, 0]
- **THEN** the crop spans 1.000 to 1.600 s with channel 2 first and channel 0 second, and the marker's source time remains 1.250 s
- **AND** spectral cells covering the marker can be traced to their original analysis windows, with no contribution from channel 1

#### Scenario: No image was requested

- **WHEN** a caller requests only event candidates or spectral measurements
- **THEN** no figure, plot file, image viewer or presentation is required or started

### Requirement: Preserve waveform extrema and amplitude scale

Waveforms SHALL label signed linear FS, include the actual range even
beyond nominal full scale and keep channels comparable. Show individual
sample positions at close zoom. Where multiple frames share a display
column, preserve both extremes, identify the reduction and give the
column's source bounds. Never attribute a precise onset to an overview
column alone.

#### Scenario: A spike would vanish under subsampling

- **WHEN** a display column covers 1000 samples containing +1.25 and −0.75 FS excursions among zeros
- **THEN** the overview spans both excursions without clipping, averaging them away or normalizing the channel
- **AND** a sample-level crop places each excursion at its actual frame and value

#### Scenario: The last frame lies in a short final group

- **WHEN** the final selected frame is the only nonzero sample
- **THEN** the final group includes it and ends at the exclusive selection stop, even for a one-frame waveform

### Requirement: Keep spectrogram values interpretable

Spectrograms SHALL share the numerical spectral grid and scaling. Label
frequency in Hz and show a color scale with quantity, units, reference,
limits and display floor. Disclose temporal and frequency aggregation,
slice support, unresolved edges and missing coverage. Use comparable
scales across displayed channels. Display reduction SHALL NOT alter
numerical results or imply finer precision than the analysis supports.

#### Scenario: A short high-band feature

- **WHEN** only one of many slices in a display column contains a prominent 17 kHz component in 48 kHz audio
- **THEN** the overview retains that feature in the containing time and frequency cell and identifies the peak reduction
- **AND** a finer view with the same spectral settings agrees with the contributing density and time support before color clipping

#### Scenario: Silence differs from unavailable analysis

- **WHEN** a complete window of silence is plotted
- **THEN** zero power is shown at the disclosed display floor while its underlying logarithmic value remains non-finite and absent from numeric JSON
- **AND** a request with no complete window gives an insufficient-support result and no misleading silent image

### Requirement: Plot a named comparison on demand

The toolkit SHALL provide headless comparative waveform and spectrogram
PNGs for the original or a requested available derived comparison. Show
corresponding panels on a shared elapsed-time axis. Identify A and B,
source channels, absolute origins, units, timing basis, shifts, conversions
and gains. Distinguish paired, unmatched and excluded regions. Retain the
mapping from displayed times to absolute source frames and seconds. Make
no automatic plot or fallback to another basis.

#### Scenario: An offset is visible before alignment

- **GIVEN** two 48 kHz selections starting at A frame 48000 and B frame 96000 with peaks at 60000 and 108120 respectively
- **WHEN** the caller requests the original waveform and separately the waveform with a +120-frame B delay applied
- **THEN** the original peaks are at elapsed 250 and 252.5 ms and the shifted peaks share the 250 ms position
- **AND** both results retain the same two absolute peak coordinates and the shifted view identifies B's unmatched leading 120 frames

#### Scenario: Only A covers the last second

- **WHEN** an original comparison plots a three-second selection against a two-second selection
- **THEN** the last second remains visible in A and the corresponding region in B is marked unavailable without a fabricated zero trace or floor

### Requirement: Preserve comparable scales and support across recordings

Comparative waveforms SHALL share signed FS limits and preserve extrema.
Comparative spectrograms SHALL share a physical frequency band, density
reference, color limits and floor. Disclose each aperture, resolution,
support and display reduction. Map each reduced cell to its contributing
windows or frame bounds. A display transform SHALL NOT change a measurement
or normalize away a difference.

#### Scenario: A single excursion would disappear

- **WHEN** one reduced waveform column includes a +1.25 FS sample in A and its +0.625 FS counterpart in B
- **THEN** the scale includes the larger value and preserves the factor of two, with the original frame range recoverable for each column

#### Scenario: Different clocks share a spectral band

- **WHEN** A at 44.1 kHz and B at 48 kHz show a short 1 kHz feature in the same original time region with 100 ms analysis windows
- **THEN** both panels place that feature on the shared Hz scale and retain their 4410- and 4800-frame supports respectively
- **AND** insufficient window support on either side prevents publication of a misleading comparative spectrogram
