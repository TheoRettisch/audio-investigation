# Design

## Context

The [reservation](../../../docs/research/artifact-calibration.md#holdout-status-on-13-december-2026)
lists nine microphone and three digital sessions. Neither path documents
intentional silence. No independent negative intervals or permission to
open the sources have been established. The [trial plan](../../../docs/research/artifact-trial-plan.md)
owns the numerical limits. The [requirements](specs/artifact-calibration/spec.md)
cover how the evaluator earns a decision under that plan.

## Goals / Non-Goals

Make readiness checkable without audio and make every observation
traceable to one private trial. A rehearsal can establish that the
procedure works. Only the reserved study can qualify a policy. Exclude
tuning, public toolkit changes, audio presentation and human timing.

## Decisions

### 1. Separate reservation, access and scanning

Use one private study directory outside the checkout. Preserve the dated
inventory, including prior development groups. Check it with
[`inventory`](../../../evaluation/inventory.py) and reconcile the proposed
selections against its rows. Record the owner's authorization reference
and scope for each source, including access, local copies, interventions
and review of derived views. A digest or an inventory flag cannot establish
permission. Keep pending sources out of execution and report the gap.

Before any transfer or file read, use owner-supplied metadata to check
the whole roster, grouping aliases, encodes and related takes. Require
both capture paths and all eight conditions across the selections. Show
gaps per path. Seek a documented deliberate pause in a reserved selection
or reserve additional independent unseen material before freezing the
roster. Appending zeros would test an intervention. It cannot establish
the original intent.

Bind independent annotations to a source digest, channel, frame bounds,
label and evidence reference. Use nonoverlapping control regions. Check
that planned negatives could supply the required exposure across sessions.
Raw duration is an upper bound. Verify actual exposure against each
clean scan's support. A detector cannot certify its own negative controls.

Freeze the plan and inventory digests, selected IDs, selection bounds,
versions, reviewer configuration and concealed schedule before access.
Distinguish the revision 1 scanner at `543520b`, the corrected evaluation
methods at `4ab6177` and the eventual validation runner revision. Record
all three in the study so a later editable install cannot silently change
the comparison. Recheck the frozen inputs when advancing the run.

### 2. Keep the development boundary intact

Add a dedicated offline coordinator in `evaluation/`. A general
`--allow-holdout` switch would also expose validation pairs to development
experiments. Keep the checks in [preparation](../../../evaluation/prepare.py),
`development_manifest` and [pair loading](../../../evaluation/measure.py).
Share the lower-level copy, verification, worker and detail checks behind
separate admission checks. Compare derived digests against the split
history, allowing a clean copy to equal its own original.

Record access before touching each source. Verify the digest and lossless
interpretation against the reservation. Fix the source-frame keys, seeds,
labels and independent draws for all selections before the first scan.
Check the prescribed mark mix, polarities, strengths, edge and seam
placements, and nonperiodic witnesses from the key and original.
Verify both decoded copies, including unchanged channels and native
repeat words. A family count alone cannot establish those properties.

### 3. Use four workers and three marked reviews per recording

Alternate A-first and C-first by recording under the same WSL environment
and thread settings. Each worker publishes complete detail and its own
cost. Verify each member against the frozen manifest, effective settings,
support and selection, then reproduce the ordered keys, counts and
omissions. Compare the clean and marked scans as a pair.

| Policy | Input to scoring | Marked review |
| --- | --- | --- |
| A, class order | Pinned clean and marked scans | Once, shared by both comparisons |
| B, family first | Reorder A's complete lists within demotion tiers | Separate packet even when the keys match A |
| C, repeat-both | Fresh clean and marked scans in class order, adding only 32 and 512 frames | Separate packet |

Reuse [ranking and scoring](../../../evaluation/ranking.py) on verified
records. The development comparison also runs percentiles, so call only
the frozen orders. Check B's identical full assignments and C's paired
inputs and allowed settings difference with the [detector checks](../../../evaluation/detectors.py).
Keep raw costs with their original scans.

### 4. Seal responses before revealing the mapping

The [pilot](../../../evaluation/review.py) schedules two policies on two
recordings and accepts a prefix. Reuse its bound views and aggregation.
Generate opaque packet and item IDs for the [three-pass schedule](../../../docs/research/artifact-trial-plan.md#review-and-resource-budgets).
Keep the mapping, trial digests, labels, expected keys and scores with
the coordinator. Give the reviewer only the common task, ordered opaque
items and their two views with channel, bounds and clock information.

Record monotonic start and response times per item, including tool
latency, decisions, requests, stop reason and any recognition. Seal the
response set, including omissions, before joining or following up.
Validate the assignment, order, card identity and complete packet against
the verified policy output. Equal scan IDs cannot distinguish A from B.
Keep partial observations visible but ineligible for a complete comparison.

### 5. Decide from verified evidence

Recompute reports from verified detail. Bind roster, source digest,
manifest, selection, trial, marked scan, policy and ordered keys before
attaching each review. [`check_limits`](../../../evaluation/criteria.py)
assumes those checks have passed. It cannot detect a substituted review
with matching keys or prove independent labels. Pass the entire roster
twice, once per proposal, keeping missing observations explicit.

Report measured values alongside every applicable limit, even when
another requirement fails. Separate missing evidence from measured
failures and disclose gains, losses and ties. Apply the [decision rule](../../../docs/research/artifact-trial-plan.md#decision)
independently. A missing A observation affects both comparisons.

## Risks / Trade-offs

- **Interruption or partial output.** Record completed work and digests
  privately. Resume only the same frozen run from verified observations.
  Leave uncertain observations missing. Never repeat a measurement to
  improve cost or replace a recording after seeing a scan.
- **Recognition.** Plots include a digest prefix and absolute frames.
  Separate passes, withhold policy identities and report possible
  carryover even when the assignment stayed concealed.
- **Incomplete provenance.** The checker cannot discover omitted history.
  Keep the owner's records with the study. Carry opened groups and their
  derivatives into development history for any subsequent trial.

## Migration Plan

Rehearse on development material before requesting access. Preserve old
reports as historical evidence and rescore verified detail with the
corrected evaluator where needed. Keep revision 1 installed throughout.
Record only nonprivate outcomes and limitations in release guidance.
Any tuning after access requires a new plan and fresh unseen sessions.
