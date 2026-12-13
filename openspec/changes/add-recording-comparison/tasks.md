# Tasks

Use the [design and independent checks](design.md#8-verify-the-measurements-and-their-use)
in `~/.venvs/audio-investigation` under WSL. Generate small recordings
and independent keys in temporary workspaces outside the checkout.
Reuse existing coverage for one-source behavior. Keep the detector study
and its reserved material separate.

## 1. Bind two inputs and preserve the original comparison

- [x] 1.1 Expose Python `compare` with [two selections and ordered source pairs](specs/recording-comparison/spec.md). Verify whole-file solos, reordered unequal layouts, unmapped channels and rejection of missing, repeated or unselected endpoints. Check independent digests, roles, raw settings and decoded timeline caveats using existing input fixtures.
- [x] 1.2 Share bounded original statistics and paired moment reductions. Verify the extra tail changes only full-selection measurements, DC survives subtraction and a silent or constant side gives the appropriate undefined results. Run the existing statistics checks after factoring shared code.
- [x] 1.3 Return a source-bound, strict JSON result with per-view operations and support. Check that the summary survives both closes, cannot be changed through an earlier snapshot and leaves the input hashes and directory unchanged. Confirm unlike rates keep native results with no pointwise pairing.
- [x] 1.4 Document the Python example, A-minus-B convention, channel mapping and coverage in `toolkit/README.md`. Run the example from an unrelated temporary directory and verify both source indices and the signed values against the fixture key.

## 2. Establish the timing grid and overlap

- [x] 2.1 Implement [exact two-source maps](specs/recording-alignment/spec.md) and conditional supplied delays. Check the nonzero crop origins, signed delays in both directions, leading and trailing losses and the transition from one remaining pair to no overlap. Verify no synthetic samples enter the count.
- [x] 2.2 Measure paired residuals across reads. Check the +0.25 FS injection at B frame 108120 against its clean control, including A frame 60000, residual sign, exact count, RMS and peak tie handling. Confirm the original comparison is unchanged.
- [x] 2.3 Add opt-in bounded conversion and record both filters, rate ratios, delays and dropped edges. Verify passband and fold controls, unsupported conversion and insufficient interior. Move a read seam across a marker and check the fractional B position and covering interval independently.
- [x] 2.4 Document the timing origin, positive B delay and nominal versus filter support. Reproduce the 44.1/48 kHz mapping example using the public result and check that unequal clocks are never silently converted.

## 3. Estimate a delay and isolate optional gain matching

- [x] 3.1 Implement [bounded signed correlation](design.md#4-require-evidence-for-one-delay) over actual reference overlap. Check the delayed inverted broadband pair at +37, its reversal and an interior zero delay. Verify estimation alone changes no samples and explicit alignment gives the predicted correlation, level difference and unflipped residual.
- [x] 3.2 Implement support, competing peak, boundary and consistency decisions with reasons and uncertainty. Exercise periodic and repeated alternatives, featureless and unrelated references, a peak on the limit and conflicting thirds. Check the specific status, alternate evidence and absence of an applied shift or dependent result.
- [x] 3.3 Bind explicit reference intervals and channels to the original target origins. Check the lead-in's +40 becomes +120 on every mapped channel while a later +24-frame discrepancy survives. Flag an unrelated target despite the strong reference. Confirm a failed reference never switches to the target, and target reuse is disclosed.
- [x] 3.4 Verify the independently sampled 10 ms mixed-rate case recovers +441 comparison frames and maps the difference to both originals. Compare the native, converted zero-shift and aligned results to check their separate support and transformation history.
- [x] 3.5 Add the optional positive gain fit on one named pair and interval. Verify the twofold correction leaves the later 6.0206 dB deficit, preserves other channels' balance and keeps the raw and unscaled evidence. Check refusal on a silent reference.
- [x] 3.6 Document how to choose independent timing and gain references and read the measured, supplied and withheld results. Run one supported and one ambiguous example and check their stated limits against the actual summaries.

## 4. Compare spectra and events on the originals

- [ ] 4.1 Add [spectral comparisons](design.md#5-compare-the-original-spectral-and-event-evidence) with physical apertures, common bandwidth, line evidence and qualified band-power differences. Verify the two-rate 1 kHz example and retain single-side findings when a compatible delta lacks support. Document the settings and limitations with that example.
- [ ] 4.2 Expose the complete scored detector stream internally without changing the existing scan. Implement bounded candidate association with original IDs, support and elapsed-time tolerance. Run existing event checks and verify that changing the display limit cannot hide a valid counterpart from the comparison counts.
- [ ] 4.3 Exercise ambiguous attacks, a controlled one-sided event, an unsupported region and an event beyond overlap. Check both anchors and the signed time remaining after the reference shift. Document how to trace an omitted candidate and why unmatched detections leave the cause open.
- [ ] 4.4 Check a long generated scan once with fixed settings and a late residual peak. Record resource use separately from decoder storage. Verify complete counts, bounded summaries, index cleanup and explicit failure without truncation on a simulated storage error.

## 5. Produce requested views and matched excerpts

- [ ] 5.1 Add checked comparison reuse for exports. Verify a replaced B, altered raw interpretation or incorrect pair prevents output before rendering. Keep the earlier result usable and check that neither source can serve as a destination.
- [ ] 5.2 Implement [paired waveforms and spectrograms](specs/signal-visualization/spec.md). Verify original and shifted marker times, absolute frame and cell mappings, common scales and unmatched tails. Inspect a headless output of each kind and confirm unsupported or unrequested views leave no image.
- [ ] 5.3 Implement [matched excerpts](specs/listening-excerpts/spec.md) from both original selections. Check inward rounding at unequal rates, the disclosed context loss, a passage with no shared boundaries and the two exact 24 kHz marker positions after independent alignment.
- [ ] 5.4 Share group gain, encoding and staged publication for the two outputs. Decode both WAVs to verify sign, headroom and the original level ratio after a numerical gain fit. Check an excluded cue, a late second-path collision and source validation failure leave no partial pair. Run existing rendering checks.
- [ ] 5.5 Add Python plot and listening examples to the toolkit guide. Run both against the generated crops and verify only the named files appear, the reported paths and maps agree with them and preparation creates no listening obligation.

## 6. Connect the CLI and personal skill

- [ ] 6.1 Wire [the comparison command](specs/offline-signal-analysis/spec.md) to the public API. Extend CLI checks with the asymmetric raw crop and decoys. Verify the expected mapped values before JSON parity, and distinguish invalid options, a B input error and syntax errors by exit, stdout and stderr.
- [ ] 6.2 Forward the timing, conversion, gain, spectrum, event and export controls. Exercise the documented lead-in command, a requested aligned image on ambiguous input and a matched export. Check actual settings, support, files and no substitute output. Verify the original commands still accept their existing flags.
- [ ] 6.3 Add a concise skill route and specialist comparison reference. Update the root README and `docs/listening-evaluation.md` with numerical, moved-cut and unrelated-take prompts. Check the chosen sources, methods, assumptions and distinctions between observation and explanation without starting presentation.
- [ ] 6.4 Add the sighted matched preparation action with verified source maps, shared gain and opaque item IDs. Extend caller checks for a transformed pair and incomplete delivery. Verify earlier answers, per-member coverage and outstanding work survive, no clues enter concealed work and measurements grant no listening credit. Document the handoff and unavailable-path behavior.

## 7. Check the installed workflow

- [ ] 7.1 From outside the checkout use one fresh keyed pair through installed Python, CLI and skill. Trace a difference through the original and aligned summaries, both requested plots and the decoded excerpts. Check unchanged originals, environment and decoder versions, actual output paths and cleanup.
- [ ] 7.2 Exercise the combined skill with missing presentation and separately with verified delivery when available. Record heard, measured, inferred and unresolved scope. Mark simulated or unavailable live observations explicitly and confirm the numerical path still completes.
- [ ] 7.3 Run the toolkit and skill test suites once for final integration and `openspec validate add-recording-comparison --strict`. Record outcomes and outstanding limitations, including provisional alignment criteria and the separate detector shortlist decision. Confirm generated evidence and run state remain outside the repository.
