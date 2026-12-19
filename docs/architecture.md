# Architecture

The reusable components share one repository, OpenSpec workspace, versioning
and verification process. Install the skill for personal use across projects.
The [offline path](#offline-analysis) stands alone. [Integrations](#project-integrations),
the [human listening application](#human-listening-application),
[hardware sessions](#hardware-sessions) and [observation campaigns](#observation-campaigns)
are later capabilities. The [roadmap](roadmap.md) defines the first release.

## Components and execution

| Component | Responsibility |
| --- | --- |
| Codex agent and one orchestration skill | Understand the objective, select methods, listen natively, reason about evidence and uncertainty, coordinate authorized work and decide when to stop. |
| Specialist references | Provide procedures and interpretation guidance on demand. Keep each procedure in one authoritative place. |
| Python toolkit and thin CLI | Prepare excerpts, plan offline checks, generate stimuli, compute repeatable measurements and return concise summaries with paths to details. Filters and experimental algorithms remain future work. |
| Local listening application | Present human trials, hide identities, collect responses and recover trial state. Separate browser controls from playback. |
| Observation service | Maintain rolling buffers, capture events and comparison windows, screen evidence and group signatures within agreed limits. |
| Shared integration interfaces | Describe capabilities, requests and results independently of a specific system. |
| Project-owned adapters | Bind operations to actual devices, existing control owners, evidence workflows and qualification tools. |

**WSL installation.** The [personal skill](../README.md#install-the-personal-skill-in-wsl)
links `~/.codex/skills/audio-investigation` to this checkout's `skill/`.
Invoke `$audio-investigation` explicitly. [SKILL.md](../skill/SKILL.md)
selects the method and links to [specialist procedures](../skill/references/)
as needed. The installed [helpers](../skill/scripts/) coordinate preparation
and recovery in `listen.py` and native delivery in `present.js`.
Use tools without loading their implementation as guidance. Bring selected
excerpts, relevant views and short summaries into the conversation. Leave
arrays, full event lists and logs in the appropriate workspace.

**Design guidance.** Aim for 500–1,000 tokens in the dispatcher as a
guideline. Add references, scripts and tests for concrete needs.
`apps/listening/`, `apps/observation/` and `integrations/` remain proposed
locations for later components.

## Offline analysis

The [editable install](../toolkit/README.md#install-in-wsl) exposes
`toolkit/src/audio_investigation` as `audio_investigation` and installs
`~/.venvs/audio-investigation/bin/audio-investigation`. The CLI calls the
same Python operations and returns JSON. Use either interface from any
directory without a project, device, service or Codex session. Put recurring,
error-prone operations in reusable Python functions. Use libraries directly
or temporary scripts for one-off checks.

| CLI and examples | Python operation |
| --- | --- |
| [`inspect`](../toolkit/README.md#inspect-a-recording-from-the-command-line) | `open_audio` and [source selection](../toolkit/README.md#select-frames-and-channels) |
| [`analyze`](../toolkit/README.md#measure-a-selection-from-the-command-line-or-python) | `analyze` |
| [`events`](../toolkit/README.md#locate-event-candidates) | `detect_events` |
| [`spectrum`](../toolkit/README.md#measure-spectra-over-time) | `spectrum` |
| [`plot`](../toolkit/README.md#plot-waveforms-and-spectrograms) | `plot` |
| [`render`](../toolkit/README.md#render-a-listening-copy) | `render` or `render_group` for shared gain |
| [`compare`](../toolkit/README.md#compare-two-recordings-from-the-command-line) | [`compare`](../toolkit/README.md#compare-two-recordings-in-python), [`plot_comparison`](../toolkit/README.md#plot-a-mapped-pair) and [`render_comparison`](../toolkit/README.md#prepare-matched-listening-copies) |
| [`experiment`](../toolkit/README.md#use-the-experiment-cli) | [`ExperimentPlan`](../toolkit/README.md#plan-an-offline-experiment), [`generate_stimuli` and `read_preparation`](../toolkit/README.md#prepare-offline-stimuli) |
| [`investigation`](../toolkit/README.md#exchange-the-same-json-on-the-command-line) | [`InvestigationRecord`](../toolkit/README.md#keep-an-investigation-record) |
| [`verify`](../toolkit/README.md#verify-from-the-command-line) | [`verify_predictions` and `VerificationReport`](../toolkit/README.md#verify-predictions) |

Use the [supported WAV and FLAC encodings](../toolkit/README.md#open-a-lossless-recording)
or [explicitly described interleaved raw PCM](../toolkit/README.md#describe-raw-pcm).
Each can be enclosed in **one Zstandard frame**. [Standalone MP3](../toolkit/README.md#open-compressed-recordings)
supports mono or stereo on the decoder's emitted frame grid. Encoder delay
and padding leave the pre-encoding time uncertain.

File inspection, measurements and requested PNG or WAV exports need no
listening state. For a listening claim follow [presentation](../skill/references/presentation.md)
and [recovery](../skill/references/recovery.md). Require identifiable audio
at the model and a matching saved answer.

### Source coordinates and comparisons

- Preserve the original recording. Identify the source, verify sample rate
  and channel layout and require an explicit description of raw PCM. Preserve
  native sample words where bit identity matters.
- Map every derivative and event back to the original frames and channels.
  Record units, reference levels, channel operations, timing and transform
  history, including gain, rate, speed, translation, padding and filter delay
  as applicable. Report relevant uncertainty.
- Keep the original comparison available. Release 0.1 supports one fixed
  integer delay on the comparison grid. Keep rate conversion, alignment
  and gain matching explicit and traceable. Estimate corrections on
  independent material where possible. Report ambiguous alignment and its
  consequences. Transfer-function compensation remains separate.
- The [advanced comparison](../toolkit/README.md#separate-drift-from-a-moved-edit)
  extends that default on request. Estimate one fractional offset or a
  bounded affine trend using independent local observations. Test all
  informative windows before limiting previews. Preserve estimated and
  applied models separately. Drift never extrapolates beyond supported
  centers. Use one rational map, anti-alias filters and paired reader for
  numerical levels, gain, phase, coherence and plots. Relate native event
  scans through the inverse map in A seconds. Keep native spectra separate.
- Phase and coherence use disjoint windows and provisional excitation,
  replication and contribution screens. Report circular departures and
  gaps. Bound memory with private timing replay and a second spectral
  pass. Publish requested detail only after source checks. Corrected
  timing and numerical gain stay outside matched listening copies.
- Choose a reference that preserves what is being tested. An independent
  lead-in can establish timing for a cut. Independently shifting driver
  responses can erase the relative delay at a crossover.

### Offline experiments

The analyst chooses a discriminating check and records conditions,
predictions, ordered input roles, validity controls, criteria and stopping
rules. The toolkit validates and exchanges that plan without executing
it. An optional link imports predictions from an explicitly supplied,
read-only investigation snapshot. Keep the plan and all prepared material
in the caller's private workspace. Keep intervention keys outside
concealed listening. Preparation supplies no listening credit or verdict.

A recipe defines one synthetic or selected recording control and
independent edits. Preserve the native grid and channel order, including
the original crop and decoder limitations. Preflight every RIFF extent,
byte rate and frame stride. Stream little-endian 64-bit IEEE float WAVs
without protective gain or quantization. Budget eight bytes per sample
plus headers, staging and any decoder storage. Each WAV must fit ordinary
RIFF. Reopen and verify decoded samples before publishing to a fresh
directory, with the manifest last. Individual names may become visible
before return. Handled failures roll back owned files. Crash recovery
is outside this workflow.

The manifest binds the recipe, optional plan, generator revision,
runtime versions, seeds, achieved levels, file identities and frame
maps. Expect exact sample replay in the recorded environment. Inspecting
a binding reads only the document. Later use requires explicit checks
of the supplied files. A matching variant alone cannot identify its
control, and reproducing an edit leaves the cause elsewhere open.

### From prediction to assessment

The [marker walkthrough](../toolkit/README.md#trace-a-marker-across-interfaces)
exchanges immutable snapshots. A linked plan fixes a prediction revision.
Verification checks that prefix in later history and resolves the actual
ordered input roles across each trial. The same declarations drive direct
checks, with separately attributed limits. Event displacement requires a
paired association, an explicit native clock under drift for frame limits
and a valid reference. A one-sided search can establish a coverage gap.

Record extension and verification share [spectral selectors](../toolkit/README.md#check-a-phase-prediction-across-interfaces).
An explicit named detail file is read once against the summary, retaining
only selected bins and bounded validation state. Reconstruct the window
maps on both original grids. Compare supported phase arcs modulo a turn.
Retain local departures, unsupported quantities and diagnostic values
separately. A passing aggregate cannot establish continuous stability.

An assessment cites a row and keeps all uses of its target in that
trial, including competing predictions and transitive controls. Preserve
failed and unresolved controls across larger previews and reopening.
Inspect history offline. Recheck contributing files and preparation
bindings before reuse. Only the analyst draws a causal conclusion.
Working files remain private and temporary unless explicitly exported.
Listening accounting, protected keys and pending handoffs stay separate.

### Numerical capabilities

This is the full capability model. Only the [0.1 subset](roadmap.md#release-01--complete-offline-analyst)
is committed to the first release.

| Area | Tools and outputs |
| --- | --- |
| Signal inspection | Decode container formats and raw PCM. Check sample rate and layout, peak, RMS, DC, clipping, silence, dynamic range, loudness and channel statistics. |
| Events and digital integrity | Locate transients, clicks, impulses, gaps, discontinuities, ringing, repeated or missing frames and mapping errors. Compare native words for bit identity. Rank candidates with channel and source-frame bounds for listening. |
| Spectra and noise | Examine time-varying spectra, noise floor, harmonics, interference, frequency drift and possible aliasing. |
| Comparison and timing | Estimate integer and fractional delay, clock drift and time-varying offsets. Compare aligned residuals, correlation, polarity, interchannel phase and coherence. |
| Acoustic measurements | Estimate impulse and frequency responses, phase, group delay, reflections, decay and distortion. Distinguish [direct arrivals, gated responses and steady-state behavior](acoustics.md#establish-what-the-measurement-supports). |
| Stimuli and visualization | Generate reproducible tones, sweeps, noise, bursts, impulses, channel markers and controlled defects. Retain levels, timing, applicable seeds and known event positions. Produce synchronized waveforms, spectrograms and other views on demand. |
| Design and verification | Generate candidate filters and CamillaDSP configurations. Compare calculated, simulated and measured results under the [tuning decisions](decisions.md#dsp-design-and-tuning). Check [crossover summation](acoustics.md#evaluate-a-crossover) and [predictions against fresh evidence](acoustics.md#check-predictions-against-fresh-evidence). |

**Proposed acoustic workflow.** The toolkit accepts saved measurements and
a description of the signal path. It can compare candidate graphs and
later check a prediction against independently supplied recordings. Use
the same analysis for imports and adapter captures. Keep recording, applying
a candidate and reading device state behind the project boundary.

### Development and target hosts

Use the persistent WSL environment at `~/.venvs/audio-investigation` on the
development computer. Activate it when a tool resolves SoX via `PATH`, or
use the executables in its `bin/` directly. Its README covers headless
plotting and local caches. The [toolkit requirements](../toolkit/README.md#install-in-wsl)
are a subset of this environment. It also provides librosa, pyloudnorm,
SoXR and local SoX/SoXi. Only MP3 input needs host FFmpeg and FFprobe.
Zstandard decoding uses the Python package even when the host `zstd`
command is available. Python requirements are unpinned for new recordings.
Record actual versions for reproducible experiments. Project qualification
uses the project's own tools and requirements.

Keep the full scientific environment available on the development computer,
where heavy offline processing can run. Select lightweight playback, capture
and observation components for the Carmilla Linux host according to measured
capacity and its Buildroot image constraints. Verify supported operations on
each host. Carmilla project references below are relative to their owning
repositories.

## Evidence and private memory

| Owner | Contents and lifetime |
| --- | --- |
| Each project | Originals and listening derivatives, calibration data, raw measurements, plots, configurations, stimuli, individual responses, blind keys, manifests, investigation checkpoints, experiment logs and reports. The project controls storage, access, retention and acceptance. |
| Standalone run | Preserve supplied originals. Use temporary processing and recovery files unless the user asks to keep results. |
| Future private memory | Relevant preferences, summarized observations, personalized targets, equipment characteristics, settings and calibration references. Investigation summaries may include findings, rejected explanations, unresolved questions, proposed experiments and references by path, hash or project revision. |
| This repository | Reusable code, specifications, guidance, method findings and portable checks. Keep project evidence, run state and private memory outside the repository and skill installation. |

Follow each project's existing evidence workflow. There is no central
evidence archive, skill-wide retention policy or automatic publication to
CarmillaKnowledge.

**Investigation records.** The analyst owns the question, predictions,
judgments and decisions in a [versioned record](../toolkit/README.md#keep-an-investigation-record).
The toolkit binds selected results and trial controls, checks the
contributing recordings on reuse and preserves revision order. It reads
only the supplied document for historical inspection. Each explicit
export creates a new local snapshot in the caller's workspace. The
default lifetime is in memory. An operation summary remains independent.
Only the listening checkpoint owns receipts and answers. A sighted
citation cannot resume a run or confer listening coverage. Keep the
record outside concealed handoffs, accounting and private memory.

**Verification reports.** A [prediction check](../toolkit/README.md#verify-predictions)
consumes a plan or direct record declarations, selected observations
and explicit local inputs. The caller owns the resulting immutable
report. Each trial retains its source assignments, measured support,
control graph, separate outcomes and reasons. A revision carries its
predecessors and material history. Reading a report follows no paths.
Only a separate analyst update imports trial entries and judgments.
Recheck contributing files and preparation manifests on dependent
updates. Keep reports in memory unless a fresh local export is requested.
They grant no listening credit or authority to run an experiment.

**Temporary listening state in WSL.** The toolkit keeps ledgers and
checkpoints in separate private SQLite databases outside the repository
and installation. Temporary storage can disappear.

- The **conversation** owns one [audio ledger](../toolkit/README.md#reserve-and-settle-in-the-current-conversation)
  under `/tmp/audio-investigation-<uid>/` across investigations. Keep only the
  opaque references, costs and status needed for accounting. Switching projects
  or compacting the conversation leaves its balance unchanged.
- Each **investigation** owns its [recovery checkpoint](../toolkit/README.md#checkpoint-an-investigation)
  under `/tmp/audio-investigation-runs-<uid>/<handle>/` by default or in an
  authorized external experiment workspace.
  Link its attempts to the relevant ledger by ID. Completed judgments and
  outstanding work follow the investigation across conversations. The
  destination conversation supplies the allowance.

**Long-term memory (later releases).** Automatically maintain only private
investigation memory across sessions and projects. Retrieve compact summaries
relevant to the objective, then follow references as needed. Check system,
configuration, revision and operating conditions before relying on prior
findings. Keep earlier judgments out of blind passes. Apply
[supervised preference learning](decisions.md#listener-preferences)
when interpreting a listener's choices.

**Proposed storage.** Keep human-readable records under
`~/.local/share/audio-investigation/` in `listener/`, `systems/` and
`investigations/`, separate from the skill and Python environment. A
rebuildable SQLite index could support selective lookup. Layout, formats and
review controls remain open.

## Project integrations

| Level | Available work |
| --- | --- |
| A · None | Analyze files, compare signals, investigate saved evidence, plan experiments and prepare DSP candidates independently. |
| B · Knowledge | Selectively read project descriptions of signal paths, equipment, tools, constraints and evidence conventions. |
| C · Executable | Use supported status, preflight, capture, playback, configuration, observation, restoration and evidence lookup operations within authorization. |

**Passive discovery is mandatory.** Discovering a project must never execute
its code, contact a device or start a service. Each operation is optional.
Availability grants no permission to invoke it, including a status query
that would contact equipment.

Use YAML for metadata and capabilities, Markdown for context and a CLI
exchanging structured JSON requests and results across projects. Use the
Python API for direct computation. Pass audio and large arrays through files
or appropriate existing streams.

**Proposed convention.** A project could expose
`.audio-investigation/project.yaml`, related capability declarations, system
documentation and an optional executable adapter. Paths, schema and command
contracts are open. Reuse compatible tools such as audioGuard's acquisition
runner or the integrity runner described in `motu-test/README.md`. Reuse the
project's checkers for its qualification decisions.

### DSP capabilities and applied state

**Proposed.** Describe the target graph in passive metadata. Include input
and output mapping, processing rates, supported stages, delay and gain
resolution, FIR length and format, protection, latency and resource limits.
A standalone caller can supply the same description. Keep unverified
assumptions visible in offline simulations.

For each intended processing rate, validate the **emitted** CamillaDSP
configuration and referenced coefficients together. Trace each input
through mixing, gains, polarity, delays, IIR and FIR stages to its outputs.
Use a separate impulse on each input to check the rendered routes and
responses against the design, including outputs that should stay silent.
Check stability, driver protection and [end-to-end latency](acoustics.md#driver-alignment-and-end-to-end-latency).
Reject candidates with unsupported stages, missing kernels or coefficients
for the wrong rate. Compare responses at the same frequencies in Hz and
delays in seconds across rates.

At each rate also check identical L/R, opposite-polarity L/R and concurrent
independent sources such as music and navigation. At each intermediate sum
and output, derive the expected signal, cancellation and channel isolation
from the declared routes and gains. Use the input bounds and correlation
assumptions to bound the combined peak. Report headroom as the margin to
that stage's limit. Independent sources can still peak together.

For example, a hypothetical mono subwoofer mix $(L+R)/2$ preserves the
level of identical inputs and cancels equal inputs of opposite polarity.
With identical inputs, an unscaled $L+R$ would be 6.02 dB above either
input before clipping.

For linear time-invariant paths starting at rest, superposition of the
filtered inputs suffices. For nonlinear or history-dependent behavior,
check simultaneous inputs at different levels, in different sequences
and from specified initial states. Flag behavior the offline model cannot
establish. Verify live rate transitions separately under the owner's procedure.

During an authorized session, keep the baseline, proposed graph, application
result and observed state distinct. Bind each capture to the graph and
coefficient identities, rate, routes and gains in effect at capture time.
Reconcile readback with the proposal and a pilot capture. A successful
command alone cannot establish what ran. If the state changes or cannot
be verified, pause affected work, keep the evidence and withhold attribution
to that candidate. Follow the [session restoration rules](#hardware-sessions)
on completion or abort.

### Cross-project investigations

A system integration such as Carmilla may coordinate independently usable
components for an end-to-end question. Select one primary project to own the
investigation and its evidence. Reference other projects' evidence in place. Load only
relevant components. Preserve each participant's permissions, device
ownership and acceptance procedures. Combining adapters cannot expand
authority.

Resolve shared resources through existing owners, including the MOTU capture
clock and Controller-managed graph. Keep the dashboard metrics API read-only
(`HeadunitDashboard/README.md`). Coordinate live graph changes through the
owners described by
`CarmillaController/openspec/specs/protected-graph-transitions/spec.md`.
If a capability is unavailable or ownership conflicts remain, explain the
limit and continue independent analysis.

## Human listening application

The skill can launch and control a portable local web application on demand.
Target the development computer first, then the Carmilla Linux host, with
interchangeable playback integrations. A browser on a computer, phone, tablet
or DUDU7 acts as a remote control. The playback engine owns presentation
through the selected audio path.

Choose three dimensions independently. For example, a listener may control
playback while a local algorithm chooses the next pair from a fixed set.

| Dimension | Choices |
| --- | --- |
| Interaction | Conversational guidance and descriptions in chat. Listener-controlled anonymous switching, replay and responses at the listener's pace where permitted. Agent-controlled timed presentation and response prompts. |
| Execution | Predefine trials and evaluation criteria, let a local algorithm select trials within the approved plan, or have the agent review intermediate results and design further comparisons or experiments. |
| Candidate generation | [Fixed, bounded or agent-expanded candidates](decisions.md#adaptive-optimization), subject to validation and session authority. |

Apply the selected [listening method](vision.md#choose-a-human-listening-method).
Conceal identities, parameters, measurements and expectations during blind
trials. Validate prepared-file switching separately from live DSP switching.
Record interruptions and playback faults separately from judgments.

Save state and responses incrementally in the project experiment workspace
or standalone temporary workspace. A locally executable authorized run may
finish if the conversation ends, within the original limits. Checkpoint and
pause where progress requires agent judgment. Timeouts, stop controls and
restoration must work independently of the conversation.

## Hardware sessions

**Authorization is per session and environment.** Establish the objective,
permitted equipment and actions, operating limits, stop conditions and
restoration expectations from instructions and available evidence. Ask only
for material missing information. Within scope, the coordinator can choose
and repeat experiments without per-experiment approval. Delegated listeners
receive saved excerpts only.

Pause affected work if the scope must expand, physical intervention is
required or conditions can no longer be verified. Preserve results. On
completion or abort, restore changed state, verify it against the baseline
and report anything unverified. History can span sessions. Permission expires
with the session. These plans authorize no hardware access or production
changes.

Include all three environments in the design. Load guidance for the selected
setup only.

| Environment | Intended work |
| --- | --- |
| Isolated electronics bench | Digital integrity, clocking, routing, converter characterization, fault reproduction and firmware comparison. |
| Active acoustic measurement | Driver measurements, microphone calibration, crossover summation, time alignment and EQ verification. |
| Installed vehicle | Listening-position tuning, cabin response, road and HVAC noise, rattles, interference and playback in actual use. Correlate with vehicle telemetry when synchronized evidence exists. |

### Acquisition modes and workflow

Share analysis tools across both modes. **Implement dedicated measurement
first.** It uses a temporary measurement configuration for controlled sweeps,
driver characterization, crossover development, alignment and EQ calibration.
Preserve the baseline and verify restoration. **Integrated observation**
investigates intermittent faults during ordinary operation. Preserve the
running signal path, capture ownership and clock timing. Flag incomplete
coverage when the observer falls behind. Neither mode was validated with
the microphone on the installed system during planning.

**Proposed procedure.** Keep experiment design independent of equipment.
Reuse the project's compatible ownership, interlock, recording, playback
and recovery tools.

1. Define the question, expected evidence, controls, authorized changes and
   stopping conditions. Identify current device and service owners. Save the
   original configuration and establish a restoration path before changes.
2. Verify applicable operating conditions. For isolated fault work confirm
   amplifier disconnection or independent inhibition. Active acoustic playback
   needs separately authorized conditions. Verify actual channel mapping in a
   short pilot capture before relying on routing readback.
3. Arm recording before finite playback. Capture the stimulus, relevant
   context and tail, timing markers, status and logs using project conventions.
   Check dropouts, clipping, channel swaps, incomplete coverage and lost
   synchronization. Distinguish invalid attempts from valid runs.
4. Analyze and adapt within scope. Provide independent timeouts and recovery
   even if the conversation fails. Complete the session restoration checks.

Relevant examples in audioGuard are `bench/pre_asrc/hw/h3_static.py` for
ownership and restoration, `bench/mvp_playback_acquisition.py` for finite
capture and `bench/pre_asrc/hw/deadman.sh` for fallback recovery. Check
`CarmillaDSP-Buildroot/docs/motu-624-notes.md` and
`CarmillaDSP-Buildroot/README.md` against the installed system before relying
on these examples.

### Microphone and calibration

**Known setup at planning time.** A Sonarworks SoundID Reference measurement
microphone connects directly to a MOTU 624. Local calibration data exists in
the Carmilla workspace under `sonarworks/`. No download is needed for the
supplied data. Keep profile identifiers, files and checksums with the owner.
The 0° profile uses `<id>_cal_0degree.txt`. The 30° and 90° profiles use
`<id>_cal_Sonarworks_<angle>degree.txt` and corresponding binary filenames
with the `.swmic` extension.

**Offline observation, 12 December 2026.** The 0°, 30° and 90° TXT profiles
each had 300 numeric frequency/value pairs with strictly increasing frequencies
from 20 Hz to 20 kHz. The 0° and 30° files were byte-identical. The 90° file
differed. The original check recorded SHA-256 digests. Keep the labels and
originals intact. Matching content alone cannot establish an error. Binary
profiles for 30° and 90° were inventoried only. No 0° binary was supplied.

For acquisition, verify microphone ID, actual MOTU input, routing, preamp
gain, pad and phantom-power state. Record position, orientation and selected
calibration file and hash. Match the profile to the geometry. Confirm the
response sign convention and whether an import already includes calibration
so the curve is applied once. Preserve the raw recording. Two-column files
alone establish neither absolute SPL nor phase calibration. See the
[Sonarworks microphone profile guide](https://support.sonarworks.com/hc/en-us/articles/360021658579-Sonarworks-measurement-microphones-and-calibration-profiles).

### Timing and reference choices

**Proposed.** Capture the microphone and a digital timing reference in one
MOTU multichannel recording. Specify the tap relative to CamillaDSP and the
crossover. Verify active routes, the common reference and timing accuracy
on real samples. Simultaneous capture remains unproven for this setup.

| Question | Candidate reference |
| --- | --- |
| Crossover summation and relative driver delay | Common pre-crossover signal that preserves differences between drivers. |
| One driver's acoustic path | The driver's post-DSP feed within its usable band. |
| Did a switching click reach the digital outputs? | Microphone plus relevant post-DSP feeds. The fixed 48 kHz graph has five in principle, left and right tweeters, left and right midwoofers and a mono sub. Unused playback lanes are silent. |
| Complete source-to-listener latency | Independently observed source event and microphone with verified timing relationship. |

**Ownership constraint.** In the documented Carmilla setup,
`carmilladsp_capture_clock.py` runs `arecord` on the MOTU capture stream,
sending samples to `/dev/null` while the hardware timer paces loopback.
Check the active owner before planning acquisition. A second recorder cannot
assume the stream is free. The helper and `fixed-48k.yml` are under
`CarmillaDSP-Buildroot/board/lattepanda/mu/rootfs-overlay/` in `usr/libexec/`
and `etc/camilladsp/` respectively.

**Candidates for integrated capture.** Evaluate whether the passive ALSA
observer in `CamillaWatchdog/tools/aggregate_capture.py` applies to the MOTU
stream, or use a bounded, nonblocking buffer supplied by the existing clock
owner. Keep recording work off the playback and clock paths. Demonstrate
under load that slow or failed writers leave clock supervision and playback
unaffected. Report lost or incomplete recordings.

## Observation campaigns

Support controlled reproduction, automated variation within authorized
conditions and passive observation during ordinary operation. Only an
explicitly scoped long-running session may outlive the conversation. Establish
duration, resource and project storage limits, permitted inputs, independent
stop conditions and restoration before starting. **Microphone recording
requires explicit authorization.** Observation alone permits no system
changes or active fault reproduction.

### Capture and comparison

Maintain rolling history for selected audio channels and relevant telemetry.
Preserve context before and after automatic triggers or a manual “I heard
something” marker. A button press identifies a retrospective search region.
Use the signals and verified timing relationships to locate the event.
Potential triggers include transients, gaps, source switches, clock or buffer
anomalies and system state changes.

Collect comparison recordings automatically within project storage limits.
Include matched instances of similar events and independently sampled
windows, including ones the detector missed or left unflagged. Verify them
before using them as clean controls. Keep all recordings, telemetry, trial
details and event evidence in the owning workspace.

**Proposed defaults.** Start with 20 seconds before and 10 seconds after a
trigger. Merge overlapping windows while retaining individual markers. The
audioGuard review `docs/reviews/source-clocked-first-failure-recorder-20261205.md`
illustrates how to separate diagnostics from real-time work. The rolling
audio recorder still needs engineering and validation.

### Analysis choices

| Mode | Behavior |
| --- | --- |
| A · Deferred | Collect evidence for later investigation. |
| B · Continuous numerical analysis | **Normal mode.** Characterize events locally, extract features, group signatures, find unusual cases and prioritize representative recordings. No automatic agent investigation. |
| C · Autonomous investigation | **Explicitly authorized campaigns only.** If the runtime supports it, use agent reasoning and selective native listening for significant or unfamiliar findings. Preserve listening budgets, delegation rules and session limits. |

Compare recurring signatures across investigations in light of equipment,
configuration and operating conditions. A match suggests a hypothesis.
Retain ambiguous and unfamiliar cases for review. Check representative
examples, outliers and occasional independent samples for misses and grouping
errors. Private memory may hold findings and references. Detailed evidence
stays with the project.
