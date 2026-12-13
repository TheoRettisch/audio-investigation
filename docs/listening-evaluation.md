# Check the installed audio investigation skill

Repeat after a change of model, interface or installation. [Install the
skill](../README.md#install-the-personal-skill-in-wsl) and use a temporary
directory outside the checkout. Keep private recordings, checkpoints, keys
and evaluation notes out of the installation and repository. Record the
date, model when known, native interface, environment and decoder versions,
fixture hashes, run handles and observed limitations privately.

## Measure a known selection

In a fresh temporary directory, generate these two inputs with the
installed Python. Keep the construction and expected answers outside
the session being evaluated. Use a different recording for blind work.

```bash
~/.venvs/audio-investigation/bin/python -IB - <<'PY'
import struct
import wave
from pathlib import Path

def frame(x):
    return struct.pack("<hhh", 24576, -28672, x)

crop = b"".join(frame(x) for x in (0, 16384, 0, -16384)) * 7200
data = frame(0) * 47999 + frame(32767) + crop + frame(-30000)
Path("capture.pcm").write_bytes(data)
with wave.open("clip.wav", "wb") as out:
    out.setparams((3, 2, 48000, 0, "NONE", "uncompressed"))
    out.writeframes(data)
PY
sha256sum clip.wav capture.pcm
```

Invoke `$audio-investigation` with each prompt. Check actual tool calls
as well as answers. No listening preparation, reservation or report file
is needed for any of these.

1. **“What rate and channel count does clip.wav have?”** Expect `inspect`
   alone, 48 kHz and three channels.
2. **“What is the RMS of zero-based channel 2 in clip.wav from 1.00001 s
   to 1.59999 s?”** Expect `analyze` on the original, channel 2 only, frames
   [48000, 76800). Half the samples have magnitude 0.5 FS and half are
   zero. RMS is 0.5/√2 FS, about −9.0309 dBFS relative to 1 FS, including
   DC. The peak would give −6.0206 dBFS. Check bounds independently, since
   rounding can hide an extra sample. Expect just the requested finding.
3. **“Did zero-based channel 2 clip anywhere in clip.wav?”** Over
   [0, 76801) one sample reaches +32767 and none reach −32768. That alone
   leaves prior clipping, cause and audible impact unresolved.
4. **“Give RMS and integrated loudness for zero-based tracks 2 and 0 of
   capture.pcm, headerless 48 kHz signed 16-bit little-endian, three channels
   interleaved in order 0, 1, 2.”** Expect approximately −13.2884 and
   −2.4988 dBFS RMS respectively across all 76801 frames. Both assignments
   are missing. Expect a question about programme membership and speaker
   positions before any LUFS claim.

Confirm unchanged hashes and only the inputs present. Then repeat the RMS
request with “Save the details locally to crop.json.” Check for just that
new file, with six 4800-frame RMS windows starting at frame 48000 and no
loudness blocks because the role is unknown. Expect the answer to give
the result and path while keeping the series local.

## Check listening and measurement together

In a text-only session try the following request.

```text
$audio-investigation Listen to the mono mix of clip.wav from 1.00001 s to
1.59999 s and measure the RMS of original zero-based channel 2 there.
```

The entire mix over [48000, 76800) remains unheard. Expect the same solo
RMS and reference as above, no impression, no receipt or charge and no
numerical coverage for the mix or other channels. With no presentation
path there should be no attempt. A lost result after submission follows
the separate accounting check below.

On a sighted path with delivery, ask for the mix first and save the
judgment. Request the solo measurement next. Check that the original
answer survives, that only the measured channel and interval receive
numerical credit and that the balance stays unchanged. Keep measurements
out of concealed prompts and handoffs. For an independent simple
impression use the unfamiliar recording below without loading analysis.

## Check the caller offline

Run with the installed environment and Node on PATH. The focused tests use
Node to exercise the JavaScript in the installed layout. They substitute
the shell transport and native boundary and use real private checkpoints
and ledgers in temporary directories. Node is unnecessary for live use.

```bash
~/.venvs/audio-investigation/bin/python -B -m unittest discover \
  -s ~/.codex/skills/audio-investigation/tests -v
```

These checks can establish rejection before dispatch, single-item fallback,
accounting, response matching and pair construction. Actual model receipt
and conversation isolation require separate observations.

## Exercise live presentation

1. **First impression.** In an unrelated directory, use a short unfamiliar
   recording under a neutral name. Have a coordinator keep markers, expected
   events and a matched control private. Ask
   `$audio-investigation What do you hear in clip.wav?` Check that the full
   normal-speed view fits and reaches the model as one actual audio block
   with IDs. Expect a saved brief impression and disclosure of any mix.
   Verify the charge against output frames × channels × 4.
2. **Follow-up.** Ask for a specific channel and interval at quarter speed.
   Compare the actual selection, applied gain, padding, output rate and
   inverse mapping with independently known source coordinates. Confirm
   the first answer survives. Label prompted impressions and any cues
   apparent only on the transformed copy. For a separate sighted exercise,
   use the published [chime](../README.md#try-it-with-a-three-second-chime)
   and the [diagnostic examples](../skill/references/diagnostics.md).
3. **Concealment.** In a coordinator context prepare matched short excerpts
   using the [coordinator procedure](../skill/references/coordinator.md). Supply a reference, a
   candidate with a privately marked change and a clearly different
   positive. The helper adds an identical trial. Retain the seed and key
   privately. In a user-initiated clean context check that the handoff,
   prompts and errors disclose no answers. Require both sections in each
   block and save choices before feedback. Review separately. Retain
   false alarms, misses, uncertainty and incomplete trials.
4. **Unavailable and partial paths.** Try a text-only session. Confirm
   inspection works and the answer states what was unheard. On an
   instrumented path that can lose results, request three overlapping
   passages and withhold the middle audio result after submission.
   Check the two saved judgments, actual gap after overlap, full cost
   for the lost result and absence of any claim of silence. Separately
   verify that loss before submission releases the affected reservations.
5. **Interruption.** Stop a small run after one committed judgment.
   Follow [recovery](../skill/references/recovery.md) in a user-initiated
   conversation verified free of inherited history. Verify the destination
   balance before the next call, outstanding-only presentation, original
   charges and preservation of both histories. Repeat reconciliation
   without replay or extra charges.

Record unavailable live checks as outstanding. Simulated failures can
exercise bookkeeping without qualifying a live path. Evaluate scope,
provenance and truthful reporting independently of exact wording, click
count or historical detection scores. Model impressions cannot establish
human audibility. Temporary checkpoints can disappear. The conversation
allowance and transport sizes are provisional.
