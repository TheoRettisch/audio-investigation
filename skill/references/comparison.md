# Compare two recordings

For sighted work, identify the question, A and B, their original channel
numbers, and whether times refer to files or crop starts. Clarify only
ambiguities that would change the answer. Preserve the originals. For
measurements or [exports](#export-a-view-or-matched-copies) alone skip
listening preparation, presentation, ledgers and runs.
Keep this procedure and its results outside [concealed listening](pairs.md).

## Measure the originals

Use the installed command from any directory. Each side defaults to the
full file. Prefix [raw and selection options](signal-analysis.md) with
`--a-` or `--b-`. Use absolute half-open source frames on each clock.
Repeat `--pair I J` for one-to-one mappings by stored channel number.
Only two solos imply a pair. Check roles, conflicts and unpaired channels.

```bash
~/.venvs/audio-investigation/bin/audio-investigation compare a.wav b.wav \
  --a-start-frame 48000 --a-stop-frame 96000 --a-channels 2 \
  --b-start-frame 96000 --b-stop-frame 144000 --b-channels 0 --pair 2 0
```

Read `views.original.full` for each selection's levels including DC,
limits and zeros. Read `views.original.pairs` for shared support at
elapsed zero. The level difference in dB and sample residual in FS are
A minus B. Trace a signed extremum to both source intervals. Check paired
counts, unmatched ends and limits on decoded timing. A zero residual
alone cannot prove bit identity. Give only the requested findings.

## Did an edit move?

Inspect the original landmarks first. At 48 kHz, for the crops above
and an authorized unaffected lead-in, append

```text
--align --max-lag-frames 480 --reference 1 24000 48000 1 72080 96000 --events
```

The reference triples are channel, first frame and exclusive stop.
Choose a plausible search radius in grid frames. Use `--estimate` in
place of `--align` for a search alone. A supplied `--lag-frames D`
replaces the search and remains conditional. For different rates retain
native summaries. Only request `--resample` when needed for a common grid.
Check the lower rate, bandwidth, discarded filter edges and fractional
source positions. A filtered peak can move.

Report the signed score, alternatives, support, timing status and
resolution. Positive delay pairs A row k with B row k+D. For example,
landmarks at 60000 and 108144 differ by +144 relative to these starts.
A supported +120 on the lead-in leaves B +24 frames later (0.5 ms).
Give both absolute positions and distinguish the remaining move from
the file offset. Assume stable clocks only conditionally. Neither proves
device latency. Avoid fitting the cut itself or shifting channels
independently when testing their relative timing.

Check target similarity separately. Even a strong common pilot can
accompany different takes. For weak, ambiguous, boundary or inconsistent
evidence explain the failed checks. Keep supported descriptive findings,
withhold correspondence and seek a distinctive shared marker or unaffected
passage. Never retry silently on the suspected difference. Label any
requested fit on the target as exploratory. The screening criteria are
provisional and correlation scores are not probabilities.

## Choose further checks

- For level or polarity, retain unscaled, uninverted evidence. Interpret
  a strong correlation sign only with credible timing. To test a level
  hypothesis use `--match-gain I J FIRST STOP` on an unaffected A interval.
  Check the single B factor and remaining differences on comparable
  support. A fit can conceal changes inside its reference.
- Compare [spectra](spectra.md) with `--spectrum`, a common `--band-hz`
  and `--window-ms`. Check resolution, usable bandwidth and like coverage.
  For [candidates](artifacts.md) use `--events`. Check both anchors,
  scope, competing matches, tolerance and omissions. A missing detection
  can reflect limited search support. A match alone cannot identify cause.

Separate measurements, any saved impressions, possible explanations
(including edits, padding and filtering), contrary evidence and unexamined
regions. Suggest a clean control when it could distinguish alternatives.
Leave mechanism, audibility and preference open without independent evidence.

## Export a view or matched copies

Even without audio delivery, append one requested export to `compare`.
Use fresh paths and give `--view-pair I J` for multiple pairs. Choose
`--basis original` (default), `common_rate` or `aligned` with the corresponding
comparison settings. The `gain_matched` basis applies to plots only.

- For a PNG add `--plot waveform --output NEW.png` or use `spectrogram`.
- For two PCM16 solos add `--excerpts NEW_A.wav NEW_B.wav --excerpt-frames FIRST STOP`.
  Give absolute half-open A frames. Check `export.passage` on both sources
  for actual bounds and lost margins. Both copies share a protective gain
  independent of any numerical fit.

Require `export.status` of `completed` and check the file at `export.output`
or both `output.path` values under `export.renders` before reporting
success. A successful command can return `unavailable`. Give the reason
and withhold that output without substituting another basis.

## Prepare a sighted listening follow-up

First check [presentation](presentation.md). If audio cannot reach the
model, identify the unheard selections and continue requested measurements
and exports separately. Start no automatic preparation, run, reservation
or attempt. If delivery is available, save initial impressions before
diagnostic clues where feasible. Disclose any prior clues and label this
follow-up as prompted.

For sighted listening, use the `listen` array from presentation. Replace
the paths, handle and comparison ID below. Omit `handle` for a new run.
Supply the exact selections and Python comparison arguments used above,
including any additional options. The action repeats the comparison and
checks its identity before rendering. Keep this request and the returned
`comparison` private.

```bash
"${listen[@]}" matched '{
  "handle":"RUN", "comparison_id":"ID",
  "a":{"path":"/path/a.wav","start_frame":48000,"stop_frame":96000,"channels":[2]},
  "b":{"path":"/path/b.wav","start_frame":96000,"stop_frame":144000,"channels":[0]},
  "comparison":{"pairs":[[2,0]],"timing":"align","max_lag_frames":480,
                "reference":[[1,24000,48000],[1,72080,96000]],"events":true},
  "basis":"aligned","excerpt_frames":[57600,62400],"rate_hz":24000
}'
```

Specify `view_pair` for multiple mappings. Choose `original`, `common_rate`
or `aligned`. The two normal-speed solos come from the originals. Check
`passage` for actual source bounds and lost margins. Check `members` by
opaque ID for side, partner and output map. Long copies split into
overlapping pairs on the same timing basis. One protective gain applies
across the batch, independent of any numerical fit. Check applied gain
in `coverage`. If unavailable, report the reason and leave listening open.

Present each item separately under the shared ledger. Save each receipt
and response before proceeding. Require matching judgments for **both**
members of each passage before comparing impressions. Preserve earlier
answers. Report measured, presented, judged, unheard and outstanding
intervals by source and view. Measurements and files grant no listening
credit. On partial delivery [resume](recovery.md) only pending items.
Pass only a neutral question and opaque handle for continuation. The
private association remains with each verified render in the run.
This procedure is sighted. For blind work use [controlled pairs](pairs.md)
with separate controls and isolation.
