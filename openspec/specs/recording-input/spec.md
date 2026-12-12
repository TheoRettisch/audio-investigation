# recording-input Specification

## Purpose

Let offline tools read a supplied recording without losing the source identity,
sample format or limitations of the decoder.

## Requirements

### Requirement: Preserve and identify the supplied recording

The toolkit SHALL open a local regular file read-only. It SHALL retain the
source path and SHA-256 of the supplied file bytes, any wrapper, the audio
format and encoding, raw description if used, sample rate in Hz, channel
count and order, frame count, and decoder identity and version. It SHALL
distinguish declared channel roles from unlabeled channel positions.

#### Scenario: An unlabeled recording has several channels

- **WHEN** a caller opens a four-channel recording without speaker assignments
- **THEN** the source describes all four positions in file order with unknown roles
- **AND** the file bytes remain unchanged and the recorded digest matches those bytes

#### Scenario: A path is reused

- **WHEN** a different recording replaces the file between two opens of the same path
- **THEN** the two source records have different content digests

### Requirement: Recognize lossless containers by content

The toolkit SHALL accept little-endian RIFF/WAVE, including extensible WAVE
with full-width samples, containing signed 16, 24 or 32-bit PCM or IEEE
32 or 64-bit float, and native FLAC containing 16 or 24-bit PCM. It SHALL
validate the encoding, positive rate, channel layout and complete frame
boundaries against the payload. It SHALL preserve the stored rate and channel
order.

#### Scenario: A supported container has no useful extension

- **WHEN** a caller opens a valid 24-bit FLAC file named `capture.bin`
- **THEN** the input is identified as FLAC with its recorded precision, rate, channel count and frame count

#### Scenario: An extensible WAVE declares channel roles

- **WHEN** an extensible WAVE provides a valid channel mask
- **THEN** each stored channel retains its declared role at its original index

#### Scenario: A decoder can read a truncated prefix

- **WHEN** the declared WAV data ends one byte beyond the supplied payload
- **THEN** the read fails as invalid data even if several complete frames can be decoded

### Requirement: Require an explicit raw PCM interpretation

The toolkit SHALL accept headerless PCM only with a positive integer rate in
Hz, positive integer channel count, explicit interleaved layout and a sample
format specifying signed integer (16, packed 24 or 32 bits) or IEEE float
(32 or 64 bits) and little or big endian order. It SHALL apply the description
to the full payload, require a whole number of frames and retain the supplied
interpretation with the source.

#### Scenario: Raw bytes have no inherent clock

- **WHEN** the same aligned two-channel signed 16-bit big-endian payload is read once at 44100 Hz and once at 48000 Hz
- **THEN** both reads yield the same ordered sample words and digest
- **AND** their recorded descriptions and time scales differ

#### Scenario: The caller omits part of the description

- **WHEN** a raw filename suggests a sample rate but the caller supplies no rate
- **THEN** the toolkit requests the missing field without guessing from the filename or host

#### Scenario: Interleaving ends partway through a frame

- **WHEN** a stereo packed 24-bit description is supplied for nine bytes of raw data
- **THEN** the read fails without padding or dropping the last sample

### Requirement: Unwrap Zstandard evidence once

The toolkit SHALL accept a single complete Zstandard frame containing one
supported WAV, FLAC or explicitly described raw payload. The inner input
SHALL follow the same validation rules as a direct read. Source identity
SHALL refer to the supplied compressed bytes and record the unwrapping step.
Nested wrappers, trailing data, extra frames and wrapped MP3 SHALL be rejected.

#### Scenario: A wrapped raw capture is selected

- **WHEN** a caller supplies a Zstandard frame and the complete description of the enclosed raw recording
- **THEN** the decoded samples and audio coordinates match those of the unwrapped recording
- **AND** the provenance identifies the wrapper, compressed file digest and raw description

#### Scenario: An incomplete wrapper yields some audio

- **WHEN** decompression produces valid-looking audio before encountering a missing frame ending or checksum failure
- **THEN** the toolkit reports a wrapper error and returns no successful recording

### Requirement: Anchor MP3 to decoder output

The toolkit SHALL accept standalone mono and stereo MPEG Audio Layer III
(MP3) at a consistent rate and channel count. It SHALL mark the source as
lossy and define frame zero and length by the first emitted PCM frame and
actual emitted frame count of the identified decoder. It SHALL disclose
uncertainty about encoder delay, padding and timing relative to the
pre-encoding signal. Native pre-encoding words SHALL be unavailable.

#### Scenario: The estimated duration differs from the decoded length

- **WHEN** a decoder emits fewer frames than a duration estimate implies
- **THEN** selection bounds use the emitted count and the reported rate
- **AND** the provenance identifies the decoded timeline and timing limitation

### Requirement: Reject ambiguous or unsupported evidence

The toolkit SHALL reject unsupported formats or layouts, conflicting raw
and container descriptions, empty audio, inconsistent metadata, non-finite
samples and detected decoding errors. It SHALL explain the failure without
silently switching formats, choosing a stream, repairing the input or
returning partial success.

#### Scenario: Container metadata conflicts with a raw request

- **WHEN** a caller supplies a raw description for a recognized WAV payload
- **THEN** the read fails with a conflict and leaves the original intact

#### Scenario: A decoder happens to support another codec

- **WHEN** an Ogg Vorbis recording is supplied under a WAV filename
- **THEN** the toolkit reports an unsupported input without converting it or treating it as raw PCM
