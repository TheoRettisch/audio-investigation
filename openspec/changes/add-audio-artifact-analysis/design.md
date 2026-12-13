# Design

## Context

See the [proposal](proposal.md) and [offline architecture](../../../docs/architecture.md#offline-analysis).
The [foundation](../archive/2026-12-12-establish-audio-investigation-foundation/design.md)
validates the whole file. `Selection._blocks()` supplies checked native
values when available and binary64 linear FS in the requested column order.
`Selection.summary()` keeps the clock, file digest, interpretation and
operations. An open source is checked again on context exit.

The [third increment](../archive/2026-12-13-add-offline-signal-analysis/design.md)
retains exact statistics and loudness data for later export. Its 100 ms
window counts cannot locate a 10 ms gap. The [second increment](../archive/2026-12-12-add-native-audio-listening/design.md)
already maps, filters, renders and accounts for excerpts. Its copies can
cancel a transient or remove a high band. In the [listening trials](../../../docs/research/native-listening.md#what-the-experiments-found),
timing estimates were imprecise and some late cues were missed. These
observations motivate independent localization and controls.

**Planning environment, 13 December 2026.** The existing WSL environment
reports Python 3.14.4, toolkit 0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1 and
Matplotlib 3.11.2. Matplotlib is present locally but absent from
`toolkit/pyproject.toml`. The choices and fixture criteria below are proposed.
No detector performance or listening results were measured for this plan.

## Goals / Non-Goals

**Goals**

- Give a caller enough information to reproduce a shortlist, inspect an
  omitted event and return to the same samples after a prompted pass.
- Make the different precision of a sample, a window, a display cell and
  a perceived time explicit. Keep processing practical for long selections.
- Leave statistics, loudness and native listening usable independently.

**Non-Goals**

- No reconstruction of absent audio, general synchronization protocol,
  trained fault classifier, perceptual score or exhaustive defect guarantee.
- No changes to decoder support, default analysis, presentation policy,
  ledger or checkpoint schema. See the [scope limits](proposal.md#impact).

## Decisions

### 1. Extend access and excerpt selection, separate the methods

Add requirements to [offline-signal-analysis](specs/offline-signal-analysis/spec.md)
for the installed interfaces, outputs and skill. Add the candidate handoff
to [listening-excerpts](specs/listening-excerpts/spec.md), which owns
transform provenance. Receipt, budget, recovery and blind-pass semantics
already apply. Repeating them in new capabilities risks divergent rules.

Keep [artifact candidates](specs/artifact-candidates/spec.md),
[spectral analysis](specs/spectral-analysis/spec.md) and
[visualization](specs/signal-visualization/spec.md) separate. Event
hypotheses depend on context, spectra depend on a time-frequency grid,
and display reduction has different accuracy guarantees from either.
Extending `signal-statistics` with these would conflate exact counts
and conditional interpretations. Adding automatic work to `analyze`
would change the cost and meaning of an existing request. Preserve its
summary, `Analysis.write_details`, exact rank budget and no-scratch rule.

Proposed public operations take an open selection. Use the existing
`_cli._input_options`, `RawPCM`, `open_audio` and `source.select` once.
Translate CLI option names to Python keywords using underscores.

| Python operation | CLI after `audio-investigation` | Additional controls |
| --- | --- | --- |
| `detect_events(view, ...)` | `events PATH` | `--limit`, `--transient-db`, `--drop-db`, `--min-gap-frames`, `--repeat-frames` (one or more lengths), `--counter-channel`, `--details` |
| `spectrum(view, ...)` | `spectrum PATH` | Grid options below, `--fundamental-hz`, `--test-alias-hz`, `--details` |
| `plot(view, kind=..., output=...)` | `plot PATH --kind waveform\|spectrogram --output NEW.png` | Same grid options for spectrograms only |
| `candidate_selection(source, binding, ...)` | Supply the checked interval and solo to existing `render` | Source-frame margins, also used by the skill's private preparation action |

Check all explicit options before short-input shortcuts. Require positive
integer lengths and limits, finite positive margins in dB, nonnegative
integer context lengths and distinct supported repeat lengths. Reject
booleans as numbers and options inapplicable to the selected operation.
Use the existing error vocabulary and exit behavior.

Return a compact `summary()` usable after close, with `input` from
`Selection.summary()`, durations, method and software versions, settings,
effective support by channel and method, findings, limitations and any
completed output path. Keep units in names or attached to values. Use
strict finite JSON and null with a reason for missing numbers, including
logarithmic zero. Distinguish no hits, unsupported evidence, insufficient
context, unrequested checks and omitted detail. Use integer frame
coordinates until display. Never derive positions from rounded seconds.

### 2. Find local changes, then inspect the samples

Use bounded reads at the native clock. Maintain the absolute cursor,
previous sample, unfinished runs, lag history and overlapping context
across reads. Evaluate each potential anchor once when its right context
arrives. Flush at the selection stop. Never insert zeros at a crop or
read boundary. A difference at frame f uses f−1 and f and is undefined
at the first selected frame. A limited edge may support a one-sided
observation. Mark which flank is missing and withhold tests requiring
both. Record the eligible anchor range and support rule for each search.

Start with the following **provisional screening settings**. Convert
durations once with nearest-frame rounding, ties up, minimum one. Report
actual frame lengths. Tune using the controls in section 7 and version any
changes. A single global amplitude cutoff would privilege loud passages
and miss quiet anomalies. More complex prediction residuals, such as
[Essentia's click detector](https://essentia.upf.edu/reference/std_ClickDetector.html),
are an alternative if local differences underperform on tonal material.
The initial method favors inspectable evidence and no new DSP dependency.

- **Impulses and steps.** Compare signed first differences and deviation
  from neighboring samples to a robust scale from nearby absolute
  differences. Start with the median in flanking 20 ms windows outside
  a 1 ms guard, floored by one source code step for integer data or a
  reported small positive FS reference for floating data. Start 18 dB
  above that scale. Retain both the actual baseline and the floor used for
  thresholding. Combine a large jump and prompt return into one excursion.
  A single changed sample at f occupies [f, f+1), excluding the return
  edge. A sustained offset puts the anchor at the first changed sample.
  Split at a resolved return to baseline. Keep opposite channels separate.
- **Gaps and attenuation.** Track maximal zero runs exactly, initially
  screening lengths of at least 1 ms. Require sustained activity on
  both sides for an interruption. Isolated impulses separated by zeros
  give no such baseline. Separately compare 1 ms RMS cells with the
  median cell RMS on each side, initially requiring at least 20 dB below the
  quieter active flank for two cells. Join contiguous low cells, refine
  boundaries locally and report the uncertainty of mixed cells. Measure
  attenuation on interior cells. Use 20 log10 of the RMS ratio for nonzero
  levels. Keep an exact zero run as such, even when energy also falls.
- **Bursts and ringing.** Look for short increases in the same energy
  envelope above both flanks. Use the spectral kernel on roughly 5 ms
  windows at 1 ms hops around an attack. Look for a narrow line above
  nearby bins at a consistent frequency over several windows, with a
  falling envelope (initially at least 6 dB over 10 ms). Report support,
  frequency tolerance and level change. A sustained tone, a broadband
  rise alone or a single spectral slice gives insufficient decay evidence.
  Compare against the pre-attack region. A ringing candidate may coexist
  with an impulse and may be intentional.

For every reportable event include a scan binding, stable key within the
scan, category, source index and known role, absolute [start, stop),
anchor, measurement support, units, threshold and baseline, score
components, edge flags and localization limits. Distinguish a measured
one-sample change from the inferred extent of the sound. Retain corroborating
features of one excursion together. Group only within one channel and a
documented time tolerance. Do not count every derivative crossing as a click.

**Ranking.** Use a deterministic review order. Put ambiguous recurring
patterns and incomplete context last. For complete candidates start with
counter departures, exact gaps, isolated repeats, abrupt changes, level
drops, ringing and bursts in that order. This preference for verifiable
boundaries can hide lower-ranked families. Include counts even for families
missing from the shortlist. Within a class prioritize strength above its
criterion (e.g. excess dB for a jump, excess duration for zero runs,
verified length for repeats). Break ties by earlier onset, lower source
index and a stable event key. Return a global top K (initially 10),
counts by channel and class and total omitted. Keep
all scored candidates in requested detail with the same sort fields.
A bounded heap avoids stopping at the first K or holding the full list.
Scores express search priority only. Expose the thresholds so a missed
cue can be rechecked over a narrower interval or at different sensitivity.

### 3. Separate sequence equality from inferred loss

Compare a channel against itself at each declared positive lag D
(initially 64, 128 and 256 frames). A run of D equalities supports adjacent
blocks [f−D, f) and [f, f+D), even when f is off the read grid. Compare
native signed words or stored float bit patterns directly. MP3 permits
only explicitly labelled decoded-value equality. Retain the two witnesses,
and group extended periodic matches instead of emitting every possible
offset. Flag low diversity, silence, sustained repetition and clipped
runs as ambiguous. Report searched lengths and unavailable comparisons.
This bounded search cannot rule out arbitrary repeats or near matches.
A rounded signal comparison or hash match alone could lose a one-bit
difference.

Ordinary adjacent samples cannot tell deletion from an edit, a natural
attack or a phase change. Allow one **explicitly declared** selected
integer PCM counter channel. Exclude it from audio heuristics and identify
that scope separately. For this check the caller asserts unit increments
and no reset or wrap. Compare adjacent native words in widened arithmetic.
For a jump from 100 at f−1 to 104 at f report the observed pair, [f−1, f+1),
join f and the conditional missing value range 101–103. Duplicates,
backward steps and observed wrap violate the progression. Report the
mismatch and withhold a loss count across such a boundary. Reject
unsupported counter declarations. Never extrapolate loss at the ends,
infer counter semantics from a ramp, or assert that a companion track lost
the same samples. Defer comparison to a separate recording or timing log.

### 4. Share one spectral grid

Use one per-channel iterator of real, one-sided short-time spectra for
measurement, decay checks and spectrograms. A plotting library's automatic
spectrogram defaults could place times, remove DC or scale power differently.
Use NumPy or SciPy with explicit conventions. See the SciPy
[spectral analysis guide](https://docs.scipy.org/doc/scipy/tutorial/signal.html#spectral-analysis)
and [periodogram normalization](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.periodogram.html).

- At source rate R, start with a periodic Hann of L frames (100 ms
  rounded as above, capped at the selection length), hop H of half L
  rounded down and FFT size M = L. Require L ≥ 4, 1 ≤ H ≤ L and M ≥ L.
  No detrending. If even the default lacks support, explain why. Honor
  an explicit long window by reporting insufficient duration. Support
  `--window hann|boxcar`, `--window-frames`, `--hop-frames`, `--fft-frames`
  and `--band-hz LOW HIGH` with 0 ≤ LOW < HIGH ≤ R/2. Include bin centers
  in the closed band and report a band with no bins as unsupported.
- Use complete slices [a+jH, a+jH+L) inside [a, b). If needed, add one
  final complete slice ending at b. Report the shorter final hop and
  extra overlap, count each slice once in the mean and warn about greater
  weight near that end. Describe the time center as start + L/2 on the
  interval grid and retain integer bounds. Disclose taper attenuation
  near edges, including the zero first Hann coefficient. Check endpoints
  with the waveform. Zero padding for the FFT adds no observed frames.
- Report window duration, hop, overlap, FFT padding, spacing R/M, equivalent
  noise bandwidth and main-lobe width. A 100 ms Hann has 10 Hz native
  spacing, 15 Hz equivalent noise bandwidth and about 40 Hz between first
  nulls. Use longer stationary support to separate lines, shorter windows
  for attacks, and repeat at another aperture when leakage matters. Padding
  gives denser samples of the same lobe. A rectangle suits coherent tones
  and direct energy checks but can leak badly off-grid.

For window w and unnormalized DFT X of the windowed data, let g be 1
at DC and at Nyquist for even M, otherwise 2. The final odd-M bin has a
negative-frequency partner. Use bin frequency kR/M and the following
conventions over each slice.

| Quantity | Definition and interpretation |
| --- | --- |
| Line peak, FS | g × abs(X[k]) / sum(w), coherent isolated sinusoid estimate |
| Density, FS²/Hz | g × abs(X[k])² / (R × sum(w²)) |
| Equivalent noise bandwidth, Hz | R × sum(w²) / sum(w)² |
| Level | 20 log10 of line peak relative to 1 FS, 10 log10 of density relative to 1 FS²/Hz |

Average densities in linear units. Derive the aggregate line estimate
from the root mean square of slice peak estimates. Report its support
and distinguish a brief line from a sustained one. Integrating all bins
with width R/M gives window-weighted mean square. It need not equal a
whole-file RMS squared. Use scaling that avoids intermediate overflow
or spurious zero power. Fail explicitly on unrepresentable results.

**Lines and background.** Find separated local maxima in the aggregate,
measuring prominence relative to surrounding density outside the main
lobe. Track per-bin support counts for prominent slices. Report a bounded
list with actual thresholds, persistence, peak estimates and resolution
limits. For a floor estimate use the median of the time-averaged densities
in the requested band outside DC and resolved peak neighborhoods. Start
with at least eight distinct native-grid bins after exclusions. Avoid
counting interpolated bins toward this minimum. Record the mask rule,
bin counts and excluded ranges in local detail. Explain that this is a
descriptive background statistic affected by programme energy and
leakage. Give an insufficient-support reason when appropriate.

With a finite positive `--fundamental-hz` within Nyquist, associate
resolved peaks with integer multiples. Use measured bin offsets and a
reported tolerance based on the window (initially half the first-null
width). Flag overlapping or non-unique assignments. Keep unrelated lines
visible. A persistent unmatched line merits a check for interference.
Compare quiet sections and window choices before attributing it to hum,
a clock or nonlinear distortion.

For `--test-alias-hz` require a finite hypothesized frequency F above R/2.
Predict the [folded frequency](https://www.analog.com/en/resources/design-notes/foldedfrequency-calculator.html)
as abs(((F + R/2) mod R) − R/2). Check the observed line list before
limiting it, stating the tolerance, support and whether the target was even
in the examined band. A real in-band tone and multiple folds can fit the
same samples. Keep missing evidence separate from a measured mismatch.
Do not use a listening conversion to diagnose aliasing in the original.

### 5. Reduce only for display and publish locally

Propose declaring unpinned Matplotlib with the toolkit to make plots
available on a standard installation. Import the headless Agg canvas
only for plots. This avoids a GUI session or server and keeps the other
commands independent of figure setup. Use private temporary cache space
per the WSL environment. Reject unsupported dimensions before allocating.
An interactive viewer would introduce lifecycle and deployment work
outside this increment.

Use separate aligned panels in selection order, with absolute source
seconds, source indices, known roles, units and a source identifier.
Retain full provenance, applied settings, pixel grouping and output
identity in the JSON result. Use identical limits across channels.
For very short crops show frame ticks or a precise absolute origin
with readable offsets. Provide these two reductions.

- **Waveform.** For N frames and P usable columns choose at most N groups.
  With G groups, group i spans offsets floor(iN/G) through floor((i+1)N/G)
  exclusive. Plot signed min and max for every group on one linear FS scale,
  including overs. At one frame per group show the actual samples. Even
  the short tail and a single-frame view have valid bounds.
- **Spectrogram.** Use the same slices and densities as section 4. Group
  neighboring slice centers and frequency bins only if necessary. Preserve
  the maximum linear density per cell to expose brief narrow events. Give
  each cell's contributing indices, support rule and reduction factors.
  Use actual center spacing including a shortened final hop. Label Hz and
  dB relative to 1 FS²/Hz with a common color bar and reported limits.
  Apply the display floor only to color mapping. State the overlap and
  edge taper. With no complete slice report the limitation and publish no
  spectrogram. Peak aggregation biases an overview upward. Inspect the
  unreduced measurements for floor estimates and close calls.

**Storage and lifetime.** At fixed channel count C, bound the scan by the
read block, per-channel context and lag history, pending local features
and K retained candidates. A spectrum needs window overlap and O(C × M)
running arrays. Keep the plot raster bounded by its pixel dimensions
and panels. Process one slice or bounded batch at a time. Avoid collecting
the full time-frequency matrix, per-sample decisions, or masks and lists
that grow with duration. Stream requested full detail, including event
scores or per-slice bins, to a new file. Cost and file size still grow
with the number of slices. Warn before a large export. Existing full-file
validation and temporary decoder space remain.

Use a shared staged output context for new local files. For example, enter
`with local_output(path) as out` outside the source context and pass
`details=out` to a scan or `output=out` to a plot. Omit it for summary-only
work. Stream a strict JSON record array with its final summary, or finish
one PNG. On a no-image result discard the stage. Serialize the CLI summary
before publishing. Treat success as final only after source verification,
flush, close and atomic no-replace publication. Reuse the protections in
`_details.py` for races, aliases and failed writes. Clean up unfinished
stages, leaving a successfully published file intact if only temporary
link cleanup fails. The existing post-close statistics writer stays usable.
This avoids buffering unbounded detail or reopening a possibly changed
file after close.

### 6. Hand a chosen candidate to existing listening preparation

A selection returned by `candidate_selection` must be safe to give to
`render` or `render_group` without translating seconds or channel positions
by hand. Use a compact binding consisting of the parent input summary,
method and scan identifier and one candidate record carrying that identifier.
Derive the identifier from the source interpretation, analyzed selection
and method settings excluding the shortlist limit. Use a stable per-scan
event key including source index, class and bounds. Keep one copy of shared
metadata per result. An ordinal from a different scan could select the
wrong event.

Rebuild the original selection from the already open source, compare the
digest, raw description, rate, layout, precision, extent, timeline,
wrapper and decoder information, and check association, indices and
bounds. Resolve paths consistently with `Run.source`. Reject mismatches
before any render. Given analyzed [a, b), event [p, q) and nonnegative
requested margins u and v, select [max(a, p−u), min(b, q+v)) on the source
index alone. Keep the event, requested and actual margins and any shortfall
alongside the selection. Reanalyze a wider region if more context is
authorized. Avoid silently widening a user-limited request.

Extend `skill/scripts/listen.py` preparation with an optional candidate
binding and margins. Reuse `run.source` and the checked selector in place
of manual bounds, disallow conflicting selections or mixes, mark the
condition prompted, then use the existing window planner, group gain,
opaque IDs, `Run.add` and verification. Return the item-to-event
intersections and actual excerpt bounds to the sighted coordinator.
Keep the binding with the private analysis result if needed for review.
Preserve the existing saved render maps, judgments and pending items.
Do not put ranks, labels or diagnostics into a blind handoff or ledger.

Use `map_position` and `map_interval` on the verified render. Retain
fractional positions, outward rounding, compensated delay, filter support
and padding exclusions. A marker at 60000 in [48000, 72000) with 48 kHz
input, 24 kHz output, quarter speed and 2400 leading output frames moves
to 2400 + 2 × 12000 = 26400. Perceived timing remains a search hint.
Try overlap to keep a cue away from the end of at least one copy where
practical. A split or a replay changes cost, never the event count.

For a high-band question, inspect the original spectrum first in a
targeted investigation. Preserve an unprompted pass first if requested.
Keep a normal-speed unshifted reference. Select `cue_hz`, `band_hz`,
`shift_hz`, speed and output rate using the existing renderer's transition
and passband checks. Verify the encoded interior, inspect an out-of-band
control under the same gain, and check source edge flags. At speed s
the output frequency is s × (source Hz + shift Hz). An ordinary 24 kHz
copy cannot answer a 17 kHz question directly. A shift by −15 kHz moves
the cue to 2 kHz, then half speed produces 1 kHz. A lower file rate
alone does not lower pitch. A failed control, inadequate passband or
cue confined to a filter edge limits interpretation.

**Skill guidance.** Keep `skill/SKILL.md` small. Add relative references
`references/artifacts.md` and `references/spectra.md` with installed
examples, selection criteria, controls and failure cases. Link from
`signal-analysis.md` and `diagnostics.md`. Keep time conversion,
presentation and recovery instructions in their existing homes.

| Question | Route and interpretation |
| --- | --- |
| “What do you hear?” | Use presentation alone. Save an initial answer before exposing clues when practical. |
| “Where is the click?” | Search the original solo around the hint, include nearby and independently chosen unflagged material, check the sample bounds, then offer a contextual or slowed pass. Inspect threshold and truncation when nothing ranks. |
| “Is this a dropout?” | Distinguish missing delivery, recorded zeros, reduced energy and counter discontinuity. Compare both flanks and other requested channels. Retain fades and intentional silence as alternatives. |
| “Is that a high whine?” | Check the original line, bandwidth, local floor, harmonics, folding hypothesis and persistence. Use a targeted shift with controls if listening helps. |
| “Show me the tail.” | Choose waveform for edges or spectrogram for evolving lines. Use a temporary external path unless retention is requested. Give the requested view and its limits. |

Report measurements on the source, detector interpretations, attributable
judgments, hypotheses and unresolved alternatives in proportion to the
question. If the presentation path is unavailable, state what remains
unheard before any attempt and continue useful file work. If receipt is
missing after dispatch, follow the existing accounting and recovery rules.
Leave checkpoints untouched for analysis alone. In a sighted run use
`Run.examined` only after `Run.verify` confirms a matching source,
interpretation, channel contributions and contained measured interval.
A chart, a full validation pass or an analyzed solo cannot fill a listening
gap or credit another view. Keep all clues out of concealed work.

### 7. Verify the evidence and the caller independently

Use small generated inputs in private temporary directories. Retain known
positions, amplitudes, rates and seeds independently of detector output.
Use the scenarios as representative oracles. Proposed checks follow.

- **Search.** Start with the 48 kHz reordered impulse pair and a version
  without markers. Exercise the persistent step, 480-frame mute versus
  40 dB reduction, decaying 3 kHz tail and a seeded 5 ms noise burst.
  Check source signs, exact isolated anchors and runs, approximate
  boundaries at the specified tolerances and high versus low ranking
  at equal background. Move a read seam through an event and compare
  with an uninterrupted scan. Crop just inside and just outside it.
- **Specificity and misses.** Use silence, steady tones, a smooth
  fade, modest seeded noise and deliberately sharp legitimate attacks.
  Match findings to independent marks by channel, family and stated
  timing tolerance, one to one. Record missed marks, extra or duplicate
  candidates, localization error and ranking omissions separately.
  Expect no isolated impulse or two-sided dropout on the steady controls.
  Qualify ambiguous attacks even if flagged. Put an excursion below a
  raised criterion and verify that a known mark can be missed. Check a
  fresh seed after tuning. For comparisons of settings and shortlist
  policies follow the [calibration protocol](../../../docs/research/artifact-calibration.md).
  Hold out entire recordings before tuning. A new seed on the same
  background checks repeatability within that background only.
- **Sequences.** Use independently packed signed words and an off-grid
  block copy. Change one low bit. Check the explicit counter skip, reset
  and absent expectation. Extend existing compressed fixture checks only
  for propagation of decoder bounds and equality limits.
- **Spectra.** Use the analytic on-bin levels, DC plus Nyquist endpoints,
  two-stage tone and 4× padding in the scenarios. Check the last positive
  odd-length bin separately if its weight could be mishandled. On
  well-conditioned binary64 fixtures allow 1e−9 FS in line peak and
  1e−9 FS² in integrated power. Check the floor shift against 10 log10(4)
  within 0.05 dB and the broadband level against known noise variance
  using a fixed seed and multiple windows. Use a strong off-bin line,
  a near-unresolved pair, a harmonic series with a separate interferer
  and a matched alias null. Check persistence and support independent
  of peak order.
- **Views.** Drive both reductions with a one-frame spike near the end
  and a localized high-band burst. Check extrema, source intervals,
  frequency bins, scale and color limits against fixture values. Read
  actual PNG dimensions and inspect one full and cropped pair for
  legibility. Avoid pixel snapshots tied to fonts or library versions.
- **Caller.** Extend `test_cli.py` for new option bindings, selection
  decoys, publication failures and Python agreement. Exercise the actual
  `listen.prepare` route with the detected marker. Decode the WAV and
  check peak placement within one output frame before applying the inverse
  map. Use a localized 17 kHz burst of known duration and an otherwise
  matched 13 kHz control. Independently project the encoded interior at
  1 kHz after translation and half speed. Target 0.5 FS ±1% at unity gain
  and <0.0005 FS on the control. Check envelope placement against source
  edges allowing the declared filter radius and one output frame.
  Existing `test_render.py` already covers filter images, resampling
  and padding. Existing recovery, budget and presentation tests own
  settlement, matching and overlap. Check the new binding and propagation
  without repeating those matrices.
- **Installed skill.** Follow [installed evaluation](../../../docs/listening-evaluation.md)
  from an unrelated directory. Inspect actual choices and reported scopes
  on fresh material, including an unavailable presentation path, prior
  clues and a saved first impression. Verify actual audio receipt
  separately when available.
  For a suspected late event try placing its center 0.75 s into a
  prompted copy when the selection permits. Check the rendered position
  after speed changes and padding. Use the [placement study](../../../docs/listening-evaluation.md#compare-event-positions)
  to compare equal-duration crops and vary the remaining context.
  Record unavailable live checks as outstanding. Keep private observations
  outside this checkout. No prescribed subjective wording or scores.

## Risks / Trade-offs

- **Signal-dependent sensitivity** → Publish criteria and support, retain
  ambiguous hits, sample unflagged regions and use matched controls.
- **Overprecise interpretation** → Preserve the original values, estimated
  bounds, grid and display limits. A counter can itself be corrupt.
- **Long or dense selections** → Limit summaries, stream optional detail
  and profile fixed settings over increasing durations. Refuse unworkable
  allocations explicitly. Short crops still incur full input validation.
- **Cueing and filter artifacts** → Preserve the initial judgment,
  isolate hidden material, compare controls and distinguish delivery
  problems from missing signal.

## Migration Plan

Add the operations, dependency, CLI and skill references together. Refresh
the editable WSL install and verify from a temporary directory without
a display or project. No change to stored listening state or existing
result formats is required. Roll back the new routing, operations and
dependency declaration together. Keep user exports and existing runs intact.

## Open Questions

- Which changes improve recall on unfamiliar recordings at comparable
  review cost, especially around legitimate attacks? Retain the proposed
  settings until [held-out evaluation](../../../docs/open-questions.md#artifact-analysis)
  supports a versioned change.
- Does an earlier position or more context after the event reduce misses
  on each verified presentation path? Keep the [live checks](../../../docs/open-questions.md#native-listening)
  open for unverified conditions. Both studies can continue beyond 0.1.
