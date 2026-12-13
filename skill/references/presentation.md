# Present one item at a time

Use this path only for listening. In sighted work, an explicit
[WAV export](diagnostics.md#save-a-copy),
[plot](spectra.md#choose-a-view) or [comparison export](comparison.md#export-a-view-or-matched-copies)
can proceed independently, even on a text-only interface. A temporary
listening item stays private.

## Before presenting

First check that `functions.exec` has `audio()` with an observable audio
result. If unavailable, identify the unheard selection and start no automatic
preparation, run, reservation or call. Continue requested file work separately
in sighted contexts. For an existing handle follow [recovery](recovery.md)
before further listening. [Concealed listeners](pairs.md#listener) use only the
balance, native call and protected response steps. Skip source preparation,
ordinary answers, coverage and review.

Use the installed WSL environment from any directory. In shell examples
define this array in the same shell as the commands that use it.

```bash
listen=(~/.venvs/audio-investigation/bin/python -IB ~/.codex/skills/audio-investigation/scripts/listen.py)
```

Choose the first command from the **current conversation's history**.
Both commands return the ledger ID and balance. Keep that ID across runs.

- **Verified first use.** If the conversation is independently verified
  isolated with no prior listening or reservations, start with
  `"${listen[@]}" initialize '{"verified_fresh":true}'` once. This also
  applies when the first request resumes a run from another conversation.
- **Existing or uncertain history.** Run
  `"${listen[@]}" balance '{"ledger":"ID"}'` with the known ID, or
  `"${listen[@]}" balance '{}'` if the ID is unknown. This only reads an
  existing ledger. Use it after compaction and before further dispatch.

If initialization reports an existing ledger, recover its balance.
A failed lookup, new thread hint or missing file cannot establish fresh
capacity. Hold on unknown usage, conflicting IDs or storage failure. Only
with fully reconciled prior usage and no ledger can you initialize with
`{"reconciled_bytes":N}`, counting every obligation. Never clear a balance.

Include outstanding reservations across runs. Each attempt reserves four
estimated bytes per output frame per channel, including overlap and padding.
Default ordinary work stays below 20 MiB, with up to 25 MiB for finishing
underway batches or necessary retries. These are provisional planning
assumptions, independent of tokens and service limits.

## Prepare a direct impression

For a new sighted request choose **one** preparation. The whole file at
normal speed needs just its path.

```bash
"${listen[@]}" prepare '{"path":"/absolute/path/clip.wav"}'
```

### Limit the selection

Use the same source coordinates for listening and file work. Resolve
ambiguous numbering and time origins first. Omitted bounds extend to the
corresponding file ends. Omitted channels select all in stored order.

- Use absolute zero-based frames [start, stop) and distinct zero-based
  original channel indices in the requested order. Keep the selection
  within the source. Never silently trim it or substitute a channel.
- For seconds, check that the exact decimals increase **before** rounding.
  Multiply each by the source rate, floor the start and ceil the exclusive
  stop. Do this separately on each recording's clock. MP3 starts at the
  first decoded frame. Encoder delay and padding make pre-encoding
  times uncertain.

For `prepare`, give `start_frame`, `stop_frame` or both, or let the helper
convert two decimal strings in `seconds`. This example selects original
channel 1 over [48000, 76800) at 48 kHz.

```bash
"${listen[@]}" prepare '{"path":"clip.wav","channels":[1],"seconds":["1.00001","1.59999"]}'
```

For headerless PCM confirm rate, count, sample type, width, byte order
and interleaving in stored order. Ask for missing fields before preparation.
For 48 kHz packed signed little-endian 24-bit interleaved stereo include
`"raw":{"rate_hz":48000,"channels":2,"format":"s24le","layout":"interleaved"}`.

Check the returned selection and save the handle and item IDs. Defaults
are an equal-weight mono view and 24 kHz PCM16 with filtering and protective
gain as needed. A [split request](recovery.md#long-requests) needs each
listed passage. If an append fails, keep the existing handle and
[check what committed](recovery.md#private-sighted-review) before any new
preparation. With an existing handoff use only eligible items. A fresh
listener skips private review and coverage.

## Native call

Use this dedicated `functions.exec` cell. Substitute the three opaque IDs.
Evaluate only the trusted installed caller. Keep the payload inside the cell.
It checks all chunks, persists dispatch, emits the IDs and calls `audio()`.
This path has no independent group acknowledgment, so it takes just the
first requested item. Repeat with the next ID after saving a response.

```js
const script = await tools.exec_command({
  cmd: "cat ~/.codex/skills/audio-investigation/scripts/present.js",
  max_output_tokens: 8000
})
if (script.exit_code !== 0 || script.session_id != null) throw Error("Missing caller")
const present = eval(script.output)
await present({handle: "RUN", ledger: "LEDGER", items: ["ITEM"]}, {
  execute: args => tools.exec_command(args),
  show: ids => text(ids),
  emit: url => audio(url)
})
```

## Receipt and answer

Present one item per dedicated result. Wait for the audio itself. Check that
it arrived complete with the sole item and attempt IDs from that invocation.
A text marker, sent status, transcript, file or computer playback cannot
confirm receipt. Save the impression immediately, before the next item.
Only the dispatching conversation can report this attempt. For concealed
[single clips](pairs.md#single-clips) or [pairs](pairs.md#pairs) return to
that response procedure now. The remaining steps are for sighted work.

```bash
"${listen[@]}" observe '{"handle":"RUN","item":"ITEM","attempt":"ATTEMPT","evidence":"received","answer":"Your actual impression"}'
```

A quiet or uncertain impression is valid after receipt. If you can confirm
only that the complete item arrived, record `"received"` without an answer.
For absent audio or uncertain association use `"missing"`
or `"ambiguous"` and omit the answer. Only `judged: true` confirms a
matched answer. Stop on error, missing delivery or an unconfirmed judgment
and follow [recovery](recovery.md). Keep the charge for every possible call.

For a simple uninterrupted impression check
`"${listen[@]}" coverage '{"handle":"RUN"}'` for actual coverage and gain.
Report only matched judgments. For interrupted or split work use
[private sighted review](recovery.md#private-sighted-review) outside a
fresh listening pass. An empty handoff can leave work unanswered or
unprepared. Keep unresolved state. After final review remove only completed,
unneeded standalone runs under `/tmp/audio-investigation-runs-<uid>/<handle>/`.
Preserve the conversation ledger, originals and requested outputs.

For combined work retain the run and original judgment through any
[prompted follow-up](diagnostics.md). [Match coverage](signal-analysis.md#keep-listening-evidence-separate)
separately for each measured view.
