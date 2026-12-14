# Spec Delta

## ADDED Requirements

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
