# Proposal

## Why

Two adjacent blocks match. Did the second replace existing material or
did it delay everything that followed? The [offline investigator](../../../../docs/roadmap.md#release-02--offline-investigator)
needs a way to plan the check and create both cases with a known control
and a later timing marker.

## What Changes

- Let an analyst plan a low-risk offline check before producing any files.
  Record the decision, distinguishing predictions, what changes, what
  stays fixed, controls, measurements, expected outcomes, invalid trials
  and stopping rules. Allow explicit links to saved investigation predictions.
- Give each numerical prediction its own limits on a named measurement.
  Preserve every prediction's control dependencies on a shared check,
  units, coverage and prior knowledge in a form the verifier can use
  directly. Name shared input roles across targets and controls. Keep
  equivalent checks together when selecting a subset, even under
  different check IDs. Allow qualitative checks as well.
- Offer reproducible tones, sweeps, noise, bursts, impulses and channel
  markers through the installed Python toolkit and thin CLI. A caller
  can request a stimulus on its own or prepare materials for a saved plan.
- Start from a generated signal or a copy of a selected recording passage.
  Prepare separate variants for muting, a click, deletion, repetition,
  clipping, attenuation and polarity inversion. Repeats explicitly insert
  a duplicate or overwrite the next block.
- Preserve the control and original. Record the recipe, versions, seeds,
  levels, channel order, frame maps and known intervention positions.
  Verify the exported samples including material outside each edit.
  Identify the prepared relationship separately from the variant bytes
  so later checks can distinguish edits with identical outputs.
- Guide the personal skill to prefer a sufficient check on existing
  evidence. Keep predictions, injected changes, observed results and
  conclusions distinct.

## Capabilities

### New Capabilities

- `experiment-plan` — Define, exchange and reuse an offline test with
  prospective outcomes, optional investigation references and optional
  stimulus instructions.
- `offline-stimuli` — Generate a reproducible control and independent
  variants, verify the exports and trace every edit to its parent.

### Modified Capabilities

- `audio-investigation-skill` — Select a discriminating check, respect
  requests for planning alone and explain the limits of prepared material.

## Impact

Extend the [installed toolkit](../../../../toolkit/) and [skill](../../../../skill/SKILL.md)
with usage examples and focused verification. Reuse local recording
access and selection, existing dependencies and output safeguards.
Keep the [investigation record](../2026-12-19-add-scientific-investigation/proposal.md)
read-only. Existing measurement and listening commands retain their behavior.

Keep preparation offline. No playback, capture, deployment, delegation,
automatic memory, detector qualification or use of reserved recordings.
Formal hypothesis verification and release integration remain later steps.
