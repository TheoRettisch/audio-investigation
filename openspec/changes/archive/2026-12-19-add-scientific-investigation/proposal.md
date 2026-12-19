# Proposal

## Why

A listener reports a brief interruption. To answer “Were 10 ms muted
or removed?”, the [offline investigator](../../../docs/roadmap.md#release-02--offline-investigator)
needs to keep the original observation, competing predictions about a
later marker and the timing evidence that changed the assessment.

## What Changes

- Give substantial investigations a structured record of the question,
  the decision it informs, requested depth, competing explanations and
  what each predicts under stated conditions. Keep simple file and
  listening requests on their existing paths.
- Connect selected toolkit findings and attributed reports to the
  predictions they bear on. Preserve source coordinates, methods,
  assumptions and limitations. Keep observations, missing evidence and
  interpretations distinguishable. Separate unavailable measurements
  from omitted previews, invalid requests and measured zeros. Cite a
  one-sided event when its displacement cannot be measured.
- Record how supporting and contrary evidence change an assessment.
  Preserve earlier predictions, revisions, unresolved alternatives and
  the depth actually reached. Keep a useful next check visible when the
  evidence cannot settle the question. Keep trial bindings across all
  predictions tested on the same observation, including those awaiting
  assessment. Preserve input roles across targets and controls. Recover
  the same trial dependencies when only the preview changes. Retain
  preparation links as history and reject unvalidated claims.
- Let Python and CLI users build, inspect, extend and explicitly export
  the same local record. Read saved history without opening referenced
  files. Recheck the relevant recordings and interpretations before
  combining old and new evidence.
- Demonstrate a Python-to-CLI round trip, a conflicting observation and
  a source replaced at the same path. Preserve independent findings when
  one association fails.

## Capabilities

### New Capabilities

- `investigation-record` — Offline records linking questions, hypotheses,
  predictions, evidence and revised conclusions, with explicit local
  exchange and source checks through Python and the CLI.

### Modified Capabilities

- `audio-investigation-skill` — Guide a substantial investigation using
  the record, preserve contrary evidence and explain what the available
  material establishes.

## Impact

Extend the [toolkit](../../../toolkit/), the existing [personal skill](../../../skill/SKILL.md)
and their usage and verification guidance. Reuse existing measurements,
source identities and output safeguards. Keep records temporary unless
saved on request, separate from listening checkpoints and private memory.

This step captures reasoning about supplied evidence. Later increments
own experiment plans and stimuli, validation of prepared relationships,
formal hypothesis verification and release-wide integration.
Existing fixed comparisons suffice. Advanced
timing evidence can be cited when available. No change to alignment,
detector calibration, listening accounting, hardware or delegation.
