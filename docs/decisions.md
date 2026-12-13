# Decisions

The baseline comes from the planning review of 12 December 2026. A confirmed
direction can describe a future capability. Check [the roadmap](roadmap.md)
for release scope and [OpenSpec](../openspec/config.yaml) for specifications
and active changes.

| Status | How to use it |
| --- | --- |
| Confirmed | Treat as established project direction, including agreed defaults. Record the reason when a later decision supersedes it. |
| Proposed | A starting point for design or validation. It can change without reopening the underlying goal. |
| Observed | A result tied to particular inputs, equipment or conditions. Keep the limits of the observation attached to it. |
| Open | A choice or validation still outstanding. Preserve uncertainty until resolved. |

## Confirmed decisions

The original choices used letters in several independent groups. Release option
**B** means **the complete offline analyst**. It does not select investigator
mode or imply a particular depth of investigation, level of integration,
listening position or degree of autonomy.

### Product and ownership

| Decision | Consequence and rationale |
| --- | --- |
| [Fault investigation and sound quality engineering](vision.md#start-with-the-question) | Support general audio work and Carmilla. The objective can range from a direct impression to verified production collaboration. Keep analyst and investigator work possible from saved evidence. |
| [Complete offline analyst in 0.1](roadmap.md#release-01--complete-offline-analyst) | Deliver a usable personal skill plus independent Python and CLI access. Include temporary listening recovery. Keep devices, projects and running services optional for file work. |
| [One small orchestration skill](architecture.md#components-and-execution) | Keep reusable components together. Load specialist guidance progressively and scale work and retained outputs to the question. |
| [Traceable analysis](architecture.md#source-coordinates-and-comparisons) | Preserve originals and unmodified comparisons so a transformation cannot silently remove the effect under investigation. Distinguish perceptions, measurements, inferences and uncertainty. |
| [Three integration levels](architecture.md#project-integrations) | Support standalone, knowledge-only and executable use. Discover passively. Combine projects through shared interfaces while preserving each owner's authority, evidence and qualification process. |
| [Private memory only](architecture.md#evidence-and-private-memory) | Retrieve relevant summaries and references across sessions. Projects retain detailed evidence. Standalone processing is temporary by default. Keep both evidence and personal memory outside this repository. |

### Investigation and autonomy

| Decision | Consequence and rationale |
| --- | --- |
| [Mechanism identification by default](vision.md#investigate-a-cause) | For root-cause work, explain how the effect arises. Pursue causal verification when practical, warranted and authorized. Report the depth supported by the evidence. |
| [Bounded listening with recovery](research/native-listening.md#account-for-attempts-and-recover) | Account for every attempt and preserve completed work. A missing presentation cannot count as a listening judgment. The numerical budget remains provisional. |
| [Conditional listener delegation](research/native-listening.md#delegation-boundaries) | Keep simple requests local. Authorized workloads can use isolated contexts when supported. The coordinator retains responsibility and equipment authority. |
| [Session-based hardware authority](architecture.md#hardware-sessions) | Cover the bench, active acoustic work and installed vehicle. Adapt within verified limits, stop affected work when conditions fail and verify restoration. |
| [Dedicated measurement first](architecture.md#acquisition-modes-and-workflow) | Share analysis across acquisition modes. Validate integrated observation separately because it must preserve the live signal path, ownership and clock. |
| [Continuous numerical observation by default](architecture.md#analysis-choices) | Deferred collection is also supported. Autonomous agent review requires explicit campaign authorization and runtime support. Microphone capture needs its own explicit permission. |
| [Portable local human listening application](architecture.md#human-listening-application) | Start on the development computer. Keep interaction, trial selection and candidate generation independent. A local run can continue only within authorized limits. |

### DSP design and tuning

**Confirmed.** Combine measurement, design and listening. Support parametric
EQ, FIR and IIR filters, crossover design, polarity, acoustic delay, subwoofer
integration, target curves and optimization across listening positions.
Generate candidate CamillaDSP configurations and sample-rate-specific
coefficient sets. Candidate generation grants no permission to play stimuli,
change live settings or deploy.

1. Establish an acoustic and technical baseline from measurements and the
   user's objective. Record constraints and material uncertainty. Preserve the
   baseline and compare candidates on the same material under comparable
   conditions.
2. Separate **calculated** filter behavior, **simulated** predictions using a
   model or recorded responses and **measured** behavior after application.
   Check stability, sample-rate compatibility, routing and headroom for the
   intended graph.
3. Use listener feedback on tonal balance, bass integration, vocal presence,
   treble comfort, spatial presentation and dynamics. The user decides
   subjective trade-offs within engineering constraints. Model impressions
   can supply an additional observation.
4. Recheck each meaningful adjustment against the baseline. Verify the
   intended improvement and look for regressions. For predictions alone,
   identify what still requires measurement or listening.

#### Listening positions

| Confirmed strategy | Scope |
| --- | --- |
| A · Single position | One specified microphone location. |
| B · Driver-focused region | Natural head movement around the driver's position. |
| C · Shared listening | Driver and front passenger only. Rear seats are out of scope. |
| D · Multiple profiles | Different tunings for situations such as driving alone or sharing the front seats. |

**Proposed methods.** Start with the driver-focused region for Carmilla. For
shared listening, allow adjustable seat weights and report each seat alongside
the combined objective. Use fixed, time-referenced measurements for phase,
alignment and crossover summation. Moving-microphone magnitude averages
can inform tonal balance but cannot establish relative phase. Separate
repeatability at one point from variation across [nearby positions](acoustics.md#compare-candidates-across-positions)
before choosing EQ. Reserve independent positions to check claims about
a region.

#### Target curves

Support established references, custom curves such as bass shelves or tonal
slopes, targets derived from measured system capabilities and targets learned
from listening comparisons and repeated measurements. These four approaches
can be used individually or combined. Compare response error, phase coherence,
maximum boost, headroom, distortion, latency, filter complexity and consistency
across positions against the listener's objective.

### Listener preferences

**Confirmed supervised learning.** Remember explicit preferences in context.
Automatically retain summaries of experimental observations and develop
tentative hypotheses in private memory. **Ask for confirmation before adopting
an inference as an established preference.** Keep stated preferences, observed
choices and hypotheses distinct. Allow inspection, correction and removal.

Scope preferences by system, tuning profile, seat and listening conditions.
A repeated choice while driving can motivate a new comparison without changing
the stationary listening profile. Individual responses stay with the project.
Use the [human listening methods](vision.md#choose-a-human-listening-method)
appropriate to the claim.

### Adaptive optimization

| Confirmed level | Scope |
| --- | --- |
| A · Fixed candidates | Select among previously generated and validated configurations. |
| B · Bounded generation | **Normal adaptive mode.** Generate within agreed parameter ranges and constraints. Validate each complete candidate before playback. |
| C · Agent-directed expansion | Reconsider the search space or add parameters and experiments. Obtain an extension before exceeding session authority. |

Start from the baseline. Define the objective, adjustable parameters, ranges,
validation and stopping conditions. Variables may include crossover frequency,
relative delay, gain, EQ and target shape. Preserve driver protection,
stability, routing, headroom and other system constraints throughout.

**No reliable preference is a valid outcome.** Stop when further comparisons
are unlikely to resolve the decision. Verify any promising candidate
independently against the baseline with fresh comparisons before recommending
adoption. Experimental selection, confirmed listener preference and authority
to deploy are three separate decisions.

**Open methods.** Consider adaptive staircases for thresholds, paired
comparisons, adaptive ranking, Bayesian optimization and checks for
inconsistent responses. Algorithm selection remains open.

## Offline implementation on 13 December 2026

The 0.1 development build uses the [explicit personal skill](../README.md#install-the-personal-skill-in-wsl)
at `~/.codex/skills/audio-investigation` and the [editable toolkit](../toolkit/README.md#install-in-wsl)
in `~/.venvs/audio-investigation`. The [command and Python examples](architecture.md#offline-analysis)
cover the installed operations. [WAV, FLAC and described raw PCM](../toolkit/README.md#open-a-lossless-recording)
can also arrive in a single Zstandard frame. [MP3](../toolkit/README.md#open-compressed-recordings)
uses a standalone stream and decoded coordinates.

The [listening budget](research/native-listening.md#plan-a-conversation-budget)
uses provisional defaults. The installed caller's 1 MiB base64 item
limit is separate from the conversation allowance and the [4 MiB planning
example](../toolkit/README.md#plan-listening-work-offline). The [synthetic
observations of 12 December](research/native-listening.md#what-the-experiments-found)
apply to that model, interface and material. The [0.1 readiness review](listening-evaluation.md#release-review-on-13-december-2026)
passed for `e126a9c` on the tested WSL installation and single-item audio path.

## Proposals and open questions

The following work refines the confirmed direction. Observations are
documented alongside the methods they inform.

| Area | What remains to decide or verify |
| --- | --- |
| [Release verification](roadmap.md#verification-strategy) | Repeat affected checks when the model, interface or installation changes. The [later milestones](roadmap.md#later-milestones) remain tentative. |
| [Native listening experiments](research/native-listening.md#what-the-experiments-found) | Validate the audio budget and context isolation, investigate late misses and replicate stereo results as the interface evolves. |
| [Project interfaces](architecture.md#project-integrations) and [private memory](architecture.md#evidence-and-private-memory) | Decide adapter paths, capability schema and command contracts. Select long-term storage formats and controls for reviewing and revising preferences. |
| [Acoustic methods](acoustics.md) | Evaluate alignment confidence, filter compensation limits and prediction errors against repeat measurements. Keep the estimator, position layout, band definitions and numerical cutoffs provisional. Consider simultaneous microphones if changes over time confound sequential measurements. |
| [Interoperability](acoustics.md#independent-checks) | Evaluate offline import of Room EQ Wizard (REW) exports with known calibration, timing and processing history. Format support remains open. Benchmark any optional DSP backend against independent cases before adding a dependency. |
| [Listening application](architecture.md#human-listening-application) | Select interfaces, algorithms and playback integrations. Validate live switching fidelity and interruption recovery within session limits. Evaluate simulated headphone auditions only as a way to narrow candidates for in-seat trials. |
| [Acquisition](architecture.md#timing-and-reference-choices) | Verify microphone input, calibration use, dedicated routing and the common timing reference. Determine operating limits per session. Validate clock continuity and writer failures separately for integrated capture. |
| [Campaigns](architecture.md#observation-campaigns) | Validate triggers, timing, resource budgets, comparison sampling and signature grouping. Determine how an explicitly authorized campaign requests agent review when supported. |
