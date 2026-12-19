# Delegated listening on 19 December 2026

These are exploratory observations from live Codex audio presentations
on generated sounds. They inform the proposed [0.3 milestone](../roadmap.md#later-milestones).
They establish neither human audibility nor general model accuracy.

**Main finding.** Half speed improved detection of brief level dips in
fluctuating noise in two separate comparisons. Quarter speed found the
most dips in the [speed study](#can-duration-and-pitch-be-separated)
but took almost twice as long per pair as half speed. At equal duration,
preserving pitch tied half speed on count and fell behind quarter speed.
None of the methods detected a 3 dB dip in that study.

**Planning context.** The 0.3 discussion prioritized fresh second opinions
and concealed comparisons. The user chose explicit requests for both
saving and recalling private summaries, including in named projects.
This revises the earlier idea of [automatic investigation memory](../architecture.md#evidence-and-private-memory).
Resolve the listener role before any recall, keep first impressions free
of clues and leave evidence with its owner. These choices do not enable
memory or authorize future delegation.

## What counted as a listening result

The coordinator prepared each block and held the key. Each listener was
a new subagent with `fork_turns="none"`. Before hearing anything it
reported whether earlier turns, audio, answers or case clues were visible.
The coordinator checked for a distinct thread reference. A parent-only
marker and a stored boolean provided additional probes. No listener
reported exposure or recovered the boolean. General workspace instructions
were visible. The account and filesystem were shared. These checks support
procedural concealment, not a filesystem security boundary.

Listeners received a neutral question and an opaque run handle. The
[installed caller](../../skill/references/presentation.md) delivered one
WAV per `functions.exec` result through `audio()`. Each listener recorded
its choice, description, confidence and optional time before moving on.
The coordinator reviewed answers separately after listening, checking
the concealed key, rendered samples, item and attempt IDs, receipt,
saved judgment and charge. Each run had its own listener conversation
and ledger. No audio went to the coordinator. All items below had matched
answers, with no outstanding reservations.

For [pairs](../../skill/references/pairs.md), both sections had to arrive.
Each contained the same passage with or without an edit, with 500 ms of
quiet between sections. Trial order and the side containing the change
varied. Listeners judged each pair as same, different or uncertain.
The coordinator counted “different” on an edited pair as a detection
and on a sample-identical pair as a false alarm. Uncertainty stayed
separate. A **localized detection** also required the correct section
and a reported time within 250 ms of the edit center on the source
timeline. A missing response would remain unanswered.

## Can an unprimed listener receive actual audio?

One fresh listener received four shuffled 4.5 s mono clips of equal
encoded size. It transcribed both hidden synthetic phrases and all ten
random digits exactly, counted three short noise bursts with the longer
pause before the third, and identified the silence. Its relative voice
pitch descriptions agreed with median fundamental estimates of about
103 and 164 Hz. The separate ledger charged 1,728,000 estimated bytes.
This exercised real delivery and recovery of judgments without prior
investigation context. It did not test a hostile listener or prove
independence of different instances of the same model.

## Can several listeners compare the same material?

Three fresh listeners each heard three pairs in counterbalanced order.
The reference was 2.4 s of steady filtered noise. A 40 ms, 6 dB dip,
a 400 ms interruption and an identical pair each appeared once in each
trial position. Edits were centered 900 ms into their section and
included 5 ms ramps at each end.

- All three called the interruption different and the identical pair
  the same. All three pointed to the correct section of the subtle pair.
  Two called it different with medium confidence. One was unsure with
  low confidence. Their rough estimates were 0, 100 and 200 ms late.
- Nine receipts and judgments cost 4,579,200 estimated bytes. The
  uncertain answer contained useful timing information but earned no
  detection credit.

## How much did the background matter?

Six fresh listeners judged 90 randomized pairs. Each heard all nine
duration and depth combinations once, two obvious interruptions and
four identical pairs. Each cell below had three trials per background.
Matched steady and fluctuating trials used the same noise realization,
edit, side and position with different listeners. Centers were 650,
1,050 and 1,450 ms. Overall reference RMS matched and levels in the
intended edit interval differed by less than 1 dB before editing.

Each entry gives **different / localized / uncertain** counts. Localized
is a subset of different. The remaining judgments were same.

| Duration | Dip | Steady noise | Fluctuating noise |
| --- | --- | --- | --- |
| 20 ms | 3 dB | 0 / 0 / 0 | 1 / 0 / 0 |
| 20 ms | 6 dB | 2 / 2 / 1 | 0 / 0 / 0 |
| 20 ms | 12 dB | 3 / 3 / 0 | 0 / 0 / 2 |
| 40 ms | 3 dB | 3 / 2 / 0 | 1 / 0 / 0 |
| 40 ms | 6 dB | 3 / 2 / 0 | 0 / 0 / 0 |
| 40 ms | 12 dB | 3 / 3 / 0 | 1 / 1 / 1 |
| 100 ms | 3 dB | 2 / 1 / 0 | 0 / 0 / 0 |
| 100 ms | 6 dB | 3 / 3 / 0 | 0 / 0 / 0 |
| 100 ms | 12 dB | 3 / 2 / 0 | 2 / 2 / 0 |
| **Total per 27** | | **22 / 18 / 1** | **5 / 3 / 3** |

- Each listener detected a larger fraction on steady noise. Across both
  backgrounds, detection counts rose from 6 to 11 to 10 out of 18 with
  increasing duration and from 7 to 8 to 12 out of 18 with increasing
  attenuation. There was no clear gain from 40 to 100 ms here.
- Of 54 edited pairs, 27 drew a different judgment and 21 of those
  localized. Median absolute error among detections was 100 ms. Two
  reports pointed to the wrong section. All four uncertain responses
  on edited pairs were near the actual change. One identical pair also
  drew an uncertain report.
- Listeners detected all 12 obvious interruptions and localized 10.
  Of 24 identical pairs, 23 were called same and none different.
  The six ledgers charged 45,792,000 estimated bytes in total.

## Do transformations help in fluctuating noise?

Nine fresh listeners judged 180 pairs. Each of 36 new sources appeared
in five conditions, each with a different listener. Each listener heard
four pairs per method, including two test edits, in randomized order.
The 18 test pairs covered the same nine combinations twice. The other
18 comprised 12 identical pairs and six 400 ms interruptions. Both
sections received the same processing and gain. Reference RMS matched
across methods within 0.001 dB and the measured depth in the flat part
of each dip was within 0.13 dB of target.

| Presentation | Different out of 18 | Localized | Uncertain | False alarms out of 12 |
| --- | --- | --- | --- | --- |
| Normal | 1 | 1 | 0 | 0 |
| Half speed, pitch halved | 8 | 8 | 0 | 0 |
| 300–1,800 Hz only | 0 | 0 | 1 | 0 |
| 3–6 kHz only | 0 | 0 | 0 | 0 |
| Each section twice | 2 | 2 | 0 | 0 |

Half speed retained the one normal-speed detection and added seven.
Six listeners contributed the eight detections, all within 125 ms of
the source center. They covered every 12 dB dip, both 100 ms, 6 dB
dips and no 3 dB dips. Repetition helped on just one extra pair despite
the same 10.1 s presentation time as half speed. Both repeated detections
were 100 ms, 12 dB dips. Either occurrence could supply a time. The
single uncertain low-band judgment pointed near the change. These
edits affected the whole band. This trial says little about filtering
for narrowband defects.

All 30 obvious interruptions drew different judgments and all 60 identical
pairs drew same judgments. The nine ledgers charged 124,761,600 estimated
bytes. Twelve identical pairs per method cannot establish equal false-alarm
risk. The comparison left the effects of lower pitch and longer duration
entangled.

## Conditions and reproducibility

The four trials above used the WSL editable toolkit reporting 0.1.1 at
HEAD `1b4b45a` with unrelated work in progress, Python 3.14.4, NumPy
2.5.5, SciPy 1.18.1 and SoundFile 0.14.0. The installed skill used
24 kHz mono PCM16. FFmpeg 8.0.1 with Flite supplied the speech. The
exact listener model build and service-side audio processing were not
verified. Byte totals use the [local estimate](native-listening.md#plan-a-conversation-budget).
Temporary originals and completed checkpoints were removed after review.
These summaries support replication with fresh material.

For the noise trials, filter Gaussian noise at 24 kHz with a third-order
Butterworth bandpass from 140 to 6,800 Hz. Use 2.4 s after 1 s of warm-up
and fade the outer 15 ms. For fluctuating backgrounds, vary the level
between independent uniform draws from −7 to +7 dB every 50 ms, with
cosine interpolation in dB. The background study measured median
standard deviations of 25 ms RMS levels of 0.31 dB steady and 3.27 dB
fluctuating. In the two larger trials set unedited RMS to 2,000 PCM16
counts. Include 5 ms raised-cosine gain ramps within each edit duration.
Check actual output levels, timings and identical controls after encoding.

## Can duration and pitch be separated?

### What the listeners reported

Nine fresh listeners completed all 180 randomized pairs. Each row
has 18 brief dips, 12 identical controls and six obvious interruptions.
The timing columns count detections in the correct section within
250 ms of the center on each clock. They exclude uncertain answers.

| Method | Different | Same | Uncertain | Source time | Playback time | False alarms | Obvious detected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 1 | 15 | 2 | 1 | 1 | 0/12 | 6/6 |
| Half speed | 7 | 10 | 1 | 7 | 7 | 0/12 | 6/6 |
| Quarter speed | 9 | 9 | 0 | 9 | 4 | 0/12 | 6/6 |
| WSOLA 2× | 7 | 11 | 0 | 7 | 7 | 0/12 | 6/6 |
| WSOLA 4× | 3 | 14 | 1 | 2 | 2 | 1/12 | 6/6 |

Each column below covers six edits. Duration and depth are two views
of the same 18 pairs per method.

| Method | 20 ms | 40 ms | 100 ms | 3 dB | 6 dB | 12 dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 0 | 0 | 1 | 0 | 0 | 1 |
| Half speed | 3 | 2 | 2 | 0 | 2 | 5 |
| Quarter speed | 4 | 2 | 3 | 0 | 3 | 6 |
| WSOLA 2× | 0 | 4 | 3 | 0 | 3 | 4 |
| WSOLA 4× | 0 | 2 | 1 | 0 | 0 | 3 |

- **Speed.** Six edits were detected at both lowered speeds. Quarter
  speed added three but lost one detected at half speed. It caught all
  six 12 dB edits. All nine detections were within 150 ms of the source
  center. Only four were within 250 ms on the fourfold longer playback
  clock. The two extra detections came at a cost of 19.7 versus 10.1 s
  per pair. A miss still leaves an audible difference possible.
- **Preserving pitch.** Half speed and WSOLA 2× each detected seven,
  sharing only four. Each added three the other missed. At fourfold
  duration, all three WSOLA detections were also found at quarter speed.
  One WSOLA report pointed to the wrong section. A different listener
  confidently reported a drop on an identical WSOLA 4× pair. Rechecking
  the encoded sections confirmed equality. There were no other false
  alarms and no uncertain controls.
- **Uncertainty.** All four uncertain judgments on brief edits pointed
  within 250 ms on the source clock. This can guide a sample check.
  The earlier identical-pair uncertainty and the confident false alarm
  illustrate why such a clue alone cannot establish a defect.

### How the comparison worked

**Design fixed before scoring.** Repeat the five-way comparison with
fresh fluctuating noise and nine new listeners. Compare normal playback,
half and quarter speed with the corresponding twofold and fourfold
pitch-preserving stretches. Each method gets the same 18 edits, 12
identical pairs and six 400 ms interruptions. Each listener gets four
pairs per method and never encounters a source twice. Rotate methods
across listeners, randomize order and balance the changed section across
the two examples of each duration and depth. Withhold identities and
expected answers. Duration and processing can themselves be audible.

Use the previous detection and false-alarm definitions. Compare the
same underlying edits for gains and losses. Separately require the
correct section and a time within 250 ms of the original center after
subtracting the actual section start and dividing by the duration
factor. Also check a fixed 250 ms window in presentation time, since
the source window allows a larger playback error at slower speeds.

**Preparation.** The installed renderer changes pitch with speed.
For the experimental pitch-preserving copies use waveform similarity
overlap-add (WSOLA) separately from the installed renderer. Choose the
alignment on the unedited reference and apply it to both members. This
needs a reference. It avoids introducing a second difference from
independently chosen alignments. It cannot establish how a standalone
stretch of an unknown recording will perform.

Use the same 24 kHz source construction, then low-pass and resample
every input to 16 kHz before making any version. A 19.7 s mono PCM16
quarter-speed pair at 24 kHz would exceed the installed 1 MiB base64
limit. At 16 kHz the 5.3, 10.1 and 19.7 s presentations used 226,192,
430,992 and 840,592 base64 bytes. Compare against this study's own
normal-speed result because rate and noise realizations changed.

For WSOLA use 12 ms frames with 6 ms overlap and a 6 ms synthesis hop.
Search ±2 ms around the nominal source position by normalized correlation
with the previous overlap. Use a raised-cosine crossfade with a shared
correlation-based gain correction. Retain the source offsets for mapping.
Match RMS on the rendered reference and use the same gain on the edit.
The exact output samples take precedence over nominal times.

**Offline checks.** All 180 encoded pairs preserved the intended section
lengths and separator. Reference level error was below 0.001 dB. The
central 6 ms of each dip on the source timeline was within 0.17 dB of
target. The midpoint between the first and last differing samples was
within 1.7 ms of the source center. Identical sections matched sample for
sample. The central 360 ms of every positive control remained silent in
the edited section. These checks do not exclude changes to texture or
smearing at the edges.

| Input probe | Half speed | Quarter speed | WSOLA 2× | WSOLA 4× |
| --- | --- | --- | --- | --- |
| 317 Hz | 158.5 Hz | 79.25 Hz | 318 Hz | 317.75 Hz |
| 997 Hz | 498.5 Hz | 249.25 Hz | 998.5 Hz | 999.25 Hz |
| 3,203 Hz | 1,601.5 Hz | 800.75 Hz | 3,201.5 Hz | 3,200.75 Hz |

These are peak frequencies measured on the central second of each
encoded probe with a Hann window and 0.25 Hz FFT spacing. Preparation
used the same WSL environment at `b182d16`. The Codex CLI reported
`0.179.0-alpha.5.1`. During the first group the installed distribution
version changed from 0.1.1 to 0.2.0. Comparing `1b4b45a` with `24b6b46`
showed no changes to the presentation scripts, processing, rendering,
pair assembly, selection, budget, ledger, checkpoints or recovery code.

### What to try next

**Proposed practice.** Preserve the initial impression. Try half speed
first for a targeted follow-up to a brief broadband dip in fluctuating
noise. It found six more edits than normal here and seven more in the
earlier comparison with no observed increase in false alarms. Consider
quarter speed for a difficult passage when the additional listening cost
is justified. Use the original samples to establish exact timing.

The WSOLA 2× result suggests that lowering pitch is unnecessary for
some detections. Changing processing can also change the sound of the
background and the shape of the dip. The effects of pitch, duration,
algorithm and listener variability remain partly entangled. No result
here establishes that one pitch-preserving algorithm represents others.
An independent replication could vary the stretch algorithm and compare
against fresh, authorized real material. More identical controls would
be needed to resolve small differences in false-alarm risk.

## What survives after the runs

Across the five studies, 28 distinct listener conversations returned
463 matched judgments (four single clips and 459 pairs). The speed
study charged 16,614,400 estimated bytes per listener, 149,529,600
across nine separate ledgers. Regenerating its stimuli offline from the
saved seed reproduced all 180 PCM hashes and timing maps. This checks
preparation only. It cannot reproduce or certify a subjective answer.

The private WSL study directory is
`~/Documents/audio-investigation/research/2026-12-19-delegated-listening/`.
See `PROTOCOL.md` for the retained scope, anonymized rows and replay
steps. Only summarized observations survive for the initial speech
check. The study files contain no original project recordings. Keep
these materials outside listener contexts. The SHA-256 digest of
`SHA256SUMS` is
`699471629570959519f7d876a2c9680fe57a7c3276883a9f699bc2e26bdb69e2`.
Verify that digest and then run `sha256sum --check SHA256SUMS` there.
