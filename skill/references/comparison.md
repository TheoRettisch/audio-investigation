# Compare two recordings

For sighted work, identify the question, A and B, their original channel
numbers, and whether times refer to files or crop starts. Clarify only
ambiguities that would change the answer. Preserve the originals. For
measurements or [exports](#export-a-view-or-matched-copies) alone skip
listening preparation, presentation, ledgers and runs.
Keep this procedure and its results outside [concealed listening](pairs.md).

## Measure the originals

Use the installed command from any directory. Each side defaults to the
full file. Prefix [raw and selection options](signal-analysis.md#select-the-evidence) with
`--a-` or `--b-`. Use absolute half-open source frames on each clock.
Repeat `--pair I J` for one-to-one mappings by stored channel number.
Only two solos imply a pair. Check roles, conflicts and unpaired channels.

```bash
~/.venvs/audio-investigation/bin/audio-investigation compare a.wav b.wav \
  --a-start-frame 48000 --a-stop-frame 96000 --a-channels 2 \
  --b-start-frame 96000 --b-stop-frame 144000 --b-channels 0 --pair 2 0
```

[Check both sources](signal-analysis.md#check-the-result-before-combining-it)
in `inputs.a.input` and `inputs.b.input`, then `settings.pairs`. Each
selection starts its own elapsed clock at zero. Keep `views.original`
alongside any requested conversion, timing or gain adjustment.

- `full` includes levels, DC, limits and zeros over each native selection,
  even where the other recording has no counterpart.
- `pairs` compares the shared duration at zero shift when the rates agree.
  The level difference in dB and signed residual in FS are A minus B.
  Trace an extremum to both source intervals. Check paired counts,
  unmatched ends and decoded timing limits. A zero residual alone cannot
  prove bit identity.

## Did an edit move?

Inspect the original landmarks first. At 48 kHz, for the crops above
and an authorized unaffected lead-in, append

```text
--align --max-lag-frames 480 --reference 1 24000 48000 1 72080 96000 --events
```

The reference triples are channel, absolute first frame and exclusive
stop. Search relative to the **target** starts. Positive delay D pairs
A row k with B row k+D. Use one fixed delay for all pairs. Fitting the
cut itself can hide the move. Label a requested target fit exploratory.

| Timing request | What to use |
| --- | --- |
| Search only | `--estimate --max-lag-frames N` searches ±N grid frames and applies nothing. |
| Apply if supported | `--align --max-lag-frames N` needs a supported estimate. Check `timing.applied_lag_frames` before using `views.aligned`. |
| Assume a supplied offset | `--lag-frames D` replaces the search. Keep the result conditional on D. |

If rates differ and a common grid is needed, request `--resample` at
the lower rate. Retain its zero-shift view. Check bandwidth, discarded
filter edges and fractional source positions. A filtered peak can move.

Check `timing.status`, reasons, signed peak score, competing lags and
reference support. The screening criteria are provisional. A best peak
can exist even with weak correlation or tied, boundary or inconsistent
estimates. Withhold an automatic shift and dependent exports in those
cases. Give native levels, durations and both origins. Seek an independent
landmark if it could resolve correspondence. Never refit silently on the
suspected difference. Scores are not probabilities.

For example, A 60000 and B 108144 are 250 and 253 ms into the crops.
The original difference is +144 frames. Suppose the channel 1 lead-in
supports +120 frames (2.5 ms) at one-frame resolution. The corresponding
file times differ by 1.0025 s. If that timing transfers to the target
channels and clocks stay stable, A 60000 predicts B 108120. The observed
B marker is still 24 frames later (0.5 ms).

Check `timing.support` for the fit and `views.aligned.support` for the
targets. Here 47880 frames pair, leaving B [96000, 96120) and A
[95880, 96000) unmatched. Inspect `timing.targets` separately. A common
lead-in can accompany weak target similarity. Keep the move conditional
on the markers corresponding. Neither offset establishes device latency.

## Choose further checks

- For level or polarity, retain unscaled, uninverted evidence. Interpret
  a strong correlation sign only with credible timing. To test a level
  hypothesis use `--match-gain I J FIRST STOP` on an unaffected A interval.
  Check the single B factor and remaining differences on comparable
  support. A fit can conceal changes inside its reference.
- Compare [spectra](spectra.md) with `--spectrum`, a common `--band-hz`
  and `--window-ms`. Check resolution, usable bandwidth and like coverage.
  For [candidates](artifacts.md) use `--events`. In `events.bases` check
  both anchors, scope, competing matches, tolerance and omissions. At
  1 ms tolerance the example impulses are unmatched originally and match
  after alignment despite the 0.5 ms difference. A missing detection can
  reflect limited support. A match alone cannot identify cause.

Separate measurements, any saved impressions, possible explanations
(including edits, padding and filtering), contrary evidence and unexamined
regions. Suggest a clean control when it could distinguish alternatives.
Leave mechanism, audibility and preference open without independent evidence.

## Export a view or matched copies

Even without audio delivery, append one requested export to `compare`.
Use fresh paths and give `--view-pair I J` for multiple pairs. Choose
`--basis original` (default) for the selection starts, `common_rate` for
conversion at zero shift or `aligned` for the applied delay. Only plots
support `gain_matched`, on the numerical fit's timing basis.

- For a PNG add `--plot waveform --output NEW.png` or use `spectrogram`.
- For two PCM16 solos add `--excerpts NEW_A.wav NEW_B.wav --excerpt-frames FIRST STOP`.
  Give absolute half-open A frames. Check `export.passage` on both sources
  for actual bounds and lost margins. Both copies share a protective gain
  independent of any numerical fit.

Match `export.comparison_id`, `basis` and `view_pair` to the request.
For `completed` check the file at `export.output` or both `output.path`
values under `export.renders`. Exit zero can still give an `export.status`
of `unavailable`. Report `export.reason` and the missing output. Never
substitute an unshifted plot, zero delay or another pair.

For a plot inspect both `export.panels`. Original panels include unmatched
ends. Derived panels show paired rows. Map each panel's grid frame k to
`grid_origin_frame + k × source_frames_per_grid_frame` using the returned
ratios. Check reductions and actual source support. The aligned peaks at
250 and 250.5 ms can occupy the same image column. Use the peak records
and original samples for exact positions.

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

Specify `view_pair` for multiple mappings. Require `status` of `completed`
and the intended comparison ID, basis and pair. On `unavailable` report
the reason and leave listening open. On an identity mismatch stop reuse.

Check `comparison.passage` for actual bounds and lost margins. Match
`comparison.members` by ID to the verified side, partner and
[output map](diagnostics.md#map-a-rough-location). Here the two normal-speed
solos cover A [57600, 62400) and B [105720, 110520). Output frame 1200
maps to A 60000 and B 108120. B's marker stays at output frame 1212.
Long copies split into overlapping pairs on that same basis. Check the
common protective gain in `coverage`. It is independent of any numerical fit.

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
