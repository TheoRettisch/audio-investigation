# Audio investigation toolkit

## Install in WSL

From the repository root, activate the existing environment and install the
toolkit in editable mode.

```bash
source ~/.venvs/audio-investigation/bin/activate
python -m pip install -e ./toolkit
python -m pip check
```

In a new shell, activate the same environment again. From any directory,
check which checkout Python imports.

```bash
python -c 'import audio_investigation as audio; print(audio.__file__)'
```

The path should end in `toolkit/src/audio_investigation/__init__.py`.
Edits to Python source take effect in new Python processes. Repeat the
editable install after changing dependencies or entry points.

## Inspect a recording from the command line

Run `audio-investigation inspect PATH` from any directory. The command
validates the recording and prints the same JSON object as Python's
`source.select(...).summary()`. It requires no project, hardware, service
or playback setup and writes no sidecar files.

```bash
audio-investigation inspect capture.wav
audio-investigation inspect capture.wav --start-frame 480 --stop-frame 483 --channels 1,0
```

The first command covers the whole file in stored channel order. The second
selects frames 480 through 482 from a stereo recording with the second
channel first. Bounds and comma-separated channel indices start at zero.
Omit either bound to use the corresponding end of the recording.

For [raw PCM](#describe-raw-pcm), supply all four raw fields. Here the file
has three channels and the selection keeps the third and first, in that order.

```bash
audio-investigation inspect capture.pcm \
  --raw-rate-hz 48000 --raw-channels 3 --raw-format s24le --raw-layout interleaved \
  --start-frame 7 --stop-frame 11 --channels 2,0
```

Exit 0 means stdout contains one summary without sample arrays.

| JSON field | Contents |
| --- | --- |
| `source` | Supplied path and SHA-256, wrapper, format, encoding, precision, raw description, rate, frame count, channel indices and roles, timeline, lossiness and decoder versions |
| `selection` | Absolute start and exclusive stop in frames and seconds, selected frame count and ordered source channels |
| `units` | Frame and channel origins, time basis, linear FS reference and native sample availability |
| `operations` | Ordered steps and parameters for unwrapping, decoding, cropping and channel selection as applicable |
| `limitations` | Relevant caveats about raw interpretation or MP3 timing |

On a [recording or selection failure](#handle-failures), the command exits
1 and prints the Python error's `code` and `message` as one JSON object on
stderr. Malformed command syntax exits 2 with usage guidance on stderr.
Both leave stdout empty.

## Open a lossless recording

Use `with open_audio(path) as source:` for a local WAV or FLAC file. The
toolkit identifies the container from its bytes, opens it read-only and
checks the entire recording in blocks before returning a source.

| Input | Supported samples |
| --- | --- |
| Little-endian RIFF/WAVE, including full-width extensible WAVE | Signed 16-, 24- or 32-bit PCM and IEEE 32- or 64-bit floats |
| Native FLAC | Signed 16- or 24-bit PCM |
| Headerless raw PCM | The same widths as WAV, in either byte order, with an explicit description |

`source.metadata` records the supplied path, SHA-256 of the file bytes,
format, encoding, precision, rate, channel count, frame count and decoder
versions. Each frame has one sample per channel. Index `channel_roles` in
file order starting at zero. A WAVE speaker mask supplies the declared roles.
An unspecified role is `None`. Finite floats can exceed unity.

### Describe raw PCM

Supply all four `RawPCM` fields. The description applies from byte zero
through the last complete frame. A partial frame fails validation.

| Field | Accepted values |
| --- | --- |
| `rate_hz` | Positive integer sample rate in Hz |
| `channels` | Positive integer channel count |
| `format` | Signed `s16`, `s24` (three bytes) or `s32`, or IEEE `f32` or `f64`, followed by `le` for little endian or `be` for big endian |
| `layout` | `interleaved` with channels in stored order within each frame |

For example, inspect a stereo capture with two big-endian signed 16-bit
samples per frame.

```python
from audio_investigation import RawPCM, open_audio

raw = RawPCM(rate_hz=48000, channels=2, format="s16be", layout="interleaved")
with open_audio("capture.pcm", raw=raw) as source:
    info = source.metadata
    print(info.raw)
    print(info.frame_count, "frames at", info.rate_hz, "Hz")
```

Check the description against the recorder settings. A different rate
changes the time represented by each frame while the SHA-256 stays the same.

## Open compressed recordings

For Zstandard, supply one complete frame containing a supported WAV, FLAC
or raw recording. Pass the same `raw` description as for uncompressed PCM.
The toolkit checks frame completion and any checksum, and rejects trailing
bytes, additional frames, nested wrappers and wrapped MP3. The summary
identifies the supplied compressed file by path and SHA-256. Its `unwrap`
operation precedes decoding, and the frame and channel coordinates belong
to the enclosed recording.

Standalone MP3 requires host `ffprobe` and `ffmpeg` on `PATH` in WSL. Only
this input uses them. Supply one MPEG Audio Layer III audio stream with
a consistent rate and one or two channels. FFmpeg decodes from the start
once per open. Frame zero is the first PCM frame it emits. The number of
emitted frames sets the selection limit, even if a duration estimate differs.
The summary records the FFmpeg version, `lossy: true` and the `decoded`
timeline. Encoder delay and padding make timing relative to the original
signal uncertain. MP3 has no recoverable native words, so `window.native`
and `precision_bits` are `None`. Use `window.samples` for decoded linear FS.

For example, inspect a wrapped stereo raw capture and a standalone MP3.

```python
import json
from audio_investigation import RawPCM, open_audio

raw = RawPCM(rate_hz=48000, channels=2, format="s16be", layout="interleaved")
with open_audio("capture.pcm.zst", raw=raw) as source:
    print(json.dumps(source.select().summary(), indent=2))

with open_audio("listening.mp3") as source:
    print(json.dumps(source.select().summary(), indent=2))
```

Allow space in WSL's `/tmp` for the entire expanded payload or, for MP3,
`8 × channels × emitted frames` bytes of interleaved binary64 PCM. Even a
short selection needs that space. The private temporary file is released
when the context closes or opening fails. There is no persistent cache.

## Select frames and channels

For a stereo WAV with at least 483 frames, read three frames with the
second channel first.

```python
import json
from audio_investigation import open_audio

with open_audio("capture.wav") as source:
    window = source.select(start_frame=480, stop_frame=483, channels=[1, 0])
    summary = window.summary()
    native = window.native
    samples = window.samples

print(json.dumps(summary, indent=2))
print(native[1, 0], samples[1, 0], "FS")
```

Frame and channel indices start at zero. The stop frame is exclusive.
`source.select()` covers the entire recording in file order. Omit either
bound to use the start or end of the recording. Supply distinct channel
indices in the desired order. Every selection uses the original recording.

Both NumPy arrays have shape `(frames, channels)`, even for one mono frame.
Row `i`, column `j` comes from frame `window.start_frame + i`, channel
`window.channels[j]`. The example prints frame 481, channel 1. Divide the
absolute frame index by `window.metadata.rate_hz` for seconds from the start
of the source.

- For lossless input, `native` holds exact signed PCM words in an `int32`
  array or floats at their recorded precision. Use
  `window.metadata.precision_bits` for the encoded width.
- `samples` holds binary64 linear amplitudes in digital full scale (FS).
  Signed B-bit PCM words are divided by `2**(B - 1)`. Floats retain their
  values with 1.0 as nominal full scale, including values above unity.

Each array access reads the selected frames, so request arrays inside the
`with` block and keep the returned values for reuse. For metadata alone,
call `summary()` without requesting arrays. It records source identity
and interpretation, absolute bounds in frames and seconds, channel mapping,
units, operations and limitations. The arrays and JSON-compatible summary
remain usable after close.

## Handle failures

Catch `audio_investigation.AudioError` around the `with` block. Use its
`code` for program logic and `message` for details.

| Code | What to check |
| --- | --- |
| `io_error` | Check that the input is a readable regular file that stays unchanged during use. Check available temporary space for compressed inputs. |
| `decoder_unavailable` | For MP3, check that `ffprobe` and `ffmpeg` are installed and executable on `PATH`. |
| `unsupported_format` | Check the container and sample encoding. Supply a description for headerless PCM. |
| `invalid_raw` | Check each raw field and omit `raw` for a recognized container. |
| `invalid_data` | Check for empty or truncated audio, inconsistent headers, decoding failures or non-finite samples. |
| `invalid_selection` | Check for a nonempty frame interval within the recording and at least one distinct, in-range channel. Use integer indices. |

## Run the tests

From the repository root with the installed environment active, run

```bash
python -m unittest discover -s toolkit/tests
```

Tests generate recordings in temporary directories. The MP3 integration
tests need host FFprobe and FFmpeg with the `libmp3lame` encoder.
