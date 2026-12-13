# Spec Delta

## ADDED Requirements

### Requirement: Recover the event behind a prompted passage

For a new sighted follow-up to a detected event, private review SHALL
recover the originating scan and candidate identity, source channel,
absolute event bounds, available and missing context and actual event
intersection for each committed excerpt after interruption. Preserve the
verified source and transform mapping. Keep these links out of the
conversation ledger and listener handoff.

#### Scenario: An event crosses a split

- **GIVEN** an event at [3800, 4280) and overlapping source excerpts [1000, 4000), [3400, 6400) and [5800, 7400)
- **WHEN** preparation succeeds but the original preparation response is lost before continuation
- **THEN** private review can connect all three items to the same scan and event, identifying [3800, 4000), [3800, 4280) and no intersection respectively
- **AND** the last item supplies context only, overlapping source coverage counts once and each possible presentation retains its own cost

#### Scenario: Older evidence lacks an event link

- **WHEN** a prior run contains a valid mapped solo and judgment but no saved association to a detector result
- **THEN** the original judgment and verified source mapping remain usable under their existing conditions
- **AND** the event association remains unverified unless independently recovered, even if a current shortlist has a nearby candidate

### Requirement: Report the requested extent across a partial preparation

A sighted continuation SHALL distinguish the intended listening extent
from the portions successfully registered for presentation. If adding a
split follow-up stops partway, preserve committed work and identify the
missing scope or state why it cannot be verified. Never report the whole
request complete solely from coverage of the saved prefix.

#### Scenario: An append fails after saving one window

- **GIVEN** an existing judged mix and a requested solo over [1000, 7400) with a first window [1000, 4000)
- **WHEN** the first window is committed, saving the next fails and work later resumes by handle
- **THEN** the mix judgment survives, only verified registered work is eligible and [4000, 7400) still needs preparation even if the first window is judged
- **AND** the unsaved tail contributes no receipt, judgment or charge and recovery never replays the mix to rebuild the request

### Requirement: Distinguish remaining coverage from retry eligibility

The skill SHALL reconcile interrupted attempts before offering more
listening. It SHALL distinguish eligible work, unanswered items and gaps
in delivered or judged source coverage when reporting progress. A handoff
SHALL disclose only neutral instructions and opaque references. Keep
evidence and detailed reconciliation in private review. An empty offer
alone SHALL NOT establish completion.

#### Scenario: A retry is exhausted despite full measurement

- **WHEN** the only item without a judgment has a receipt but no matching response after exhausting its attempt limit, and the original was fully measured
- **THEN** no further attempt is offered and the answer identifies delivered but unanswered work separately from numerical coverage
- **AND** repeating recovery preserves prior judgments and charges exactly once

#### Scenario: Continue in a different conversation

- **WHEN** a run with one answered passage and one pending passage continues with a verified destination balance
- **THEN** only the eligible pending passage is offered under a fresh attempt and budget check against that balance
- **AND** the original conversation keeps its charges and no prior judgment or diagnostic clue enters the handoff

#### Scenario: The destination balance is unknown

- **WHEN** resumption cannot establish prior usage or verified isolation
- **THEN** the skill pauses presentation and explains the hold without creating capacity, losing the run or blocking independent permitted measurements
