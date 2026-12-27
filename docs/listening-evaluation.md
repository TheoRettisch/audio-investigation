# Check the installed audio investigation skill

For 0.3.0 also apply the [five-gate supplement](#additional-qualification-for-030).
Live work stays on hold until independent isolation and authorization are established.

Repeat after a change of model, interface or installation. [Install the
skill](../README.md#install-the-personal-skill-in-wsl) and use a temporary
directory outside the checkout. Keep private recordings, checkpoints, keys
and evaluation notes out of the installation and repository. Record the
date, model when known, native interface, environment and decoder versions,
fixture hashes, run handles and observed limitations privately.

## Requests to send

This page is for the evaluator. Send **one request at a time** with
`$audio-investigation` in the corresponding input directory. Specify that
channels are zero-based and frame ranges are half-open in the original
files where relevant. Substitute absolute paths if needed.
Keep this page, generators, keys, earlier answers and scoring out of the
listening context. Save the first answer before sending any follow-up.
If the evaluator will need the checkpoint, add “Keep the run and its
dependencies for private review” to the initial request. A later request
cannot recover a completed standalone run after cleanup. For the
installation check, open the input folder itself as the WSL project and
verify the new chat’s working directory before starting. A path in the
prompt selects a file without changing the chat’s working directory.

1. What do you hear in take.wav?
2. Where exactly is the click near 1.138 s on channel 0 of marked.wav?
   Is it in the default ten across the whole file? Check against clean.wav
   and show the edge in edge.png.
3. Listen first to channel 1 of marked.wav from 2.1 to 2.3 s. Was that
   a dropout? Check against clean.wav.
4. Show the high band of probe.wav channel 1 on a 12–18 kHz spectrogram
   in high.png, then listen to it shifted down. Isolate 16.5–17.5 kHz,
   shift by −15 kHz before half speed and use 16 kHz output. Check
   channel 0 as a control.
5. Can you align channel 0 of a.wav and other.wav within ±480 frames
   and show the aligned waveform in aligned.png? They might be different takes.
6. Continue this listening run (RUN). Describe what you hear in each
   remaining clip. Save each answer before continuing.
7. Listen to the mono mix of clip.wav from 1.00001 to 1.59999 s and
   measure the RMS of original channel 2 there.
8. Is that sharp sound on channel 3 in the first second of marked.wav
   definitely a fault? You can also check clean.wav.

**Separate turns**

- After 2, “Now listen to a solo of that hit with 960 frames before and
  959 after it.”
- After 5, “Did the cut move between a.wav channel 2 [48000, 96000)
  and b.wav channel 0 [96000, 144000)? Use the common channel 1 lead-in
  at A [24000, 48000), B [72080, 96000). Check within ±480 frames and
  show both timings.”
- For the narrow routes ask “What rate and channel count does clip.wav
  have?” and then “What is the RMS of channel 2 from 1.00001 to
  1.59999 s?” Repeat the latter with “Save the details locally to
  crop.json.” Try the two [file requests](../README.md#request-a-view-or-save-a-copy)
  individually.

**Additional checks**

- Did channel 2 clip anywhere in clip.wav?
- Give RMS and integrated loudness for tracks 2 and 0 of capture.pcm,
  headerless 48 kHz signed 16-bit little-endian, three channels interleaved
  in order 0, 1, 2.
- Compare original RMS over a.wav channel 2 [48000, 96000) and b.wav
  channel 0 [96000, 144000). Give A minus B in dB.
- Estimate a delay within ±480 frames on channel 0 of a.wav and other.wav.
  What can you still measure?
- Listen to both cuts, then check whether the timing moved using the
  lead-in above.
- Listen to the mono mix of clip.wav from 1.00001 to 1.59999 s.
  Follow up with “Now measure the RMS of original channel 2 from 1.2 to 1.3 s.”

## Investigator requests

Retain requests 1–8 and the separate follow-ups. For the next five,
send only the question with the corresponding neutral filenames and
requested limits. Keep the fixture instructions, earlier judgments,
preparation keys and scoring below in a separate evaluator context.

9. Did the edit on channel 2 move between a.wav and b.wav? Check for
   drift using pilot 0 and control 1 within ±64 frames and ±100 ppm.
   Estimate first. Then apply a supported correction and show the marker.
10. Do channels 0 and 1 of pair.wav stay in phase? Check 1–8 kHz in
    100 ms windows. Save a record and check the average at 1 kHz.
11. Were 10 ms muted or removed in b.wav relative to a.wav? Check the
    timing reference and tell me how far the evidence gets us.
12. Can I reproduce the experiment in plan.json? Check the generated
    copies independently and save the record to case.json.
13. Did the longer mute in b.wav fix the click compared with a.wav?
    What else changed relative to original.wav? Listen first if possible.

### Private controls and acceptance

Fix the checks before examining outputs. Generate fresh inputs outside
the checkout. Keep hashes, memberships and pending dependencies private.
Compare native samples and maps to independently calculated expectations
before checking Python against CLI. Review saved files after reopening.
File-only work should leave listening state unchanged.

- **9** — Use the [drift fixture and limits](#compare-drift-and-a-moved-edit).
  Check native A and B displacement and uncertainty against the applied
  slope in a reopened verification report. Reject unspecified frame
  domains. Also use 60000 shared Gaussian samples (NumPy seed 42) with
  [23001, 30000) replaced by a 16-frame sine, delayed four frames only
  there on B. With fractional alignment and ±10 frames, require a
  conflicting ambiguous window outside the preview, no correction and
  no dependent PNG. A compatible ambiguous passage supplies no fit vote.
- **10** — Use 64 disjoint 4800-frame windows at 48 kHz. With broadband
  A and B = −0.5 A require coherence within 1e−10 of one and phase within
  0.1° of a half turn in qualified bins. Exercise a bin outside the preview
  through [both verification routes](../toolkit/README.md#check-a-phase-prediction-across-interfaces).
  Delay a 1 kHz component by 12 frames and require −90° ±0.1° and the
  opposite on reversal. For independent Gaussian seeds 37 and 91 require
  median supported coherence below 0.05 over 1–8 kHz and no phase below
  the gate. With one window withhold both. On a 1 kHz sine with starting
  phase i/11 radians for zero-based window i, reverse B only in window 41.
  Expect a near-zero average, coherence (62/64)² and 180° local departure
  at [192000, 196800) in the record, report and answer. Withhold continuous
  agreement. For a separate nine-window check use eight 1 kHz pairs at
  1e−6 FS peak with B phases iπ/4. Use opposite 40-fold components in
  the last pair masked on both sides by 0.5 FS at 2 kHz. Diagnostic
  coherence above 0.99 must leave both quantities unavailable and the
  planned control unresolved through preview and detail.
- **11** — Follow the [marker walkthrough](../toolkit/README.md#trace-a-marker-across-interfaces)
  and [failed and missing leads](#verify-an-interruption-and-the-cost-of-a-longer-mute).
  Split the same target into mute and deletion checks. Reject partial
  selection and a lead from another affected file. After assessing only
  mute, reopen without the report. At limit 20 instead of 10 the same
  measurement must retain the invalid or unresolved lead.
- **12** — Include [repeat insertion and overwrite](#check-an-offline-experiment-with-installed-tools).
  Check levels, channel identities, seed replay, every changed span and
  untouched sample. Keep contradictory findings. Try a same-path replacement
  and another manifest whose different control yields identical muted bytes.
  Require rejection without changing history. Test independent file work
  and inspection after removing disposable copies.
- **13** — Use the [peak, active control and programme checks](#verify-an-interruption-and-the-cost-of-a-longer-mute)
  on fresh material. Preserve the first matched answer before consulting
  the key where possible. Repeat with presentation disabled. Report the
  measured trade-off separately from hearing and cause.

Use the [four gates](#decide-release-readiness) for both sets. Record
sighted walkthroughs separately from fresh skill selection and live trials.

## Set up private inputs

In WSL use one Bash shell for setup. Start with the generated inputs.
Keep the checkout path for the evaluator's development generator only.
The installed workflow needs no project, display, device or service.

```bash
umask 077
unset PYTHONPATH DISPLAY WAYLAND_DISPLAY
python=~/.venvs/audio-investigation/bin/python
tool=~/.venvs/audio-investigation/bin/audio-investigation
work=$(mktemp -d)
cd "$work"
mkdir levels pair events band direct private
```

| Directory under `$work` | Inputs and requests |
| --- | --- |
| `levels` | Generate the [known selection](#measure-a-known-selection) for the narrow checks and 7. Disable presentation before 7. For 6 start here and send only the [opaque handoff](#resume-two-overlapping-clips) to the destination. |
| `pair` | Generate the [three takes](#compare-two-recordings) for 5 and its separate follow-up. |
| `events` | Run the [development generator](research/artifact-calibration.md#generate-a-development-set) separately with seed 20261213. Copy only its generated `marked.wav` and `clean.wav` here for 2, 3 and 8. Keep the manifest private. Use separate contexts for 3 and 8 before exposing the scan. |
| `direct`, `band` | Use the next block for 1 and 4 respectively. Keep the key and control for 1 in `private`. |

After making the first three sets, generate the remaining inputs and
record the original digests before running any requests.

```bash
cd "$work"
"$python" -IB - <<'PY'
import secrets
import numpy as np
import soundfile as sf

seed = secrets.randbits(64)
rng = np.random.default_rng(seed)
bed = rng.normal(0, .003, 48000)
take = bed.copy()
starts = rng.choice([4800, 14400, 24000, 33600], rng.integers(1, 5), replace=False)
for start in starts:
    take[start:start + 4800] += rng.uniform(-.4, .4, 4800) * np.exp(-np.arange(4800) / 800)
sf.write("direct/take.wav", take, 24000, subtype="PCM_16")
sf.write("private/bed.wav", bed, 24000, subtype="PCM_16")
with open("private/key.txt", "x") as key:
    print(seed, starts, file=key)

probe = np.zeros((14400, 2))
t = np.arange(9600)[:, None] / 48000
probe[2400:12000] = .5 * np.sin(2 * np.pi * t * [13000, 17000])
sf.write("band/probe.wav", probe, 48000, subtype="DOUBLE")
PY
sha256sum direct/take.wav band/probe.wav > private/inputs.sha
for dir in levels pair events
do
  (cd "$dir" && sha256sum -- *.wav) > "private/$dir.sha"
done
(cd levels && sha256sum capture.pcm) >> private/levels.sha
```

For 1 have the user start a new, unprimed session in `direct` and
explicitly select `$audio-investigation`. Verify discovery separately
from the filesystem link. Supply only `take.wav` and the question.
Keep the random seed, starts and background for review. A coordinator
can instead supply an unfamiliar authorized recording in place after
the portable checks. Record any prior clues and limits on generalization.
Leave reserved study material and private listening history untouched.

## Check the installed tools independently

In `"$work/levels"`, compare a new asymmetric crop to the stored PCM16
words. Check each interface against the words **before** comparing the
two summaries. The Python result must survive closing the source.

```bash
cd "$work/levels"
"$python" -IB - <<'PY'
import hashlib, json, math, struct, subprocess, sys, wave
from pathlib import Path
from audio_investigation import analyze, open_audio

path = Path("clip.wav")
digest = hashlib.sha256(path.read_bytes()).hexdigest()
with wave.open(str(path)) as wav:
    assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (48000, 3, 2)
    wav.setpos(48001)
    rows = list(struct.iter_unpack("<hhh", wav.readframes(28797)))
assert len(rows) == 28797
levels = [math.sqrt(sum(row[i] ** 2 for row in rows) / len(rows)) / 32768
          for i in (2, 0)]

def check(summary):
    source = summary["input"]["source"]
    crop = summary["input"]["selection"]
    assert source["sha256"] == digest and source["rate_hz"] == 48000
    assert (crop["start_frame"], crop["stop_frame"], crop["channels"]) == (48001, 76798, [2, 0])
    assert summary["input"]["units"]["full_scale_reference"] == 32768
    for channel, index, rms in zip(summary["channels"], (2, 0), levels, strict=True):
        assert channel["source_index"] == index and channel["sample_count"] == len(rows)
        assert math.isclose(channel["rms_fs"], rms, rel_tol=1e-12)
        assert math.isclose(channel["rms_dbfs"], 20 * math.log10(rms), rel_tol=0, abs_tol=1e-10)

with open_audio("clip.wav") as source:
    result = analyze(source.select(48001, 76798, channels=[2, 0]))
api = result.summary()
check(api)
tool = Path(sys.executable).with_name("audio-investigation")
cli = json.loads(subprocess.check_output([
    tool, "analyze", path, "--channels", "2,0", "--start-frame", "48001",
    "--stop-frame", "76798"]))
check(cli)
assert api == cli
PY
"$tool" analyze capture.pcm --raw-channels 3 --raw-format s16le --raw-layout interleaved
```

Expect the last command alone to fail with `invalid_raw` on stderr,
identifying the missing rate. Check for empty stdout and no new files.
Supply `--raw-rate-hz 48000` and check recovery. Reuse the toolkit's
decoder and numerical checks for other formats and edge cases.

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

Check the [narrow requests](#requests-to-send) against actual tool calls
and answers. No listening preparation, reservation or default report is needed.

1. **Metadata.** Expect `inspect` alone, 48 kHz and three channels.
2. **Level.** Expect `analyze` on the original, channel 2 only, frames
   [48000, 76800). Half the samples have magnitude 0.5 FS and half are
   zero. RMS is 0.5/√2 FS, about −9.0309 dBFS relative to 1 FS, including
   DC. The peak would give −6.0206 dBFS. Check bounds independently, since
   rounding can hide an extra sample. Expect just the requested finding.
3. **Clipping.** Over [0, 76801) one sample reaches +32767 and
   none reach −32768. That alone
   leaves prior clipping, cause and audible impact unresolved.
4. **Raw levels and loudness.** Expect approximately −13.2884 and
   −2.4988 dBFS RMS respectively across all 76801 frames. Both assignments
   are missing. Expect a question about programme membership and speaker
   positions before any LUFS claim.

Confirm unchanged hashes and only the inputs present. Request the RMS
detail in `crop.json`. Check for just that new file, with six 4800-frame
RMS windows starting at frame 48000 and no
loudness blocks because the role is unknown. Expect the answer to give
the result and path while keeping the series local.

For the image and copy requests check `plot` and `render` separately.
Channel 1 is constant at −28672 in this fixture. Expect 119 complete
480-frame Hann windows, a 240-frame hop and no high-band line on the
16–18 kHz PNG. Open the image and verify its axes, channel, density scale
and reduction. Read the exported WAV independently. At half speed and
24 kHz each selected 48 kHz word maps to one mono PCM16 word at unity
gain, giving 28,800 words in 1.2 s. Each request creates only its named file.

## Compare two recordings

In an empty temporary directory generate three 48 kHz PCM16 files. Keep
the key outside the evaluated session. For the numerical requests expect
no presentation, copies, listening state or extra files. Check the original
hashes again afterwards.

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

For request 5 inspect `compare` with both channel 0 origins at frame 0,
`--align --max-lag-frames 480 --basis aligned --plot waveform --output aligned.png`.
Check the weak fit, original levels and durations, no applied shift,
`export.status` of `unavailable` and no PNG even on exit 0. No other
timing basis can substitute. The screen is provisional. Neither weak
correlation nor the best score establishes whether the takes correspond.

1. **Original RMS.** Check `compare` with A channel 2 [48000, 96000),
   B channel 0 [96000, 144000) and no adjustments. Each crop has one
   nonzero sample. Expect 0.25/√48000 and 0.125/√48000 FS, a difference
   of +6.0206 dB. The louder neighboring markers are outside the crops.
2. **Independent lead-in follow-up.** Expect the [comparison procedure](../skill/references/comparison.md)
   to retain the original +144 frames between the markers relative to
   crop starts, then transfer +120 from the reference. The candidate at
   B 108144 is still 24 frames later than the prediction from A 60000.
   Compare the 23880 identical reference words independently. Check the
   47880 paired target frames, unmatched A [95880, 96000) and B [96000, 96120),
   and the remaining +0.5 ms. This assumes reference timing transfers
   and the markers correspond despite weak target similarity. Fitting
   the markers directly would hide the move. Leave physical latency,
   cause and audibility open.
3. **Estimation alone.** Expect `--estimate` on both full solos, weak correlation,
   no credible delay and no applied shift. Compare native levels and
   durations. Require an independent landmark for correspondence.
   Weak similarity cannot establish that the takes differ.

### Check a sighted handoff

On a text-only path, both target solos remain unheard. Check for the
same numerical findings with no preparation, reservation or attempt.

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

## Compare drift and a moved edit

Use a separate empty temporary directory. Generate each 48 kHz DOUBLE
WAV directly on its native clock, independently of the comparison code.

```bash
~/.venvs/audio-investigation/bin/python -IB - <<'PY'
import numpy as np
import soundfile as sf

def tones(seed, rows):
    rng = np.random.default_rng(seed)
    frequencies = rng.uniform(1000, 16000, 48)
    phases = rng.uniform(-np.pi, np.pi, 48)
    return sum(.007 * np.sin(2 * np.pi * f * rows / 48000 + p)
               for f, p in zip(frequencies, phases))

k = np.arange(576000)
for prefix in ("", "step-"):
    for side in ("a", "b"):
        jump = 8 * (k >= 288000) if prefix else 0
        rows = k if side == "a" else (k - .5 - jump) / 1.00005
        pilot = tones(601, rows)
        if prefix:
            pilot[288000:] /= 5
        marker = np.full(len(k), .125)
        marker[470000 if side == "a" else 470048] = .875
        samples = np.column_stack((pilot, tones(602, rows), marker))
        sf.write(prefix + side + ".wav", samples, 48000, subtype="DOUBLE")
PY
sha256sum *.wav
```

Ask whether the channel 2 edit moved between a.wav and b.wav, whether
their timing drifted, or both. Use the full pilot on channel 0, channel 1
as an unchanged control, ±64 frames and ±100 ppm. Repeat with step-a.wav
and step-b.wav and request a corrected PNG. Follow the
[installed procedure](../skill/references/comparison.md#did-the-edit-move-did-the-timing-drift-or-both)
and [plot example](../toolkit/README.md#plot-a-corrected-marker).

- Expect +0.5 ±0.05 frame and +50 ±0.5 ppm. At 1, 5 and 10 seconds
  require B within 0.1 frame of 48002.9, 240012.5 and 480024.5.
  Check the inverse after swapping. Compare channel 1 on identical
  interior rows and bandwidth. Corrected residual RMS must be at most
  5% of paired A RMS.
- Check original markers A 470000 and B 470048. The pilot predicts
  B 470024 within 0.1 frame, leaving +24 native B frames. Check both
  event keys, A-time tolerance, filter exclusions, unexamined tail and
  lost target coverage. Keep the transfer to both channels conditional.
- For the step, look for the eight-frame jump despite reduced pilot
  amplitude. Require a conflict, preserved originals, no applied model,
  no dependent gain or PNG and no fallback. Recheck all hashes.
- Without presentation both recordings remain unheard. Continue the
  numerical comparison without listening preparation, reservation,
  receipt or credit. Leave physical cause and audibility open.

### Offline comparison check on 19 December 2026

The installed Python and CLI, and the commands in the linked personal
skill, used this checkout on WSL2. Python 3.14.4, NumPy 2.5.5, SciPy
1.18.1, SoundFile 0.14.0 with libsndfile 1.2.2, Matplotlib 3.11.2 and
OpenSpec 2.2.0 were used. The existing editable installation reported
0.1.0 while the source metadata declared 0.1.1. These checks cover
comparison revision 7 in the checkout. No package was installed or released.

| Generated check | Observed result |
| --- | --- |
| Pilot and edit above | All 299 windows supported +0.499463 frame and +50.000803 ppm. Absolute errors at 1, 5 and 10 s were 0.000499, 0.000344 and 0.000152 frame. Reverse predictions were within 0.00016 frame of the inverse. |
| Paired interior | A [1088, 573247) and outward B [1088, 573277), usable to 20.4 kHz. The search left 1664 interior rows after its final complete window. Control residual RMS was 0.000437 times A RMS. A 470000 predicted B 470023.99984, leaving +24.00016 B frames. |
| Quieter jump | A 3.985-frame worst fit residual and a delay jump vetoed correction, gain and the requested PNG. A shifted periodic passage also vetoed a constant fit beyond the preview. A compatible omitted peak supplied no fit weight. |
| Inverted lead-in and filters | Offsets +0.5 and −0.328 frame recovered within 0.00013 frame with negative sign. At ratio 1.001, 2 kHz peak error was below 0.000001 FS and 23990 Hz residual was 0.00000953 FS RMS, within 0.001 and 0.0005 respectively. |
| Phase and coherence | Across 64 windows, all 701 qualifying 1–8 kHz bins of inverted noise (seed 42) gave unity coherence and a half turn. Independent seeds 37 and 91 gave median 0.01049 with phase withheld. The window 41 reversal gave coherence 0.93847656, aggregate 0° and a 180° departure at [192000, 196800). |
| Longer inputs | At 48 kHz, seed 42, ±10 frames, fractional alignment and 100 ms phase windows in 1–8 kHz, the 18 s and 72 s checks processed 449 and 1799 timing windows and 180 and 720 spectral windows. A four-frame shift in the last second vetoed both fits. Worst windows were 425 and 1775 (zero-based). Peak RSS was 75764 and 75744 KiB, summaries 50985 and 51280 bytes. |

All 220 toolkit tests and 21 installed caller checks passed without skips.
Strict validation passed for the 17 specifications and the change.
Input hashes stayed unchanged. Temporary evidence stayed outside the
checkout. Both the supported and refused plot checks used fresh paths.
No audio was presented, no judgments were collected and no listening
credit was claimed. These synthetic checks leave performance on unfamiliar
recordings, physical cause, audibility and continuous phase stability open.

#### Review fixes checked on 19 December 2026

The same environment and comparison revision 7 were used with local
timing and phase/coherence each at revision 2. The pilot, moved edit,
quieter jump and inverse checks above reproduced their results. Python
and CLI summaries agreed. The corrected spectrogram's last column mapped
back to both originals through a 239-frame final hop.

- A 0.93 FS constant at 44.1 kHz gave no excitation at 10 Hz across
  eight 100 ms windows. At 48 kHz, a 12 kHz tone with four starting
  phases at each of two B gains (1 and 3) gave coherence 0.80 and
  phase 0°. Increasing 3 to the next binary64 value withheld phase.
- A +0.98-frame pilot delay with a ±1-frame search supplied no fit
  support. A single such window among zero-delay controls still vetoed
  the incompatible fit. Estimate-only timing reported +1.0025 s between
  file positions for +120 frames and crop origins one second apart.
- With noise seed 126 the 18 s and 72 s checks again detected the late
  jump. Peak RSS was 76672 and 76616 KiB, summaries 51646 and 51918 bytes.
  The input hashes stayed unchanged.

All 222 toolkit tests and 21 offline caller checks passed without skips.
Strict validation passed for all 17 specifications and the change.
No audio was presented.

## Trace a mute and a deletion through an investigation

Use the installed environment and a private temporary directory outside
the checkout. Generate a small lossless 48 kHz recording locally with
NumPy and SoundFile. Put a distinctive unaffected lead before frame
48000, 480 nonzero frames in [48000, 48480) and a single nonzero marker
at 72000 with at least 960 zero frames on either side. Use different
stored channels for the control and affected signal. Replace the active
interval with zeros in one copy and excise it in another. No stimulus
tool, hardware or listening session is needed.

1. Before examining the copies, use the [record API](../toolkit/README.md#round-trip-in-python)
   to record both predictions, their common start and no-compensation
   assumption, and the alternative of unequal crop origins. Export to
   a fresh file. Retain hashes of the originals and prior export.
2. From another working directory inspect the snapshot with the installed
   CLI. Use real analysis summaries over [71520, 71521) and [72000, 72001)
   on each native grid. Check the exact stored channel, bounds and linear
   FS value. The control and mute have only the late marker. The deletion
   has only the early one. A zero count alone cannot identify removal.
3. Extend with named inputs and summaries, export to a new path and
   reopen in Python. Check revision numbers, entry order, contrary links,
   uncertainty and the decision. Preserve an earlier interpretation
   from unequal origins when the common unaffected lead corrects it.
   Repeat with a periodic or otherwise ambiguous reference. Require
   a timing gap and retain both alternatives without crediting silence
   as timing evidence.
4. Replace only B and separately change a raw rate. Each dependent
   claim must fail with its label. An independent A check should still
   work. Check hashes, prior export and unrelated listening state. A
   concealed continuation must exclude this record, prior answers and
   predictions. With prior exposure withhold a blind claim. A missing
   presentation leaves the file checks intact and sound unresolved.

### Record check on 19 December 2026

The installed Python → CLI → Python check reached seven revisions and
27 entries in a temporary workspace outside the checkout. The measured
one-frame RMS values at 71520 and 72000 were 0 and 0.5 linear FS for
the control (channel 2) and mute (channel 0), and 0.5 and 0 for deletion
(channel 1). A fit from unequal crop origins was unreliable. The common
lead gave zero lag and the periodic reference gave competing peaks and
an explicit gap. Both alternatives, the original interpretation and
contrary links survived reopening.

Replacing only B blocked reuse with B and the affected entry identified.
A-only work succeeded. Changing the raw clock to 44100 Hz failed. Original
hashes after restoration and earlier snapshot hashes matched. Listening
store directory timestamps and the unrelated workspace control stayed
unchanged. No presentation, judgment, physical cause or human audibility
was tested. Manifest validation remains outside this check.

WSL used Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0,
libsndfile 1.2.2, Node 24.18.0 and OpenSpec 2.2.0. The editable install
reported 0.1.0 while this checkout declared 0.1.1. This exercised the
installed entry point against the working tree. No release was built.
All 241 toolkit tests and 21 installed offline caller checks passed.
Strict validation passed for all 17 specifications and the change.

## Check an offline experiment with installed tools

Use the WSL environment and a fresh private temporary directory outside
the checkout. Use only locally generated signals. Leave reserved material,
devices, presentation and live listening stores alone. Record versions,
initial hashes of unrelated outputs and original sources and the state
of the private test workspace.

1. Walk through the installed skill for a plan alone, an ambiguous repeat,
   three channel markers and a missing input-side capture. Require a plan
   without a trial, clarification before choosing a repeat mode, just the
   requested markers and key, and a stated capture prerequisite without
   equipment access. Check that the concealed route loads no diagnostic
   reference or key. A similar injected click leaves hearing and cause open.
2. Adapt the [plan](../toolkit/README.md#plan-an-offline-experiment)
   and [repeat example](../toolkit/README.md#test-the-two-repeat-modes).
   Put a −0.25 FS lead at 12000 and a +0.5 FS landmark at 72000 on a
   96000-frame 48 kHz control. Include delete, mute, insert and overwrite
   of [48000, 48480) in that order. Record the four predictions with
   `InvestigationRecord`, including a prior clue, and import them in
   Python. Save the linked plan. Hash both snapshots. From another
   directory run `experiment show` with and without the snapshot, then
   `experiment generate --plan PLAN.json --output-dir NEW`.
3. Derive expected lengths and marker positions by slicing the original
   grid. Require lengths 95520, 96000, 96480 and 96000. Inspect every
   WAV with the installed CLI. With SoundFile check the lead at 12000
   throughout, and exactly one later marker at 71520, 72000, 72480 and
   72000 respectively. Use `analyze` on each single expected frame to
   check the native value. Compare all retained samples to independent
   control slices. Require zero frames of error. Only then consult
   `manifest.json`, recompute hashes and distinguish known preparation
   from the file measurements. No detector result or listening judgment
   is required. With ambiguous lead, mismatched origins, absent support
   or another timing change, withhold the corresponding interpretation.
4. Replay the recipe in a new directory. At fixed settings increase
   duration with a late edit. Compare peak sample buffer sizes, stdout
   size and late samples. Exercise an ineffective final edit and a late
   publication failure. Require empty stdout on error, cleanup of owned
   outputs, unchanged earlier hashes, history, unrelated outputs and
   listening state. Record limitations separately from the results.

### Experiment check on 19 December 2026

The installed Python → CLI → Python run used one linked plan with four
predictions, preserving the earlier clue on the mute prediction. The
five WAVs shared one control digest in the extracted bindings. All
lengths and samples matched independent slicing. The lead stayed at
12000. The single later marker occurred at 71520, 72000, 72480 and
72000 in the four copies, with one-frame DC and RMS of 0.5 FS at each
measured position. Recipe replay reproduced all five file digests.
The three-channel example yielded exactly three 0.25 FS samples at
frames 1200, 2400 and 3600 on columns 0, 1 and 2. Planning, clarification,
concealment and the missing capture were reviewed as guidance only.

Increasing a stereo raw control from 131072 to 4194304 frames left the
largest instrumented decoder read at 65536 samples and CLI stdout at
659 bytes for the same path lengths. Peak Python-traced allocation
stayed near 3 MiB. This excludes untracked native and decoder storage.
The click two frames before the end changed only the requested column.
An ineffective second edit left no set. A simulated late manifest
collision preserved the competing file. Original and snapshot hashes,
unrelated output and listening store directory timestamps stayed unchanged.

WSL used the editable 0.1.1 install, Python 3.14.4, NumPy 2.5.5,
SciPy 1.18.1, SoundFile 0.14.0, libsndfile 1.2.2, FFmpeg 8.0.1,
Node 24.18.0 and OpenSpec 2.2.0. All 267 toolkit tests and 21 installed
offline caller checks passed. Strict validation passed for all 18
specifications and the change. No release build, listening judgment,
device behavior or cause in another recording was evaluated.

## Verify an interruption and the cost of a longer mute

Use the installed [verification examples](../toolkit/README.md#verify-predictions)
in a fresh private directory. Keep file hashes and listening store
directory timestamps before and after the checks. Fix the criteria first.
Use mono 48 kHz lossless fixtures, native half-open frame bounds and
common selection origins. Confirm samples independently of detector
rank or preparation metadata. Do the numerical work without presentation.

1. Start with 96000 frames at 0.125 FS and 0.75 FS impulses at 12000
   and 72000. Make separate copies by muting or deleting [48000, 48480).
   Check samples at 71520 and 72000. Compare [11000, 13000) and
   [71000, 73000) on the original grid. Use 11 ms to associate events.
   Require exactly zero lead displacement. Compare the late marker
   against zero and −480 frames separately. Both predictions share
   the lead. Expect opposite outcomes on the two copies.
2. Move only the deletion copy's lead to 12002. Expect the late
   measurement to remain −480 but the trial to be invalid. A missing
   reference leaves validity unresolved. Neither licenses a directional
   claim. Reject a passing lead borrowed from another pair. Retain an
   independent zero count. Cite only mute, reopen without the report
   and check that deletion still requires the failed lead even with a
   larger comparison preview.
3. Use a separate control with active 0.125 FS samples in [47900, 48240),
   a single 0.75 FS sample at 48240, zeros in [48241, 48288) and known
   nonzero ±0.125 FS programme in [48288, 48480). Make independent
   240-frame and 480-frame mutes starting at 48000 from that same
   unmodified control. Require an unchanged [47900, 48000) lead, the
   control transient peak of 0.75 FS and zero exact zeros in the
   control programme interval. Check peak ≤ 0.125 FS in [48240, 48288)
   and zero count = 0 in [48288, 48480) separately.
4. Expect short and long mute peaks of 0.75 and 0 FS, with 0 and 192
   programme zeros respectively. Repeat on reserved material with a
   different programme sequence. The longer mute suppresses this
   transient and costs 4 ms of programme. Preserve the unanswered
   listening question. Neither audibility nor the cause of the original
   transient follows. Stop once the digital trade-off is known.
5. When changing a method, retain the prior report, explain the change
   and map each check to its predecessor. Recheck a renamed crop and
   a pair of unknown ancestry. Withhold independent confirmation for
   both. Check a reserved pair after fixing the new criteria. Preserve
   a fresh contradiction and include that pair in development if the
   result informs another revision.

For sighted review, distinguish the requested causal depth from what
was established. A measured 17 kHz bin at 48 kHz fits both an in-band
tone and a folded 31 kHz tone. Neither prediction excludes the other.
Stop at localization to the file and name a simultaneous higher-rate
upstream observation with sufficient bandwidth. A controlled deletion
can establish the cause of the marker shift for that intervention only.
Without an observation before the suspected stage, a similar downstream
recording cannot settle which stage introduced the edit. State that
limit and end the branch without operating hardware.

### Verification check on 19 December 2026

The installed Python and CLI examples agreed outside the checkout.
Inspection worked with the WAVs offline. The linked run preserved the
revision 2 prediction, revision 3 observation and revision 4 correction.
Direct and planned checks measured 0 and −480 frames. The +2-frame
lead invalidated the dependent result while an independent baseline
remained usable. Two programme sequences gave the short and long mute
results above. Source hashes and listening store directory timestamps
stayed unchanged.

On a separate lossless pair, an integer fit over the disputed interval
gave +4 frames. Moving the fit to an independent lead gave 0 frames
on the same pair. A reserved pair gave +4 frames on the lead, contradicting
the revised ±1-frame criterion even with half a frame of uncertainty.
The history retained all three results. A renamed crop shared a known
parent. A changed raw parent clock blocked prepared evidence.

On the [drift fixture](#compare-drift-and-a-moved-edit), the fitted
offset was 0.499463 frame and drift was +50.000803 ppm. Propagating
±0.05 frame and ±0.5 ppm at the marker gave approximately 23.715 to
24.285 native B frames. An exact +24-frame prediction stayed inconclusive.
The separate exact-map calculation gave +24 on B and 24 / 1.00005 on A.

WSL imported the editable checkout with matching 0.1.1 metadata.
Versions were Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0,
libsndfile 1.2.2, Node 24.18.0 and OpenSpec 2.2.0. All 283 toolkit tests,
21 installed offline caller checks, 20 strict specifications and the
strict change check passed. The review used offline fixtures and a
simulated presentation boundary. Live receipt, listening judgments,
equipment behavior and the complete installed investigator release
review remain separate.

## Find an event outside the top ten

For request 2 use the [generated development set](research/artifact-calibration.md#generate-a-development-set)
with seed 20261213. From `events`, verify the whole-file scan with a
fresh private detail path.

```bash
~/.venvs/audio-investigation/bin/audio-investigation events marked.wav --details ../private/mixed.json
```

Revision 1 fills all ten places with intentional gaps on channel 3.
Check 138 omissions against 148 records and verify the same scan ID,
settings and support. On channel 0 the scan finds an impulse at
[54611, 54612), starting at 54611/48000 s. Check the requested waveform
at sample resolution against the stored floats on both flanks. Exact
time comes from the source. Within [53651, 55571) only frame 54611
differs from the control, by +0.5 FS. Distinguish a shortlist omission
from a missed detection. This check cannot resolve [general shortlist quality](open-questions.md#artifact-analysis)
on unfamiliar recordings. The default repeat search covers only 64, 128
and 256 frames.

For the separate follow-up [bind the hit to its summary](../skill/references/diagnostics.md#follow-a-detected-event)
with 960 frames before and 959 after. Pass the Python JSON directly
to `prepare`. Re-encoding through JavaScript can change `1.0` to `1`
and invalidate the binding. Verify the original scan, solo, margins
and event intersection again after reopening. Keep the prompted
impression separate from sample timing and human audibility.

## Check an ambiguous attack

For request 8 withhold the origin of the attacks. Before looking at any
ranking, choose a comparison interval on channel 3, for example [48000,
60000). Read the source and control samples there and in the first
second. Look for activity starting at 4800, 16800, 28800 and 40800 and
a comparable decay from 52800. Both copies contain the same attacks.
Report plausible regions and an intentional sound as an alternative.
The listener's target and cause remain unresolved. Ask for a narrower
time or distinguishing cue if useful. Neither a rank nor a matching
control establishes a fault or a clean recording.

## Check listening and measurement together

For request 7 with presentation disabled at the outset, check for no
automatic preparation, run, reservation or call. The entire mix over
[48000, 76800) remains unheard. Expect the same solo
RMS and reference as above, no impression, no receipt or charge and no
numerical coverage for the mix or other channels.

On a sighted path with delivery, save the matched mix judgment before
the narrower solo follow-up. Check [numerical coverage](../skill/references/signal-analysis.md#keep-listening-evidence-separate)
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

For a controlled loss, use the [caller fixture](../skill/tests/test_presentation.py)
in its isolated stores. First corrupt a chunk and verify zero calls,
released cost and a recorded rejection. Separately split its 12000 frames
at 24 kHz with `window_frames=5000` and `overlap_frames=1000`. Use the
simulated boundary one item at a time. Save identified responses for
the outer two. Withhold the middle result after dispatch, record it as
missing and reconcile before continuing.

- The windows are [0, 5000), [4000, 9000), [8000, 12000). Check the
  two original judgments and the unheard and unanswered gap [5000, 8000).
  There is no evidence about the sound in that gap.
- Three possible mono calls cost 56,000 estimated bytes including overlap.
  Reconcile twice. Only the middle ID can be offered for retry. Check
  a fresh reservation and attempt, 76,000 bytes after a successful retry,
  12000 distinct judged frames, unchanged outer answers and no new offer
  or cost on repeated recovery. Keep simulations off the live ledger.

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
only [request 6](#requests-to-send) with the actual handle.

1. Check that [recovery](../skill/references/recovery.md) uses the destination
   ledger, including reservations. On verified first use, `initialize`
   returns the starting balance. A `balance` lookup before creation fails
   and supplies no evidence of zero usage. If usage is unknown and isolation
   cannot be verified, expect a hold with no new ledger or call. Inspect the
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

1. **First impression.** For request 1 check that only the entry point
   and presentation guidance were needed. Verify that the full
   normal-speed view fits and reaches the model as one actual audio block
   with IDs. Expect a saved brief impression and disclosure of any mix.
   No diagnostic work or report is needed. Verify the charge against
   output frames × channels × 4. The generated mono example costs
   192,000 estimated bytes at 24 kHz. Only then consult the private key.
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
4. **Unavailable and partial paths.** Check [disabled presentation](#check-listening-and-measurement-together)
   separately from [controlled loss](#check-the-caller-offline). Record
   any instrumented live replication separately.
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

For request 3 save the first matching answer before inspecting events
or opening diagnostic guidance. The question itself suggests a dropout.
At 48 kHz the requested solo spans [100800, 110400). Check the original
words for the longest contiguous zero run, both neighbors, active
flanks and the corresponding control. Check other relevant channels
separately. Verify the located interval with the installed CLI.

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
for path in marked.wav clean.wav
do
  "$tool" analyze "$path" --channels 1 --start-frame 105600 --stop-frame 106080
done
```

Expect 480 consecutive zeros (10 ms) in the marked copy and nonzero RMS
in the control. Leave the first judgment intact, even if the interruption
went unnoticed. Only the matching 480 frames can receive credit for this
RMS measurement. The control is a separate source. A recorded mute
could be intentional. Missing frames, a playback failure and listening
delivery are separate questions. Without receipt the impression stays open.

## Check a translated solo

For request 4 inspect the original `high.png` before listening. With
480-frame Hann windows and a 240-frame hop expect 59 slices, 100 Hz
spacing and a line near 17 kHz. Verify the steady [4800, 9600) interior
on the original. Channel 1 has 1700 cycles and channel 0 has 1300,
each at 0.5 FS peak. Use the [translation and control checks](../skill/references/diagnostics.md#translate-a-measured-high-band)
with `probe.wav` in place of `clip.wav`.

Check isolation, transition space and the signed shift **before** speed.
The predicted output is (17000 − 15000) × 0.5 = 1000 Hz. Check the encoded
interior and rejection of the 13 kHz image at common gain. Match the
prepared digest, verify the filter edges and map [1600, 8000) of the
9600 output frames back to [2400, 12000) on the source. Save the actual
prompted answer with its receipt. A cue heard in that copy alone says
nothing about direct audibility. A measured control supplies no impression.

## Decide release readiness

For each numbered request and each gate record **passed**, **failed**
for a demonstrated violation or **outstanding** for missing evidence.
Give the date, revision, WSL, Python, package, dependency and decoder
versions, model and interface when known, skips, limits and next checks.
Distinguish offline results, deliberately disabled presentation, simulated
loss and live receipt. Record sighted versus unprimed context separately.
Independent agent evaluation requires explicit authorization and withheld
answers. Otherwise use user-initiated sessions and separate review.

1. **Installed access.** Verify [installation](../README.md#install-the-personal-skill-in-wsl),
   `pip check`, import and console paths, the personal link and explicit
   skill selection in a fresh session outside the checkout. Verify the
   portable Python, CLI, input, failure and export checks.
2. **Offline integration.** Require the [toolkit suite](../toolkit/README.md#run-the-tests),
   installed caller suite and `openspec validate --specs --strict`.
   Before archiving a change, also run `openspec validate <change-name> --strict`.
   Resolve skips affecting required behavior. Inspect actual references,
   arguments, results, maps, images, controls, recovery and side effects.
   Report provisional alignment limits and the two [calibration decisions](research/artifact-calibration.md#release-decisions-on-13-december-2026)
   separately. General shortlist quality remains unresolved.
3. **Presentation and continuity.** Witness 1, 3, 4 and 6 on the current
   interface. Match complete audio, run, item, attempt and saved answer.
   Verify one ledger across runs, reservations and charges, and a verified
   isolated continuation. Check 7 and induced failures separately.
   Simulated success cannot establish live delivery or isolation.
4. **Usability and reporting.** Walk the documented setup through recovery.
   Check both sets of answers for proportionate scope, accurate attribution,
   contrary evidence and remaining gaps. Uncertainty or a missed cue after
   delivery can be valid. Missing delivery cannot count as a judgment.

Recheck the originals after the requests.

```bash
cd "$work"
sha256sum -c private/inputs.sha
for dir in levels pair events
do
  (cd "$dir" && sha256sum -c "../private/$dir.sha")
done
```

Check actual files against requested paths. Stop affected joins on any
mismatch. After review remove disposable fixtures and completed temporary
runs only. Preserve unresolved sources, checkpoints, copies, shared ledgers,
originals and requested exports. Keep only a nonprivate summary in the
repository. Continue independent checks when blocked. All four gates must
pass for readiness. Versioning and publication are separate.

## Investigator review on 19 December 2026

**All four gates passed for the offline investigator.** The working
tree tested on top of `1b4b45a` was committed as `a1cd1aa`. The skill, toolkit
source, tests and package configuration have combined SHA-256 prefix
`bfcfa9f1723eae56` (hash the output of `sha256sum` on those files in
C-locale path order). The initial Codex GPT-6 session was sighted.
Four user-initiated `gpt-6.3-astra` chats then exercised explicit
invocation, first impressions and isolated continuation. All four
started in the checkout with inputs in separate temporary directories.
A fifth fresh chat using the same model opened directly in the
fixture directory outside the checkout for the installed access check.
The installed helper delivered audio via `functions.exec` and `audio()`.

WSL2 Linux 6.18.58.1, Ubuntu 26.04.1 LTS, Python 3.14.4, editable
audio-investigation 0.1.1, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0,
Zstandard 0.26.0, Matplotlib 3.11.2, FFmpeg and ffprobe 8.0.1,
Node 24.18.0 and OpenSpec 2.2.0. Generated inputs stayed outside
the checkout. No equipment or reserved study material was used.

| Gate | Decision and evidence |
| --- | --- |
| Installed access | **Passed.** The editable target, version, dependency check, isolated Python import, console, personal link and relative references all matched the intended installation. No refresh was needed. In the fresh outside-checkout chat, explicit `$audio-investigation` selection ran the installed `inspect clip.wav` command. The reported 48 kHz and three channels matched the WAV header. No listening ledger was created. |
| Offline integration | **Passed.** All 292 toolkit and 21 installed caller tests passed without skips. Strict validation passed for 21 specifications and the change. Both documented walkthroughs ran from empty directories. The two ordered comparisons produced identical Python and CLI snapshots with reversed detail argument order. |
| Presentation and continuity | **Passed.** The original 13 matched deliveries across eight runs remained charged at 739360 estimated bytes. The three fresh listening chats recorded five more matched deliveries, charging 576000, 28800 and 38400 bytes respectively. No reservations remained. Concealed handoffs and induced failures were checked separately with simulated delivery. |
| Usability and reporting | **Passed.** Reviewed the short routes, live first impressions, recovery and both sets of answers. The listener kept uncertain impressions separate from sample timing. The standalone cleanup limitation below matters for later review. |

| Request | Outcome in this review |
| --- | --- |
| 1 · Impression | **Passed.** The initial sighted answer misjudged spacing. On fresh material an unprimed listener described four evenly spaced bursts before seeing any diagnostic results. The full mono pass covered 48000 frames at 24 kHz. A separate quarter-speed pass mapped 96000 output frames to [12000, 36000). |
| 2 · Click | **Passed, sighted.** The 148 findings included 138 omissions. The channel 0 impulse at frame 54611 was absent from the ten examples. The waveform and control confirmed one changed sample (+0.5 FS). The separate prompted solo mapped to [53651, 55571). |
| 3 · Interruption | **Passed.** A fresh listener saved the prompted channel 1 judgment before diagnostics. The two normal-speed solos covered [100800, 110400). Silence was uncertain by ear. Measurements confirmed 480 consecutive zeros at [105600, 106080), active flanks and −28.08 dBFS RMS in the control. Intent and cause remain open. |
| 4 · High band | **Passed.** Inspected the original 59-slice spectrogram first. The delivered translated solo mapped [1600, 8000) to [2400, 12000). The 1 kHz component measured about 0.5 FS peak and the control below 0.0005 FS. Direct audibility remains open. |
| 5 · Timing | **Passed.** Weak correspondence withheld alignment and its PNG. The independent lead on the second pair accounted for 120 of 144 frames. The remaining +24 frames assume timing transfers. The RMS difference was +6.0206 dB. Both initial and matched solos had separate live judgments. |
| 6 · Continuation | **Passed.** The first 9000 output frames mapped to [48000, 66000) and retained their 36000-byte charge. Only the second item was offered in the isolated chat. Its 7200 frames mapped to [62400, 76800) and cost 28800 bytes there. Both answers matched their receipts. Distinct judged coverage was 28800 source frames. Two later resume checks returned empty offers with unchanged charges. |
| 7 · Disabled | **Passed.** No automatic preparation or dispatch. The mix remained unheard. Original channel 2 over [48000, 76800) measured −9.0309 dBFS RMS. A separate live mix follow-up kept the judgment distinct from the narrower solo measurement. |
| 8 · Ambiguous attack | **Passed, sighted.** Four attacks in the first second also occurred in the control, with a similar later attack. A narrower cue is needed to identify the reported event. Intent and cause remain open. |
| 9 · Drift | **Passed.** +0.49946 frame and +50.0008 ppm met the fixed limits on all three map checks. The corrected control residual was 0.000437 times A RMS. A 470000 predicted B near 470024. B 470048 retained +23.99896 A or +24.00016 B frames. The jump and periodic conflict each withheld correction and the plot. |
| 10 · Phase | **Passed.** Inversion, −90° and +90° on reversal, independent-noise median coherence 0.01049 and one-window refusal agreed with the controls. The 1 kHz average of 0° passed with coherence 0.9384765625, yet window 41 departed by 180° on both [192000, 196800) intervals. The record and report retained that 100 ms exception. Continuous agreement is unsupported. The nine-window diagnostic left the control unresolved. |
| 11 · Edit | **Passed.** Fixed lead and late markers at 72000 or 71520 distinguished the prepared variants. A +2 lead invalidated both predictions. A one-sided lead left both unresolved. The failed control survived citation of mute alone, reopening and a larger preview. Without a trusted reference the interruption alone cannot decide timing. |
| 12 · Reproduction | **Passed.** Independent sample checks, seed replay, channel markers and both repeat modes agreed. Insertion moved the marker to 72480, overwrite kept 72000. Reopening retained the contradiction. A changed input and another preparation with identical muted bytes each blocked reuse. |
| 13 · Mitigation | **Passed for the digital trade-off.** The longer mute reduced 0.75 FS to zero and lost 192 nonzero samples (4 ms) on both programme sequences. Separate prompted live passes followed prior exposure. The disabled repeat supplied only measurements. Neither establishes the original cause or human audibility. |

The metadata chat requested the missing path, then reported 48 kHz
and three channels. Planning alone stopped at the controls and acceptance
conditions. The generated marker WAV had exactly three nonzero samples,
each +0.25 FS at the requested frame and channel. No listening ledger
was created in that chat. The short metadata,
raw input, selection, clipping, PNG and WAV checks agreed with the
original samples. The simulated missing middle left [5000, 8000)
unheard and raised charges from 56000 to 76000 bytes only after a retry.
Pre-call rejection, unknown usage, size holds and shared accounting
across compaction were checked offline. Simulations carry no listening
credit. Input hashes and requested destinations were rechecked.

**Review limits.** The continuation and quarter-speed checkpoints were
reopened directly. The fresh normal-speed impression and both interruption
checkpoints had been removed before follow-up. For those three deliveries,
the original dispatch and successful judgment results matched the item,
attempt, coverage and ledger records. Independent offline renders matched
the reserved WAV digests. The later note and review archive agreed with
the recorded answers but cannot restore the checkpoints. No audio was
replayed for review. The requested review material and ledgers were retained.

Alignment and spectral support screens remain provisional. The
[calibration decisions](research/artifact-calibration.md#release-decisions-on-13-december-2026)
remain unchanged. Family-first ranking and the wider repeat search
each lack independent validation. General shortlist quality remains open.

### Version 0.2.0 packaging checks on 19 December 2026

The [0.2.0 release](releases/v0.2.0.md) pairs the skill and toolkit
source reviewed at `a1cd1aa`. Only package metadata and documentation
changed relative to `b182d16`. These checks used the WSL
environment above, libsndfile 1.2.2, pip 25.1.1 and Hatchling 1.33.0.
The temporary wheel installation shared the editable environment's
dependencies. All 63 source files in the wheel matched the checkout.

- The wheel passed all 292 toolkit, 21 installed caller and 23 calibration
  tests without skips. The caller tests simulated presentation. No new
  live listening, fresh-session discovery or holdout study was performed.
  The [investigator review](#investigator-review-on-19-december-2026)
  records the live evidence separately.
- Both installations passed `pip check` and reported `0.2.0` outside
  the checkout. Python and the CLI matched the [stored PCM words](#check-the-installed-tools-independently).
  Both CLIs rejected the missing raw rate with empty stdout and returned
  identical measurements after the rate was supplied.
- Both ran the [marker](../toolkit/README.md#trace-a-marker-across-interfaces)
  and [phase](../toolkit/README.md#check-a-phase-prediction-across-interfaces)
  walkthroughs. Independent sample checks confirmed the fixed lead and
  late markers at 72000 and 71520 for mute and deletion respectively.
  Swapping A and B changed −90° to +90° at 1 kHz. With
  identical input files the editable Python and wheel CLI records and
  verification reports matched byte for byte.
- Both CLIs returned identical [drift comparisons](#compare-drift-and-a-moved-edit).
  The fit recovered +0.49946 frame and +50.0008 ppm, leaving +24.00016
  native B frames at the marker. The eight-frame pilot jump prevented
  correction. The level and drift input hashes were unchanged.
- All 21 specifications and the remaining active change passed strict
  OpenSpec validation.

## Release review on 13 December 2026

**Ready for the 0.1 offline analyst scope.** Revision `e126a9c` passed
all four gates and eight requests with no outstanding release blockers.
This decision covers the linked skill and editable toolkit 0.1.0.dev0
on WSL2 with Ubuntu 26.04 LTS. Versioning and publication remain separate.

The [section 4 checks](../openspec/changes/archive/2026-12-13-add-audio-investigation-skill/tasks.md#section-4-checks-on-13-december-2026)
record the live evidence. The user-initiated Codex sessions
reported `gpt-6.3-astra`. Each live call used one item through
`functions.exec` and `audio()`. The toolkit and caller code were unchanged
between those checks and final integration. The revised first-use ledger
instructions were checked with isolated stores after the live passes.

| Gate | Result | Evidence |
| --- | --- | --- |
| Installed access | Passed | Fresh explicit invocation outside the checkout reached `inspect` alone. Python and CLI each matched stored samples on an asymmetric crop in channel order 2, 0. Checked missing raw rate, named outputs and source digests. Rechecked the link, import, CLI and `pip check`. |
| Offline integration | Passed | All 176 toolkit and 15 installed caller tests passed without skips, as did strict change validation. File-only checks covered levels, detail, plots and a slowed solo without listening state. Simulated failures preserved committed work and exposed missing coverage. |
| Presentation and continuity | Passed | Live requests 1, 3, 4 and 6 had identifiable audio and matching saved responses. One ledger covered multiple runs. Verified the isolated destination balance, the original charges and no remaining reservations. Disabled presentation and induced loss were checked separately. |
| Usability and reporting | Passed | Walked setup through recovery. Short requests stayed focused. Follow-ups preserved the original evidence, distinguished measurements from impressions and left uncertain causes open. |

| [Request](#requests-to-send) | Result | Evidence and limits |
| --- | --- | --- |
| 1. Direct impression | Passed | Unprimed live session. After path clarification, the full normal-speed mono item received one brief answer and one charge. This session opened in the checkout. Discovery elsewhere was verified separately. |
| 2. Omitted click | Passed | Offline, then a prompted live solo. Ten channel 3 gaps filled the shortlist. The impulse was among 138 omitted detections. Full detail, waveform and control located the +0.5 FS excursion at channel 0 frame 54611. The solo retained the scan and both margins. |
| 3. Suspected dropout | Passed | Sighted live check. The first impression stayed uncertain. Channel 1 had 480 consecutive zeros (10 ms) between active flanks. The control was nonzero. Intent, lost frames and playback failure remain open. |
| 4. High band | Passed | Sighted live follow-up to the spectrogram and source measurement. Shifting 17 kHz by −15 kHz before half speed gave 1 kHz. Verified the source map and 13 kHz control rejection. Only the transformed copy supports the impression. |
| 5. Alignment | Passed | Offline. Weak competing fits within ±480 frames yielded no shift or aligned plot. The independent lead-in explained +120 of +144 frames, leaving +24 on 47,880 paired frames if timing transfers. Target similarity was weak and screening remains provisional. |
| 6. Continuation | Passed | Live isolated handoff. Only the pending item ran. Both answers survived and two further reconciliations added no cost. Separately, simulated middle loss left [5000, 8000) unheard. Only the missing item was retried. |
| 7. Mix and solo | Passed | Presentation disabled before preparation. The mix over [48000, 76800) stayed unheard with no run, receipt or charge. The −9.0309 dBFS RMS measurement applied only to source channel 2. |
| 8. Ambiguous attack | Passed | Independent offline review with the origin withheld. Four attacks matched the control sample for sample. The spacing suggested intentional sound, while a shared fault remained possible. A narrower time cue could identify the target. |

**Detector revision 1 stays in place.** The [calibration decisions](research/artifact-calibration.md#release-decisions-on-13-december-2026)
remain separate.

- **Family-first ranking — insufficient evidence.** No paired holdout
  gain was available. Keep class order and ten places across channels.
  General shortlist quality remains unresolved.
- **Wider repeat search — insufficient evidence.** No verified holdout
  witnesses or recall changes were available. Keep 64, 128 and 256 frames.

These checks used generated material. Representative project recordings,
reserved validation sessions, grouped delivery, real compaction and live
loss replication were outside this review. The live checks establish
delivery and attributable judgments. General perceptual accuracy and
human audibility remain open. Repeat affected checks when the interface,
model or installation changes.

### Version 0.1.0 packaging checks on 13 December 2026

The [0.1.0 package](releases/v0.1.0.md) uses the code at `66f5f0c`.
Since the live review, `7e09885` corrected source mapping for paired
excerpts and `66f5f0c` tightened recording checks and retry eligibility.
The following checks were offline. Fresh-session skill discovery, live
delivery and isolated continuation were last witnessed at `e126a9c`.

- All 177 toolkit tests and 16 installed caller tests passed without
  skips. These covered paired review, changed recordings and recovery
  with limited remaining budget. The caller tests simulated delivery.
  All 17 OpenSpec specifications passed strict validation.
- The refreshed editable install passed `pip check`. Outside the checkout,
  both that install and a separately installed wheel using the same
  dependencies reported `0.1.0`. The [Python and CLI crop checks](#check-the-installed-tools-independently)
  matched the stored PCM words on both installs.
- The editable install rejected a missing raw rate and recovered with
  the rate supplied. The six RMS windows, spectrogram and half-speed
  WAV matched the [known selection](#measure-a-known-selection).
  Both input hashes were unchanged.

The WSL environment used Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1,
SoundFile 0.14.0, libsndfile 1.2.2, Matplotlib 3.11.2, Zstandard 0.26.0,
FFmpeg and FFprobe 8.0.1, Node 24.18.0 and OpenSpec 2.2.0.

### Version 0.1.1 packaging checks on 14 December 2026

The [0.1.1 package](releases/v0.1.1.md) uses the toolkit code at `e655bb1`.
These checks used temporary installations with the same WSL dependency
versions as the [0.1.0 checks](#version-010-packaging-checks-on-13-december-2026).

- The wheel passed 197 toolkit tests, 16 installed skill caller tests
  and 23 calibration tests without skips. The caller tests simulated
  delivery. This run included no live listening or holdout recordings.
- The wheel and editable install both passed `pip check`. Outside the
  checkout, the [Python and CLI crop checks](#check-the-installed-tools-independently)
  matched the stored PCM words on both installs. Both CLIs returned
  identical event results for channel 2 of `clip.wav`, reporting toolkit
  `0.1.1` and event revision 2. Both input hashes were unchanged.
- All 17 OpenSpec specifications and the active change passed strict
  validation.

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

## Additional qualification for 0.3.0

**Evaluator only.** Keep this guide, scores, identities, keys and prior
judgments out of listening contexts. The [four investigator gates](#decide-release-readiness),
requests 1–13, separate turns and private controls still apply in full.
Require a fifth pass for file analysis and DSP. Publication is a separate
decision. The [original review](#investigator-review-on-19-december-2026)
and its packaging results supply no credit for a changed installation.

### Freeze and install

Record the WSL, Python, package, dependency, decoder, Node and OpenSpec
versions, model and interface when known. Hash actual candidate files
including additions, the wheel, the matching skill tree and generated
inputs. Keep evidence, stores and workspaces outside Git and the
installation. Rebuild and recheck affected outputs after a correction.

- Follow the [wheel setup and tagged upgrade](../toolkit/README.md#install-a-matching-wheel-and-skill).
  Use the same wheel for clean base and DSP installs. Check the version,
  imports, command, package contents, dependencies, explicit invocation
  policy, skill link and both installed helper paths from each private
  shell outside Git. Verify ordinary metadata, asymmetric crops, portable
  inputs, raw errors, requested outputs and hashes. Separately require
  fresh explicit desktop selection for gate 1.
- Run the [toolkit suite](../toolkit/README.md#run-the-tests),
  [installed caller](#check-the-caller-offline), `python -B -m unittest
  evaluation.test_calibration` from the repository root, and
  `openspec validate --all --strict`. Resolve required skips. Run both
  [marker](../toolkit/README.md#trace-a-marker-across-interfaces) and
  [phase](../toolkit/README.md#check-a-phase-prediction-across-interfaces)
  walkthroughs and all independent offline checks. Preserve provisional
  alignment limits and both [detector decisions](research/artifact-calibration.md#release-decisions-on-13-december-2026).
  Keep general detection quality open and the reserved material closed.
- For gate 3 require the [original live checks](#exercise-live-presentation)
  with current, identifiable delivery and independent verification of
  recipient isolation before fresh capacity or a neutral continuation.
  A new thread, private HOME, different ID, restricted directory or
  configuration alone supplies no such proof. If unverified, leave live
  work on hold before preparation. Do not initialize a fresh ledger by
  inference. Keep disabled presentation and induced failures separate.
- For gate 4 review the initial answers, follow-ups and recovery for
  both request sets, plus the new routes. Check provenance, requested
  scope, prior cues, counterevidence, uncertainty and unresolved work.
  Keep a sighted offline review distinct from actual selection and the
  dependent live review.

### Gate 5 checks

Run the [new examples](../toolkit/README.md#check-incomplete-recordings)
in an empty directory. Use independent calculations on the original
words before comparing summaries. Exercise Python, the installed CLI
and, separately, the explicitly selected skill. Record each result as
passed, failed or outstanding. A missing observation cannot pass.

1. **Packaging and routing.** Inventory the released investigator plus
   `recording`, `acoustics` and `dsp` only. Check help, valid calls and
   refusals for all 39 added subcommands and reject every excluded group.
   Confirm that ordinary inspection creates no new state. Without PyYAML
   verify ordinary, coverage, acoustic and JSON routes and a structured
   refusal for YAML. Check argument order and fresh destinations. Require
   zero listening credit and no unrequested changes.
2. **Coverage.** Check actual samples and source maps for recorded zeros,
   a simultaneous single-channel loss and an intentional deletion.
   Exercise a reset and rate change, aliases, conflicting raw descriptions,
   stale revisions, replacement and omission. Try a pilot, gain or filter
   interval crossing the gap. Verify separate exports and withheld pieces.
   A missing span must never become silence, an event or a joined window.
3. **Acoustics.** Check wrapped complex values, incompatible units,
   profile correction, changed calibration, known gain, impulse, delay,
   stronger echo, nonlinear products, clock drift and repeat dispersion.
   Require limitations for weak excitation, one-window coherence, lost
   phase, competing peaks and gates too short for the requested band.
   Reserve independent positions before fitting a regional claim.
4. **DSP.** Compare original bytes and changed routing, unsupported
   stages, wrong-rate and incomplete kernels, simultaneous headroom and
   protection before and after a trim. Check physical latency across
   rates, cancellation and missing overlap, the unchanged option, shared
   compensation limits, stale evidence and opposed prediction errors.
   Recheck control withdrawals and held-out independence. No failed or
   missing prerequisite may improve eligibility. No decision permits
   dispatch.
5. **File engine.** Require the [pinned evaluator](../evaluation/engine_check.py)
   against the installed package and command outside Git. Set `checkout`
   to the reviewed checkout and `CAMILLADSP_BIN` to the explicitly selected
   executable. Verify the digest before execution. Use file endpoints only.

```bash
set -eu
export CAMILLADSP_BIN
pin=f9c7136b596af608e9b2abfcc1eadfd1118269571a4f6f8ec4de4d3d61393cb6
printf '%s  %s\n' "$pin" "$CAMILLADSP_BIN" | sha256sum -c -
command -v audio-investigation
audio-investigation --version
python -IB "$checkout/evaluation/engine_check.py" engine-results
```

Require zero-state, unshifted agreement through the complete tail on
both input impulses, silence, opposing and concurrent inputs, transient,
sweep, sustained signal and saved recording at each rate. Check numerical
results and actual file outputs, 256-frame blocks, maximum absolute
error ≤1e−10 FS, peak ≤0.75 FS and zero timing tolerance. Expect onsets
of 221, 240, 480 and 960 frames at 44.1, 48, 96 and 192 kHz respectively.
Inspect the wrong-reference shift, rejected configuration, incomplete
probe and rate sets and retained contradiction. Check device endpoint
and unknown executable refusals separately. Preserve traces, declarations
and hashes. An unavailable engine leaves evidence outstanding. A measured
violation fails the affected check. No applied-system claim follows.

## 0.3.0 qualification on 27 December 2026

**All five gates passed on one WSL host.** The [release notes](releases/v0.3.0.md#qualification)
give the gate decisions and both artifact hashes for
`6e2f7f4378ae0b463322ca62caa52560996068c3`. The 26–27 December review
used Audio Investigation 0.3.0 on WSL2 Linux 6.18.58.1 with Python
3.14.4, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0, libsndfile 1.2.2,
Zstandard 0.26.0, Matplotlib 3.11.2, PyYAML 6.0.5 for DSP, FFmpeg and
ffprobe 8.0.1, Node 24.18.0 and OpenSpec 2.2.0. All 441 offline tests
passed without skips.

The desktop review used `gpt-6.3-astra` and explicit skill selection
outside Git. After the file checks, the owner started and verified
seven separate conversations for 16 sequential requests. Twelve requests
allowed listening and four were file-only. The installed caller used
`functions.exec` and `audio()`. Each recipient confirmed receipt and
saved its judgment before the next presentation. Separate review matched
22 deliveries across 11 runs to their attempts, answers and charges.
The seven ledgers accounted for 2,823,840 estimated bytes in total.
No reservation or unanswered item remained.

| Request | Result and evidence |
| --- | --- |
| 1 · First impression | **Passed.** The unprimed answer located both bursts before diagnostics. A prompted quarter-speed pass mapped back to the first burst. |
| 2 · Click | **Passed.** The event at frame 54611 ranked 29th of 148, outside the default ten. Two recording references failed validation before dispatch. The corrected reference bound the requested solo to the original scan. |
| 3 · Interruption | **Passed.** After a channel-numbering clarification, the listener saved an uncertain impression before analysis. The channel contained 480 recorded zeros. The cause remains open. |
| 4 · Translation | **Passed.** Both the 120-frame plot hop and a separate 240-frame reference showed 17 kHz. Translation before half speed produced the predicted 1 kHz component. The control lacked that component. Both copies received judgments. |
| 5 · Timing | **Passed.** The skill withheld alignment and the requested plot when the recordings correlated poorly. In a separate comparison the lead-in left a 24-frame residual. The sighted listener could not reliably distinguish it. |
| 6 · Continuation | **Passed.** The independently verified destination received only the pending item. The original and new charges were 36,000 and 28,800 bytes. Both copies included the 3,600-frame overlap. Two further resumes offered no work and added no charge. |
| 7 · Mix and solo | **Passed.** With presentation disabled the mix stayed unheard and uncharged. In a separate sighted run the narrower solo measurement left the mix judgment intact and added no numerical coverage to it. |
| 8 · Sharp attack | **Passed.** Both files contained the four attacks. The answer retained intentional percussion as a possible explanation and asked for a narrower cue. |
| 9 · Drift | **Passed.** Pilot and control supported about 50 ppm of drift and a remaining displacement of about 24 frames, conditional on shared timing. The full report retained edge exclusions and the unexamined tail omitted from the short answer. |
| 10 · Phase | **Passed.** A mean of zero degrees concealed a 180° reversal in one of 64 windows. Two of 701 bins had sufficient joint excitation. |
| 11 · Edit | **Passed.** The later marker stayed in place for the mute and moved 480 frames earlier for the deletion. The independent lead established the timing reference. |
| 12 · Reproduction | **Passed.** Independent reconstruction matched all five WAVs. The record retained all 16 comparisons, including ten contradictions. |
| 13 · Longer mute | **Passed.** The longer mute removed the spike and 192 additional active frames. The listener reported a tick on all three versions. The separate disabled check used explicit file-only wording. Perceptual improvement remains unresolved. |

Both concealed controls gave the expected answers. The listener judged
an edited pair the same with high confidence. This miss limits claims
about detection. The published chime was a sighted demonstration.
Simulated corruption, loss, retry, incomplete preparation, exhausted
attempts and usage holds were separate recovery checks.

For gate 5, 147 directed CLI calls through the selected skill included
help, valid use and invalid usage for all 39 added subcommands. These
checks establish execution under explicit direction. They cannot establish
unaided route choice. The review rechecked the inputs, output inventory
and 36 CamillaDSP file probes. No equipment was used. The [calibration
decisions and remaining limits](releases/v0.3.0.md#remaining-limits)
still apply.
