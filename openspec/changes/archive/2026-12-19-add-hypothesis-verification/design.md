# Design

## Context

See the [proposal](proposal.md). The [investigation record](../2026-12-19-add-scientific-investigation/design.md)
preserves an analyst's predictions, observations and judgments. The
[experiment plan](../2026-12-19-add-offline-experiment-design/design.md) preserves
expected outcomes and validity conditions. Both are proposed contracts.
The installed toolkit currently measures recordings and reports the
basis and scope of each result. A matching tone, offset or residual can
fit several explanations.

## Goals / Non-Goals

Make it possible to review the same evidence in Python and the CLI and
recover exactly why a numerical prediction held, failed or stayed open.
Retain trial results before and after revision. Scale the work to the
decision. A direct check can settle a file question without generating
material or running a planned experiment.

Keep the [analyst responsible for conclusions](specs/audio-investigation-skill/spec.md).
Exclude automated confidence grades, causal inference from fit scores,
free-form expression evaluation, experiment execution, new estimators,
new listening passes and background retrieval. Keep existing document
formats, thresholds, detectors, checkpoints and accounting intact.

## Decisions

### 1. Bind the prediction before looking at trial values

Use a versioned verification request and a separate immutable report.
The [verification contract](specs/hypothesis-verification/spec.md)
covers two entry points. Both resolve to a list of checks before any
observation is compared. This keeps plan and record histories readable
by their existing readers. Overwriting an assessment with an automatic
verdict would lose contrary evidence and the analyst's rationale.

| Input | Resolution |
| --- | --- |
| Plan | Include every check by default. Validate an explicit subset against the full plan, retain every criterion and prerequisite for the selection and list exclusions. A standalone plan can use new result summaries alone. |
| Direct | Select the hypothesis and exact prediction entry in a supplied record. Use its conditions and prior knowledge. Name the observation method, target, required support and criteria explicitly where the prediction is descriptive. No plan is required. |

Bind the complete plan fingerprint or record snapshot, selected IDs,
expected outcome and criterion origin. Preserve `before_check`,
`after_result` or `unknown` for the prediction separately from prior
knowledge when selecting the method and numerical limits. A limit
declared in a saved plan is plan-defined. If a prediction or plan gives
only prose, allow an explicitly attributed numerical interpretation,
preserve the text and mark the interpretation as supplied separately.
If results were known, label it retrospective. Unknown order stays
unknown. Validate structured constraints and reject overrides. Never
parse an inequality out of free text. Allow qualitative review alone.

Use the [shared version 1 declarations](../2026-12-19-add-offline-experiment-design/design.md#share-criteria-and-controls-with-verification)
for both routes. Validate the same fields, units, dependencies and
prior knowledge before binding trial observations. Keep plan-defined
criteria immutable, including their control links and frame domains.
For a direct check retain any structured constraints in the record.
When reusing a recorded trial, recover its membership and controls
even if a caller supplies the same measurement under a new name or
preview limit. Reject attempts to remove prerequisites from that trial.
Keep a revised test separate. Without the plan a newly entered limit
cannot inherit plan provenance.

#### Resolve the full set before filtering

Apply the plan's [selection rule](../2026-12-19-add-offline-experiment-design/design.md#select-equivalent-checks-together)
to all declared prediction checks for each trial before considering
requested IDs. A selection containing `late_mute` alone fails if
`late_delete` measures the same marker under the same conditions.
Name every missing member. Preserve distinct limits, units, domains
and validity rules. Include all prerequisite chains automatically.
Leave unrelated checks out when requested.

Repeat the grouping against resolved role assignments before evaluating
any values. Resolve aliases for potentially equivalent declarations
even across the selection boundary. Reject an ambiguous split or one
exposed by actual bindings. This requires no measurements for excluded
checks. Retain the expected check, condition, prediction and criterion
IDs for each trial and target in the report, independently of produced
rows. A direct request uses its declarations and any recorded trial
bindings. It need not reconstruct an unavailable plan or reassess other
predictions to preserve their recorded dependencies.

#### Check the original prediction history

When a plan imports predictions, check the exact record snapshot
referenced by the plan before combining it with later history. For a
later record, reconstruct the prefix through that revision using the
record reader's canonical representation and apply the existing
`plan.check_record` against that prefix. Require the original ID,
revision, fingerprint, hypothesis and prediction content. Validate the
complete later record as well. A newer prediction can supersede an
earlier one without changing the historical check. Report both IDs.
A plan read on its own can use its embedded prediction with the link
marked historical. Claim no current association without a matching
record. A fingerprint establishes identity alone.

### 2. Accept scoped evidence through existing selectors

A request identifies trials, named observations, controls and applicable
predictions. Bind observations to record entries or to explicitly supplied
completed results and the [record's typed selectors](../2026-12-19-add-scientific-investigation/design.md#2-capture-selected-results-and-attributed-observations).
Keep trial and evidence IDs distinct. Resolve repeated references once
and retain all uses. Avoid arbitrary JSON paths, handwritten numerical
substitutes, code or command strings.

#### Resolve input roles

Use the [declared roles](../2026-12-19-add-offline-experiment-design/design.md#declare-the-inputs-for-a-trial)
on both routes. Each trial maps each observed role ID to one source
label. Resolve the label to its full path-independent identity and
interpretation. Compare identities across labels when checking for
aliases. Preserve separate labels and check each contributing source.
Check known constraints and any saved assignments. Apply the same map
to every selected check and transitive control, including observations
from different results. Check ordered inputs, common timeline origins
and the individual intervals, channels and views required by each use.
An explicit gap can leave an input unobserved. It cannot replace a
conflicting binding with an unresolved outcome.

Require the late marker and its lead to use the same `reference` and
`affected` sources. A marker from A/B1 and lead from A/B2 conflict
even when both pairs have the same rates, channels and durations.
Reject the request before evaluation and identify the trial, role
and conflicting uses. A separate baseline uses a distinct declared
role. Resolve another trial independently. Preserve the role map,
source identities and ordered uses in the report and [record trial](../2026-12-19-add-scientific-investigation/design.md#bind-recording-roles-within-a-trial).

#### Select the measurement

| Evidence | First numerical checks |
| --- | --- |
| [Analysis](../../../../toolkit/src/audio_investigation/_statistics.py) | Per-channel peak and RMS in linear FS and exact zero count in frames over the declared selection. |
| [Event](../../../../toolkit/src/audio_investigation/_events.py) | A bound candidate's absolute anchor in source frames. Preserve key, scan, category, ambiguity and edge limitations. |
| [Spectrum](../../../../toolkit/src/audio_investigation/_spectrum.py) | Band power in FS² or strongest bin center in Hz. Retain the actual band, window, resolution and valid slices. |
| [Comparison](../../../../toolkit/src/audio_investigation/_comparison.py) | Residual peak or RMS in FS on the named pair and view, a supported estimated lag in grid frames or a matched [event displacement](../../../../toolkit/src/audio_investigation/_comparison_events.py) in seconds. |

For event displacement use the record's association selector. Resolve
the originating side, scan and candidate key on the named comparison,
ordered pair and basis. Only `matched` with both validated scan and
candidate identities supplies a number. Retain the single event and
reported reason for an ambiguous, unsupported, unmatched, truncated or
out-of-overlap association. Its displacement is inconclusive and a
required control depending on it is unresolved unless a prerequisite failed.
Reject a guessed partner and distinguish an omitted example from a
reported non-match.

Validate each comparison ID, fingerprint and selector against its own
parent. Use the record's [reuse rules](../2026-12-19-add-scientific-investigation/design.md#recover-dependencies-on-reuse)
and [measurement equivalence](../2026-12-19-add-advanced-recording-comparison/design.md#recognize-a-measurement-across-previews)
for trial lookup, grouping, self-control checks and citation. The same
matched event in revision 6 previews of 10 and 20 examples is one
observation even with different parent IDs. Preserve both citations
when supplied. Reject conflicting values. A preview change cannot
establish a revised measurement or fresh evidence.

For matched events use the exact signed displacement Δ in elapsed A
seconds on the named timing basis. Positive means B is late. With
native rates Fa and Fb and applied B/A rate ratio r, `a_native` means
Fa × Δ frames and `b_native` means Fb × r × Δ frames, the observed
minus predicted native B coordinate. Use r = 1 without rate drift.
Keep both anchors, the map and exact ratios. Carry the applicable
timing and rate uncertainty into the selected domain. Reject frame
criteria missing a domain under drift correction or unequal rates.
Equal nominal Hz alone cannot establish a shared scale. Keep association
tolerance in A time. Distinguish the sign from the A minus B sample
residual. A caller-supplied shift cannot measure delay.
Preserve the unadjusted evidence. Withhold an independent timing
claim when the target itself determined the fit.
Keep ordinary checks usable without advanced comparison.

Follow the existing [source checks](../../../../skill/references/signal-analysis.md#check-the-result-before-combining-it)
and [record reuse rules](../2026-12-19-add-scientific-investigation/design.md#3-separate-reading-history-from-reusing-evidence).
Recheck each contributing source including indirect controls. Match
digest, decoder, raw interpretation, rate, channel order, selection,
view, method revision and settings. Use only explicit caller paths.
Never use a marked location or a generator's verification as the
measured effect. Checking identity does not reproduce or authenticate
an imported measurement.

Apply the [record selection rules](../2026-12-19-add-scientific-investigation/design.md#2-capture-selected-results-and-attributed-observations)
to targets and controls alike. Reject misbound inputs, invalid selectors
and unrequested views. An explicitly unavailable requested view or
metric yields a gap and an inconclusive row. Require matching detail
where supported, a fuller result or an explicit gap for a preview
omission. Reject an unresolved selection. A measured zero is usable.
Truncation or ambiguity limiting required support is inconclusive.
A whole-passage aggregate cannot measure a smaller interval. Require
the exact scope for aggregates and full support for local checks. A
shortlist omission gives no evidence of absence. Record declared gaps
without requiring a nonexistent recording. A missing file needed to
reuse a claimed measurement is an input failure.

#### Bind prepared material

For each target or prerequisite relying on a prepared relationship
name the manifest input, variant ID, control and variant source labels.
Use the [manifest reader](../2026-12-19-add-offline-experiment-design/design.md#identify-a-prepared-intervention).
For preparation under a supplied plan, compare the manifest's plan and
recipe fingerprints to that plan. Resolve the planned condition to
the selected member. On direct reuse preserve any recorded plan identity
without attributing new limits to it. Check both actual files
against the binding, including digests, interpretation, ordered channels,
intervals, edit and relevant maps. If the claim also relies on an
original recorded passage, recheck that source and its selection too.
Never follow a locator in the manifest.

Save the selected binding and source labels on each affected report
use. Check them against the trial's role assignments. This increment
adds [validation on record updates](specs/investigation-record/spec.md)
to the existing v1 history links. Validate on first use, including a
new claim without a report. On citation copy the validated links and
role assignments into the corresponding record trial entry
without modifying the original observation. At that point and on
each later use in verification, assessment or conclusion, resolve
the explicitly supplied manifest by name, compare its fingerprint
and extracted binding to the saved one and recheck all contributing
sources. Include indirect dependencies. Names are local aliases.
Reject duplicate names or an attempt to omit a recorded relationship.
Missing required inputs or a different preparation block the operation,
even for identical variant bytes. Historical inspection needs none of
these files. A separate fact about the variant alone needs only its
own measured evidence and source.

### 3. Check controls and criteria with the same numerical rules

Resolve one acceptance interval per numerical criterion. Use the
shared exact, range or target-and-tolerance forms. Never choose limits
from the data. A single measured displacement can test both the mute
and deletion criteria. Evaluate the shared lead once per trial and
carry its outcome to both rows. Keep the 11 ms event search separate
from both exact limits.

Record the measured scalar, usable scope, observation interval and
its basis independently of acceptable error. Exact counts and declared
digital sample values may use a point for that digital quantity.
Use applicable method bounds and explicit, justified uncertainty for
estimates. An analyst can widen known bounds. Never narrow them or
assume a missing required error bound is zero. Keep a resolution limit
distinct from a statistical confidence interval. Compare exact counts,
ratios and bin centers where available. For other finite values use
the full reported precision with decimal limits, before display rounding.

| Observation relative to allowed values | Result |
| --- | --- |
| Entirely inside, including either boundary | `met` |
| Wholly below or above a required bound | `contradicted` |
| Spans a limit or lacks required support or uncertainty | `inconclusive` with reason |

These results apply to one necessary numerical prediction under its
conditions. They do not decide whether a hypothesis is true. Keep
qualitative outcomes marked for analyst review. Expose measured
deviation from the target where defined and the actual limits.

Evaluate named controls first. Bind each to its own evidence and
criterion, independently of the target outcome. Require an explicit
rationale when no control is applicable. Reject missing control IDs,
cyclic dependencies and use of the target observation as its own
independent control. A declared evidence gap is a valid input.
A numerical contradiction on a control makes dependent trials invalid.
Inconclusive control evidence leaves validity unresolved. Preserve both
reasons when present. A qualitative control needs an attributed
assessment and reason. No branch turns an unknown control into a pass.
Propagate validity per criterion in dependency order. A failed
prerequisite takes precedence over unresolved ones, retaining all
reasons. Keep validity (`valid`, `invalid`, `unresolved`) separate
from a prediction's numerical outcome. Withhold directional outcomes
for either kind of blocked trial.

Return a row per trial, prediction and criterion. Keep the observation
visible even when the comparison is withheld. Include all failed or
unavailable dependencies and an explicit gap for an expected trial
without results. Preserve evidence shared by alternatives and repeated
outcomes of opposite sign. No averaging, majority vote or best-trial
selection. Keep planned checks left out of scope distinguishable from
completed ones.

#### Cite a verified trial in a record

Give every report row a stable ID. Retain the [expected membership](#resolve-the-full-set-before-filtering)
from the complete selection across check IDs. For an explicit assessment
pass the full report through `results` or
`investigation extend --result NAME JSON`. Name the input, fingerprint
and assessed row. Supply observation and gap bindings for the entire
set described below.

1. Resolve **all** rows sharing the trial and target observation from
   the full report, across predictions and criteria. Match the underlying
   source identities, scope, method and normalized selector even across
   aliases and display changes. Verify membership against the declarations,
   including equivalent checks with different IDs. Do not select
   dependencies from the summary or the analyst's assessment list.
2. Validate every member's prediction history, check, condition, criterion,
   target, ordered role assignments and complete prerequisite chain
   against record entries. Reject any substitution on an indirect control.
   Require unique matches for selectors, values or gaps, units, methods,
   support and provenance. A report or fingerprint alone supplies no
   observations. Recheck recordings and [prepared relationships](#bind-prepared-material).
   Reject divergent history, missing members, conflicting evidence or
   inconsistent validity before accepting any part of the update.
3. Populate the [record trial entries](../2026-12-19-add-scientific-investigation/design.md#preserve-controls-when-assessing-an-observation)
   together, or reuse identical entries. Preserve membership, row IDs,
   outcomes, reasons, citations and each entry's own control graph.
   Map controls to passed, failed or unresolved, keeping qualitative
   attributions. Derive validity separately per entry. Write only the
   requested assessment. Other entries remain available for later review.

On reuse consult those entries even when the analyst never assessed
the other prediction. Reject directional use of a blocked entry,
including by a direct check that omits its prerequisites. An independent
criterion keeps its own validity. The record remains inspectable without
the report or source files.

### 4. Review contrary evidence and revisions

For a follow-up supply the previous report and explain what changed.
Retain its fingerprint, relevant prior rows, method, criteria, evidence
identities and reason for revision alongside the new rows. Identify
changes in coverage, timing, filtering, normalization, controls or
exposure. A changed plan gets its own identity with explicit correspondence
between old and new checks. Carry earlier rows as historical statements.
Recheck any evidence actually used in the new evaluation. Never silently
select whichever method favors the explanation.

Use three material classifications for each check of a revised method.

- **Reused.** A known parent, overlapping selection or trial was used
  to choose the revision. Re-encoding, renaming or changing a measurement
  on the same passage gives reanalysis. Check available source, session,
  control, recipe and derivative relationships.
- **Declared fresh.** Document what was reserved, when the revised
  method and limits were fixed, the independent material and why it
  tests the claim. Require no known conflicting lineage. Use at least
  one eligible fresh trial before reporting an independent check of a
  revision. Limit the finding to the tested scope.
- **Unknown.** A new digest or seed alone cannot establish independence.
  Preserve the observation but withhold independent confirmation.

A new control made from the same programme cannot establish generality
across recordings. If a fresh result prompts another adjustment, include
it among the material used to develop that next revision. Preserve a
valid fresh contradiction even when several older trials agreed.

The skill compares the evidence with the [requested depth](../../../../docs/vision.md#investigate-a-cause).
For causal verification, identify a distinguishing prediction, direct
evidence or a controlled intervention on the target, usable independent
controls where required and the conditions excluding relevant alternatives.
Address unresolved contradictions explicitly. A matching synthetic
reproduction alone leaves the supplied recording's cause open. Explain
confidence from the evidence and its limits. Stop at the stated decision
or when further authorized checks have little value. Name the next useful
observation. Keep [listening evidence separate](../../../../skill/references/signal-analysis.md#keep-listening-evidence-separate)
and leave concealed work and recovery on their existing paths.

### 5. Keep exchange explicit and offline

Expose `verify_predictions(request, *, plan=None, record=None,
results=..., sources=..., manifests=..., previous=None)` through the
[public package](../../../../toolkit/src/audio_investigation/__init__.py).
Require at least one of plan and record. With both, the plan defines
the checks and the record supplies linked history or observations.
Use the [thin CLI](../../../../toolkit/src/audio_investigation/_cli.py).

| Operation | `audio-investigation verify` |
| --- | --- |
| Direct check | `check REQUEST.json --record RECORD.json` |
| Planned checks | `check REQUEST.json --plan PLAN.json [--record RECORD.json]` |
| Supply evidence | Repeat `--result NAME JSON`, `--source ID PATH` and `--raw ID RATE CHANNELS FORMAT LAYOUT` as needed. Use `--previous FILE` for a revision. |
| Bind prepared material | On both `verify check` and `investigation extend` repeat `--manifest NAME FILE`. Python `verify_predictions` and `record.extend` accept the same named inputs through `manifests`. |
| Explicit report export | `--output NEW.json` on check, equivalent to `report.save(path)` |
| Historical inspection | `show REPORT.json`, equivalent to `VerificationReport.load(path).summary()` |
| Full contents | `--full` on check or show, equivalent to `report.to_dict()` |

Use strict version 1 JSON for requests and reports with unique IDs,
references and finite values. Reject unsupported revisions, duplicate
keys and ambiguous bindings. Include method and software versions.
Default to a compact summary with subject identity, trial and control
outcomes, contrary evidence, gaps, omitted counts and limitations.
Keep full ordered rows, values, units, condition and revision details
in the report. No audio arrays or checkpoint contents. Inspection
follows no embedded paths and grants no current evidence checks.
An analyst can cite the original observations and report identity in
a new record assessment using the existing explicit update procedure.

Prepare the summary before publishing a requested export. Apply the
[fresh local output safeguards](../../../../toolkit/src/audio_investigation/_details.py)
after all source closes, without a detail envelope. Keep earlier reports
immutable. No automatic files. Return one JSON object with exit 0 for
completed checks including contradictions and inconclusive results.
Use `invalid_verification` for invalid requests, conflicting criteria
or malformed reports and `invalid_selection` for incompatible evidence.
Preserve existing input, plan, record, resource and I/O errors. Identify
the offending check or binding. Operational failure gives the Python
code and message on stderr with exit 1. Syntax errors give usage and
exit 2. Leave stdout empty and publish nothing on failure.

### 6. Verify with known outcomes

Use small independent lossless fixtures outside the checkout. Establish
criteria before viewing results. These limits apply to these checks only.

- **Timing.** Use a 96000-frame 48 kHz mono control at 0.125 FS with
  0.75 FS impulses at frames 12000 and 72000. With shared origins,
  mute or delete [48000, 48480). Require the lead shift to
  be exactly zero. Use original-grid matched events with a search
  tolerance of 11 ms to observe the change. Verify the actual marker
  samples independently at 72000 and 71520. The prediction tolerance
  is zero frames. Mute and deletion give 0 and −480 frames respectively.
  A two-frame lead displacement invalidates the dependent check.
  A missing reference leaves it unresolved. The zero count on the
  original selection remains usable.
- **Clock domains.** On the exact [drift map](../2026-12-19-add-advanced-recording-comparison/specs/recording-comparison/spec.md#scenario-a-moved-marker-falls-just-inside-tolerance)
  check the unit conversion independently of fitting, using point
  support for the prescribed digital coordinates. A +24
  frame criterion is met on B and contradicted on A (24 / 1.00005).
  Reject bare frames. Preserve the A seconds ratio. Use the actual
  estimate and justified uncertainty in installed checks. Never pass
  the prescribed coefficients as a measured fit.
- **Boundaries.** For +480 ± 1 frames check [479, 481], [481, 482]
  and [482, 482]. Expect containment, partial overlap and contradiction.
  Reverse sign to test the ordered pair. An aggregate short by one frame
  cannot establish the full requested result.
- **Mitigation.** At 48 kHz use an active passage in [48000, 48240),
  one 0.75 FS sample at 48240, zeros to 48288 and known nonzero
  programme at ±0.125 FS throughout [48288, 48480). Compare independent
  240-frame and 480-frame mutes starting at 48000 on the same control.
  Require the unmuted transient and programme measurements and an
  unchanged lead-in. Check peak ≤ 0.125 FS over [48240, 48288) and
  zero count = 0 over the programme interval separately. The short
  mute gives 0.75 FS and 0 zeros. The long mute gives 0 FS and 192
  zeros. Report 4 ms of additional programme loss. Repeat with fresh
  material and presentation unavailable. No claim about hearing or the
  cause of the initial transient follows from either measurement.
- **Revision.** Use the [independent timing reference](../../../../docs/listening-evaluation.md#compare-two-recordings)
  after a fit on the disputed edit. Keep both outcomes and rerun with
  predeclared limits on a reserved pair. Record a valid disagreement
  and a reused derivative separately. Review the report with the audio
  absent and confirm no listening state changes.

**Observed during planning.** Independent PCM16 inputs in a temporary
directory gave the stated timing and mitigation measurements with
`compare` and `analyze`. Moving the lead alone by two frames preserved
the −480-frame late displacement. This checks the fixtures and existing
measurement paths. The proposed verifier still needs implementation.
The WSL environment used Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1,
SoundFile 0.14.0 and libsndfile 1.2.2. It imported checkout `201e274`
with installed package metadata 0.1.0 while
[pyproject.toml](../../../../toolkit/pyproject.toml) declares 0.1.1.
Check the installed metadata again during integration.

## Risks / Trade-offs

- **Post hoc thresholds** → Show criterion origin, prior knowledge and
  amendments. A file cannot prove when someone learned a result.
- **Apparent precision** → Preserve units, measurement support,
  uncertainty and method limitations through display and export.
- **Hidden common ancestry** → Require an independence rationale and
  disclose incomplete lineage. Avoid a claim of statistical independence.
- **Competing valid explanations** → Keep all relevant outcomes and
  make the analyst explain any move from agreement to a scoped cause.

## Migration Plan

Add the report reader, verification operation and skill reference
alongside the two preceding increments. Support existing records and
plans without rewriting them. Removing these entry points leaves the
original evidence and self-contained reports in user workspaces.
