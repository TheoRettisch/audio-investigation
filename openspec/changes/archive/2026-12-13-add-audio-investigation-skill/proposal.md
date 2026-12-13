# Proposal

## Why

[Release 0.1](../../../../docs/roadmap.md#release-01--complete-offline-analyst)
already has the individual tools and a personal skill. The remaining risk
is that a plausible answer to a follow-up uses the wrong passage, loses
the first judgment or implies more listening than actually took place.

## What Changes

- Complete the existing explicit `$audio-investigation` entry point.
  Resolve overlapping requests, load guidance as needed and stop when
  the question is answered. Keep a direct impression short.
- Connect listening, measurements, event searches, spectra, requested
  views and comparison across follow-ups. Preserve original evidence,
  identify changes of scope and explain conflicting findings.
- Retain the link from a prompted excerpt to the detected event through
  interruption. Distinguish work eligible for retry from coverage still
  missing, including after a partially saved preparation.
- Give users a verified WSL installation path, examples from an unrelated
  directory and practical instructions for unavailable audio, exports
  and continuation. Keep Python and CLI use independent of Codex.
- Evaluate the installed workflow against short requests and independent
  source evidence. Require separate demonstrations of actual listening
  and unavailable presentation. Record release blockers and limits using
  the [gap analysis and completion criteria](design.md).

## Capabilities

### New Capabilities

- `audio-investigation-skill` — Select and combine offline methods across
  a user's questions, preserve the scope of each answer and make the
  installed workflows reproducible.

### Modified Capabilities

- `listening-recovery` — Recover the source association of prompted event
  items and distinguish an empty retry list from a completed request.

## Impact

Extend [the skill](../../../../skill/), its private preparation and recovery
path, focused caller checks, and user and evaluation guidance. Reuse
the [toolkit](../../../../toolkit/) and its existing public operations,
file formats, measurement methods, ledger and presentation protocol.
No new runtime dependency, project setup or service is proposed.

Keep detector revision 1. Check the known shortlist omission and report
[the two calibration decisions](../../../../docs/research/artifact-calibration.md#release-decisions-on-13-december-2026)
separately. The [reserved validation study](../../validate-audio-artifact-detection/proposal.md)
owns its evidence and remains independent. This change grants no access
to recordings, delegation or deployment. Advanced causal work, drift
and transfer correction, durable memory, listener delegation, acoustic
tuning, hardware, standalone applications and publication stay out of scope.
