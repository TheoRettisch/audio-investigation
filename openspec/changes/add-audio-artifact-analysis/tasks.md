# Tasks

Use the existing WSL environment and small generated recordings in temporary
workspaces outside the checkout. Follow the [design](design.md) for
proposed initial settings, independent oracles and tolerances. Reuse
existing decoding, rendering and listening-state checks. Extend them only
where a new caller or evidence boundary can fail.

## 1. Investigation results and local outputs

- [x] 1.1 Add the shared [offline result conventions](specs/offline-signal-analysis/spec.md) for open selections. Check a reordered crop after source close for the original digest, raw clock, channel indices, durations, method revision, units and strict JSON reasons. Preserve the existing statistics summary and storage contract.
- [x] 1.2 Provide the staged local output context for streamed detail and images. Reuse existing publication safeguards. Check that a late source failure, a failed final close and an occupied or aliased destination leave no new result or unfinished stage. Preserve completed output if only temporary link cleanup fails.
- [x] 1.3 Document the new result lifetime, optional file ownership, failure codes and decoder costs in the toolkit README. Check the documented context order against a temporary successful publication and a discarded stage.

## 2. Spectra and time-frequency evidence

- [x] 2.1 Implement the [spectral grid](specs/spectral-analysis/spec.md) using checked blocks. Verify the four known absolute windows of the cropped two-tone example, then a crop requiring a shorter final hop. Check an oversized explicit window, insufficient default support and invalid hop, FFT and band settings.
- [x] 2.2 Calculate one-sided line peaks, densities and linear averages with window metadata. Check the half-scale sine, integrated power, DC and Nyquist against analytic values. Verify that padding changes spacing without improving resolution, silence has no finite dB substitute and a near-unresolved pair is qualified.
- [x] 2.3 Estimate prominent lines, persistence and band background with explicit support and exclusions. Check seeded noise with and without a resolved line, the 6.02 dB change under amplitude doubling, an off-bin line and an insufficient background band.
- [x] 2.4 Add fundamental-relative matches and the optional alias hypothesis. Verify the 500 Hz series and unrelated 2130 Hz line, a 31 kHz hypothesis folding to 17 kHz and an unmatched 13 kHz control. Distinguish excluded bands, ambiguity and measured disagreement.
- [x] 2.5 Expose `spectrum` through Python and the thin CLI with optional streamed JSON detail. Extend CLI coverage to check actual source channel, frequency range, nondefault window and slice support against the generated signal before checking Python equality. Verify detail coordinates and summary-only cleanup.
- [x] 2.6 Add toolkit examples for choosing time versus frequency precision, interpreting levels and testing a possible fold. Run them from outside the checkout and compare units, peak and window counts with the fixture.

## 3. Event candidates and digital sequences

- [ ] 3.1 Implement [per-channel event scanning](specs/artifact-candidates/spec.md) with bounded context, explicit effective thresholds and support. Verify the signed pair at 60000 and 61920 in [2, 0], the sustained step and decoys outside the selection. Move a read boundary through an event and check identical evidence without a duplicate.
- [ ] 3.2 Track exact zero runs and contrast-based level drops separately. Check the 480-frame mute against the nonzero 40 dB reduction, a fade ending inside silence and a one-frame crop. Verify exact versus estimated bounds and missing flank disclosure.
- [ ] 3.3 Add burst and ringing checks using the short-time measurements from section 2. Check onset, decay and frequency on the 3 kHz tail, a broadband burst without a tail and a steady tone without decay.
- [ ] 3.4 Implement bounded adjacent sequence checks and explicit counter interpretation. Verify both intervals of an unaligned native repeat, a low-bit mismatch, periodic ambiguity, a three-value skip, a reset and the same signal without a declaration. Extend compressed coverage for decoded-only evidence and counter rejection.
- [ ] 3.5 Group corroborating hits, assign stable source-bound keys, rank all eligible events and retain a limited summary plus requested full detail. Check equal-strength ties, a stronger late hit, exact omission counts and unchanged evidence at different limits. Verify that repeated zero runs cannot crowd out isolated events as duplicated blocks.
- [ ] 3.6 Evaluate initial sensitivities against matched clean and injected signals using the design's one-to-one matching. Include intentional attacks, steady or silent controls, a masked or below-threshold mark and independent unflagged regions. Report misses, false alarms, duplicates, shortlist omissions and timing error separately. Recheck adjusted defaults with a fresh seed. Follow the [calibration protocol](../../../docs/research/artifact-calibration.md) to compare thresholds, repeat lengths, ranking and spectral windows. Reserve whole recordings for later authorized validation.
- [ ] 3.7 Expose `detect_events` and `events` with shared raw and selection handling, thresholds, repeat lengths, counter, limit and detail options. Check the installed CLI on the reordered raw example against known anchors and Python. Verify rejection of an unselected counter on short input, empty stdout on failure and no analysis side effects.
- [ ] 3.8 Document search limits, sensitivity, ranking, sequence assumptions and evidence fields in the toolkit README. Run the examples with a limited summary and full local detail. Confirm the omitted event is recoverable with its source binding.

## 4. On-demand views

- [ ] 4.1 Declare Matplotlib and load the headless renderer on demand. Document the editable reinstall and run it in `~/.venvs/audio-investigation` with `python -m pip check`. Confirm summary-only work creates no plot or project files without a display.
- [ ] 4.2 Implement [waveform views](specs/signal-visualization/spec.md) with aligned panels and signed extrema. Check both polarities in one reduced column, a floating overshoot, a last-frame spike and a sample-level crop against independent source frames and amplitudes.
- [ ] 4.3 Render spectrograms from section 2 with explicit scaling and bounded peak aggregation. Check a localized high-band burst against the contributing slice, a shortened last hop, shared color limits and the difference between digital silence and insufficient support.
- [ ] 4.4 Expose `plot` in Python and the CLI and document full and cropped examples. Generate and inspect actual PNGs in a temporary directory. Verify channel order, absolute time, frequency and amplitude labels, reduction metadata, path and Python agreement. Check that a failed save or destination race publishes no partial image.

## 5. Candidate excerpts and listening transformations

- [ ] 5.1 Add [candidate selection](specs/listening-excerpts/spec.md) to the toolkit. Reconstruct the scan binding and constrain only the requested context. Verify the solo, missing margin and retained event bounds. Reject replaced bytes, a changed raw clock, mismatched scan, unselected channel and out-of-range event before rendering.
- [ ] 5.2 Connect the checked selector to `skill/scripts/listen.py` preparation. Extend the caller checks with a detected, reordered and cropped impulse. Decode the slowed padded copy, check placement near output frame 26400 and map its interval back to [60000, 60001). Verify padding has no source, the initial judgment survives and a rejected binding adds no item or charge.
- [ ] 5.3 Exercise a candidate in a split overlap through the real planner. Check both item intersections and maps, single source coverage per matching view and separate presentation costs using existing run and budget helpers. Verify the private association stays out of concealed handoffs.
- [ ] 5.4 Document the Python handoff and extend diagnostic guidance for a measured high band. Run the localized 17 kHz burst and matched 13 kHz control through the chosen band, −15 kHz shift and half speed. Check encoded 1 kHz amplitude, control rejection, common gain, temporal mapping and edge limits. Verify an unsuitable direct rate cannot silently lose the cue.

## 6. Specialist guidance and installed skill

- [ ] 6.1 Update `skill/SKILL.md` and cross-link the signal, diagnostic and presentation references. Walk through simple impression, metadata, narrow measurement and plot requests from the installed layout. Check that only the needed guidance and operations run.
- [ ] 6.2 Add `skill/references/artifacts.md` with detector selection, context, controls, follow-up and interpretation examples. Exercise “Where is the click?” outside a limited shortlist and “Was that a dropout?” on an intentional mute. Check actual frames and channels, uncertainty and separate consideration of missing delivery.
- [ ] 6.3 Add `skill/references/spectra.md` with resolution, leakage, background, interference, alias and view selection guidance. Exercise a high-band question with and without listening. Verify source measurements, prompted-only observations when delivered, and no invented impression or attempt when presentation is unavailable.
- [x] 6.4 Update the root README and `docs/listening-evaluation.md` with repeatable prompts, controls and remaining release limits. Check the documented commands and inspect coverage from a mixed request. Preserve prior judgments and let only actually measured matching intervals receive numerical credit. Document and verify the [placement study](../../../docs/listening-evaluation.md#compare-event-positions) offline, including matched controls, mapped centers and actual rendered cost.

## 7. Integrated verification

- [ ] 7.1 From an unrelated temporary directory exercise installed Python, CLI and skill on one fresh multichannel file. Follow a known marker from the scan through both views and a contextual copy. Compare the actual selections, original hashes, output files and mapped positions. Record environment and decoder versions.
- [ ] 7.2 Profile a short and longer generated scan, spectrum, requested detail and overview at fixed settings. Confirm bounded working storage and a bounded number of summary records as duration grows, including a dense event stream. Exercise a recoverable allocation failure through the CLI with no partial publication or silent reduction.
- [ ] 7.3 Exercise the installed combined workflow with actual receipt when available and separately with unavailable or lost delivery. Check first versus prompted judgments, blind isolation, coverage gaps and unchanged accounting semantics. Record unavailable live observations as outstanding and distinguish simulated delivery. Where isolated listening is available, compare placements per verified path. Separate cue misses, false alarms and timing error from delivery failures. Keep outstanding replications in [open questions](../../../docs/open-questions.md).
- [ ] 7.4 Run `python -m unittest discover -s toolkit/tests` and the [installed caller checks](../../../docs/listening-evaluation.md#check-the-caller-offline) once in WSL. Record results, skips and remaining limits. Confirm existing inspection, default analysis, rendering and recovery contracts still hold.
