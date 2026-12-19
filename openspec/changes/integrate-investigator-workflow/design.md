# Design

## Context

The [personal skill](../../../skill/SKILL.md) already routes short
listening and file requests, and the [installed review](../../../docs/listening-evaluation.md#decide-release-readiness)
covers eight baseline requests. The [four preceding changes](proposal.md#impact)
are proposals. They define the individual operations. Their initial
record and verification selectors cover timing, residuals and events
but omit paired spectral bins. This integration needs all four public
contracts in place before its installed checks can pass.

During planning the personal link and Python import resolved to this
checkout. From outside the checkout the editable distribution reported
0.1.0 while [package metadata](../../../toolkit/pyproject.toml) declares
0.1.1. A correct import alone cannot qualify the installation.

## Goals / Non-Goals

- Keep [one small dispatcher](../../../docs/architecture.md#components-and-execution).
  Let an analyst start at any useful step and reproduce the numerical
  work with the public interfaces. Keep procedure, evidence and
  interpretation distinguishable.
- Keep existing formats readable and preserve the original comparison,
  first impressions and previous decisions across follow-ups.
- No new execution engine, project store, automatic experiment loop,
  statistical confidence model or spectral estimator. No change to
  presentation transport, listening limits or equipment authority.

## Decisions

### 1. Route by the requested decision

Update the entry point's description and explicit invocation examples
to include saved evidence, planning and generation without an attachment.
Keep the [installed skill contract](specs/audio-investigation-skill/spec.md)
short in the dispatcher. Link the authoritative guide for each step.
Keep worked examples and diagnostic keys out of the initial instructions.
A fixed sequence would prime listeners and turn a simple question about
a file into a multi-step investigation.

| Request or condition | Route and stopping point |
| --- | --- |
| Concealed role, pending handle or interrupted run | Resolve the role and [recovery](../../../skill/references/recovery.md) first. Use only permitted neutral inputs in a listener context. |
| First impression followed by analysis | Present the requested view and save the matched answer before reading predictions, keys or measurements where feasible. Disclose unavoidable clues. Then switch to sighted work. |
| Fact, comparison, plot, copy, recorded history or stimulus | Go directly to the requested operation. Clarify material choices such as repeat insertion versus overwrite. Inspection opens only the supplied document. |
| Plan only | Specify the decision, distinguishing predictions, controls, method, invalid trials and stop condition. Stop before generation and trial measurements. |
| Check a prediction | Use the supplied plan or check the recorded prediction directly. Resolve required sources and controls. Report outcomes and gaps without requiring a new plan. |
| Investigate a cause | Default to [mechanism identification](../../../docs/vision.md#investigate-a-cause). Start with available evidence. Choose the smallest further check likely to change the decision. |

For a causal request, distinguish plausible measurement artifacts,
document what was already known and state what would count against each
explanation. If useful, prepare a temporary clean control and variants on
generated material or a selected copy. Measure them independently.
The request covers these working files. Ask about ambiguous interventions
that change the question. Respect narrower limits. Estimate timing first.
Only apply a correction when requested. Preserve both original maps,
fit and evaluation intervals, exclusions and the transfer assumption.
Treat a strong ambiguous window that excludes the fitted delay or
polarity as a conflict. Give compatible ambiguity no measurement credit.
For drift-corrected events distinguish A seconds and native A or B
frames. A shared nominal rate alone cannot resolve the frame domain.

Review contradictory evidence and explain any revised method. Preserve
the prior result and check the revision against reserved material before
claiming fresh support. Report requested and achieved depth, confidence
with reasons, mitigation and side effects. Causal verification requires
a distinguishing prediction tested on the target with direct evidence or
a controlled intervention under the stated conditions. Stop with the
answer or name the next useful missing observation. No automatic score
or generalization from a reproduction.

### 2. Compose existing documents and operations

Use the public formats in both directions. A single mutable bundle would
make a retrospective interpretation look like the original prediction.
Use the following installed walkthrough to expose errors at each handoff.

1. In Python, use `InvestigationRecord.create` to capture a mute and a
   deletion as competing explanations. Record the predicted marker
   shifts, conditions and prior knowledge. Save the snapshot explicitly.
2. Use `experiment plan --investigation` to bind the late marker to
   both predictions and the exact snapshot. Give the marker and lead
   the same ordered roles `reference` and `affected` with common origins.
   Bind both exact marker criteria (0 and −480 frames) to the same
   zero-shift lead control using the
   [shared declarations](../archive/2026-12-19-add-offline-experiment-design/design.md#share-criteria-and-controls-with-verification).
   Use `experiment generate --plan` in a new private directory.
   Retain the recipe, control, variant IDs, manifest and maps.
   The intervention key describes the edit. Measure the lead and late
   marker with `compare CONTROL VARIANT --events --event-tolerance-ms 11 --limit 10`
   on the original basis. Select both scan IDs and keys for each mutual
   match. Use one-frame `analyze` levels at the predicted positions as
   independent sample checks only. They cannot supply `event_displacement`.
3. Extend the record with selected measurements and any gaps. Use
   `verify check --plan … --record …` with the later revision and
   explicit sources and `--manifest edits DIR/manifest.json`. Check the
   original snapshot against the matching prefix of the validated
   history. Bind each trial's roles to its clean control and named
   variant and check those assignments through the lead. Preserve any
   superseding entry separately. Reproduce the result with
   `verify_predictions`.
4. Inspect the exported report in Python. Repeat a selected check directly
   from the record with the same criteria and controls. Compare outcomes
   and distinguish newly supplied limits from plan-defined ones.
5. Cite [only the mute row](../archive/2026-12-19-add-hypothesis-verification/design.md#cite-a-verified-trial-in-a-record)
   using `investigation extend --result NAME JSON` or the Python equivalent.
   Supply bindings for both predictions and all required controls.
   Reopen without the report. Both entries must survive with only mute
   assessed. Use the same manifest and contributing files for a later
   conclusion through the assessment. Keep independent checks and later
   unreviewed evidence visible.
6. With a reported `unsupported` lead, select its actual side, scan ID
   and key within the comparison, pair and basis. Carry the reported
   gap into an unresolved control and inconclusive marker check.
   Neither a guessed partner nor an omitted preview can supply a match.

#### Exercise the failed lead across interfaces

Use separate 48 kHz fixtures without a generator or manifest. Give
A/B1 a +2-frame lead shift and a −480-frame late marker. Use another
affected recording B2 with zero lead shift and the same marker shift.
Prepare a Python plan linked to the recorded predictions. Split the
marker into [equivalent checks](../archive/2026-12-19-add-offline-experiment-design/design.md#select-equivalent-checks-together),
`late_mute` and `late_delete`, sharing the lead. Include an independent
zero count. Measure both pairs on the original grid with the same
11 ms search and limit 10.

1. Request only `late_mute` through the CLI. Require rejection naming
   `late_delete`. Select both and omit an unrelated zero count. Supply
   B2's passing lead with B1's marker. Require a conflicting `affected`
   role and no report. Use both observations from A/B1 to obtain two
   invalid rows with their own criteria.
2. Assess only mute as inconclusive. Reopen in Python without the report
   and confirm both entries retain the A/B1 roles and failed lead.
   Repeat the A/B1 comparison at limit 20. Require distinct revision 6
   IDs and the same [marker evidence](../archive/2026-12-19-add-advanced-recording-comparison/design.md#recognize-a-measurement-across-previews).
   Reject marker-only support for deletion and a direct retry omitting
   the lead. With the actual lead the retry remains invalid.

#### Recheck evidence in both walkthroughs

Follow the [record reuse rules](../add-scientific-investigation/design.md#3-separate-reading-history-from-reusing-evidence)
for every contributing source, including controls and indirect citations.
Validate identity, decoder and raw interpretation, absolute half-open
bounds, channel order, settings, views and support. For a [prepared
relationship](../archive/2026-12-19-add-hypothesis-verification/design.md#bind-prepared-material)
pass named `manifests` or repeat `--manifest NAME FILE` on verification,
record citation and later dependent updates. Check the retained recipe,
applicable plan, control, variant, intervention and mapped spans against
the manifest and explicit sources each time. Reject a wrong binding without
publishing the dependent operation. Allow independent work separately.
Historical inspection needs no source access. A validated identity
does not reproduce an imported measurement.

### 3. Carry selected comparison bins into both workflows

Extend the shared [typed selection](../add-scientific-investigation/design.md#2-capture-selected-results-and-attributed-observations)
used by record extension and verification. Use metrics `phase` (degrees)
and `coherence` (unitless magnitude-squared). Require the comparison
ID, ordered original channel pair, unscaled basis, integer FFT bin and
matching grid. Derive the exact frequency as bin × grid rate / FFT
length. Match a requested frequency exactly. Never round to a nearby
bin. Retain the [comparison method](../archive/2026-12-19-add-advanced-recording-comparison/design.md#6-measure-phase-and-coherence-on-a-named-grid),
window support, original selections, maps, reference, transforms,
counts, exclusions, contribution shares, timing assumptions and
uncertainty. Carry the largest local circular departure and its paired
source intervals with the aggregate. Report the checked time resolution
and unexamined scope for stability questions. A criterion on aggregate
phase tests that average only. Leave continuous agreement unresolved
even when it passes.

Use existing `results` and CLI `--result NAME JSON` for the summary.
For bins outside the preview, support an optional `result_details`
mapping and repeated `--result-detail NAME PATH` on `investigation extend`
and `verify check`. Only explicitly supplied paths authorize reads.
A summary locator can move or disappear. Reading the whole file into
each record would make its size depend on recording duration.

Stream the [local detail envelope](../../../toolkit/src/audio_investigation/_details.py)
once per supplied input, retaining only requested matches and bounded
validation state. Check its embedded summary against the named result
apart from locators, including method, settings and comparison ID.
Validate the requested series, grid, counts and preview matches before
accepting exactly one row per detail selector. Preserve the result fingerprint,
selector and provenance of any detail used. Reject ambiguous, malformed
or inconsistent input. A preview omission requires detail or an explicit
gap. Use the same selection rules for every metric and control. Reject
an unresolved selector, incompatible binding or unrequested view. A
requested but explicitly unsupported view or quantity supplies a gap
with its reason. Preserve measured zero as a value. Never
infer a measurement from omission. Neither a fingerprint nor a matching
summary authenticates externally supplied numbers.

### 4. Compare the supported arc before rounding

Keep [ordinary interval checks](../archive/2026-12-19-add-hypothesis-verification/design.md#3-check-controls-and-criteria-with-the-same-numerical-rules)
for coherence. Use the same typed criteria for controls and predictions
in plans and direct checks. Validate coherence limits within [0, 1].
For phase require a finite target and absolute tolerance t in [0°, 180°].
Extend the shared criterion validator with these metric-specific
constraints. Linear subtraction would put +179° and −179° 358° apart.

Let d be the shortest unsigned distance modulo 360° from the midpoint
of the supported observation arc to the target. Calculate that midpoint
and the angular half-width u on the continuous arc before wrapping.
Preserve the reported observation even if the bounds are asymmetric.
A width of at least one turn covers the circle. Reject negative
uncertainty. Do not collapse a missing required bound to a point.

| With valid controls, support and uncertainty | Result |
| --- | --- |
| t = 180° or d + u ≤ t | `met` |
| d > t + u | `contradicted` |
| Otherwise, including external tangency | `inconclusive` |

For a +179° ± 2° target the three [wrap cases](specs/offline-signal-analysis/spec.md#scenario-observations-cross-the-wrap)
exercise all three outcomes. Use full precision. Keep method bounds
and widen as required by the interpretation. A timing error bound of
e seconds contributes 360 f e degrees at f Hz when applicable. Avoid
counting the same bound twice. A measurement on a specified digital
grid alone cannot establish physical relative timing.

Apply the comparison's availability decisions first. Require eight
distinct jointly excited pairs and the [contribution checks](../archive/2026-12-19-add-advanced-recording-comparison/design.md#check-how-much-the-excited-windows-contribute)
for either measurement. A failed share check supplies a reasoned gap
on both paths, even when diagnostic coherence exceeds the control's
threshold. Preserve supported low coherence and require at least 0.80
for phase. Keep these provisional screens distinct from the
user's criterion. Neither a loose tolerance nor a successful control
can restore unavailable phase. Preserve every failed or unresolved
control and independent check.

### 5. Separate working files, exports and listening state

Use a private temporary directory outside the checkout for intermediate
documents, details and generated sets. Publish requested exports only
at fresh destinations after validation and source closure. Identify
which files a later recheck will need, including temporary variants.
Inspecting a saved record remains possible after those files disappear.
Preserve unresolved run dependencies and requested outputs during
cleanup. Never retrieve earlier sessions automatically.

Use the existing [sighted preparation](../../../skill/references/comparison.md#prepare-a-sighted-listening-follow-up)
and renderer for requested listening, including generated material.
Keep corrected timing and fitted numerical gain out of matched WAVs
and listening. Reject unsupported preparation before either member is
staged. A supported original, common-rate or fixed integer basis needs
its own explicit choice and maps.

Preserve conversation accounting across runs and compaction, including
external audio. Hold on unknown usage and stop listening after an audio
size failure in that conversation. Reconcile every possible dispatch
once. Keep matched answers, unreached items and received but unanswered
items distinct. No presentation path means no automatic listening
preparation, reservation or call. Continue independent sighted checks.
Only cite an actual judgment after matching the receipt and saved
answer in private review. Keep keys, ledgers and handles out of exports.

### 6. Qualify the integrated paths with known outcomes

Extend the [evaluator procedure](../../../docs/listening-evaluation.md#requests-to-send).
Keep prompts separate from generators, keys and expected answers.
Use private independent fixtures outside the project. Fix the criteria
before inspecting results. Compare with known samples and maps before
checking Python and CLI agreement. Use the component acceptance limits
below for the named fixtures only.

| Roadmap request | Required observation from the installed workflow |
| --- | --- |
| Did the edit move? | Use the [12 s drift case](../archive/2026-12-19-add-advanced-recording-comparison/design.md#8-verify-with-independent-controls) with a separate pilot at 48 kHz. Recover +0.5 frame and +50 ppm within 0.05 frame and 0.5 ppm. At 1, 5 and 10 s require ≤0.1 frame map error. At 10 s expect +24.5 frames total. Request correction. Require unaffected interior residual RMS ≤0.05 × A RMS. A frame 470000 predicts B 470024. Trace B 470048 as +24 B frames within 0.1 frame. Check native A and B displacements against the actual map with its uncertainty. Reserve exact equality for the separate conversion check. With the 8-frame pilot jump or the conflicting periodic passage require no correction or dependent PNG. |
| Do these channels stay in phase? | With 64 distinct 100 ms windows at 48 kHz and B = −0.5 A, require coherence within 1e−10 of unity and phase within 0.1° of a half turn in independently qualified bins. Check a selected bin from detail through both verification routes. For a 12-frame delay at 1 kHz require −90° ± 0.1° and the opposite on reversal. With independent seeds 37 and 91 require median coherence below 0.05 over supported bins in 1–8 kHz, withholding phase below the gate. With one window withhold both. In the separate 64-window reversal case, verify the near-zero average, coherence about 0.93848 and half-turn departure in window 41 survive selection and reporting. Withhold a stability claim. |
| Were 10 ms muted or removed? | On a fresh [48 kHz pair](../archive/2026-12-19-add-hypothesis-verification/design.md#6-verify-with-known-outcomes) record both predictions first. With an unchanged marker at 12000 and intervention on [48000, 48480), require the later marker at 72000 or 71520 exactly. Distinguish the 11 ms association search from zero prediction tolerance. Run the [failed-lead walkthrough](#exercise-the-failed-lead-across-interfaces) with split checks, the wrong pair and a larger preview. A two-frame lead shift invalidates both dependent uses. An absent reference leaves validity unresolved. In each case reopen after assessing only mute and verify neither prediction permits a directional conclusion. |
| Can I reproduce the experiment? | Use the cross-interface walkthrough and [independent stimulus checks](../archive/2026-12-19-add-offline-experiment-design/design.md#6-check-against-independent-expectations). Verify levels, seed replay, channel markers, bounds and untouched samples. On distinct material repeat the same 480 frames by insertion and overwrite. Expect the later marker at 72480 and 72000 respectively. Retain a contradiction and reject a replaced input at the same path. |
| Did a longer mute fix the click? | Use the [240 and 480 frame mutes](../archive/2026-12-19-add-hypothesis-verification/design.md#6-verify-with-known-outcomes) on fresh material with an unchanged lead and active control. The peak over [48240, 48288) drops from 0.75 FS to 0 FS against a 0.125 FS ceiling. Zeros in [48288, 48480) rise from 0 to 192 against a requirement of zero. Report 4 ms of programme loss. Repeat with presentation disabled. Leave hearing and the original cause open where unsupported. |

Also carry the [nine-window case](../archive/2026-12-19-add-advanced-recording-comparison/design.md#8-verify-with-independent-controls)
through a record and a planned coherence control. Expect the concentration
reason and unresolved validity despite diagnostic coherence above 0.99.
For preparation reuse, substitute a different control and manifest that
yield identical muted bytes. Require rejection on the later update,
preserving the earlier account and independent level check.

Use the [four release gates](../../../docs/listening-evaluation.md#decide-release-readiness)
on the candidate revision. Retain the eight baseline requests and their
follow-ups. Reuse an observation only where its scope covers both checks.

1. **Installed access.** Check the WSL editable target, metadata, import,
   console, dependencies, personal link and explicit selection in a fresh
   session outside the checkout.
2. **Offline integration.** Run the toolkit and installed caller suites,
   strict spec and change validation and the installed walkthroughs.
   Inspect actual results, maps, file contents and side effects. Resolve
   skips affecting required behavior. Preserve the existing calibration
   caveats and keep the independent detector study out of the fixtures.
3. **Presentation and continuity.** Witness current live requests 1, 3,
   4 and 6 with matching attempts, complete receipts and saved answers.
   Require verified isolation for the user-initiated pending-only
   continuation. Check disabled request 7 and simulated loss separately.
   Preserve concealed handoffs and budget limits throughout.
4. **Usability and reporting.** Walk setup through recovery. Review
   scope, effort, order, provenance, contrary findings and gaps across
   both sets of requests. A missed cue after receipt can be valid.

Record passed, failed or outstanding per request and gate. Continue
independent checks on failure. Require all four gates to pass. Keep
only a nonprivate summary with date, revision, versions, model and
interface where known, sighted or unprimed context, evidence type,
skips, limitations and next checks. Earlier release results and
simulations cannot qualify current live behavior.

## Risks / Trade-offs

- **Overfitting the control** → Preserve the unmodified target, method
  history and a fresh check after revision.
- **Spectral detail can be large** → Stream explicitly requested files,
  bound retained matches and fail without partial publication.
- **Exposure changes perception** → Keep the first answer and disclose
  clues. Use separate user-initiated contexts for concealed work.
- **Temporary material can disappear** → Explain replay requirements
  and preserve pending recovery dependencies before cleanup.

## Migration Plan

Implement after the four preceding interfaces are available. Add the
typed selectors and optional detail inputs to their shared readers.
Preserve existing documents, fingerprints and commands. Readers must
report unsupported metrics without substituting a legacy field.
Update installed guidance and examples together. Follow the
[editable installation checks](../../../toolkit/README.md#install-in-wsl)
before refreshing stale metadata for the intended target. Preserve
mismatched installations. Recheck from a clean working directory.

For rollback restore matching skill and toolkit revisions together.
Retain existing exports, originals and unresolved runs. Use a compatible
reader for newer documents. Versioning and publication are separate.
