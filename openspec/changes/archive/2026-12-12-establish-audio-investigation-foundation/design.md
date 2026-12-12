# Design

## Context

The repository has guidance and an empty main spec inventory. There is no
package, test harness or compatibility migration. See the [proposal](proposal.md)
for motivation and the [decision record](../../../../docs/decisions.md#product-and-ownership)
for the agreed offline and traceability constraints. The format choice for
this plan includes Zstandard-wrapped lossless evidence and standalone MP3.
The package layout, API names and details below are proposed for step 1.

## Goals / Non-Goals

**Goals**

- Give a Python caller one checked source from which many selections can
  be made. Keep the link between samples and their interpretation intact.
- Let a CLI caller inspect that link without transferring an array or
  allocating the entire recording in working memory.
- Keep sample indices exact so a future event, excerpt or comparison can
  name the same source location.

**Non-Goals**

- No authoring, export, time-based cutting, mixing, filtering, resampling,
  analysis or presentation. No generic transformation engine.
- No project configuration, adapter protocol, background process, stored
  catalog, listening ledger or skill installation. The local summary is
  independent of any future cross-project protocol.

## Decisions

### 1. Install one small toolkit

Use `toolkit/pyproject.toml`, a `src/audio_investigation/` package,
`tests/` and a short README under `toolkit/`. Use standard Python packaging
with a console script entry point, unpinned NumPy, SoundFile and
`zstandard` runtime dependencies, and standard library argument parsing
and tests. Document installation from the checkout using the activated
`~/.venvs/audio-investigation` environment and `python -m pip install -e ./toolkit`.
Only MP3 needs the host multimedia tools. Probe them on that path.

A script tied to the checkout would require directory or import path setup in
every investigation. Bundling the scientific environment would couple file
reading to future analysis and plotting dependencies. Record the actual
Python, toolkit, library and relevant host tool versions for verification.

### 2. Open one read-only source and validate its interpretation

Follow the [input contract](specs/recording-input/spec.md). Use a context
manager to own the input handle, any temporary handles and decoder processes.
Compute SHA-256 over the **supplied file**, including compression and tags.
Read and decode the same file, and fail if it changes observably during use.
The digest identifies bytes. Pair it with the raw description or decoded
timeline and decoder details when identifying samples. A pathname alone can
be reused.

Resolve the outer signature first. For Zstandard, stream a single frame in
chunks into a private seekable temporary file. Check frame completion, any
checksum, unused bytes and physical EOF before accepting the payload. Apply
the ordinary input rules once to the result. Reject an additional wrapper,
another frame or an unsupported inner type. Keep transient files in system
temporary space outside the checkout, installation and evidence directories.
Close them on success, failed validation and aborted reads.

Recognize containers by their bytes, independent of suffix. A raw description
conflicting with a recognized header is an error. For other headerless
bytes require all four fields below. A failed container decode never triggers
a raw retry. For unrecognized bytes without a description, report
`unsupported_format` and explain how to supply a raw description. Use
`invalid_raw` for partial, invalid or conflicting fields. Report a payload
that ends mid-frame as `invalid_data`.

| Raw field | Accepted values |
| --- | --- |
| `rate_hz`, `channels` | Positive integers, without implicit defaults |
| `format` | `s16`, `s24`, `s32`, `f32` or `f64` followed by `le` or `be`. The 24-bit form occupies three bytes. |
| `layout` | `interleaved`, starting at byte zero in stored channel order |

For raw data, require nonzero length divisible by bytes per sample times
channel count. For WAV, inspect RIFF chunk boundaries, format, block alignment,
data size and any extensible valid bits and channel mask. Honor chunk padding
separately from sample data. Treat a zero mask as unspecified. Reject
ambiguous data chunks or a nonzero mask that conflicts with the channel
count. For FLAC, check STREAMINFO precision, rate,
channels and declared total when known against the decode. Keep ordinal
indices even when no speaker role is available.

Use SoundFile with explicit subtypes for raw and verified container subtypes
for WAV and FLAC. Validate decoded blocks for finite values, shape, errors
and frame count before reporting success. Keep the seekable lossless input
open for subsequent window reads. Relying on decoder metadata alone could
misstate coverage. In a WSL check, removing one byte from a three-frame
stereo PCM WAV yielded two readable frames without an error at each of
16, 24 and 32 bits.

### 3. Count MP3 frames by sequential decoding

For a standalone MP3 candidate, use FFprobe to verify a single Layer III
audio stream and its rate and channel count. Use FFmpeg to decode it once
from the beginning into temporary interleaved binary64 PCM. Constrain input
to the local file and MP3 demuxer, use argument vectors and disable interactive
input. Check decoder status, reject changes in stream parameters and require
complete output frames. Do not request channel or rate conversion. Count
emitted frames and use the temporary PCM for exact window reads.

This avoids duration-based bounds and compressed seeks. A local probe used a
1.1 s, 48 kHz mono 850 Hz sine encoded with FFmpeg `libmp3lame -q:a 2`.
With `-write_xing 0`, SoundFile returned 10,402 frames while sequential
FFmpeg emitted 54,144. With the default header, seeking to frame 30,000 in
SoundFile changed samples compared with a linear read. These are observations
on Python 3.14.4, NumPy 2.5.5, SoundFile 0.14.0, libsndfile 1.2.2 and host
FFmpeg/FFprobe 8.0.1-3ubuntu2. The environment also provides
`zstandard` 0.26.0. These counts are unsuitable as portable expected values.

### 4. Separate the sample values from the coordinate reference

Use the [selection contract](specs/source-selection/spec.md). A source holds
immutable metadata. A selection pairs it with an absolute frame interval
and ordered channel indices. Validate indices before slicing. Read a window
as frames by channels and apply the column mapping once, retaining a column
dimension for mono. Return arrays independent of source storage.

For signed PCM, read integer values and undo the decoder's left alignment
in a signed 32-bit carrier at the recorded precision. Keep those signed words
and bit depth available. Derive linear FS from the words in binary64.
A float32-only representation loses adjacent high-valued 32-bit integers.
For lossless floats preserve native precision and widen for computation.
For MP3 expose decoded samples and mark native words unavailable.

Map a selected position back with integer addition and index lookup. Keep
frames authoritative and derive seconds only for display. Record the ordered
operations actually performed, including unwrapping, decoding, cropping and
channel selection, with their parameters. A later renderer can append its
own gain, rate, speed, translation, padding, delay and uncertainty while
retaining this source record. No placeholder transforms or comparison
corrections are needed here.

### 5. Share the result and errors across interfaces

The [access contract](specs/offline-recording-access/spec.md) has one public
path. This example selects four frames from a three-channel raw capture.

```python
from audio_investigation import RawPCM, open_audio

description = RawPCM(rate_hz=48000, channels=3, format="s24le", layout="interleaved")
with open_audio(path, raw=description) as source:
    window = source.select(start_frame=7, stop_frame=11, channels=[2, 0])
    metadata = window.summary()
    samples = window.samples
    native = window.native
```

Omit `raw` for containers. For raw, pass a `RawPCM` description with the
four fields above. Resolve selection metadata without materializing either
array. Request sample data inside the context. Returned arrays and summaries
remain usable after close. For MP3, `native` is `None`.

Use one JSON-compatible summary for Python and `audio-investigation inspect`.
The command parses arguments, calls the same open, select and summary
operations and serializes the result. Independent CLI decoding or indexing
would create another set of defaults and error paths.

| Summary field | Contents |
| --- | --- |
| `source` | Path, SHA-256, wrapper, format, encoding and precision, raw description if used, rate in Hz, frame count, ordered channel indices and known roles, timeline and decoder versions |
| `selection` | Absolute start and exclusive stop, selected frame count and ordered source channel indices |
| `units` | Frame and channel origin, time basis, linear FS reference and native value availability |
| `operations`, `limitations` | Ordered steps with parameters and any interpretation or timing limitations |

Give expected Python errors an `AudioError` with `code` and `message`. Use
`invalid_raw`, `unsupported_format`, `invalid_data`, `invalid_selection`,
`decoder_unavailable` and `io_error`. Map malformed wrappers to
`invalid_data` with the failing layer in the message. Keep unsupported
encodings distinct from missing tools. Print the two error fields as one
JSON object to stderr and exit 1. Reserve exit 2 for CLI syntax errors with
usage guidance. Buffer the small success document until validation succeeds.

## Risks / Trade-offs

- Full validation and hashing add startup cost → Scan in blocks once per
  open and reuse the source for successive requests. Never size a memory
  allocation from an unverified duration.
- Expanded evidence and MP3 can require substantial temporary space →
  Stream output, propagate storage failures and close partial files. There
  is no persistent decode cache.
- A plausible raw description can still be wrong → Preserve exactly what the
  caller supplied and distinguish unknown channel roles from declared ones.
- Lossy timing and decoder behavior can vary → Record the decoder version
  and timeline. Verify MP3 windows against the same run's sequential output,
  with no bit-identity or pre-encoding timing claim.
