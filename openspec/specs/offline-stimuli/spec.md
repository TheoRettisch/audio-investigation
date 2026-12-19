# offline-stimuli Specification

## Purpose

Prepare reproducible offline audio with known interventions and enough
information to check both the intended change and the untouched material.

## Requirements

### Requirement: Generate signals on an explicit frame grid

The toolkit SHALL generate tones, linear and logarithmic sine sweeps,
seeded white noise, gated tone bursts, signed impulses and identified
channel markers. Bind each event to an integer sample rate in Hz,
zero-based channels, half-open frame bounds and explicit linear FS
levels. Keep unspecified regions exactly zero. Reject ambiguous overlaps,
out-of-band frequencies and invalid support without trimming or folding.

#### Scenario: Check a tone and a sweep independently

- **WHEN** a caller requests a one-second 1 kHz sine of amplitude 0.5 FS at 48 kHz followed by an ascending sweep
- **THEN** the tone occupies exactly 48000 frames with RMS 0.3535533905932738 FS within 0.000000000001 FS
- **AND** the sweep starts on the next frame and follows the requested phase law and endpoint convention

#### Scenario: Identify a channel without assigning a speaker role

- **WHEN** channel 2 has a negative marker at frame 31, channel 0 a positive marker at frame 47 and channel 1 a tapered burst in [64, 160)
- **THEN** each marker occupies one frame at its signed level on its named channel only
- **AND** the burst retains its declared gate and ramps and no other frames or channels gain signal

#### Scenario: A sweep would cross Nyquist

- **WHEN** a sweep ends at 24000 Hz on a 48000 Hz grid
- **THEN** the request fails with the affected frequency and no output

### Requirement: Reproduce the same control

The toolkit SHALL retain the complete effective recipe, generator revision,
software versions and all random seeds and stream assignments. The same
recipe and input in the same recorded environment SHALL reproduce the
same decoded control and variants regardless of processing block size
or output location. Adding a variant SHALL NOT draw a new background.

#### Scenario: Two edits share noise

- **WHEN** one seeded noise control is used for a click and a separate mute
- **THEN** both variants match that exact realization everywhere outside their own edits
- **AND** repeating the request from the other interface retains the samples, while changing the noise seed changes the realization

### Requirement: Use a selected recording as the control

The toolkit SHALL also accept a copy of an explicitly supplied recording
selection. Check source identity and interpretation, rate, absolute
bounds and ordered source channels against the recipe. Preserve the
selection's binary64 linear FS values, timeline, roles and decoding
limitations. Retain the original unchanged. Only caller-supplied paths
can authorize reading audio.

#### Scenario: A reordered crop retains quiet detail

- **WHEN** a caller prepares frames [96000, 144000) of signed 32-bit raw PCM in channel order [2, 0]
- **THEN** control frame 7 on output channel 0 carries the exact linear value of source frame 96007 on channel 2, including a one-word difference
- **AND** changing the raw rate or replacing the input at the same path prevents reuse of the recipe

#### Scenario: A compressed passage has a limited time reference

- **WHEN** the control comes from a selected MP3 passage
- **THEN** the control matches the selected decoder output and retains its origin, decoder version and pre-encoding timing uncertainty

### Requirement: Localize level and polarity changes

Each variant SHALL start independently from the control. Support an exact
mute, a signed additive one-frame click, symmetric hard clipping,
attenuation and polarity inversion on specified channels and intervals.
Preserve all other channels and frames exactly. Reject an ineffective
intervention or unintended overload. Apply no protective gain, implicit
fade, resampling, wrapping or automatic normalization.

#### Scenario: Only the named channel changes

- **WHEN** separate variants change a control sample of −0.75 FS by muting it, adding +0.125 FS, clipping at 0.5 FS, applying gain 0.25 or inverting polarity
- **THEN** the respective samples equal 0, −0.625, −0.5, −0.1875 and +0.75 FS
- **AND** a simultaneous unselected channel and samples on both sides remain identical to the control

#### Scenario: A request cannot produce the declared effect

- **WHEN** an additive click would exceed unity or a clipping threshold affects no sample
- **THEN** preparation identifies the affected variant and refuses the request without altering the control or publishing a partial set

### Requirement: Trace deletions and both forms of repetition

Deletion SHALL remove exactly the specified interval. Repetition SHALL
require an explicit choice between insertion immediately after the block
and replacement of the following equal-length block. Length changes
affect all channels together. Preserve all retained samples, map each
output span to its control frames and channels, identify deleted or
overwritten material and retain both occurrences of a repeated block.

#### Scenario: A marker distinguishes the edits

- **GIVEN** a 96000-frame control with a later marker at 72000 and an active block in [48000, 48480)
- **WHEN** variants delete the block, repeat it by insertion, repeat it by overwrite or mute it
- **THEN** their lengths are 95520, 96480, 96000 and 96000 frames and the marker lands at 71520, 72480, 72000 and 72000 respectively
- **AND** both repeats map [48480, 48960) to [48000, 48480), with the original next block missing only for overwrite among the two repeats

#### Scenario: The second block cannot fit

- **WHEN** an overwrite lacks enough following material, a repeat omits its mode or deletion targets only part of a multichannel frame
- **THEN** the request fails without shortening, padding or choosing a different operation

### Requirement: Verify the output and record known positions

The toolkit SHALL verify each staged WAV's format, dimensions and decoded
samples against the requested control and edit before publishing. Provide
a versioned JSON manifest with recipe, parent identity, per-file digest,
rate, channels, encoding, achieved levels, known positions, operations,
maps and limitations. Distinguish planned spans from actual changes.
Keep generated facts separate from detector results and listening claims.

#### Scenario: A crop contains a partially clipped interval

- **WHEN** only three samples in a selected 16-frame interval exceed the clipping threshold
- **THEN** the manifest identifies the interval, affected channel, threshold and three changed samples by count, with both control and original coordinates
- **AND** the remaining samples keep their original values

#### Scenario: A stray change survives encoding

- **WHEN** a decoded sample beyond the declared intervention differs from its mapped control value
- **THEN** the operation fails verification and releases no successful result

### Requirement: Identify a prepared intervention for reuse

The manifest SHALL have a reproducible fingerprint independent of local
locators. Bind its version, generator, effective recipe, optional plan,
clean control, variants, edits and maps. Permit a caller to validate
the document and extract a specific relationship without following
embedded paths. Include the control and variant file identities, grid,
channel and interval mappings and any recorded parent interpretation.
Identifying an intervention SHALL NOT establish its measured effect.

#### Scenario: The same muted bytes have two possible origins

- **GIVEN** two clean controls differing only in a muted interval and byte-identical muted outputs
- **WHEN** a caller resolves the same variant ID in both manifests
- **THEN** the two bindings retain different control identities and manifest fingerprints
- **AND** relocating an intact set preserves its binding while changing a map without updating the fingerprint fails validation

### Requirement: Prepare from either installed interface

Python and the thin CLI SHALL accept the same standalone recipe or
recipe-bearing plan offline, including a synthetic control with no
variants. Use bounded sample buffers and compact strict JSON summaries
with paths to local outputs. Keep sample arrays and long event lists off
stdout. Require no project, device, service, network or listening state.

#### Scenario: A caller needs only a reference signal

- **WHEN** the CLI prepares a signed impulse from a standalone recipe outside the checkout
- **THEN** it produces a control WAV and manifest without requiring an investigation or fabricating a defective copy
- **AND** exit zero returns one summary consistent with the public Python operation

### Requirement: Publish only a complete requested set

Use fresh local destinations. The toolkit SHALL publish only after
validation, verification and input closure. Reject aliases, collisions
and overwrites. On handled failure remove staging and roll back only
members still owned by the operation. Preserve source, selection, I/O
and resource error distinctions. The CLI SHALL leave stdout empty and
return the Python error as JSON on stderr with exit 1, or usage with
exit 2 for syntax errors.

#### Scenario: A source changes during preparation

- **WHEN** the final source check fails after all copies have been staged
- **THEN** no output from the attempted preparation survives and the source error reaches the caller

#### Scenario: Another writer claims the manifest

- **WHEN** a different file occupies the manifest destination before publication completes
- **THEN** the other writer's file remains intact and no incomplete set is reported or retained by this operation
