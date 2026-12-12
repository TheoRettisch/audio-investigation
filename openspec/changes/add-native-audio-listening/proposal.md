# Proposal

## Why

Someone bringing a recording should be able to ask “What do you hear?” and
get a direct impression or a clear account of what failed to arrive. Introducing
the personal skill now gives subsequent release 0.1 tools a real listening
workflow to extend and verify.

## What Changes

- Introduce one small `audio-investigation` skill for use across directories.
  Route simple requests directly to native Codex audio and load diagnostic,
  blind comparison and continuation guidance as needed.
- Prepare complete recordings or selected passages through Python and a thin
  CLI. Preserve the baseline and trace each filtered, mixed, time-scaled or
  frequency-translated listening copy to the supplied frames and channels.
  Prevent aliasing and clipping from manufacturing cues.
- Bound work across all investigations in a conversation independently of
  tokens. Plan for long items, charge attempts conservatively and reconcile
  receipts and responses before retrying only unfinished work.
- Checkpoint incrementally outside the installation and checkout. Continue
  in another conversation without replaying completed trials, leaking blind
  answers or silently clearing earlier charges.
- Report actual coverage, transformed-only cues and uncertainty. Verify the
  signal and recovery contracts deterministically and exercise both real
  presentation and unavailable delivery through the skill.

## Capabilities

### New Capabilities

- `native-listening` — Personal skill routing, model-facing audio delivery,
  listening methods and evidence-based answers.
- `listening-excerpts` — Offline rendering, level and bandwidth safeguards,
  source mapping and access through Python and the CLI.
- `listening-budget` — Conversation accounting, bounded planning and
  reservation settlement for every attempt.
- `listening-recovery` — Investigation checkpoints, receipt and judgment
  matching, retries, coverage and continuation.

### Modified Capabilities

## Impact

[Roadmap step 2](../../../docs/roadmap.md#recommended-openspec-sequence)
adds `skill/`, extends `toolkit/` and its usage and verification guidance,
and proposes SciPy for filtering and resampling. The
[foundation](../archive/2026-12-12-establish-audio-investigation-foundation/design.md)
already supplies validated selections. It lacks derivative coordinates,
rendering, presentation and listening state. Add those layers without
changing decoding, source values, selection summaries, `inspect` or their
cleanup guarantees. Only Codex can complete the native listening step.

Bounded recovery is agreed. The [research](../../../docs/research/native-listening.md)
informs provisional rendering and budget choices. Its observations establish
neither model hearing limits nor qualification scores. Later signal analysis,
alignment, persistent memory, delegation, hardware operation, project
integrations and the human listening application remain outside this change.
