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
