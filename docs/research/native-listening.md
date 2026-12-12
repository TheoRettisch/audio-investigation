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

The 12 December 2026 planning record summarized small synthetic trials on
one model and presentation path. Each row separates the observation from a
suggested response. Replicate when the interface changes.

| Question | Observed in the synthetic trials | Proposed starting practice |
| --- | --- | --- |
| Can stereo differences survive presentation? | In 10/10 mixtures the opposite-polarity component disappeared and the surviving chirp was identified. Stereo ABX with matched sums scored 26/44. | Assume effectively mono perception. Present L, R, mid `(L+R)/2` or side `(L-R)/2` separately as needed. Measure polarity, level, delay and correlation on the original. |
| Is the end of a clip covered reliably? | For 100 ms gaps in 2.4 s clips, detection was 4/4 early and 0/4 late. The cause is unknown. | Overlap excerpts. In similar clips put the event around 0.5–1 s in at least one presentation. Report coverage explicitly. |
| Can the listener separate two clicks? | At 40 and 80 ms separation, normal-speed scores were 5/8 and 3/8 respectively. Both reached 8/8 at quarter speed. At 20 ms, quarter speed still scored 0/8. | Start at normal speed. Try quarter speed for separation, allowing for the pitch change. Verify counts and gaps numerically. |
| How precise is a perceived time? | Mean absolute click timing error was 305 ms normally and 299 ms after converting slowed estimates to source time. | Treat a perceived time as a rough search region. Locate the event in the original frames. |
| Does direct presentation convey high frequencies? | Direct 17 kHz probes scored 0/4. Fresh probes translated to 2 kHz scored 8/8 with 4/4 nulls rejected. No bandwidth benefit was demonstrated for 96 over 48 kHz. | Inspect the original spectrum. Isolate and translate a band when useful, verify filtering and check for aliases. |
| Can level judgments and confident detections be trusted alone? | Unequal level pairs scored 9/18. One clean mixture elicited three high-confidence false alarms. | Measure levels. Recheck surprises with matched controls and fresh material. Repeated confidence alone cannot establish a fault. |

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

**Observation.** The first listening conversation crashed after compaction.
The cause and service accounting are unknown. The continuation logged 152
presentations, 17.07 MiB of WAV files and 24.90 MiB on a float32-equivalent
basis. A recovery retained 436 rows and completed ten outstanding trials.
Presentation counts, file sizes and judgment rows describe different things.

**Proposed policy.** Keep an audio ledger per conversation independent of
token usage. Compaction never resets the ledger. Estimate each presentation
from the actual rendered audio, including any padding or speed change.

```text
estimated bytes = rendered frames × rendered channels × 4
estimated MiB   = estimated bytes / 1,048,576
```

| Projected conversation total | Initial action |
| --- | --- |
| Below 20 MiB | Plan ordinary batches within this allowance. |
| 20 through 25 MiB | Reserve for finishing a batch and necessary retries. |
| Above 25 MiB | Checkpoint before presenting and continue in a fresh conversation. |

The **25 MiB ceiling is provisional**. The previously suggested 40 MiB upper
margin is a candidate for later validation only. Prefer a fresh conversation
between substantial phases even when budget remains.

**Planning check.** Each historical mono clip represents 86,400 frames at
24 kHz. A 40-clip normal-speed batch costs about 13.18 MiB. Two such batches
total 26.37 MiB and all 96 clips total 31.64 MiB. Under the proposal, each
40-clip batch fits separately but both cannot finish in one conversation.
Use frame counts to exercise planning and checkpoint behavior without
replaying the pilot. Use small generated signals for actual transformations.

## Account for attempts and recover

Every attempt counts, including failed, unconfirmed and retried presentations.
The following is the proposed procedure for meeting that release requirement.

1. Check the projected cost. Before each allowed attempt charge its rendered
   size. Record the attempt ID, requested item IDs, file size, actual decoded
   PCM bytes, estimated float32 bytes and encoded transport size when available.
   Keep the charge even if delivery fails.
2. Match received items against requested IDs. A missing item is a transport
   failure. Record it separately from a negative judgment. Retry the item
   individually only if the budget allows, with a new charge.
3. For substantial runs, checkpoint the seed, manifest, protected key,
   receipts, append-only judgments, ledger and next unjudged trial
   incrementally. Use the project's experiment workspace or a temporary
   workspace for standalone runs. These are run records, outside the
   repository and separate from long-term memory.
4. After interruption, reconcile IDs and receipts with saved judgments.
   Preserve completed answers, flag ambiguous attempts and resume outstanding
   work. Withhold prior responses from a fresh listener.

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
