# Roadmap

The [0.3 offline file tools](#release-03--saved-measurements-and-offline-dsp)
passed [all five gates](listening-evaluation.md#030-qualification-on-27-december-2026)
on one WSL host. The [0.3.0 release notes](releases/v0.3.0.md) identify
the approved wheel and skill and explain how to check an upgrade.

The [0.2 offline investigator](#release-02--offline-investigator) passed
all four [readiness gates](listening-evaluation.md#investigator-review-on-19-december-2026)
at `a1cd1aa`. See the [0.2.0 release notes](releases/v0.2.0.md) for
upgrade guidance and the [packaging checks](listening-evaluation.md#version-020-packaging-checks-on-19-december-2026)
for the versioned toolkit. The [decision record](decisions.md) sets
direction. Track active work in [OpenSpec](../openspec/changes/).

## Release 0.1 — complete offline analyst

The installed build at `e126a9c` [passed the 0.1 readiness review](listening-evaluation.md#release-review-on-13-december-2026).
See the [0.1.1 packaging checks](listening-evaluation.md#version-011-packaging-checks-on-14-december-2026)
and [upgrade guidance for earlier event scans](releases/v0.1.1.md).

Deliver a usable personal Codex skill backed by a reusable Python API and a
thin CLI. Start with **new, supplied recordings**. File analysis works without
hardware access, project integration or a running service. Native listening
requires a working audio presentation path. If unavailable, say so and keep
numerical findings separate. Verify successful listening and unavailable
presentation as distinct cases.

| Agreed capability | What the user can do |
| --- | --- |
| Input and provenance | Read [WAV, FLAC and described raw PCM](../toolkit/README.md#open-a-lossless-recording), optionally in one Zstandard frame, and [standalone MP3](../toolkit/README.md#open-compressed-recordings) on the decoded timeline. Preserve originals and map derivatives to source frames, channels and transformations. |
| Native listening | Ask for a direct impression or investigate a sound with excerpts, individual channels, speed changes or frequency translation. |
| Context and recovery | Bound batches, account for every presentation attempt, checkpoint receipts and judgments, and resume without losing completed work. |
| Numerical inspection | Examine peak, RMS, DC, clipping, silence, loudness and channel statistics. |
| Events and spectra | Locate likely clicks, discontinuities, gaps, impulses and ringing. Examine frequency content, harmonics and noise. |
| Views and exports | Request a waveform, spectrogram or saved WAV [without listening](../README.md#request-a-view-or-save-a-copy). |
| Comparison | Compare two recordings with basic alignment and channel analysis. Preserve the unmodified comparison and disclose uncertainty. |
| Interpretation | Distinguish heard, measured, inferred and unresolved findings. Load specialist guidance only as needed and keep simple answers short. |

**Deferred.** Advanced causal investigation, clock-drift and transfer-function
compensation, persistent investigation memory, listener delegation, acoustic
tuning, hardware operation and standalone applications belong to later
releases. Temporary listening checkpoints are part of 0.1.

## Recommended OpenSpec sequence

As of 13 December 2026, the [archive](../openspec/changes/archive/)
contains all six increments and a separate detector calibration change.
Each review covers its recorded build. Repeat the relevant checks on the
[installed workflow](listening-evaluation.md) when it changes.

1. **Foundation** — `establish-audio-investigation-foundation`

   The [WSL installation](../toolkit/README.md#install-in-wsl) provides
   `audio_investigation` and the `audio-investigation` CLI. [`inspect`](../toolkit/README.md#inspect-a-recording-from-the-command-line)
   and Python share input validation, [sample units, frame bounds and
   channel order](../toolkit/README.md#select-frames-and-channels).

2. **Native listening** — `add-native-audio-listening`

   The [personal skill](../README.md#install-the-personal-skill-in-wsl)
   adds presentation, receipts and [recovery](../skill/references/recovery.md).
   [`render`](../toolkit/README.md#render-a-listening-copy) prepares copies
   offline. Check transformed mappings, oversized items, pre-call rejection,
   uncertain or partial delivery and bounded retries. Verify that runs
   share one conversation budget. On continuation, keep earlier answers
   and charges with their original attempts. Check the destination balance
   before new calls.

3. **Numerical inspection** — `add-offline-signal-analysis`

   [`analyze`](../toolkit/README.md#measure-a-selection-from-the-command-line-or-python)
   provides signal and channel statistics independently of listening.
   Check requested selections, units and results against known signals.

4. **Artifact investigation** — `add-audio-artifact-analysis`

   [`events`](../toolkit/README.md#locate-event-candidates),
   [`spectrum`](../toolkit/README.md#measure-spectra-over-time) and
   [`plot`](../toolkit/README.md#plot-waveforms-and-spectrograms) support
   source checks and targeted listening. Trace candidate channels and
   frames into excerpts. Check known positions against clean controls.

5. **Recording comparison** — `add-recording-comparison`

   [`compare`](../toolkit/README.md#compare-two-recordings-from-the-command-line)
   preserves the original alongside optional fixed alignment. Exercise
   a known offset and an ambiguous case where claiming a unique alignment
   would mislead. The alignment checks remain provisional.

6. **Skill integration and release verification** — `add-audio-investigation-skill`

   The [skill review](../openspec/changes/archive/2026-12-13-add-audio-investigation-skill/tasks.md)
   used [eight requests](listening-evaluation.md#requests-to-send) to check
   routing, proportionate answers, evidence and limits, including live
   recovery and deliberately unavailable presentation.

## Verification strategy

Use focused numerical checks for material regressions in sample integrity,
timing, transformations and recovery. Generate small signals with known
positions and independent clean controls. Use the [historical batch arithmetic](research/native-listening.md#plan-a-conversation-budget)
to check planning and checkpoint behavior from frame counts. Keep project
recordings at their source. Evaluate representative real recordings in place
after portable checks.

For 0.1, report the [artifact calibration decisions](research/artifact-calibration.md#release-decisions-on-13-december-2026)
separately. **General shortlist quality remains unresolved.** Neither
family-first ranking nor the wider repeat search has qualified on unseen
recordings. Verify revision 1 by [tracing an omitted event](listening-evaluation.md#find-an-event-outside-the-top-ten)
when intentional gaps fill all ten places. Report the limited search
and review scope even when that check passes.

Use short user requests to evaluate the skill. Choose focused checks for
distinct failure modes and reuse existing coverage where it suffices.

| Request | What to verify |
| --- | --- |
| “What do you hear?” | Direct presentation and a short impression, without a mandatory plot, report or equipment session. A missing presentation is disclosed. |
| “Where exactly is the click?” | Perception guides the search. Original samples establish location and channel. |
| “Was that a dropout?” | Check coverage and controls, distinguish a missing audio item from a signal gap and qualify ambiguous evidence. |
| “Can you bring that high band into hearing range?” | Check filtering, translation and source mapping. Identify cues heard only after transformation. |
| “How do these two recordings differ?” | Preserve the initial comparison and disclose alignment assumptions and uncertainty. |

Where authorized, independent agent evaluation can check tool selection,
context use, reporting and recovery. Historical detection scores and exact
subjective wording are unsuitable as acceptance thresholds. Define specific
criteria when planning each change.

## Release 0.2 — offline investigator

“Did the edit move, did the recordings drift apart, or did both happen?”
Start with supplied recordings and saved evidence. Explain what each
possibility predicts, check those predictions and identify what would
settle any remaining disagreement. For [root-cause work](vision.md#investigate-a-cause),
aim to identify the mechanism. Report the depth requested and the depth
achieved, from localization through mechanism identification to causal
verification under stated conditions.

**Agreed scope.** Keep the workflow offline. The personal skill guides
the investigation. The Python toolkit and thin CLI support repeatable
comparisons, investigation records and stimulus generation without
Codex, a project, equipment or running services. Use [temporary storage
by default](architecture.md#evidence-and-private-memory). Persistent
memory, automatic retrieval, delegation, hardware playback and capture,
and deployment stay with later milestones. The separate [detector
validation study](../openspec/changes/validate-audio-artifact-detection/proposal.md)
neither gates 0.2 nor supplies its recordings.

### Completed OpenSpec changes for 0.2

1. **Advanced recording comparison** — [`add-advanced-recording-comparison`](../openspec/changes/archive/2026-12-19-add-advanced-recording-comparison/tasks.md)

   Extend [fixed alignment](../openspec/specs/recording-alignment/spec.md)
   with fractional delay and steady relative clock drift. Track local
   offsets over time. Measure interchannel phase and coherence where
   timing and signal support permit. Estimate first and correct only on
   request. Fit one offset and drift rate across mapped pairs. Prefer
   an independent reference and flag any fit that could hide the change
   under investigation.
   Preserve the [original comparison](../openspec/specs/recording-comparison/spec.md),
   both source maps, fit and evaluation intervals, exclusions and uncertainty.
   Report competing fits or timing jumps and withhold unsupported corrections.
   Defer nonlinear time warping and transfer-function compensation.

2. **Scientific investigation** — [`add-scientific-investigation`](../openspec/changes/archive/2026-12-19-add-scientific-investigation/tasks.md)

   Keep a structured record of the question, decision to make, competing
   explanations (including measurement artifacts) and distinguishing
   predictions. Link observations for and against each explanation to
   sources, channels, intervals, methods and conditions. Record how each
   finding changes the assessment, retaining earlier conclusions and
   open questions. Allow users to export and reuse the record through
   Python and the CLI. Recheck source identity and interpretation before
   combining old and new evidence.

3. **Offline experiment design** — [`add-offline-experiment-design`](../openspec/changes/archive/2026-12-19-add-offline-experiment-design/tasks.md)

   Choose a low-risk check that separates plausible explanations. Specify
   what changes, what stays fixed, controls, expected outcomes, invalid
   trials and stopping conditions. Support planning alone or generate
   [tones, sweeps, noise, bursts, impulses, channel markers and controlled
   defects](architecture.md#numerical-capabilities). Record rate, channels,
   levels, timing, applicable seeds, versions and known event positions.
   Keep clean controls and changed copies separate from originals.

4. **Hypothesis verification** — [`add-hypothesis-verification`](../openspec/changes/archive/2026-12-19-add-hypothesis-verification/tasks.md)

   Compare new observations with the recorded predictions. Distinguish a
   contradiction from missing coverage or a failed control. Preserve the
   earlier result when revising a method and check the revision on fresh
   material. Pursue causal verification when practical, warranted and
   authorized. Use direct evidence or a controlled intervention to
   test a distinguishing prediction. A synthetic reproduction can
   demonstrate a mechanism while the cause in the supplied recording
   remains open. Stop when the objective is met or further offline work
   is unlikely to change the decision. Name the next useful check if needed.

5. **Installed investigator workflow** — [`integrate-investigator-workflow`](../openspec/changes/archive/2026-12-19-integrate-investigator-workflow/tasks.md)

   Connect the steps through the [existing skill](../skill/SKILL.md) as
   the question warrants. Keep simple requests short. Distinguish heard,
   measured, inferred and unresolved findings. Preserve listening budgets,
   receipts and recovery. If presentation is unavailable, identify what
   remains unheard and continue independent file work.

### Proposed release checks for 0.2

The [installed review](listening-evaluation.md#investigator-review-on-19-december-2026)
records the outcomes of these five proposals as requests 9–13 alongside
the eight baseline requests.

| Request | What to verify |
| --- | --- |
| “Did the edit move?” | Extend the [independent reference case](listening-evaluation.md#compare-two-recordings). Start B half a frame late. At 48 kHz, +50 ppm of relative drift adds 24 frames of delay in 10 s. After correction, an unchanged channel aligns while an extra 24-frame edit remains traceable to both originals. Withhold steady drift correction if the reference jumps abruptly. |
| “Do these channels stay in phase?” | Invert a broadband signal on a second channel. With common timing, expect a half-cycle phase difference and high coherence in excited bands across repeated windows. Check for lower coherence with independent noise. Withhold coherence for a single window. |
| “Were 10 ms muted or removed?” | At 48 kHz, replacing 480 frames with zeros leaves the next marker in place. Deleting them advances it by 480 frames. Record both predictions before checking a fresh pair. With insufficient timing evidence, retain the alternatives and identify the missing reference. |
| “Can I reproduce the experiment?” | Check generated levels, timing, channel markers, defect bounds and untouched samples independently of the generator. Export a record from Python and reuse it through the CLI. Preserve contrary evidence and reject a replaced source at the same path. |
| “Did a longer mute fix the click?” | Check the original symptom and any additional loss of music on fresh material. Report mitigation separately from evidence of cause. Repeat with presentation unavailable and leave the listening question open. |

Set numerical tolerances and minimum evidence requirements in each
proposal before evaluating results. Specify units, usable support,
independent controls and when to withhold a result. Report confidence
from the evidence and its limits. Correlation and coherence scores alone
cannot establish the probability of a cause. Follow the [installed
release review](listening-evaluation.md#decide-release-readiness) for
Python and CLI agreement, skill behavior and separate checks of successful
and unavailable presentation.

## Release 0.3 — saved measurements and offline DSP

**Sequencing decision, 26 December 2026.** Build 0.3.0 on the released
0.2.0 investigator. Bring forward the file work proposed for 0.4 because
it can be checked on supplied evidence without a project or live session.
Defer the former 0.3 memory, retrieval and delegation milestone with its
requirements and findings intact. Later numbers remain tentative. Keep
the separate detector study and the 1.0 criteria on their own tracks.

The starting point is `24b6b461bf4d83452c3a192c62035363d9a2ab3d`.
The selected file operations come from `bd7c45149fbfbad6883bd81a28c4af6687e99736`.
The [investigator review](listening-evaluation.md#investigator-review-on-19-december-2026)
and subsequent packaging checks apply to their original revisions.

1. [Recording coverage](../openspec/changes/support-partial-recordings/proposal.md)
   (F09) verifies per-channel runs before analysis. Keep edits, missing
   intervals and measured zeros distinct.
2. [Saved acoustics](../openspec/changes/analyze-saved-acoustics/proposal.md)
   (A01–A07) qualifies calibration, timing and spatial support by purpose.
3. [Offline DSP](../openspec/changes/evaluate-offline-dsp/proposal.md)
   checks emitted graphs, simulation and limits (G01–G03), file engine
   agreement and advisory eligibility (G08–G09), then filter, crossover,
   target and prediction choices (G04–G07). No deployment is implied.
4. [Installed routing](../openspec/changes/integrate-offline-file-workflows/proposal.md)
   keeps one skill, command and package. Repeat all four investigator
   gates with requests 1–13 and require a fifth for the new file routes.
   No historical result or simulation establishes current live receipt.

## Later milestones

The capabilities are part of the project direction. Refine the grouping and
order after practical use. Acoustic analysis, human listening and project
integration can proceed independently once their dependencies permit.

| Tentative release | Outcome |
| --- | --- |
| Deferred | Private memory, cross-session retrieval and delegated listening workloads. |
| 0.5 | Portable human listening application, starting on the development computer. Support [diagnostic listening and controlled comparisons](vision.md#choose-a-human-listening-method) with supervised preference learning. |
| 0.6 | Project and system integrations, authorized hardware sessions and dedicated measurement. [Verify the applied graph](architecture.md#dsp-capabilities-and-applied-state), compare fresh measurements with predictions and verify restoration. |
| 0.7 | Adaptive tuning with measurements, listener feedback and constrained optimization. [Verify improvements independently](acoustics.md#check-predictions-against-fresh-evidence) using held-out positions for regional claims and fresh listening trials for preferences. |
| 0.8 | Integrated observation, retrospective capture, comparison recordings and fault classification. Validate clock continuity and failure behavior before live use. |
| 1.0 | End-to-end investigations across supported capabilities and projects within explicitly authorized boundaries. |
