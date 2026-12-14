# Design

## Context

The [renderer](../../../../toolkit/src/audio_investigation/_render.py) stages
and verifies each WAV before linking it to its destination. Today
`render_group()` exits `staged_group()` inside the caller's source
contexts. The CLI keeps that same stage open on an outer exit stack
while it serializes the summary and closes the input.

## Goals / Non-Goals

Keep one encoding path for the two [publication guarantees](specs/listening-excerpts/spec.md).
Preserve the order of results, one-excerpt working set and existing
signatures. Leave comparison map validation, checkpoint registration,
presentation and accounting with their current owners.

## Decisions

### Recheck the whole group while the sources are open

After `_stage_group()` returns, before `staged_group()` yields results,
call the existing open-source check for each distinct `Selection._source`.
It verifies the open file and its original path. Deduplicate by open
object identity. Equal digests or path strings can describe different
opens, each with its own validation obligation.

Checking each source only as its copy finishes misses changes during
later encodes. Reopening files would discard the identity captured
by [open_audio](../../../../toolkit/src/audio_investigation/_input.py).
Let failures unwind the staging stack before any call to `_publish()`.

### Offer an outer context for callers that need final validation

Expose `render_output()` from the package. Following `paired_output()`,
enter it before opening the sources. The proposed use is

```python
with render_output() as output:
    with open_audio("a.wav") as a, open_audio("b.wav") as b:
        copies = output.stage([
            (a.select(), "first.wav"),
            (b.select(), "second.wav"),
        ], gain=1.5)
# Both files can now be used.
```

Accept one nonempty group, including a single pair of selection and
path, with the same options and defaults as `render_group()`. Return
ordered provisional summaries. Keep the existing stage on the outer
context's exit stack, as the CLI does. Reject reuse or staging after
exit with `invalid_render`. Never publish an unused or failed stage.

Simply exporting `staged_group(items)` would require selections before
entering the context. The outer context lets the caller construct
selections later and propagate validation or serialization failures
through the stage. Document the nesting order and catch errors outside
the output context. Source checks happen while files are open.

### Keep publication and registration boundaries separate

Reuse destination preflight, verified staging, no-replace links and
identity-checked rollback. Keep the existing cleanup warning after
successful publication. The [listening helper](../../../../skill/scripts/listen.py)
needs published copies to register each item and preserve a committed
prefix on interruption. It retains immediate rendering with the new
source check. Keep the matched-pair and CLI lifetimes intact.

## Risks / Trade-offs

- A source can still change after a check → document the exact lifetime
  of each guarantee. Immediate calls cannot undo publication on a later
  source-close error. Neither interface locks the originals.
- Group links appear one at a time → on handled failure remove only
  links still identifying this export. Avoid promising simultaneous
  visibility or crash recovery across paths.

## Migration Plan

Existing callers keep their signatures. Callers needing final validation
can adopt the outer context independently. Reverting the new interface
would require those callers to move back to immediate rendering or the
CLI. Existing WAVs and checkpoints need no conversion.
