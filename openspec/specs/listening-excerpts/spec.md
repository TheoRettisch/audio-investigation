# listening-excerpts Specification

## Purpose

Prepare listening copies that preserve a verifiable connection between
what was presented and the supplied recording.

## Requirements

### Requirement: Render a validated selection offline

Python and the thin CLI SHALL prepare a playable copy and equivalent
machine-readable provenance from a complete recording or a selected
half-open source interval and ordered channels. Both SHALL use the
foundation's input validation, raw description, binary64 linear FS values
and selection semantics. Only requested outputs belong in the caller's
workspace. Originals and unmodified comparisons SHALL remain available.

#### Scenario: An entire file is requested

- **WHEN** a caller supplies a supported recording without frame bounds
- **THEN** the requested source extent runs from frame zero through the last frame and any conversion for presentation is disclosed
- **AND** preparation works without Codex and makes no listening claim

#### Scenario: Ordered raw channels matter

- **WHEN** the CLI renders a nonzero crop of explicitly described three-channel raw PCM using channels 2 and 0 in that order
- **THEN** the copy and summary agree with the equivalent Python rendering, including source interpretation, absolute bounds and channel order

#### Scenario: A selection or render fails

- **WHEN** a channel is invalid or the output cannot be completed
- **THEN** callers receive a distinguishable actionable error, the CLI exits nonzero without success output and no partial copy becomes eligible for presentation

### Requirement: Make channel contributions explicit

The renderer SHALL support individual channels and explicit linear mixes
with finite weights bound to ordered source indices, including mid
`(A+B)/2` and side `(A-B)/2`. It SHALL retain the contributing indices,
weights and known roles for each output, leave unknown roles unknown and
disclose any downmix. A mix SHALL NOT stand in for independent listening
to its component channels.

#### Scenario: A cue cancels

- **WHEN** channels A and B have a shared tone and a transient of equal magnitude and opposite sign
- **THEN** mid retains the tone and cancels the transient, side retains the transient with A's sign and cancels the tone, and solo copies retain their respective polarity

### Requirement: Control speed, pitch and bandwidth

The renderer SHALL support normal playback and positive speed changes
that scale pitch and duration reciprocally. It SHALL anti-alias before
effective downsampling, including speed-up, and record the actual speed,
rates, filters and bandwidth limitations. It SHALL reject invalid speeds
and flag an unusable passband before presenting a copy for a specified cue.

#### Scenario: Quarter speed

- **WHEN** a 1 kHz burst pair 40 ms apart is rendered at quarter speed
- **THEN** the copies of the bursts are 160 ms apart at 250 Hz within documented rendering tolerances and their source separation remains 40 ms

#### Scenario: A high component would fold into the passband

- **WHEN** a 48 kHz source with 2 kHz and 14 kHz tones is rendered at 16 kHz at normal speed
- **THEN** the renderer retains the 2 kHz tone and suppresses the 14 kHz contribution that would alias onto it
- **AND** a 14 kHz only control has no material 2 kHz alias under the declared filter tolerance

### Requirement: Translate an isolated band

The renderer SHALL isolate a requested source band before translation,
shift it by a stated signed offset in Hz, suppress unwanted images and
retain a recoverable relationship to source frequencies through any
speed change. It SHALL reject source or translated bands that cannot fit
the processing and output passbands with the required filter transitions.

#### Scenario: Bring a high band down

- **WHEN** a band around 17 kHz in 48 kHz audio is shifted by −15 kHz at normal speed for 16 kHz output
- **THEN** a 17 kHz probe appears at 2 kHz and an otherwise matched control missing that band produces no material cue there
- **AND** the copy identifies the original band, offset, order of operations and any residual uncertainty

#### Scenario: The translated band crosses a limit

- **WHEN** a requested shift would carry part of the selected band through zero or above the available Nyquist limit
- **THEN** the renderer refuses that transformation without folding or silently trimming the requested band

### Requirement: Prevent clipping without concealing level differences

The renderer SHALL apply and disclose gain relative to linear FS, check
post-transform peaks and encoded sample bounds, and attenuate or fail
before clipping. Comparable items SHALL share gain including protective
attenuation. It SHALL NOT silently normalize separately, saturate, wrap or
replace non-finite results.

#### Scenario: One version needs headroom

- **WHEN** the louder member of a pair exceeds unity after processing
- **THEN** both receive sufficient common attenuation, the encoded copies retain their relative amplitudes within quantization error and the applied gain is recorded
- **AND** the original values above unity remain accessible

### Requirement: Map rendered time to the original grid

Every copy SHALL retain the selection summary and ordered transform history,
including output identity, actual frame count, channels, encoding, padding,
filter delay, compensation and timing uncertainty. A caller SHALL be able
to map rendered positions and intervals to absolute source frames and
seconds, distinguish synthetic padding and filter edges, and retain raw
interpretation and decoded timeline caveats.

#### Scenario: A crop includes a slowed marker and padding

- **WHEN** a 48 kHz selection starts at frame 48000, plays at quarter speed at 24 kHz with 2400 leading output frames of padding and fully compensated filter delay
- **THEN** output frame 26400 maps to source frame 60000 at 1.250 s and the leading padding maps to no source frame
- **AND** rounding at the last output frame cannot extend coverage past the exclusive source stop

#### Scenario: A lossy recording is transformed

- **WHEN** a translated copy starts inside an MP3
- **THEN** its mapping uses the identified decoder's emitted frame grid and retains the uncertainty about delay and padding before decoding
