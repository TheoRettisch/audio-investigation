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

## Prepare a direct impression

For a new sighted request choose **one** preparation. The whole file at
normal speed needs just its path.

```bash
"${listen[@]}" prepare '{"path":"/absolute/path/clip.wav"}'
```

### Limit the selection

For a specified passage or solo include only the requested bounds and
channels. This example selects zero-based channel 1.

```bash
"${listen[@]}" prepare '{"path":"clip.wav","channels":[1],"seconds":["1.00001","1.59999"]}'
```

Use distinct original indices in the requested order. Give zero-based
absolute `start_frame`, exclusive `stop_frame` or both. Alternatively supply
two increasing decimal strings in `seconds`. The helper multiplies exact
times by the source rate, rounding the start down and the stop up. At
48 kHz the example covers [48000, 76800). MP3 uses decoded frames with
uncertain encoder delay and padding.

For headerless PCM confirm rate, count, sample type, width, byte order
and interleaving in stored order. For 48 kHz packed signed little-endian
24-bit interleaved stereo include
`"raw":{"rate_hz":48000,"channels":2,"format":"s24le","layout":"interleaved"}`.

Check the returned selection and save the handle and item IDs. Defaults
are an equal-weight mono view and 24 kHz PCM16 with filtering and protective
gain as needed. A [split request](recovery.md#long-requests) needs each
listed passage. With an existing handoff use only the eligible items.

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

A quiet or uncertain impression is valid after receipt. For absent or
uncertain association substitute `"missing"` or `"ambiguous"` and omit the
answer. Expect `judged: true` only for a matched answer. Stop on error,
missing delivery or an unconfirmed save and follow [recovery](recovery.md).

After the last answer check `"${listen[@]}" coverage '{"handle":"RUN"}'`
for actual coverage and gain. Report only matched judgments. For a simple
impression, finish here. After final review remove only completed, unneeded
standalone runs under `/tmp/audio-investigation-runs-<uid>/<handle>/`.
Preserve the conversation ledger, originals and requested outputs.

For combined work retain the run and original judgment through any
[prompted follow-up](diagnostics.md). [Match coverage](signal-analysis.md#keep-listening-evidence-separate)
separately for each measured view.
