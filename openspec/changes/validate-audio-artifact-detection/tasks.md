# Tasks

Follow the [design](design.md) and [validation requirements](specs/artifact-calibration/spec.md).
Use the [frozen trial plan](../../../docs/research/artifact-trial-plan.md)
for all limits. Work through sections 1–3 with development fixtures and
simulated records only. Use `~/.venvs/audio-investigation` in WSL and
keep all study files outside the checkout.

## 1. Check readiness without opening recordings

- [ ] 1.1 Add a metadata-only readiness report for the full split history, permission scope, lossless sources and selected roster. Reuse inventory checks and verify that metadata-only permission or a duplicate selection stops execution before any source read.
- [ ] 1.2 Document and check references for deliberate silence and independent negative labels on selected channels and frames. Show coverage gaps by capture path and possible negative time by session. Verify that a pause outside the selection and an unmarked draw cannot fill the gaps.
- [ ] 1.3 Record the plan, inventory, roster, scanner, evaluator and runner revisions in a private study record. Check the corrected methods against `4ab6177` and limits against `c2d3b8f`. Demonstrate refusal on a changed plan or roster.

## 2. Isolate preparation and measurement

- [ ] 2.1 Add a separate validation entry point and document how to resume the same study. Preserve development refusal in preparation, measurement and replay. Check that a holdout manifest cannot enter a development comparison and that resuming never repeats a completed worker.
- [ ] 2.2 Verify the source, control labels, selections, seeds, unmarked draws, mark mix and decoded copies before scanning. Reuse native sample checks. Exercise rejection of a key that has the correct counts but lacks the required repeat witnesses or polarity mix.
- [ ] 2.3 Schedule alternating A and C scan order, capture independent worker costs and derive B from A. Verify four workers per recording, exact replay of detail and rejection of mismatched selections or settings across pairs.

## 3. Rehearse review and decisions

- [ ] 3.1 Implement and document the frozen three-pass schedule, common views and opaque packet handoff. Inspect the reviewer-visible files for clues and verify the schedule across a cycle boundary.
- [ ] 3.2 Record monotonic intervals and seal responses before joining. Verify rejection of a swapped A/B packet even with identical keys. Confirm an incomplete review retains only observed effort and cannot qualify.
- [ ] 3.3 Join verified reports to the complete roster and call the existing checker separately for B and C. Check that missing C evidence leaves a complete B comparison intact and missing A evidence affects both. Verify the report shows each measured value, limit and reason.
- [ ] 3.4 Rehearse the documented procedure end to end on development material outside CI. Confirm the model interface can time individual decisions, record versions and verify replay from saved evidence without rescanning or claiming validation.

## 4. Authorize and run the reserved study once

- [ ] 4.1 Obtain and record scoped authorization and independent annotations privately. Reconcile the 12 reservations with documented intentional silence and sufficient planned negatives. If evidence is missing, report the shortfalls, leave the holdout closed and keep execution outstanding.
- [ ] 4.2 Verify the metadata report, freeze the complete roster, versions, plan digest, reviewer configuration and concealed assignment before access. Check each authorized lossless original and seal all verified pairs and keys before the first scan.
- [ ] 4.3 Execute the frozen scans once and collect every marked review in pass order. Check raw times, recognition notes, omissions and sealed packet bindings before revealing scores. Preserve the full roster through interruptions.
- [ ] 4.4 Report paired counts, gains, losses, ties, family limits and costs by recording and session. Record separate B and C decisions in the research and release guidance without private data. Confirm any unresolved shortlist remains explicit and all opened groups are excluded from future unseen trials.
