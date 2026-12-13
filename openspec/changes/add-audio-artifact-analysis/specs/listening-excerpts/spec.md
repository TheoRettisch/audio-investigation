# Spec Delta

## ADDED Requirements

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
