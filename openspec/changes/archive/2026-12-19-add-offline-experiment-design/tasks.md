# Tasks

Use `~/.venvs/audio-investigation` and private temporary workspaces
outside the checkout. Use the [independent acceptance checks](design.md#6-check-against-independent-expectations).
Reuse existing input, output and CLI coverage where it protects the same
behavior. Keep study material and the detector evaluator out of this work.

## 1. Define and exchange the plan

- [x] 1.1 Add the [plan and recipe contracts](design.md#1-separate-a-prospective-plan-from-a-reusable-recipe) with strict versioned JSON, stable identities and ordered checks. Check that a plan can describe missing material, a missing invalidation rule fails and a changed tolerance changes the fingerprint.
- [x] 1.2 Validate references to predictions, conditions, control and variant IDs and the declared observation bounds. Check two mute durations on one control and reject a measurement beyond a shortened variant. Verify that a plan without a recipe remains inspectable.
- [x] 1.3 Define and document the [shared criteria and controls](design.md#share-criteria-and-controls-with-verification). Resolve the marker check after round-trip and verify both criteria, their separate control links, the shared lead, prior knowledge and a qualitative outcome. Check invalid limits, dependencies and missing clock domains. Verify changing a domain changes the plan identity.
- [x] 1.4 Expose `ExperimentPlan` creation, inspection and explicit export. Document a standalone Python example in `toolkit/README.md`. Run it without recordings, confirm embedded paths remain unopened and verify a round trip preserves expectations and refuses an occupied output.
- [x] 1.5 Use the preceding investigation increment's public reader for optional prediction import and rechecking. Verify prior knowledge survives, an equal-length divergent history fails association and inspection without the record reports the historical link. Document that dependency and confirm both files remain unchanged.
- [x] 1.6 Bind [input roles](design.md#declare-the-inputs-for-a-trial) across targets and control chains. Round-trip a shared pair with different marker intervals and a separate baseline before files exist. Reject incompatible assignments and check changing a role reference changes the plan identity.
- [x] 1.7 Resolve [equivalent checks](design.md#select-equivalent-checks-together) before filtering. Split the marker across two IDs and verify a partial selection fails after reload even with different preview limits or reporting units. Preserve both criteria and prerequisites on complete selection and allow an unrelated check to be omitted.

## 2. Prepare a control

- [x] 2.1 Validate [synthetic event](design.md#3-build-the-control-once-on-its-own-grid) IDs, levels, grid, bounds and channel occupancy. Generate impulses and channel markers in bounded blocks. Verify exact signed values at the first and last eligible frames, silence in unused channels and refusal of conflicting events.
- [x] 2.2 Implement phase-continuous tone and sweep evaluation by event index and tone bursts with declared ramps. Check tone level, ascending and descending sweep samples, a ramp crossing a read boundary and rejection at Nyquist against the design limits.
- [x] 2.3 Implement seeded uniform noise and record its stream settings. Check the reference RMS, equal and distinct seeds across channels, identical samples with a different block size and an unchanged background after adding a variant. Document event conventions and limits alongside a runnable recipe.
- [x] 2.4 Bind a recording control to a fresh `open_audio` selection. Compare independently scaled raw words in a reordered crop including the least significant bit. Check a relocated matching input, replaced bytes, a changed raw clock and propagation of decoder timeline limits. Document how to use an `inspect` summary.
- [x] 2.5 Stream the control to a staged float64 WAV with size checks and decoded verification. Verify exact sample preservation including signed zero and existing values above unity. Check an unrepresentable RIFF extent fails before allocating the sample payload.

## 3. Apply independent interventions

- [x] 3.1 Implement mute, additive click, symmetric clipping, attenuation and inversion on named control columns. Verify the [specified sample outcomes](specs/offline-stimuli/spec.md#scenario-only-the-named-channel-changes), unchanged neighbors, partial clipping counts, refusal of ineffective edits and unintended click overload.
- [x] 3.2 Implement deletion and both explicit repeat modes with [piecewise maps](design.md#4-derive-each-variant-directly-from-the-verified-control). Compare every output row against independent slicing of a nonperiodic control. Verify both repeat occurrences, dropped ranges, a channel-specific overwrite and refusal of an incomplete overwrite or partial-frame deletion.
- [x] 3.3 Compose the maps with original crop and channel coordinates and locate changed, duplicated or removed markers. Check a nonzero crop, reordered channels and a repeated block longer than one read. Document the two repeat modes and work through their different effects on a later marker.

## 4. Verify and publish the prepared material

- [x] 4.1 Reopen and verify all staged variants against the verified control. Check a stray changed sample outside an edit and an incorrect repeated block both prevent publication. Verify staged control and input closure errors propagate to the caller.
- [x] 4.2 Build the [manifest and compact summary](design.md#5-verify-the-files-before-reporting-success) from actual exports. Recompute file digests, levels and support independently, check plan and recipe identities and replay a saved recipe to a fresh destination. Document what the manifest establishes.
- [x] 4.3 Expose `generate_stimuli` and publish the group with exclusive destinations and rollback. Check a late manifest collision preserves a competing file and removes only owned members. Run existing rendering publication checks if sharing helpers. Run the documented standalone impulse and planned repeat examples through Python.
- [x] 4.4 Provide the [manifest fingerprint and reader](design.md#identify-a-prepared-intervention) for later reuse. Check identical muted samples from distinct controls retain different bindings, relocation preserves identity and a conflicting map is rejected. Verify inspection follows no embedded paths. Document the identity fields and limitations.

## 5. Expose the installed workflow

- [x] 5.1 Add [CLI plan and show](design.md#2-use-one-python-implementation-from-both-entry-points) including optional investigation checks, full output and explicit save. Verify a Python export opens from an unrelated directory, a stale link fails and planning alone leaves no audio or listening state.
- [x] 5.2 Wire CLI generation to the public API with exclusive plan or recipe selection and explicit source and raw arguments. Check actual sample positions and channel order before comparing with Python. Check a missing recipe, conflicting command syntax and a late failure for the appropriate exit, stderr and empty stdout.
- [x] 5.3 Add and run CLI examples in `toolkit/README.md` and update `docs/architecture.md` for ownership, reproducibility and format limits. Verify someone following the examples can locate the control, variant and manifest and reproduce the expected marker positions.
- [x] 5.4 Add a short route and on-demand reference for the [skill workflow](specs/audio-investigation-skill/spec.md). Exercise planning alone, an ambiguous repeat, direct markers and an unavailable capture. Verify proportional guidance, no diagnostic clues in concealed work and no unsupported hearing or causal claims.
- [x] 5.5 Document the installed experiment check in `docs/listening-evaluation.md`. Confirm the procedure uses independent expected values, a fresh workspace, explicit invalid conditions and no reserved material or device.

## 6. Check integration

- [x] 6.1 From outside the checkout, save a linked plan in Python, prepare it through the CLI and inspect the resulting WAVs with installed file tools. Confirm the four marker outcomes, shared control, preserved earlier history and ability to distinguish planned interventions from actual measurements. Record versions and remaining limitations.
- [x] 6.2 Check a longer control at fixed settings for bounded sample buffers and compact stdout, successful processing of a late edit and cleanup on failure. Confirm original digests, listening state and unrelated outputs are unchanged.
- [x] 6.3 Run `python -m unittest discover -s toolkit/tests`, the [offline caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline), `openspec validate --specs --strict` and `openspec validate add-offline-experiment-design --strict`. Resolve failures and identify any remaining integration gaps.
