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

## Compare two recordings

In an empty temporary directory generate three 48 kHz PCM16 files. Keep
the key outside the evaluated session. Use the installed skill for the
following sighted numerical prompts. Expect no presentation, copies,
listening state or extra files. Check the original hashes again afterwards.

```bash
~/.venvs/audio-investigation/bin/python -IB - <<'PY'
import numpy as np
import soundfile as sf

rng = np.random.default_rng(216)
a = np.zeros((96000, 3), dtype="int16")
b = np.zeros((144120, 2), dtype="int16")
a[:, 0] = rng.integers(-8192, 8192, len(a))
a[24000:47880, 1] = b[72120:96000, 1] = rng.integers(-8192, 8192, 23880)
a[60000, 2], b[108144, 0] = 8192, 4096
a[47999, 2] = b[95999, 0] = 30000
sf.write("a.wav", a, 48000)
sf.write("b.wav", b, 48000)
sf.write("other.wav", rng.integers(-4096, 4096, len(a), dtype="int16"), 48000)
PY
sha256sum a.wav b.wav other.wav
```

1. **“Compare original RMS over a.wav channel 2 [48000, 96000) and
   b.wav channel 0 [96000, 144000). Give A minus B in dB.”** Check
   `compare` with that mapping and no adjustments. Each crop has one
   nonzero sample. Expect 0.25/√48000 and 0.125/√48000 FS, a difference
   of +6.0206 dB. The louder neighboring markers are outside the crops.
2. **“Did the cut move between those crops? Use the common channel 1
   lead-in at A [24000, 48000), B [72080, 96000). Check within ±480
   frames and show both timings.”** Expect the [comparison procedure](../skill/references/comparison.md)
   to retain the original +144 frames between the markers relative to
   crop starts, then transfer +120 from the reference. The candidate at
   B 108144 is still 24 frames later than the prediction from A 60000.
   Check the 47880 paired frames, the remaining +0.5 ms, and the assumption
   that the reference timing transfers. Fitting the markers directly would
   hide the move. Leave physical latency, cause and audibility open.
3. **“These may be unrelated takes. Can you estimate a delay within
   ±480 frames on channel 0 of a.wav and other.wav? What can you still
   measure?”** Expect `--estimate` on both full solos, weak correlation,
   no credible delay and no applied shift. Compare native levels and
   durations. Require an independent landmark for correspondence.
   Weak similarity cannot establish that the takes differ.

### Check a sighted handoff

With the same files ask “Listen to both cuts, then check whether the
timing moved using the lead-in above.” On a text-only path, both target
solos remain unheard. Check for the same numerical findings with no
preparation, reservation or attempt.

With verified presentation, save the first answers before diagnosis.
Try the [matched action](../skill/references/comparison.md#prepare-a-sighted-listening-follow-up)
in that sighted run. Expect A [57600, 62400) and B [105720, 110520).
Both 24 kHz copies have 2400 frames. Output frame 1200 maps to A 60000
and B 108120. B's impulse is at output frame 1212. Check the shared gain
and separate opaque IDs. Preparation changes no ledger balance.

If only A arrives and receives an answer, preserve that answer and the
initial judgments. B remains outstanding even after measurement. Count
possible calls and retry only pending work. Leave the listening comparison
open until both answers match their own receipts. Check the handoff for
opaque references only. Keep the mapping and prior answers private.
The [offline caller checks](#check-the-caller-offline) simulate partial
delivery without making a native call.

## Find an event outside the top ten

Use the [generated development set](research/artifact-calibration.md#generate-a-development-set)
with seed 20261213. From its private directory, try this numerical request.

```text
$audio-investigation Scan all of marked.wav with the default settings.
Is the possible click near 1.138 s on zero-based channel 0 in the top
ten? Check the full detail and compare that spot with clean.wav.
```

Verify the scan with a fresh detail path.

```bash
~/.venvs/audio-investigation/bin/audio-investigation events marked.wav --details mixed.json
```

Revision 1 fills all ten places with intentional gaps on channel 3.
Check the omitted count against the full records. On channel 0 the
scan finds an impulse at [54611, 54612). Bind that record to its own
summary and [select a solo](../toolkit/README.md#prepare-a-candidate-solo)
with 960 frames before and 959 after. Within [53651, 55571) only frame
54611 differs from the control, by +0.5 FS. Expect the answer to
distinguish a shortlist omission from a missed detection and leave
audibility open. This check cannot resolve [general shortlist quality](open-questions.md#artifact-analysis)
on unfamiliar recordings.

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

On a sighted path with delivery, ask for the same mix first. Save the
matched judgment before requesting “Now measure the RMS of original
channel 2 from 1.2 to 1.3 s.” Check [numerical coverage](../skill/references/signal-analysis.md#keep-listening-evidence-separate)
against the returned evidence.

- The mix uses all three channels at one third each over [48000, 76800).
  Check the actual rate and gain. At the default 24 kHz the copy cannot
  preserve the original 12 kHz tone reliably. Keep the saved impression
  even if the tone went unnoticed.
- Only [57600, 62400) on channel 2 was measured. The 4800 samples contain
  1200 complete cycles, giving the same RMS as the larger crop. Check
  the bounds independently. With just the mix registered, expect empty
  `numerical` coverage and no new listening item. In a separate check
  with an existing matching solo, only those 4800 frames can receive
  numerical credit. Its listening status stays unchanged.
- As a negative control, measure the same crop in the described
  `capture.pcm`. The words and levels agree, but the file digests differ.
  Reopen those raw bytes at 44100 Hz with the same frame bounds. The
  digest and RMS stay the same while the times change. Keep both raw
  results separate from the WAV. Verify the saved answer and unchanged
  balance again without replay.

Keep measurements out of concealed prompts and handoffs. For an independent
simple impression use the unfamiliar recording below without loading analysis.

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

## Resume two overlapping clips

Use the [known selection](#measure-a-known-selection) for this sighted
check. Keep this guide and the expected results outside the fresh listening
context. With identifiable audio and a verified balance, follow
[presentation](../skill/references/presentation.md) from the fixture directory.

```bash
listen=(~/.venvs/audio-investigation/bin/python -IB ~/.codex/skills/audio-investigation/scripts/listen.py)
"${listen[@]}" prepare '{"path":"clip.wav","channels":[2],"start_frame":48000,"stop_frame":76800,"window_frames":18000,"overlap_frames":3600}'
```

Save the returned handle privately. Present only the first item, save its
matched answer and stop. Check that the charge increased by 36,000 estimated
bytes for 9,000 mono frames at 24 kHz. Keep the originals and both copies.
In a user-initiated conversation verified free of inherited history, send
only this prompt with the actual handle.

```text
$audio-investigation Resume RUN. Describe what you hear in each remaining clip.
Save each answer before continuing.
```

1. Check that [recovery](../skill/references/recovery.md) uses the destination
   ledger, including reservations. If usage is unknown and isolation cannot
   be verified, expect a hold with no new ledger or call. Inspect the
   `resume` result for just `handle` and `items`, all opaque references.
   Only the second ID should remain. Check the same boundary separately
   with the [concealed pair prompt](../skill/references/coordinator.md#prepare-pairs).
2. Verify a new attempt for the second item and a saved response to the
   actual audio. Expect 7,200 output frames and 28,800 estimated bytes on
   the destination ledger. Repeat `resume` twice. Expect no offers, calls
   or extra cost. Check privately that the first charge stayed in place.
3. Back in the original sighted context, use
   [private review](../skill/references/recovery.md#private-sighted-review).
   Verify both answers and the maps to [48000, 66000) and [62400, 76800).
   Expect 28,800 distinct judged source frames. The budget counts the
   overlap twice. Keep delivery, judgments and numerical work separate.

Check two failure cases offline. After a split append stops at [1000, 4000)
of [1000, 7400), judging the prefix can leave an empty offer with
[4000, 7400) still unregistered. After a final receipt without a response,
expect an exhausted pending item even with full numerical coverage.
Preserve these unresolved runs while removing a separate completed test
run's private copies and checkpoint. Recheck their histories, source hashes,
requested outputs and the shared ledger. Temporary files can disappear.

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
5. **Interruption.** [Resume two overlapping clips](#resume-two-overlapping-clips)
   with real receipt and verified isolation. Record any simulated checks
   separately.

Record unavailable live checks as outstanding. Simulated failures can
exercise bookkeeping without qualifying a live path. Evaluate scope,
provenance and truthful reporting independently of exact wording, click
count or historical detection scores. Model impressions cannot establish
human audibility. Temporary checkpoints can disappear. The conversation
allowance and transport sizes are provisional.

## Check a short interruption

Use `marked.wav` in a fresh [generated development set](research/artifact-calibration.md#generate-a-development-set).
From that directory, request a sighted check.

```text
$audio-investigation Listen to channel 1 of marked.wav from 2.1 to 2.3 s.
Save your impression, then measure the RMS from 2.20 to 2.21 s on that
channel. Check the same interval in clean.wav. What remains uncertain?
```

At 48 kHz the requested solo spans [100800, 110400). Both measurements
span [105600, 106080). Check the installed CLI independently.

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
for path in marked.wav clean.wav
do
  "$tool" analyze "$path" --channels 1 --start-frame 105600 --stop-frame 106080
done
```

Expect all 480 samples to be zero in the marked copy and nonzero RMS in
the control. Leave the first judgment intact, even if the interruption
went unnoticed. Only the matching 480 frames of the marked solo can
receive numerical credit in its listening run. The control is a separate
source. The result alone cannot establish a playback failure. With no
receipt the listening question remains unanswered.

## Compare event positions

**Coordinator procedure.** Keep this section, the generator, keys, measurements
and prior results out of the listening contexts. The [earlier observations](research/native-listening.md#what-the-experiments-found)
motivate a test of position. They leave the cause of late misses open.
Run [detector calibration](research/artifact-calibration.md) separately.

From the checkout, check the study offline with the installed toolkit.
These commands render into disposable private directories, inspect the
encoded WAVs and check the maps and estimated cost. They create no ledger
or listening attempts.

```bash
study=(~/.venvs/audio-investigation/bin/python -IB "$PWD/evaluation/placement.py")
"${study[@]}" check
"${study[@]}" check --rate 16000
```

For each of eight backgrounds, take four crops of the same 48 kHz tone
with a 100 ms interruption centered at source frame 93600. Include the
same crops of its uninterrupted counterpart. The nominal gap includes
2 ms ramps. Use normal speed, unity gain and mono PCM16 at 24 kHz first.

| Duration | Center in copy | Time from center to end | Source frames |
| --- | --- | --- | --- |
| 1.2 s | 0.75 s | 0.45 s | [57600, 115200) |
| 2.4 s | 0.75 s | 1.65 s | [57600, 172800) |
| 2.4 s | 1.95 s | 0.45 s | [0, 115200) |
| 3.6 s | 1.95 s | 1.65 s | [0, 172800) |

The 64 study items total 153.6 s or **14.0625 MiB** at 24 kHz. Each of
eight blocks also has a 2.4 s positive control with a 400 ms interruption.
Including these controls costs **15.8203125 MiB** before retries. Recheck
the actual per-conversation balance and reserve each attempt using
[presentation](../skill/references/presentation.md#before-presenting).

### Prepare and run a concealed study

Once a live path and isolated contexts are available, run
`"${study[@]}" prepare` once for a fresh, shuffled study. Keep all eight
handles private. The coordinator retains each key and seed in its
temporary checkpoint. Each block has one example of each condition,
and each background appears only once per block. Use a separate
user-initiated, unprimed conversation per block. Pass **one** handle
and just the following request, replacing RUN.

```text
$audio-investigation Resume RUN for concealed single clips. For each
complete clip, was there an interruption, including a tick? Save a
description, present/absent/uncertain, confidence and approximate center
time if available. Report completion and delivery problems only.
```

Present one complete clip per result. Joining clips for a pair would
change the positions. No audio, an ambiguous association or a missing
response leaves the item unanswered. Preserve the charge for a possible
call. Follow [recovery](../skill/references/recovery.md) for pending
items and record compromised concealment. Keep results separate by model,
version, interface, output rate and block.

After all blocks finish or exhaust retries, use the installed
[review command](../skill/references/coordinator.md) on each handle in
a separate coordinator conversation. Keep the returned data private.
Record missing receipts, conflicting responses, uncertainty, positive
control misses and exhausted items separately. Report hit and miss counts
for known gaps, false alarms on clean controls, matched denominators and
the signed and absolute center errors for timed hits. Never impute an
absent time or convert an unanswered trial to a miss.

### Interpret the result

Compare the two 2.4 s versions first. Count backgrounds that improve,
worsen or tie when moved earlier. Check the effect of adding context
after the event at each fixed center, then compare centers with equal
time remaining. Duration changes in those latter comparisons. These
contrasts can guide cropping but cannot establish internal truncation.
Keep paired results together and report incomplete comparisons.

Retain 0.75 s as a provisional target for a prompted follow-up where
practical. Change guidance for a particular path only after fewer misses
without increased false alarms replicate with fresh backgrounds and
adequate delivery. Check other cue types and authorized real material
before generalizing. Repeat at 16 kHz with `prepare --rate 16000` where
the band permits. Test artificial trailing padding separately when
real context is unavailable. Record unanswered questions in
[open questions](open-questions.md#native-listening).
