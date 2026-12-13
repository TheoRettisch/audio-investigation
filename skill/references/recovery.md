# Pause and continue

Stop on a storage failure, unknown ledger, exhausted allowance or unavailable
audio. Report the last confirmed item and any uncertain delivery or save.
Keep the handle. Private temporary storage can disappear. Never reconstruct
a judgment from labels, order or counts.

1. Once no call is in flight, check the presentation path and establish the
   [destination balance](presentation.md#before-presenting). Preserve its
   existing usage. Compaction uses the same ledger. A changed thread hint
   alone proves no isolation.
2. With the common shell array, run
   `"${listen[@]}" resume '{"handle":"RUN","ledger":"LEDGER"}'`.
   This reconciles interrupted attempts against their original ledgers,
   verifies pending sources and copies and returns only eligible IDs.
   Stop on mismatches and resolve them privately. A [concealed listener](pairs.md#listener)
   leaves this to separate review. If a previous ledger is inaccessible,
   only a verified isolated destination can use `"verified_isolated":true`
   on resume and in the presentation request. Earlier obligations remain.
3. Use only returned IDs for [individual calls](presentation.md#native-call)
   with fresh attempts. Return to the [protected response](pairs.md#listener)
   for concealed trials. One retry per item persists across resumptions.
   Stop earlier when progress is blocked.
   Only verified pre-call rejection releases cost. Possible calls retain
   their full charge. Let the caller handle settlement. Never edit SQLite.
4. For ordinary work, check `coverage` for half-open source frame unions
   by view and condition. Distinguish delivered, judged, numerically checked,
   unheard and outstanding intervals, including exhausted items. Complete
   delivery cannot guarantee detection. For concealed work defer coverage
   to separate review.

## Long requests

Copies over 1 MiB of base64 are automatically split with overlap.
[Matched comparisons](comparison.md#prepare-a-sighted-listening-follow-up)
split both members at shared boundaries and keep one gain. For shorter
windows on one 48 kHz recording, use e.g.
`"window_frames":96000,"overlap_frames":24000`. Place suspect events
around 0.5–1 s into a window when useful.
Every overlapping frame costs again. The ledger admits only fitting attempts.
Try smaller pending pieces first when space runs low. Use `finish:true` in
the JS request only for declared members of an already charged batch.
Preserve bandwidth for the cue. If no suitable piece fits, pause.

## Handoff and cleanup

For a user-initiated clean conversation pass only the neutral question,
trial structure as needed and opaque handle, for example

```text
$audio-investigation Resume RUN. Describe what you hear in each remaining clip.
```

Keep answers, clues, file names, measurements, ledger details and keys
outside the handoff. Verify accounting isolation separately from lack of
priming. Do not start a conversation or delegate automatically.

After review, close and remove only completed, unneeded standalone run
files under `/tmp/audio-investigation-runs-<uid>/<handle>/`. Preserve
unsettled obligations, requested exports, originals and the conversation
ledger under `/tmp/audio-investigation-<uid>/`. Respect requested retention.
