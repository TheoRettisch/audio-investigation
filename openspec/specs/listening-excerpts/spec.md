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

### Requirement: Bind a candidate to the original before preparing a copy

Python callers and the skill SHALL be able to select a reported candidate
for excerpt preparation. Verify the recording digest and interpretation,
including raw settings or decoded timeline, against the open source.
Require a nonempty absolute event interval within the analyzed selection
and a channel in that selection. Reject a mismatch before rendering or
adding listening work. A pathname, displayed time or rank alone SHALL
NOT identify an event.

#### Scenario: The raw clock changed

- **WHEN** a candidate found at 48000 Hz is reused with the same raw bytes interpreted at 44100 Hz
- **THEN** preparation refuses the mismatch without creating a copy, pending item or presentation obligation
- **AND** replacing a recording at the original path with different bytes also prevents reuse

#### Scenario: An invalid association

- **WHEN** the candidate names an unscanned source channel or extends one frame beyond the analyzed stop
- **THEN** preparation rejects it without trimming the event or substituting another channel

### Requirement: Keep candidate bounds separate from listening context

The handoff SHALL select the original source channel as a solo and support
nonnegative leading and trailing context in source frames. Constrain
context to the analyzed interval, disclose any unavailable margin and
preserve the event bounds separately. Keep the association with the
actual excerpt selections and output mappings through splitting, padding,
filtering and speed changes. Preparation alone SHALL make no listening
claim.

#### Scenario: A crop is slowed after reordering

- **GIVEN** a scan of [48000, 76800) at 48 kHz in order [2, 0] with an impulse on source channel 2 at [60000, 60001)
- **WHEN** the caller requests 14400 frames before and 11999 after, quarter speed, 24 kHz output and 2400 leading output frames
- **THEN** the solo covers [48000, 72000), reports 2400 unavailable leading source frames and retains [60000, 60001) separately
- **AND** rendered frame 26400 maps to source frame 60000, output [26400, 26402) maps to [60000, 60001) and leading padding maps to no source

#### Scenario: An event falls in the overlap

- **WHEN** a long contextual interval is split and two copies contain the same candidate
- **THEN** each association identifies the actual source intersection and transform, and both map to the same event
- **AND** the overlap counts once for source coverage in that view while each presentation attempt retains its own cost

### Requirement: Relate high-band follow-up to measured evidence

For high-frequency investigation the skill SHALL inspect the original
spectrum and choose a source band, shift or speed and output rate that
preserve the target through the existing renderer. Check transition room,
images, unintended folding, edge uncertainty and a suitable control when
available. Keep frequency and time mapping and disclose any unsupported
transformation or unverified control. Preserve the unmodified reference.

#### Scenario: The shift comes before the speed change

- **WHEN** a localized 17 kHz burst in 48 kHz audio is isolated over 16.5–17.5 kHz, shifted by −15 kHz and rendered at half speed at 16 kHz
- **THEN** the interior cue is at 1 kHz in the copy, the time map returns the original burst region within the declared uncertainty and the measured source frequency stays 17 kHz
- **AND** an otherwise matched 13 kHz control produces no material image there under the declared rejection criterion

#### Scenario: Direct presentation would lose the band

- **WHEN** a 17 kHz cue is required at normal speed on an unshifted 24 kHz copy
- **THEN** that plan is rejected for the cue and the skill retains the source measurements, offering a suitable transformed pass or identifying the outstanding listening question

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

### Requirement: Validate every open source before publishing listening copies

After preparing all copies and immediately before publishing any,
Python’s `render()` and `render_group()` SHALL revalidate each distinct
open source. A source change SHALL fail the call with `io_error` and
leave every destination unpublished. Successful calls SHALL publish
before returning, retaining the existing result shapes, order, common
gain and provenance. Their guarantee ends at publication.

#### Scenario: An input changes after the last sample read

- **WHEN** a caller renders a selection and the recording is replaced after encoding but before the final pre-publication check
- **THEN** the render call itself reports `io_error` and leaves no requested WAV or unfinished copy
- **AND** the replacement remains untouched

#### Scenario: Only the earlier source changes

- **GIVEN** a group with selections from two independently opened sources
- **WHEN** the first source changes while the last copy from the second source is being prepared
- **THEN** the group fails before either destination appears, even if the second source remains valid

### Requirement: Defer publication through source closure

Python SHALL offer a public output context for staging one copy or
a shared-gain group. When entered around the participating source
contexts, it SHALL keep all destinations unpublished until those
contexts and the output body finish successfully. A propagated error
SHALL cancel publication and release staging resources. Staged results
SHALL describe the same outputs as immediate rendering.

#### Scenario: A late source check fails

- **WHEN** a source changes after successful staging and its final validation error propagates through the output context
- **THEN** no group member is published and the caller receives the source error

#### Scenario: A group completes

- **WHEN** both sources close successfully after staging two selections at a common gain
- **THEN** neither destination exists before the output context exits and both verified WAVs are available on successful exit
- **AND** their order, encoded samples, mappings and checksums agree with the staged results

### Requirement: Protect destinations throughout WAV publication

Immediate and deferred exports SHALL refuse existing destinations,
source aliases and duplicate destinations. If publication fails partway
through a group, the renderer SHALL roll back only files it published
that still belong to that operation. It SHALL preserve other writers’
files and report the failure.

#### Scenario: Another writer claims the second path

- **WHEN** the first WAV has been published and another writer claims the second destination before the renderer can publish it
- **THEN** the other writer's file survives and the first WAV is removed if it still belongs to this export
- **AND** a replacement at the first path also survives rollback
