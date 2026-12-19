# Design

## Context

See the [proposal](proposal.md), [investigation method](../../../docs/vision.md#investigate-a-cause)
and [evidence ownership](../../../docs/architecture.md#evidence-and-private-memory).
Today the skill can check competing explanations, but each toolkit result
describes one operation. The internal [Investigation](../../../toolkit/src/audio_investigation/_results.py)
holds a serialized result. [Listening runs](../../../toolkit/src/audio_investigation/recovery.py)
own attempts, receipts, answers and recovery. Neither tracks how a
prediction or an explanation changed over several observations.

## Goals / Non-Goals

Keep one question and its decision understandable from a small portable
record. Support a first hypothesis before files are available, preserve
contradictory results and make the scope of any reassessment explicit.
The analyst supplies scientific judgments. The toolkit checks the record,
evidence references and source associations.

Exclude automated ranking, confidence percentages, experiment scheduling,
stimulus generation and automatic verdicts. Do not start listening, run
measurements on import, build an index or discover previous cases. No
new dependency, project setup or service is required.

## Decisions

### 1. Use a versioned snapshot with ordered additions

Expose `InvestigationRecord` separately from the result and checkpoint
types. Store a strict UTF-8 JSON object with `schema_version: 1`, a
caller-chosen `record_id`, the question, decision, requested depth and
an ordered list of revisions. A revision groups one submitted update
and has a consecutive number and stable entry IDs. The first revision
can be empty. Use file order within a revision. A single mutable summary
would erase the distinction between an original prediction and one
written after seeing a result. A database would add installation and
lifetime concerns to a standalone file workflow.

Use a self-contained snapshot for each export. Keep the prior file
unchanged. An update names the record, parent revision and parent
fingerprint over the complete validated snapshot. Use a deterministic
JSON encoding and SHA-256, consistent with comparison identity, to
distinguish two branches of the same length. This checks which snapshot
the caller selected. It gives no proof of authorship, timing or truth.
No automatic merges.

| Entry | What the analyst can recover |
| --- | --- |
| Hypothesis | An explanation, mechanism if known, conditions and alternatives. Include measurement or playback artifacts when plausible. |
| Prediction | One hypothesis ID, observable outcome, comparison conditions, what would count against it and prior knowledge (`before_check`, `after_result` or `unknown`). Identify prior clues. |
| Observation | A selected toolkit finding, attributed report, sighted listening citation or evidence gap with provenance and conditions. Preserve known limits or the reason a check is unusable. |
| Trial | A prediction's use of a target observation for a particular check, condition and criterion. Retain input roles, controls, evidence, validity, any preparation links and verification citation. Group all uses of the same target in the trial. |
| Assessment | One hypothesis and its prediction links. For each give the observation ID, applicable trial entry ID, `supports`, `contradicts` or `inconclusive`, and why. Include the analyst's current reading and remaining uncertainty. |
| Conclusion | Relevant assessment IDs, achieved depth, scope, decision, alternative explanations, unresolved questions, stop reason and useful next check where applicable. |

Use unique IDs within the record. References point to earlier entries
of the appropriate kind in that record. Require each assessed prediction
to belong to the named hypothesis. Reject evidence gaps and invalid
controls as directional evidence for affected predictions. Keep other
valid observations separate. A single observation can challenge one
prediction and support another. No extra vote follows from citing it
twice. Allow a conclusion reporting no result with the reason and
missing evidence.

#### Preserve controls when assessing an observation

Before assessing controlled evidence, append the complete set of trial
entries for that target in one revision. Keep a shared trial ID and
target observation, with a unique entry ID per check, condition,
prediction and criterion. Declare the expected combinations of those
four IDs, avoiding forward references to later entries. Validate the
complete set on update and load. Include uses awaiting assessment.
Preserve each criterion's own controls or rationale for none. For each
control retain its ID, prerequisites, observation or explicit gap, criterion,
attributed outcome and reason. Reject cycles, missing links, conflicting
duplicates and self-controls. Assess only the entries explicitly chosen.

For manual trials the analyst declares the uses. For a [report
citation](../2026-12-19-add-hypothesis-verification/design.md#cite-a-verified-trial-in-a-record)
the verifier supplies the complete membership across check IDs, report
fingerprint and original trial and row IDs. Reuse an identical set on
a later citation. A simple observation with no applicable trial can be
cited directly with a reason.

#### Bind recording roles within a trial

For each trial declare the roles required by its target and controls.
For each measured use map its ordered inputs to these roles. Retain
the role, source label, full path-independent identity and interpretation
with the trial. Resolve each role once across all entries, including
indirect controls and entries added in later revisions. Validate the
saved assignments against the observations on load and update. Recheck
contributing files on use. A gap can leave an input unobserved.

For instance, `reference` and `affected` identify the same ordered pair
at the lead and late markers. Their measurement intervals differ.
Check the declared intervals, channels and common timing origins on each
use. A different recording under a new label cannot fill `affected` for
the lead. A separate baseline needs its own declared role. Another
trial may bind those roles anew without changing earlier assignments.

#### Recover dependencies on reuse

Derive validity separately for each entry on update, load and reuse.
Any failed prerequisite makes that use `invalid`. Otherwise an unresolved
control or control gap makes it `unresolved`. If all required controls
pass, the use is `valid`. Retain all reasons. Allow only inconclusive
links for invalid or unresolved uses, target gaps and inconclusive
verification rows. Apply the same restriction to conclusions relying on
the link. Check unassessed entries too. Never accept a bare observation,
a renamed copy or a fingerprint in place of its recorded trial for the
same prediction and conditions. Match the underlying source, scope,
method, measurement settings, selector and condition independently of
local labels, trial IDs and presentation choices. Reject a control that
is the target measurement under another name or preview. Changing a
blocked use requires an explicit revision with new evidence or changed
conditions. Preserve independent uses of the same observation.

#### Preserve revisions and scope

A correction appends an entry with a fresh ID, `supersedes` and a reason.
Require the current predecessor of the same kind and subject. A changed
question starts another record. Preserve earlier links without retargeting
them. Show original and revised statements together on inspection.
A new finding is unassessed until linked. Flag affected assessments and
conclusions for review when their inputs change. Retain the last
conclusion as of its own revision and flag later unreviewed evidence
even if a new assessment has already cited it. A revised conclusion
identifies what it considered and what remains open.

Use the [three depths](../../../docs/vision.md#investigate-a-cause) with
`unresolved` also available for achieved depth. Default root-cause work
to mechanism identification. An analyst claiming causal verification
must identify the target, distinguishing prediction and direct evidence
or controlled intervention under the stated conditions. Check that the
cited observation covers that target. A synthetic control can establish
what happened in the control alone. Preserve the analyst's judgment as
an attribution. The later verification increment owns evaluation against
formal criteria. Keep the vision's proposed confidence vocabulary optional.

### 2. Capture selected results and attributed observations

Use explicit result inputs and typed selectors. Python can supply a
completed result or its summary. The CLI accepts the same summary JSON.
Accept the established summary shapes below, using the specified
operation and supported method revision. A generic user-supplied path
to a number could detach it from its channel, reference or units.

| Result | Initial selectors and required context |
| --- | --- |
| `analyze` | Select a channel by `source_index` and its level or zero count. Use actual selection, units and method conventions. Preserve linear zero and missing logarithmic values with reasons. |
| `events` | Select a candidate by scan ID and key from the supplied candidates. Validate channel, bounds, anchor and parent settings. Preserve category, evidence, coverage and omissions. A rank alone cannot identify a candidate. |
| `spectrum` | Select channel band power or strongest bin. Carry actual band, window, resolution, source support, units and limitations. |
| `compare` | Select timing, a named view and ordered pair's residual or a reported event association. Preserve both inputs, comparison ID, original context, reference, operations, maps, support and fit limitations. |

For [event associations](../../../toolkit/src/audio_investigation/_comparison_events.py)
bind the comparison ID, basis, ordered pair, originating side (`a` or
`b`), scan ID and candidate key. Resolve exactly one displayed association
on that side, checking the scan against the corresponding input. For
`matched` require the other scan ID and key too. Validate both anchors
and the exact signed delta. Normalize either starting side to the same
ordered A/B match for reuse.

Preserve each comparison ID, result fingerprint and original selector
as provenance. After validating each separately, apply the [measurement
equivalence rules](../archive/2026-12-19-add-advanced-recording-comparison/design.md#recognize-a-measurement-across-previews)
to fixed and extended comparisons. A revision 6 rerun changing only
`--limit` retains the same trial dependencies even with a new ID.
Retain a later citation alongside the earlier one. Reject a mismatched
parent ID or a conflicting value for equivalent evidence. Keep changes
to the search tolerance, timing basis or selected pair distinguishable.

For `ambiguous`, `unsupported`, `unmatched`, `truncated` or
`out_of_overlap` require only the originating event. Capture a
displacement gap with the status as its reason, the anchor, support,
any further explanation and available alternatives. Reject a supplied
counterpart on such a row. Partner examples, scan candidates and counts
cannot fill an omitted association. Apply the preview rule below.

Validate the result before extracting the selected value. Derive fields
from the actual summary, including parameter values and software versions.
For `analyze` use the declared operation and analysis-specific fields
because its method block lacks a name. Check candidate and comparison
bindings using existing logic. Accept a corrected view only when its
published summary contract is supported, retaining the actual model and
both original maps. The record workflow can ship with fixed comparisons.
Reject unknown revisions for extraction with a clear reason. Older
captured observations remain inspectable as history.

Use one selection rule for record extension and later verification.
Validate the requested operation, source, pair, channel, basis, method
and selector before inspecting availability. Resolve in this order.

| Supplied evidence | Action |
| --- | --- |
| Invalid selector, incompatible binding, unrequested view or duplicate match | Reject the operation without publishing. |
| Correctly requested metric or parent view explicitly unavailable | Capture a gap with the original reason, requested scope and provenance. An ambiguous alignment can explain a missing aligned residual. |
| Preview omits the requested item | Require matching detail where supported, a more complete result or a separately declared gap. An unresolved selector fails with guidance. Omission alone says nothing about availability or absence. |
| Exactly one measured value, including zero | Retain the value and support. Keep any unavailable logarithmic representation separate. |

Reject unexplained missing fields as malformed input. Save the
extracted value and sufficient context to trace it, plus a fingerprint
of the supplied result and the selector. Leave audio, arrays, detailed
logs and unrelated findings at their source. A source match cannot
validate the numerical contents of supplied JSON. Label those contents
as imported and keep reproducing the measurement a separate, explicit
operation.

An attributed report carries the observer's words, relevant interval
and listening conditions where known. Keep the analyst's interpretation
in the assessment. For prior model listening, the skill can cite a
judgment after [private sighted review](../../../skill/references/recovery.md#private-sighted-review).
Retain only the selected account, condition, actual source view and
a reference to the matching item and attempt. The record reader never
opens a checkpoint. Treat a supplied citation as historical. Require
the existing matched receipt and answer before asserting model hearing.
Keep missing presentation as a gap. Exclude concealed material, blind
keys, accounting data and continuation handles from the record.

### 3. Separate reading history from reusing evidence

Follow the [source checks](../../../skill/references/signal-analysis.md#check-the-result-before-combining-it).
Source labels such as `control` and `affected` bind to the result's full
source metadata except the locator, using [source_identity](../../../toolkit/src/audio_investigation/_selection.py).
Keep selections and transform histories on each observation so a source
can contribute several views. Bind a source label once. Accept a new
recording under a new label.

1. **Inspect.** Validate the snapshot and resolve internal references
   only. Report saved assessments as historical with current source checks
   outstanding. Never treat a path in a record, result or update as
   authority to open files. Only caller-supplied arguments identify inputs.
2. **Extend.** Before adding a measured finding or relying on recording
   evidence in a new trial, assessment or conclusion, collect the referenced
   observations, including indirect controls through trials, assessments
   and superseded claims used in the reasoning. A revised control flags
   dependent claims for review without changing the historical trial.
   Check every contributing source once. An unrelated old finding needs no
   access. A hypothesis or attributed note can be added without audio.
3. **Check.** Require explicit paths by source label and complete fresh
   raw descriptions where applicable. Use `open_audio`, compare the full
   path-independent source identity, reconstruct selections with the
   recorded order and absolute bounds and verify the resulting semantics.
   Check the specific pair, timing view, support and provenance of each
   citation. Keep decoded-MP3 caveats. Never match by digest alone or
   merge two labels based on the same path. A relocated identical input
   is eligible if its interpretation also matches. Leave stricter path
   rules for render, candidate preparation and recovery unchanged.
4. **Commit the update in memory.** Accept the entire proposed revision
   only after successful validation and closure. On any failure identify
   the source and affected entry, preserve the prior snapshot, and let
   an independent update proceed separately. Show check results for
   this operation only. Reopening never inherits a current match.

#### Preserve preparation history

Define optional v1 links for each target or control use that depends
on a prepared relationship. Preserve the [manifest binding](../2026-12-19-add-offline-experiment-design/design.md#identify-a-prepared-intervention)
and record source labels even when the observation describes only the
variant WAV. Treat the preparation as part of the conditions of that
use. Validate the saved structure and references on load. Preserve
them on export without opening a manifest or audio file.

This increment has no manifest validator. Reject new dependent claims,
including indirect conclusions, until the [verification increment](../2026-12-19-add-hypothesis-verification/specs/investigation-record/spec.md)
can validate them in the current operation. A saved success or a new
label cannot confer validation. Allow independent file facts and
unrelated updates. The initial record workflow needs no generator.

### 4. Share a small interface across Python and the CLI

Use the [record contract](specs/investigation-record/spec.md). Keep
`_cli.py` responsible for parsing and forwarding arguments. Use a JSON
request for a group of related entries so the shell does not have to
encode nested links or supply one switch per evidence field.

| Python | `audio-investigation investigation` subcommand |
| --- | --- |
| `InvestigationRecord.create(request)` | `create REQUEST.json` |
| `InvestigationRecord.load(path)` and `record.summary()` | `show RECORD.json` |
| `record.to_dict()` | `--full` on create, show or extend |
| `record.extend(update, results=..., sources=...)` | `extend RECORD.json UPDATE.json` with repeated `--result NAME JSON`, `--source ID PATH` and `--raw ID RATE CHANNELS FORMAT LAYOUT` as needed |
| `record.save(path)` | Optional `--output NEW.json` on create or extend |

For example, given an existing prediction about a mute, the following
entry selects a measurement. The outer update supplies its parent
identity and ordered entries. The caller supplies the result as
`--result levels levels.json` and its original as
`--source affected affected.wav`.

```json
{
  "id": "o1",
  "kind": "measurement",
  "operation": "analyze",
  "result": "levels",
  "source": "affected",
  "select": {"source_index": 2, "metric": "rms_fs"},
  "conditions": "Original channel over the suspected interruption"
}
```

Return an independent snapshot on success. Default stdout is one strict
JSON summary with identity, revision and fingerprint, current conclusions,
contrary evidence references, pending review and relevant limitations.
Show counts and omissions for long histories. Allow full record output
on explicit request, including creation or extension without saving.
Reject duplicate JSON keys, incorrect types, non-finite numbers, unknown
schemas, dangling or forward references and competing revisions before
use. Provide actionable `invalid_investigation` errors for malformed
records or updates, `invalid_selection` for conflicting bindings and the
existing input, resource and I/O errors. Keep stderr JSON and exit 1
with empty stdout on operational failure, usage and exit 2 on syntax
errors.

Use the [staged output](../../../toolkit/src/audio_investigation/_details.py)
lifecycle for an explicit new destination. Write the snapshot itself,
without a detail envelope. Refuse existing paths, aliases and late
collisions. Publish only after successful checks, source closure and
serialization. Do not change the existing detail format. Keep temporary
resources private and clean up on handled failure. Record storage grows
with selected entries. No sidecars or automatic archives.

### 5. Keep skill guidance proportional

Add a short route and an on-demand investigation reference to the
[existing skill](../../../skill/SKILL.md). Follow the [skill delta](specs/audio-investigation-skill/spec.md).
Use the record for substantial work or an explicit record request. A
short direct impression, level or plot remains independent. Continue
to resolve concealment and recovery first. Give the shortest answer
that explains the decision, changed assessment, contrary evidence,
actual depth and useful next discriminator. Keep the full history local.

### 6. Check one investigation across interfaces

Use a 48 kHz lossless control with nonzero samples in [48000, 48480)
and a single nonzero marker at frame 72000 surrounded by at least 960
zero frames on each side. Derive one copy by replacing the 480 active
frames with zeros and a second by removing them. Use a common unaffected
lead-in. Check the original grids with one-frame level measurements at
both predicted positions. This makes the check independent of detector
thresholds and any fit over the edit.

- Record both predictions in Python before examining the copies. Add
  the possibility of mismatched crop origins. Export, inspect through
  the installed CLI in a different directory and extend using actual
  toolkit summaries. Recover the history in Python.
- Expect a marker at control frame 72000 to stay at 72000 for the mute
  and move to 71520 for deletion. Require exact native bounds. Record
  why a zero count alone cannot identify deletion. Preserve an earlier
  interpretation when a corrected reference challenges it. With an
  ambiguous reference, retain both alternatives and the timing gap.
- Check exact round-trip values, units, IDs, order, support and reasons.
  Use different stored channels and a nonzero crop. Replace only B and
  separately change the raw rate. Require the dependent association to
  fail and an independent A-only update to succeed. Confirm input bytes,
  prior export and unrelated listening state remain untouched.
- Verify ordinary requests stay short and a missing presentation
  supports no listening claim. Check the guidance against a concealed
  continuation without exposing the case to the listener.

## Risks / Trade-offs

- **Hindsight** → Preserve prior knowledge and entry order. An analyst
  can still misstate when a prediction was formed.
- **Untrusted or stale inputs** → Treat imported records as accounts,
  recheck explicit sources for use and keep reproduction separate.
- **History grows or contains private observations** → Extract only
  selected findings, provide a compact default summary and export to a
  caller-selected workspace only on request.
- **False certainty from a tidy record** → Keep unsupported predictions,
  conflicting evidence and achieved depth visible. No automatic scoring.

## Migration Plan

Add the public type and subcommand alongside current operations.
Existing result, checkpoint and ledger formats stay unchanged. Document
the v1 exchange format and read errors for unsupported versions. The
new route and operations can be withdrawn together while retaining
previously saved ordinary JSON for inspection.
