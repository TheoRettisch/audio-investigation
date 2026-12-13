# Present one recording

First check that `functions.exec` has `audio()` with an observable audio
result. If unavailable, identify the unheard selection and stop before
preparing or reserving. Continue requested [measurements](signal-analysis.md),
[event checks](artifacts.md) or [spectral work and plots](spectra.md)
separately in sighted work only. For [concealed trials](pairs.md), skip
source preparation as a listener and keep all measurements in separate review.

Use the installed WSL environment from any directory. In shell examples
define this array in the same shell as the commands that use it.

```bash
listen=(~/.venvs/audio-investigation/bin/python -IB ~/.codex/skills/audio-investigation/scripts/listen.py)
"${listen[@]}" prepare '{"path":"/absolute/path/clip.wav"}'
```

Save the handle and item IDs. Defaults are the full source, normal speed,
an equal-weight mono view and 24 kHz PCM16 with filtering and protective gain
as needed. Use the actual selection and disclose the view. A split request
needs each listed passage. For headerless input include e.g.
`"raw":{"rate_hz":48000,"channels":2,"format":"s24le","layout":"interleaved"}`
only for confirmed packed signed little-endian 24-bit interleaved stereo.

## Before presenting

Run `"${listen[@]}" balance '{}'`. Keep the returned ledger ID across all
work in this conversation. Check a known ID with `{"ledger":"ID"}`. Only on
first use with independently verified clean history can you initialize with
`"${listen[@]}" initialize '{"verified_fresh":true}'`. For fully reconciled
history use `{"reconciled_bytes":N}` instead, counting every prior obligation.
A new thread hint, missing file or compaction proves nothing. Hold on unknown
usage or conflict. Never initialize to clear a balance.

Each attempt reserves four estimated bytes per output frame per channel.
Default ordinary work stays below 20 MiB, with up to 25 MiB for finishing
underway batches or necessary retries. These are provisional planning
assumptions, independent of tokens and service limits.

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
Only the dispatching conversation can report this attempt. After a handoff,
use [recovery](recovery.md) to reconcile unfinished work.

```bash
"${listen[@]}" observe '{"handle":"RUN","item":"ITEM","attempt":"ATTEMPT","evidence":"received","answer":"Your actual impression"}'
```

A quiet or uncertain impression is valid after receipt. For absent or
uncertain association substitute `"missing"` or `"ambiguous"` and omit the
answer. Expect `judged: true` only for a matched answer. Stop on error or
an unconfirmed save. Keep any run needed for recovery. After the last
answer check `"${listen[@]}" coverage '{"handle":"RUN"}'` for actual coverage
and gain. Report only matched judgments. Clean up completed temporary runs
after review unless retention was requested.

For a simple impression, finish here. For a combined request preserve the
saved answer before [prompted follow-up](diagnostics.md). Keep the original
judgment even when another view reveals a cue. [Match coverage](signal-analysis.md#keep-listening-evidence-separate)
separately for each measured view.
