# Tasks

Start after `add-audio-artifact-analysis` finishes sections 4–7. Follow
the [calibration requirements](specs/artifact-calibration/spec.md) and
[design](design.md). Use `~/.venvs/audio-investigation` in WSL. Keep
the wider trials outside CI and all study data outside the checkout.

## 1. Reproduce revision 1 and score both stages

- [x] 1.1 Add an offline runner beside `evaluation/calibration.py` for matched control and marked scans. Pin revision 1, save the manifest, full detail, timings and peak memory, and verify that replay recovers the exact summary keys and omissions. Reject incomplete or misbound detail.
- [x] 1.2 Implement family-specific matching and control checks. Use a small independent example with competing matches to verify maximum count, minimum error, duplicate attribution and withheld control credit. Check original indices and rate-derived tolerances on a reordered crop.
- [x] 1.3 Derive eligibility and negative exposure from each scan's settings and support. Report full and top-ten recall, misses, exclusions, omissions, timing, duplicates and alarm rates by recording and family. Check the four-mark example and unavailable rates at zero exposure.
- [x] 1.4 Document the replay commands in the [protocol](../../../../docs/research/artifact-calibration.md). Run both development seeds in fresh temporary directories and reconcile any differences from the [study](design.md#context), including the six unsupported marks and zero default top-ten matches. Record versions and keep historical scores out of regression assertions.

## 2. Reserve recordings and prepare independent controls

- [x] 2.1 Document and validate a private inventory grouped by original recording or shared session. Verify rejection of a crop and re-encode split across partitions. Reserve unseen groups before tuning and report gaps in authorized material against the [collection plan](design.md#2-split-before-choosing-settings).
- [x] 2.2 Prepare paired development copies and independent keys. Verify decoded changes, native repeat witnesses and untouched samples against the originals. Check rejection of an unintended change on another channel. Distinguish known defects, known negatives, deliberate content and unlabeled regions.
- [x] 2.3 Reserve unmarked passages independently. Trace selected marks, controls and an unflagged passage through waveform and spectrogram views to original frames. Check a candidate's contextual excerpt mapping without granting listening credit.

## 3. Compare review orders first

- [x] 3.1 Replay class order, one per family first and frozen within-family percentiles on identical full detail. Verify the mixed twelve-gap example, unchanged demotions, stable prefixes and disclosure of families with no development distribution.
- [x] 3.2 Evaluate question-specific priorities with hints fixed before consulting the key. Compare relevant top-ten matches for the same question and confirm that targeted scores and narrower rescans leave general screening scores unchanged.
- [x] 3.3 Add the review procedure and timing fields to the protocol. Pilot concealed policy identities and balanced order on development material. Verify actual seconds, items examined, follow-ups and stopping reasons separately from scan cost and missing reviews.

## 4. Evaluate independent detector changes

- [x] 4.1 Compare same-channel burst grouping against unchanged detail and ranking. Check reduced review items, retained member evidence, single credit per visible representative and separate resolved peaks across read boundaries.
- [x] 4.2 Compare 18 and 21 dB on matched development pairs. Reconcile the first seed's intentional-channel totals separately from impulse counts. Check dense and quiet recall and collateral changes to steps, bursts and ringing on fresh material.
- [x] 4.3 Trial adaptive thresholds and prediction residuals separately. Document the local reference, floor and context for each. Compare weak impulses of both signs against false alarms, legitimate attacks and localization error at fixed review order.
- [x] 4.4 Add 32 and 512 frames in separate repeat trials. Check new matches, remaining exclusions, periodic ambiguity and resource cost. Reuse existing native precision and mismatch checks.
- [x] 4.5 Record per-family results and select proposed variants on development data alone. Confirm any proposed combination in a separate run and document the shortlist recommendation independently of longer-term refinements.

## 5. Validate and decide for release 0.1

- [x] 5.1 Freeze the [acceptance criteria](design.md#5-measure-review-and-decide-before-release) in a dated trial plan before opening the holdout. Specify numeric gains, coverage minima, family tolerances, review and resource budgets. Check that a failed family limit or missing required time prevents adoption.
- [x] 5.2 Run the frozen paired comparison once on authorized unseen recordings with verified copies and timed reviews. Report paired differences and counts per recording, session and family. If required evidence is unavailable, identify the shortfall and leave validation outstanding.
  - [Insufficient evidence](../../../../docs/research/artifact-calibration.md#holdout-status-on-13-december-2026) on 13 December 2026. The 12 reserved sessions remain unopened. Both holdout comparisons are outstanding.
- [x] 5.3 Record each decision against the frozen limits, including the general shortlist result. Update the release verification guidance and [open questions](../../../../docs/open-questions.md#artifact-analysis) with the outcome and limits, keeping private evidence local. Verify that mixed or insufficient evidence retains revision 1 and that any retuning uses a new holdout.
- [x] 5.4 For a qualified change, implement the frozen policy with bounded storage, update method metadata, toolkit examples and skill guidance, and check installed Python and CLI against the validated order. Extend existing event or caller tests only for uncovered regressions. Otherwise verify unchanged defaults and document the reason.
- [x] 5.5 Exercise the installed result on a dense mixed recording from outside the checkout. Check stable limits, exact omissions, full detail and source-bound excerpt lookup. Confirm bounded working storage at fixed settings and run the affected toolkit and installed skill checks. Record versions and remaining release limitations.

### Section 5 verification, 13 December 2026

**5.3 — Decisions.** [Both proposals lack held-out evidence](../../../../docs/research/artifact-calibration.md#release-decisions-on-13-december-2026).
Simulated reports with a five-point overall gain and a five-point gap
loss met both recall limits. One losing session still forced retention.
Missing reviews or a previously seen session gave insufficient evidence.
Carrying a used group into development blocked reuse by recording, session
or digest. A fresh independent group passed the inventory check.

**5.4 — Unchanged defaults.** With neither proposal qualified, kept the
revision 1 implementation, method metadata, examples and skill guidance.
Compared installed Python and CLI defaults with [the pinned scanner](../../../../docs/research/artifact-calibration.md#replay-revision-1)
on both copies of a fresh development fixture (`--seed 20261223 --sensitivity`).
Summaries agreed apart from detail paths and every detail record matched.
At 48 kHz the margins were 18 and 20 dB, minimum zero run 48 frames,
repeats 64/128/256 and counter off. Class order put intentional gaps in
all ten places on both scans, with 111 of 121 and 166 of 176 omitted.

**5.5 — Installed verification.** Used private directories outside the
checkout on Ubuntu 26.04 LTS, WSL2, with one OpenBLAS thread. Used
Python 3.14.4, editable toolkit 0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1,
SoundFile 0.14.0, libsndfile 1.2.2, Matplotlib 3.11.2 and Node 24.18.0.

Scanned the first 6 s and all 60 s of one generated 48 kHz stereo PCM16
WAV in channel order [1, 0]. NumPy `default_rng(5505)` drew int16 words
uniformly from −150 through 150. Channel 1 had a +22000 impulse every
480 frames from frame 241. Channel 0 had 240-frame mutes every 2400
frames from 1200 and adjacent 128-frame copies every 4800 from 3000.
Set the samples immediately outside each mute to +100. Before copying
at frame `r`, set samples `r−129` and `r−1` to −150 and +150 respectively
to prevent an earlier equality.
All event intervals, channels and repeat witnesses matched the fixture.

| Default ten places | 6 s | 60 s |
| --- | ---: | ---: |
| Impulses / gaps / repeats | 600 / 120 / 60 | 6000 / 1200 / 600 |
| Total / omitted | 780 / 770 | 7800 / 7790 |
| Peak KiB without / with detail | 43692 / 44196 | 43688 / 44352 |
| Stdout bytes without / with detail | 12076 / 12101 | 12050 / 12076 |
| Detail bytes | 594972 | 5938530 |

GNU time measured fresh CLI processes separately from detail verification.
The fixed read context, lag buffers and bounded ranking heap kept working
storage stable at these settings. Requested detail streamed to disk.
On the short crop, Python and CLI agreed at limits 1, 10, 191 and 800
with the same scan ID, stable prefixes and 779, 770, 589 and 0 omissions.
Limits 1 and 10 exported identical full records.

Recovered the omitted channel 1 impulse at frame 286801 from detail.
The selector rejected the longer scan's summary and a changed digest.
With the correct binding the solo spanned [286609, 286993). At quarter
speed and 24 kHz with 240 leading silent frames, the decoded peak at 624
mapped from [624, 626) to [286801, 286802). Padding mapped to no source
and the original digest stayed unchanged. Also checked the [installed
shortlist exercise](../../../../docs/listening-evaluation.md#find-an-event-outside-the-top-ten)
against its generated control.

All 21 evaluation, 139 toolkit and 12 [installed caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline)
passed without skips. `pip check` found no broken requirements. The caller
checks simulate delivery. No listening occurred. These generated checks
leave real-world recall, alarm rates and timed holdout review unresolved.
