# source-selection Specification

## Purpose

Give downstream tools a common sample representation and an exact way to
locate each selected sample in the recording that supplied it.

## Requirements

### Requirement: Preserve source values and state the amplitude reference

The toolkit SHALL expose lossless samples at their original precision,
including signed integer words at the encoded bit depth. Its numerical view
SHALL use binary64 linear amplitude in units of digital full scale (FS).
For signed B-bit PCM, divide the signed word by 2^(B−1). For float input
and decoded MP3, retain the decoder's floating values with unity as the
nominal reference. Reads SHALL apply no clipping, peak normalization, gain
or resampling.

#### Scenario: An integer low bit matters

- **WHEN** a signed 32-bit recording contains words 2147483646 and 2147483647
- **THEN** both native words remain exact and their linear values differ by 1/2147483648 FS

#### Scenario: The sample width differs from the storage used for decoding

- **WHEN** packed signed 24-bit samples contain −8388608, −1 and 8388607
- **THEN** the native words equal those integers and the corresponding values are −1, −1/8388608 and 8388607/8388608 FS

#### Scenario: Float input exceeds nominal full scale

- **WHEN** a floating-point WAV contains a finite value of 1.25
- **THEN** the numerical view retains 1.25 FS

### Requirement: Select on the source frame grid

The toolkit SHALL represent audio as a two-dimensional array of frames by
channels, including mono. A frame contains one simultaneous sample per
channel. Selection SHALL use zero-based integer frame bounds
`[start_frame, stop_frame)` and an ordered list of distinct zero-based
channel indices. Omitted bounds SHALL default to zero and the source frame
count respectively. Omitted channels SHALL select every channel in source
order.

#### Scenario: The final mono frame is included

- **WHEN** only start frame 9 is specified for a ten-frame mono file
- **THEN** the result has one row and one column containing source frame 9, channel 0

#### Scenario: A full read preserves the sample grid

- **WHEN** a caller supplies no bounds or channel list for a six-channel recording
- **THEN** the result contains every frame and all six columns in their original order at the source rate

### Requirement: Keep the absolute location of every selected sample

Every selection SHALL retain its source identity and interpretation,
timeline, rate, absolute frame bounds, ordered source channel indices,
amplitude reference and applicable decode limitations. It SHALL record
the crop and channel operations so row i and column j map to source frame
`start_frame + i` and source channel `channels[j]`. Source time in seconds
SHALL derive from the absolute frame index divided by the source rate in Hz.

#### Scenario: A range also reorders the channels

- **WHEN** a caller selects frames [480, 483) and channels [2, 0] at 48000 Hz
- **THEN** the result has three rows and two columns starting 0.010 seconds into the source
- **AND** row 1, column 0 maps to frame 481, channel 2 and row 2, column 1 maps to frame 482, channel 0
- **AND** the original recording remains available in its original order

#### Scenario: A selection starts inside an MP3

- **WHEN** a caller reads a window starting at decoded frame 1000 of an MP3
- **THEN** its samples match the same rows of a sequential decode with the same decoder
- **AND** the window retains the MP3 source identity, frame offset and uncertainty about pre-encoding time

### Requirement: Refuse invalid selections

The toolkit SHALL require `0 <= start_frame < stop_frame <= frame_count`
and at least one valid channel. It SHALL reject non-integer indices,
out-of-range values and duplicates with an actionable selection error,
without wrapping negative indices, clipping bounds or substituting defaults.

#### Scenario: A request would silently lose coverage

- **WHEN** the requested stop is one frame beyond the source
- **THEN** the read fails and identifies the available frame extent

#### Scenario: A channel list is invalid

- **WHEN** a caller requests channel 2 from a two-channel recording or repeats a channel index
- **THEN** the read fails and identifies the invalid channel request
