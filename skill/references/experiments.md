# Plan a check or prepare offline material

Resolve [concealment](pairs.md) and [recovery](recovery.md) first.
Only the sighted analyst uses this guide. Keep plans, predictions,
diagnostic filenames, keys and earlier answers out of the listener's
context, including retries. With prior exposure disclose it and
withhold a blind claim.

## Choose the next check

Start with the decision and existing evidence. Prefer an independent
check on supplied files if it can distinguish the explanations. Explain
what would change the decision and why this check is worth the time,
risk and cost. Prefer a repeatable comparison with one variable changed.
State the control, fixed factors, procedure, target, usable support,
assumptions, expected outcomes, tolerances, invalid trials and stopping
point. For planning alone stop here. Run no trial and generate no audio.
Keep the plan in the answer unless export was requested.

For a proposed longer mute, compare both durations against an active
unmodified control. Hold source, start, gain and clock fixed. Check
the lead, transient peak and later wanted samples independently. Agree
on the peak ceiling and allowed loss first. Reject an inactive baseline
or changed lead. Stop when suppression and its cost are clear or the
comparison is invalid. If asked to run the check, use
[private working files](investigation.md#keep-working-files-separate).

For example, with a matching unaffected passage at 48 kHz, compare
the native grids at an independent lead and a unique later marker.
Keep channels, origins and clock fixed. Expect zero displacement at
the lead. A 480-frame mute predicts zero later shift and a deletion
predicts −480 frames. Exact limits are appropriate for known digital
copies. Choose an association search wide enough for both. Ambiguous
matches, different starts, drift or another edit can invalidate that
interpretation. Stop after a discriminating comparison or identify the
missing reference. A zero count alone cannot settle timing.

If a device mechanism requires a missing input-side capture, describe
the synchronized before/after observations that would locate the first
change. Available files can still establish their own timing and levels.
Leave the mechanism open. Never probe equipment, play a stimulus or
start acquisition here.

For structured exchange use the installed environment
`~/.venvs/audio-investigation/bin/` and
`audio-investigation experiment plan REQUEST.json [--output NEW.json]`
or `experiment show PLAN.json [--full]`. For explicit investigation
imports or a fresh association check add `--investigation RECORD.json`.
Otherwise a saved link is historical. Preserve prior clues separately
for prediction, method and limits. Keep all criteria and independent
controls on a shared check. Use the same ordered roles across its lead
and target. For a portable plan pass this structure to
`ExperimentPlan.create(request)` and use `.save(path)` only for explicit
export. Use distinct IDs within each list.

- Set `schema_version` to 1. Give `question`, `decision`, `alternatives`
  (id, explanation), `predictions` (id, hypothesis, conditions, outcome,
  prior_knowledge), `conditions` (id, description) and `roles` (id, origin,
  optional rate_hz and recipe member ID). For explicit record links use
  `imports` (hypothesis, prediction) and pass `investigation=case`.
- Each ordered entry in `checks` needs id, condition, rationale,
  control_material, varied, fixed, procedure, assumptions, invalid_if,
  stop_when, target, support, prior_knowledge and a prerequisites list
  of missing requirements with reasons. Add a method, settings and inputs.
  For a marker use `method="compare", metric="event_displacement",
  unit="frames", basis="original", settings={"event_tolerance_ms":11}`
  and ordered `inputs` such as `dict(role="reference", frames=[71000,73000],
  channels=[0])` followed by the affected side. With unequal or unknown
  rates or drift correction specify `frame_domain` as `a_native` or
  `b_native`, or use seconds on A. For a qualitative review use
  `method="qualitative"`, empty settings and text outcomes.
- Each entry in `criteria` needs id, check, prediction, outcome, controls
  and prior_knowledge. For example, use `outcome={"exact":-480}` and
  `controls=["origin"]`. For no controls explain `no_controls`. Define
  each entry in `controls` with its own id, check, rationale, outcome,
  prerequisite controls list and prior_knowledge. Choose `before_check`,
  `after_result` with `clues`, or `unknown` truthfully.

## Prepare just the requested files

Resolve uncertainties that affect samples first. For a repeat, insertion
adds a full copy after the block and delays everything later. Overwrite
replaces the next equal-length span on the specified channels and keeps
later timing fixed. Ask which is wanted when ambiguous. Never guess,
pad a short overwrite or silently prepare both.

For direct markers agree on grid, channel order, levels and positions.
Use the installed Python in a private workspace with a new destination.
Adapt the following to the requested values.

```python
from audio_investigation import generate_stimuli

events = [dict(id=f"ch{ch}", kind="marker", channel=ch, start=i, stop=i+1,
               value_fs=0.25) for ch, i in enumerate([1200, 2400, 3600])]
recipe = dict(schema_version=1, control=dict(kind="synthetic", rate_hz=48000,
              frames=4800, channels=3, events=events), variants=[])
print(generate_stimuli(recipe, "markers"))
```

Give the channel/frame key, rate, actual levels and new paths. Channel
indices imply no speaker assignments. Skip hypotheses, scans, listening
and persistent memory. For an explicit recipe or saved plan use
`audio-investigation experiment generate --recipe RECIPE.json --output-dir NEW`
or replace the recipe option with `--plan PLAN.json`.

For selected passages set `control=dict(kind="recording", input=view)`
with the full `inspect` summary as `view`. Pass `--source PATH` and any required [raw
description](signal-analysis.md) separately. Preserve the original.
Each variant needs id, kind, start and stop on the half-open control
grid. Use zero-based `channels` for `mute`, `invert`, one-frame `click`
with `delta_fs`, `clip` with `threshold_fs`, `attenuate` with `gain` and
`repeat` with `mode="overwrite"`. Omit channels for `delete` and
`repeat` with `mode="insert"`. Give each variant one edit only.
After success read the private manifest for actual changes, original
coordinates, joins, removed material, versions and limitations. Identify
the unmodified control and requested copies in recipe order.

Distinguish a prediction, a known intervention, a separate measurement
and an interpretation. A similar injected click demonstrates a possible
waveform. To distinguish causes on the supplied path, seek corresponding
input and output evidence or a controlled change there. The prepared
files establish no hearing or audibility. Follow [presentation](presentation.md)
only for a separately requested listening pass.
For [prediction checks](verification.md), measure the actual copies
with [signal analysis](signal-analysis.md) or [comparison](comparison.md).
Pass the named manifest and contributing files at every dependent step.
