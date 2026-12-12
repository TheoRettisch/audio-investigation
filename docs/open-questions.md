# Open questions

## Native listening

The [December 2026 verification](../openspec/changes/archive/2026-12-12-add-native-audio-listening/tasks.md#5-end-to-end-verification)
covered single-item receipt on the installed WSL path and continuation in
an isolated conversation. The following checks remain open. Follow the
[live evaluation procedure](listening-evaluation.md) and keep evidence
outside the repository. Record the Codex version, interface and model when
known so each finding stays tied to the conditions tested.

### Does the same ledger survive live compaction?

Codex reports [manual compaction](https://learn.chatgpt.com/docs/app-server#trigger-thread-compaction)
on the same thread. The [execution server](https://github.com/openai/codex/blob/rust-v0.177.1/codex-rs/exec-server/README.md)
passes the thread ID to commands as `CODEX_THREAD_ID`. The
[ledger test](../toolkit/tests/test_ledger.py) simulates continuity by
holding that value fixed.

Record the ledger ID, charges and outstanding reservations before actual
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
  provisional thresholds describe the local policy. Service limits remain
  unknown.
- **Listening quality.** Repeat the [early and late event probes and stereo
  comparisons](research/native-listening.md#what-the-experiments-found)
  with fresh material and matched controls. Compare the normal-speed
  24 kHz mono default with 16 kHz where bandwidth permits. Check whether
  overlapping windows that place the cue 0.5–1 s from the start reduce
  misses without increasing false alarms. Measure timing error separately.
