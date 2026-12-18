# listening-recovery Specification

## Purpose

Carry unfinished listening work across interruptions and conversations
without losing valid judgments or mistaking missing delivery for an answer.

## Requirements

### Requirement: Checkpoint each investigation incrementally

The investigation SHALL keep its own manifest, stable opaque item IDs,
render identities and mappings, attempts with conversation ledger IDs,
receipts, append-only judgments and pending work. It SHALL preserve any
seed and concealed key separately from listener-visible data. Changes SHALL
be saved as work proceeds outside the repository and installation, in
temporary standalone storage by default or an authorized project workspace.

#### Scenario: An interruption occurs during a batch

- **WHEN** a judgment has been saved and the process stops before the next response or batch summary
- **THEN** the committed judgment and its evidence survive, and pending work can be reconstructed without presenting that trial again
- **AND** the conversation ledger alone cannot reveal the judgment

#### Scenario: Checkpoint storage fails

- **WHEN** the current attempt or a returned judgment cannot be saved
- **THEN** the skill stops further dispatch, reports what is unconfirmed and preserves prior committed work and the accounting obligation for any possible call

### Requirement: Require an unambiguous match for each judgment

A completed judgment SHALL require a unique match between the requested
item, its attempt, actual receipt and response. The run SHALL retain
delivery evidence separately from responses, reject ambiguous or
conflicting associations, and leave unanswered items pending. It SHALL
never infer identity from response order, receipt counts or prior attempts.

#### Scenario: Only the outer items arrive

- **WHEN** items 1, 2 and 3 were requested and only 3 and 1 return identified receipts and matching responses in that order
- **THEN** judgments for 1 and 3 survive under their own attempt IDs and only 2 remains pending

#### Scenario: Receipt count alone is insufficient

- **WHEN** two unlabeled receipts arrive for three requests without unique call associations
- **THEN** none is assigned by position and the ambiguity remains visible

#### Scenario: Receipt and answer belong to different attempts

- **WHEN** a confirmed receipt has no matching response but an answer exists for a different attempt of the same item
- **THEN** the delivered attempt stays charged and no judgment is created by joining the two attempts

### Requirement: Bound retries to unfinished work

The skill SHALL reconcile receipts and judgments before retrying,
retry only pending items individually with fresh attempt IDs and budget
checks, and stop at a declared finite retry limit or when the path,
storage or allowance prevents progress. A late or duplicate result SHALL
NOT overwrite an earlier judgment or silently count as another trial.

#### Scenario: Recovery runs twice

- **WHEN** recovery is repeated after one item succeeded on retry and another exhausted its retry allowance
- **THEN** the success counts once, both items' attempt histories survive and no further automatic calls run for either item

#### Scenario: Feedback arrives late

- **WHEN** an earlier attempt returns a different complete answer after the retry has already been accepted
- **THEN** both records remain attributable and the conflict is flagged for review without replacing the accepted answer

### Requirement: Resume against verified inputs and the destination ledger

Continuation SHALL verify the run, source interpretation and render
identities before reusing items. It SHALL preserve completed work and
original charges, use the destination conversation's existing balance and
allow a fresh allowance only with verified new context isolation. A
listener handoff SHALL exclude prior judgments, keys and diagnostic history.

#### Scenario: An isolated continuation

- **WHEN** an investigation with completed and pending items resumes in a verified clean conversation
- **THEN** only pending work is offered against that conversation's allowance, the previous ledger retains its charges and completed responses remain available for later review outside the listening context

#### Scenario: The destination already contains listening work

- **WHEN** another conversation with known usage resumes the run
- **THEN** its prior charges and reservations still constrain new work and the source conversation's charges are not transferred

#### Scenario: A path or interpretation changed

- **WHEN** the source digest, raw clock or saved derivative identity disagrees with the manifest
- **THEN** the affected work is held for reconciliation and earlier judgments remain bound to the original evidence

### Requirement: Account for coverage on the source timeline

The run SHALL distinguish requested, presented, judged, numerically
examined and outstanding source regions by recording and channel view.
It SHALL union overlapping intervals within each view, exclude synthetic
padding and disclose gaps. Full coverage SHALL require the whole requested
extent in the requested views and SHALL NOT imply exhaustive cue detection.

#### Scenario: Overlap and a missing tail

- **WHEN** a request covers frames [0, 1000) and judgments cover [0, 600) and [500, 900) while the final [900, 1000) has a receipt alone
- **THEN** judged coverage is 900 frames, delivery covers 1000 and the tail remains unanswered even if numerical inspection included it

#### Scenario: The same interval has multiple views

- **WHEN** a mix has full coverage and one requested solo channel remains unheard
- **THEN** the run reports the solo gap independently of the mix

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

### Requirement: Stop the affected conversation on audio size failure

On an observed `audio_too_large` the skill SHALL stop further listening in
that conversation, preserve existing evidence and keep every possible
call charged. Continuation SHALL require a verified isolated conversation
with fewer or shorter clips and fresh accounting. The skill SHALL NOT
automatically start a chat or delegate.

#### Scenario: An oversized request interrupts delivery

- **WHEN** a size error occurs after dispatch
- **THEN** the attempt remains charged without a judgment and the conversation cannot offer or dispatch another item after recording the error
- **AND** an isolated continuation can recover eligible pending work without inheriting audio or replaying answered items

### Requirement: Verify acoustic details after compaction

The skill SHALL distinguish timestamped findings from available audio.
If a new sighted question requires acoustic detail lost or uncertain after
compaction, it SHALL present just the relevant segment as a new prompted
pass with fresh accounting or disclose that the detail remains unverified.

#### Scenario: A summary lacks the sound behind a quote

- **WHEN** the user asks about background noise during a previously judged phrase and only notes remain
- **THEN** the skill uses source times to target the new question, preserves the initial judgment and makes no new listening claim without confirmed audio and a matched answer
