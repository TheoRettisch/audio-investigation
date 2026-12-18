# Open questions

## Artifact analysis

Can family-first ranking improve general top-ten recall by at least five
percentage points on unchanged detections? Separately, does adding 32-
and 512-frame searches improve full repeat recall by at least 20 percentage
points within the [family and cost limits](research/artifact-trial-plan.md#scoring-and-family-limits)?
Both [decisions on 13 December 2026](research/artifact-calibration.md#release-decisions-on-13-december-2026)
had insufficient evidence. Revision 1 still prioritizes classes across
ten places and searches 64, 128 and 256 frames. Intentional gaps can
hide detected clicks from that list.

The 12 reserved sessions remain unopened. Authorization for source access,
documented intentional silence, independent negative intervals, verified
pairs and timed reviews are outstanding. After any tuning informed by
holdout results, use fresh unseen sessions.

Which legitimate attacks trigger candidates and which weak events
disappear on unfamiliar material? Continue [threshold and spectral window trials](research/artifact-calibration.md#compare-settings)
on development recordings.

## Native listening

The [December 2026 verification](../openspec/changes/archive/2026-12-12-add-native-audio-listening/tasks.md#5-end-to-end-verification)
covered single-item receipt on the installed WSL path and continuation in
an isolated conversation. The following checks remain open. Follow the
[live evaluation procedure](listening-evaluation.md) and keep evidence
outside the repository. Record the Codex version, interface and model when
known so each finding stays tied to the conditions tested.

### Can the combined workflow be replicated without prior clues?

On 13 December 2026 the installed WSL caller delivered a full mix and a
prompted slow solo separately through `functions.exec`. The first answer
preceded the scan, but the listener knew the fixture design. Repeat with
an unfamiliar recording and a separate coordinator. Verify that only
opaque references and neutral instructions reach each clean listening
context. The [placement study](listening-evaluation.md#compare-event-positions)
passed offline render and mapping checks at both rates. Its live paired
comparisons and fresh-background replications remain open at both rates.

The missing middle passage was simulated. Repeat on an instrumented
live path that can withhold a dispatched result. Check the remaining
unheard interval after overlap, unchanged earlier answers and single
charge for each possible call before retrying.

### Does the same ledger survive live compaction?

Codex reports [manual compaction](https://learn.chatgpt.com/docs/app-server#trigger-thread-compaction)
on the same thread. The [execution server](https://github.com/openai/codex/blob/rust-v0.177.1/codex-rs/exec-server/README.md)
passes the thread ID to commands as `CODEX_THREAD_ID`. The
[ledger test](../toolkit/tests/test_ledger.py) simulates continuity by
holding that value fixed.

Record the ledger ID, charges, outside audio, size hold and reservations before actual
compaction. Afterward, open a second investigation in the same conversation
and check the [balance](../skill/references/presentation.md#before-presenting)
against the saved ID before any new call. Verify that all prior obligations
still count exactly once. Pause on unknown or conflicting usage. A changed
thread ID alone cannot establish isolation because a fork can inherit history.

### Which interfaces can identify each audio receipt?

Keep [one item per result](../skill/references/presentation.md#receipt-and-answer)
on the current `functions.exec` path. On each additional interface, verify
that the listener receives complete audio uniquely associated with its
item and attempt IDs. If this fails even for one item, report listening
as unavailable for that selection.

Before enabling grouped delivery, check whether the interface preserves
those associations when the middle item is missing and the others arrive
out of order. Accept only uniquely matched judgments. Leave ambiguous
items pending and charged if the call may have run. Counts, order and
text markers alone cannot establish receipt.

### Which sizes and listening defaults work reliably?

Separate delivery failures from missed cues in audio that arrived.

- **Per item.** Check complete receipt near the skill's
  [1 MiB base64 limit](../skill/references/recovery.md#long-requests).
  Also check very short selections and split tails.
  [Codex 0.177.1](https://github.com/openai/codex/blob/rust-v0.177.1/codex-rs/code-mode-runtime/src/runtime/value.rs#L236-L245)
  substitutes text for WAV clips it identifies as shorter than 25 ms.
  Verify the boundary on the installed path before choosing how to handle
  shorter excerpts.
- **Per conversation.** Compare repeated runs across verified isolated
  conversations. Record delivery failures, retries and cumulative rendered
  frames × channels × 4 bytes. Keep [ordinary work below 20 MiB](research/native-listening.md#plan-a-conversation-budget)
  and reserve 20–25 MiB for finishing batches or necessary retries. These
  provisional thresholds stay in place until the Codex audio path is
  validated. The [Responses API](https://developers.openai.com/api/docs/guides/audio-understanding#manage-audio-across-turns)
  limits retained decoded audio to 64 MiB per request. Verify how Codex
  counts user audio, tool results and prior turns, which details survive
  compaction and where a size error becomes visible. The exact relationship
  between server accounting and the local estimate remains open.
- **Listening quality.** Use the [placement study](listening-evaluation.md#compare-event-positions)
  to check whether an earlier center, longer following context or both
  reduce misses without increasing false alarms. Verify each presentation
  path separately, first at 24 kHz and then at 16 kHz where bandwidth
  permits. Keep timing error separate. Replicate on fresh material and
  repeat the [stereo comparisons](research/native-listening.md#what-the-experiments-found).
