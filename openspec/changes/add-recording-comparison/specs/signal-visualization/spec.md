# Spec Delta

## ADDED Requirements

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
