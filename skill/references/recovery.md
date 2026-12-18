# Pause and continue

Stop presentation on a storage failure, changed evidence, unknown usage,
exhausted allowance or unavailable audio. Report what was last confirmed
and any uncertain delivery or save. Keep the handle and private run files.
Temporary storage can disappear. Never reconstruct a judgment from labels,
order or counts. Continue independent requested file work in sighted contexts.

## Audio size failure

On `audio_too_large`, **stop listening in this conversation**. Do not retry
here, even after compaction or with spare tokens. The caller records a hold
when the error reaches it. If the error surfaces later, use the affected
conversation's [shell array and ledger ID](presentation.md#before-presenting)
to record or confirm the hold if possible.

```bash
"${listen[@]}" audio_too_large '{"ledger":"ID"}'
```

Check for `audio_too_large: true`. If persistence is uncertain, report it
and keep the hold. Never mark the destination ledger for a source error.
Keep the checkpoint and every possible call charged. An error establishes
no receipt or answer. Offer a [user-initiated handoff](#handoff-and-cleanup)
to a verified isolated conversation without old audio. A destination
initialized with `verified_fresh` records this check. For an older or
reconciled ledger, verify isolation independently before including
`"verified_isolated":true` in both `resume` and the JS presentation request.
Resume fewer pending items there. If a clip itself is too large, use shorter
passages within the requested scope in sighted work. Leave concealed
changes to the coordinator. Preserve unresolved items and retry limits.

## Follow-ups after compaction

For sighted comparisons across clips, use timestamped notes tied to original
source intervals and saved judgments. Keep them outside fresh listener
handoffs. A summary can omit a word, tone or background sound. If a new
question depends on such a detail and the relevant audio is no longer
available or its presence is uncertain, verify the source and present only
the needed segment as a [new prompted pass](diagnostics.md#prompted-passes).
Use fresh item and attempt IDs, check the balance, and save a matched answer.
Preserve the earlier judgment. If the check cannot run, identify the
unverified detail and distinguish any earlier finding from new listening.

## Resume a listening pass

1. Once no call is in flight, check the presentation path and establish the
   [destination balance](presentation.md#before-presenting). Preserve its
   charges, outside audio and reservations. Compaction uses the same ledger. A changed
   thread hint alone proves no isolation. If usage is unknown, explain
   the hold and wait for reconciled usage or a verified clean destination.
2. With the common shell array, run
   `"${listen[@]}" resume '{"handle":"RUN","ledger":"LEDGER"}'`.
   This reconciles interrupted attempts against their original ledgers,
   verifies pending sources and copies and returns only the handle and IDs
   that fit together under the destination balance and transfer limit.
   A large item can stay pending while a smaller one fits. The offer holds
   no capacity. Check the balance again after settlement. An empty list
   means there is nothing to offer now. Leave completion to private review.
   Stop on mismatches and resolve them privately. A [concealed listener](pairs.md#listener)
   leaves this to separate review. If a previous ledger is inaccessible,
   only a verified isolated destination can use `"verified_isolated":true`
   on resume and in the presentation request. Earlier obligations remain.
3. Use only returned IDs for [individual calls](presentation.md#native-call).
   Each needs a fresh attempt and budget check. One retry per item persists
   across resumptions. Only verified pre-call rejection releases cost.
   Count each possible call once. Let the caller handle settlement. Never
   edit SQLite or replay a saved judgment. Return to the [protected response](pairs.md#listener)
   for concealed trials.

Fresh listeners stop after saving their own responses and reporting progress
or a hold. Keep prior answers and all review data outside the listening pass.

## Private sighted review

After the pass or a failed append, reconcile in the original sighted
context. Use the [shell array](presentation.md#before-presenting). For
protected runs leave all review to the separate coordinator.

```bash
"${listen[@]}" sighted-review '{"handle":"RUN"}'
```

This verifies the saved sources and copies without settling attempts,
reserving or playing audio. Stop on a mismatch. Preserve the checkpoint
and earlier judgments until the original evidence can be verified.

1. Check each parent in `requests` separately. Compare the `intended`
   source interval with the union of `registered` windows. Report
   `unregistered` gaps even when all saved items have answers. Another
   parent in the same view cannot fill them. Matched copies have separate
   entries for each side's actual passage. Check their comparison margins.
2. Verify each `items[ITEM]` render and map. For a detected event check
   `candidate` against the original scan, including key, solo channel,
   event bounds and both margins. A null `intersection_frames` means
   context only. For older items without a saved request, `intended` and
   `unregistered` are null. Keep verified maps and answers. Leave a missing
   event link unverified unless independently recovered from original
   evidence. Never infer it from a current rank or nearby time.
3. Check `attempts`, `receipts`, `responses` and `judgments` by item and
   attempt. Flag conflicts and unsettled obligations. The `pending` map
   includes `unreconciled`, `exhausted` and `eligible` items. Use `resume`
   to check which eligible items fit another pass. A receipt without a
   matched answer remains delivered and unanswered even after full
   measurement or retry exhaustion.
4. Read `coverage` by source, channel view and condition. Its `requested`
   union covers registered windows only. Report `presented`, `judged` and
   [numerical](signal-analysis.md#keep-listening-evidence-separate) support
   separately. `unheard` lacks delivery and `outstanding` lacks a judgment.
   Overlap counts once and can hide an unanswered item. Keep its status
   visible. Complete delivery cannot guarantee detection.

If nothing committed, report failed preparation. Do not invent a run or
item. After a partial append keep the saved prefix. Once uncertainty is
resolved, prepare only uncovered portions still needed, under the same
handle with fresh item IDs. Check source, condition and gain again.
Account for the new request separately when explaining the original gap.

## Long requests

Direct copies exceeding 20 minutes or 1 MiB of base64 split with overlap.
Concealed pairs must fit as a whole, including the gap.
[Matched comparisons](comparison.md#prepare-a-sighted-listening-follow-up)
split both members at shared boundaries and keep one gain. For shorter
windows on one 48 kHz recording, use e.g.
`"window_frames":96000,"overlap_frames":24000`. Place suspect events
around 0.5–1 s into a window when useful.
Every overlapping frame costs again. A confirmed dispatch deferral releases
the withheld item's reservation. Check the balance and resolve any hold
before resuming. Unconfirmed reservations or dispatches still require
reconciliation.

To finish a batch already charged in this conversation, include
`"finish":true` on both `resume` and the JS request. This limits the offer
to declared members of underway batches and eligible retries. Retries
use the upper allowance automatically only for items previously attempted
in this conversation. Preserve bandwidth for the cue. If no suitable piece
fits, pause.

## Handoff and cleanup

For a user-initiated clean conversation pass only the neutral question,
trial structure as needed and opaque handle, for example

```text
$audio-investigation Resume RUN. Describe what you hear in each remaining clip.
```

Keep answers, clues, file names, measurements, ledger details and keys
outside the handoff. Verify accounting isolation separately from lack of
priming. Do not start a conversation or delegate automatically.

Keep unresolved runs, including exhausted items, preparation gaps and
unsettled obligations. After final review, close and remove only the
completed, unneeded standalone run's checkpoint and copies under
`/tmp/audio-investigation-runs-<uid>/<handle>/`. Preserve other runs,
requested exports, originals and the shared conversation ledger under
`/tmp/audio-investigation-<uid>/`. Respect requested retention.
