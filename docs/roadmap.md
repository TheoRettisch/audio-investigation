# Roadmap

The [decision record](decisions.md) sets direction. The installed build
at `e126a9c` [passed the 0.1 readiness review](listening-evaluation.md#release-review-on-13-december-2026).
The [0.1.1 packaging checks](listening-evaluation.md#version-011-packaging-checks-on-14-december-2026)
cover the latest patch offline. See the [release notes](releases/v0.1.1.md)
for fixes and guidance on earlier event scans. Use the [OpenSpec
workspace](../openspec/changes/) for actual changes and status. Roadmap
names and later milestone numbers are planning proposals.

## Release 0.1 — complete offline analyst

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

## Later milestones

The capabilities are part of the project direction. Refine the grouping and
order after practical use. Acoustic analysis, human listening and project
integration can proceed independently once their dependencies permit.

| Tentative release | Outcome |
| --- | --- |
| 0.2 | Advanced comparisons, scientific investigation, experiment design and hypothesis verification. |
| 0.3 | Private memory, cross-session retrieval and delegated listening workloads. |
| 0.4 | [Offline acoustic analysis, filter design and simulation](acoustics.md). Report alignment confidence, compare crossover and EQ trade-offs across positions and validate complete CamillaDSP candidates at each intended rate. Check predictions against saved measurements. |
| 0.5 | Portable human listening application, starting on the development computer. Support [diagnostic listening and controlled comparisons](vision.md#choose-a-human-listening-method) with supervised preference learning. |
| 0.6 | Project and system integrations, authorized hardware sessions and dedicated measurement. [Verify the applied graph](architecture.md#dsp-capabilities-and-applied-state), compare fresh measurements with predictions and verify restoration. |
| 0.7 | Adaptive tuning with measurements, listener feedback and constrained optimization. [Verify improvements independently](acoustics.md#check-predictions-against-fresh-evidence) using held-out positions for regional claims and fresh listening trials for preferences. |
| 0.8 | Integrated observation, retrospective capture, comparison recordings and fault classification. Validate clock continuity and failure behavior before live use. |
| 1.0 | End-to-end investigations across supported capabilities and projects within explicitly authorized boundaries. |
