# Spec Delta

## ADDED Requirements

### Requirement: Plot the measured correction

A corrected waveform or spectrogram SHALL use the exact applied model,
mapped pair, paired rows, filters and levels of the requested comparison
view on the elapsed A grid. Identify fractional offset, rate, valid span,
excluded margins and any subsequent gain. Retain the timing assumptions
and comparison identity. If the requested view lacks support, explain
why and publish no substitute.

#### Scenario: An edit survives drift correction

- **GIVEN** a reference that supports drift, one unchanged pair and a second pair with a later edit
- **WHEN** the caller requests a corrected waveform of the second pair
- **THEN** the panels retain the measured displacement of the edit, show common time and amplitude scales and identify the original channels
- **AND** the figure uses the comparison fit without aligning either panel to its own peak

#### Scenario: A requested correction was only estimated

- **WHEN** an estimate exists but the caller requests a corrected plot without applying it
- **THEN** the original measurements and estimate remain available and no corrected or fallback PNG is published

### Requirement: Recover original support from a corrected display

The plot result SHALL map each displayed column or spectral cell through
the applied timing relation to both source clocks. Identify the grid
bounds, nominal fractional endpoints, outward-rounded source bounds,
filter support and display reduction. Keep frequency labels on the
displayed grid and disclose the usable band after correction.

#### Scenario: A reduced late spectral cell

- **WHEN** a corrected spectrogram groups several windows near the end of a drifting recording
- **THEN** the cell maps to the contributing windows including the actual final hop, and the B bounds incorporate accumulated drift at both ends
- **AND** the cell cannot claim evidence from a trimmed filter edge or exact onset timing from the displayed maximum
