# Design

## Context

See the [proposal](proposal.md) and [0.2 cases](../../../../docs/roadmap.md#proposed-release-checks-for-02).
Today [the search](../../../../toolkit/src/audio_investigation/_alignment.py)
uses signed Pearson correlation at integer lags. Disagreement across
thirds vetoes one shift. It cannot measure a rate error. The current
[comparison grid](../../../../toolkit/src/audio_investigation/_comparison_grid.py)
already maps nominal rates exactly, but its paired interval, gain fit,
event lookup, plots and matched crops all assume a constant delay.

## Goals / Non-Goals

Give every consumer the same answer to “Which original samples contributed
here?” Keep estimates, corrections and original evidence independently
inspectable. Bound memory for long recordings and retain standalone use.

Keep one affine relation between the clocks for the entire comparison.
No channel-specific shifts, inferred routing, local time warps, filter
inversion, new listening basis or field calibration. A timing reference
can establish correspondence without identifying a physical clock fault.

## Decisions

### 1. Extend the existing comparison without changing old requests

Use the [public comparison contract](specs/offline-signal-analysis/spec.md)
and existing selection, pair, reference and error handling. A separate
command would duplicate the two-input validation and lose the comparison
identity used for follow-up.

| Python | CLI | Meaning |
| --- | --- | --- |
| `timing_model="integer"` | `--timing-model integer` | Existing default. Keep `lag_frames` exclusive to supplied integer timing. |
| `timing_model="fractional"` | `--timing-model fractional` | One constant sub-frame offset. |
| `timing_model="drift", max_drift_ppm=100` | `--timing-model drift --max-drift-ppm 100` | One offset and a bounded relative rate. Require a finite positive bound below 1,000,000 ppm so all candidate maps increase. |
| `phase_coherence=True` | `--phase-coherence` | Analyze mapped pairs. Share `band_hz` and `window_ms` with requested spectra and spectrograms. Default to the common nominal band and 100 ms. |
| `details=out` | `--details NEW.json` | Stream the full local timing or paired spectral evidence when requested. Use one CLI export per invocation. |
| `plot_comparison(..., basis="corrected")` | `--plot waveform --basis corrected --output NEW.png` | Plot the unscaled correction. Also support spectrograms and the existing numerical `gain_matched` basis. |

Require `timing="estimate"` or `"align"` (`--estimate` or `--align`) and
positive integer `max_lag_frames` for both new models. Reject a drift bound
on another model, nonfinite or contradictory settings, detail without
a diagnostic and ambiguous channel bindings before testing the signal.
Use the existing explicit reference triples or the sole pair as an
exploratory reference. Multiple pairs require one named reference.
Like nominal conversion, every correction needs an explicit request.

Keep the old settings, result shape and identity calculation for old
calls. Give the extended calculation its own method revision. Bind
effective options, references, pair order, method versions and criteria,
excluding destinations and preview choices. Keep `timing.status` for the
estimate. Report `estimated_model` and `applied_model` separately, with
null and a reason when absent. Never encode a fractional model as an
integer lag. Keep `views.aligned` for whole-frame alignment and add
`views.corrected` only for requested advanced correction. No automatic
retry under another model. Preserve the earlier views on valid requests
with insufficient evidence. Use the existing error path for computation,
resource and I/O failures.

#### Recognize a measurement across previews

Keep the comparison ID as provenance for its own result. In [revision
6](../../../../toolkit/src/audio_investigation/_comparison.py) it includes
the event display limit, although the [association search](../../../../toolkit/src/audio_investigation/_comparison_events.py)
uses all detections. Changing `--limit 10` to `--limit 20` can therefore
give the same match two comparison IDs. Keep this behavior for old calls.

For reuse, validate each parent and its selector under its own revision
first. Compare the selected measurements by ordered path-independent
source identities and selections, channel pair, basis, applicable
reference, transforms, maps and support, method revision, effective
measurement settings and selected quantity. For event displacement
include search tolerance, detector settings and both ordered scan IDs
and keys for a match. Keep the actual side, scan and key for a one-sided
result. Ignore top-level and nested scan limits, ranks, preview counts
and destinations. Keep the parent comparison ID and result fingerprint
for provenance only when comparing measurements across results. Reject
conflicting values or statuses for the same measurement. An omitted
example supplies no association to compare.

### 2. Carry one exact timing relation through every consumer

For [alignment](specs/recording-alignment/spec.md), work on the existing
comparison rate R. Unequal rates still require explicit conversion to
the lower nominal rate. Let a and b be target starts, Fa and Fb the
original nominal rates, d the B delay at target row zero in grid frames
and p the signed drift in parts per million.

```text
r = 1 + p / 1,000,000             p = 0 for constant delay
u(k) = d + r k                   B grid row for A row k
A(k) = a + k Fa / R              B(k) = b + u(k) Fb / R
k(u) = (u - d) / r               inverse in grid rows
file B time minus A time = b/Fb - a/Fa + (u(k) - k)/R
```

A positive p adds B frames as A advances. Swapping sources transforms
the intercept to −d/r and the ratio to 1/r. A reference preceding the
selections has negative target-relative coordinates. Re-zeroing the
reference or adjusting the rate a second time would move the target.

Represent the applied intercept and rate as rational numbers, including
the exact ratios of fitted binary64 values when used. Record any
coefficient rounding once. Use rational interval arithmetic, deriving
each block's phase from its absolute index. Round covering bounds outward
and admissible complete cells inward. Report finite precision in the
estimates separately. Exact arithmetic makes the nominal coordinates
reproducible. Clock behavior remains an inference.

Introduce a common map for position, inverse, interval, filter footprint
and paired block reads. Preserve the existing fast integer path. A single
`lag_frames` or a list of independent per-window offsets would mislead
existing callers. Check both reopened selections, pair, settings, method
and the consistency of the stored applied map and derived support before
export. Bind the actual map to the derived view, including its parent.

### 3. Estimate locally and test one model

The following screens are proposed for the first method revision. Report
their values, support, failures and limitations. They are provisional
quality controls with no probability interpretation. Keep the current
integer screens intact. A global integer peak can split halfway between
samples or disappear under drift even on a clean copy.

1. Form a common reference interior on the target origins. Require genuine
   native variation and complete filter support for both references.
   Allow the full declared B lag search and interpolation margins for
   each A window. Report excluded margins. Use adjacent nonoverlapping
   windows of 40 ms rounded to whole rows, shortened for drift to at most
   `floor(0.25 × 1,000,000 / max_drift_ppm)` rows. This caps delay change
   within a window at a quarter frame. Require 128 rows per window. Report
   inadequate support if this is impossible, including a too-wide search
   or too few complete windows. Preserve unexamined tail counts.
2. On each window compare the same A rows to band-limited B at signed
   lags across the full range. Use the interpolation in section 4 on
   both sides with unit rate. A bank of 64 fractional phases and integer correlations
   within each phase gives 1/64-frame spacing. Reuse bounded correlation
   and direct remeasurement of close decisions. Preserve the signed
   score, both supports and center time. Rank absolute scores. A
   three-point parabola at the winning integer alone can miss a competing
   fractional peak.
3. Require a unique interior local maximum with magnitude at least 0.80.
   Reject distinct maxima within 0.05 of the best, a contiguous near-peak
   region wider than one frame, and a competitive search endpoint. Treat
   adjacent tied samples of one narrow summit as one peak, reporting
   its midpoint and width. A gap or a sign reversal separates peaks.
   Never combine distinct periodic placements. Retain up to five leading
   candidates per window with reasons and omitted counts. A flat window
   contributes no measured delay.
4. Fit equal-weight accepted centers with a constant or a line by centered
   least squares. Report used and excluded windows by third of elapsed
   reference time. Require at least two thirds of complete windows
   supported, at least one per third, at least three for a constant and
   six for drift. For drift require at least one second between the first
   and last supported centers. Give ambiguous and weak windows no fit weight.
   Require consistent correlation sign. Veto a boundary maximum of
   magnitude at least 0.80 within 0.05 of the window's best. No removal of
   inconvenient supported windows after fitting.
5. Reject a model if any supported window differs by more than 0.15 frame,
   the predicted lag reaches the search edge over the fitted span, or
   the absolute rate exceeds the declared bound. Check consecutive
   supported windows for a delay jump beyond the allowed rate change
   plus 0.15 frame of scatter. Report RMS and worst deviations, sign,
   span and the earliest conflict. Treat a drift excursion over the span
   smaller than the greater of 0.25 frame and four times RMS scatter as
   unresolved. Retain that observation and suggest a separate fractional
   request if useful. Never apply a zero-rate fallback.
6. Check the fitted lag at the center of **every** ambiguous window
   with best magnitude ≥0.80. Use all searched lag samples within 0.05
   of that best magnitude, including tied and broad regions, before
   limiting the preview. Require at least one with the fitted polarity
   within 0.15 frame of the prediction. Keep the boundary veto above.
   If none qualifies, report the prediction, nearest alternatives,
   scores, sign and source bounds and reject the model as inconsistent.
   A compatible ambiguity remains a gap. It adds no support and cannot
   extend the drift span. Weak or flat windows cannot veto by this rule.

Use the existing `impossible`, `ambiguous`, `unreliable` and `supported`
distinctions. Identify each failed criterion. Report fit sensitivity
by refitting without each temporal third and comparing predictions at
both ends and rates in ppm. Report undefined fits explicitly. Show this
spread, local ambiguity and resolution as uncertainty diagnostics.
Window replication cannot rule out a shared echo or a biased reference.

### 4. Correct only where the samples support it

Apply the supported model to the base grids on explicit alignment.
Keep the existing zero-shift native or converted view. For steady drift
restrict corrected rows to the interval between the first and last
supported reference centers. Mark interpolated gaps and exclude
extrapolation. A constant shift may transfer from a disjoint lead-in
under an explicit stability assumption. Report every transfer and any
reuse of the suspected change. If no target survives, preserve the
estimate and explain the missing application.

Use finite windowed-sinc interpolation with unity DC normalization at
each phase. A concrete starting design is a symmetric Kaiser window
of radius 64 grid frames, beta 9. Use stop edges S on A and S/r on B
where S = min(1, r) × R/2, pass edges at 85% of each stop and cutoff
midway through each transition. This gives both sides the same usable
band in A time and suppresses folding when r exceeds one. Apply only
once per base grid after any required nominal conversion. Linear
interpolation would impose a phase-dependent loss on B alone.

Use actual taps within 64 rows of each evaluation position. Read in
bounded tiles with halos. Report both filters, passbands, delay handling,
and cumulative native support including prior conversion. Center taps
on the requested position with no extra output delay. Require complete
nominal cells and all taps inside permitted bounds. Trim the resulting
overlap without padding or wrap. Keep the sample count, both unmatched
ends and each source's exclusions. Evaluate the clean control on the
same rows and band as the changed case.

### 5. Consume the correction exactly once

Follow the [comparison](specs/recording-comparison/spec.md) and
[plot](specs/signal-visualization/spec.md) contracts.

- **Levels and residuals.** Reuse the paired accumulators with the new
  iterator and maps for each earliest residual extremum. Report per-pair
  similarity separately from reference confidence. Compare like coverage
  or disclose the difference. Fit gain only on complete rows whose
  composed footprints lie inside the named A interval and its mapped B
  interval. Reuse one positive factor for all B pairs. Preserve the
  corrected unscaled parent. After a failed alignment, dependent gain
  and plot requests remain unavailable.
- **Events.** Keep both original scans. For native anchors x and y, use
  A seconds `(x-a)/Fa` and `((y-b)/Fb - d/R)/r`. Compare their difference
  at exact inclusive tolerance. Transform the search endpoints back to
  each native clock before inward rounding, then apply existing detector
  support, complete-event, clipping and mutual uniqueness rules. Report
  signed residual time Δ on A and the predicted and observed B coordinates.
  Retain exact ratios for Δ seconds, Fa × Δ native A frames and
  Fb × r × Δ native B frames (observed minus predicted). These units
  differ even at equal nominal rates when r differs from one. Keep
  association tolerance in A seconds regardless of the reporting unit.
  Keep native frame extents and never detect on the interpolated copy.
  Preserve the existing one-sided examples for non-matches on the
  corrected basis too. Keep the side, scan ID, key, status and available
  reasons. Only a mutual unique match carries both events and a delta.
- **Spectra.** Preserve original `--spectrum` results. A fractional shift
  can leave no simultaneous native boundaries. Drift changes native
  elapsed durations. Report unavailable corrected native deltas where
  equal support cannot be established. Keep corrected cross spectra and
  spectrograms explicitly on the A grid.
- **Plots.** Feed the measurement reader to both panels, including
  `gain_matched` when its parent is corrected. Project B's original bounds
  through the inverse for shading. Report actual model, paired extent,
  unmatched and filter exclusions, and reversible column, peak and
  spectral window maps. Restrict interpretation to the supported band.
  A shifted axis on uncorrected B samples would misstate late positions.
- **Listening.** Limit corrected export to plots. Reject `corrected` in
  the common matched-passage path before resolving or staging either
  member, including through the installed sighted caller. Keep the
  existing rejection of numerical gain matching. Original, common-rate
  and integer-aligned excerpts continue to use original crops, shared
  protective gain and their own verified maps. Never relabel one of
  those copies as a corrected result.

### 6. Measure phase and coherence on a named grid

For interchannel work pass two selections from the same recording,
for example `audio-investigation compare stereo.wav stereo.wav --pair 0 1 --phase-coherence`.
Use corresponding source times when testing phase. A request to compare
channels with a common clock needs no timing fit. Other requests can
compare unscaled original (or explicit common-rate) and applied timing
separately. Label assumed origins, supplied timing, fitted reference,
local timing uncertainty, reuse and transfer in each result. A delay
error of e seconds rotates phase by 360 f e degrees in magnitude at f Hz.
Report the sensitivity where timing is uncertain, and withhold a physical
phase interpretation without credible relative timing.

Use the existing exact bin and window duration conventions. On each
paired grid take complete nonoverlapping periodic Hann windows starting
at the first paired row. Remove each mean before windowing. Use the
natural FFT length with no padding, overlapping tail or shortened final
window. Count the leftover rows. Map the first row, step, count and
window support to both sources. A single FFT supplies no replication.
The existing averaged power spectra discard relative phase.

For coefficients X on A and Y on B accumulate powers and complex cross
products over the same windows, using consistent scaling to avoid
overflow and underflow. At each positive interior frequency compute

```text
C = sum(conj(X) Y)                  P = sum(|X|²)     Q = sum(|Y|²)
coherence = |C|² / (P Q)           phase = arg(C) in degrees, (−180, 180]
```

Average before division. Limit roundoff excursions at unity to 1e−12
and report larger numerical failures. A delayed B has negative phase
modulo a turn. Inversion is half a turn, including at the wrap boundary.
Compare angles by circular distance. Never unwrap to infer absolute delay.

For this revision exclude DC, Nyquist and centers beyond the common
usable passband. Count excitation when bin power exceeds 1e−8 times that
side's strongest positive in-band power for the window and is nonzero.
Use the whole usable passband for this screen, even for narrow queries.
Include all complete windows in P, Q and C so disagreement cannot be
selected away. Require eight distinct jointly excited pairs per bin.
Fingerprint the ordered paired sample arrays without their locations.
An exact repeat counts once toward this minimum. Below eight report
neither quantity. Distinct windows may still be statistically dependent.

#### Check how much the excited windows contribute

Counting windows alone can qualify a result determined by one loud
passage. For each bin use three nonnegative weights per window,
`|X|²`, `|Y|²` and `|X| |Y|`. Summing magnitudes avoids cancellation
when measuring participation. For each weight require both conditions.

- Jointly excited windows supply **at least 90%** of the all-window
  total. A zero total gives no support.
- No single paired-window fingerprint supplies **more than 50%** of
  the jointly excited total. Add all exact repeats for this test.

These are provisional method limits. Compare before rounding. Report
each excited share, counts and reasons in the preview and detail.
Identify any dominant fingerprint's share and first interval on both
sources. If the count passes but a share fails, retain the all-window
coherence only as a diagnostic. Mark both measurements unavailable
and withhold local departure. Never recompute on a favorable subset.
For supported coherence require at least 0.80 to report phase. Preserve
lower measurements. None of these screens supplies a statistical
confidence level.

Keep up to eight distinct fingerprints per bin for the count. For each
weight track a possible majority among jointly excited windows by
cancelling equal weight from different fingerprints as windows arrive.
Verify each candidate's actual share and first location on a bounded
replay, even if phase would be withheld. The same pass can accumulate
local departures pending the final decision. Use consistent scales
across passes and recheck close boundaries before deciding.

#### Report departures on supported bins

An aggregate angle can hide a brief reversal. For bins with supported
phase, revisit the same paired rows in bounded blocks. Among jointly
excited windows report the largest circular distance of the local
cross-product angle from the aggregate, in degrees, and the earliest
such window on both sources. Report examined and excluded counts and
unexamined tails. Keep this diagnostic with the bin in preview and
detail. It supplies neither a standalone single-window phase estimate
nor a coherence value for that window. Withhold it if phase is unavailable.
For stability questions give the observed variation, time resolution
and gaps. Limit agreement to checked windows and stated tolerances.
Leave finer changes and continuous stability unresolved.

### 7. Bound output and protect existing callers

Keep window buffers, lag scores, per-bin accumulators and bounded
examples in memory. Use stable centered sums for the fit and each
third. Replay a private temporary stream of local observations for
residuals and diagnostics. Recompute ambiguous searches or spool their
full near-peak ranges privately. Clean up on every exit. The record count
can grow on disk. A fixed sample of windows would miss intervening jumps.
Report resource failure without shortening the reference or coarsening
the search. No new dependency is needed.

In the summary include counts by status, coverage and at most ten
representative windows or bins per series, identifying omissions. Include
the worst timing disagreement in the summary even if its window is
outside the chronological preview. Retain the full per-window diagnostics
and per-bin values, including nulls and reasons, in requested detail.
Stream typed records through [local output](../../../../toolkit/src/audio_investigation/_details.py)
around both open sources. Preserve the `Comparison` result type after
finishing the detail file so follow-ups still work. Wait for successful
source closure and publication before CLI success. Avoid embedding
unbounded series in the summary or the comparison ID.

### 8. Verify with independent controls

These are proposed acceptance limits for generated checks. They do
not describe measured performance. Generate short lossless fixtures
privately in WSL. Record generator, seed, versions, input hashes,
reference, settings and expected positions separately. Evaluate the
same continuous signal independently at each original time. For a B
row u evaluate its source at (u − d)/r, accounting for the nominal
rates. Use an aperiodic sum of seeded tones spread over 1–16 kHz with
independent phases and ample headroom. Keep the pilot, evaluation
material and edit on different channels. Do not generate truth with
the estimator, interpolator or plotter under test.

| Case | Required outcome |
| --- | --- |
| Constant fractional delay | Check an inverted +0.5-frame copy and a negative non-half-frame offset on a distinct lead-in. Absolute delay error ≤0.05 grid frame. Preserve the sign and original views. Estimation alone changes no pairing. |
| Drift plus edit | Use 12 s at 48 kHz, d = +0.5, p = +50 ppm, search ±64 frames and bound ±100 ppm. Require offset error ≤0.05 frame, rate error ≤0.5 ppm and predicted B position error ≤0.1 frame at 1, 5 and 10 s. Check the inverse on reversed inputs. On a separate band-limited target, corrected RMS residual ≤0.05 times A RMS over the same interior. |
| Extra displacement | At A row 470000 the prescribed B prediction is 470024. Put a marker at B row 470048. Recover the remaining +24 B frames within 0.1 frame, with both originals intact. Use exact prescribed coefficients separately for the [event tolerance boundary](specs/recording-comparison/spec.md#scenario-a-moved-marker-falls-just-inside-tolerance). Fit error must not define that boundary. |
| Refusals | Introduce an 8-frame step halfway through a broadband pilot, reducing the second half's amplitude fivefold on both sides. Require a conflict, preserved local evidence and no correction, dependent gain or PNG. Also distinguish competing periods, inadequate time span, out-of-range rate and insufficient filter support. |
| Ambiguous contradiction | Fit zero fractional delay on matching broadband flanks occupying over two thirds of the windows. Use a short 3 kHz middle passage at 48 kHz with 40 ms interior windows and ±10-frame search. A four-frame shift gives equal magnitude peaks at ±4 and zero correlation at the prediction. Require refusal. With zero shift the peaks at 0 and ±8 admit the fit without contributing support. Keep transition windows separate from these interior checks. |
| Map and filtering | Check exact rational endpoints, outward bounds and filter footprints at a tile seam and with unequal crop origins at 44.1/48 kHz. Require explicit conversion. With a known map, a 0.5 FS peak 2 kHz probe must retain amplitude within 0.001 FS. To isolate the new filter, use r = 1.001 with B at 48 kHz. A 0.5 FS peak 23990 Hz probe above the B stop edge must leave less than 0.0005 FS RMS in the corrected interior. |
| Corrected callers | A half-level reference followed by a loud change outside the mapped fit must yield gain 2 within 0.01 on the clean probe. Compare waveform peaks and spectral cell bounds to independently mapped rows, including a final short hop. Require exact native bounds for fixed coefficients. Check the visible scales and exclusions once. |
| Phase and coherence | Use 64 disjoint 100 ms windows at 48 kHz. Determine qualifying bins independently from the generated samples. For B = −0.5 A on varying broadband noise require coherence within 1e−10 of one and phase within 0.1° of a half turn in those bins. For a 1 kHz line delayed 12 frames amid varying, separated on-bin tones require −90° ±0.1° and the opposite sign after swapping. |
| Brief reversal | Use 64 distinct equal-power 1 kHz windows with varying starting phase. Copy A to B except for inversion in window 41 (one-based). Require aggregate phase 0° and coherence (62/64)² within the tolerances above, plus a 180° departure within 0.1° at [192000, 196800) on both 48 kHz inputs. The unchanged copy gives no departure above 0.1°. |
| Concentrated energy | Use float64 WAV at 48 kHz. In eight 100 ms windows set 1 kHz to 10⁻⁶ FS peak on both sides with relative phases 0°, 45°, …, 315°. In window nine set 1 kHz to 4 × 10⁻⁵ FS peak with opposite polarity and add 2 kHz at 0.5 FS peak on both sides. The 1 kHz power ratio 6.4 × 10⁻⁹ fails excitation. Expect excited shares 8/1608 and diagnostic coherence (1600/1608)² within 10⁻¹⁰. Withhold both measurements and local departure. Remove the 2 kHz line to exercise dominance among excited windows instead. |
| Weak or missing evidence | With independent noise seeds 37 and 91 require median coherence below 0.05 across supported bins in 1–8 kHz and absent phase below the gate. Check an empty band, one complete window, exact repeated windows and the seven/eight distinct-window boundary with balanced weights. No fabricated zero, unity or phase estimate. |

Use an untouched copy alongside the edited case. Inspect all reported
limits and any lost coverage before comparing residuals. Use an
independent calculation for one mapped event near the edge of coverage.
Preserve the existing whole-frame, native spectrum, export and listening
regressions. Add caller checks for option routing and source binding
where lower-level tests cannot catch a swapped reference or wrong view.

## Risks / Trade-offs

- **A pilot drifts differently from a target** → Show local residuals,
  reference reuse and target similarity separately. Leave the cause open.
- **A short lead-in cannot constrain a long drift correction** → Keep
  the estimate visible, label lost coverage and request a reference
  spanning the passage. Constant timing remains a separate choice.
- **Filtering masks a real difference** → Preserve native evidence and
  every unscaled predecessor. Report interpolation bandwidth and check
  the unchanged pair alongside the edited pair.
- **A broad search is expensive** → Make it opt-in and bounded. Process
  phases in tiles and measure resource use on longer generated inputs.
- **Good synthetic performance may not transfer** → Record limitations
  on unfamiliar authorized material separately. Changing a screen after
  inspection requires fresh controls and a recorded method revision.

## Migration Plan

Ship new keyword arguments, CLI options, examples and guidance together.
No checkpoint, ledger or recording migration is needed. Retain old
reports with their own versions and repeat a comparison if its identity
cannot be reproduced. Roll back the optional models, diagnostics and
their callers together, leaving the integer workflow and saved originals
usable. Release and installation decisions remain separate.
