# ![Audio Investigation](docs/header.png)

**Audio Investigation** is a Codex skill for listening to recordings and
checking what you hear against the original samples. Start with “What do you
hear?” and follow up with “Where exactly does that second tick start?”

The **v0.1** toolkit also runs offline through a Python API and a command-line
interface. You can measure saved files without Codex, audio hardware, project
setup or a running service.

## Try it with a three-second chime

With the skill installed, open this repository in Codex and try this prompt
on the [included stereo recording](docs/chime.wav).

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
skill still reports the original times of **1.250 s** and **1.290 s**.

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

Use **WAV**, **FLAC**, a supported compressed audio file or **raw PCM**.
For raw PCM, include the format and channel layout. A complete description
might be “48 kHz, signed 24-bit little-endian, three bytes per sample,
interleaved left then right, no header.”

| Ask | What you get |
| --- | --- |
| “What stands out in the last verse?” | A short listening impression of that passage. |
| “Is the right channel quieter?” | Per-channel peak and RMS levels, with loudness, DC offset, clipping and silence checks as needed. |
| “Did the sound cut out just before the chorus?” | A check for gaps and abrupt changes, with the affected channels, start times and durations. |
| “Show me that whistle after the snare hit.” | A spectrogram of the decay, with a closer look at ringing, harmonics and background noise. |
| “Can you bring that high tone down where I can hear it?” | A listening copy with the selected band shifted down, linked to the original frequencies and times. |
| “Did the second export fix the click?” | A comparison of both files as supplied and after basic time alignment, including any uncertainty about the offset. |

## What the evidence supports

For a quick impression, a sentence or two may be enough. Here’s how the
skill might report a suspected dropout.

- **Heard** — The music cuts out briefly just before the chorus in the original excerpt.
- **Measured** — Both channels contain 480 consecutive zero samples at 48 kHz. That’s 10 ms of digital silence.
- **Inferred** — The matching gaps suggest a mute affecting both channels.
- **Unresolved** — The recording alone can’t tell us whether the player inserted the silence or it was already in the source.

Codex can only listen if it receives audio. If a clip fails to arrive, the
skill reports that and continues with measurements. It also flags sounds
heard only after a speed change, channel selection or frequency shift. A
model’s impression can’t establish what a particular listener will hear.

The toolkit keeps the original files intact and maps excerpts, plots and
events back to their [source frames and channels](docs/architecture.md#source-coordinates-and-comparisons).
You can check which transformations went into a listening copy and compare
the unmodified recordings even after alignment.

Longer listening jobs run in [small batches](docs/research/native-listening.md#account-for-attempts-and-recover)
with temporary checkpoints. After an interruption the skill can pick up
where it left off and report which passages it heard, which it measured
and which remain unchecked.
