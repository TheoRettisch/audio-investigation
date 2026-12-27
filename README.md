# ![Audio Investigation](docs/header.png)

**Audio Investigation** is a [Codex skill](skill/SKILL.md) for offline
audio analysis. It measures signal levels and spectra, locates artifacts,
compares recordings and tests predictions in [controlled experiments](#investigate-a-cause-or-check-a-prediction).

The [Python API and CLI](toolkit/README.md) run without Codex or audio
hardware. Listening tests require a Codex interface that delivers audio
to the model.

<a id="try-it-with-a-three-second-chime"></a>

## Stereo click cancellation

In the [48 kHz stereo recording](docs/chime.wav), the chime is identical
in both channels. Each click has the same amplitude in both channels
but opposite polarity. The mono average `(L + R) / 2` cancels the clicks.
The side signal `(L − R) / 2` isolates them.

```text
$audio-investigation Listen to docs/chime.wav, then compare each channel
with the mono average. Report click onsets in source frames and seconds.
```

![Left and right waveforms show opposite spikes at 1.250 s and 1.290 s. Both cancel in mono.](docs/chime.svg)

The channels differ for 80 frames per click. The clicks start at frames
**60,000** (1.250 s) and **61,920** (1.290 s), 40 ms apart.

<details>
<summary>Verify the onsets with the Python standard library</summary>

This check relies on the channels being identical outside the two clicks
in this synthetic recording. Run it from the repository root.

```python
import struct
import wave

with wave.open("docs/chime.wav", "rb") as audio:
    rate = audio.getframerate()
    samples = audio.readframes(audio.getnframes())

was_equal = True
for frame, (left, right) in enumerate(struct.iter_unpack("<hh", samples)):
    if was_equal and left != right:
        print(f"Frame {frame:,} at {frame / rate:.3f} s")
    was_equal = left == right
```

</details>

## Install the personal skill in WSL

Use Python 3.11 or later. From the repository root, check whether the
personal skill already points to this checkout.

```bash
skill=~/.codex/skills/audio-investigation
realpath -e skill
if [[ -e "$skill" || -L "$skill" ]]; then
  ls -ld "$skill"
  realpath -e "$skill"
fi
```

Reuse a matching symlink. Resolve any broken link or conflicting path
before proceeding. [Install or refresh the editable toolkit](toolkit/README.md#install-in-wsl)
from the same checkout in `~/.venvs/audio-investigation`.

Create the link only if the skill path is unused.

```bash
mkdir -p ~/.codex/skills
ln -sT "$(realpath -e skill)" ~/.codex/skills/audio-investigation
```

Verify [skill discovery](docs/listening-evaluation.md) in a **new Codex
session** outside the checkout. Supply the path to a readable WAV file.

```text
$audio-investigation Report the sample rate and channel count of /path/to/clip.wav.
```

<a id="bring-your-own-recordings"></a>

## Input formats

- The toolkit accepts [WAV, FLAC and raw PCM](toolkit/README.md#open-a-lossless-recording)
  directly or in one Zstandard frame. For [raw PCM](toolkit/README.md#describe-raw-pcm),
  specify the sample rate, channel count, sample format and interleaving.
- [Standalone MP3](toolkit/README.md#open-compressed-recordings) requires
  `ffmpeg` and `ffprobe` on `PATH`. Timing starts at the first decoded PCM frame.

The toolkit preserves the originals and tracks [source frames and channels](docs/architecture.md#source-coordinates-and-comparisons)
through each transformation. Indices start at zero. Frame ranges exclude
the stop frame.

## Measure a passage

This command measures both channels over the 80 frames of the first click,
including the underlying chime.

```bash
~/.venvs/audio-investigation/bin/audio-investigation analyze docs/chime.wav \
  --channels 0,1 --start-frame 60000 --stop-frame 60080
```

| Channel | Sample peak | RMS including DC |
| --- | ---: | ---: |
| 0 (left) | −10.95 dBFS | −21.14 dBFS |
| 1 (right) | −11.82 dBFS | −23.53 dBFS |

[`analyze`](toolkit/README.md#measure-a-selection-from-the-command-line-or-python)
also reports DC offset, clipping indicators, silence and channel correlation.
[Integrated loudness](toolkit/README.md#integrated-programme-loudness) (LUFS)
requires a supported channel layout and at least 400 ms of audio.

The [event detector](skill/references/artifacts.md) ranks candidates
across channels. The [default ten results](docs/open-questions.md#artifact-analysis)
can omit a detected click. Add `--details scan.json` to `events` to save
all candidates at a new path.

<a id="request-a-view-or-save-a-copy"></a>

## Spectrograms and listening copies

Both requests select frames `[48000, 76800)` of a 48 kHz recording.
Use a new path for each output.

```text
$audio-investigation Plot a 16–18 kHz spectrogram of zero-based channel 1
in clip.wav from 1 to 1.6 s. Use 10 ms Hann windows with a 5 ms hop.
Save as band.png.
```

The [spectrogram](toolkit/README.md#plot-waveforms-and-spectrograms)
contains 119 windows with 100 Hz bin spacing.

```text
$audio-investigation Export zero-based channel 1 of clip.wav from 1 to
1.6 s at half speed as slow.wav, mono PCM16 at 24 kHz.
```

The [listening copy](toolkit/README.md#render-a-listening-copy) lasts
1.2 s with the pitch lowered by one octave.

## Compare two recordings

[Comparison options](toolkit/README.md#compare-two-recordings-from-the-command-line)
include fractional delay, clock drift, [phase and coherence](toolkit/README.md#measure-phase-and-coherence).
Level differences use A minus B. A positive delay means B is later than A
relative to the selected start frames.

```text
$audio-investigation Compare a.wav and b.wav. Estimate clock drift from the
pilot on channel 0. Use channel 1 as a control. Measure the marker shift
on channel 2 before and after drift correction.
```

In the [test recordings](docs/listening-evaluation.md#compare-drift-and-a-moved-edit),
the marker in B is 48 frames late. The pilot predicts 24 frames of delay,
leaving a **24-frame residual**. Weak or periodic references can make the
delay ambiguous. The toolkit applies [fractional delay and drift correction](toolkit/README.md#request-advanced-timing-or-phase)
only to measurements and plots.

## Investigate a cause or check a prediction

The [marker experiment](toolkit/README.md#trace-a-marker-across-interfaces)
tests two edits at 48 kHz. Both leave the reference at frame 12,000 intact.
Muting 480 frames leaves the second marker at frame 72,000. Deleting
those frames advances it to frame 71,520 (−10 ms).

The toolkit can [generate test signals](toolkit/README.md#prepare-offline-stimuli)
and verify predictions against controlled edits. Working files are
temporary. A saved [investigation record](toolkit/README.md#keep-an-investigation-record)
supports review without audio. To [repeat a check](toolkit/README.md#verify-predictions),
keep the originals, any raw PCM descriptions, the control, the edited copy
and the matching manifest.

<a id="what-the-evidence-supports"></a>

## Listening tests

The skill reports [listening impressions and measurements](docs/listening-evaluation.md#check-listening-and-measurement-together)
separately. A signal measurement alone cannot establish audibility.
If audio delivery fails, the skill identifies the unheard passage.

### Resume a listening run

Request the private run handle before pausing. Keep the originals and
temporary run directory on the same WSL installation. Replace `RUN`
with the handle.

```text
$audio-investigation Resume RUN. Describe each remaining clip.
Save each answer before continuing.
```

For [concealed trials](skill/references/pairs.md), start a clean session
with only the handle, trial type and neutral question. Keep measurements,
file names, previous answers and keys in the separate
[review session](skill/references/recovery.md#private-sighted-review).
