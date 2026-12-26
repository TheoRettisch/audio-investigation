# Design

## Context

The 0.2.0 tag supplies the complete released investigator. Later editable
builds can report that version while exposing other commands. The
[sequencing decision](../../../docs/roadmap.md#release-03--saved-measurements-and-offline-dsp)
selects only the saved-file additions.

## Goals / Non-Goals

Keep one distribution, package, command and explicitly selected skill.
Omit implicit discovery, project and device operations, delegation,
memory and cross-session retrieval. Preserve the earlier evaluation.

## Decisions

- Dispatch only coverage, acoustics and dsp by exact group name. Use
  installed metadata for version and the common strict JSON and failure
  boundary. Eager loading would couple metadata inspection to optional
  dependencies. Keep Python ≥3.11, the existing base, an empty acoustics
  extra and PyYAML ≥6 and <7 solely in the dsp extra.
- Keep the handoff check first and load one relevant file guide at a
  time. Preserve the original caller, ledgers, checkpoints, receipts,
  recovery procedure and neutral manual handoff.
- Freeze source, wheel and skill digests outside Git. Verify clean base
  and DSP installs and a disposable tagged upgrade outside the checkout.
  Exercise help, successes and refusals, binding, hashes and side effects.
  Check all 39 additions and reject the remaining donor groups.

## Risks / Trade-offs

- Stale links can hide a mismatched installation. Verify both private
  tilde paths, imported modules, CLI, wheel contents and installed helpers.
  Keep shell evidence separate from fresh explicit desktop selection.
- Follow the unchanged numerical controls for requests 1–13. A simulated
  receipt cannot establish delivery or isolation. Keep missing live and
  dependent review evidence open, even after offline success.

## Migration Plan

Install the wheel and matching skill together in a fresh environment.
Keep the previous pair for rollback. Preserve unfinished runs and their
original dependencies. A switch from a post-tag development build can
remove features absent from the released 0.2.0 baseline.
