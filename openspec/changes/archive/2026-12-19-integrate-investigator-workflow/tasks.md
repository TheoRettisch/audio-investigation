# Tasks

Start with the [four preceding operations](proposal.md#impact) available
in the intended checkout. Reuse their focused checks. Extend coverage
only for a distinct regression such as selecting the wrong pair, losing
a control at a handoff or treating an unanswered item as heard.

## 1. Carry paired spectral evidence into records and checks

- [x] 1.1 Extend the shared [comparison selectors](design.md#3-carry-selected-comparison-bins-into-both-workflows) for phase and coherence. Check the actual bin frequency, ordered channels, unscaled basis, both source maps, local departure and support on a delayed pair. Verify that a swapped pair, changed input or wrong grid cannot borrow the result.
- [x] 1.2 Accept explicitly named comparison detail in record extension and verification. Stream and validate the envelope against the summary. Exercise an omitted bin, a supported match outside the preview, an explicit gap, a requested unavailable view versus an unrequested one and conflicting or duplicate detail. Verify bounded retention and no publication after a late failure.
- [x] 1.3 Bind Python `result_details` and CLI `--result-detail NAME PATH` on both paths. Document a working example in [the toolkit guide](../../../../toolkit/README.md). Run it with two named inputs to catch incorrect argument binding and check that summary locators alone cause no reads.

## 2. Evaluate the spectral predictions

- [x] 2.1 Extend the common validator and evaluator for [circular phase](design.md#4-compare-the-supported-arc-before-rounding) and unitless coherence. Check the three +179° cases, full-circle tolerance, invalid limits and missing required timing uncertainty against independent expected outcomes.
- [x] 2.2 Propagate support, control validity, uncertainty and reasons into records and reports. Verify that low supported coherence can fail a control while withheld phase remains a gap. Check a dominant excluded window through summary and detail. Diagnostic coherence cannot pass a control. Preserve the one-window refusal and a separate valid result.
- [x] 2.3 Document and run a direct check and a plan using the same selected observation. Compare saved and reopened evidence, limits, criterion origins, control bindings and outcomes through opposite interfaces. Verify prior documents remain readable and unsupported metrics cannot silently change meaning.

## 3. Connect the installed workflow and examples

- [x] 3.1 Update [the dispatcher](../../../../skill/SKILL.md) and invocation guidance for saved evidence, plan-only, generation, direct checks and causal work. Verify explicit discovery and relative links through the personal installation. Walk a standalone plan, a marker request and a short file question without unrelated operations or listening state.
- [x] 3.2 Link the specialist guides at each [decision point](design.md#1-route-by-the-requested-decision). Exercise a root-cause question with temporary controls and one with no useful reference. Inspect the actual steps, contrary evidence, scope of any correction, achieved depth and reason for stopping.
- [x] 3.3 Document [temporary files, explicit export and reuse](design.md#5-separate-working-files-exports-and-listening-state) in the skill and [user guide](../../../../README.md). Save only a record, inspect it without audio and check that missing dependencies block reuse. Verify cleanup preserves requested outputs, originals and unfinished work.
- [x] 3.4 Preserve first impressions, concealment, recovery and accounting across the new routes. Use the existing [caller checks](../../../../skill/tests/test_presentation.py) and a sighted follow-up to verify actual view binding, refusal of corrected listening, unanswered scope and absence of keys or prior answers in handoffs.
- [x] 3.5 Add the [cross-interface walkthrough](design.md#2-compose-existing-documents-and-operations) to the toolkit guide and update the [architecture](../../../../docs/architecture.md#offline-analysis). Check the prediction prefix, trial roles, `compare` associations, independent `analyze` sample checks and one-sided lead gap.
- [x] 3.6 Extend the [installed evaluation procedure](../../../../docs/listening-evaluation.md#requests-to-send) with the five [known-outcome requests](design.md#6-qualify-the-integrated-paths-with-known-outcomes). Check private fixtures against independent sample and map calculations and ensure prompts omit answer keys. Preserve the baseline requests and follow-ups.
- [x] 3.7 Exercise named manifests across verification, citation and a successful conclusion after reopening without the report. Substitute another preparation with identical muted bytes and check rejection, unchanged history, independent file analysis and offline inspection.
- [x] 3.8 Run the [failed lead across interfaces](design.md#exercise-the-failed-lead-across-interfaces). Reject a partial selection and an A/B2 lead on A/B1. Check both with the proper pair, assess only mute and reopen without the report. Verify the saved roles and failed lead still block marker-only support and a direct retry dropping the lead when the preview grows from 10 to 20.

## 4. Review the installed candidate

- [x] 4.1 Check the [WSL installation](../../../../toolkit/README.md#install-in-wsl) against the intended checkout. Resolve stale editable metadata only for a matching target. Verify versions, `python -m pip check`, import, console, personal link and explicit skill selection in a fresh session outside the checkout.
- [x] 4.2 Run `python -B -m unittest discover -s toolkit/tests`, the [installed caller suite](../../../../docs/listening-evaluation.md#check-the-caller-offline), `openspec validate --specs --strict` and `openspec validate integrate-investigator-workflow --strict`. Resolve failures and skips affecting required behavior.
- [x] 4.3 Run the installed drift and phase requests. Check original and corrected results, both maps, native frame criteria, jump and periodic conflict refusals, selected bin signs, weak coherence and single-window limits. Trace the brief reversal through the record, report and skill answer. Inspect exports and confirm file work leaves listening state unchanged.
- [x] 4.4 Run the mute, reproducibility and mitigation requests on fresh material through the skill and independent Python and CLI calls. Check the marker positions, invalid and missing controls, repeat modes, same-path replacement, retained contradictions and 4 ms programme loss. Repeat mitigation with presentation unavailable.
- [x] 4.5 Exercise the eight baseline requests and follow-ups. For live requests 1, 3, 4 and 6 verify receipt, matched saved answers, actual maps and a user-initiated isolated continuation offering only pending items. Check concealed handoffs separately and mark missing live evidence outstanding.
- [x] 4.6 Check disabled request 7 with no automatic preparation or call. Exercise simulated failures before and after dispatch, size failure and unknown usage. Verify shared charges across runs and compaction, pending-only recovery, preserved judgments and independent sighted work without crediting simulations as delivery.
- [x] 4.7 Review all answers and outputs against the [four gates](../../../../docs/listening-evaluation.md#decide-release-readiness). Recheck input hashes, destinations and cleanup. Record a nonprivate summary with per-request and per-gate outcomes, revision, versions, context, evidence type, limits and outstanding checks. Require all four gates to pass for readiness.
