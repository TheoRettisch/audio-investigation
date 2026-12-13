# Spec Delta

## ADDED Requirements

### Requirement: Prepare corresponding passages from a comparison

On request the toolkit SHALL prepare two equal-duration mono PCM16 WAVs
for a specified mapped pair and passage on the original or explicitly
selected supported timing basis. Select from both originals using the
comparison maps. Keep the chosen delay fixed throughout. Use equal output
rates, speed and presentation settings and a common usable band. Retain
the comparison identity, requested and actual spans, unavailable margins,
render identities and separate source maps.

#### Scenario: An independent reference preserves a later change

- **GIVEN** 48 kHz selections starting at A frame 48000 and B frame 96000 with an established B delay of +120 frames
- **WHEN** the caller requests aligned copies for A [57600, 62400) at 24 kHz and normal speed
- **THEN** B contributes [105720, 110520) and both copies contain 2400 frames
- **AND** output frame 1200 maps to A frame 60000 and B frame 108120, while a B impulse at 108144 remains 12 output frames later

#### Scenario: Rate conversion limits the common passage

- **WHEN** a requested boundary falls between B source frames
- **THEN** both copies use the same contained duration with any inward adjustment and timing uncertainty disclosed on both timelines
- **AND** if no usable common passage remains, neither copy is produced

#### Scenario: No supported alignment

- **WHEN** the requested aligned pair depends on an ambiguous estimate
- **THEN** the result explains why preparation is unavailable without choosing an offset, substituting the original timing or adding listening work

### Requirement: Preserve relative level and polarity in matched copies

Matched listening copies SHALL use a single requested gain and joint
protective attenuation based on both processed peaks. Preserve the
original relative levels and signs within filtering and quantization
limits. Report bandwidth, actual gains, headroom and edge limitations.
A numerical gain match SHALL NOT silently carry over into presentation.
Preparation alone SHALL create no receipt, judgment or listening charge.

#### Scenario: A numerical match concealed a level difference

- **WHEN** A contains a varying signal peaking at 1.25 FS, B equals −0.5 times A, and the numerical comparison also reports a factor of two for B
- **THEN** same-rate copies prepared at requested unity gain receive the same protective attenuation without clipping and B retains its opposite sign and half amplitude within PCM16 rounding
- **AND** the numerical adjustment stays separate from both render histories

#### Scenario: A cue would be lost

- **WHEN** a requested 17 kHz cue cannot survive the chosen 24 kHz output
- **THEN** preparation refuses that setting for the pair and leaves the source measurement available without claiming the cue was inaudible
