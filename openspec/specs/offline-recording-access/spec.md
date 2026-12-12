# offline-recording-access Specification

## Purpose

Make the same recording and selection available to Python users and command
line callers working offline in any directory.

## Requirements

### Requirement: Work independently of a project

After installation in the existing WSL environment, the toolkit SHALL
provide the importable `audio_investigation` package and the
`audio-investigation inspect PATH` command outside the checkout. Both
SHALL operate on local files without project configuration, project code
execution, device access, network access, services or an audio presentation
path.

#### Scenario: An unfamiliar recording arrives

- **WHEN** a caller uses the installed package and command on a supported file from an unrelated temporary directory
- **THEN** both work with the supplied path alone and report recording information without claiming to have heard it

### Requirement: Expose samples and metadata through Python

The Python API SHALL let callers open a source with an optional raw
description, select frames and channels, read the numerical samples, access
native values where available, and obtain a JSON-compatible summary without
launching the CLI. The summary SHALL include the source metadata, selection
bounds and channel mapping, units, operations and limitations.

#### Scenario: A caller only needs one channel

- **WHEN** a Python caller selects the second channel of a stereo PCM recording
- **THEN** both sample views contain only that channel, the source still describes two channels and the summary maps the output column to source channel 1

### Requirement: Inspect through the same public operations

The CLI SHALL pass frame bounds (`--start-frame`, `--stop-frame`), ordered
indices (`--channels`, comma-separated) and raw fields (`--raw-rate-hz`,
`--raw-channels`, `--raw-format`, `--raw-layout`) to the Python API. On
success it SHALL exit zero and print one JSON object equal to the Python
summary on stdout, omitting sample arrays and logs.

#### Scenario: A caller specifies both raw and selection options

- **WHEN** a caller inspects an interleaved three-channel file with `--raw-format s24le --raw-rate-hz 48000 --raw-channels 3 --raw-layout interleaved --start-frame 7 --stop-frame 11 --channels 2,0`
- **THEN** the CLI reports the same source interpretation, four selected frames and ordered mapping as the equivalent Python request
- **AND** stdout contains only the summary

### Requirement: Propagate failures without partial results

The Python API SHALL distinguish invalid raw descriptions, unsupported
formats, invalid data, invalid selections, unavailable decoders and I/O
failures by machine-readable error code and actionable message. For these
errors the CLI SHALL exit nonzero, leave stdout empty and write the same
code and message as JSON to stderr. Invalid command syntax SHALL produce
a nonzero exit and usage guidance on stderr.

#### Scenario: The caller requests a channel that does not exist

- **WHEN** a syntactically valid command requests channel 3 of a stereo input
- **THEN** the CLI reports the Python selection error on stderr with no success document, traceback or fallback to stereo

#### Scenario: An input cannot be read

- **WHEN** the supplied file does not exist
- **THEN** callers receive an I/O failure distinguishable from a format error

### Requirement: Leave no persistent processing state

The toolkit SHALL use memory or private temporary storage outside the
repository, installation and evidence directories for intermediate data.
It SHALL release resources and remove its temporary data on normal close
and on handled errors. It SHALL leave supplied files, adjacent paths and
project state unchanged.

#### Scenario: A wrapped file fails validation after expansion

- **WHEN** a temporary payload is created and its inner recording is rejected
- **THEN** the temporary payload is removed and no derivative, sidecar or run state remains with the recording or installation
