# Audio investigation toolkit

## Install in WSL

The 0.3.0 candidate requires Python 3.11 or newer. WSL checks use
Python 3.14.4. For a clean candidate check, [install the wheel and
matching skill](#install-a-matching-wheel-and-skill) outside the checkout.
The [new examples](#check-incomplete-recordings) cover file gaps, acoustic
measurements and offline DSP.

### Editable development setup

Use the existing WSL environment for a development checkout. From the
repository root, check the target before installing or refreshing. If you also use the
[personal skill](../README.md#install-the-personal-skill-in-wsl), check
its link first. Python and the CLI work without Codex.

```bash
source ~/.venvs/audio-investigation/bin/activate
command -v python
realpath -e toolkit
python -m pip show audio-investigation
```

Expect `~/.venvs/audio-investigation/bin/python`. A missing package is
normal on first install. For an installed package, **Editable project
location** should match the printed toolkit path. If the interpreter is
wrong or that field is missing or different, preserve the installation.
Check activation and locate the intended checkout before proceeding.
Avoid masking a mismatch with `PYTHONPATH`.

For first setup or a refresh of this checkout, run

```bash
python -m pip install -e ./toolkit
```

New Python processes pick up source edits directly. Repeat the editable
install for changed dependencies, package metadata or CLI entry points.
The [package](pyproject.toml) requires NumPy, SciPy, SoundFile, Zstandard
and Matplotlib. The optional `acoustics` extra adds no dependencies.
For non-JSON CamillaDSP YAML use `python -m pip install -e './toolkit[dsp]'`
instead. This adds only PyYAML ≥6 and <7. The external engine is separate.
Only [standalone MP3](#open-compressed-recordings) also
requires host `ffprobe` and `ffmpeg` on `PATH`. Check those separately
with `ffprobe -version` and `ffmpeg -version`.

Verify from outside the checkout. In a new shell activate the same
environment first, or call its `bin/python` and `bin/audio-investigation`
directly.

```bash
(
  set -e
  cd /
  unset PYTHONPATH
  python -m pip check
  python -IB -c 'import audio_investigation as audio; print(audio.__file__)'
  command -v audio-investigation
  audio-investigation --version
  audio-investigation --help
)
```

Expect no broken requirements, this checkout's
`toolkit/src/audio_investigation/__init__.py`, the environment's
`bin/audio-investigation` and the command list. If the import or command
comes from elsewhere, check activation and the editable target again
before using it. Try [a selected passage](#measure-a-selection-from-the-command-line-or-python)
with both interfaces. These checks cover offline access only.

Only plotting loads Matplotlib during toolkit use. It renders PNGs with
the headless Agg canvas. The WSL environment uses a private temporary
Matplotlib cache. No display server or viewer is needed.

### Install a matching wheel and skill

Use the wheel and complete `skill/` tree from the same trusted build.
Check both digests against the build record. In a separate Bash shell
from the repository root, set `wheel` to the absolute path of
`audio_investigation-0.3.0-py3-none-any.whl`. Use a fresh private
directory outside Git. The following example changes only that shell
and its disposable files. Keep the environment at its original path.

```bash
set -eu
umask 077
: "${wheel:?Set wheel to the absolute candidate wheel path}"
seed=~/.venvs/audio-investigation/bin/python
review=$(mktemp -d)
export HOME="$review/home"
unset PYTHONPATH
mkdir -p "$HOME/.venvs" "$HOME/.codex/skills" "$review/project"
"$seed" -IB -m venv "$HOME/.venvs/audio-investigation"
cp -R skill "$review/skill"
ln -sT "$review/skill" "$HOME/.codex/skills/audio-investigation"
source "$HOME/.venvs/audio-investigation/bin/activate"
cd "$review/project"
python -m pip install "$wheel"
python -m pip check
python -IB -c 'import audio_investigation as ai; print(ai.__file__)'
command -v audio-investigation
audio-investigation --version
realpath -e ~/.codex/skills/audio-investigation
test -r ~/.codex/skills/audio-investigation/scripts/listen.py
test -r ~/.codex/skills/audio-investigation/scripts/present.js
```

For a clean DSP install use `python -m pip install "${wheel}[dsp]"`
in place of the base install line in another fresh shell. For offline
installation, set `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` to a verified
wheel directory with compatible dependencies before running pip.
Expect 0.3.0, the private environment's console and site-packages,
and the matching skill copy. The link and both helper paths check
shell resolution only. They cannot establish desktop selection, a
fresh listening allowance or receipt. Changing HOME does not move
the temporary per-user ledgers or checkpoints. Do not initialize a
listening run for these checks.

### Upgrade from the released 0.2.0

Check the installed location and metadata with
`python -m pip show audio-investigation`. Confirm the actual 0.2.0 tag
(`24b6b461bf4d83452c3a192c62035363d9a2ab3d`) for the starting pair.
A later editable checkout with the same version can contain additional
listening or memory commands. Switching to this candidate loses those
additions. Keep that installation separate.

Rehearse the upgrade only on a disposable tagged install. Retain the
old wheel, matching skill and any unfinished work with its dependencies.
From the candidate checkout with the disposable environment active,
use a new path for the skill. In this example the old link is the
one created inside the private review home above. Use `"$wheel"`
without `[dsp]` for a base upgrade.

```bash
set -eu
test "$HOME" = "$review/home"
test "$VIRTUAL_ENV" = "$HOME/.venvs/audio-investigation"
test "$(realpath -e ~/.codex/skills/audio-investigation)" = "$review/skill"
test ! -e "$review/skill-0.3.0"
cp -R skill "$review/skill-0.3.0"
python -m pip install --upgrade "${wheel}[dsp]"
ln -sT "$review/skill-0.3.0" "$review/next-skill"
mv -T "$review/next-skill" ~/.codex/skills/audio-investigation
cd "$review/project"
python -m pip check
audio-investigation --version
python -IB -c 'import audio_investigation as ai; print(ai.__file__)'
command -v audio-investigation
realpath -e ~/.codex/skills/audio-investigation
```

Expect the private 0.3.0 pair. Reopen an earlier investigation by file
and check source bindings before reuse. Keep original method versions.
For rollback use the retained pair in its own environment. Do not mix
skill and toolkit revisions or migrate listening state by copying a
directory. See the [earlier API change](../docs/releases/v0.2.0.md#upgrading-from-011)
for callers coming from 0.1.1.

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
For FLAC, the toolkit follows the [encoded subframes](https://www.rfc-editor.org/rfc/rfc9639.html#section-9)
and checks each frame's rate, channel count and sample width against
STREAMINFO, including frames that inherit stream defaults. Stereo coding
may change between frames.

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
With explicit raw settings, a possible Layer III sync word alone does not
establish MP3 framing. A matching next packet boundary, a complete single
packet, an ID3 header or an ambiguous free-format header still blocks raw
interpretation.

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
once per open. The toolkit checks bytes skipped before the first reported
packet for ID3v2 tags or a recognized [Xing, Info or VBRI header](https://ffmpeg.org/doxygen/trunk/mp3dec_8c_source.html).
Unexplained skipped data invalidates the recording.
Frame zero is the first PCM frame it emits. The number of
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

## Measure a selection from the command line or Python

Run `audio-investigation analyze PATH` for the whole recording. It accepts
the same raw PCM, frame and channel options as `inspect`. For a 48 kHz WAV
with at least three channels and 76,800 frames, measure channels 2 and 0
from 1.0 s up to, but excluding, 1.6 s. Count windows at or below −60 dBFS.

```bash
audio-investigation analyze capture.wav --start-frame 48000 --stop-frame 76800 \
  --channels 2,0 --quiet-dbfs -60
```

In Python, call `analyze` inside the open context. Use
`analyze(source.select())` for the whole recording. The equivalent crop is

```python
import json
from audio_investigation import analyze, open_audio

with open_audio("capture.wav") as source:
    view = source.select(48000, 76800, channels=[2, 0])
    result = analyze(view, quiet_dbfs=-60)

summary = result.summary()
print(json.dumps(summary, allow_nan=False, indent=2))
```

Both scan bounded blocks at the source rate without mixing, gain or
resampling. Exit 0 gives one strict JSON object on stdout equal to the
Python summary. The summary omits samples and time series. By default
analysis leaves no files and starts no listening run. A Python result
keeps its measurements after close without retaining audio or a decoder.

`input` preserves the complete selection summary, including the original
digest, absolute frame bounds, zero-based source indices, roles and decoder
limitations. For MP3 the bounds refer to decoded frames.
`source_duration_seconds` and `selected_duration_seconds` divide the
respective frame counts by the source rate. `method` records the measurement
conventions, revision and software versions.

Read `channels` in selection order. Each record identifies its `source_index`
and covers all `sample_count` frames.

- `peak_fs` is the largest absolute sample, `dc_fs` the signed mean and
  `rms_fs` the root mean square including DC. Divide signed B-bit PCM words
  by `2**(B - 1)` to get FS. Float and decoded MP3 use nominal unity.
  Method revision 5 sums signed values exactly across reads and rounds the
  final mean to binary64, preserving small offsets after cancellation.
- `peak_dbfs` and `rms_dbfs` use `20 log10(amplitude / 1 FS)`. A unity-peak
  sine over whole cycles reads 0 dBFS peak and about −3.01 dBFS RMS.
  Zero amplitude gives JSON `null` with `zero_amplitude` in the matching
  `_reason` field. There is no artificial dB floor.
- `limits.native_endpoints` gives each signed PCM endpoint and its exact
  hit count. The positive endpoint is one code below +1 FS. Float and
  decoded MP3 have no integer endpoints. Their `limits.at_unity_count`
  and `limits.above_unity_count` count magnitudes equal to and above 1 FS.
  These indicators alone cannot confirm or rule out earlier clipping,
  intersample overload or audible distortion. Sample peak excludes peaks
  between samples.
- `zero_count` counts exact zeros. `joint_zero_frames` counts frames where
  every selected channel is zero. `digitally_silent` requires zeros throughout
  the channel or selection. The counts alone cannot locate a gap.

Each entry in `pairs` compares the first selected channel with one other
channel. For `source_indices` of `[2, 0]`, `rms_difference_db` is channel 2's
RMS level minus channel 0's. It is unavailable if either RMS is zero.
`correlation` is the zero-lag Pearson coefficient after subtracting the
means. A constant channel or fewer than two frames leaves it undefined.
Missing values have a `_reason` field. A solo has an empty pair list.

### Quiet windows and dynamics

Each channel's `crest_db` is its sample peak level minus its RMS level
over **all selected frames**. A constant nonzero magnitude gives 0 dB.
On a silent channel the ratio is undefined (`null`, `zero_amplitude`).

To describe changes over time, analysis starts consecutive rectangular
RMS windows at the first selected frame. Round 100 ms once to the nearest
frame, ties up, with a one-frame minimum. The shared `rms_windows` record
gives `width_frames`, complete window `count` and `unused_tail_frames`.
At 11,025 Hz, 6,615 frames give five windows of 1,103 frames each. The
remaining 1,100 frames still contribute to whole-selection measurements.

- Pass a finite `quiet_dbfs` to count complete windows at or below that
  threshold per channel, including zero windows. The same RMS reference
  applies throughout, with DC included and 1 FS equal to 0 dBFS. Check
  `rms_windows.quiet_dbfs` for the threshold. The channel's
  `quiet_window_count` is null with `not_requested` if omitted or
  `too_short` if requested without a complete window.
- With at least ten complete windows, rank **all** their RMS amplitudes
  from lowest to highest, including zeros regardless of the quiet threshold.
  P10 and P90 use one-based ranks `ceil(0.1 × count)` and `ceil(0.9 × count)`
  without interpolation. Read `p10_rms_fs`, `p90_rms_fs` and the corresponding
  `_dbfs` levels. `window_spread_db` is P90 minus P10 in dB.
- Fewer than ten windows leave both percentiles and spread unavailable
  (`insufficient_windows`). A zero P10 makes the spread unbounded when P90
  is positive (`zero_p10`) and undefined when both are zero
  (`zero_percentiles`). Both cases give a null spread.

Try half a second each at 0.125 and 0.5 FS in a temporary mono recording.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import soundfile as sf
from audio_investigation import analyze, open_audio

with TemporaryDirectory() as directory:
    path = Path(directory) / "levels.wav"
    sf.write(path, np.repeat([0.125, 0.5], 24000), 48000, subtype="PCM_16")
    with open_audio(path) as source:
        result = analyze(source.select(), quiet_dbfs=-15)

summary = result.summary()
channel = summary["channels"][0]
print(channel["crest_db"], channel["window_spread_db"])
print(channel["quiet_window_count"], "of", summary["rms_windows"]["count"])
```

The peak sits about **2.7470 dB** above the whole-selection RMS. The two
window levels differ by **12.0412 dB**, and **5 of 10** windows meet the
−15 dBFS criterion. Moving the threshold to −30 dBFS changes only the
quiet count to zero. The spread describes typical variation in this crop.
It depends on window placement and can miss brief excursions. Device
dynamic range needs a noise reference, and EBU Loudness Range uses a
different, gated loudness distribution.

### Integrated programme loudness

Read `summary["loudness"]["integrated_lufs"]` for the selected programme's
integrated loudness relative to nominal full scale. A null value has an
`integrated_lufs_reason`. Signal statistics still cover every selected
channel and frame, including LFE and any unused loudness tail.

| Reason | Interpretation |
| --- | --- |
| `unsupported_rate` | The source rate falls outside 8,000 through 1,048,575 Hz. |
| `missing_assignment` | Check `unresolved_indices` against the programme layout. |
| `all_excluded` | Every selected channel is LFE. |
| `too_short` | No complete 400 ms block fits. At 48 kHz the first needs 19,200 frames. |
| `below_gate` | Blocks were evaluated but none survived. A nonzero signal can give this result. |

**Choose the programme channels first.** The meter sums their weighted
powers. With equal weights and the same surviving blocks, an inverted
duplicate adds about 3.01 LU over a solo even if a mono mix would cancel
the pair. Each entry in `loudness.channels` records the source
index, original role, power weight, basis and exclusion in selection order.
Speaker labels imply nominal positions. A solo keeps the full source layout.

| Source evidence | Power weight |
| --- | --- |
| Unlabelled mono or stereo | Assume 1 each unless assigned |
| Fronts, including off-centre, back centre and tops | 1 |
| Side surrounds | 1.41 |
| Back left/right with both sides present | 1 for distinct rears |
| Back left/right without both sides | Assign 1.41 for surrounds or 1 for true rears |
| Unlabelled source with more than two channels | Supply verified assignments even for a solo |
| Low frequency effects (LFE) | 0, excluded |

For example, take one second of four-channel raw PCM at 48 kHz. Suppose
the recorder's track sheet identifies channel 0 as front left and 2 as
a side surround. The file itself carries no speaker labels.

```python
from audio_investigation import RawPCM, analyze, open_audio

raw = RawPCM(48000, 4, "s16le", "interleaved")
weights = [(0, 1), (2, 1.41)]
with open_audio("programme.pcm", raw=raw) as source:
    view = source.select(channels=[2, 0])
    unknown = analyze(view)
    assigned = analyze(view, loudness_weights=weights)
    short = analyze(source.select(0, 19199, [2, 0]), loudness_weights=weights)

for result in (unknown, assigned, short):
    meter = result.summary()["loudness"]
    print(meter.get("integrated_lufs_reason"), meter["integrated_lufs"])
```

With 997 Hz sines peaking at 0.5 FS on channel 0 and 0.25 FS on channel 2,
expect `missing_assignment`, about **−7.72 LUFS**, then `too_short`.
The weights bind by **source index** and appear as 1.41 then 1 in this
view. Supply exactly one pair per selected index or omit the option.
Explicit weights can resolve unknowns and ambiguous backs. They cannot
override fixed roles or change the source metadata. Zero asserts LFE.
Leave microphone, reference and unrelated driver feeds out of the selection.

**Method and limits.** This estimate uses
[ITU-R BS.1770-5](https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1770-5-202311-I%21%21PDF-E.pdf)
K-weighting and gating. Each channel starts at rest at the crop boundary,
so the result can differ from a running meter with earlier history. At
48 kHz the filter uses the Annex 1 tables. At other supported integer
rates it maps poles and zeros to the source clock and matches the tabulated
gain at 997 Hz. The 0.1 dB response target from 20 Hz to the lower of
20 kHz and Nyquist concerns filter gain alone. Gate membership can change,
and ultrasonic energy can contribute. This estimate establishes neither
compliance nor audibility and cannot predict how loud a tone will sound.

Read `loudness.blocks` for complete block count, width, actual step sizes,
absolute half-open `covered_interval` before gating and `unused_tail_frames`.
Round 400 ms to frames once and each start independently at multiples of
100 ms from the crop, with ties up. At 11,025 Hz the steps alternate
between 1,103 and 1,102 frames. No block is padded.

For weighted mean-square power P, the level is `−0.691 + 10 log10(P)` LUFS.
`absolute_count` counts blocks strictly above −70 LUFS. The relative gate
is 10 LU below the level of their **mean power** and is unavailable when
none pass. `final_count` counts blocks strictly above both gates.
Integrated LUFS is the level of the final mean power.

### Save local detail

To export the assigned raw example above, choose **one** of the following
in a directory containing `programme.pcm`. Use a new path each time.

```bash
audio-investigation analyze programme.pcm \
  --raw-rate-hz 48000 --raw-channels 4 --raw-format s16le --raw-layout interleaved \
  --channels 2,0 --loudness-weights 0=1,2=1.41 --details programme.json
```

```python
import json
from audio_investigation import RawPCM, analyze, open_audio

raw = RawPCM(48000, 4, "s16le", "interleaved")
with open_audio("programme.pcm", raw=raw) as source:
    result = analyze(source.select(channels=[2, 0]), loudness_weights=[(0, 1), (2, 1.41)])

summary = result.write_details("programme.json")
print(json.dumps(summary, allow_nan=False, indent=2))
```

Both return the summary with `details` set to the published path. Omit
`--details` or call `result.summary()` for a snapshot without that field.
The caller owns the exported file. Keep it with the relevant evidence,
outside this repository and the skill installation.

| Detail field | Contents |
| --- | --- |
| `summary` | Same summary as the successful export, including the path, channel bindings, power weights, assumptions and limitations |
| `source_indices` | Source channel order for each window's `rms_fs` vector |
| `k_weighting_sos` | Actual filter rows in `b0, b1, b2, a0, a1, a2` order, empty if no blocks were evaluated |
| `rms_windows` | Complete windows in time order, including zero and quiet windows |
| `loudness_blocks` | Evaluated blocks in time order with `weighted_rms_fs` (square root of weighted power), `passed_absolute` and `passed_both` |

Both series use zero-based `index` within the series and absolute source
bounds `[start_frame, stop_frame)`. An empty series means no complete
records were evaluated. Read gate thresholds in LUFS or use
`absolute_gate_rms_fs` and `relative_gate_rms_fs` for the exact linear
comparisons. A missing relative gate leaves every `passed_both` false.

The writer streams records into a private file in the destination directory,
then flushes and closes it before publishing by hard link. Existing paths,
including links to the source, are refused. A handled write or close failure
removes the unfinished file. The Python result remains usable for another
attempt.

Once the writer creates the destination link, the export is complete.
If removing the temporary link fails, Python logs its path. The CLI shows the
warning on stderr, prints the usual summary on stdout and exits 0. The
published file is ready to use. No retry is needed.

On [failure](#handle-failures) the command leaves stdout empty.
Exit 1 gives JSON `code` and `message` on stderr. Exit 2 gives syntax help.

### Budget memory and disk

For each live result with C selected channels, W complete RMS windows and
B evaluated loudness blocks, allow **8 × (C × W + B) bytes** for retained
values. Ranking uses one additional **8 × W** byte row when W is at least
ten. Get W and B from `rms_windows.count` and `loudness.blocks.count`.
At 48 kHz there are 36,000 windows per hour. A continuous 24-hour selection
of eight channels with eligible loudness retains 59.33 MiB and uses another
6.59 MiB for ranking. Leave room for Python, scientific libraries, decoders,
bounded sample and filter buffers, and summary data. Release results when
finished. No statistics scratch files are used.

Allow disk space for the complete requested JSON file. A synthetic day
like the one above encoded to about 307 MiB. Size varies with the values.
A crop reduces analysis work, but opening still validates the whole input.
[Compressed inputs](#open-compressed-recordings) need temporary storage
for the full Zstandard expansion or 8 bytes per decoded MP3 sample across
all channels. A recoverable allocation failure gives `resource_exhausted`.
If the OS kills the process, error reporting and cleanup cannot be guaranteed.

## Compare two recordings from the command line

Run `audio-investigation compare A B`. Prefix the usual frame, channel and
raw PCM options with `--a-` or `--b-` independently. Repeat `--pair I J`
for each correspondence in original channel numbers. Only two solos
have an implicit pair. With no export, stdout is the Python comparison
summary. No listening state or output file is created.

For example, compare two 48 kHz crops using an unaffected lead-in on
channel 1 of each recording. The two reference triples give channel,
absolute first frame and exclusive stop. The search spans ±480 frames
relative to the **target** starts.

```bash
audio-investigation compare a.wav b.wav \
  --a-start-frame 48000 --a-stop-frame 96000 --a-channels 2 \
  --b-start-frame 96000 --b-stop-frame 144120 --b-channels 0 \
  --pair 2 0 --align --max-lag-frames 480 \
  --reference 1 24000 48000 1 72080 96000 --events
```

Use `--estimate` in place of `--align` to leave timing unchanged. To assume
a delay instead of searching, replace the search and reference options
with e.g. `--lag-frames 120` for B later by 120 grid frames. Use `--resample`
to enable a common grid for different rates. Add `--match-gain 2 0 48000 72000`
only for a separate numerical fit on that pair and absolute A interval.
Set `--event-tolerance-ms` and `--limit` with `--events`. For native spectral
evidence add e.g. `--spectrum --band-hz 900 1100 --window-ms 100`.

Append at most one export to the example. With multiple pairs also give
`--view-pair I J`. Use fresh paths.

- `--basis aligned --plot waveform --output aligned.png` draws a shared axis.
  A `spectrogram` accepts the same band and window options as `--spectrum`.
- `--basis aligned --excerpts left.wav right.wav --excerpt-frames 57600 62400`
  crops both originals from absolute A bounds. Optional `--rate-hz`, `--gain`
  and `--cue-hz` apply to both copies.

The default basis is `original`. Other choices are `common_rate`, `aligned`
and, for plots only, `corrected` and `gain_matched`. The comparison gains an `export`
field with the corresponding Python export summary. Check its `status`.
An unavailable view gives a reason and no file. An invalid request or
failed publication exits 1 with JSON on stderr and empty stdout.

### Request advanced timing or phase

The default timing model is `integer`. To separate a steady timing trend
from a moved marker, use a pilot spanning both targets. For the
[12-second fixture](../docs/listening-evaluation.md#compare-drift-and-a-moved-edit)
keep the control and edited channels separate.

```bash
audio-investigation compare a.wav b.wav --a-channels 1,2 --b-channels 1,2 \
  --pair 1 1 --pair 2 2 --align --timing-model drift --max-drift-ppm 100 \
  --max-lag-frames 64 --reference 0 0 576000 0 0 576000 --events \
  --plot waveform --view-pair 2 2 --basis corrected --output corrected.png
```

For a constant sub-frame shift choose `--timing-model fractional` and
omit the drift bound. Both models require `--estimate` or `--align` and a
positive integer search radius. A drift bound must be finite, positive
and below 1,000,000 ppm. For all local timing or paired spectral records
replace the plot and its options with `--details NEW.json`.

Compare simultaneous channels with no fit, or compare the first channel
with a different-rate solo. For example, take a 48 kHz stereo WAV and
a 44.1 kHz mono WAV.

```bash
audio-investigation compare stereo.wav stereo.wav --pair 0 1 \
  --phase-coherence --band-hz 999 1001 --window-ms 100
audio-investigation compare stereo.wav low.wav --pair 0 0 --phase-coherence
audio-investigation compare stereo.wav low.wav --pair 0 0 --phase-coherence --resample
```

Expect `rate_mismatch` on the second request. The last uses a separate
44.1 kHz grid. Check the passband and support before interpreting a bin.
`--spectrum`, `--phase-coherence` and spectrograms share band and window
settings. Native spectral deltas are unavailable when drift gives unequal
native durations or a fractional shift leaves no shared native boundaries.

## Compare two recordings in Python

Pass two open selections to `compare`. Use `source.select()` for a whole
recording. Two solo selections imply one pair. Otherwise supply one or
more `(A, B)` pairs in the desired result order. Each index names a
**source channel** and must be selected on that side. A channel can appear
in at most one pair per side.

For example, take two 48 kHz files with at least four channels in A and
two in B. Compare A channel 2 with B channel 0, then A channel 0 with B
channel 1. Keep A channel 3 for inspection on its own.

```python
from audio_investigation import compare, open_audio

with open_audio("a.wav") as left, open_audio("b.wav") as right:
    a = left.select(48000, 96000, channels=[2, 0, 3])
    b = right.select(96000, 144120, channels=[1, 0])
    result = compare(a, b, pairs=[(2, 0), (0, 1)])

summary = result.summary()
original = summary["views"]["original"]
print(summary["settings"]["unpaired_channels"])
print(original["support"]["b"]["unmatched_suffix_frames"])
for pair in original["pairs"]:
    print(pair["source_indices"], pair["pair_count"], pair["rms_difference_db"],
          pair["correlation"], pair["residual"]["extremum"])
```

Each selection starts at elapsed zero. Here 48,000 frames pair at zero
shift. B's last 120 frames, `[144000, 144120)`, contribute only to its
full statistics. Read `original["full"]` for both selections' channel
levels, signed means, zeros, limit counts and mapped differences over
their **entire** durations. Check `support.equal_duration` before using
those differences. Channel roles and any unknowns or conflicts appear
in `settings.pairs`. The requested order is preserved.

Differences are **A minus B**. For example, if paired B is −0.5 times
a varying A, the paired RMS difference is about +6.0206 dB and correlation
is −1. Only correlation subtracts the means. If A's largest absolute
sample first occurs at frame 60000 with +0.5 FS, B has −0.25 FS at
108000 and the signed residual there is +0.75 FS. The extremum gives
both half-open source intervals. Exact cancellation has no extremum or
finite dBFS level. Coincident selection starts alone cannot establish
synchrony, polarity or cause.

At different rates, `support.shared_duration_seconds` still reports common
elapsed time. Each side's `shared_stop_frame_ratio` gives its exact absolute
boundary as `[numerator, denominator]`. The full measurements remain
available. `original["pairs"]` is `None` with `pairs_reason` set to
`rate_mismatch`. By default no conversion, timing estimate or gain adjustment runs.

Each call to `result.summary()` returns a fresh JSON-compatible snapshot.
`inputs.a` and `inputs.b` retain the source descriptions, operations and
timing caveats. The `comparison_id` binds both recordings, interpretations,
selections, ordered pairs, settings and method versions independently of
file paths. Comparison reads in blocks and writes no output files.

### Supply a delay and trace the overlap

Pass `lag_frames=120` to the call above to test a specific timing assumption.
**Positive means B occurs later.** Pair A row `k` with B row `k + 120`,
counting from their own crop starts. This advances B for subtraction.
At 48 kHz the assumed delay is +2.5 ms. The two file positions differ
by +1.0025 s because B's crop also starts one second later in its file.
Neither difference establishes device latency or a shared capture clock.

`views.aligned` keeps this conditional result beside `views.original`.
Here A [48000, 96000) pairs with B [96120, 144120). Check each side of
`support` for the paired interval and unmatched prefix and suffix. A
negative lag skips leading A samples. Supplying zero explicitly tests
coincident starts. If no rows overlap, `pairs` is `None` with reason
`no_overlap` and both selections are wholly unpaired. Nothing wraps or
pads the comparison.

### Compare different nominal rates

Set `resample=True` to add `views.common_rate` at zero shift when the rates
differ. Equal rates pass through unchanged. Any supplied delay uses the
lower rate R. For selection starts a and b and source rates Fa and Fb,
the exact nominal source positions are `a + k Fa/R` and
`b + (k + lag_frames) Fb/R`. Divide each by its own source rate for
file seconds. The grid retains its origin even when filtering drops rows.

For example, take silent mono files at 44.1 and 48 kHz with a single
+0.25 FS impulse added at B frame 101280. Test a +10 ms B delay.

```python
from fractions import Fraction
from audio_investigation import compare, open_audio

with open_audio("a44100.wav") as left, open_audio("b48000.wav") as right:
    a = left.select(44100, 54100)
    b = right.select(96000, 106000)
    result = compare(a, b, resample=True, lag_frames=441)

views = result.summary()["views"]
print(views["original"]["pairs_reason"])  # rate_mismatch
print(views["common_rate"]["operations"])  # both filters and zero-shift pairing
aligned = views["aligned"]
peak = aligned["pairs"][0]["residual"]["extremum"]
print(peak["a_frames"], peak["b_frames"])  # [48510, 48511] [101280, 101282]
print(Fraction(*peak["b_map"]["stop_frame_ratio"]) - 101280)  # 160/147
print(peak["b_map"]["filter_frames"])  # [101217, 101344]
```

The peak occupies A grid row 4410. Its nominal B interval ends at
101280 + 160/147. The covering bounds round outward. The wider
`filter_frames` identify the input samples used to compute that row.
Inspect the originals before assigning an onset to a filtered peak.

Both sides use a delay-compensated Kaiser low-pass with a passband through
90% of the lower Nyquist frequency and a 90 dB design target from Nyquist.
Only complete rows with all taps inside the crop count. Each side's
`support` reports the valid grid range, excluded edges and any fractional
tail. Compare residuals on like support. Filter mismatch, sub-frame
timing and clock drift can all leave differences. A reduced rate factor
above 4096 gives `unsupported_rate_ratio`. If a crop has no usable
interior, `pairs_reason` reports `insufficient_filter_support`. Both
cases preserve the original measurements.

### Estimate a delay without fitting away the change

Use `timing="estimate"` to inspect a possible offset while keeping the
comparison at zero shift. Use `timing="align"` to apply a supported estimate.
Both require a positive integer `max_lag_frames` on the comparison grid.
For a known or hypothetical shift, use `lag_frames` alone. Its status is
`supplied` and every conclusion depends on that assumption.

Choose a distinctive shared passage away from the suspected change.
`reference` takes one `(channel, start, stop)` per recording, in absolute
source frames. This can be an earlier passage or another channel. With
one mapped pair, omitting it uses the targets themselves. Treat that
fit as exploratory. With multiple pairs an explicit reference is required.
Use one common reference to preserve differences between channels.

For example, suppose a 48 kHz broadband lead-in on channel 1 contains
the same landmark at A frame 36000 and B frame 84120. Compare A channel
2 with B channel 0 and fit gain on the first half of the target.

```python
from audio_investigation import compare, open_audio

with open_audio("a.wav") as left, open_audio("b.wav") as right:
    a = left.select(48000, 96000, [2])
    b = right.select(96000, 144120, [0])
    result = compare(
        a, b, timing="align", max_lag_frames=480,
        reference=((1, 24000, 48000), (1, 72080, 96000)),
        match_gain=(2, 0, 48000, 72000),
    )

summary = result.summary()
timing = summary["timing"]
print(timing["status"], timing["estimated_lag_frames"], timing["applied_lag_frames"])
if timing["status"] == "supported":
    print(timing["targets"])
else:
    print(timing["reasons"])
gain = summary["gain"]
if gain["status"] == "applied":
    print(gain["factor"], gain["remaining"])
else:
    print(gain["factor_reason"])
```

For a unique, consistent copy, expect `supported 120 120`. The two
landmarks differ by +40 frames relative to the **lead-in** starts and
+120 relative to the **target** starts. A later change at A frame 60000
and B frame 108144 still differs by +24 frames. Check `timing.support`
for the fitted samples and `views.aligned.support` for the target samples.
`timing.targets` reports transfer to other channels or intervals and the
similarity of each pair. A strong pilot can accompany unrelated takes.
Weak or undefined similarity leaves polarity unresolved. Even a strong
sign describes only the measured interval under the stated timing.

The provisional search ranks absolute Pearson correlation and retains
its sign. Each lag needs at least 64 real pairs and half the shorter
usable reference. The peak must reach 0.80, have eligible neighbors,
lie inside the search limits and have no competing maximum within 0.05.
A tie or more than three contiguous positions within 0.05 also defeats
uniqueness. At least two thirds of the A reference must independently
support the same sign and a delay within one frame of the overall peak.
An informative conflicting third vetoes alignment.

The search directly rechecks close scores, uncertain variances and
reported peaks. Nearby lags share bounded reads, but each uses its own
overlap and centred samples. On repetitive material every eligible lag
may need a recheck, both overall and in each third. A wider search can
therefore take proportionally longer even when the result is ambiguous.

For a refusal example, take two identical mono recordings of a varying, repeating
16-frame pattern, each 2400 frames long.

```python
from audio_investigation import compare, open_audio

with open_audio("repeat-a.wav") as left, open_audio("repeat-b.wav") as right:
    result = compare(left.select(), right.select(), timing="align", max_lag_frames=100)

summary = result.summary()
timing = summary["timing"]
print(timing["status"], timing["reasons"], timing["applied_lag_frames"])
print(timing["best"], timing["alternatives"], timing["omitted_peaks"])
print(summary["views"]["aligned_reason"])
```

Expect `ambiguous` and no applied lag. Multiple placements a cycle apart
score equally well. The summary shows up to five peaks including the
best. `unreliable` flags weak strength, poor support or inconsistent timing.
`impossible` covers missing grids, insufficient overlap or no variation.
Review the reasons, margin, near-peak range and individual regions when
available. Correlation scores carry no probability interpretation.
One frame is the search resolution. A narrow search can hide another
period, and clock drift or an echo can still bias a supported result.

### Separate drift from a moved edit

For a 12-second 48 kHz pair with a shared pilot on channel 0, an unchanged
control on 1 and a marker on 2, inspect the originals first. Suppose the
markers are at A 470000 and B 470048. Fit only the pilot.

```python
from fractions import Fraction
from audio_investigation import compare, open_audio

with open_audio("a.wav") as left, open_audio("b.wav") as right:
    a, b = left.select(channels=[1, 2]), right.select(channels=[1, 2])
    result = compare(a, b, pairs=[(1, 1), (2, 2)], timing="align",
                     timing_model="drift", max_lag_frames=64, max_drift_ppm=100,
                     reference=((0, 0, 576000), (0, 0, 576000)))
summary = result.summary()
timing = summary["timing"]
print(timing["status"], timing["reasons"])
if timing["applied_model"]:
    model = timing["applied_model"]
    prediction = Fraction(*model["offset_frames_ratio"]) + 470000 * Fraction(*model["rate_ratio"])
    print(470000, float(prediction), float(470048 - prediction))
    print(summary["views"]["corrected"]["pairs"][0]["residual"]["rms_fs"])
```

With a half-frame initial delay and +50 ppm, A 470000 predicts B 470024.
The marker retains +24 native B frames if the pilot timing transfers to
both targets. At A 480000 the prediction is B 480024.5. For other crops
subtract the A origin, convert to grid rows, then add the B origin after
mapping back to native B frames. Check `support` for the actual paired
range and both filter footprints. A residual peak locates a difference.
Check the corresponding marker on the original recordings.

Use `timing="estimate"` to inspect `estimated_model` without changing
pairing. The model reports B minus A in file seconds even for estimate-only
requests. At A grid row k, add `b_minus_a_file_seconds_at_zero_ratio` to
k times `b_minus_a_file_seconds_per_row_ratio`, reading each ratio as a
fraction. For example, a +120-frame delay at 48 kHz is +0.0025 s relative
to the crops. If B starts one second later in its file, the corresponding
file times differ by +1.0025 s.

Use `timing_model="fractional"` without a drift bound for a
constant shift. Only a constant can transfer from a separate lead-in
under an explicit stability assumption. Drift stops at the outermost
supported window centers. No correction follows a refusal. Retain the
native and any common-rate baseline and compare changes on like support
and bandwidth. An offset or trend alone cannot identify a physical cause.

The provisional method searches signed correlation at 1/64-frame
spacing on adjacent 40 ms windows. Drift shortens each window to bound
within-window change to 0.25 frame. Require 128 rows, a unique interior
peak of magnitude at least 0.80 and no competitor within 0.05 or plateau
wider than a frame. A search endpoint within 0.05 of the best magnitude
excludes that window even if the peak is interior. Check the reported
`competitive_endpoints` and whether the window contradicts the fit.
Require support in at least two thirds of complete windows and in every
temporal third. A constant needs at least three windows. Drift needs six or more
spanning one second. Inspect the first conflict, worst residual, polarity
and sensitivity when leaving out each third.

All supported windows must agree to 0.15 frame and share a sign.
Check consecutive jumps against allowed rate change plus that scatter.
A competitive strong boundary peak or a strong ambiguity with no plausible
same-sign placement within 0.15 frame vetoes correction. Ambiguities
cannot extend support. Withhold drift if the rate exceeds the bound or
the excursion is smaller than the greater of 0.25 frame and four times
RMS scatter. The 64-row-radius centered Kaiser sinc on each base grid
trims unsupported edges. It passes up to 85% of the lower effective
Nyquist frequency. Inspect the mapped native filter footprints before
using a gain reference.

### Fit one gain and inspect what remains

`match_gain=(i, j, first, stop)` uses a mapped pair and an absolute A
interval inside the target. Choose an unaffected passage with energy
on both sides. The fit uses the requested unscaled timing basis, including
the shift if alignment was requested. It rounds inward to whole grid rows
and requires paired coverage throughout. On a converted grid, only rows
whose filter inputs fit inside the reference on **both** originals enter
the fit. The phase origin and lag stay fixed. Check `gain.reference.intervals`
for contributing grid rows and each side's `filter_frames`. Rows excluded
from the fit remain in the unscaled comparison and count toward
`gain.remaining` when a gain is available. A silent side, unsupported
alignment or incomplete coverage leaves `views.gain_matched` unavailable
with a reason. No other interval or timing basis is substituted.

The `gain` summary records both source maps and levels for the reference,
the positive B multiplier RMS(A) / RMS(B), its dB change and the remaining
paired material on that pair. For example, if B has half A's amplitude
on the first half and one quarter thereafter, the factor is 2. In
`gain.remaining`, `rms_difference_db` is +12.0412 dB and
`matched_rms_difference_db` is +6.0206 dB. Fitting on the changed
passage itself would hide that difference there. The numerical
`gain_matched` view applies one multiplier across all B pairs, preserving
balance, sign and its parent's support. Inspect `original` and the
unscaled parent alongside it.

### Compare native spectra

Use `spectrum=True` to measure both originals. For example, take one second
of a 1 kHz sine at 0.5 FS peak in a 44.1 kHz mono file and 0.25 FS peak
in a 48 kHz mono file.

```python
from audio_investigation import compare, open_audio

with open_audio("a44100.wav") as left, open_audio("b48000.wav") as right:
    result = compare(left.select(), right.select(), spectrum=True,
                     window_ms=100, band_hz=(900, 1100))

spectra = result.summary()["spectrum"]
pair = spectra["bases"]["original"]["pairs"][0]
print(pair["a"]["band_power_fs2"], pair["b"]["band_power_fs2"])
print(pair["band_power_difference_db"], pair["lines"])
```

Expect 0.125 and 0.03125 FS², or about **+6.0206 dB** from
`10 log10(PA/PB)`. Both lines land at 1000 Hz. The default 100 ms
periodic Hann spans 4410 and 4800 native frames, giving 10 Hz bins
and a 20 Hz matching tolerance. Durations round to nearest frames
with ties up and need at least four frames. The natural FFT uses a
half-window hop rounded down, with a shorter final hop if needed.

The default band runs from DC through the lower Nyquist frequency.
Here B above 22050 Hz is unexamined. Both inclusive band edges must
fit both recordings. Check `full.a` and `full.b` for the individual
settings, resolution, exclusions and findings, even when only one
selection fits a complete window. The paired measurements use the
shared duration at original timing and, when applied, the aligned
coverage rounded inward to simultaneous native frame boundaries.
Neither filtering nor gain matching changes the samples measured here.

Read `band_power_difference_db_reason` when the difference is null.
Zero power, insufficient support, unequal physical windows, different
averaging schedules or unequal bin coverage prevent a ratio. Including
Nyquist on only one side gives that endpoint different weighting.
Comparison revision 6 uses each peak's exact bin center on its own
clock. A separation equal to the larger first-null half-width qualifies
in either direction. Competing peaks remain ambiguous even when rounding
the reported Hz values would favor one. Limited context or omitted
lines can also leave correspondence unresolved.
Leakage can bias both frequency and level. These measurements cannot
establish that a component is absent or identify a transfer function.

### Measure phase and coherence

Use corresponding times for simultaneous channels. To compare channels
0 and 1 of one file in a narrow band, read the unscaled original basis.

```python
from audio_investigation import compare, open_audio

with open_audio("stereo.wav") as source:
    s = compare(source.select(), source.select(), pairs=[(0, 1)],
                phase_coherence=True, band_hz=(999, 1001), window_ms=100).summary()
pair = s["phase_coherence"]["bases"]["original"]["pairs"][0]
print(pair["bins"])
```

B relative to A uses the angle of summed conjugate-A times B in
(−180°, 180°]. A 12-frame delay at 48 kHz is −90° at 1 kHz. A timing
error of one grid frame there rotates the angle by 7.5°. Compare the
uncorrected basis and any unscaled applied basis separately. Never infer
absolute delay by unwrapping phase. Check nominal conversion, clock
assumptions, pilot reuse and fit uncertainty before interpreting phase.

Complete disjoint periodic Hann windows start at the first paired row.
Remove each mean and use the natural FFT. A constant window contributes
no excitation, including when its DC level is nonzero. Divide the squared
magnitude of the summed cross-products by the product of the summed
powers. Exclude DC, Nyquist and centers above the common usable passband.
On each side excitation must
exceed 10⁻⁸ of the strongest usable positive-bin power in that window,
even for a narrow query. Require eight distinct jointly excited paired
windows. Exact sample repeats count once toward this minimum.

All complete windows remain in the aggregate. Jointly excited windows
must supply at least 90% of A power, B power and summed cross magnitudes.
One paired fingerprint including repeats may supply at most 50% of each
joint total. A bounded second pass checks possible majorities and local
angles. A failed share after eight distinct pairs permits only
`diagnostic_coherence`. Supported coherence below 0.80 remains measurable
with phase withheld. Equality admits phase. Close decisions use exact
products of the FFT coefficients during replay, before display rounding.
These provisional screens confer no confidence level.

Use `maximum_departure` for the largest circular difference from supported
aggregate phase and the earliest contributing window. Inspect excluded
counts and tails. A quiet average can hide a brief reversal. For full
records pass `details=out` with `local_output("evidence.json")` entered
before opening either source. Its `summary` matches the returned comparison
and `records` holds every `timing_window` and `phase_bin`, including
refusals. Summaries preview at most ten per series. Temporary timing
storage grows with window count and search scope.

### Relate original event candidates

Set `events=True` to run the [event detector](#choose-sensitivity-and-check-support)
once per original selection. For the [lead-in example](#estimate-a-delay-without-fitting-away-the-change),
keep the same crops and reference. Suppose A channel 2 has an impulse
at frame 60000 and B channel 0 has one at 108144.

```python
from audio_investigation import compare, open_audio

with open_audio("a.wav") as left, open_audio("b.wav") as right:
    a = left.select(48000, 96000, [2])
    b = right.select(96000, 144120, [0])
    result = compare(a, b, timing="align", max_lag_frames=480,
                     reference=((1, 24000, 48000), (1, 72080, 96000)),
                     events=True, event_tolerance_ms=1, limit=10)

events = result.summary()["events"]
for name, basis in events["bases"].items():
    pair = basis["pairs"][0]
    print(name, pair["counts"], pair["by_category"].get("impulse"), pair["omitted"])
    for item in pair["examples"]:
        if item["status"] == "matched":
            print(item["a"]["key"], item["b"]["key"], item["difference_seconds"])
```

The original separation of +144 frames exceeds the default inclusive
1 ms tolerance. After the +120-frame reference shift, B is still
**+24 frames (+0.0005 s) later**. The anchors stay at 60000 and 108144.
Positive differences mean later in B. Times use each source rate and
crop origin. Zero tolerance requires exact coincidence. The tolerance
is independent of detector precision and alignment uncertainty.

Each match requires exactly one same-category candidate in range in
both directions on the mapped channels. Competing endpoints remain
`ambiguous`. An event outside paired coverage is `out_of_overlap`.
One that crosses a boundary or has an unobserved zero-run edge is
`truncated`.

Comparison revision 6 checks whether a complete event could fit at any
tolerated anchor on the other channel. It uses that scan's cell grid,
minimum duration and context. Flanks, an impulse return or a repeat's
preceding block can lie outside paired coverage. Any searched repeat
length can qualify. No eligible anchor gives `unsupported`. An eligible
search with no qualifying detection gives `unmatched`.

For example, at zero tolerance, compare a 48 kHz repeat at A [128, 192)
with a 24 kHz repeat at B [64, 128), both scans starting at zero. With
254 frames on A, only [0, 127) on B is paired. The shortest repeat
needs 64 frames. In `by_category["repeat"]`, A counts one `unsupported`
and B one `truncated`. At 256 frames on A the two unique repeats count
as one `matched` on each side. Break B's only repeat by changing one
sample and A counts one `unmatched`. Different flanks, thresholds, masking
or timing can also explain a miss. Neither coincidence nor a miss proves
a shared cause, a lost sound or a defect.

`scans.a` and `scans.b` retain the original ranked summaries. All
detections participate before display limits. Each pair reports counts
per side, with a match counted once in `total`, and the earliest `limit`
examples (default ten) plus `omitted`. To trace a candidate outside
either list, rerun `detect_events` on that **same selection**, including
channel order, with [full local detail](#locate-event-candidates).
Check its `findings.scan_id` against the corresponding scan, then look
up the record by key or source channel, category and absolute bounds.
Cropping to the event changes detector context and the scan ID.
Comparison uses a private temporary SQLite index whose disk usage
grows with detections. An index failure stops the comparison.

On a corrected basis the search uses inclusive tolerance in A seconds
in both directions. For a unique match, `difference_b_frames_ratio` is
observed B minus predicted B. Divide by the B rate and the fitted rate
ratio for A seconds. Multiply those seconds by the A rate for
`difference_a_frames_ratio`. A one-sided example retains its actual
side, scan ID, key and status without a measured displacement.

#### Recognize a measurement across previews

Validate each parent result and selector under its own revision first.
Keep the parent ID and result fingerprint for provenance. Revision 6
includes the event limit in the comparison ID. Revision 7 (advanced
timing or paired spectral evidence) ignores that display setting.
Neither limit changes the association search. Revision 7 also binds
the requested methods' own revisions. Local timing and phase/coherence
now each use revision 2.

Compare the ordered path-independent source identities, selections,
pair, basis, applicable reference, transforms, maps, support, method
revision, effective measurement settings and quantity. Include event
tolerance, detector settings and the ordered scan IDs and keys for a
match, or the actual side, scan ID and key for a one-sided result.
Ignore destinations, ranks, preview counts and both scan and comparison
display limits. Reject conflicting values or statuses for the same
measurement. An omitted example supplies no association to compare.

### Plot a mapped pair

Use the [48 kHz lead-in example](#estimate-a-delay-without-fitting-away-the-change)
with the later impulses at A frame 60000 and B frame 108144. Keep the
`compare` result itself for follow-up. You can reopen the recordings with
the same interpretations, bounds and channel order. Each export checks
both selections. With multiple mapped pairs, specify `view_pair=(2, 0)`
to follow A channel 2 and B channel 0.

Enter `local_output` **before** opening either recording. Use one fresh
destination per plot and check the result after all contexts close.

```python
from audio_investigation import compare, local_output, open_audio, plot_comparison

def targets(left, right):
    return left.select(48000, 96000, [2]), right.select(96000, 144120, [0])

with open_audio("a.wav") as left, open_audio("b.wav") as right:
    a, b = targets(left, right)
    result = compare(a, b, timing="align", max_lag_frames=480,
                     reference=((1, 24000, 48000), (1, 72080, 96000)))

for kind, basis, path in (("waveform", "original", "before.png"),
                          ("spectrogram", "aligned", "aligned.png")):
    with local_output(path) as out, open_audio("a.wav") as left, open_audio("b.wav") as right:
        a, b = targets(left, right)
        view = plot_comparison(a, b, result, kind=kind, basis=basis, output=out)
    report = view.summary()
    if report["status"] == "completed":
        print(report["output"], report["panels"]["b"]["peak"])
    else:
        print(report["reason"])
```

`original` is the default. It shows the full selections at their recorded
rates, including unmatched tails. The waveform peaks here are at 250 and
253 ms. Derived plots show only paired rows. Choose `common_rate` for
explicit conversion at zero shift, `aligned` for an applied delay or
`gain_matched` for the numerical B multiplier on its fitted timing basis.
An unavailable view or insufficient window support leaves no PNG.

For these integer and original views each panel maps grid row `k` to `grid_origin_frame + k * source_frames_per_grid_frame`.
Divide that position by `source_rate_hz` for file seconds. Elapsed time is
`elapsed_origin_seconds_ratio + k / grid_rate_hz`. Read ratios as
`[numerator, denominator]`. Waveform column bounds follow
`settings.column_edge_grid_frame`. The peak gives the first absolute
maximum and its signed value. A spectral peak identifies an entire
window. Use adjacent entries in `column_slice_edges` and `row_bin_edges`
for a cell's half-open slice and bin ranges. The last slice ends at
the displayed stop, even after a shorter hop. Set `window_ms` and
`band_hz` on the spectrogram call to change the default 100 ms Hann
and common Nyquist band. A 100 ms window cannot locate a 0.5 ms move.

#### Plot a corrected marker

Use the [drift fixture](#separate-drift-from-a-moved-edit) and repeat it
with a quieter eight-frame pilot jump halfway through (`step-` files).
Zoom around the markers while keeping the entire pilot as reference.

```python
from audio_investigation import compare, local_output, open_audio, plot_comparison

for prefix in ("", "step-"):
    with (local_output(prefix + "marker.png") as out,
          open_audio(prefix + "a.wav") as left, open_audio(prefix + "b.wav") as right):
        a = left.select(469600, 470400, [2])
        b = right.select(469600, 470400, [2])
        result = compare(a, b, timing="align", timing_model="drift",
                         max_lag_frames=64, max_drift_ppm=100,
                         reference=((0, 0, 576000), (0, 0, 576000)))
        view = plot_comparison(a, b, result, basis="corrected", kind="waveform", output=out)
    print(view.summary()["status"], view.summary().get("reason"))
```

Expect a corrected PNG for the smooth pilot and an unavailable result
with no second file for the jump. Both panels count rows in A time.
The zoom moves row zero to 469600, where delay is about +23.98 frames.
Check both peaks and the excluded edges. For any column or spectral
window apply `settings.source_map` to **both** panels. Use the actual
short final hop. Spectrograms stay inside the usable passband. The
`gain_matched` plot keeps its unscaled parent's timing. Neither this
numerical gain nor `corrected` timing can be rendered for listening.

### Prepare matched listening copies

Continue with `result` and `targets` above. Enter `paired_output` with
two new paths before opening either source. Both WAVs stay private
until the contexts close successfully. A handled failure publishing
the second file rolls back the first if it still belongs to this call.

```python
from audio_investigation import map_position, paired_output, render_comparison

with paired_output("left.wav", "right.wav") as outputs:
    with open_audio("a.wav") as left, open_audio("b.wav") as right:
        a, b = targets(left, right)
        copies = render_comparison(a, b, result, basis="aligned", outputs=outputs,
                                   excerpt_frames=(57600, 62400), rate_hz=24000)

matched = copies.summary()
if matched["status"] == "completed":
    for side, copy in matched["renders"].items():
        print(copy["output"]["path"], matched["passage"][side]["actual_frames"],
              map_position(copy, 1200)["source_frame"])
else:
    print(matched["reason"])
```

With the lead-in's +120 frames, B contributes [105720, 110520). Each
copy has 2400 frames. Output frame 1200 maps to A frame 60000 and B
frame 108120. B's impulse stays at output frame 1212. Use `map_interval`
on either render for covering source bounds and filter edge warnings.

Give `excerpt_frames` in absolute A frames. Choose `original` (default),
`common_rate` or `aligned` timing. The toolkit intersects the request
with paired coverage and rounds inward to shared native boundaries.
`passage` records each requested span, actual crop and lost margins.
At 44.1 and 48 kHz shared boundaries recur every 147 and 160 frames
respectively. Without a contained interval neither copy is published.

Rendering reads the two original solos at normal speed. The default
rate is the lowest of 24 kHz and the two source rates. Set `cue_hz` to
reject a cue outside the shared passband. Both PCM16 WAVs use the same
positive linear `gain` (default 1) and joint protective attenuation.
Check the gain operations and `encoded_headroom_fs` for the applied
levels. A numerical gain fit stays separate. Preparation starts no
listening run, reserves no budget and gives no presentation or judgment.

## Stream local investigation outputs

Compute investigation results on an **open selection**. After a successful
close, `result.summary()` returns a fresh snapshot without reopening the
recording. The shared summary keeps `input`, source and selected durations
in seconds, the method revision and software versions, settings, units,
actual support, findings and limitations. Use absolute frames and source
indices to locate evidence. A missing measurement has JSON `null` and a
matching `_reason`. For example, zero linear amplitude has no finite dBFS
level (`zero_amplitude`).

For a summary alone, omit the output context. For full detail, enter
`local_output(path)` **before** `open_audio`. Stream records during the
scan. The compact result retains no record series for later export.
The [statistics writer](#save-local-detail) still supports
`result.write_details(path)` after close.

This low-level example saves a channel map with a custom summary. It uses
the same context order for a second export that ends without a result.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from audio_investigation import RawPCM, local_output, open_audio

with TemporaryDirectory() as directory:
    root = Path(directory)
    capture = root / "capture.pcm"
    capture.write_bytes(bytes(960 * 3 * 2))
    raw = RawPCM(48000, 3, "s16le", "interleaved")
    path = root / "channels.json"
    with local_output(path) as out:
        with open_audio(capture, raw=raw) as source:
            view = source.select(240, 720, channels=[2, 0])
            for column, index in enumerate(view.channels):
                out.record({"column": column, "source_index": index})
            result = out.finish({"input": view.summary()})
        assert not path.exists()

    saved = json.loads(path.read_text())
    assert saved["summary"] == result.summary()
    assert [row["source_index"] for row in saved["records"]] == [2, 0]

    with local_output(root / "unused.json") as out:
        with open_audio(capture, raw=raw) as source:
            out.record({"frames": source.metadata.frame_count})
            # Leaving without finish() discards the stage.
    assert set(root.iterdir()) == {capture, path}
```

Use one output per file. For an image, [pass the open output to
`plot`](#plot-waveforms-and-spectrograms). The result names a JSON file
in `details` or a completed PNG in `output`.

**Wait for both contexts to exit successfully** before reporting a result.
Let failures propagate out of the contexts. The source gets a final
identity check before the writer flushes, closes and publishes by hard
link. An exception cancels publication. A path claimed during processing
stays untouched. If only temporary link removal fails after publication,
the warning identifies the leftover link and the completed file is valid.
You own the published file. Choose a new path outside the checkout and
allow disk space for all records, even those omitted from the summary.
Short crops still incur [full validation and decoder storage](#open-compressed-recordings).

## Locate event candidates

Use `events` or `detect_events` on the original selection. The scanner
works at source rate on each requested channel independently. The same
raw description and crop options as `inspect` apply. A summary alone
creates no files or listening state.

Try this small three-channel fixture in a fresh temporary directory.
Channel 1 and frame 76800 are outside the requested scope.

```python
import numpy as np

words = np.full((80000, 3), 4096, dtype="<i2")
words[60000, 2] = 12288
words[61920, 2] = -20480
words[60000, 1] = words[76800, 2] = 32767
words.tofile("events.pcm")
```

```bash
audio-investigation events events.pcm \
  --raw-rate-hz 48000 --raw-channels 3 --raw-format s16le --raw-layout interleaved \
  --start-frame 48000 --stop-frame 76800 --channels 2,0 --limit 1 --details scan.json
```

The larger jump at 61920 wins the one-place shortlist. Retrieve the
earlier event from the local detail and check it against the Python scan.

```python
import json
from pathlib import Path
from audio_investigation import RawPCM, detect_events, open_audio

raw = RawPCM(48000, 3, "s16le", "interleaved")
with open_audio("events.pcm", raw=raw) as source:
    result = detect_events(source.select(48000, 76800, [2, 0]), limit=1)

summary = result.summary()
found = summary["findings"]
print(found["total"], found["omitted"], found["candidates"][0]["anchor_frame"])  # 2 1 61920
detail = json.loads(Path("scan.json").read_text())
assert detail["summary"] == {**summary, "details": "scan.json"}
early, = [h for h in detail["records"] if h["anchor_frame"] == 60000]
assert early["scan_id"] == found["scan_id"]
print(early["key"], early["evidence"]["jump_fs"])  # 2/impulse/60000/60001 0.25
```

Keep the parent `input`, `method`, `settings` and `findings.scan_id` with
the record. The scan ID binds the bytes, interpretation, selection,
method revision and detector settings independently of output path and
limit. Each key is local to that scan. Use `source_index`, `channel_role`,
absolute `[start_frame, stop_frame)` and `anchor_frame` to locate it. Check
`support_frames`, `edge_flags` and `evidence` for the wider measurement
interval, missing context, signed values, references, thresholds and timing
precision. On MP3 the clock and all comparisons refer to decoded samples.

### Prepare a candidate solo

Continue the example with the omitted `early` record. For a shortlisted
event use the chosen record from `found["candidates"]` with its own parent
summary. Keep the compact binding private. It can travel through JSON
without the rest of the candidate list.

```python
from audio_investigation import candidate_binding, candidate_selection, map_interval, render

binding = candidate_binding(detail["summary"], early)
with open_audio("events.pcm", raw=raw) as source:
    solo, event = candidate_selection(source, binding, before_frames=14400, after_frames=11999)
    copy = render(solo, "early.wav", speed=0.25, rate_hz=24000, leading_frames=2400)

print(solo.channels, solo.start_frame, solo.stop_frame)  # (2,) 48000 72000
print(event["event_frames"])   # [60000, 60001)
print(event["before_frames"])  # requested 14400, actual 12000, missing 2400
print(map_interval(copy, 26400, 26402))  # source frames [60000, 60001)
print(map_interval(copy, 0, 2400))       # None
```

`candidate_selection` checks the open recording, reconstructed scan,
method revision, settings, scan IDs and event key before returning a
selection for [rendering](#render-a-listening-copy). Reopen the same path
with the same interpretation. Use absolute paths across working directories.
Changed bytes, a different raw clock, an unselected channel or an event
outside the scan fail with `invalid_selection`. This check binds reported
coordinates to the scan without rerunning the detector.

Both margins default to zero and take nonnegative integer **source**
frames. Only context can shrink at a scan boundary. Check `before_frames`
and `after_frames` for missing context. Keep the returned `event` with the
render result for review. Padding counts **output** frames and supplies
no source evidence. Preparation alone gives no listening judgment.

### Choose sensitivity and check support

**Event revision 2** corrects the ringing frequency test. Even unchanged
hits have new scan IDs. Preserve earlier records with their original
revision. For a new follow-up, rescan the same selection and use the new
candidate and parent together. The [validation baseline](../docs/research/artifact-trial-plan.md#comparisons)
remains revision 1 at `543520b`. Later code also reported revision 1, so
use the pinned commit to reproduce that scanner.

The provisional thresholds, ranking and repeat lengths are unchanged.
Python keywords replace hyphens with underscores. Use positive finite
dB margins and positive integer lengths and limits. Durations round to
frames, ties up, minimum one. Cells start at the selection origin and
span about 1 ms. Read
`support` for the searched channels, eligible anchor ranges, complete
windows, unused tail and any insufficient support. A crop changes the
available context. An empty search can still miss weak or masked events.

| Evidence | Screening rule and limits |
| --- | --- |
| Impulse or step | `--transient-db 18` above the larger median absolute first difference from available 20 ms flanks, with a one-cell guard around the anchor cell. The floor is one signed PCM code or 1e−12 FS for floats. A prompt return within one cell belongs to the excursion. A step marks only its first changed frame. |
| Exact zeros | `--min-gap-frames` defaults to one cell. A `gap` requires activity in both nearest cells and the median of up to 20 cells on each side. Other observed runs are `zero_run`. A cropped run can continue beyond the selection. |
| Nonzero attenuation | With `--drop-db 20`, the level must cross 20 dB below the preceding 20-cell median RMS and stay at least 20 dB below the quieter flank for 2–20 complete cells. A longer plateau needs a new crossing for another onset. Interior RMS gives the contrast. Adjacent samples refine the estimated edges at cell resolution. |
| Burst or ringing | Two cells must rise by the transient margin above the preceding floored median RMS. Bursts span 2–20 cells and clear both flanks. Ringing requires a prominent dominant line in eleven roughly 5 ms Hann windows, with at least seven falling hops and 6 dB decay over ten hops. The reported tail ends at the last measured window. A burst with the same onset is retained as corroboration. |
| Adjacent repeats | `--repeat-frames 64 128 256` checks every offset for those distinct lengths. Compare native signed words or stored float bits where available. Inspect both intervals. The scanner groups successive matches, suppresses constant blocks and qualifies low diversity, sustained patterns and consecutive samples at full scale. Near matches and other lengths remain untested. |
| Counter departure | Only declare `--counter-channel I` for a selected signed PCM channel expected to increment by one without wrap or reset. Audio heuristics skip that index. A forward skip gives conditional missing **values** between observed words. A duplicate or reversal contradicts the assumption. No frame is inserted or moved. |

The highest and lowest dominant bins across **all eleven** ringing
windows may differ by up to one first-null half-width, inclusive. For
221-frame Hann windows at 44.1 kHz this is two bins, or 88200/221 Hz.
Both 10–12 and 14–16 qualify. A sweep from 10 through 13 back to 11
exceeds the limit even though its endpoints are close. Use the bin
positions for this check because subtracting rounded Hz values can
change the decision at equality.

### Read the shortlist

`--limit` defaults to ten across all channels. Check `findings.by_category`,
`by_channel`, `total` and `omitted`. The complete scan prioritizes counter
departures, active-flanked gaps, isolated repeats, abrupt changes, attenuation,
ringing and bursts. Limited context lowers priority. Ambiguous repeats
and zeros without sustained flanks come last. Within class, stronger
events precede weaker ones. Ties favor earlier starts, then lower source
indices and stable keys. The exact sort fields are in `settings.priority`.

Long intentional silences can fill a shortlist. Check the full records or
rescan the relevant interval. An attack or resonance can be intentional.
Equal blocks and zero runs establish neither a device fault nor lost audio.
Priority alone cannot establish audibility or probability.

For full Python detail, pass `details=out` using the
[outer output context](#stream-local-investigation-outputs). All candidates
stream to `records` in detection order, including the shortlist. Allow
space for dense signals. The scanner retains bounded context, lag history
and the shortlist. Loading the entire JSON as above suits small files only.

## Measure spectra over time

Use `spectrum` on the original recording. It accepts the same raw description,
frame bounds and ordered channels as `inspect`. Each channel has its own
entry in `findings`. The default returns a summary and writes no files.

For these examples use a one-second stereo `capture.wav` at 48 kHz with
steady 0.5 FS peak sines at 13 kHz on channel 0 and 17 kHz on channel 1.
First locate changes with short windows, then examine a steady line with
longer windows.

```bash
audio-investigation spectrum capture.wav --channels 1 --band-hz 16000 18000 \
  --window-frames 480 --hop-frames 240
audio-investigation spectrum capture.wav --channels 1 --band-hz 16000 18000 \
  --window-frames 4800 --fft-frames 19200 --test-alias-hz 31000
```

| Setting | Short windows | Longer windows with padding |
| --- | ---: | ---: |
| Complete slices | 199 | 19 |
| Time observed per slice | 10 ms | 100 ms |
| Time between centers | 5 ms | 50 ms |
| FFT bin spacing | 100 Hz | 2.5 Hz |
| Equivalent noise bandwidth | 150 Hz | 15 Hz |
| Width between first nulls | 400 Hz | 40 Hz |

The periodic Hann defaults to 100 ms rounded to the nearest frame, ties
up, capped to the selection with a four-frame minimum. The default hop
is half the window rounded down. Choose a hop from one frame through the
window length. A shorter final hop places the last complete slice against
the crop end and gives those samples more weight. Check `support` for the
actual grid. Insufficient frames for a requested window or a band with
no bin centers yields zero slices and a reason. Neither indicates silence.

Hann attenuates edges and drops the first sample of each slice. Check
endpoints directly. Try `--window boxcar` for whole cycles of a known
tone, allowing for greater leakage off the grid. Neither window removes
DC. The FFT defaults to the window length. Padding a 4800-frame window to
19200 points reduces spacing from 10 to 2.5 Hz while preserving the 40 Hz
main lobe. To distinguish components 5 Hz apart, seek a longer stationary
interval.

Spectrum revision 3 and the spectrograms in `plot` revision 3 and
`plot_comparison` revision 2 include both band edges. They compare
exact bin centers (`bin × rate / FFT length`) with the decimal Hz
settings before rounding for display. For example, with 1323 frames
at 44100 Hz and no padding, a band of 33.333333333333336–100 Hz
includes bins 2 and 3. Bin 1 at 100/3 Hz falls just below the band.
The first-null half-width is two native spacings for Hann and one for
boxcar, independent of padding.

### Read levels and test a fold

For the longer window, expect a 17000 Hz line at about 0.5 FS peak
(−6.02 dBFS) and 0.00833 FS²/Hz at its center. `peak_fs` estimates the
peak of a coherent sinusoid and aggregates by root mean square across
slices. `density_fs2_hz` averages one-sided power density in linear units.
DC and even-length Nyquist appear once. Other positive frequencies include
their negative partners. Level conversions use 20 log10 relative to 1 FS
for peaks and 10 log10 relative to 1 FS²/Hz for densities. Zero power has
no finite dB value. Summing densities times bin spacing over the full band
gives window-weighted mean square, here 0.125 FS².

The following check tests both channels before closing the source. For
full detail choose a **new path** outside the checkout. Budget space for
two arrays per channel per slice plus aggregate records. A narrow band
can greatly reduce export size. Omit `details` and its outer context for
a summary alone.

```python
from audio_investigation import local_output, open_audio, spectrum

with local_output("fold.json") as out:
    with open_audio("capture.wav") as source:
        result = spectrum(source.select(channels=[1, 0]), window_frames=4800,
                          band_hz=(12000, 18000), test_alias_hz=31000, details=out)

summary = result.summary()
print(summary["support"]["slice_count"])  # 19
for track in summary["findings"]:
    print(track["source_index"], track["strongest_bin"]["frequency_hz"],
          track["alias"]["status"])
```

At this clock a hypothetical 31 kHz input folds to 17 kHz. The first
channel in the selection gives `matched` within 20 Hz and the 13 kHz
control gives `no_match`. A genuine 17 kHz tone fits the same observation.
Keep `outside_band`, insufficient support and ambiguous matches separate
from a measured disagreement. Supply `--fundamental-hz` to compare lines
to integer multiples using the same half-main-lobe tolerance. Both tests
include lines exactly at the first null and compare exact bin distances
before rounding reported Hz values.

The summary shows up to ten prominent lines per channel, ordered by
density. Check `omitted_lines`. The fold check considers all of them.
The search requires 15 dB contrast over nearby density outside the lobe
and uses neighboring bins even beyond the requested band. A persistent
unmatched line warrants a check for interference. It may be intentional.
Frequency drift or leakage can reduce exact-bin persistence. The background
is the median of time-averaged densities outside DC and prominent lobes.
It requires at least eight in-band native centers whose nearest FFT bins
survive the exclusions. Halfway ties go to the higher bin, except at
Nyquist on an odd FFT where only the lower bin exists. Padding adds no
native centers. Programme content contributes to this estimate, so it
cannot establish device noise.

With `--details NEW.json` or the [Python output context](#stream-local-investigation-outputs),
the file contains the same `summary` and a `records` array. For measured
selections the first record gives the shared frequency axis. Slice records
give the absolute half-open frame interval, center, source index and values
on that axis. Aggregate records include per-bin prominence counts, all
line bins and half-open background exclusion ranges. Bin numbers are
absolute FFT indices. Subtract `first_bin` for offsets in the exported arrays.

## Plot waveforms and spectrograms

Choose a **new path** per PNG outside the checkout. `plot` accepts the
same raw PCM, frame and ordered channel options as `inspect`. Only a
spectrogram accepts the [spectral grid options](#measure-spectra-over-time).
For a three-channel 48 kHz recording of at least 76,800 frames, start
with the full waveform, then compare channels 2 and 0 over 1.000–1.600 s.

```bash
audio-investigation plot capture.wav --kind waveform --output overview.png
audio-investigation plot capture.wav --kind waveform --output crop.png \
  --start-frame 48000 --stop-frame 76800 --channels 2,0
audio-investigation plot capture.wav --kind spectrogram --output band.png \
  --start-frame 48000 --stop-frame 76800 --channels 2,0 \
  --window-frames 480 --hop-frames 240 --band-hz 16000 18000
```

The band view has 119 complete 10 ms Hann windows and 21 bin centers
spaced 100 Hz apart. Frame 60000 corresponds to 1.250 s on every
time axis. Inspect a marker there with a sample-level crop in Python.

```python
from audio_investigation import local_output, open_audio, plot

with local_output("samples.png") as out:
    with open_audio("capture.wav") as source:
        result = plot(source.select(59996, 60005, [2, 0]), kind="waveform", output=out)

summary = result.summary()
print(summary["output"], summary["settings"]["reduction"])
print(summary["findings"][0])  # source channel 2
```

For the band view in Python use `kind="spectrogram"`, `window_frames=480`,
`hop_frames=240` and `band_hz=(16000, 18000)` on the same 28,800-frame
selection as the CLI. Wait for [both contexts to close](#stream-local-investigation-outputs).
Read `support.status` before using `output`. Insufficient frames or a band
without bin centers gives a reason and no image or output field.

Each aligned panel uses 1000 × 240 pixels. Select up to 64 channels per
image. The summary retains the source digest, clock, decoder limitations,
selection and display settings. Processing holds only bounded reads,
spectral workspace and display data. No viewer opens.

- **Waveform.** Up to 1000 frames show individual samples at absolute frame
  ticks. Longer selections show signed extrema in linear FS with common
  limits including overs. Column `i` runs from
  `start_frame + floor(i * frame_count / columns)` to the same expression
  for `i + 1`, exclusive. `min_column` and `max_column` locate the first
  groups holding those extrema. Zoom in before reporting an onset.
- **Spectrogram.** Group slice centers by horizontal pixel over the crop
  and bin centers by vertical pixel over the band. Include the left edge
  and the final upper edge. Number occupied columns from the left and
  rows from the bottom, starting at zero. Each occupied group keeps its
  full pixel. Boundaries split empty space halfway between the closest
  centers where possible. Outer cells extend to the selection and
  band edges. Each slice still covers a full window, including after a
  shorter final hop. Hann attenuates the edges and ignores the first sample.
- **Color and support.** Each cell keeps the maximum linear density of all
  contributing bins and slices. `slices_per_column` and `bins_per_row`
  give minimum and maximum group sizes. Each channel's `peak` identifies
  a contributing slice, absolute frames, bin and cell for its maximum.
  The shared scale uses 10 log10 relative to 1 FS²/Hz, from −120 dB to
  0 dB or higher for larger densities. Zero power uses the display floor
  and retains a null dB value with reason `zero_power`. Peak reduction
  biases an overview upward. Use `spectrum` for background estimates.

## Render a listening copy

`render` accepts the same input, raw PCM and selection options as `inspect`.
Choose a **new path** in an existing directory. The toolkit writes a PCM16
WAV and returns one JSON object. It never plays the file or claims it was
heard. Keep the original for measurement and comparison. The CLI publishes
the copy only after serializing the summary and completing its final
source identity check.

In Python, `render()` returns one summary and `render_group()` returns a
list in request order. Both prepare and verify all WAVs, then recheck
each distinct open source before publishing the first file. A changed
source raises `io_error` from the call and leaves every destination
unpublished. On success the WAVs are ready when the call returns, while
the inputs are still open. A later error on leaving `open_audio()`
cannot undo that publication. Use [`render_output()`](#wait-for-source-closure)
to wait for those final checks.

Use distinct destinations. Existing files and links, including aliases
of a source, are refused. Group members appear one at a time. If a link
fails, the renderer removes only earlier links that still identify its
own copies. If a temporary link cannot be removed after publication,
Python logs its path. The CLI prints the warning on stderr and still
returns the normal summary with exit code 0.

```bash
audio-investigation render capture.wav --output baseline.wav
audio-investigation render capture.pcm --output side.wav \
  --raw-rate-hz 48000 --raw-channels 3 --raw-format s16le --raw-layout interleaved \
  --start-frame 48000 --stop-frame 72000 --channels 2,0 --mix side \
  --speed 0.25 --rate-hz 24000 --leading-frames 2400
```

The first command covers the full file at its stored rate and normal
speed, averaging the selected channels. The second slows half a second
of three-channel raw audio to two seconds and adds 0.1 s of leading silence.
Here is the same selection in Python with a separate output path.

```python
from audio_investigation import RawPCM, map_interval, map_position, open_audio, render

raw = RawPCM(48000, 3, "s16le", "interleaved")
with open_audio("capture.pcm", raw=raw) as source:
    window = source.select(48000, 72000, channels=[2, 0])
    result = render(window, "python-side.wav", mix="side", speed=0.25,
                    rate_hz=24000, leading_frames=2400)

print(result["output"])
print(map_position(result, 26400))         # source frame 60000 at 1.25 s
print(map_interval(result, 0, 2400))       # None, entirely padding
print(map_interval(result, 2400, 26400))   # source frames [48000, 60000)
```

The result keeps the unchanged selection summary in `input`, derivative
steps in `operations`, WAV dimensions, path, byte size and SHA-256 in
`output`, and the exact frame ratio, content bounds and filter support
in `mapping`. The renderer binds these four records in `render_sha256`,
excluding the source and output paths. Keep the checksum with the render
when moving files or adding listening request metadata. It detects mixed
records, including a different WAV with identical dimensions and peak.
The mapping functions also accept a result loaded from JSON.
They take zero-based output frame indices and return absolute source
coordinates with exact Python fractions for positions and seconds. Intervals
exclude padding, round out to covering frames and stop at the selection end.
Check `filter_edge` for possible effects of zero extension. A nominal time
cannot identify which sample produced a sound. MP3 times refer to decoded
frames and retain the timing caveats in `input`.

### Choose the channel view and bandwidth

- For a solo, select one channel. Use `--mix keep` to preserve columns in
  selection order. The default `mono` uses equal weights. For two channels
  A and B in the specified order, `mid` is (A+B)/2 and `side` is (A−B)/2.
  Supply custom weights with `--weights 0.5 -0.25` or `mix=[0.5, -0.25]`.
  A mix can cancel a cue. Check individual channels separately.
- `--speed` gives source seconds per rendered second. Changing `--rate-hz`
  alone preserves in-band pitch. The reduced output/input frame ratio
  must have both factors at most 4096. Conversion uses a centered Kaiser
  low-pass FIR with a passband through 90% of the smaller of half the
  source rate and half the output rate divided by speed. For a required
  source frequency use `--cue-hz` to reject a copy that loses it.
- To hear a high band lower, isolate it with `--band-hz LOW HIGH` and
  apply a signed `--shift-hz` before resampling. Leave room on each side
  for transitions of 0.5% of the source rate, both in the positive input
  spectrum and inside the conversion passband after shifting. A source
  frequency `f` becomes `speed * (f + shift_hz)`. For example, on a
  48 kHz source this brings 17 kHz down to 2 kHz.

```bash
audio-investigation render capture.wav --output translated.wav --channels 0 \
  --band-hz 16500 17500 --shift-hz -15000 --rate-hz 16000 --cue-hz 17000
```

Python uses the corresponding keyword names with underscores, including
`band_hz=(16500, 17500)`. Both `leading_frames` and `trailing_frames`
count zeros at the output rate after filter delay compensation. Use
selections that fit in memory. The signal checks allow one output frame
for marker placement, 1% passband level error and at most −60 dB unwanted
tone amplitude relative to a half-scale control away from the edges.

### Preserve relative levels

The positive linear `--gain` defaults to unity. The renderer reduces it
when necessary to keep encoded peaks at or below 0.99 FS. For comparisons
or split excerpts, use one Python `render_group` call with open selections.
It measures the largest processed peak one copy at a time and uses the
same gain for every member. The gain operation records both levels and
the protective factor. Reuse the verified files for retries.

```python
from audio_investigation import open_audio, render_group

with open_audio("capture.wav") as source:
    copies = render_group([
        (source.select(channels=[0]), "first.wav"),
        (source.select(channels=[1]), "second.wav"),
    ], gain=1.5)
```

### Wait for source closure

Enter `render_output()` **before** opening any inputs. Call `stage()`
once while they are open. Supply the same pairs and options as for
`render_group()`, including a one-element list for a single copy.
The ordered summaries are provisional. Use the WAVs only after the
outer context exits successfully.

```python
from audio_investigation import AudioError, map_position, open_audio, render_output

try:
    with render_output() as output:
        with open_audio("a.wav") as a, open_audio("b.wav") as b:
            copies = output.stage([
                (a.select(), "copy-a.wav"),
                (b.select(), "copy-b.wav"),
            ], gain=1.5)
except AudioError as error:
    print(error.code, error.message)
    raise

for copy in copies:
    print(copy["output"], map_position(copy, 0))
```

Catch errors outside `render_output()`. An exception that propagates
out of its body, including `io_error` from either source's final check,
discards the entire staged group. Suppressing an error inside can let
publication proceed. An unused context publishes nothing. Reusing the
context or calling `stage()` again raises `invalid_render`. Neither
interface locks the originals against changes after a check.

## Keep an investigation record

Use `InvestigationRecord` for one question and the decision it informs.
Version 1 is strict UTF-8 JSON. Supply `record_id`, `question`, `decision`,
optional `requested_depth` (default `mechanism_identification`) and optional
ordered `entries`. Each entry has a unique nonempty string `id` and a
`kind`. References use earlier IDs in file order, including within a
revision. Revision 1 may be empty. Every subsequent revision appends
entries and binds the previous snapshot by SHA-256 of sorted compact
UTF-8 JSON with unescaped Unicode. This distinguishes branches without
establishing authorship or when a prediction was made.

- A `hypothesis` states `explanation` and `conditions`, optionally
  `mechanism` and `alternatives`.
- A `prediction` names its `hypothesis`, `outcome`, `conditions`, evidence
  `against` it and `prior_knowledge` (`before_check`, `after_result` or
  `unknown`). Identify prior `clues` whenever known, required after a result.
- A `report` gives the `observer`, their `account` and `conditions`, plus
  `interval` and `limitations` where known. A historical `listening`
  citation gives the saved `item` and `attempt` IDs, actual `view`,
  `conditions`, selected `account` and optional `limitations` as strings.
  Cite only after matching receipt and answer in private sighted review.
  No record reader checks a checkpoint or establishes hearing.
- A `gap` states what is `missing`, the `reason`, `conditions` and optional
  `provenance`. Use one for missing presentation. Keep keys, continuation
  handles, accounting and concealed material outside all entries.
- An `assessment` gives one `hypothesis`, its `reading`, `uncertainty`
  and a list of `links`. Each gives a `prediction` belonging to that
  hypothesis, an `observation` ID, a `direction` (`supports`, `contradicts`
  or `inconclusive`) and a `reason`. A gap permits only `inconclusive`.

### Bind controlled uses

Before assessment append a complete set of `trial` entries for the same
`trial` ID and `target` observation in one revision. Each has a unique
entry ID and four strings `check`, `condition`, `prediction` (an earlier ID)
and `criterion`. Repeat the full list of those four-field objects as
`expected` on every member, including predictions awaiting assessment.
All `controls` are required. Each gives a local `id`, a list of prerequisite
IDs in `prerequisites`, an `observation` (possibly a gap), `criterion`,
`observer`, `outcome` and `reason`. With an empty list give a `no_controls`
rationale. State `validity` for each use. A `failed` control anywhere
makes it `invalid`, otherwise any `unresolved` control (including a gap)
makes it `unresolved`. All `passed` or no required controls means `valid`.
The reader recomputes this even for unassessed predictions.

For example, one assessment link can be
`{"prediction":"delete-p","observation":"marker","trial":"use-delete-p","direction":"inconclusive","reason":"Lead shifted too"}`.
Name the trial **entry**. Omit it only for an independent observation
without an applicable trial. An invalid or unresolved use supplies no
direction. A new label or another citation adds no independent support.
To revisit a blocked use, cite its entry in `supersedes`, state a
`change_reason` and declare the new trial with new control evidence or
changed conditions. A change of conditions leaves the original failure
in force. To return to those conditions, supersede the current trial
entry and supply new control evidence. Cite the current entry for new
directional claims. Earlier claims retain their original links.

### Review a decision

A `conclusion` names `assessments` (IDs), `achieved_depth`, `scope`
(including conditions), `decision`, `alternatives`, `open_questions`,
`stop_reason` and where useful `next_check`. Requested and achieved
depths are `localization`, `mechanism_identification` and
`causal_verification`. Achieved depth also allows `unresolved`. Give
`missing` with an empty assessment list. For causal verification add
`cause` with `target` source label, distinguishing `prediction`, supporting
measurement `observation` and `basis` (`direct` or a trial-backed
`intervention`). These are analyst judgments, scoped to the tested inputs.

Correct an entry with a fresh ID, `supersedes` naming its current
predecessor and `change_reason`. A changed question starts a new record.
Read `unassessed` and `pending_review` alongside the last conclusion and
its revision. A later assessment can clear an observation from the first
list while leaving the conclusion pending. Follow the exact historical
links in the full record. Inconclusive evidence leaves the prediction
open even when other observations support a different explanation.

For measured uses give each trial entry a list of role names in `roles`.
Give the target and each measured control an `inputs` list in measurement
order, e.g. `["reference","affected"]` for A/B or `["baseline"]` for a
separate solo. The record derives `assignments` from these observations
and checks each role across the trial. A lead and later marker can use
different crops. Their own selections, channels and time origins remain
attached. An explicit gap can leave an input unobserved.

### Select imported evidence

A `measurement` entry names an `operation`, a supplied `result`, the
`source` label (ordered pair of labels for comparison), `conditions`
and a `select` object. Use a completed Python result or its JSON summary.
Supply the actual recording for every contributing label. For raw data
use `(path, RawPCM(48000, 3, "s16le", "interleaved"))` with the actual
description. Recheck originals on every dependent update, including
earlier assessments and their controls. Paths inside documents are data.
Relocation is fine with identical bytes and interpretation. The result
fingerprint identifies the supplied account. Checking source bindings
does not reproduce its measurements.

| Operation and revision | Fields in `select` |
| --- | --- |
| `analyze` 5 | `source_index` (stored channel) and `metric` of `rms_fs`, `peak_fs`, `dc_fs` or `zero_count` |
| `spectrum` 3 | `source_index` and `metric` of `band_power_fs2` or `strongest_bin` |
| `events` 2 | `scan_id` and candidate `key` from the supplied shortlist |
| `compare` 6 or 7 | `comparison_id`, ordered `pair` such as `[2,0]`, `basis` and `metric` as below |

For comparison select `timing` on the base grid (`original` or
`common_rate`), or `residual_rms_fs` or `residual_peak_fs` on an actual
view (`original`, `common_rate`, `aligned`, `corrected` or `gain_matched`).
Timing retains the supplied lag, estimate or fitted model. The selection
stores the actual maps, support and fit context. An ambiguous requested
alignment can give a residual gap. Asking for an aligned residual after
estimate alone fails. No other view fills it.

For comparison revision 7 with paired spectra, [select an exact bin](#check-a-phase-prediction-across-interfaces)
for `phase` or `coherence`. The same selectors and optional named
`result_details` apply on record extension and verification.

For `event` on `original`, `aligned` or `corrected`, also give `side`
(`a` or `b`), `scan_id` and `key` from one displayed association. Include
`other_scan_id` and `other_key` only for matches. Either starting side
gives the same B minus A displacement in exact seconds as a ratio.
A one-sided status records a displacement gap, retaining possible
partners as alternatives. Changing the preview limit preserves trial
dependencies. So does toggling `resample` on equal-rate inputs. Each
comparison keeps its own ID and settings. Omitted candidates or associations
require a fuller summary or an independently declared gap. Never use rank
as identity.

Findings keep linear zeros, logarithmic limitations, actual spectral
bins, original absolute frames and decoded timeline caveats. Missing
fields, unknown revisions or conflicting bindings fail the update.
Inspection checks selectors against the saved scope and shows historical
judgments with source checks outstanding. Repeated citations must agree
on both linear and logarithmic readings. On reuse, the toolkit checks
comparison support, timing maps and residual coordinates against the
reopened selections, including the reasons for unavailable views.
Summary lists show up to ten recent items with omitted counts. Use
`to_dict()` to trace older evidence and exact revision order.

### Round trip in Python

In a temporary workspace use a readable `affected.wav` with at least
480 frames on channel 0 and fresh destination names. This example
explicitly keeps two snapshots. Omit `save` for in-memory work.

```python
from audio_investigation import InvestigationRecord, analyze, open_audio

case = InvestigationRecord.create({
    "record_id": "edit", "question": "Mute or deletion?",
    "decision": "Restore the original duration?",
})
case.save("question.json")
with open_audio("affected.wav") as audio:
    levels = analyze(audio.select(0, 480, [0]))
entry = {"id": "o1", "kind": "measurement", "operation": "analyze",
         "result": "levels", "source": "affected", "conditions": "Opening frames",
         "select": {"source_index": 0, "metric": "rms_fs"}}
update = {**case.parent(), "entries": [entry]}
observed = case.extend(update, results={"levels": levels}, sources={"affected": "affected.wav"})
observed.save("observed.json")
history = InvestigationRecord.load("observed.json")
assert history.to_dict() == observed.to_dict()
assert history.summary()["unassessed"] == ["o1"]
```

### Exchange the same JSON on the command line

Run from a fresh workspace with the installed environment on PATH. With
the same input as above, this example creates a question, saves an
extension to another file and inspects it offline. In a separate
directory you can inspect `second.json` alone. The final command prints
the full extension without saving another file.

```bash
printf '%s\n' '{"record_id":"edit","question":"Mute or deletion?","decision":"Restore duration?"}' > request.json
audio-investigation investigation create request.json --output first.json > parent.json
audio-investigation analyze affected.wav --start-frame 0 --stop-frame 480 --channels 0 > levels.json
python - <<'PY'
import json
from pathlib import Path
p = json.loads(Path("parent.json").read_text())
update = {"record_id": p["record_id"], "parent_revision": p["revision"],
          "parent_fingerprint": p["fingerprint"], "entries": [
              {"id": "o1", "kind": "measurement", "operation": "analyze",
               "result": "levels", "source": "affected", "conditions": "Opening frames",
               "select": {"source_index": 0, "metric": "rms_fs"}}]}
Path("update.json").write_text(json.dumps(update))
PY
audio-investigation investigation extend first.json update.json \
  --source affected affected.wav --result levels levels.json --output second.json
audio-investigation investigation show second.json
audio-investigation investigation extend first.json update.json \
  --source affected affected.wav --result levels levels.json --full
```

Repeat `--result NAME JSON`, `--source ID PATH` and where applicable
`--raw ID RATE CHANNELS FORMAT LAYOUT`. Use `--full` on any of the three
operations. Check for revision 2 and `o1`. Reopening leaves `affected`
outstanding. Stale parents and invalid inputs give stderr JSON and
exit 1 without publishing. Syntax errors give usage and exit 2.

### Inspect preparation history

A trial or one of its controls can carry a historical `preparation`
object. Keep `manifest_version` (1), `manifest_fingerprint`,
`generator_revision`, `recipe_fingerprint`, any `plan_fingerprint` and
`variant_id`. Each of `control` and `variant` gives the `source` label,
`sha256`, `size_bytes`, `encoding`, `rate_hz`, channel order in `channels`
and `frame_count`. The `edit` gives `operation`, affected `channels`,
control `frames` and optional `parameters`. Each item of `maps` gives
`kind`, `control` and `output` frame spans, including joins or dropped
ranges. For a recorded control include `parent` with its earlier
`source`, `frames` and `channels`. Spans are absolute half-open pairs.

These links survive inspection and export. A saved `validated` flag
cannot validate a manifest now. [Supply the manifest and contributing
files](#prepared-relationships-and-later-use) for a dependent update.
Independent measurements of the file itself remain usable.
A preparation reserves its control and variant
labels even if the corresponding measurements arrive later.
A historical trial `verification` can retain a
`report_fingerprint`, original `trial_id`, `row_id` and `outcome`.
An inconclusive row cannot support or contradict a prediction.

## Plan an offline experiment

Work in a fresh private directory. This Python example needs no recordings.
It describes the check for one unknown pair. Save only when requested.

```python
import json
from pathlib import Path
from audio_investigation import ExperimentPlan

def marker(name, start):
    return dict(
        id=name, condition="repeat", target=name, method="compare",
        metric="event_displacement", unit="frames", basis="original",
        settings={"event_tolerance_ms": 11},
        inputs=[dict(role=r, frames=[start, start+2000], channels=[0])
                for r in ("reference", "affected")],
        control_material="independent unedited reference", varied="copy operation",
        fixed="start, rate and channel", assumptions="no compensating edit or drift",
        rationale="A delay after a common lead distinguishes insertion",
        procedure="Match the signed marker on both native grids",
        support="one unambiguous marker in each interval",
        invalid_if="ambiguous origin or match", stop_when="one valid comparison",
        prerequisites=["Obtain the missing affected copy"], prior_knowledge="before_check")

request = dict(
    schema_version=1, question="How did the block repeat?", decision="Restore time?",
    alternatives=[dict(id="insert", explanation="Extra frames"),
                  dict(id="overwrite", explanation="Replace following frames")],
    conditions=[dict(id="repeat", description="One repeated block of 480 frames")],
    roles=[dict(id=r, origin="common", rate_hz=48000) for r in ("reference", "affected")],
    predictions=[dict(id="p-"+k, hypothesis=k, conditions="common timing",
                      outcome=text, prior_knowledge="before_check")
                 for k, text in [("insert", "later"), ("overwrite", "fixed")]],
    checks=[marker("lead", 11000), marker("late", 71000)],
    controls=[dict(id="common_lead", check="lead", outcome={"exact": 0},
                   rationale="Test the shared origin", controls=[], prior_knowledge="before_check")],
    criteria=[dict(id=k, check="late", prediction="p-"+k, outcome={"exact": offset},
                   controls=["common_lead"], prior_knowledge="before_check")
              for k, offset in [("insert", 480), ("overwrite", 0)]])

plan = ExperimentPlan.create(request)
print(plan.summary())
plan.save("proposed.json")
assert ExperimentPlan.load("proposed.json").resolve(["late"]) == plan.resolve()
with Path("request.json").open("x") as f:
    json.dump(request, f)
```

### Version 1 checks and outcomes

Use strict UTF-8 JSON with unique keys, finite numbers and distinct IDs
within each list. The request above shows the required fields. Keep
conditions, alternative explanations and the predictions they motivate
distinct. Give a reason and the missing material in `prerequisites` for
a blocked check. Use an empty list when ready. Each check describes one
observation, with ordered role, native half-open frame bounds and ordered
zero-based channels for each input. A comparison uses A then B. Give
the required usable support in words as well. Choose the numerical
target with the metric, scopes, basis and method settings. Keep names
and procedure descriptive. For a particular event within a larger scan
give the input a `marker` subinterval inside its native `frames` interval.
No commands run.

| Method | Metric and compatible units | Settings and basis |
| --- | --- | --- |
| `analyze` | `peak_fs`, `rms_fs`, `dc_fs` in `linear FS` or `zero_count` in `frames` | Empty settings, `native` |
| `events` | `anchor` in `frames` | Optional preview `limit`, `native` |
| `spectrum` | `band_power_fs2` in `FS²` or `strongest_bin` in `Hz` | `band_hz` pair, `window`, `window_frames`, `hop_frames`, `fft_frames`, `native` |
| `compare` | `residual_peak_fs` or `residual_rms_fs` in `linear FS`, `lag` in `frames`, `event_displacement` in `frames` or `seconds` | Name the view, e.g. `original`, `aligned` or `corrected`. Include applicable timing settings. Displacement association uses `event_tolerance_ms` (default 1). Preview `limit` never sets acceptance. |
| `compare` | `phase` in `degrees` or `coherence` in `unitless` | [Bin, rate, FFT length](#check-a-phase-prediction-across-interfaces) and applicable timing settings on the unscaled grid. |
| `qualitative` | Omit metric, unit and basis. Describe the expected report as text in `outcome`. | Empty settings. Use `inputs: []` for a check without recordings. |

Displacement seconds use A time. Specify `frame_domain` as `a_native` or
`b_native` for frames with unknown or unequal rates or drift correction.
The search radius only finds possible partners. Numerical outcomes use
the check's unit and exactly one of `{"exact":0}`, inclusive `lower`
and/or `upper` bounds, or `{"target":0,"absolute_tolerance":0.25}`
with inclusive endpoints. Keep observation uncertainty separate.

For comparison settings use the corresponding [Python comparison](#compare-two-recordings-in-python)
values as JSON. Include `resample` when needed. For fixed alignment
supply `lag_frames` or request an estimate. Every timing estimate needs
a positive integer `max_lag_frames`. For a corrected basis specify a
fractional or drift `timing_model`. Drift also requires `max_drift_ppm`
strictly between 0 and 1000000. Give an independent `reference` as two
channel, start, stop triples when available. A `gain_matched` view needs
`match_gain` with both channels and the A fit bounds and can be used
without timing adjustment. Check actual support on the supplied inputs.

Each criterion links one prediction to a check, inheriting its condition.
List its validity controls or give `controls: []` and a `no_controls`
reason. Each control names its own check, limit or text, rationale and
prerequisite control IDs. No cycles or self-controls. A shared control
can serve several criteria. For each prediction, method (check) and
outcome (criterion or control), retain `prior_knowledge` separately.
Use `before_check`, `after_result` (include `clues`) or `unknown`.
Include known `attribution` and clues. Saving establishes no chronology.
The analyst judges whether the alternatives really predict different
results. A plan records no observations.

### Link a prediction or a planned input

To use saved history, replace the relevant standalone predictions with
an `imports` list, for example `[{"hypothesis":"insert","prediction":"p-insert"}]`.
Keep the matching alternative and criterion IDs. Pass
`investigation=InvestigationRecord.load("record.json")` to `create`.
Only linking needs the [record reader](#keep-an-investigation-record).
It copies the selected predictions, including conditions, prior knowledge
and any clues, binding them to the full record ID, revision and snapshot
fingerprint. Later `plan.check_record(record)` checks that exact history.
`summary()` alone labels the association historical. Neither operation
reads the record's evidence or changes either document.

Give each recording a role ID and timing `origin` shared where applicable.
Use the same role across all targets and control chains on that input.
Use a distinct role for a separate baseline. Optional constraints are
`rate_hz`, channel count `channels`, `frame_count`, `sha256` and recipe
`member` (the ID `control` or a variant ID). A member on an individual
input also constrains every use of its role. Different marker intervals
can share roles. Bind actual sources afresh per trial.

`plan.resolve()` returns all declarations. With a list of prediction
check IDs, it includes transitive controls and reports exclusions.
Select all checks for one measurement together, even across different
names, preview limits, reporting units, frame domains or acceptance
rules. Conditions, ordered inputs, native scopes, metrics, basis and
effective settings distinguish measurements. Two role IDs bound to the
same recipe member identify one input. When both rates are known and
equal, `resample` has no effect. An independent timing control on that
pair can use a different marker interval. The plan fingerprint
covers the complete ordered declarations and any recipe. Only the
fingerprint itself and local file locators are excluded.

## Prepare offline stimuli

Use a fresh destination in an existing private directory. A standalone
signed impulse needs only a recipe. The returned dictionary identifies
the control WAV and the manifest.

```python
import json
from pathlib import Path
from audio_investigation import generate_stimuli

impulse = dict(schema_version=1, control=dict(
    kind="synthetic", rate_hz=48000, channels=1, frames=4800,
    events=[dict(id="start", kind="impulse", channel=0, start=0, stop=1, value_fs=-0.25)]),
    variants=[])
with Path("impulse.json").open("x") as f:
    json.dump(impulse, f)
print(generate_stimuli(impulse, "impulse-set"))
```

All events need an ID, kind, channel and half-open `start`, `stop`
on the zero-based control grid. Adjacent events and simultaneous events
on different channels are allowed. Leave gaps for exact silence. A
declared event must render at least one nonzero sample.

| Kind | Additional parameters and conventions |
| --- | --- |
| `impulse`, `marker` | One signed nonzero `value_fs` within ±1 FS for one frame. A marker names a landmark, without assigning a speaker role. |
| `tone` | `hz`, `amplitude_fs`, `phase_turns`. Sine phase starts at the event's first frame. |
| `sweep` | `start_hz`, `stop_hz`, `amplitude_fs`, `phase_turns`, `law` of `linear` or `logarithmic`. Integrate the changing frequency. The distinct final frequency occurs at the exclusive stop. |
| `burst` | Tone parameters plus `ramp_frames`. Zero gives a rectangular gate. Positive R gives a squared-sine ramp from zero at each endpoint to unity R frames in. Leave at least one plateau frame. |
| `noise` | `bound_fs` and nonnegative integer `seed`. Start a fresh NumPy PCG64 per event and draw one binary64 uniform u in [0, 1) per frame. Emit bound × (2u − 1). Equal seeds replay the same stream. |

Use positive integer counts and rates, positive frequencies strictly below
Nyquist and positive amplitudes or bounds at most 1 FS. Sample peaks can
fall below the requested amplitude. These digital levels give no assurance
of acoustic output or playback suitability.

For a recording, replace the control with
`{"kind":"recording","input":view}`, where `view` is the complete
`source.select(...).summary()` or parsed JSON from
`audio-investigation inspect PATH --start-frame 96000 --stop-frame 144000 --channels 2,0`.
Pass `source=path` and, for raw PCM, `raw=RawPCM(...)` separately to
`generate_stimuli`. Supply the raw interpretation to inspection too.
Only that explicit source is reopened. A moved matching input works.
Bytes, decoder, interpretation, roles, crop, ordered channels and
limitations must still match. MP3 time remains relative to the first
decoded frame. Keep the original file for native words or compressed bytes.

### Test the two repeat modes

Continue the [plan example](#plan-an-offline-experiment) in the same
Python session. Prepare two possible affected copies for separate trials.
Use a fresh destination each time.

```python
from audio_investigation import generate_stimuli

block = dict(start=48000, stop=48480)
events = [
    dict(id="lead", kind="marker", channel=0, start=12000, stop=12001, value_fs=-0.25),
    dict(id="block", kind="tone", channel=0, **block, hz=12000,
         phase_turns=0.125, amplitude_fs=0.5),
    dict(id="late", kind="marker", channel=0, start=72000, stop=72001, value_fs=0.5)]
recipe = dict(schema_version=1, control=dict(
    kind="synthetic", rate_hz=48000, channels=1, frames=96000, events=events),
    variants=[dict(id="extra", kind="repeat", mode="insert", **block),
              dict(id="replaced", kind="repeat", mode="overwrite", channels=[0], **block)])
request["roles"][0]["member"] = "control"
for check in request["checks"]:
    check["prerequisites"] = []
planned = ExperimentPlan.create(dict(request, recipe=recipe))
planned.save("repeat.json")
print(generate_stimuli(planned, "copies"))
```

All edits use an ID, kind and control-relative half-open bounds. Each
variant starts from the same verified control. Fixed-length edits need
distinct `channels` (control columns). Use `mute` for positive zero,
`click` with signed additive `delta_fs` for one frame, `clip` with a
symmetric `threshold_fs` in (0, 1], `attenuate` with a linear `gain`
in (0, 1), or `invert`. A click must stay within ±1 FS. Each targeted
column must change numerically. A zero sign change alone is ineffective.

Here both repeats copy [48000, 48480) to [48480, 48960). Insert shifts
the suffix by 480 frames, moving the late marker to 72480. Overwrite
needs the full following block, replaces it on the named columns and
leaves the marker at 72000. The lead stays at 12000. A `delete` of the
same block advances the marker to 71520 and must leave at least one
frame. Delete and insert move complete frames. Omit `channels` for both.

The manifest maps the affected group in `edit.channels`. Other columns
keep their original positions. Read each `maps` span from output back
to control. An empty output interval marks lost material. For recordings,
`parent_map.frames` gives the corresponding absolute intervals in the
same order, and `parent_map.channels` lists the original indices.
For example, with crop start 96000 and order [2, 0], position 7 on
control column 0 is source frame 96007 on channel 2.

### Read the prepared set

`control.wav` and `variant-001.wav`, `variant-002.wav`, … in recipe order
are little-endian IEEE binary64 WAVs. IDs never become paths.
`manifest.json` appears last. Wait for successful return before using the
set. Keep the plan and manifest private, especially during concealed work.

The manifest records the recipe, generator revision, runtime versions,
any plan fingerprint, each WAV's SHA-256, byte size, grid, channel order,
decoded per-channel peak and RMS in linear FS, counts above unity and
verification. Compare the commanded bounds with `changed_samples` per
column for fixed-length edits, frame counts and joins for length changes,
and output positions of named markers. Every member is reopened and
checked against its intended binary64 samples. File hashes include the
container too. To replay, pass the saved `recipe` object to
`generate_stimuli` with a fresh directory and any required explicit
source and raw description. Reuse the saved plan to retain its identity.

```python
from audio_investigation import read_preparation

binding = read_preparation("copies/manifest.json", "extra")
print(binding["control"]["sha256"], binding["variant"]["sha256"], binding["maps"])
```

This reader checks the version, identities, edits, dimensions and maps
using only the supplied document. It returns the selected relationship,
including any recorded parent interpretation, crop and channels.
Each variant must have a different SHA-256 digest from its own control.
Fingerprints use SHA-256 over compact sorted-key UTF-8 JSON with array
order preserved, excluding the document's own fingerprint and source
path. The manifest binds both file identities, recipe and any plan.
Two mutes can yield identical WAVs from different controls. Recheck
actual files explicitly when using a binding. A fingerprint establishes
neither authenticity nor a measured effect on another recording.

### Use the experiment CLI

From the same directory as the Python examples, use the installed
environment. The first command only reports the plan. Explicit export
needs a fresh path. `--full` on plan or show prints the complete exchange
document. Supply `--investigation RECORD.json` for imports or to recheck
a linked plan. The default summary distinguishes a checked link from
historical inspection.

```bash
audio-investigation experiment plan request.json
audio-investigation experiment plan request.json --output cli-plan.json
audio-investigation experiment show cli-plan.json --full
audio-investigation experiment generate --recipe impulse.json --output-dir impulse-cli
audio-investigation experiment generate --plan repeat.json --output-dir copies-cli
audio-investigation inspect copies-cli/control.wav
audio-investigation inspect copies-cli/variant-001.wav
```

Choose exactly one plan or recipe. For a recording add `--source PATH`
and, for raw PCM, all four [raw options](#describe-raw-pcm). A plan
without a recipe can still be inspected. Each successful command emits
one JSON object. On failure check stderr, with exit 1 for an operational
error and 2 for usage. No success summary is printed on failure.

Check this example directly, independently of the manifest.

```python
import numpy as np
import soundfile as sf

for name, count, late in [("control", 96000, 72000), ("variant-001", 96480, 72480),
                          ("variant-002", 96000, 72000)]:
    data, rate = sf.read(f"copies-cli/{name}.wav")
    assert rate == 48000 and len(data) == count and data[12000] == -0.25
    assert (np.flatnonzero(data[70000:]) + 70000).tolist() == [late]
    assert data[late] == 0.5
```

Find the provenance and intervention key in `copies-cli/manifest.json`.

## Verify predictions

Use `verify_predictions(request, *, plan=None, record=None, results=None,
sources=None, result_details=None, manifests=None, previous=None)`. Keep each document separate.
A version 1 request has `schema_version: 1`, a nonempty `trials` list
and an `evidence` list for observed trials. Choose one route.

- With an `ExperimentPlan`, use the declared checks, controls and limits.
  A linked plan alone retains historical predictions. Supplying a record
  checks the exact prefix originally imported, including its fingerprint,
  and identifies subsequent corrections without replacing the prediction.
- With an `InvestigationRecord` alone, include `direct` with `imports`
  (each names `hypothesis` and `prediction`), `conditions`, `roles`, `checks`,
  `criteria` and `controls` in the [same format](#version-1-checks-and-outcomes).
  The prediction comes from the record. A separately supplied limit for an
  observation already recorded is retrospective. Reimporting the same
  measurement under a new ID or with a larger preview retains its new
  selector and the first matching `recorded_revision`. Preserve the actual
  prior knowledge for prediction, method and criterion separately.
  Unknown order stays unknown. No limit is parsed from prose.
- To add a numerical reading of a qualitative plan criterion, supply
  `interpretations`, a list of objects with `of` (original criterion ID),
  a new numerical `check` and a new `criterion` with `attribution`. Retain
  the condition, prediction and controls. The original question remains.

Optional `select` lists prediction check IDs. Omit it for the complete
set. Select equivalent checks together, even across role aliases. Supply
the trial's optional `roles` map from role IDs to source labels to resolve
otherwise ambiguous aliases on excluded checks. Exclusions have no rows.
A wholly unavailable trial uses `{"id":"reserved","gap":"file missing"}`
and retains all expected rows. Otherwise give each trial an `id` and
`observations` mapping every selected check and prerequisite check to
an evidence ID. A single ID can serve competing predictions. Every role
must resolve to the same label and file across that trial. Use separate
roles for independent baselines. A common origin requires comparison
starts at equal elapsed times.

Each evidence item is a [measurement request](#keep-an-investigation-record)
with its own ID, an explicit gap with `id`, `kind: "gap"`, `missing`, `reason`
and `conditions`, or `{"id":"lead","entry":"recorded-lead"}` referring
to a recorded observation. Pass named result objects or full summaries
in `results` and every contributing local file in `sources`. Raw inputs
take `(path, RawPCM(...))`. The first declared channel on each side
selects the quantity, and the complete ordered list must match the
measurement. A wider aggregate cannot be cropped after measurement.
A shorter one leaves the missing extent open. Supply a fuller preview
or declare a gap when a selected event is absent from the examples.

### Read a verification result

`report.to_dict()` retains the subject, expected membership, ordered
rows, evidence and per-trial `values`, `assignments` and `controls`.
Each row has a stable ID. A plan limit has origin `plan`, a separate
interpretation has origin `separate`. Ratios are [numerator, denominator].
Use the [declared metrics and units](#version-1-checks-and-outcomes).
For comparison selectors use `timing` for estimated lag (grid frames at
the target start), `event` for displacement and the metric name for
residual levels. Positive delay means B is late. Sample residuals use
A minus B. A supplied lag cannot measure delay.

Matched event displacement is signed elapsed A time. Multiply by A Hz
for `a_native` frames or by B Hz and the applied B/A rate ratio for
`b_native`. Declare the domain for drift even at equal nominal rates.
The event search radius sets no limit or uncertainty. Exact digital
quantities and bin centers use point support. Estimated lag or displacement
on estimated timing needs justified uncertainty. Give trial `uncertainties`
by check ID with nonnegative `minus`, `plus` and a `reason`. Use the check's
unit except for displacement, where both errors describe the offset in
nominal B seconds. Add positive `rate_ppm` for drift. Timing estimates
need positive bounds on both sides. The interval includes at least half
a search step and the observed worst timing residual where available.
These are resolution and scatter limits, without a confidence level.
The verifier propagates slope uncertainty at the marker before converting.

A valid numerical result is `met` for full inclusion, `contradicted` for
disjoint intervals and `inconclusive` for partial overlap or missing
support. A failed prerequisite makes the trial `invalid` for that row.
An uncertain or missing one leaves it `unresolved` unless another failed.
Both block directional use. A qualitative control takes a trial
`judgments` entry by control ID with `observer`, `reason` and `outcome`
(`passed`, `failed` or `unresolved`) and an attributed record observation.
For a qualitative check with recording inputs, bind each role through
another measurement in the trial or the trial's `roles` map. Supply
the recordings and any required [preparation](#prepared-relationships-and-later-use)
on verification, citation and later use. Use an explicit gap if the
observation is missing. Use `inputs: []` for a file-independent review.
Qualitative targets remain for review. Explain contrary evidence, scope
and confidence separately. No vote or causal conclusion follows.


### Check a saved plan, a direct prediction and a revision

In a fresh private directory, specify a digital mute before measuring.
This example writes small fixtures and exchange documents explicitly.

```python
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from audio_investigation import (ExperimentPlan, InvestigationRecord,
    VerificationReport, analyze, open_audio, verify_predictions)

def save(name, value):
    with Path(name).open("x") as stream:
        json.dump(value, stream, allow_nan=False)

before = "before_check"
hypothesis = dict(kind="hypothesis", id="mute", explanation="Digital mute",
                  conditions="no dither")
prediction = dict(kind="prediction", id="silent", hypothesis="mute",
                  conditions="no dither", outcome="zero throughout",
                  against="nonzero peak", prior_knowledge=before)
record = InvestigationRecord.create(dict(record_id="drop", question="Muted?",
    decision="inspect transition", entries=[hypothesis, prediction]))
record.save("record.json")
check = dict(id="peak", target="first block", method="analyze", metric="peak_fs",
    basis="native", unit="linear FS", settings={}, condition="digital",
    inputs=[dict(role="copy", frames=[0, 480], channels=[0])],
    rationale="One nonzero sample excludes complete silence",
    control_material="native digital words", varied="copy", fixed="clock",
    assumptions="no dither", procedure="Measure peak", support="all 480 frames",
    invalid_if="wrong crop", stop_when="peak known", prerequisites=[],
    prior_knowledge=before)
declarations = dict(imports=[dict(hypothesis="mute", prediction="silent")],
    conditions=[dict(id="digital", description="Lossless copy")],
    roles=[dict(id="copy", origin="start", rate_hz=48000)],
    checks=[check], controls=[], criteria=[dict(id="zero", check="peak",
        prediction="silent", outcome=dict(exact=0), controls=[],
        no_controls="direct sample property", prior_knowledge=before)])
plan = ExperimentPlan.create(dict(schema_version=1, question="Muted?",
    decision="inspect transition", alternatives=[dict(id="mute", explanation="mute")],
    **declarations), investigation=record)
plan.save("plan.json")

def measure(name, samples):
    sf.write(name, samples, 48000, subtype="PCM_16")
    with open_audio(name) as source:
        return analyze(source.select()).summary()

result = measure("first.wav", np.zeros(480))
save("level.json", result)
entry = dict(kind="measurement", id="level", source="B", result="level",
             operation="analyze", conditions="no dither",
             select=dict(metric="peak_fs", source_index=0))
request = dict(schema_version=1, evidence=[entry],
               trials=[dict(id="first", observations=dict(peak="level"))])
save("check.json", request)
inputs = dict(results={"level": result}, sources={"B": "first.wav"})
report = verify_predictions(request, plan=plan, record=record, **inputs)
assert report.to_dict()["rows"][0]["outcome"] == "met"
report.save("report.json")
direct = dict(request, direct=declarations)
save("direct.json", direct)
other = verify_predictions(direct, record=record, **inputs)
assert other.to_dict()["rows"][0]["origin"] == "separate"
assert ExperimentPlan.load("plan.json") == plan
assert InvestigationRecord.load("record.json").to_dict() == record.to_dict()
```

Cite the full report in a separate analyst update. Bind each report
evidence ID in the trial's target group and all its prerequisite chains
to the corresponding observation or gap entry ID. Omit `trial` on this
link. The update writes the whole group of trial entries and just the
requested assessment. For subsequent links use the saved trial entry ID.

```python
data = report.to_dict()
row = data["rows"][0]
citation = dict(report="checked", report_fingerprint=data["report_fingerprint"],
                row_id=row["id"], bindings={"level": "level"})
note = dict(kind="assessment", id="reading", hypothesis="mute",
    reading="Consistent with a mute", uncertainty="Original may be silent",
    links=[dict(prediction="silent", observation="level", direction="supports",
                reason="Exact zero", verification=citation)])
update = dict(record.parent(), entries=[entry, note])
save("update.json", update)
assessed = record.extend(update, results=dict(level=result, checked=report),
                         sources=inputs["sources"])
assert assessed.summary()["assessments"][0]["id"] == "reading"
assert row["observation"] == data["trials"][0]["observations"]["peak"]
```

Preserve the previous version and fix a revised method before opening
reserved material. Here the new check counts digital zeros directly.

```python
revised = dict(declarations, checks=[dict(check, id="count", metric="zero_count",
    unit="frames", procedure="Count zero samples")],
    criteria=[dict(declarations["criteria"][0], check="count", outcome=dict(exact=480))])
followup = dict(schema_version=1, direct=revised,
    evidence=[dict(entry, select=dict(metric="zero_count", source_index=0))],
    revision=dict(reason="Quantify incomplete silence", changes="Count instead of peak",
                  correspondence={"count": "peak"}, development=[]),
    trials=[dict(id="reserved", observations=dict(count="level"),
        material=dict(parents=[], sessions=["second"], reservation="second fixture withheld",
                      fixed="before second measurement", independent="separate sample array",
                      reason="same format and length"))])
save("followup.json", followup)
second = measure("second.wav", np.full(480, 0.125))
save("second.json", second)
new = verify_predictions(followup, record=record, previous=report,
    results={"level": second}, sources={"B": "second.wav"})
assert new.to_dict()["history"][0]["rows"][0]["outcome"] == "met"
assert new.to_dict()["rows"][0]["outcome"] == "contradicted"
new.save("revision.json")
assert VerificationReport.load("revision.json") == new
```

`correspondence` maps each new prediction check to the earlier check.
`development` lists additional source SHA-256 digests used to choose the
revision. Prior trial material carries forward automatically. Identify
known parent digests and sessions in each trial's `material`. Declare
`parents: []` only for known originals. For `declared_fresh` give all
four explanations shown above. A shared file, parent, session, control
or recipe identifies reuse. Missing provenance leaves independence
unknown. Freshness describes declared exposure, without certifying it.

### Prepared relationships and later use

In a trial's `preparations` map name each affected check, including
controls. Use a binding like
`{"manifest":"batch","variant_id":"long","control":"clean","variant":"B"}`.
For a recording recipe also supply `parent` naming its original source.
Supply `manifests={"batch": "copies/manifest.json"}` and all corresponding
files in `sources`. Use the same binding as `preparation` on a manually
declared record trial or control. Each citation or later use through
an assessment or conclusion needs the named manifest and files again.
For legacy links lacking a name use the manifest fingerprint as the key.
Historical inspection needs only the document. Ordinary observations
of the file alone remain available independently.

A citation retains every original selector and report row ID, including
unassessed competing predictions. A larger event preview can change
a comparison ID. The record checks both selectors against their own
results and recovers the trial by measurement identity. Keep the same
required controls, preparation and role order on a direct retry. To
revise a cited limit, supply the previous report and use `correspondence`
to trace the new check back to the cited one. State the reason and
changes. The earlier outcome stays in history and the same recording
counts as reuse. A fingerprint alone cannot import evidence or establish
validity.

### Verify from the command line

Run after the examples, using the installed CLI from the same private
directory. Each output name must be new.

```bash
audio-investigation verify check check.json --plan plan.json --record record.json \
  --result level level.json --source B first.wav --output planned.json
audio-investigation verify check direct.json --record record.json \
  --result level level.json --source B first.wav --full
audio-investigation investigation extend record.json update.json \
  --result level level.json --result checked planned.json --source B first.wav
audio-investigation verify check followup.json --record record.json --previous planned.json \
  --result level second.json --source B second.wav --output revised.json
audio-investigation verify show revised.json --full
```

Repeat `--manifest NAME FILE`, `--result NAME JSON`, `--result-detail NAME PATH`, `--source ID PATH`
or `--raw ID RATE CHANNELS FORMAT LAYOUT` as needed on check and extend.
Use distinct names per option. Omit `--full` for a compact summary.
`show` reads only the report. Contradictions and inconclusive checks
complete with exit 0. An operational failure exits 1 with an error on
stderr. Usage errors exit 2. Neither publishes a report or success JSON.
For `invalid_verification` check versions, declarations, membership and
history. For `invalid_selection` check original files, role order, basis,
settings, event keys and all manifest members before repeating the check.


## Trace a marker across interfaces

In an empty private directory with the environment active, run this
Python example. It invokes the installed CLI for the handoffs. It
creates a disposable input, two working copies with an untouched control,
and JSON snapshots. Fix both predictions before generating the edits.
At 48 kHz a 10 ms deletion should advance a later landmark by 480 frames.
A mute should leave timing intact. Require an independent stationary lead.

```python
import json
from pathlib import Path
import subprocess
import numpy as np
import soundfile as sf
from audio_investigation import (ExperimentPlan, InvestigationRecord,
    VerificationReport, analyze, compare, open_audio, verify_predictions)

def save(name, value):
    with Path(name).open("x") as stream:
        json.dump(value, stream, allow_nan=False)
    return name

def cli(*args):
    return json.loads(subprocess.check_output(["audio-investigation", *args]))

before = "before_check"
question = dict(question="Muted or removed?", decision="Restore time?")
alternatives, entries, imports, criteria = [], [], [], []
for name, shift in [("mute", 0), ("delete", -480)]:
    h = dict(id=name, explanation=name + " 480 frames")
    alternatives.append(h)
    entries += [dict(kind="hypothesis", **h, conditions="single edit"),
        dict(kind="prediction", id=name+"-p", hypothesis=name, conditions="common origin",
             outcome=f"{shift} frames", against="different shift with fixed lead",
             prior_knowledge=before)]
    imports.append(dict(hypothesis=name, prediction=name+"-p"))
    criteria.append(dict(id=name, check="late", prediction=name+"-p",
        outcome=dict(exact=shift), controls=["origin"], prior_knowledge=before))
first = InvestigationRecord.create(dict(record_id="edit", entries=entries, **question))
first.save("first.json")
roles = [dict(id=r, origin="common", rate_hz=48000) for r in ("reference", "affected")]
def marker(key, start):
    return dict(id=key, target=key, method="compare", metric="event_displacement",
        unit="frames", basis="original", condition="copy", settings=dict(event_tolerance_ms=11),
        inputs=[dict(role=r["id"], frames=[start, start+2000], channels=[0]) for r in roles],
        rationale="Distinguish time loss", procedure="Associate unique impulses",
        control_material="clean copy", fixed="clock", varied="edit", assumptions="single edit",
        support="both anchors", invalid_if="lead moved", stop_when="both checked",
        prerequisites=[], prior_knowledge=before)

checks = [marker("lead", 11000), marker("late", 71000)]
direct = dict(imports=imports, conditions=[dict(id="copy", description="Digital copy")],
    roles=roles, checks=checks, criteria=criteria, controls=[dict(id="origin",
        check="lead", outcome=dict(exact=0), controls=[], rationale="Verify shared start",
        prior_knowledge=before)])
x = np.full(96000, .125)
x[[12000, 72000]] = .75
sf.write("input.wav", x, 48000, subtype="DOUBLE")
recipe = dict(schema_version=1, control=dict(kind="recording", input=cli("inspect", "input.wav")),
    variants=[dict(id="mute", kind="mute", start=48000, stop=48480, channels=[0]),
              dict(id="delete", kind="delete", start=48000, stop=48480)])
proposal = dict(schema_version=1, alternatives=alternatives, recipe=recipe, **question, **direct)
cli("experiment", "plan", save("proposal.json", proposal), "--investigation", "first.json",
    "--output", "plan.json")
cli("experiment", "generate", "--plan", "plan.json", "--source", "input.wav",
    "--output-dir", "edits")

sources = dict(parent="input.wav", clean="edits/control.wav",
               mute="edits/variant-001.wav", delete="edits/variant-002.wav")
manifests = dict(edits="edits/manifest.json")
args = ["--manifest", "edits", manifests["edits"]]
for label, path in sources.items():
    args += ["--source", label, path]

def association(key, result, label):
    pair, = result["events"]["bases"]["original"]["pairs"]
    hit, = [r for r in pair["examples"] if "a" in r and r["category"] == "impulse"]
    selector = dict(comparison_id=result["comparison_id"], metric="event", pair=[0, 0],
        basis="original", side="a", scan_id=hit["a"]["scan_id"], key=hit["a"]["key"])
    if hit["status"] == "matched":
        selector.update(other_scan_id=hit["b"]["scan_id"], other_key=hit["b"]["key"])
    return dict(id=key, kind="measurement", operation="compare", result=key,
                source=["clean", label], conditions="common start", select=selector)

results, measurements, trials = {}, [], []
for label, expected in [("mute", 72000), ("delete", 71520)]:
    link = dict(manifest="edits", variant_id=label, parent="parent", control="clean", variant=label)
    observations = {}
    with open_audio(sources["clean"]) as a, open_audio(sources[label]) as b:
        for check in checks:
            key = observations[check["id"]] = label + "-" + check["id"]
            start, end = check["inputs"][0]["frames"]
            result = compare(a.select(start, end), b.select(start, end), events=True,
                             event_tolerance_ms=11, limit=10).summary()
            results[key] = result
            measurements.append(association(key, result, label))
        for i in (12000, 71520, 72000):
            sample = analyze(b.select(i, i+1)).summary()["channels"][0]
            assert sample["dc_fs"] == (.75 if i in (12000, expected) else .125)
    trials.append(dict(id=label, observations=observations,
                       preparations=dict(lead=link, late=link)))

observed = first.extend(dict(first.parent(), entries=measurements), results=results, sources=sources)
observed.save("observed.json")
request = dict(schema_version=1, trials=trials, evidence=[dict(id=k, entry=k) for k in results])
cli("verify", "check", save("request.json", request), "--plan", "plan.json",
    "--record", "observed.json", *args, "--output", "checked.json")
report = VerificationReport.load("checked.json")
data = report.to_dict()
options = dict(record=observed, sources=sources, manifests=manifests)
planned = verify_predictions(request, plan=ExperimentPlan.load("plan.json"), **options)
assert planned.to_dict() == data and data["subject"]["association"] == "checked"
separate = verify_predictions(dict(request, direct=direct), **options).to_dict()
for doc, origin in [(data, "plan"), (separate, "separate")]:
    assert [r["outcome"] for r in doc["rows"]] == ["met", "contradicted", "contradicted", "met"]
    assert all(r["origin"] == origin for r in doc["rows"])
    for t in doc["trials"]:
        assert t["assignments"]["affected"]["label"] == t["id"]
        assert t["controls"]["origin"]["outcome"] == "passed"

# Assess only the mute prediction on the deletion trial.
row = data["rows"][2]
citation = dict(report="checked", report_fingerprint=data["report_fingerprint"],
                row_id=row["id"], bindings={k:k for k in ("delete-lead", "delete-late")})
review = dict(id="review", kind="assessment", hypothesis="mute", reading="Mute alone excluded",
    uncertainty="Only this pair", links=[dict(prediction="mute-p", observation="delete-late",
        direction="contradicts", reason="Lead fixed, marker early", verification=citation)])
cli("investigation", "extend", "observed.json", save("update.json", dict(observed.parent(),
    entries=[review])), "--result", "checked", "checked.json", *args, "--output", "case.json")
saved = InvestigationRecord.load("case.json")
assert len(saved.summary()["unassessed_trials"]) == 1
decision = dict(id="decision", kind="conclusion", assessments=["review"],
    achieved_depth="localization", scope="Deletion trial only", decision="Check lost time",
    alternatives="Compensating edits elsewhere", open_questions="Cause in other files",
    stop_reason="Marker shift established")
saved.extend(dict(saved.parent(), entries=[decision]), sources=sources, manifests=manifests)
```

The plan checks the exact prefix of the later record. The 11 ms search
only finds possible counterparts. The two limits are exact. A one-frame
`analyze` confirms the signed sample independently but supplies no
displacement. For the same event search on the command line use
`compare CONTROL VARIANT --a-start-frame 71000 --a-stop-frame 73000
--b-start-frame 71000 --b-stop-frame 73000 --events --event-tolerance-ms 11 --limit 10`.

For a missing lead counterpart, repeat on fresh files with A [11968,
13968) and B [11968, 12048) in both the lead declaration and measurement.
Use the actual one-sided `unsupported` association in `association` above.
It has only the A scan and key. Expect an unresolved control and two
inconclusive predictions. A missing preview alone supplies no status.
A measured two-frame lead shift instead fails the control. After
[reopening](#prepared-relationships-and-later-use), inspect both trial
entries even when just mute was assessed. A larger preview or new name
cannot turn the same marker into independent evidence.

To keep just the record export `case.json` before cleaning up. It retains
the measured displacement, contrary assessment and unassessed trial.
Rechecking that assessment needs the deletion copy, clean control,
original input and named manifest. Keep any files needed for unfinished
work. The example establishes timing on these copies only. Nothing was heard.

## Check a phase prediction across interfaces

Use an empty private directory with the WSL environment active. This
example predicts a quarter-turn lag and tests the same limit on both
channel orders. The reversed pair should contradict it. Neither test
establishes physical timing or continuous stability.

For the comparison selector and check settings specify integer `bin`,
`rate_hz` and `fft_frames`. An optional `frequency_hz` must match
bin × rate / FFT length exactly as reported. Use an unscaled basis.
For `phase` use `degrees`, a target and absolute tolerance from 0 to 180.
For magnitude-squared `coherence` use `unitless` and limits in [0, 1].
The entire continuous observation arc must fit the tolerance modulo
360°. Disjoint arcs contradict it. Partial overlap stays inconclusive.

A grid-only phase uses degrees for asymmetric `minus` and `plus`.
For a physical claim set `physical_timing=True` in the phase check's
settings and include a justified nonnegative `timing_seconds` in its
trial uncertainty alongside the two independent angular errors and
`reason`. Use a bound across the examined span including drift.
Missing required timing leaves the angle visible and the check open.
The timing contribution is 360 × frequency × seconds in degrees,
using at least half the applied estimate's search step and its worst
observed scatter. Keep that contribution out of the angular errors.

```python
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from audio_investigation import (ExperimentPlan, InvestigationRecord,
    VerificationReport, compare, local_output, open_audio, verify_predictions)

def save(name, value):
    with Path(name).open("x") as stream:
        json.dump(value, stream, allow_nan=False)

before = "before_check"
hyp = dict(id="delay", explanation="B delayed by 12 frames")
case = InvestigationRecord.create(dict(record_id="phase", question="B late?",
    decision="Check channel order", entries=[
        dict(kind="hypothesis", **hyp, conditions="common clock"),
        dict(kind="prediction", id="lag", hypothesis="delay", conditions="1 kHz",
             outcome="minus 90 degrees", against="positive quarter turn", prior_knowledge=before)]))
case.save("initial.json")
grid = dict(bin=100, rate_hz=48000, fft_frames=4800, frequency_hz=1000)
roles = [dict(id=k, origin="common", rate_hz=48000) for k in ("ref", "test")]
def check(metric, unit):
    return dict(id=metric, target="1 kHz", method="compare", metric=metric,
        basis="original", unit=unit, settings=grid, condition="clock",
        inputs=[dict(role=r["id"], frames=[0, 57600], channels=[0]) for r in roles],
        rationale="Test the signed lag", procedure="Average disjoint 100 ms windows",
        control_material="paired energy", fixed="clock", varied="order",
        assumptions="common start", support="12 windows", prerequisites=[],
        invalid_if="weak coherence", stop_when="both orders checked", prior_knowledge=before)

declarations = dict(imports=[dict(hypothesis="delay", prediction="lag")],
    conditions=[dict(id="clock", description="Common sample clock")], roles=roles,
    checks=[check("phase", "degrees"), check("coherence", "unitless")],
    controls=[dict(id="quality", check="coherence", rationale="shared component",
        outcome=dict(lower=.8), controls=[], prior_knowledge=before)],
    criteria=[dict(id="angle", check="phase", prediction="lag", controls=["quality"],
        outcome=dict(target=-90, absolute_tolerance=.1), prior_knowledge=before)])
plan = ExperimentPlan.create(dict(schema_version=1, question="B late?",
    decision="Check order", alternatives=[hyp], **declarations), investigation=case)
plan.save("angles.json")

k = np.arange(57600)
sources = {"A": "a.wav", "B": "b.wav"}
for label, delay in [("A", 0), ("B", 12)]:
    samples = .5*np.sin((k-delay)*np.pi/24) + .02*np.cos(k*np.pi/12 + k//4800)
    sf.write(sources[label], samples, 48000, subtype="DOUBLE")
entries, trials, results, paths = [], [], {}, {}
for name, labels in [("ab", "AB"), ("ba", "BA")]:
    paths[name] = name + "-bins.json"
    with local_output(paths[name]) as out, open_audio(sources[labels[0]]) as a, open_audio(sources[labels[1]]) as b:
        result = compare(a.select(), b.select(), phase_coherence=True,
                         band_hz=(800, 1200), details=out).summary()
    results[name] = result
    save(name + ".json", result)
    observations = {}
    for metric in ("phase", "coherence"):
        observations[metric] = name + metric
        entries.append(dict(id=name+metric, kind="measurement", operation="compare",
            result=name, source=list(labels), conditions="common start",
            select=dict(comparison_id=result["comparison_id"], pair=[0, 0],
                        basis="original", metric=metric, **grid)))
    trials.append(dict(id=name, observations=observations))
update = dict(case.parent(), entries=entries)
save("bins.json", update)
inputs = dict(results=results, result_details=paths, sources=sources)
observed = case.extend(update, **inputs)
observed.save("observed.json")
request = dict(schema_version=1, evidence=entries, trials=trials)
save("trials.json", request)
planned = verify_predictions(request, plan=plan, record=case, **inputs)
planned.save("python.json")
direct = dict(request, direct=declarations,
              evidence=[dict(id=e["id"], entry=e["id"]) for e in entries])
save("direct.json", direct)
other = verify_predictions(direct, record=observed, sources=sources)
other.save("separate.json")
```

The preview covers only bins 80–89. Pair each full summary with its own
explicit detail file. The reader streams it once, checks series counts,
grid, preview and embedded summary, and retains the selected bins and
file digest. A summary's `details` locator grants no read. Omission needs
matching detail or a declared gap. An explicitly withheld observation
keeps its reason. Diagnostic coherence cannot satisfy a control.
These checks establish consistency. Imported numbers still need independent
measurement for reproduction.

```bash
inputs=(--result ab ab.json --result ba ba.json
        --result-detail ba ba-bins.json --result-detail ab ab-bins.json
        --source A a.wav --source B b.wav)
audio-investigation investigation extend initial.json bins.json "${inputs[@]}" --output cli-record.json
audio-investigation verify check trials.json --plan angles.json --record initial.json "${inputs[@]}" --output cli.json
audio-investigation verify check direct.json --record observed.json --source A a.wav --source B b.wav --output cli-direct.json
cmp observed.json cli-record.json
cmp python.json cli.json
cmp separate.json cli-direct.json
```

Reopen the CLI reports without audio in Python. A direct criterion
applied to the saved observation has separate, retrospective limits.

```python
from audio_investigation import VerificationReport
for filename, origin in [("cli.json", "plan"), ("cli-direct.json", "separate")]:
    data = VerificationReport.load(filename).to_dict()
    assert [r["outcome"] for r in data["rows"]] == ["met", "contradicted"]
    for row, trial in zip(data["rows"], data["trials"]):
        assert row["origin"] == origin and row["controls"] == ["quality"]
        assert row["limits"] == [[-901, 10], [-899, 10]]
        assert trial["controls"]["quality"]["outcome"] == "passed"
        saved = data["evidence"][row["observation"]]["entry"]["finding"]
        print(saved["value"], saved["phase_coherence"]["bin"]["maximum_departure"])
```

Inspect the window maps, excluded windows and tail even when the average
passes. A single excited reversal can coexist with a near-zero average.

## Check incomplete recordings

Run this and the next two sections in order in one empty directory
outside Git, using the installed command and Python. These generated
examples require no device, presentation or listening state. Use fresh
output names. The examples create files in the current directory.

A recorder packed the two surviving runs of channel 0 into `left.wav`.
Channel 1 retained the whole interval in `right.wav`. Only the owner
can supply that history. Use `coverage payload FILE` for a local file
identity, or `recording.payload(path, raw=RawPCM(...))` in Python for
described raw PCM. Store paths separately from the owner's descriptor.

```bash
python -IB - <<'PY'
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from audio_investigation import recording

x = np.random.default_rng(42).integers(-8000, 8000, 4800, dtype=np.int16)
sf.write("left.wav", np.r_[x[:2400], x[2880:]], 48000, subtype="PCM_16")
x[2400:2880] = 0
sf.write("right.wav", x, 48000, subtype="PCM_16")

def run(channel, frames, key, stored):
    return dict(channel=channel, frames=frames, payload=key, payload_revision=1,
                file_channel=0, stored_frames=stored)

files = {"left": "left.wav", "right": "right.wav"}
runs = [run(0, [0, 2400], "left", [0, 2400]),
        dict(channel=0, frames=[2400, 2880], reason="writer loss"),
        run(0, [2880, 4800], "left", [2400, 4320]),
        run(1, [0, 4800], "right", [0, 4800])]
doc = dict(version=1, owner="example", capture_id="take", capture_revision=1,
           clock="native", revision=1, channels=[0, 1],
           payloads={k: recording.payload(v) for k, v in files.items()},
           epochs=[dict(epoch="c1", rate_hz=48000, frames=[0, 4800], runs=runs)])
Path("coverage.json").write_text(json.dumps(doc))
assert not recording.verify(doc, files)["complete"]
with recording.window(doc, files, "c1", [0, 1], [2881, 2891], context=(1, 0)) as (mapping, views):
    np.testing.assert_array_equal(views[0].native, views[1].native)
    assert mapping["maps"][0]["stored_frames"] == [2401, 2411]
PY
bindings=(--file left left.wav --file right right.wav)
audio-investigation coverage verify coverage.json "${bindings[@]}"
audio-investigation coverage analyze coverage.json "${bindings[@]}" --epoch c1 --channels 1
audio-investigation coverage events coverage.json "${bindings[@]}" --epoch c1 --channels 0
audio-investigation coverage compare coverage.json "${bindings[@]}" --epoch c1 --channels 0 1
audio-investigation coverage prepare coverage.json "${bindings[@]}" --epoch c1 \
  --channels 0 --frames 2390 2890 --output parts
```

At 50–60 ms channel 0 is missing and channel 1 contains 480 recorded
zeros. The comparison has two supported pieces with no residual.
`parts/coverage.json` maps the two ten-frame solos to [2390, 2400) and
[2880, 2890). Read the recorded gain and PCM16 conversion. There is no
joined excerpt or listening credit. A request at 2880 needing one frame
of history must fail or be withheld. An intentional edit instead changes
the timeline. Never infer the distinction from a packed file alone.

Use `recording.validate` or `declared` for structural review, `verify`
for current bindings, `window` for one continuous window and `examine`
for separate operations. Each channel must partition the epoch exactly.
A new rate or clock reset needs a new epoch. Preserve the descriptor
revision, payload revisions, decoder, exclusions and integer source
offsets. Supply `--context BEFORE AFTER` in native frames for required
support. A context check does not carry filter state between pieces.
Recheck every pilot, gain interval, processing window and tail. Withhold
downstream work that cannot preserve those maps. Never pass a descriptor
or packed recording to a whole-file listener.

## Analyze saved acoustic measurements

This example uses a response table with wrapped phase and a separate
two-channel file on a known shared clock. Channel 0 is half of channel 1.
The marker pairs describe a second, independent example with a 10-frame
offset and 50 ppm drift.

```bash
python -IB - <<'PY'
from pathlib import Path
import numpy as np
import soundfile as sf

Path("left.txt").write_text("hz,magnitude_db,phase_deg\n100,0,0\n200,6.020599913279624,270\n")
ref = np.random.default_rng(13).uniform(-.2, .2, 4800)
sf.write("take.wav", np.column_stack((ref / 2, ref)), 48000, subtype="DOUBLE")
Path("markers.json").write_text("[[0,10],[20000,20011],[40000,40012]]")
PY
audio-investigation acoustics exchange response left.txt --layout tsv --output left.tsv
audio-investigation acoustics level take.wav --channel 0 --weighting Z --band-hz 40 400
audio-investigation acoustics estimate take.wav --channel 0 --reference-channel 1 \
  --time-reference common --output result
audio-investigation acoustics clock markers.json --rate-hz 48000 --clock adc --reference-clock source
python -IB - <<'PY'
import numpy as np
from audio_investigation.acoustics.exchange import read_table

table = read_table("left.tsv")
np.testing.assert_allclose(table.complex_values(), [1, -2j], atol=1e-14, rtol=0)
assert not table.summary()["support"]["coherent_sum"]["available"]
transfer = read_table("result/transfer.csv")
np.testing.assert_allclose(transfer.amplitude, .5, atol=1e-10, rtol=0)
PY
```

The table lacks common timing. The recording supports a gain of 0.5
(−6.0206 dB) on excited bins. Read `result/measurement.json` and the
per-bin mask in `result/support.csv`. Blank entries mean unavailable.
One window supplies neither independent scatter nor coherence. Without
established synchronization omit `--time-reference` and use magnitude
only. A calibrated SPL claim needs separate evidence.

### Interchange and evidence limits

Use `audio_investigation.acoustics` submodules directly. Run
`audio-investigation acoustics COMMAND --help` for named file arguments.

| Commands | Python entry points and supported inputs |
| --- | --- |
| `exchange` | `exchange.read_audio` and `write_audio` select one channel and export float64 `samples.wav` with bound `metadata.json`. Supply it explicitly via `--metadata` when reopening. `read_table` and `write_table` exchange UTF-8 CSV, TSV, space-separated and compatible REW text. |
| `calibrate`, `correct`, `level` | `calibration.calibrate` checks pre/post references, chain, level steps, noise and accepted range. `correct` binds a profile by hash, microphone, orientation, direction, sign and history. `level` reports A, C or Z RMS with the band, relative dBFS and any supported estimate or calibrated SPL. |
| `generate`, `products` | `excitation.generate` takes a version 1 recipe. `products.characterize` checks harmonics, intermodulation, burst tails and level dependence against a clean reference. Require integer tone cycles, distinguish folds, unsupported products and floors. No stimulus is played. |
| `estimate`, `moving` | `measurements.estimate` uses a generated log sweep, MLS or suitable reference pair (including noise or programme). Select the recipe or measured reference explicitly. `moving_average` combines power over complete windows and supports tonal trends only. |
| `clock`, `timing` | `timing.clock_fit` uses increasing [reference, capture] frames. `timing.compare` retains first, strongest and correlation arrivals, polarity and repeat spread. Report common, relative and modeled delays separately. Withhold alignment on ambiguous peaks or a clock jump. |
| `reflections` | `reflections.analyze`, `investigate` and `save` compare direct, gated, frequency-dependent and steady views, energy-time, decay, waterfall, group delay and excess phase. Keep the anchor, resolution and pre-ringing visible. `--plot` requires `--output`. |
| `quality`, `layout` | `quality.assess`, `verify` and `compare` check observations against a frozen per-band policy. `spatial.Layout` plans one confirmed microphone move at a time. Preserve repeat dispersion, return checks, fit roles, placement accuracy and independent held-out points. |

Declare table units in the header or via `--columns`. Require strictly
increasing `hz` and finite values. Responses accept `amplitude`,
`magnitude_db`, `magnitude_dbfs` or `spl_db` with optional `phase_deg`
or `phase_rad`, or `hz,real,imag`. Use `target_db` or `target_spl_db`
for targets and `correction_db` or `response_db` for calibration.
Coefficients need `rate_hz` metadata and consecutive zero-based `index`
with `tap` or `b0,b1,b2,a1,a2`. The REW subset uses `Freq(Hz) SPL(dB)`
and optional `Phase(degrees)`. An all-zero phase column can be a
placeholder. Retain the original and the exported metadata header.

For sidecar JSON, `time_origin_s` locates the start of the supplied file
on the named `time_reference`. A crop advances the origin by its start
frame divided by the native rate. Where known, include a `timing` object
with `kind` (`electrical`, `acoustic` or `markers`), `tap`, `endpoint`,
`clock`, `epoch` and `stable`. Preserve marker pairs or acoustic reference
geometry as applicable. Marker capture frames and `known_arrival_frame`
stay on the original capture timeline across crops. The fitted clock
maps the original arrival once. A shared label cannot repair an unstable clock.
See the [arrival examples](tests/test_acoustics_timing.py) and the
[calibration request](tests/test_acoustics_calibration.py) for complete
synthetic inputs.

For `quality`, supply a JSON object with `policy` and `observations`.
Freeze the requested bands, method, control, conditions, minimum change
and maximum repeat range before assessing the observations. A band's
`window_range_db` holds the minimum and maximum levels as a pair. Use
`null` when the required repeated windows are unverified. The
[quality examples](tests/test_acoustics_quality.py) show how insufficient
support limits each use.

For a file-only two-tone check, run the following in the same directory.

```bash
cat > tones.json <<'JSON'
{"version":1,"family":"two_tone","rate_hz":48000,"frames":4800,"peak_fs":0.2,"frequencies_hz":[1000,3700]}
JSON
audio-investigation acoustics generate tones.json --output dry
audio-investigation acoustics products dry/samples.wav --recipe tones.json
```

This is a clean control. A spectral line alone cannot identify its
physical cause. Other families are `log_sweep`, `noise`, `mls`, `stepped`,
`multitone`, `level_sweep` and `burst`. Keep the recipe, seed for noise
or MLS, achieved level, pre-roll and tail. For repeat measurements,
`--independent` is an assertion by the analyst. Supply comparable
`--repeat-conditions` per window for scatter. A `supported_hz` declaration
in these conditions or a subsequent quality observation limits the joint
support, even when a gap falls between adjacent bins. Any declared sample
rate must match the measured rate. Coherence needs at least
eight distinct, independent synchronized contributions at the frequency
without a majority of either power in one window.

## Check proposed DSP offline

Use the same directory. This example creates two inert file graphs and
a digital-only fixture profile. It delays output 0 by 5 ms while keeping
output 1 unchanged. JSON is a supported YAML subset, so the example
also runs on the base install.

```bash
python -IB - <<'PY'
import json
from pathlib import Path
from audio_investigation.dsp import file_design, virtual_profile

config = file_design(48000, 2)["config"]
Path("current.yml").write_text(json.dumps(config))
config["filters"]["align"] = {"type": "Delay", "parameters": {"unit": "ms", "delay": 5}}
config["pipeline"] = [{"type": "Filter", "channels": [0], "names": ["align"]}]
Path("proposed.yml").write_text(json.dumps(config))
Path("limits.json").write_text(json.dumps(virtual_profile(2)))
PY
audio-investigation dsp diff current.yml proposed.yml
audio-investigation dsp import proposed.yml proposal.json
audio-investigation dsp emit proposal.json emitted --rates 48000 96000
audio-investigation dsp inspect emitted --rate 48000 --hz 80 100 120
audio-investigation dsp verify emitted --rates 48000 96000
audio-investigation dsp render emitted take.wav simulation --rate 48000 --tail-frames 240
audio-investigation dsp budget emitted limits.json --rate 48000
audio-investigation dsp decide emitted optimization --profile limits.json --rates 48000 96000
python -IB - <<'PY'
import numpy as np
import soundfile as sf
from audio_investigation.dsp import load_variant, summation

for rate, frames in [(48000, 240), (96000, 480)]:
    assert load_variant("emitted", rate).graph.stages[0].delay == frames
source, rate = sf.read("take.wav")
actual, rendered_rate = sf.read("simulation/simulated.wav")
assert rate == rendered_rate == 48000
np.testing.assert_array_equal(actual[:, 0], np.pad(source[:, 0], (240, 0)))
np.testing.assert_array_equal(actual[:, 1], np.pad(source[:, 1], (0, 240)))
row, = summation([100], [1], [np.exp(2j * np.pi / 3)])["rows"]
assert abs(row["loss_db"] + 6.0206) < .0001
PY
```

The render has 5040 frames from zero state, including the requested
tail. The separate 120° example sums two equal contributions to the
amplitude of one, 6.0206 dB below perfect in-phase addition. Two silent
paths, cancellation, missing overlap and a sum below the floor have
distinct statuses. None establishes acoustic alignment in a room.

### Supported processing and decisions

Use `audio_investigation.dsp` in Python or
`audio-investigation dsp COMMAND --help`. Read returned statuses,
limitations and per-rate reasons even on a successful command.
A completed inspection or report can describe a failed check.

| Commands | Python entry points and conditions |
| --- | --- |
| `import`, `inspect`, `diff`, `emit` | `import_config`, `parse_graph`, `inspect_graph`, `compare_graphs`, `emit` and `load_variant` preserve original text, order, routes and rate-specific dependencies. Keep `design.json`, `manifest.json`, graph files and kernels together. |
| `verify`, `render` | `verify` checks emitted paths with numerical probes. At least one requested frequency must be supported. `render_recording` simulates a saved file from rest and appends the conservative observation tail by default. A shorter `--tail-frames` is refused. Supply a full-length `--reference` for unshifted error. |
| `budget`, `rebalance` | `gain_budget` checks simultaneous bounds at intermediate and final nodes. Bind protection with `protect_output`. `rebalance` proposes common attenuation in a new directory and rechecks it. A `virtual_profile` models digital constraints only. |
| `engine` | `compare_engine` requires explicit verified CamillaDSP file execution for engine evidence. Check each intended rate, initial state, limits, unshifted timing and tails. A missing backend remains outstanding. |
| `decide`, `options` | `decide` and `screen` recompute current, operation-specific eligibility. Keep an ineligible baseline as evidence. Missing mandatory limits, stale kernels, unsupported processing and failed checks block dependent claims. |
| `design` | `correction` and `design_filters` compare unchanged, IIR, minimum-, linear- and mixed-phase FIR and hybrid options under explicit band, gain, latency and resource limits. A persistent peak and a moving null warrant different treatment. |
| `crossover-emit`, `crossover` | `crossover_design` and `evaluate_crossovers` use supplied routes, groups, settings and points. Compare conventional or exploratory choices on the same supported band. Require fixed common phase, timing and level evidence before coherent acoustic ranking. |
| `targets` | `targets` compares explicit neutral, baseline, reference and custom curves. Check context, grid, confirmation, level and environment before combining adjustments once within the same reserve. No preference lookup occurs. |

Supported stages include mixing, signed gains, whole-sample delays,
supported biquads, convolution and simple hard limiting. Inspect
`unsupported` before simulation. Preserve opaque branches for review.
This is a subset of CamillaDSP. During import supply each external
`--kernel NAME RATE FILE` explicitly. Use complete supported RIFF/WAVE
PCM or float files, or declared raw `F64_LE`, `F32_LE` or text taps.
Do not infer rates or follow embedded paths. Free coefficients and
kernels at another rate need explicit `rate_filters` revisions. Emitted
files remain for inspection. No command plays audio or applies a graph.

Only the pinned CamillaDSP 4.1.3 build (`05e9cfc`, SHA-256
`f9c7136b596af608e9b2abfcc1eadfd1118269571a4f6f8ec4de4d3d61393cb6`)
is eligible for the optional `engine` check. Use `--executable PATH`
and plain `RawFile` input and `File` output in `F64_LE` with no device
overrides. The runner replaces endpoint filenames in private copies.
Use `--recording RATE AUDIO REFERENCE` for each saved check. The
reference must cover whole blocks through the observation tail.
Retain input, simulated, expected and actual output files with the
report. Engine evidence cannot show what happened on equipment.

Pass one evidence object to `decide --evidence FILE`. For `options
--evidence FILE` and the `crossover` request's `evidence` field, key the
objects by candidate ID. Include every applicable report, including
failures, and set `require_engine` on each option that needs a successful
engine run. A missing backend leaves engine execution outstanding.
Numerical violations still block selection. For `targets`, use separate
confirmation IDs for target overrides and listening refinements so each
adjustment is counted once.

### Freeze a comparison

Use an explicit local plan, named sources and current quality evidence.
The `dsp` commands below take a prediction directory. Keep that
directory private and retain dependencies for review.

1. `prediction-reserve` (`reserve_prediction`) binds the claim, input
   roles, fit and held-out locations, conditions, control IDs, grid,
   required bands and tolerances before fitting.
2. `prediction-freeze` (`freeze_prediction`) fixes the candidate and
   baseline. Count filters and delay already in the measured path once.
   Process before applying the common time gate.
3. `prediction-verify` (`verify_prediction`) checks independent saved
   solos, grouped outputs and full results. Bind each take explicitly
   with `--source TAKE FILE` and, where required, `--quality TAKE FILE`.
   Use actual controls and disclose missing coverage.
4. `prediction-review` (`review_prediction`) reopens the same graph and
   evidence. `prediction-withdraw` (`revoke_control`) records the affected
   control, reason and source. Preserve the original finding when a
   later check withdraws support.

Use `discrepancy` for absolute comparisons. Equal +2 and −2 dB errors
have zero mean bias but 2 dB RMS. Level matching is secondary. Report
violations even if the average looks favorable. A fit, a verification
result and an independently supported benefit are separate claims.
Decision names such as `optimization`, `playback` and `apply` describe
what is being assessed. No result authorizes or dispatches that action.

For worked inputs see the synthetic [filter fits](tests/test_dsp_design.py),
[crossover groups](tests/test_dsp_crossover.py), [target and level
settings](tests/test_dsp_targets.py) and [prediction plans and saved
controls](tests/test_dsp_prediction.py). Replace all example assumptions
with documented conditions for the actual files.

## Plan listening work offline

The [provisional policy](../docs/research/native-listening.md#plan-a-conversation-budget)
uses four estimated bytes per rendered frame per channel. This float32
equivalent is a planning assumption, independent of tokens, service limits
and model hearing. Add proposed work to both charges and open reservations.
Use integer bytes for decisions. One MiB is 1,048,576 bytes.

| Projected total | Eligible work by default |
| --- | --- |
| Below 20 MiB | Ordinary work, finishing or necessary retries |
| 20 through 25 MiB inclusive | Finish an existing batch or retry an outstanding item |
| Above 25 MiB | Hold and replan |

The [Responses API audio limits](https://developers.openai.com/api/docs/guides/audio-understanding#formats-and-limits)
also constrain planning. Each listening WAV must fit 20 minutes at its
output rate and a 50 MiB data URL including its prefix and base64. The
skill additionally limits the base64 payload to 1 MiB. Even with a larger
custom policy the projected float32 estimate must fit 64 MiB. This cannot
predict the service's exact decoded size. The API's 100 MiB upload limit
does not apply to local sources or exports. The skill makes no uploads.
Use `forecast` or `Size.from_render` to include the rate in a plan.
Direct construction now requires `Size(frames, channels, file_bytes, rate_hz)`.

For example, plan five minutes of mono audio at 24 kHz. A single copy
would cost 28,800,000 bytes (27.47 MiB). Keep the rate for a required
10 kHz cue and try one-minute windows with one second of overlap. This
example assumes an empty balance and a separate 4 MiB limit on each
base64 payload.

```python
from uuid import uuid4
from audio_investigation.budget import MIB, Balance, forecast, plan, split

rate = 24000
windows = split(uuid4().hex, 0, 300 * rate, window_frames=60 * rate, overlap_frames=rate)
sizes = {
    w.item_id: forecast(w.stop_frame - w.start_frame, rate, cue_hz=10000)
    for w in windows
}
batch = plan(sizes, Balance(), max_transport_bytes=4 * MIB)
print(batch.projected_bytes, len(batch.eligible), len(batch.deferred))
pending = [w for w in windows if w.item_id in batch.deferred]
```

The first three windows and the five-second tail fit (17,760,000 bytes).
Windows four and five remain pending. Save the IDs and half-open source
bounds with the investigation. The complete plan costs 305 seconds of
audio because every repeat counts. For a cue at 7 kHz instead,
`forecast(300 * rate, rate, rate_hz=16000, cue_hz=7000)` gives 19,200,000
bytes (18.31 MiB). The full copy still exceeds this example's transport
limit. Use the same rate and cue options in `render` for filtered conversion.
Specify the output channel count, speed and output padding in forecasts.

### Reserve and settle in the current conversation

Use `from audio_investigation.ledger import Ledger`. In WSL, all runs
share a private SQLite ledger under `/tmp/audio-investigation-<uid>/`.
The hash of `CODEX_THREAD_ID` locates it. A new hint, shell, directory or
compaction provides no evidence of a fresh allowance.

1. Recover with `Ledger.current(expected_id=saved_ledger_id)`, or
   `Ledger.current()` if no handle is known. Only initialize once, using
   `Ledger.initialize(verified_fresh=True)` after independently verifying
   isolation, or `Ledger.initialize(reconciled_bytes=n)` with all known
   prior obligations counted as charged. Pause on unknown usage or a
   conflicting binding. Keep the ledger after closing an investigation.
2. Before each call, account for user and other tool audio retained across
   turns. Use `ledger.reconcile_outside(n)` with cumulative estimated bytes
   added outside the ledger since initialization. Exclude the initial
   reconciliation and ledger attempts. Equal totals are safe to repeat and
   decreases are refused. `ledger.balance().projected(0)` includes charges,
   reservations and this outside total. Use `ledger.reconcile_outside(None)`
   to persist a hold for unknown usage. It retains the last known total.
   Clear `outside_unknown` only with a reconciled total at least that large.
   To adjust future decisions, import
   `Policy` from `audio_investigation.budget` and call, for example,
   `ledger.set_policy(Policy(16 * MIB, 20 * MIB))`. Previous attempts
   retain their policy and cost. The installed skill also applies its own
   20/25 MiB upper bounds via `policy_limit` on handoff, reserve and dispatch.
3. Use opaque `uuid4().hex` IDs. Save the run, batch, item, ledger and
   fresh attempt IDs in the investigation before reserving. Call
   `ledger.reserve(run_id, batch_id, {item_id: (attempt_id, result)}, max_transport_bytes=4 * MIB)`
   with the `render` result. It rechecks the WAV and digest, records PCM,
   file and base64 sizes separately, and reserves only the returned
   `eligible` IDs under one lock. Keep `deferred` work pending. Stop on
   failure or an empty subset. Reservation alone establishes no delivery.
4. Declare other planned IDs with `remaining=` on the first reservation.
   Use `purpose="finish"` only for declared work after a batch has incurred
   a charge. For an unfinished item after reconciliation, use
   `purpose="retry"` with a new attempt ID, one item at a time.
5. Inspect `ledger.attempt(attempt_id)` during recovery. Use
   `ledger.settle(attempt_id, outcome="pre_call_rejected")` **only with
   evidence that no native call ran**. Use `failed`, `uncertain`,
   `missing`, `ambiguous` or `received` for a failed or possible call.
   Each keeps the full charge once, even on repeated reconciliation.
   An unsettled reservation continues to count. The caller owns evidence
   of dispatch, receipt and judgment. None of these Python operations
   presents audio.
6. On `audio_too_large`, call `ledger.mark_audio_too_large()` even if
   delivery is uncertain. This permanently blocks further listening on
   this ledger while allowing settlement. Resume fewer or shorter clips
   in a verified isolated conversation. See [recovery](../skill/references/recovery.md#audio-size-failure).

## Checkpoint an investigation

Use `Run` to coordinate the ledger and the private investigation records.
It works without a presentation path. One writer can open a handle at a
time. Save the handle before doing work. Closing the context releases the
lock and retains the checkpoint.

```python
from audio_investigation import render
from audio_investigation.recovery import Run

with Run.create("What do you hear?", retry_limit=1) as run:
    handle = run.handle
    print(handle)
    source = run.source("capture.wav")
    result = render(source.select(), run.directory / "copy.wav")
    item = run.add(result)
    handoff = run.handoff()
```

Each `add` saves the selection, interpretation, operations, mapping and
WAV identity under a new item ID. Register the whole batch before its first
reservation. For split windows, pass `item_id=w.item_id`,
`parent_id=w.parent_id` and the same opaque `batch_id` for the group.
Use a new item and `condition="prompted"` for a diagnostic follow-up.
Use `protected=` on creation for private JSON such as a seed and key.

Within one `Run` context, `run.source(path, raw=...)` and verification share
the validated recording. Each decoder and any temporary expansion stay
open until the context closes. A new context validates the original again.
Follow-ups may change the selection and channel view, but a path already
used in the run must retain its recording digest and interpretation,
including the raw PCM description. Reconcile any change before appending.
The installed caller reads the verified WAV at its recorded output path.

### Record attempts

Establish the [current ledger](#reserve-and-settle-in-the-current-conversation)
first. Reopen with `with Run.open(handle) as run:` for individual actions.
The checkpoint coordinates these steps across processes.

1. Call `attempt = run.reserve(item, max_transport_bytes=4 * MIB)`. Stop
   on `None` or error. Use `finish=True` only for an existing batch already
   underway. Each retry gets a new ID and a new budget check. The default
   permits one retry per item across all conversations.
2. Verify the complete transfer against `run.verify(item)`. On proven
   pre-call rejection, call `run.end(item, attempt, "pre_call_rejected")`.
   Otherwise call `run.dispatch(item, attempt)` immediately before invoking
   the native path. A dispatch marker is single-use. Stop on any failure
   to save it. Python does not invoke that path.
3. Report receipts, answers and failed attempts from the dispatching
   conversation with its original ledger. This also applies to late answers.
   Only on observation of the complete, uniquely identified audio block,
   call `run.receipt(item, attempt)`. Save the listener's answer promptly
   with `run.respond(item, attempt, answer)` using text or a JSON object.
   Both must match for a judgment. Use `run.receipt()` to log an unlabeled
   block without assigning it. For a failed or unresolved submission,
   use `run.end(item, attempt, outcome)` with `failed`, `missing`, `ambiguous`
   or `uncertain`. All possible calls retain the full cost.

### Resume and review

After an interruption, once no calls are in flight, open the destination
ledger and use the saved handle. Never initialize a fresh ledger on the
strength of a handle or a changed thread ID.

```python
from audio_investigation.budget import MIB
from audio_investigation.ledger import Ledger
from audio_investigation.recovery import Run

ledger = Ledger.current()
with Run.resume(handle) as run:
    handoff = run.handoff(max_transport_bytes=MIB)
    balance = ledger.balance()
```

Resume reconciles abandoned attempts against their original ledgers and
revalidates pending evidence. Supply `raw_by_item={item: raw}` if checking a
new raw description. Reconcile any mismatch before reuse. An unavailable
previous ledger blocks continuation unless you have independently verified
destination isolation. Only then pass `verified_isolated=True` on resume
and subsequent opens. This preserves old obligations and still requires a
known destination balance. A retry new to that ledger uses its ordinary
allowance.

After a size failure in a prior conversation, continuation requires a
destination initialized with `verified_fresh=True` or independent confirmation
via `verified_isolated=True` as above. Older ledgers preserve their charges
and holds on upgrade but lack a record of initial isolation.

With a transfer limit, `handoff` offers pending items that fit together
against the current balance, skipping items that exceed either limit.
The installed helper uses 1 MiB per base64 payload. Planning reserves
nothing. Check again with `run.reserve` for every attempt. For finishing
an already charged batch pass `finish=True` to both calls. Without a transfer
limit, `run.handoff()` lists all retryable work offline.

Share only `handoff` with a fresh listener, alongside a neutral prompt.
It contains just the handle and opaque item IDs.
Keep `run.review()`, `run.attempts()`, paths and diagnostics private.
`run.pending()` includes unanswered items even after retries run out.
Resolve conflicting responses in separate review without replacing the
first accepted answer.

For private [sighted review](../skill/references/recovery.md#private-sighted-review),
`run.sighted_review()` rechecks the originals and renders. Inspect
`pending` for unanswered items even when the handoff is empty. Check
`requests` for the intended extent and unregistered gaps per parent.
The installed helper saves `requested_frames` with each prepared window
and `candidate` for event solos. Without a saved extent, `intended` and
`unregistered` are unknown. Keep any missing event association unverified.
Matched comparisons require a saved request digest on each member and
reciprocal links to the same passage. Older matched items without digests
require reconciliation. Registration, reuse and source coverage also
require the original `render_sha256` for each copy. Older renders without
that checksum need reconciliation. Their saved answers remain available
through `run.review()`. Prepare fresh copies for new work.

For a pair added with `run.add_pair()` in an unprotected run, `requests`
lists the source sections in playback order. They share one item ID and
attempt history. Each entry's `pair_frames` gives its half-open interval
in the joined WAV.
Subtract the interval start before using `map_position` on that entry's
`items[item]` render. The gap between sections has no source frames.

Record actual numerical inspection with `run.examined(item, start, stop)`
in absolute source frames. `run.coverage()` returns half-open unions of
registered work per source, channel contributions and listening condition.
Equivalent paths to the same bytes and interpretation share a union.
`source_paths` retains all registered locators. Different processing,
conditions and comparison sides keep separate unions. Each presentation
attempt still has its own cost.
Outstanding frames lack a judgment, unheard frames lack delivery and
unexamined frames have neither delivery nor numerical inspection. Overlap
counts once and padding contributes nothing. Complete coverage cannot
establish that every cue was detected.

Standalone work lives in the owner-only directory
`/tmp/audio-investigation-runs-<uid>/<handle>/`. Temporary storage can
disappear. Retain the directory while work or accounting is unresolved.
After final review, close the run and remove only its checkpoint and
run-owned copies unless retention was requested. Preserve originals,
caller exports and the shared conversation ledger. For an authorized
project experiment, pass the same private external `root=` on creation
and reopening and follow the project's retention rules.

## Handle failures

Catch `audio_investigation.AudioError` around the `with` block and any
later export. Use its `code` for program logic and `message` for details.

| Code | What to check |
| --- | --- |
| `io_error` | Check that the input is a readable regular file that stays unchanged during use. Check temporary space and that the output directory supports writing and hard links. |
| `decoder_unavailable` | For MP3, check that `ffprobe` and `ffmpeg` are installed and executable on `PATH`. |
| `unsupported_format` | Check the container and sample encoding. Supply a description for headerless PCM. |
| `invalid_coverage` | Check the epoch, native runs, payload revisions, bindings and required context. Missing evidence can also appear in a successful verification report. |
| `invalid_acoustics` | Check units, clocks, calibration, excitation, repetition and method support. |
| `invalid_request` | Check the supplied document, graph, dependency, operation and destination. |
| `unavailable_capability` | Check the installed environment. Non-JSON YAML requires the DSP extra. |
| `invalid_raw` | Check each raw field and omit `raw` for a recognized container. |
| `invalid_data` | Check for empty or truncated audio, inconsistent headers, decoding failures or non-finite samples. |
| `invalid_selection` | Check for a nonempty frame interval within the recording and at least one distinct, in-range channel. Use integer indices. For record entries check the result, selector, source labels, recording descriptions and trial dependencies. |
| `invalid_investigation` | Check strict UTF-8 JSON, schema version, IDs, earlier references and the parent revision and fingerprint. Read the intended snapshot before proposing a correction. |
| `invalid_experiment` | Check the plan, recipe or manifest version, IDs, units, controls, coverage, edit effect and destination. Use a new directory for preparation. |
| `invalid_verification` | Check the [verification request](#verify-predictions), selection, trial membership, declared criteria, revision history and report fingerprint. |
| `invalid_analysis` | Check the settings and choose a new output path. Existing files and links, including source aliases, are refused. For statistics, check the finite `quiet_dbfs` threshold and source-indexed loudness weights. Use 0, 1 or 1.41, without duplicates, missing channels or role conflicts. Booleans and strings are invalid even on short inputs. |
| `analysis_failed` | Check measurement ranges, strict JSON values and image encoder output. Non-finite numbers cannot be exported. |
| `resource_exhausted` | Free memory or reduce the requested work. Recoverable allocation failures stop the operation without publishing partial results. |
| `invalid_render` | Check the mix, speed, rate, band, gain, padding and WAV size. Use a new destination for every copy. |
| `invalid_budget` | Check the integer frame counts, overlap, byte limits and work purpose. |
| `accounting_hold` | Withhold presentation. Check the conversation binding, private storage and attempt history. Offline preparation remains available. |
| `dispatch_deferred` | The budget check refused this call before dispatch and released its reservation. Check the balance and resolve any hold before resuming. |
| `checkpoint_hold` | Stop dispatch. Check the run handle, writer lock, evidence and storage. Reopen and reconcile unconfirmed writes before retrying. |

## Run the tests

From the repository root with the installed environment active, run

```bash
python -m unittest discover -s toolkit/tests
```

Tests generate recordings in temporary directories. The MP3 integration
tests need host FFprobe and FFmpeg with the `libmp3lame` encoder.
