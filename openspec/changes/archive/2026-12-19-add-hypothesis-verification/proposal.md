# Proposal

## Why

A longer mute can suppress a transient and remove wanted music at the
same time. The [offline investigator](../../../../docs/roadmap.md#release-02--offline-investigator)
needs to check both predictions against fresh evidence and explain what
the result establishes about mitigation, audibility and cause.

## What Changes

- Check numerical predictions from a saved experiment plan or directly
  from an investigation record. Keep the original prediction, observation
  method, required coverage, control conditions and limits visible.
  Use the plan's criterion format for both routes. Identify the clock
  for corrected event displacements in frames. Bind each shared input
  role once per trial so a control cannot borrow another pair's lead.
- Evaluate the declared criteria and controls in Python and the CLI.
  Distinguish a valid contradiction from an invalid trial, missing
  coverage or uncertainty that straddles a limit. Keep independent
  results available and preserve conflicting findings. When citing one
  row, preserve the dependencies and validity of every prediction
  tested on that observation in the same trial. Reject subsets that
  split equivalent checks. Recover dependencies across preview limits.
- Trace each result to the evidence actually used. Support later
  observations without changing the saved prediction. Keep the first
  result when a method changes and distinguish reanalysis from a fresh
  check of the revision. Preserve one-sided event results as gaps in
  displacement. Recheck prepared interventions on citation and reuse
  with the supplied manifest, control and variant.
- Leave qualitative interpretation, confidence and causal conclusions
  with the analyst. Guide the skill to seek direct evidence or a
  controlled intervention on the relevant target when warranted, to
  stop when appropriate and to identify the next useful check.
- Demonstrate a 48 kHz interruption, a failed timing control and a
  longer mute with measurable programme loss and no listening evidence.

## Capabilities

### New Capabilities

- `hypothesis-verification` — Evaluate scoped numerical predictions and
  controls against supplied evidence, retain per-check reasons and
  compare revised methods with earlier results offline.

### Modified Capabilities

- `investigation-record` — Validate prepared interventions when adding
  claims and recheck them on later direct and indirect use.
- `audio-investigation-skill` — Review competing explanations and
  contrary evidence, check a revision on fresh material and report
  the decision and the limits of any causal claim.

## Impact

Extend the [installed toolkit](../../../../toolkit/) and [personal skill](../../../../skill/SKILL.md).
Use the proposed [investigation record](../2026-12-19-add-scientific-investigation/proposal.md)
and [experiment plan](../2026-12-19-add-offline-experiment-design/proposal.md) contracts.
The record delta extends the preparation links introduced by scientific
investigation once the experiment increment provides the manifest reader.
Reuse existing selection, source checks and measurement summaries.
Make local export explicit. Preserve original evidence and prior reports.

No automated causal verdicts, probability scores, detector qualification,
hardware operation, delegation or persistent memory. Existing measurement,
generation and listening behavior stays intact. The installed release
review remains a separate integration step.
