# Proposal

## Why

In two synthetic development runs, revision 1 found 18 and 19 of 28
eligible marks, yet intentional gaps filled both default top tens.
Before release 0.1, establish whether a different review order surfaces
more relevant findings on unfamiliar recordings within a practical review
budget.

## What Changes

- Turn the temporary measurement and scoring scripts into reusable offline
  evaluation tools alongside [the generator](../../../../evaluation/calibration.py).
  Preserve revision 1 as a reproducible baseline.
- Compare shortlist policies first. Give different event families a chance
  to appear within the same ten places across all channels. Score questions
  about a particular event separately from general screening.
- Evaluate grouping related transients, sensitivity on dense backgrounds,
  unwanted hits on intentional attacks and additional repeat lengths
  independently. Keep the 21 dB observation a development hypothesis.
- Pair authorized real recordings with verified injected copies. Keep
  untouched controls, known defects where available and entire unseen
  recordings or sessions for validation.
- Measure full-search and top-ten recall, false alarms per eligible
  channel-minute, duplicates, localization and actual review effort by
  family. Freeze acceptance criteria before validation. Adopt only changes
  that improve held-out results within budget. Report an unresolved
  shortlist explicitly in release verification.

## Capabilities

### New Capabilities

- `artifact-calibration` — Reproduce paired trials, attribute missed
  events to search or ranking, and decide whether evidence supports
  changing a screening default.

### Modified Capabilities

None. The existing event, evidence and excerpt contracts accommodate
alternative review orders and screening settings.

## Impact

Schedule this [0.1 increment](../../../../docs/roadmap.md#recommended-openspec-sequence)
after `add-audio-artifact-analysis`. Leave its sections 4–7 intact and use
the resulting waveforms, spectrograms and contextual excerpts to inspect
misses. Start before `add-recording-comparison`, which can proceed in
parallel, and report the outcome to final skill integration and release
verification.

Extend `evaluation/` and the [calibration protocol](../../../../docs/research/artifact-calibration.md).
Keep recordings, keys, scan details and results outside the checkout.
Any adopted policy updates the toolkit method revision, documentation
and skill guidance. Ordinary offline scans require no corpus or service.
Ongoing detector research, spectral tuning and recording alignment are
outside this change.
