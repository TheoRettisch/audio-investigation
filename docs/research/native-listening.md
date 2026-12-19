# Native listening

Native listening means presenting audio to the model for a direct impression.
It complements measurements on the original samples. The [human listening
methods](../vision.md#choose-a-human-listening-method) address different
questions.

[Release 0.1](../roadmap.md#release-01--complete-offline-analyst) includes
presentation, transformations, bounded batches, accounting for every attempt,
receipt checks and resumable judgments. Delegation and durable investigation
memory come later. The numbers below guide initial choices. They establish no
universal hearing threshold, internal conversion rate, accuracy requirement or
platform limit.

## Answer a listening request

- For a simple impression, present the audio and answer the question. If the
  path is unavailable or the item never arrived, report the missing
  presentation. Keep numerical analysis separate.
- For diagnosis, preserve the first impression before inspecting measurements
  when practical. Label later prompted listening separately. Identify the
  source intervals actually heard, scanned numerically and left unexamined.
- Distinguish heard, measured, inferred and unresolved findings. Say when a
  cue was apparent only after transformation. Use original samples to locate
  and quantify it. Reserve human audibility and preference claims for human
  evaluation.

## What the experiments found

The [19 December delegated listening trials](delegated-listening.md)
tested fresh listener contexts, randomized pairs, fluctuating backgrounds
and ways to make brief level dips easier to hear. The findings below
come from separate, earlier work.

The small synthetic trials of 12 December 2026 used one model and presentation
path. Each row separates the observation from a suggested response. Replicate
when the interface changes.

| Question | Observed in the synthetic trials | Proposed starting practice |
| --- | --- | --- |
| Can stereo differences survive presentation? | In 10/10 mixtures the opposite-polarity component disappeared and the surviving chirp was identified. Stereo ABX with matched sums scored 26/44. | Assume effectively mono perception. Present L, R, mid `(L+R)/2` or side `(L-R)/2` separately as needed. Measure polarity, level, delay and correlation on the original. |
| Is the end of a clip covered reliably? | For 100 ms gaps in 2.4 s clips, detection was 4/4 early and 0/4 late. The cause is unknown. | Overlap excerpts. In similar clips put the event around 0.5–1 s in at least one presentation. Report coverage explicitly. |
| Can the listener separate two clicks? | At 40 and 80 ms separation, normal-speed scores were 5/8 and 3/8 respectively. Both reached 8/8 at quarter speed. At 20 ms, quarter speed still scored 0/8. | Start at normal speed. Try quarter speed for separation, allowing for the pitch change. Verify counts and gaps numerically. |
| How precise is a perceived time? | Mean absolute click timing error was 305 ms normally and 299 ms after converting slowed estimates to source time. | Treat a perceived time as a rough search region. Locate the event in the original frames. |
| Does direct presentation convey high frequencies? | Direct 17 kHz probes scored 0/4. Fresh probes translated to 2 kHz scored 8/8 with 4/4 nulls rejected. No bandwidth benefit was demonstrated for 96 over 48 kHz. | Inspect the original spectrum. Isolate and translate a band when useful, verify filtering and check for aliases. |
| Can level judgments and confident detections be trusted alone? | Unequal level pairs scored 9/18. One clean mixture elicited three high-confidence false alarms. | Measure levels. Recheck surprises with matched controls and fresh material. Repeated confidence alone cannot establish a fault. |

**Synthetic study record.** The private WSL copy of `codex-native-audio.rd8XZxLg` is at
`~/Documents/audio-investigation/research/2026-12-12-native-listening/`.
See `INVESTIGATION.md` for methods and limitations, `environment.txt` for
versions and `recovery/plan.md` for the continuation protocol. The SHA-256
digest of the original `SHA256SUMS` manifest is
`36a75828b1361d225a42623b8e7dd38a8b5d722d32c2ddac1b62c48d1ad683e8`.
Check that digest first, then run `sha256sum --check --quiet SHA256SUMS`
in the study directory to verify all 799 files.

**Historical blinded pilot.** With 3.6 s mono listening copies at 24 kHz and
normal speed, the model flagged 40/40 positives and 1/40 negatives. Only
16/40 positive time estimates were within 250 ms of the marker. Detection and
localization need separate evaluation. These results apply to the particular
controls. They prescribe neither an input format nor a score to reproduce.
The pilot and its evidence remain with audioGuard (review
`docs/reviews/mvp-blind-audio-pilot-20261212.md`). The synthetic trials and
the project pilot are different experiments.

## Prepare traceable excerpts

**Proposed listening copies.** Start with short PCM16 mono WAVs, at 16 kHz
for midband work or 24 kHz when the extra bandwidth helps. Adapt the
presentation to the question. Anti-alias before downsampling. Use common
gain for comparisons and check for clipping. Preserve the full-rate original
for measurement.

Keep the [source mapping](../architecture.md#source-coordinates-and-comparisons)
for each derivative, including source identity and frame bounds, channel
selection or mix, gain, input and output rates, playback speed, any frequency
translation, padding and filter delay. A clip time must remain traceable after
cropping, slowing or filtering. Retain the unmodified comparison.

**Blind work.** Shuffle opaque IDs, conceal the key and include an obvious
positive and an indistinguishable control. Allow uncertainty. Save judgments
before feedback, with separate description, class, confidence and estimated
time. Retain misses and false alarms. Keep labels, the key and results joined
to the key outside the listening context.

## Plan a conversation budget

**Observation.** The first synthetic listening conversation crashed after
compaction. The cause and service accounting are unknown. The continuation
retained 436 response rows and completed ten outstanding trials. Its wrapper
received only nine of ten payloads on the first attempt and rejected the
whole batch before calling `audio()`. Smaller retries succeeded.

| Continuation record | Items | Float32-equivalent |
| --- | ---: | ---: |
| Delivered (`recovery/ledger.jsonl`, 17.07 MiB of WAV files) | 152 | 24.90 MiB |
| Rejected before presentation (`recovery/unpresented.jsonl`) | 10 | 2.20 MiB |
| All requests, including retries | 162 | 27.10 MiB |

**Published API limits.** The [Responses API guide](https://developers.openai.com/api/docs/guides/audio-understanding#formats-and-limits)
allows 20 minutes per recording, 100 MiB per upload or 50 MiB per inline
data URL including the prefix and base64. The 64 MiB decoded limit covers
all audio in a request, including retained recordings and tool results.
With `previous_response_id`, [earlier audio still in context counts](https://developers.openai.com/api/docs/guides/audio-understanding#manage-audio-across-turns)
even without resending it. A token threshold cannot prevent a size failure.
The skill uses Codex tool results and cannot inspect the service's retained
bytes. These checks do not establish the Codex path's actual limits.

**Local policy.** All investigations in one conversation share a single
[audio ledger](../architecture.md#evidence-and-private-memory) independent of
token usage. Compaction never resets it. Add the proposed batch to existing
charges, [outside audio](../../skill/references/presentation.md#before-presenting)
and outstanding reservations. Calculate in bytes from the actual
rendered audio, including padding, speed changes and repeated overlap.

```text
estimated bytes = rendered frames × rendered channels × 4
estimated MiB   = estimated bytes / 1,048,576
```

| Projected conversation total | Initial action |
| --- | --- |
| Below 20 MiB | Plan ordinary batches within this allowance. |
| 20 through 25 MiB | Reserve for finishing a batch and necessary retries. |
| Above 25 MiB | Hold the batch and replan before presenting. |

Keep the **provisional 25 MiB ceiling** until [Codex path validation](../open-questions.md#which-sizes-and-listening-defaults-work-reliably).
The earlier 40 MiB suggestion remains a research candidate only. Prefer a fresh conversation
between substantial phases even when budget remains.

**Oversized batches.** Present only the items that fit the remaining
allowance. Checkpoint before exceeding the ceiling and
[resume outstanding work](#account-for-attempts-and-recover) in a fresh,
isolated conversation.

**Oversized items.** If a single item exceeds the available budget, split
the requested interval into bounded, overlapping excerpts or use a lower
sample rate with anti-alias filtering if it preserves the cue. Recheck each
rendered batch. Map excerpts to original frames so the plan leaves no gaps.
Count overlap once when reporting source coverage and disclose any intervals
left unheard.

Five minutes of mono audio at 24 kHz costs 27.47 MiB even in an empty
conversation. At 16 kHz it costs 18.31 MiB if the narrower bandwidth is
suitable. Splitting at 24 kHz preserves bandwidth and requires more than one
conversation for full coverage.

**Planning check.** Each historical mono clip represents 86,400 frames at
24 kHz. A 40-clip normal-speed batch costs about 13.18 MiB. Two such batches
total 26.37 MiB and all 96 clips total 31.64 MiB. Under the proposal, each
40-clip batch fits separately but both cannot finish in one conversation.
Use frame counts to exercise planning and checkpoint behavior without
replaying the pilot. Use small generated signals for actual transformations.

## Account for attempts and recover

**Proposed procedure.** Log every attempt, including failures and retries.
Give each requested item a stable opaque ID and each attempt a unique ID.
Record file size, actual decoded PCM bytes, estimated float32 bytes and
encoded transport size when available. Check the projected total and save
each item's reservation in the shared ledger before invoking the native
presentation path.

**Charge at the native call.** Count each reservation once, even if the call
fails or an interruption leaves its status unknown. Release it only with
evidence that the native call never ran.

| Evidence for this attempt | Budget treatment | Judgment |
| --- | --- | --- |
| Confirmed rejection before the call | Zero | Record the failure. Leave the item pending. |
| Failed or uncertain call, missing or ambiguous receipt | Full | Flag the delivery problem. Leave the item pending. |
| Confirmed receipt without a matching response | Full | Record delivery. Leave the item pending. |
| Unique match between request, receipt and response | Full | Save the judgment against that item and attempt. |

**Partial batches.** Match native receipts and responses by item and attempt
ID. If a batch requests 1, 2 and 3 but only 1 and 3 have verified matches,
keep those answers and leave 2 pending. Two unlabeled receipts alone cannot
identify the missing item. Never shift answers by position or treat a missing
item as a negative judgment. If the path cannot identify individual receipts,
present one item at a time. Retry only outstanding items, individually, with
a new attempt ID and budget check each time.

**Recovery.** For substantial runs, update the investigation checkpoint
incrementally with the seed, manifest, protected key, this run's attempt
records, receipts, append-only judgments and pending trial IDs. Reference
the conversation ledger by ID. After interruption, reconcile receipts and
judgments by attempt and item ID before resuming outstanding work. Preserve
completed answers and withhold them from a fresh listener.

Use the current conversation's ledger on resumption. A fresh allowance
requires a new conversation with verified context isolation. Keep previous
charges with the original conversation. If prior usage is unknown and
isolation is unverified, pause presentation until either is resolved.

## Delegation boundaries

**Confirmed for later releases.** Keep simple listening local. Automatic
delegation for substantial campaigns, blinded comparisons or fresh verification
requires user authorization and runtime support for separate contexts.

- The coordinator retains the question, experiment design, hardware authority,
  concealed key, evidence, scoring and conclusions. Keep numerical work and
  reporting outside audio-heavy contexts when practical.
- Give each listener only a bounded batch of saved excerpts, opaque IDs and
  the question. Exclude inherited investigation history, prior answers,
  measurements and labels from a blind pass. Return compact judgments and
  receipt status. Equipment permissions stay with the coordinator.
- Verify context isolation before assuming a fresh allowance. When isolation
  or automatic delegation is unavailable, use a fresh conversation with a
  minimal handoff. Separate agents can share perceptual biases.

**Open research.** Validate the budget and isolation assumptions, investigate
late misses and repeat the stereo probes as presentation paths evolve.
Evaluate routing, reporting, coverage and recovery independently of subjective
wording or historical detection scores.
