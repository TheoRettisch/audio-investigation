# Prepare and review concealed listening

Use the shell array in [presentation](presentation.md).
Keep preparation and review outside the listening context.

## Prepare pairs

Select three passages with matching rate, length, comparable channel views and no
incidental labels or level clues. Supply a known obvious contrast against
the reference that survives the chosen transforms. Verify its suitability
separately. The helper rejects a bit-identical positive, but cannot certify
an audible difference. With the common shell array, for example

```bash
"${listen[@]}" pairs '{"reference":{"path":"a.wav"},"candidate":{"path":"b.wav"},"positive":{"path":"contrast.wav"}}'
```

Each input accepts the usual raw and selection fields. Apply rendering
options once at the top level. All sections share processing and gain.
Choose shorter matched passages if a pair exceeds the limit, or defer it.
The private checkpoint retains a seed and shuffled key for the candidate,
positive and reference-versus-itself trials. Pass only this neutral request
with the actual handle to an unprimed listener

```text
$audio-investigation Resume RUN for concealed pairs. Describe each pair and
choose same, different or uncertain. Save confidence and optional rough time.
```

## Review a completed block

After all trials have committed judgments or exhausted retries, review in
a separate coordinator conversation with its own conversation identity.
Keep the output private. The helper blocks review in any participating
listener thread. This is procedural separation within one OS account.
Never grant an untrusted listener access to private files.

```bash
"${listen[@]}" review '{"handle":"RUN"}'
```

For a separately prepared single-clip study, review the saved `render`
and its source map for each trial. Compare matched controls and keep
positive checks separate. Check `attempts` and `receipts` for delivery
problems. Report signed timing errors only for timed hits.

For pairs retain uncertainty, unanswered items, positive misses, identical-control
false alarms and conflicting responses. Report candidate choices without
assuming a ground truth. Inspect `trials[item].segments` for half-open
output frame ranges. Within a section use
`map_position(segment["render"], frame - segment["start"])`. The gap
has no source. Neither confidence nor a successful control proves human
audibility or reproducibility.
