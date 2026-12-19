# Investigate a cause

Resolve [recovery](recovery.md) and [concealment](pairs.md) first.
For a direct request such as “How many frames in channel 2 are exactly
zero?”, use [signal analysis](signal-analysis.md) and return the count
over the actual selection. No record, hypotheses or listening run needed.

## Start before the decisive check

1. State the question, decision and requested depth. Locate the effect
   along the observed path, identify a mechanism (the usual root-cause
   objective), or test causality under specified conditions. Keep the
   user's words separate from observations and your interpretation.
2. Consider competing explanations including playback and measurement
   artifacts. Write distinguishing predictions before inspecting new
   evidence where feasible. Disclose clues already seen. If an impression
   was requested, preserve it before diagnostic prompting where possible.
3. Choose the smallest authorized check that can change the decision.
   Prefer independent controls. Verify identities, interpretation, native
   half-open intervals, original channels, transforms and actual support
   [before combining results](signal-analysis.md#check-the-result-before-combining-it).

For “Were 10 ms muted or removed?”, assume a common origin, 48 kHz and
no compensating edit. A later marker at 72000 should stay there after
a mute and move to 71520 after deletion. A mismatched crop can mimic
movement. Check an unaffected lead and both marker positions on the
original grids. Keep [comparison](comparison.md) results from the
original and any adjusted views. A fit through the interruption can
absorb the displacement. If an independent lead changes the answer,
retain both results and explain why the latter reference matters.

If a shared landmark exists but the method could miss a difference,
[plan a check](experiments.md#choose-the-next-check) and make temporary
known variants of a copy when useful within scope. Measure the clean
control and each change independently. Require the lead to stay fixed
and recover both predicted shifts before trusting that method here.
Then [check the prediction](verification.md) on the actual pair. Report
any failed control. Without trustworthy correspondence a demonstration
only explains the variants. Stop and identify the missing independent
timing reference. Do not start acquisition.

## Keep working files separate

Use memory or a private temporary directory outside the checkout for
snapshots, controls, intermediate measurements and detail. After validation
and source closure publish just the requested files at unused paths.
For a record-only request identify entries relying on temporary files
and explain which originals, interpretations, controls, variants and
named manifests would be needed to recheck them. Inspection survives
their removal. Keep private listening state separate. Remove only
disposable files you created. Preserve originals, exports, dependencies
of unfinished work and [recovery state](recovery.md#handoff-and-cleanup).

## Keep a local account

Use the installed `~/.venvs/audio-investigation/bin/python`. Keep the
record private unless explicitly asked to export it to a fresh local
path. For example, start with the actual question and conditions.

```python
from audio_investigation import InvestigationRecord

case = InvestigationRecord.create({
    "record_id": "interruption", "question": "Muted or removed?",
    "decision": "Restore 480 frames?", "entries": [
        {"id": "user", "kind": "report", "observer": "user",
         "account": "Sound dropped out", "conditions": "Playback path unknown"}
    ]})
entries = []
for name, frame, contrary in [("mute", 72000, 71520), ("deletion", 71520, 72000)]:
    conditions = "Common 48 kHz start and no compensating edit"
    entries.extend([
        dict(id=name, kind="hypothesis", explanation=name, conditions=conditions),
        dict(id=name+"-p", kind="prediction", hypothesis=name, conditions=conditions,
             outcome=f"Marker at {frame}", against=f"Marker at {contrary}",
             prior_knowledge="before_check", clues="User report only")])
case = case.extend({**case.parent(), "entries": entries})
```

Append observations and assessments in order. For example, with a
completed `analyze` result named `level` for the actual channel and an
explicit local path `path`, use the following form.

```python
entry = dict(id="late", kind="measurement", operation="analyze", source="B",
             result="marker", select=dict(source_index=0, metric="rms_fs"),
             conditions="Native frame 72000 on B")
case = case.extend({**case.parent(), "entries": [entry]},
                   results={"marker": level}, sources={"B": path})
```

- Use `gap` with `missing`, `conditions` and `reason` for unavailable
  evidence. Check omitted previews separately. Zero samples alone cannot
  distinguish a mute, intentional silence and material lost elsewhere.
- Before linking controlled findings, declare all uses in the same
  revision. For each `trial` give the shared `trial` ID, `target`,
  `check`, `condition`, `prediction`, `criterion`, and `expected` list
  of all four-field combinations. Give the entry's measured `roles`
  and ordered `inputs` per target and control. Each control in `controls`
  names its `id`, `prerequisites`, `observation`, `criterion`, `observer`,
  `outcome` and `reason`. With none, explain `no_controls`. Set `validity`
  to `invalid` for any failed prerequisite, otherwise `unresolved` for
  missing or unresolved checks, otherwise `valid`.
- An `assessment` gives `hypothesis`, `reading`, `uncertainty` and
  `links` naming `prediction`, `observation`, applicable `trial` entry,
  `direction` and `reason`. An unchanged marker can support a mute
  (`supports`) and challenge deletion (`contradicts`). Use
  `inconclusive` for a gap or failed or unresolved control. A repeated
  citation adds no independent support. Use a fresh ID, `supersedes`
  and `change_reason` for corrections. Check `case.summary()` for
  contrary evidence and pending review.
- Record a `conclusion` with `assessments`, `achieved_depth`
  (`unresolved`, `localization`, `mechanism_identification` or
  `causal_verification`), `scope`, `decision`, `alternatives`,
  `open_questions`, `stop_reason` and a useful `next_check`. For no
  result give `missing`. Verification requires a `cause` naming the
  actual `target` source, distinguishing `prediction`, supporting
  `observation` and `basis` of `direct` evidence or a controlled
  `intervention`. A synthetic control can establish its own behavior
  alone. Without a reliable reference leave both timings open.

## Keep review sighted

Open an earlier record only for explicit sighted work. Use
`InvestigationRecord.load(path)` and `to_dict()` for exact history.
Attribute saved claims to the earlier account. On reuse, pass every
contributing original explicitly in `sources`, including controls. For
raw PCM supply a fresh `(path, RawPCM(rate, channels, format, layout))`.
A successful check establishes an association with imported evidence.
Reproduction needs a separate measurement. With B unavailable, identify
the blocked A/B inference and continue independent A checks. Leave
unvalidated preparation links historical.

For an [assessed trial](verification.md#bind-the-check) inspect all uses,
including unassessed predictions and indirect controls. Check the original
prediction revision and each ordered role. Repeat named manifests on
verification, citation and dependent updates. Equal variant bytes alone
cannot establish the edit, control or map. On replacement preserve the
old account and label new independent evidence separately. A failed
lead invalidates that use even after the report is gone. An unmeasured
lead leaves it unresolved. Neither permits marker-only support.

Only cite a prior model judgment after [private sighted review](recovery.md#private-sighted-review)
matches a saved receipt and answer by item and attempt. A `listening`
entry retains only `item`, `attempt`, actual source `view`, `conditions`
and selected `account`. A prepared file, receipt alone or saved citation
cannot establish hearing. Without presentation leave sound open and
continue independent measurements. Keep the record, predictions, earlier
answers, keys and diagnostic clues out of concealed passes and neutral
continuations. Use only the protected handoff. Disclose exposure and
withhold a blind claim if the listener already knows the history.

Stop when the decision is supported or further permitted work is unlikely
to change it. Give the shortest answer separating heard, measured,
inferred and unresolved findings. Mention contrary evidence, what
changed, achieved depth and any useful discriminator. For example, if
a longer mute suppresses both a transient and more programme material,
report both effects. Mechanism and audibility can remain open.
