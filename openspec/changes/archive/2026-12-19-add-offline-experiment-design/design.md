# Design

## Context

See the [proposal](proposal.md) and [numerical capabilities](../../../../docs/architecture.md#numerical-capabilities).
The installed toolkit already reads [source selections](../../../specs/source-selection/spec.md)
and [publishes listening copies](../../../specs/listening-excerpts/spec.md).
The [renderer](../../../../toolkit/src/audio_investigation/_render.py) can
mix channels, reduce gain for headroom and round to PCM16. Each of those
steps can mask a small change. The [calibration study](../../../specs/artifact-calibration/spec.md)
uses independently marked pairs for a separate purpose and has its own
rules for access and qualification.

## Goals / Non-Goals

An analyst can agree on the check before material exists, reproduce a
control and change one variable at a time. A caller who just needs a
reference tone can go straight to generation. A prepared WAV is useful
input to ordinary inspection, analysis and comparison.

Keep experiment choice with the analyst. No executable steps in plans,
automatic detection or scoring, chained effects, general audio editor,
equipment control, presentation or new evidence store. Leave the study
code, recordings, thresholds and installation boundaries alone.

## Decisions

### 1. Separate a prospective plan from a reusable recipe

Use three versioned JSON documents. A mandatory investigation for every
tone would make simple requests expensive. Folding observations into
plans would let a later result silently change the original test.

| Document | What it preserves |
| --- | --- |
| [Plan](specs/experiment-plan/spec.md) | Question, decision, alternatives, predictions and ordered checks. Each check gives rationale, control, varied and fixed factors, procedure, target and support, assumptions, expected outcome per prediction, validity rules and stopping point. Include units and tolerance for numerical criteria and explicit prerequisites for blocked checks. |
| [Recipe](specs/offline-stimuli/spec.md) | One synthetic or recorded control and an ordered list of independent, named variants. No hypothesis required. |
| Manifest | The effective recipe, plan identity when used, software and generator versions, control, actual output identities, interventions, maps and verification results. No prediction judgments. |

Use schema version 1 for each. Reject duplicate keys, unknown fields
and revisions, wrong types including booleans as indices, non-finite
values, duplicate IDs and missing references. Use stable IDs within
the document and SHA-256 over deterministic UTF-8 JSON with sorted
object keys and preserved array order for content fingerprints. Exclude
the fingerprint itself and local file locators. A change to a threshold,
prediction or recipe produces a distinct plan. Save to a fresh path.

Bind each expected observation to a check and condition. Distinguish
validity controls from the clean audio used as control material.
Name the control material and variants by ID when a recipe supplies
them. Take operation parameters and frame bounds directly from the
recipe. Resolve every referenced ID,
check applicable channels and coverage on the resulting grid and reject
conflicting declarations. Require outcomes for each referenced prediction.
The toolkit can validate structure and units. The analyst judges whether
the predictions discriminate. A missing control can be a prerequisite
in a plan. It cannot be silently synthesized at preparation time.

Allow standalone predictions or explicit import by hypothesis and
prediction ID from the [investigation record](../2026-12-19-add-scientific-investigation/design.md#1-use-a-versioned-snapshot-with-ordered-additions).
Use its public reader to bind the record ID, revision, full snapshot
fingerprint, prediction, conditions and prior knowledge. Check these
again when a record is explicitly supplied for comparison. Otherwise
display the link as historical. Never follow a locator in JSON. No
record mutation or copying of judgments. The record reader from the
preceding increment is a dependency only for linking. The record's
existing source checks still apply to later use of evidence.

#### Share criteria and controls with verification

Define the version 1 contract here. Use it unchanged in saved plans
and in later direct verification requests. Keep measurement identity
separate from each prediction's limits so one observation can test
competing explanations. No trial values belong in this declaration.

| Declaration | Required content |
| --- | --- |
| Check | Stable ID, condition, target, method, settings and required support. Name ordered input roles for recording checks and declare prerequisites. For numerical work include metric, unit, ordered channels or pair, timing basis, frame intervals and applicable band or window support. |
| Criterion | Stable ID, check ID, prediction ID, acceptable outcome, required control IDs or a reason none applies. One check may have several criteria per prediction. |
| Control | Stable ID and its own check, acceptable outcome, prerequisite control IDs and rationale. Resolve the whole dependency graph. Reject unknown IDs, cycles and use of the target as its own independent control. Describe unavailable material as a prerequisite. |
| Prior knowledge | For each prediction, method and outcome separately retain `before_check`, `after_result` or `unknown`, prior clues and any attribution. Preserve imported history. Saving a plan cannot establish when a result became known. |

Use one of three numerical forms for each outcome, in the check's unit.
An `exact` value denotes a point. Inclusive `lower` and/or `upper`
bounds denote a closed range or one-sided limit. A `target` with
nonnegative `absolute_tolerance` includes both endpoints. Reject mixed
forms, empty or inverted bounds, unknown or incompatible units,
booleans as numbers and non-finite values.
Keep observation uncertainty separate from tolerance. Qualitative
outcomes retain text for attributed review without numerical limits.
Include all declarations and references in the plan fingerprint.

For `event_displacement`, specify seconds on A or frames on the check.
Frame criteria on drift-corrected or unequal-rate comparisons require
`frame_domain` of `a_native` or `b_native`. Allow plain frames only
when the two frame scales are known to coincide. Validate again against
actual inputs before evaluation. Keep the association search tolerance
in the method settings.

#### Declare the inputs for a trial

Give each required recording a role ID. Reference that ID from every
check using it, including indirect controls. Declare shared timing
origins and any known source or recipe member constraints. For example,
the lead and late checks both use the ordered roles `reference` and
`affected` on common origins. Each specifies its own marker interval.
Use a distinct role for a separate baseline. Changing a source label
does not create another role. Within a trial reject incompatible
constraints on one role. Repeated trials can supply different pairs.
Include the roles, constraints and ordered references in the plan
fingerprint. Planning needs no paths or observed values.

#### Select equivalent checks together

Before filtering, use the complete declarations to group prediction
checks for each trial by the following measurement properties.

- Same conditions, ordered input roles and intended target, including
  the native selections, ordered channels or pair and marker or band.
- Same metric, method, effective measurement settings, timing basis,
  transforms and measured scope, including window support as applicable.

Resolve shared references and defaults. Ignore local names, check IDs,
preview limits, output units and frame domains, acceptance limits,
prediction IDs and control lists when comparing measurement identity.
Keep all these declarations for evaluation. Two conversions of one
displacement still use one measurement. Distinct markers, measurement
methods or genuinely different conditions remain separately selectable.

Allow separate check IDs for one measurement. Reject a partial selection
with the missing check IDs before evaluation. Resolve every selected
criterion and its transitive controls, including checks needed solely
as prerequisites. Keep unrelated checks optional. Recompute membership
on load and have verification check it again against actual bindings.

#### Example of a shared marker

One original-grid marker check on equal 48 kHz sources
uses an 11 ms association search. Its mute criterion requires exactly
0 frames and its deletion criterion exactly −480. Both require the
same `common_lead` control measuring a different marker with an exact
zero-frame limit. These are the criterion and control declarations
for checks named `late` and `lead` in the same document.

```json
{
  "criteria": [
    {"id":"fixed","check":"late","prediction":"mute","outcome":{"exact":0},
     "controls":["common_lead"],"prior_knowledge":"before_check"},
    {"id":"advanced","check":"late","prediction":"delete","outcome":{"exact":-480},
     "controls":["common_lead"],"prior_knowledge":"before_check"}
  ],
  "controls": [
    {"id":"common_lead","check":"lead","outcome":{"exact":0},"controls":[],
     "prior_knowledge":"before_check","rationale":"Test common timing before the edit"}
  ]
}
```

Planning validates these declarations without running either check.
Resolving `late` returns the complete list of prediction and criterion
IDs, each with its own prerequisites. Share the `common_lead` definition
without merging the criteria. The verifier can thus recover every
dependent use even when the analyst assesses just one prediction.
If the same declaration is split into `late_mute` and `late_delete`,
both must be selected together. An unrelated zero count remains optional.

### 2. Use one Python implementation from both entry points

Add public operations alongside [existing exports](../../../../toolkit/src/audio_investigation/__init__.py).
Keep [CLI parsing](../../../../toolkit/src/audio_investigation/_cli.py) thin.
Use a JSON request for nested fields and repeated conditions. A flat
sequence of options would make each marker's channel and time ambiguous.

| Python | `audio-investigation experiment` |
| --- | --- |
| `ExperimentPlan.create(request, investigation=...)` | `plan REQUEST.json [--investigation RECORD.json]` |
| `plan.save(path)` | Optional `--output NEW.json` on plan |
| `ExperimentPlan.load(path)`, `plan.summary()` and `plan.check_record(record)` | `show PLAN.json [--investigation RECORD.json]` |
| `plan.to_dict()` | `--full` on plan or show |
| `generate_stimuli(recipe, output_dir, source=..., raw=...)` | `generate --recipe RECIPE.json --output-dir DIR` |
| `generate_stimuli(plan, output_dir, source=..., raw=...)` | `generate --plan PLAN.json --output-dir DIR` |

The investigation argument is optional except when importing saved
predictions. For a recording recipe use `--source PATH` and the existing
four `--raw-*` fields for headerless audio. Use neither for synthesis.
A plan without a recipe is useful as it stands. Reject generation from
it and reject mixing a recipe with a plan. The manifest's recipe can
be submitted again with fresh input and destination arguments.

On success return an independent JSON summary with identity, version,
available checks or prepared file count, control, output directory,
manifest path, limitations and any omissions as applicable. Keep long
lists and sample data out of generation summaries. Save the manifest
with the WAVs. Print one strict JSON object on CLI success. Use
`invalid_experiment` for malformed plans, recipes or ineffective edits,
`invalid_selection` for mismatched inputs and `analysis_failed` for a
computed or decoded result that fails verification. Preserve applicable
record, raw, decoder, resource and I/O errors. Identify the field,
event or variant. Operational errors give stderr JSON and exit 1,
syntax errors give usage and exit 2, both with empty stdout.

### 3. Build the control once on its own grid

Each synthetic event has a unique ID, zero-based channel, half-open
interval [a, b) and explicit level. Allow adjacent events and simultaneous
events on different channels. Reject overlaps on one channel so the
specified levels have a single meaning. Keep gaps and unused channels
at zero. For example, this standalone recipe distinguishes the two
repeat modes with a common reference and a later marker.

```json
{
  "schema_version": 1,
  "control": {
    "kind": "synthetic", "rate_hz": 48000, "channels": 1, "frames": 96000,
    "events": [
      {"id":"lead","kind":"marker","channel":0,"start":12000,"stop":12001,"value_fs":-0.25},
      {"id":"block","kind":"tone","channel":0,"start":48000,"stop":48480,
       "hz":12000,"phase_turns":0.125,"amplitude_fs":0.5},
      {"id":"late","kind":"marker","channel":0,"start":72000,"stop":72001,"value_fs":0.5}
    ]
  },
  "variants": [
    {"id":"extra","kind":"repeat","mode":"insert","start":48000,"stop":48480},
    {"id":"replaced","kind":"repeat","mode":"overwrite","start":48000,"stop":48480,"channels":[0]}
  ]
}
```

Use binary64 linear FS. Require positive integer rates, counts and
durations. Require finite oscillation frequencies strictly between zero
and half the rate, positive amplitudes or bounds at most 1 FS, nonzero
signed impulse values within ±1 FS and explicit phase in turns. With
local index i, use t = i / rate and T = (b − a) / rate. Evaluate by
event index, avoiding phase resets or drift at block boundaries.

| Event | Convention |
| --- | --- |
| Tone | Amplitude times sine of 2π times (initial turns + f t). |
| Sweep | Use the same sine with accumulated turns f₀ t + (f₁ − f₀)t²/(2T) for linear, or f₀ expm1(k t)/k with k = ln(f₁/f₀)/T for logarithmic. Allow rising and falling distinct endpoints. Reach f₁ at the exclusive stop. |
| Burst | Gate a tone. An explicit ramp length R = 0 gives a rectangular gate. For R > 0 require 2R less than the duration in frames and multiply by sin²(π min(i, b − a − 1 − i, R)/(2R)). |
| Noise | Uniform white noise with bound A in FS. Initialize a fresh NumPy PCG64 stream per event from an explicit nonnegative integer seed. Draw one binary64 uniform value u in [0, 1) per frame and emit A(2u − 1). Equal seeds share the same sequence, so use distinct seeds for independent channels. |
| Impulse or marker | A single signed sample. A marker also identifies a channel and timing landmark by its unique ID. Never derive speaker roles from marker order. |

Reject a requested signal event that renders entirely silent. Report
commanded levels separately from measured sample peaks and RMS. A
short sine may never reach its amplitude. These are digital stimuli,
with no assurance of acoustic output or playback suitability.

For a recorded control use `kind: recording` with `input` from
`inspect` or `Selection.summary()`. Bind the ordered crop and
[path-independent source identity](../../../../toolkit/src/audio_investigation/_selection.py).
Reopen only the supplied path with the caller's raw description, select
the declared frames and channels, and compare the reconstructed summary
apart from the locator. Require matching bytes, decoder, raw interpretation,
rate, roles and timeline. Keep MP3 uncertainty. A moved matching input
is usable. No resampling, mixing or guessed channel roles.

### 4. Derive each variant directly from the verified control

Use control-relative coordinates for every recipe, even for cropped
recordings. Channel indices refer to control columns. Record their
original indices and absolute frame ranges in the manifest. For a
control starting at source frame s, control frame n maps to s + n.
A generated signal has recipe coordinates alone.

Let [a, b) be the edit span, L = b − a and N the control length.
For fixed-length edits require explicit distinct channels. For length
changes use every column together and reject a channel subset. Keep
one intervention per variant to isolate its effects. A series of
changes would require additional ordering and interaction rules.

| Operation | Exact change |
| --- | --- |
| Mute | Set the span to positive zero. |
| Click | Add a nonzero signed `delta_fs` at one frame. Reject a result outside ±1 FS. |
| Clip | Clamp symmetrically to ±`threshold_fs` with 0 < threshold ≤ 1. |
| Attenuate | Multiply by a linear gain strictly between zero and one. |
| Invert | Negate the samples. |
| Delete | Drop [a, b), leaving at least one frame. Output [a, N − L) reads from n + L. |
| Repeat, insert | Copy [a, b) to [b, b + L). Starting at b + L, read n − L through the new end N + L. |
| Repeat, overwrite | Require b + L ≤ N. Copy [a, b) over [b, b + L) on the requested channels. Leave later positions fixed. |

All other spans read their original control positions. Store piecewise
maps per affected channel group, including both repeated occurrences,
the dropped ranges, the join position and any altered or missing
markers. Distinguish an edited position from an unchanged source value.
Count actual amplitude changes per channel for fixed-length edits.
Refuse a fixed-length edit that changes no numerical value on a targeted
channel, including a sign-of-zero change alone. Record added or removed
frames for length changes even on constant material. Preserve existing
finite values above nominal FS and disclose them. Reject non-finite
results. Only deliberate clipping may saturate samples.

### 5. Verify the files before reporting success

Use little-endian 64-bit IEEE float WAV for every member. This preserves
the toolkit's binary64 view, including every supported signed PCM step,
and permits exact polarity reversal of −1 FS. Label the conversion and
keep the input encoding in the manifest. A WAV does not replace the
original native words or compressed bytes. The larger files buy exact
comparison with no per-copy gain or quantization.

- Preflight RIFF length, byte rate, frame stride and every resulting
  extent before allocation. Reject unrepresentable files. Write in
  bounded blocks and keep only per-channel statistics, recipe and map
  state in memory. Use the staged control for repeated spans. Avoid
  buffering entire repeated passages. Account for decoder storage.
- Reopen each staged file using [recording input](../../../../toolkit/src/audio_investigation/_input.py).
  Check grid and encoding, then compare decoded control samples to the
  intended stream. Check variants against mapped control spans and the
  declared operation. Require bit-exact binary64 copies for untouched
  samples including signed zero. Count changes from the decoded data.
  Record per-channel sample peaks and RMS, positions, units, effective
  parameters, method and runtime versions, file byte sizes and SHA-256
  digests. Check emitted samples separately from the whole-file hash.
- Require a new local directory. Stage privately on the destination
  filesystem. Use fixed names `control.wav`, `variant-001.wav`, etc.,
  in recipe order and `manifest.json`. IDs are data. Prepare the
  summary, verify the manifest and close every input before publication.
  Create the destination exclusively and publish the manifest last.
  Follow the renderer's no-replace and identity-checked rollback rules.
  A concurrent reader can see individual files before completion.
  A successful return identifies a complete set. Never remove another
  writer's files or recursively delete an occupied directory.
- For optional plan export use the same fresh-path safeguards with a
  single JSON object. No sidecars or automatic archives. Keep private
  material in the caller's chosen workspace.

#### Identify a prepared intervention

Give each manifest a `manifest_fingerprint` using the document rules
in section 1. Hash the whole validated manifest except that field and
local locators. Include the effective recipe and its fingerprint,
applicable plan fingerprint, generator revision, verified file identities
and maps. The plan predates generation and never embeds the resulting
manifest fingerprint. Return it in the generation summary.

Share one reader with the [verifier](../2026-12-19-add-hypothesis-verification/design.md#bind-prepared-material).
Recompute the manifest and recipe fingerprints. Validate the version,
member identities and consistency of edits, lengths and maps with the
effective recipe. Retain any plan fingerprint for comparison with a
supplied plan. Resolve the requested variant ID exactly once. Return
this binding for later use.

- Manifest version and fingerprint, generator revision, recipe
  fingerprint, plan fingerprint when present and variant ID.
- Clean control and variant SHA-256 digests, byte sizes, encoding,
  rates, channel order and frame counts.
- Exact intervention and affected channels, output-to-control spans
  needed for the claim, including dropped, changed or repeated ranges
  and joins. For a recorded control include the parent identity,
  interpretation and original crop and channel mapping.

Read only the supplied document. Matching a binding to the actual WAVs
requires explicit sources in the consuming operation. A mute can erase
the only sample distinguishing two controls, so even identical variant
bytes and edit bounds cannot establish which control was used.

### 6. Check against independent expectations

Use small generated fixtures and read decoded files independently of
the recipe processor. These are proposed release checks for this
increment. Run them with the installed toolkit outside the checkout
and record versions. No detector, listening model or hardware is an
oracle for the injected positions.

| Check | Acceptance |
| --- | --- |
| Tone and bursts | At 48 kHz, a 1 s 1 kHz sine at 0.5 FS starting at zero phase has peak 0.5 and RMS 0.5/√2 within 10⁻¹² FS. Check exact gate bounds, zero endpoints and half gain halfway up an even ramp using a carrier with a known nonzero sample. |
| Sweeps | For one second from 100 to 1100 Hz linear, accumulated turns at 0.125 s equal 20.3125. For 100 to 1600 Hz logarithmic, turns at 0.5 s equal 300/ln(16). Check these and additional interior samples against independently integrated phase within 10⁻⁹ FS. Include a descending sweep and a block boundary. |
| Noise and markers | For 65536 samples with seed 2026 and bound 0.125 FS require both signs, absolute values at most 0.125 FS and RMS within 2% of 0.125/√3 FS. Require exact replay with different block sizes and changed samples for a different seed. Check signed marker frames and silence elsewhere exactly. |
| Local changes | Use the [known −0.75 FS values](specs/offline-stimuli/spec.md#scenario-only-the-named-channel-changes) and an asymmetric raw crop in order [2, 0]. Check unchanged words via independent scaling, including one low bit, untouched neighbors and the other channel. Refuse an ineffective clip or excessive click. |
| Timing | Extend the example with deletion and mute. At 48 kHz require the lead at 12000 and later markers at 71520, 72000, 72480 and 72000 for delete, mute, insert and overwrite respectively. Check the full arrays against direct slicing of a distinct, nonperiodic control as well. Allow zero frames of error. |
| Interpretation | With an ambiguous lead-in, leave the timing question open. A known edit tests a mechanism on its own material. It cannot establish a fault in an unrelated recording. |

During proposal review, independent frame indexing and numerical
integration confirmed the marker positions and sweep checkpoints above.
The reference noise draw was within 0.016% of the expected RMS using
Python 3.14.4, NumPy 2.5.5 and SciPy 1.18.1. The future generator and
its exported WAVs still require independent checks.

For a plan-only request, exercise the [skill guidance](specs/audio-investigation-skill/spec.md)
with a real decision and an unavailable control. Keep the dispatcher
short and route to an on-demand reference. Resolve concealed handoffs
first. Keep diagnostic material outside the listener's context.

## Risks / Trade-offs

- **Confounded comparison** → Give each variant the identical control.
  Record actual changes and leave ambiguous measurements open.
- **False repeatability** → Bind decoder, numerical dependencies and
  generator revision. Limit exact replay to the same environment.
  Keep sample equality distinct from container metadata equality.
- **Large outputs** → Check size before writing, stream verified members
  and clean up on handled failure. Crash recovery and resumable exports
  remain outside this change.
- **Disclosure of intervention positions** → Keep the manifest private
  and use the established concealed handoff for any later blind work.

## Migration Plan

Add the API, command group and skill route alongside existing operations.
Keep investigation and listening schemas unchanged. Removing the new
entry points leaves ordinary WAVs and versioned JSON in user workspaces.
Reject unknown revisions on reuse without rewriting earlier files.
