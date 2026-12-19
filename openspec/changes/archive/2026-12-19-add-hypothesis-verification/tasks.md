# Tasks

Use `~/.venvs/audio-investigation` and small independent fixtures outside
the checkout. Build on the investigation and experiment readers from the
preceding increments. Use the [known outcomes](design.md#6-verify-with-known-outcomes)
and the existing measurement, source and export tests. Add focused checks
for verification decisions and caller behavior that those tests cannot cover.

## 1. Resolve what is being tested

- [x] 1.1 Implement the [verification request](design.md#1-bind-the-prediction-before-looking-at-trial-values) using the same experiment-plan criteria and controls for a standalone plan and a direct record prediction. Verify both yield the intended conditions, distinguish a retrospective threshold from a saved one and refuse an override of a planned limit. Document required fields and criterion origin.
- [x] 1.2 Bind linked plans to the exact historical record prefix. Check a prediction from revision 2 against revision 3 evidence after revision 4 supersedes the prediction. Verify a divergent prefix with the same IDs fails and neither document changes.
- [x] 1.3 Resolve [equivalent checks before filtering](design.md#resolve-the-full-set-before-filtering). Reject mute-only selection across two marker check IDs, including an alias resolved at binding. Keep both limits, expected membership and prerequisites on complete selection. Document how omitted independent checks and unavailable trials differ.
- [x] 1.4 Validate [trial input roles](design.md#resolve-input-roles) for planned and direct checks. Reject an A/B2 lead paired with an A/B1 marker even through an indirect control. Verify the genuine +2-frame lead invalidates that trial, a gap stays unresolved and a separate baseline and second trial remain eligible. Check cycles and unknown controls.

## 2. Establish usable evidence

- [x] 2.1 Reuse the [typed selectors](design.md#2-accept-scoped-evidence-through-existing-selectors) for recorded observations and completed results. Check the original channel and bounds of a reordered selection, an exact linear zero, an omitted candidate and a spectrum with insufficient window support. Verify reports and prose never substitute for measurements.
- [x] 2.2 Resolve timing, residual and event association results with both source maps and the requested basis. Verify the signed B minus A event displacement from the exact ratio. Propagate a one-sided lead gap to an unresolved control and inconclusive marker. Refuse an aligned result substituted for the original or a supplied lag presented as an estimate. Document metrics, units and sign conventions.
- [x] 2.3 Bind the native frame domain for corrected event displacement. Check the prescribed +24 B frames against A frames and seconds, propagation of uncertainty and rejection of bare frames. Document when equal nominal rates still require a domain.
- [x] 2.4 Recheck contributing sources and [prepared relationships](design.md#bind-prepared-material) through indirect controls. Save the selected binding in the report. Check a replaced variant, changed raw clock and a different preparation yielding identical muted bytes block reuse. Verify a separate unaffected check still works and a matching manifest alone supplies no observation.
- [x] 2.5 Distinguish invalid bindings from limited measurement support. Verify a mismatched channel fails the request, an actual coverage gap of one frame leaves the check inconclusive and a wider aggregate cannot stand in for a smaller target. Check requested but unavailable alignment, unrequested alignment and preview omission with and without a declared gap.

## 3. Evaluate numerical predictions and controls

- [x] 3.1 Implement [inclusive numerical comparisons](design.md#3-check-controls-and-criteria-with-the-same-numerical-rules) with exact counts and ratios, one-sided limits and uncertainty. Check full containment, partial overlap and disjoint intervals at 480 ± 1 frames. Verify display rounding cannot change a decision and missing uncertainty cannot supply an exact estimate.
- [x] 3.2 Evaluate required controls before dependent predictions. Check the shifted lead invalidates marker evidence while a missing lead leaves validity unresolved and an unrelated zero count survives. Verify attributed qualitative controls require a reason and unresolved ones grant no pass.
- [x] 3.3 Return per-trial results, supporting values, untested scope and reasons. Use a single observation against competing predictions, then a conflicting trial and an unanswered listening question. Confirm the full result preserves all four findings without a causal verdict or score. Document how to interpret each outcome.

## 4. Preserve earlier results and exchange reports

- [x] 4.1 Implement [revision comparisons](design.md#4-review-contrary-evidence-and-revisions) with prior report identity, check correspondence, rationale and material history. Check a renamed crop, an unknown parent and a reserved pair. Verify a fresh contradiction survives review and informs the history of the next revision.
- [x] 4.2 Expose the [Python API and report reader](design.md#5-keep-exchange-explicit-and-offline) with a compact summary, full strict JSON and optional fresh-path export. Verify a historical report opens without its audio or other referenced files, a failed source close prevents export and a late collision preserves the other writer's file.
- [x] 4.3 Support [trial citations](design.md#cite-a-verified-trial-in-a-record) using named reports. Cite only mute across two marker check IDs, reopen without the report and verify deletion retains the role map, failed lead and unresolved prerequisite. Reject missing membership, a substituted role or conflicting evidence atomically. Keep an independent criterion valid.
- [x] 4.4 Add and run Python examples in `toolkit/README.md` for direct, planned and revised checks. Verify the plan and investigation remain unchanged, each result traces to its evidence and an analyst can cite the result in a separate assessment.
- [x] 4.5 Implement [prepared intervention validation](specs/investigation-record/spec.md) in `record.extend` for initial claims, citations and later reuse. Round-trip a prepared control. Verify a conclusion through its assessment succeeds with matching files and manifest without the report. Reject missing inputs and an identical variant from a different preparation. Preserve history and ordinary file facts.
- [x] 4.6 Retry the recorded deletion check directly with a larger event preview and different comparison ID. Verify the failed lead still applies. Reject dropping the lead or using the second preview as its own independent control. Document how original IDs and equivalent evidence are retained.

## 5. Connect the CLI and skill

- [x] 5.1 Wire `audio-investigation verify check` and `verify show` to the public API with result, source, raw, previous report and output arguments. Bind repeated `--manifest NAME FILE` to `manifests` for both checking and investigation extension. Check named report, manifest and source routing, expected marker positions and variant identities before JSON parity. Verify completed contradictions and inconclusive results exit zero while operational and syntax failures leave stdout empty.
- [x] 5.2 Add CLI usage and troubleshooting to `toolkit/README.md` and describe report ownership in `docs/architecture.md`. Run the saved-plan and direct examples from an unrelated directory and inspect an exported report with originals offline.
- [x] 5.3 Add a short route and on-demand guidance for the [analyst's review](specs/audio-investigation-skill/spec.md). Exercise a shared spectral prediction, a synthetic reproduction and a missing observation point. Verify the response states actual depth, limits, contrary evidence, stop reason and useful next check without claiming equipment access.
- [x] 5.4 Document the longer-mute and failed-reference cases in `docs/listening-evaluation.md`. Check the procedure uses an independent baseline, fresh material, explicit bounds and separate expectations for suppression, programme loss and unavailable presentation.

## 6. Check integration

- [x] 6.1 Run the installed workflows in a temporary directory, including linked history across revisions, direct predictions and a fresh trial after a method change. Confirm the −480-frame displacement, invalid timing control, 4 ms programme loss and unresolved listening question. Check that evidence files and listening state remain untouched.
- [x] 6.2 Check the installed import path and package metadata against the checkout and record versions and limitations. Run `python -m unittest discover -s toolkit/tests`, the [offline caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline), `openspec validate --specs --strict` and `openspec validate add-hypothesis-verification --strict`. Resolve failures and identify outstanding integration checks.
