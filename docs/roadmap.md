# Roadmap

The [decision record](decisions.md) sets direction. Release 0.1 is agreed.
The breakdown into changes and all subsequent milestone numbers are planning
proposals. Use the [spec-driven workspace](../openspec/config.yaml) to track
actual change scope and status.

## Release 0.1 — complete offline analyst

Deliver a usable personal Codex skill backed by a reusable Python API and a
thin CLI. Start with **new, supplied recordings**. File analysis works without
hardware access, project integration or a running service. Native listening
requires a working audio presentation path. If unavailable, say so and keep
numerical findings separate. Verify successful listening and unavailable
presentation as distinct cases.

| Agreed capability | What the user can do |
| --- | --- |
| Input and provenance | Read WAV, FLAC, explicitly described raw PCM and supported compressed evidence. Preserve originals and map every derivative to source frames, channels and transformations. |
| Native listening | Ask for a direct impression or investigate a sound with excerpts, individual channels, speed changes or frequency translation. |
| Context and recovery | Bound batches, account for every presentation attempt, checkpoint receipts and judgments, and resume without losing completed work. |
| Numerical inspection | Examine peak, RMS, DC, clipping, silence, loudness and channel statistics. |
| Events and spectra | Locate likely clicks, discontinuities, gaps, impulses and ringing. Examine frequency content, harmonics and noise. |
| Visualization | Request waveforms and spectrograms when useful. |
| Comparison | Compare two recordings with basic alignment and channel analysis. Preserve the unmodified comparison and disclose uncertainty. |
| Interpretation | Distinguish heard, measured, inferred and unresolved findings. Load specialist guidance only as needed and keep simple answers short. |

**Deferred.** Advanced causal investigation, clock-drift and transfer-function
compensation, persistent investigation memory, listener delegation, acoustic
tuning, hardware operation and standalone applications belong to later
releases. Temporary listening checkpoints are part of 0.1.

## Recommended OpenSpec sequence

Plan each increment separately. The sequence follows the planning review.
Step 4 gives a proposed name to the previously unnamed second increment
of signal analysis. Introduce the skill early and exercise it as tools
arrive. Keep the final change focused on integration and release verification.

1. **Foundation** — `establish-audio-investigation-foundation`

   Establish packaging and use of the [existing WSL environment](architecture.md#development-and-target-hosts).
   Decide input support, including which compressed formats are supported,
   how raw PCM is described and how unsupported or ambiguous input is handled.
   Define the shared audio representation, source coordinates, units and
   Python/CLI boundaries. Verify sample and channel integrity and that a
   selection can be traced to the original. Every later tool needs this
   common reference.

2. **Native listening** — `add-native-audio-listening`

   Introduce a usable skill entry point, presentation and excerpt preparation
   with channel selection, speed changes and frequency translation. Include
   [accounting, receipts and recovery](research/native-listening.md#account-for-attempts-and-recover)
   in the same increment. Exercise a direct impression, transformed source
   mapping and an item too large for a fresh conversation. Check rejection
   before presentation, uncertain or partial delivery and bounded retries.
   Verify that two investigations share one conversation budget and that
   resuming after interruption in an isolated conversation preserves
   completed judgments with a fresh allowance.

3. **Numerical inspection** — `add-offline-signal-analysis`

   Expose signal statistics and channel inspection through Python and the
   thin CLI. Surface results through the skill independently of listening.
   Check values and units on known signals and confirm that the CLI and
   skill analyze the requested channels and report the results correctly.

4. **Artifact investigation** — `add-audio-artifact-analysis`

   Extend signal analysis with event candidates, spectra, harmonics, noise
   and on-demand waveform and spectrogram views. Connect candidate channels
   and source frames to excerpt preparation. Check known event positions
   against clean controls. Extend specialist guidance alongside the tools.

5. **Recording comparison** — `add-recording-comparison`

   Use the shared coordinates and channel tools for two-recording comparison.
   Provide basic alignment, original and aligned views of the comparison
   and explicit uncertainty. Exercise a known offset and an ambiguous case
   where claiming a unique alignment would mislead.

6. **Skill integration and release verification** — `add-audio-investigation-skill`

   Complete routing, progressive disclosure and end-to-end evaluation of the
   skill introduced in step 2. Verify proportionate answers, truthful reporting
   of evidence and limitations, and recovery across the release scenarios.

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
