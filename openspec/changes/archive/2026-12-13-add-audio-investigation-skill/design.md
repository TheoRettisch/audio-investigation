# Design

## Context

### Gap analysis against release 0.1

The [agreed scope](../../../../docs/roadmap.md#release-01--complete-offline-analyst)
is an offline analyst for new supplied files. The [decision record](../../../../docs/decisions.md#product-and-ownership)
calls for one small skill. The five roadmap changes and an additional
calibration change are archived. This review compares their verification
notes, the current specifications and the implementation at `7f2d359`.
It makes no new claims of presentation, measured performance or release
readiness.

| Area and existing contracts | What is present | What remains for the sixth increment |
| --- | --- | --- |
| [Input](../../../specs/recording-input/spec.md), [selection](../../../specs/source-selection/spec.md), [access](../../../specs/offline-recording-access/spec.md) | [Foundation checks](../2026-12-12-establish-audio-investigation-foundation/tasks.md) cover read-only WAV, FLAC, described raw PCM, one Zstandard wrapper on those formats and standalone MP3 on its decoded grid. | Verify that a follow-up still addresses the same bytes **and interpretation** after changing tools. The planning notes still call format and command choices open. Direct users to the implemented contracts. |
| [Native listening](../../../specs/native-listening/spec.md) and [excerpts](../../../specs/listening-excerpts/spec.md) | [Step 2](../2026-12-12-add-native-audio-listening/tasks.md) introduced the skill, verified presentation, transforms and concealed trials. Python and CLI can render independently. | The dispatcher has overlapping routes for a targeted impression, comparison, concealment and resume. It lacks an explicit export-only route. Loading worked diagnostic examples too early can prime a listener. |
| [Budget](../../../specs/listening-budget/spec.md) and [recovery](../../../specs/listening-recovery/spec.md) | The private ledger, item receipts, append-only answers, interval unions and verified continuation exist. Earlier isolated continuation is recorded in [open questions](../../../../docs/open-questions.md#native-listening). | The skill can lose the event association or the intended end of a split append. Handoff eligibility differs from completion. Check those distinctions after reopening, including exhaustion and missing delivery. |
| [Statistics](../../../specs/signal-statistics/spec.md), [loudness](../../../specs/integrated-loudness/spec.md) and [offline operations](../../../specs/offline-signal-analysis/spec.md) | [Step 3](../2026-12-13-add-offline-signal-analysis/tasks.md) checked cropped measurements, unavailable LUFS and simulated listening. | The caller owns matching actual analysis support to a listening view. A solo, whole-file validation, gated subset and heard mix have different scopes. Verify both arguments and answers. |
| [Events](../../../specs/artifact-candidates/spec.md), [spectra](../../../specs/spectral-analysis/spec.md) and [images](../../../specs/signal-visualization/spec.md) | [Step 4](../2026-12-13-add-audio-artifact-analysis/tasks.md) traced a marker through both views and a live mix and slow solo. The fixture design was known. Middle-item loss was simulated. | Test fresh routing, a translated follow-up, limits of a reduced image and a plausible competing interpretation. Previous receipt does not verify the current installed workflow. |
| [Comparison](../../../specs/recording-comparison/spec.md) and [alignment](../../../specs/recording-alignment/spec.md) | [Step 5](../2026-12-13-add-recording-comparison/tasks.md) checked an independent reference, mapped exports and live sighted copies. Its text-only check was simulated. | Exercise refusal of an unsupported alignment through the skill, followed by new evidence. Distinguish an unavailable export on a successful command from a published file. |
| [Calibration](../../../specs/artifact-calibration/spec.md) | [Calibration](../2026-12-13-calibrate-audio-artifact-detection/tasks.md) ended with **insufficient evidence** separately for family-first ranking and wider repeat search. The [active validation change](../../validate-audio-artifact-detection/proposal.md) has its own admission rules. | Keep revision 1, class order, ten places across channels and 64/128/256-frame repeats. Demonstrate omitted-event recovery. General shortlist quality remains unresolved. The 12 reserved sessions stay closed to this work. |
| Personal installation and documentation | [Installation instructions](../../../../README.md#install-the-personal-skill-in-wsl), nine specialist files, a linked skill and an editable WSL toolkit exist. The package identifies itself as `0.1.0.dev0`. | A link on disk cannot prove discovery. The examples and historical walkthroughs lack a single release decision covering the current installation. Demonstrate explicit invocation and independent file use outside the checkout. |

The apparent conflicts concern scope and timing. “Listen first” applies
to an impression, while a targeted translation needs a source spectrum.
“No preparation without presentation” protects a listening request,
while an explicit WAV export is independent file work. “Start with the
full recording” describes the requested extent, even when it takes
several batches. Preserve the [smallest sufficient answer](../../../../docs/vision.md#give-the-smallest-sufficient-answer)
throughout.

## Goals / Non-Goals

**Goals**

- Make method selection and the transition between methods observable in
  the installed skill. Preserve enough evidence to audit an answer without
  turning a simple question into a report.
- Close the two recovery gaps using existing private state. Verify the
  [skill](specs/audio-investigation-skill/spec.md) and [recovery additions](specs/listening-recovery/spec.md)
  against the preceding contracts.

**Non-Goals**

No second skill, workflow engine, model inside the toolkit, new analysis
algorithm, public API redesign or durable investigation store. Keep basic
alignment to one fixed integer offset on the comparison grid. Follow the
[proposal exclusions](proposal.md#impact). Version changes, tags, installation
on another host and publication are separate decisions.

## Decisions

### 1. Keep one dispatcher and put each procedure in one place

Use the existing explicit invocation policy in [openai.yaml](../../../../skill/agents/openai.yaml).
Keep [SKILL.md](../../../../skill/SKILL.md) to scope, route precedence,
essential safeguards, stopping and reporting. Treat the [suggested size](../../../../docs/architecture.md#components-and-execution)
as guidance. Evaluate which references and actions the caller actually
used. A word count or a second classifier cannot establish good routing.

Use relative links inside the installed skill. Give the following
[references](../../../../skill/references/) distinct responsibilities.

| Objective or constraint | First action and specialist guidance |
| --- | --- |
| Concealed work or a run handle | Establish listener versus coordinator first. `pairs.md` governs protected responses. Only the coordinator opens `coordinator.md`. Use `recovery.md` before any replay or new preparation. |
| Direct impression, including a specified passage | `presentation.md` owns the native path, minimal selection, balance, call, observation and save. Put enough neutral selection guidance here to avoid reading worked diagnostic answers first. |
| Metadata, levels or channel relationships | Use `inspect` directly for metadata. `signal-analysis.md` owns numerical selection, `analyze`, units, programme weights and evidence matching. Link to one shared convention for time conversion. |
| Possible event or gap | `artifacts.md` owns `events`, search support, full detail, controls and source verification. Follow a chosen event into `diagnostics.md` only if a listening check helps. |
| Frequency or visualization | `spectra.md` owns `spectrum`, harmonics, noise, uncertainty and `plot`. Go straight to a requested view. Use a waveform for edges and a spectrogram for changing bands. |
| Transformed listening or export | `diagnostics.md` owns solo, mid/side, speed, translation, gain, control and inverse maps. Use offline `render` for a file alone. Use presentation only for listening. |
| Two recordings | `comparison.md` owns `compare`, reference choice, supported bases, requested exports and matched sighted follow-up. A concealed pair uses the protected route. |
| Failure, budget hold or interruption | `recovery.md` owns reconciliation, long requests, continuation, private review and cleanup. Link from the relevant stopping points. |

Resolve attachments to readable local bytes. Request only missing facts
that change the result, such as a raw layout, channel numbering, time
origin or channel correspondence. Continue independent work. Never run
project code, start a service or infer equipment authority from a file.

For mixed work, save an initial judgment before exposing results or worked
examples where feasible. Respect explicit sequencing and disclose clues
already supplied. For a requested transformation alone, go directly to
that condition. Follow a conflict or precision request with the smallest
check likely to distinguish the alternatives. Stop when answered, evidence
runs out or additional work cannot change the conclusion. Avoid a fixed
sequence of scans, plots and listening passes.

### 2. Join evidence at the original selection

Use existing summaries and verified maps. An additional global result
format would duplicate the toolkit contracts.

- Resolve decimal seconds exactly, floor the start and ceil the exclusive
  stop on each source clock. Check caller arguments **and** returned
  SHA-256, format or raw description, decoder timeline, rate, absolute
  frames, ordered source indices, roles and mix weights. Preserve unknown
  roles and MP3 delay and padding caveats. Never measure a listening copy
  as a substitute for the original.
- Carry relevant detector settings, scan and candidate IDs, spectral
  support, actual image reduction, comparison ID, pair, basis and both
  origins. Keep unshifted results and separate requested conversion,
  alignment and gain changes. Verify status, actual files and paths before
  claiming export. Keep full detail and intermediate files private.
- For listening, trace applied gain, rate, speed, band and signed shift,
  padding, filter edges and uncertainty through each output map. Use
  shared gain on comparable copies. Preserve the event separately from
  surrounding context. A perceived time or image column narrows the search.
  Verify exact claims on the source.
- In an existing sighted run, `Run.examined` checks the item and containment
  but receives no measurement result. Leave it untouched by default.
  Credit only verified matching contributions and actual examined frames
  after success. Report unlike views separately. Keep analyses, plots
  and keys away from concealed listeners.

Answer the question first. Use natural language to distinguish who heard
what under which conditions, measurements with scope and units, plausible
interpretations and what remains open. Label prompted or transformed-only
cues. Keep incidental findings secondary. Report relevant gaps even if
the answer is short. Do not equate perception with human audibility,
preference, a mechanism or project acceptance.

### 3. Preserve the request when a run outlives the answer

In [listen.py](../../../../skill/scripts/listen.py), `prepare` currently
returns the event association only in its response. Follow the precedent
of [matched preparation](../../../../toolkit/src/audio_investigation/recovery.py),
which saves the comparison association with each render. A failed append can
retain a committed prefix. [Coverage](../../../../toolkit/src/audio_investigation/_coverage.py)
can describe only registered items. Reconstructing the initial request
from that prefix, a rounded time or a current rank is unsafe.

- For sighted split preparations retain the intended absolute extent
  with each committed item under its existing parent identity. For a
  detected event attach the compact checked candidate association and
  per-item intersection in the same commit, including context-only
  windows. Derive these from the validated selection and render maps.
  Keep full scans separately when needed. Use optional private metadata
  in the saved render, as for matched copies. This avoids a schema change,
  a second checkpoint or a full scan in every item.
- Provide a private sighted review through the installed helper. Verify
  source and render identity, bounds, channel, margins and intersections.
  Hold inconsistent links. Compare intended extent with the union of
  registered windows **per parent** before evaluating delivery and answers.
  Report a missing tail separately. If nothing committed, report failed
  preparation without inventing a run. Reconcile uncertain work before
  preparing uncovered portions. Never retry a whole request to recover
  one passage. Preserve independently committed items on append failure.
- Keep `Run.handoff()` restricted to opaque references. After listening,
  use private `Run.review()`, `pending()`, `verify()`, attempts and
  coverage to account for answered, delivered only, unheard, exhausted
  and numerically examined work. A handoff can be empty despite unanswered
  work. Preserve item status even if overlap covers every frame. Keep
  protected review in its existing separate context. Do not expose private
  review data to a fresh listener.

Use [presentation](../../../../skill/references/presentation.md) for all
native calls. No identifiable path at outset means no automatic preparation
or attempt. Check one conversation ledger across runs, directories and
compaction. Include outstanding reservations and charge actual rendered
frames × channels × 4 bytes, including repeated overlap and padding.
Ordinary work stays below 20 MiB, with 20 through 25 MiB reserved for
eligible finishing or retry work. These are provisional defaults. The
installed caller's 1 MiB base64 item limit is separate from both this
budget and the toolkit's illustrative 4 MiB transport example.

Split long items with overlap, keep the required bandwidth and checkpoint
the rest. Reserve before dispatch. Present one item per identifiable
result. Charge each possible call once and release only proven non-calls.
Match receipt and response by run, item and attempt before claiming a
judgment. Stop on unknown usage, uncertain persistence or changed evidence.
After calls settle, reconcile before retrying only eligible items with
fresh IDs and budget checks within the saved limit. Keep previous charges
in place and use the destination balance. A new handle, thread hint or
compaction cannot establish isolation. Use a user-initiated clean handoff
when needed. No automatic chat creation or listener delegation.

### 4. Verify the installed product at the boundaries

Build on [the installed evaluation guide](../../../../docs/listening-evaluation.md).
A second integration harness would repeat existing calculations and still
miss poor tool selection. Use focused extensions for code paths, then
inspect real prompts, context loaded, calls, returned evidence, answers
and side effects. Keep prompts separate from the evaluator's key.

| Boundary | Existing protection to reuse | Additional evidence needed |
| --- | --- | --- |
| Input, measurement, transformations and plots | [Toolkit tests](../../../../toolkit/tests/) cover precision, clocks, levels, gates, events, spectra, encoded probes and maps, alignment, exports and errors. | Verify the installed caller bound the requested view and used the returned values. Put decoys outside the selection. Compare to independent fixture facts before comparing CLI JSON to Python. |
| Budget and failure handling | `test_budget.py`, `test_ledger.py` and `test_recovery.py` cover historical frame arithmetic, splits, reservations, simulated compaction, conflicts, overlap and isolated continuation. | Check the skill's actual decisions and wording on a hold, interrupted run and empty retry list. No large audio replay. |
| Skill caller | [Presentation checks](../../../../skill/tests/test_presentation.py) exercise the real caller with a simulated native boundary, changed evidence, candidate splits, partial append, matched members and protected review. | Extend split and append cases to discard the original response, reopen and check event links and the missing tail. Check that the added data stays private. Exercise the translated cue through skill preparation, since the renderer tests bypass its forecast and argument forwarding. |
| Orchestration | The archived walkthroughs exercised particular revisions and some known fixtures. | Observe actual installed routes and answer scope. Do not assert Markdown text, exact phrasing, token counts or a historical hit rate. |

Run portable checks before any in-place evaluation. Use small generated
fixtures in private standalone directories. Derive expectations from
independent sample words, clocks, control copies and keys. Verify unchanged
hashes, new destinations and cleanup. Stop the affected comparison on a
mismatch. A matching API and CLI can share an error.

Where appropriate use authorized representative non-holdout files **in
place** after the portable checks, preferably as the unfamiliar or ambiguous
case. Record scope and limitations privately. If none are available, record
the gap and limit generalization. Keep recordings, keys, traces, answers,
run handles, ledgers and project findings outside this repository and the
installation. Never repurpose the reserved study or private listening
history. Retain only reusable procedures and a nonprivate release summary.

### 5. Exercise short requests end to end

Supply file names, channel numbering, bounds and available controls with
each prompt as needed. Keep the expected observations with the evaluator.
Reuse sessions and fixtures where that preserves the intended lack of
clues. The [historical observations](../../../../docs/research/native-listening.md#what-the-experiments-found)
motivate channel cancellation, late-event coverage, slow separation,
timing error, translation and false-alarm controls. They set no pass score.
A supported “uncertain” or a missed perceptual cue can be valid. Missing
delivery is a different outcome.

| Prompt | Setup and observable acceptance |
| --- | --- |
| “What do you hear?” | Use an unfamiliar, neutrally named short recording. No key or diagnostic examples in context. Witness complete normal-speed audio, one saved matching answer, correct charge and a concise impression limited to the presented view. No report or extra analysis. |
| “Where exactly is the click near 1.138 s? Is it in the default ten? Show the edge.” | Use the [omitted impulse](../../../../docs/listening-evaluation.md#find-an-event-outside-the-top-ten). Verify the whole-file scan, ten gaps, omission count against full detail, channel 0 [54611, 54612) at 48 kHz and +0.5 FS against the untouched control. Check the waveform. In a separate follow-up request a contextual solo of that hit. Exact timing comes from samples. Keep search and review limits visible. |
| “Listen first. Was that a dropout? Check against the control.” | Use the [short interruption](../../../../docs/listening-evaluation.md#check-a-short-interruption). Keep the first impression, then check channel 1, active flanks, 480 consecutive zeros at [105600, 106080) and nonzero control RMS. Report 10 ms separately from possible intent, lost frames or a playback failure. Preserve a negative or uncertain impression. |
| “Show the high band on a spectrogram, then listen to it shifted down.” | Use the [localized probe and control](../../../../skill/references/diagnostics.md#translate-a-measured-high-band). For a reproducible follow-up specify 16.5–17.5 kHz isolation, −15 kHz before half speed and 16 kHz output. Verify the original 17 kHz line, encoded 1 kHz energy, 13 kHz image rejection, edge limits and [1600, 8000) mapping to [2400, 12000). Record actual prompted receipt separately from the original measurement. |
| “Can you align these and show the aligned waveform? They might be different takes.” | Use the [unrelated takes](../../../../docs/listening-evaluation.md#compare-two-recordings) with a ±480-frame search. With weak evidence retain descriptive results and withhold shift and aligned output. Separately ask whether the cut moved in the example with the independent lead-in. Check A channel 2, B channel 0, both crop origins and reference channels. Show +144 frames originally, +120 applied and +24 remaining. Keep transfer conditional. |
| “Continue this listening run.” | Stop after a saved answer with pending work. In a verified isolated user-initiated conversation check the neutral handoff, destination balance, pending-only calls and both histories. Reconcile twice without replay. Separately withhold a middle result in a controlled check and compare the actual uncovered union and charges. |
| “Listen to the mix and measure channel 2.” | Use the [known selection](../../../../docs/listening-evaluation.md#measure-a-known-selection) with presentation unavailable before preparation. Confirm no listening work, mix unheard over [48000, 76800), solo-only RMS of 0.5/√2 FS, about −9.0309 dBFS. Check [the unavailable path](../../../../docs/listening-evaluation.md#check-listening-and-measurement-together) separately from loss after dispatch. |
| “Is that sharp sound definitely a fault?” | Use similar intentional attacks in both copies of the [development set](../../../../docs/research/artifact-calibration.md#generate-a-development-set) on channel 3. Withhold their origin. Inspect an independently chosen comparable interval. Expect bounded observations, a plausible alternative and an unresolved verdict. Neither rank nor confident listening proves a fault. |

For a separate narrow check use the known selection for metadata, RMS
alone and a requested image or export alone. Verify the minimal route,
returned units and absence of listening work. For a sighted cancellation
demonstration use the [published chime](../../../../README.md#try-it-with-a-three-second-chime)
only with its known-answer status disclosed.

When explicitly authorized and useful, have an independent agent evaluate
one or more short requests from a clean context. Provide only the installed
skill, necessary inputs and ordinary prompt or neutral continuation.
A separate evaluator checks the trace and answer against withheld facts.
Record authorization, context isolation, prior clues and interface limits.
This evaluates skill use. It grants no workload delegation, project access
or fresh allowance. Otherwise use a user-initiated session and separate
review. Label sighted, independent, simulated and live evidence accurately.

### 6. Decide release readiness explicitly

Treat this as a proposed acceptance decision for the reviewed revision.
Record each required outcome as **passed**, **failed** or **outstanding**
with its evidence type and any blocker. All four gates must pass for
“complete offline analyst”. A missing prerequisite leaves its gate
outstanding. A demonstrated contract violation fails it. Continue and
report independent checks either way.

1. **Installed access.** In WSL use `~/.venvs/audio-investigation`.
   Check `python -m pip check`, the editable import target and console
   command, the link at `~/.codex/skills/audio-investigation` and explicit
   `$audio-investigation` discovery in a fresh session. Run
   documented examples outside the checkout with no project, `PYTHONPATH`,
   display or service dependency. Independently check Python after source
   close and CLI output, errors, supported inputs and opt-in exports.
2. **Offline integration.** Pass the toolkit and installed caller suites
   and strict change validation. Resolve skips affecting required behavior.
   Observe the file-only routes, applicable numerical and reporting checks
   in section 5, argument binding, omission trace, requested images,
   original comparisons, controls, recovery failures and evidence hygiene.
   Report both detector decisions and provisional alignment limits.
3. **Presentation and continuity.** Witness current model-facing receipt
   and matched saved responses for the unfamiliar impression, the dropout
   check, the translated solo and the interrupted run continued in verified
   isolation. Demonstrate the unavailable route
   separately on a text-only or deliberately disabled path. Label induced
   failures. Simulated transport can verify accounting and partial coverage
   but cannot qualify live receipt, clean context or cross-session recovery.
4. **Usability and reporting.** Complete all eight objectives with
   proportionate scope and truthful attribution. Walk the documented
   install, examples, failure and continuation instructions. Record date,
   revision, WSL, Python, package, dependency and decoder versions, model
   and interface when known, results, skips and remaining limits. Report
   a readiness decision with no private run evidence or release action.

**Current blockers.** Finish the routing and recovery work and verify the
reviewed build. Live verification requires a working installed audio path,
an identifiable receipt and an independently verified isolated continuation.
Neither an installation link nor a historical run proves these for this
revision. If any required check cannot run, identify the exact missing
evidence and the next check. Keep its task open.

**Separate limitations.** Optional independent evaluation, availability
of representative project material, the reserved detector study, real
compaction and instrumented live loss replications, grouped delivery,
excerpt placement and general perceptual accuracy do not gate the
single-item workflow. Record untested conditions as such. A discovered
violation of a required contract still blocks completion.

## Risks / Trade-offs

- **Worked examples reveal an answer** → Keep keys outside the listening
  context, inspect guidance access and disclose priming.
- **Editing a linked skill changes a live installation** → Verify the exact
  checkout, record the revision and repeat affected checks after edits.
- **Temporary state disappears** → Explain its lifetime, preserve unresolved
  runs and stop on unverifiable evidence. Never synthesize lost judgments.
- **A checked example looks like a quality guarantee** → Bound conclusions
  to observed conditions and publish the search, timing and delivery limits.

## Migration Plan

Keep the existing editable installation and non-replacing personal link.
Document how to check both targets before any refresh. Confirm the
interpreter, CLI, relative references and trusted helpers agree. Keep the
[toolkit instructions](../../../../toolkit/README.md#install-in-wsl) authoritative
for dependencies and host MP3 tools. Update the quick start, evaluation
guide and stale planning references together.

Read existing runs without backfilling unknown associations. Keep prior
verified maps, judgments and charges intact. If rollback is needed, restore
the previous skill and matching toolkit together, preserve external runs,
exports and ledgers, and hold any unsupported state for reconciliation.

## Open Questions

- Which additional presentation paths preserve identifiable receipts for
  very short clips, split tails and near-limit items? Retain the single-item
  policy and report unverified paths.
- Do earlier placement or longer trailing context reduce late misses on
  unfamiliar material? Keep the [replication work](../../../../docs/open-questions.md#native-listening)
  separate from release acceptance.
- How often do the current shortlist and timing checks mislead on unfamiliar
  material? Keep the [frozen study](../../../../docs/research/artifact-trial-plan.md)
  independent and avoid broader reliability claims.
