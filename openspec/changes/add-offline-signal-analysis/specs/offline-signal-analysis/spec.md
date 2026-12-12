# Spec Delta

## Purpose

Let Python users, command-line callers and the existing Codex skill
inspect a supplied recording offline and trace every finding to its source.

## ADDED Requirements

### Requirement: Analyze one validated source selection independently

The installed Python package SHALL analyze an open source selection
without a CLI, Codex, project, device, network, running service or listening
state. It SHALL provide signal statistics and integrated loudness for the
whole recording by default or the exact half-open interval and ordered
channels selected. Every result SHALL retain
the selection summary and distinguish source duration from selected
duration in seconds, each derived from frames and Hz.

#### Scenario: An unfamiliar recording from another directory

- **WHEN** a caller analyzes the default selection of a 96000-frame, 48000 Hz stereo WAV from a temporary directory
- **THEN** both durations are 2 s and the result identifies the supplied bytes, format, encoding, precision, rate, channel order, roles and decoder
- **AND** the caller can use the results after closing the source without creating a listening run

#### Scenario: A selection inside compressed evidence

- **WHEN** a caller analyzes [1000, 5410) of channel 1 in a 44100 Hz stereo MP3
- **THEN** the selected duration is 0.1 s and only channel 1 contributes
- **AND** the result retains the file digest, decoded extent, decoder version and delay and padding caveat, with no native-word claim

### Requirement: Provide a concise and interpretable result

The toolkit SHALL return a strict JSON-compatible summary containing
measurements, units, references, method and version information, assumptions
and limitations. Distinguish finite values including zero from logarithmic
zero amplitude, undefined, unavailable and unrequested results by explicit
status or reason with null for missing numbers. No sample arrays, per-window
series, NaN, infinity tokens or fabricated finite substitutes SHALL appear
in the summary.

#### Scenario: Silence is valid input

- **WHEN** a supported mono selection is one second of zeros
- **THEN** the summary distinguishes zero linear RMS, logarithmic zero amplitude, undefined crest factor, no loudness survivors and an unrequested quiet threshold
- **AND** it parses as standard JSON with no external state needed to interpret the values

### Requirement: Use the public operation from the command line

`audio-investigation analyze PATH` SHALL accept the same raw description,
frame and ordered channel options as `inspect`, plus `--quiet-dbfs` and
`--details`. It SHALL pass them to the public Python operations, exit zero
on success and print one JSON object equal to the Python summary for the
same request. The existing `inspect` and `render` contracts SHALL remain
unchanged.

#### Scenario: Selection order and bounds affect the measurements

- **GIVEN** three-channel interleaved signed 16-bit little-endian raw PCM at 48000 Hz, with larger peaks outside [7, 11) and on channel 1
- **AND** the selected words on channel 2 are [0, 8192, 0, −8192] and on channel 0 are [−16384, −16384, 16384, 16384]
- **WHEN** the caller supplies those raw options and `--start-frame 7 --stop-frame 11 --channels 2,0 --quiet-dbfs -50`
- **THEN** the summary reports those four frames in channel order [2, 0] with respective peaks 0.25 and 0.5 FS, RMS levels about −15.0515 and −6.0206 dBFS and a difference of −9.0309 dB
- **AND** it records the −50 dBFS threshold with insufficient window length and agrees with Python

### Requirement: Keep requested detail local

By default analysis SHALL leave no files or persistent state. On explicit
request it SHALL write a new local JSON detail file containing the same
source, selection, methods and measurements plus per-window RMS levels
and loudness block results where applicable, with absolute source bounds
and channel bindings. The summary SHALL identify the completed file.
The toolkit SHALL refuse overwrites and source aliases, preserve originals
and remove unfinished output on handled failure.

#### Scenario: Save a cropped analysis

- **WHEN** a caller requests details for [24000, 48000) of channel 1 at 48000 Hz
- **THEN** the detail identifies that source channel and starts its first RMS window at frame 24000
- **AND** the summary gives the requested path and aggregate results without the series

#### Scenario: A result path already exists

- **WHEN** the destination is an existing file or a link to the input
- **THEN** the request fails and both the destination and original remain unchanged

### Requirement: Preserve actionable failures

Invalid or incomplete source data, ambiguous raw input, unsupported
formats, unavailable decoders, invalid selections and I/O failures SHALL
retain the foundation's error distinctions. Invalid analysis options and
failed computation SHALL produce actionable machine-readable errors.
The CLI SHALL exit 1 with matching JSON code and message on stderr, or 2
with usage for syntax errors. Failures SHALL leave stdout empty and
publish no result.

#### Scenario: The bad data lies outside the crop

- **WHEN** a requested prefix is readable but the recording contains a non-finite value after the exclusive stop
- **THEN** analysis fails with invalid data without releasing measurements of the prefix

#### Scenario: A parameter cannot represent a real threshold

- **WHEN** the caller supplies a non-finite numerical quiet threshold
- **THEN** Python and the command report an invalid analysis option without silently disabling the threshold

#### Scenario: Ambiguous input or an invalid channel

- **WHEN** an incomplete raw description is given or a requested channel does not exist
- **THEN** the corresponding raw or selection error reaches the caller without a guessed format or substitute channel

### Requirement: Route and interpret measurements proportionately

The personal skill SHALL load specialist signal guidance on demand, use
the original recording, resolve ambiguous channels or time references
before claiming a result, and report relevant measurements with actual
scope, units and material limitations. It SHALL keep detailed data local
and separate observation, inference and uncertainty. Numerical requests
SHALL work without preparing audio, reserving a listening budget or
requiring an impression. Simple listening SHALL remain independent.

#### Scenario: A narrow level request

- **WHEN** the user asks for RMS on zero-based channel 2 from 1.00001 s to 1.59999 s at 48000 Hz, with louder adjacent material and other channels
- **THEN** the skill measures only that channel over [48000, 76800), reports the actual scope and RMS reference, and avoids unrelated findings and listening work

#### Scenario: The evidence cannot prove clipping

- **WHEN** a user asks whether a recording clipped and one positive PCM endpoint was observed
- **THEN** the answer gives the channel, interval and indicator and leaves the cause and audible impact unresolved

### Requirement: Preserve listening evidence boundaries

When listening is also requested, the skill SHALL preserve first-impression
and blind-pass safeguards, disclose missing or incomplete presentation,
and continue useful numerical work separately. Only measured source
intervals and matching views SHALL count as numerically examined. Numerical
results SHALL NOT create receipts, consume presentation allowance, replace
judgments, fill unheard gaps or expose clues to a concealed listener.

#### Scenario: A requested passage never arrives

- **WHEN** native delivery is unavailable for a requested listening and level check but the original can be analyzed
- **THEN** the skill identifies what remains unheard, gives the measured levels for the requested selection and makes no listening claim

#### Scenario: A diagnostic solo follows a mix

- **WHEN** the skill measures one original channel after an initial mixed listening pass
- **THEN** it preserves the earlier judgment and attributes the measurements only to that solo interval
- **AND** neither the mix nor any unmeasured channel gains numerical coverage from the solo
