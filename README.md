# ![Audio Investigation](docs/header.png)

**Audio Investigation** is a Codex skill for listening to recordings and
checking what you hear against the original samples. Start with “What do you
hear?” and follow up with “Where exactly does that second tick start?”

With [**0.3.0**](docs/releases/v0.3.0.md), you can [check incomplete
recordings, analyze saved acoustic measurements and evaluate DSP changes
offline](#check-saved-measurements-and-processing). The same skill retains
the [offline investigation](#investigate-a-cause-or-check-a-prediction)
tools from [0.2.0](docs/releases/v0.2.0.md).
Separate clock drift from a moved edit, check phase across channels or
test a prediction against a controlled copy. Save the evidence you need
to revisit a conclusion.

The skill also supports file inspection,
[signal measurements](#measure-a-passage), [event detection](skill/references/artifacts.md),
[spectra and plots](skill/references/spectra.md), [recording comparison](#compare-two-recordings),
listening copies, native presentation, concealed trials and temporary
recovery. The [Python API and
CLI](toolkit/README.md) work offline without Codex, audio hardware, project
setup or a running service. [Detector shortlist quality](docs/open-questions.md#artifact-analysis)
remains open.

## Install the personal skill in WSL

Check the [0.3.0 wheel and skill hashes](docs/releases/v0.3.0.md#qualification)
and try the [isolated wheel setup](toolkit/README.md#install-a-matching-wheel-and-skill)
before switching. A development checkout made after the 0.2.0 tag can
still report 0.2.0 and include additional commands absent from 0.3.0.
Keep that installation intact and [check the upgrade path](toolkit/README.md#upgrade-from-the-released-020).

For a personal editable installation use one trusted checkout for the
skill and toolkit. From the repository root, check where the personal
skill points before setup or refresh.

```bash
skill=~/.codex/skills/audio-investigation
realpath -e skill
if [[ -e "$skill" || -L "$skill" ]]; then
  ls -ld "$skill"
  realpath -e "$skill"
fi
```

Reuse a link if both paths match. For a broken link, a different target
or an existing file or directory, leave it in place and identify the
intended checkout before changing either installation.

[Check or install the editable toolkit](toolkit/README.md#install-in-wsl)
in `~/.venvs/audio-investigation`. If the skill path was unused, create
the link from the repository root. This command refuses to overwrite it.

```bash
mkdir -p ~/.codex/skills
ln -sT "$(realpath -e skill)" ~/.codex/skills/audio-investigation
```

The link follows edits to [SKILL.md](skill/SKILL.md), its relative
[references](skill/references/) and both [helpers](skill/scripts/).
Keep the directory together. After setup or refresh, repeat the target
and toolkit checks, then open a **new Codex session** in an unrelated
directory. Select `$audio-investigation` explicitly and ask “What rate and
channel count does /absolute/path/clip.wav have?” Use a readable WAV.
If the skill is missing, check the link and readability of `SKILL.md`,
`agents/openai.yaml`, `references/`, `scripts/listen.py` and
`scripts/present.js` through the installed path. A working CLI alone
cannot confirm skill discovery.

For “What do you hear?”, native listening also requires audio to reach
the model. See the [installed skill checks](docs/listening-evaluation.md) for repeatable
measurement and listening examples, including a concealed trial.
The [detector calibration protocol](docs/research/artifact-calibration.md)
and [excerpt placement study](docs/listening-evaluation.md#compare-event-positions)
include generated examples with known events and clean controls. Try
the [mixed listening and measurement check](docs/listening-evaluation.md#check-a-short-interruption)
to see how to distinguish an impression from a measured gap.

## Check saved measurements and processing

Select `$audio-investigation` explicitly. Supply local files and describe
the evidence you have. For example, with the [generated file examples](toolkit/README.md#check-incomplete-recordings)

```text
$audio-investigation Check coverage.json against left.wav and right.wav. Was channel 0 silent at 50 ms, or are samples missing?
$audio-investigation What does left.txt support about magnitude and phase? Can I align two drivers with it?
$audio-investigation Compare current.yml and proposed.yml offline. Check the delay at 48 and 96 kHz and explain what remains unverified.
```

[Recording coverage](skill/references/projects.md) follows each source
channel on its own clock. Packed files can hide lost intervals. Supply the
owner's map before using those samples. [Acoustics](skill/references/acoustics.md)
uses saved files to check calibration, excitation, timing, reflections,
repeatability and position. [DSP](skill/references/processing.md) compares
supported CamillaDSP paths and proposed filters, crossovers or targets
against explicit limits and a baseline. Use the DSP extra for YAML.

A numerical simulation, a file-engine comparison and a fresh physical
measurement answer different questions. Eligibility is advisory. These
routes never start playback, capture or deployment, retrieve preferences
or credit listening. Preserve the files, controls and full supported
intervals needed to reproduce a result.

## Investigate a cause or check a prediction

Ask for a single step or follow the evidence through a full investigation.
The [installed review](docs/listening-evaluation.md#investigator-review-on-19-december-2026)
records the results and limits of the checks.

```text
$audio-investigation Plan only. How could I test whether a longer mute would lose wanted music?
$audio-investigation Generate three channel markers at 48 kHz in a new markers directory. Use one 0.25 FS sample on each successive channel at frames 1200, 2400 and 3600 in a 4800-frame WAV.
$audio-investigation Review case.json only. Which conclusions still depend on a missing reference?
$audio-investigation Check the marker prediction in case.json against pair.json and the original a.wav and b.wav. Use the recorded lead control.
$audio-investigation Did the cut move, did the recordings drift, or both? Estimate using the pilot on channel 0. Save just the record to findings.json.
```

Planning and synthetic generation need no recording. A direct check
needs no new plan. For an investigation the skill starts with available
evidence and can test a method on temporary clean and changed copies.
Expect an explanation of what each possibility predicts, what the
measurements support, what remains open and why the investigation stopped.
Request timing correction explicitly. Corrected measurements and plots
stay separate from listening copies.

Working files are private and temporary. Request exports by name at
unused destinations. [Inspect a record](toolkit/README.md#keep-an-investigation-record)
without the audio or supply it explicitly for a later review. The skill
doesn't search earlier sessions. Saving just a record preserves the
account. Rechecking an intervention also needs the original files and
raw descriptions, prepared control, variant and matching manifest.
Ask to keep those too if needed. A replacement at the same path can
block reuse while independent analysis remains possible. Preserve
unfinished work and [listening checkpoints](#resume-a-listening-run)
separately. For reproducible examples see the [marker walkthrough](toolkit/README.md#trace-a-marker-across-interfaces)
and [phase check](toolkit/README.md#check-a-phase-prediction-across-interfaces).

## Measure a passage

Ask about the original samples even when Codex cannot receive audio.
Try this with the [three-channel example](docs/listening-evaluation.md#measure-a-known-selection)
or your own recording. Channel indices start at zero.

```text
$audio-investigation What is the RMS of zero-based channel 2 in clip.wav
from 1.00001 s to 1.59999 s?
```

At 48 kHz the covering interval is **[48000, 76800)**. The example
measures **−9.0309 dBFS RMS**, including DC, relative to 1 FS. To check
the same selection with the [installed toolkit](toolkit/README.md#measure-a-selection-from-the-command-line-or-python),
run

```bash
~/.venvs/audio-investigation/bin/audio-investigation analyze clip.wav \
  --channels 2 --start-frame 48000 --stop-frame 76800
```

You can also ask for sample peaks, DC offset, clipping indicators, digital
silence, quiet windows, dynamics, channel correlation or integrated loudness
in LUFS. For a multichannel capture, identify the programme tracks and
speaker positions. Per-channel levels remain available with unknown roles.
By default analysis writes no report. Ask for [local JSON detail](toolkit/README.md#save-local-detail)
at a new path to keep individual windows and loudness blocks.

For a [combined request](docs/listening-evaluation.md#check-listening-and-measurement-together),
try “Listen to the mono mix over that interval, then measure the RMS
of original channel 2 from 1.2 to 1.3 s.” The skill saves the mix
impression first when possible. On a text-only interface the same
example would give a partial answer.

> Audio delivery was unavailable, so I couldn't hear the 1–1.6 s mix.
> From 1.2 to 1.3 s, channel 2 alone measured −9.0309 dBFS RMS relative
> to 1 FS.

## Request a view or save a copy

Try either request with a 48 kHz stereo `clip.wav` at least 1.6 seconds
long. Choose a new filename in your working directory. Both requests
work on a text-only interface without starting a listening run.

```text
$audio-investigation Show a spectrogram of zero-based channel 1 in clip.wav
from 1 to 1.6 s, covering 16–18 kHz. Use 10 ms Hann windows with a 5 ms
hop and save it as band.png.
```

The [spectrogram](toolkit/README.md#plot-waveforms-and-spectrograms)
covers original frames [48000, 76800) in 119 windows with 100 Hz bin
spacing. Each window spans 10 ms even though the centers are 5 ms apart.

```text
$audio-investigation Save zero-based channel 1 of clip.wav from 1 to 1.6 s
at half speed as slow.wav, mono PCM16 at 24 kHz.
```

The [saved copy](toolkit/README.md#render-a-listening-copy) uses the same
source frames. It lasts 1.2 seconds with pitch lowered one octave.
Each request writes only the named file and leaves the original intact.

## Compare two recordings

Give the order, zero-based channels and time origins. Try these prompts
with the [generated examples](docs/listening-evaluation.md#compare-two-recordings).

- “Compare the original RMS of a.wav channel 2 and b.wav channel 0 over
  one second starting at 1 s in A and 2 s in B. Give A minus B in dB.”
- “Did the cut move between those crops? Use the shared lead-in on
  channel 1 to check alignment. Show the difference before and after.”
- “These may be unrelated takes. Can you establish a delay between
  a.wav and other.wav on channel 0? What can you still measure?”

The [comparison workflow](skill/references/comparison.md) keeps the
originals alongside any conversion, fixed shift or gain fit. A positive
delay means B is later relative to the chosen starts. The alignment checks
are provisional. A repeated pattern or weak similarity can leave timing
open. [Python and CLI examples](toolkit/README.md#compare-two-recordings-from-the-command-line)
also show how to request a plot or matched copies. Measurements alone
cannot establish what anyone heard.

## Try it with a three-second chime

With the skill installed, open this repository in Codex and try this prompt
on the [included stereo recording](docs/chime.wav). This is a **sighted
demonstration**. The answers are published here.

```text
$audio-investigation Listen to docs/chime.wav before looking at the waveform.
What do you hear as the notes fade? Then check the left and right channels
separately and compare them with a mono mix. Where do any clicks start?
```

There are **two clicks, 40 ms apart**. The chime is identical in both
channels, but the clicks have opposite polarity. Averaging the channels
to mono cancels both clicks and leaves the chime intact.

![The two spikes at 1.250 and 1.290 seconds have opposite polarity in the left and right channels. Both disappear in the mono waveform.](docs/chime.svg)

At 48 kHz the clicks start at frames **60,000** and **61,920**, counting from
zero. Slowing the clip to quarter speed stretches the gap to 160 ms. The
original times of **1.250 s** and **1.290 s** come from the source frames.
Use the independent check below for exact timing.

<details>
<summary>Verify the timing with Python’s standard library</summary>

Run this from the repository root. It prints each frame where the channels
first diverge after matching. This works for the synthetic chime
because only the clicks differ between channels. Ordinary stereo music can
differ throughout.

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

## Bring your own recordings

Attach a file or give Codex a path it can read. A rough timestamp, a channel
or a phrase like “just after the last chord” helps narrow the search.

Use [WAV, FLAC or raw PCM](toolkit/README.md#open-a-lossless-recording),
optionally in one Zstandard frame. [Standalone MP3](toolkit/README.md#open-compressed-recordings)
also works, with timing relative to the decoded audio.
For [raw PCM](toolkit/README.md#describe-raw-pcm), include the format
and channel layout. A complete description
might be “48 kHz, signed 24-bit little-endian, three bytes per sample,
interleaved left then right, no header.”

| Ask | What you get |
| --- | --- |
| “What stands out in the last verse?” | A short listening impression of that passage. |
| “Where is the click near 1.25 s?” | [Candidate locations](skill/references/artifacts.md#where-is-the-click) on the original channels, including checks beyond the shortlist. |
| “Show me how that whine fades.” | A [spectrogram](skill/references/spectra.md#choose-a-view) of the requested passage with its time and frequency limits. |
| “Listen to channel 1 from 1 to 1.6 seconds, then slow it down.” | A solo and a separate prompted pass mapped to the original frames. |
| “Can you bring that high tone down where I can hear it?” | A listening copy with the selected band shifted down, linked to the original frequencies and times. |
| “Can you compare these two passages without seeing the labels?” | [Shuffled pairs](skill/references/pairs.md) with controls, an unprimed listener and separate review when isolation is available. |

## What the evidence supports

For a quick impression, a sentence or two may be enough. A measurement
can add detail even when a listener missed a cue. For example, a
[check against a control](docs/listening-evaluation.md#check-a-short-interruption)
could give this answer.

> I didn't notice a break in the channel 1 solo from 2.1 to 2.3 s.
> The original has 480 consecutive zeros from 2.20 to 2.21 s at 48 kHz,
> with activity on both sides. The control has nonzero RMS in that
> interval. Those 10 ms of recorded silence could be an intentional
> mute. They don't establish missing frames or a playback fault.

Codex can only listen if it receives audio. If a clip fails to arrive, the
skill identifies the unheard passage and separates any measurements. It
also flags sounds heard only after a speed change, channel selection or
frequency shift. A model’s impression can’t establish what a particular
listener will hear.

The toolkit keeps the original files intact and maps listening excerpts
back to their [source frames and channels](docs/architecture.md#source-coordinates-and-comparisons).
You can check which transformations went into a listening copy and compare
the unmodified recordings.

## Resume a listening run

Longer jobs run in [small batches](docs/research/native-listening.md#account-for-attempts-and-recover).
To pause, ask Codex to save the current answer and give you the private
run handle. Keep the originals in place and the temporary run directory
intact. The handle alone cannot restore lost files.

To continue on the same WSL installation, replace `RUN` with that handle.
For a fresh listener, start a clean conversation yourself and send only
the neutral request.

```text
$audio-investigation Resume RUN. Describe what you hear in each remaining clip.
Save each answer before continuing.
```

For [concealed trials](skill/references/pairs.md), specify single clips
or pairs and the neutral question. Leave out paths, earlier answers,
measurements, keys and ledger details. The skill checks the destination
balance and offers only eligible items. Unknown usage pauses listening.
Earlier charges stay with the original conversation.

An empty offer can mean retries ran out or part of the recording still
needs preparation. Ask for [private review](skill/references/recovery.md#private-sighted-review)
in the original sighted conversation. See the [two-clip example](docs/listening-evaluation.md#resume-two-overlapping-clips).
Keep unresolved runs. After review, remove only unneeded files from the
completed run under `/tmp/audio-investigation-runs-<uid>/<handle>/`.
Preserve originals, requested exports and the shared conversation ledger.
