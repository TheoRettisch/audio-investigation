# Proposal

## Why

“Did the edit move, did the recordings drift apart, or did both happen?”
The four proposed [0.2 increments](../../../../docs/roadmap.md#release-02--offline-investigator)
need to work together in an installed session, from the first observation
through a reproducible prediction check and a conclusion with clear limits.

## What Changes

- Extend the existing personal skill to choose the shortest useful route
  through comparison, investigation, experiment design and verification.
  Keep a quick listen, a file fact, a plan or a requested stimulus simple.
- For a causal question, use supplied evidence first. When a further
  offline check can change the decision, allow temporary controls,
  independent measurements and checks of recorded predictions. Keep
  exports explicit and causal judgment with the analyst.
- Make the same steps composable across installed Python and CLI calls.
  Preserve the prediction as originally recorded, both source timelines,
  the displacement clock, one-sided event gaps, contrary findings,
  preparation history and each prediction's controls through later
  assessments, including when only one result was cited. Check trial
  roles across interfaces and preserve dependencies when equivalent
  checks use different IDs or the caller expands a preview.
- Connect selected phase and coherence bins to investigation records and
  numerical checks. Compare phase across the angle wrap, retain the
  comparison's support limits and distinguish omitted from unavailable
  evidence. Check how much each window contributes and report local
  departures before describing phase stability.
- Extend the [installed release review](../../../../docs/listening-evaluation.md#decide-release-readiness)
  with the five [investigator requests](../../../../docs/roadmap.md#proposed-release-checks-for-02).
  Check real listening, unavailable presentation and recovery separately.
  Preserve the short workflows and listening protections of 0.1.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `audio-investigation-skill` — Route installed requests across the
  four increments, keep temporary evidence and listening separate,
  and provide reproducible guidance for reviewing the complete workflow.
- `offline-signal-analysis` — Carry scoped comparison evidence through
  the installed Python and CLI operations, including trial citations,
  typed phase and coherence selection and evaluation.

## Impact

Build on [advanced comparison](../2026-12-19-add-advanced-recording-comparison/proposal.md),
[scientific investigation](../2026-12-19-add-scientific-investigation/proposal.md),
[offline experiment design](../2026-12-19-add-offline-experiment-design/proposal.md)
and [hypothesis verification](../2026-12-19-add-hypothesis-verification/proposal.md).
Implementation depends on their public contracts. Update the
[skill](../../../../skill/SKILL.md), its specialist guidance, the
[toolkit](../../../../toolkit/) selectors and verifier, installed examples,
focused integration checks and release review.

Keep one skill and the existing Python and CLI operations. No new
all-in-one runner, automatic retrieval, persistent memory, delegation,
device operation or deployment. Corrected timing remains limited to
measurements and plots. The detector study, versioning and publication
remain separate.
