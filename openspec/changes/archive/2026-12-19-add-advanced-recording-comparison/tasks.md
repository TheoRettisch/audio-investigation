# Tasks

Use the [design and acceptance limits](design.md#8-verify-with-independent-controls)
and the existing WSL environment at `~/.venvs/audio-investigation`.
Keep generated evidence and run state outside the checkout. Use focused
checks during development. Extend existing coverage where it catches a
new failure, keeping the longer 12-second case for integration.

## 1. Establish the timing map and sample support

- [x] 1.1 Add the [forward and inverse timing maps](specs/recording-alignment/spec.md) alongside the integer grid in `toolkit/src/audio_investigation/`. Verify the exact late interval, negative lead-in coordinates, reversed rate and unequal crop origins independently of the mapping code. Run the existing fixed-lag and mixed-rate mapping checks.
- [x] 1.2 Implement bounded fractional reads and rate-aware filtering on the base grids. Check the passband and folding limits from the design, continuity across a block boundary, composed native footprints and refusal when no complete row survives. Document units, edges and compensation on the reader.
- [x] 1.3 Compute paired support, exclusions and unmatched ends for all mapped channels together. Check a drift reference ending inside the target and a disjoint lead-in. Verify that only supported constant timing can transfer beyond the reference.

## 2. Establish independent timing evidence

- [x] 2.1 Add opt-in local searches using the target origins and actual reference samples. Verify an inverted half-frame copy, a negative fractional lead-in, an ambiguous repeated passage and a constant native reference. Check signed scores, limits, alternatives, omitted counts and measured intervals.
- [x] 2.2 Fit the constant and steady drift models with the [local support rules](design.md#3-estimate-locally-and-test-one-model). Verify the sign, resolution, rate bound, residuals and sensitivity on known material. Check the specific refusal for a short reference, a strong search boundary and a quieter conflicting region.
- [x] 2.3 Stream local observations and check all strong ambiguous windows against the fit before limiting display. Verify the shifted 3 kHz passage vetoes correction outside the preview, a compatible omitted peak prevents a false veto and neither adds support. Check interruption cleanup and unchanged search scope.

## 3. Apply and consume a supported correction

- [x] 3.1 Extend Python `compare` with the [timing options](specs/offline-signal-analysis/spec.md), method identity and separate estimated and applied models. Check that estimate-only, unsupported and invalid requests remain distinguishable, old requests retain whole-frame semantics and a changed rate bound changes the advanced comparison ID.
- [x] 3.2 Implement the [corrected paired measurements](specs/recording-comparison/spec.md) using the common reader. Confirm a moved marker survives beside an unchanged channel, an unrelated target stays weak and both native and converted zero-shift views remain intact. Document the Python timing example and verify its two source positions.
- [x] 3.3 Carry the map through gain matching and native spectral comparisons. Check a loud neighbor just outside the gain reference, insufficient filter support, preservation of the unscaled result and explicit limitations on native spectral deltas across unequal elapsed durations.
- [x] 3.4 Map original detections and both directions of the eligible-anchor search into A time. Verify the exact A and B frame displacements for the +24 B-frame case at 0.5 and 0.4999 ms independently of fit error. Check a truncated event retains its side, scan and key without a displacement. Reuse the existing scan, ambiguity and display-limit checks.
- [x] 3.5 Document [measurement equivalence](design.md#recognize-a-measurement-across-previews). Extend the existing event limit check to verify distinct revision 6 IDs while preserving common examples and counts. Check extended IDs ignore preview size and a different search tolerance remains distinguishable.

## 4. Measure phase and coherence

- [x] 4.1 Add opt-in cross and auto spectral accumulation on each available unscaled timing basis. Verify ordered same-recording channels, signed quarter-turn phase and reversed order, inverted broadband coherence and the effect of applying a supported correction. Check actual bin, window and paired source support.
- [x] 4.2 Implement excitation, distinct-window and coherence screens with per-bin reasons. Check the independent noise control, silent channel, repeated window, minimum count and unsupported band. Confirm supported low coherence remains measurable with phase withheld. Document the sign convention and timing sensitivity in the Python example.
- [x] 4.3 Apply the [contribution checks](design.md#check-how-much-the-excited-windows-contribute) before releasing either measurement. Check the ninth window with and without the masking tone, a majority formed by repeats, and equality at 90% and 50%. Verify diagnostic coherence cannot supply phase or local departure. Document the limits and check bounded replay.
- [x] 4.4 Measure maximum circular departure on jointly excited windows for supported bins. Verify the brief reversal and unchanged control, both source bounds and withheld departures for unsupported phase. Explain the time resolution and stability limits in the comparison guide.
- [x] 4.5 Stream both diagnostic families through `local_output`. Verify detail and summary identities agree, omitted windows and bins are recoverable, a finished comparison remains usable for plotting, and a failed source close leaves no detail file.

## 5. Plot the correction and protect listening

- [x] 5.1 Extend comparison export verification and the [waveform and spectrogram panels](specs/signal-visualization/spec.md). Trace the edited marker, gain-matched parent and late spectral cell to both originals. Check a replaced input, an estimate-only plot request and a failed correction publish no substitute image.
- [x] 5.2 Keep the new basis out of matched passage preparation. Check that corrected requests through the renderer and sighted caller create no WAVs, pending items or charges. Reuse the original and integer-aligned copy tests for relative gain, signs, mappings and recovery.
- [x] 5.3 Add and run documented plot examples for a supported and a refused fit. Inspect the resulting image for comparable axes, model and channel labels, excluded margins and preserved displacement. State which bases remain available for listening.

## 6. Expose the installed workflow

- [x] 6.1 Wire the CLI timing, phase, band, window, detail and corrected plot options to Python. Extend the asymmetric CLI comparison checks with independent expected crops, channels, reference, trend and timing basis before checking JSON parity. Verify conflicting options and export combinations leave stdout empty and destinations untouched.
- [x] 6.2 Update `toolkit/README.md`, `docs/architecture.md` and `skill/references/comparison.md` for the opt-in workflow, provisional criteria, refusal reasons and listening boundary. Run the documented CLI examples from outside the checkout, including a same-file channel pair and missing common grid.
- [x] 6.3 Add a compact repeatable check to `docs/listening-evaluation.md` for the drift-plus-edit and reference-jump requests. Verify the instructions identify the unchanged control, expected source positions, unexamined regions and the conclusions still open without presentation.

## 7. Check integration

- [x] 7.1 Run the independent 12-second case and negative controls through the installed Python, CLI and skill paths in a temporary workspace. Record versions, measured errors against limits, skips and remaining uncertainty. Verify the skill distinguishes timing evidence from cause and continues measurements without listening credit when presentation is unavailable.
- [x] 7.2 Compare resource use on longer generated inputs at fixed settings. Verify bounded memory and summary size, complete processing including a late disagreement, cleanup and unchanged source hashes. Retain only nonprivate verification findings in the project.
- [x] 7.3 Run `python -m unittest discover -s toolkit/tests`, the [installed caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline), `openspec validate --specs --strict` and `openspec validate add-advanced-recording-comparison --strict`. Resolve failures and identify any outstanding required coverage.
