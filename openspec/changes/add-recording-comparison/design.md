# Design

## Context

See the [proposal](proposal.md), [source and comparison rules](../../../docs/architecture.md#source-coordinates-and-comparisons)
and [investigation method](../../../docs/vision.md#investigate-a-cause).
The hard-cut example in the vision shows why a lead-in can change the
interpretation. Its measured ratios belong to that investigation.

The [foundation](../archive/2026-12-12-establish-audio-investigation-foundation/design.md)
already validates both the file and its interpretation. Each `Selection`
owns one source clock. [Signal statistics](../../specs/signal-statistics/spec.md)
compare simultaneous channels within that clock. The [artifact tools](../archive/2026-12-13-add-audio-artifact-analysis/design.md)
operate on one selection, and the [renderer](../archive/2026-12-12-add-native-audio-listening/design.md)
knows how to give several copies the same gain. None establishes which
samples of a second recording correspond to the first.

Use those contracts unchanged. In particular, the [calibration outcome](../../../docs/research/artifact-calibration.md#release-decisions-on-13-december-2026)
leaves general shortlist quality unresolved. The comparison needs the
detector's actual support and full evidence, independent of review order.

## Goals / Non-Goals

**Goals**

- Make a difference reproducible from the two inputs and the reported
  choices. Let an analyst remove one adjustment at a time.
- Make it useful to compare recordings even if only their descriptive
  statistics are comparable. Keep numerical work independent of listening.
- Bound working memory for whole recordings and keep file output opt-in.

**Non-goals**

- No channel discovery by similarity, downmix search, automatic inversion,
  sample reconstruction, global similarity score or bit-identity verdict.
- [Basic alignment](specs/recording-alignment/spec.md) assumes stable
  nominal clocks and one offset in whole comparison frames. A rational
  rate conversion handles different declared rates. It cannot measure or
  repair clock error. Local timing checks can veto a fit only.
- Leave fractional-delay estimation and correction, drift modelling or
  compensation, piecewise or time-varying alignment, phase compensation,
  transfer-function compensation, acoustic path identification and advanced
  causal verification for later work. Retain the existing listening protocol.

## Decisions

### 1. Compare two selections without changing either

Add [public comparison operations](specs/offline-signal-analysis/spec.md)
to `audio_investigation`. Keep `analyze` and the existing commands focused
on a single recording. A synthesized multichannel file would lose separate
clocks, decoder identities and evidence at unmatched ends.

Use `compare(a, b, *, pairs=None, ...)` where both inputs are open
selections. Use `audio-investigation compare A B` with independent
`--a-start-frame`, `--a-stop-frame`, `--a-channels`, `--a-raw-*` and
corresponding B options. Factor the existing input argument helper without
changing unprefixed commands. Pass ordered indices through unchanged.
A pair always names original channel indices, even after reordering.
Require at least one pair, implicit only for two solos. Allow a subset
of channels to remain unpaired. Report any role conflict even for a
deliberate cross-map.

| CLI control | Python choice and meaning |
| --- | --- |
| `--pair I J` (repeatable) | `pairs=[(i, j), ...]`, A first. Reject repeated endpoints before any dictionary conversion. |
| `--estimate` or `--align` with `--max-lag-frames L` | `timing="estimate"` or `"align"`, positive integer `max_lag_frames`. Default `"none"` does neither. |
| `--reference I A0 A1 J B0 B1` | `reference=((i, a0, a1), (j, b0, b1))` for estimation. Absolute half-open bounds at each original rate. |
| `--lag-frames D` | `lag_frames=d` supplies a conditional shift in place of a search, including zero and negative values. |
| `--resample` | `resample=True` permits conversion to the lower clock for unlike rates. Same-rate data pass through. |
| `--match-gain I J FIRST STOP` | `match_gain=(i, j, first, stop)` selects a mapped reference and absolute A source interval on the requested unscaled timing basis. |
| `--spectrum`, `--band-hz LOW HIGH`, `--window-ms M` | `spectrum=True`, optional common `band_hz` and `window_ms` for spectral inspection or a spectrogram. |
| `--events`, `--event-tolerance-ms T`, `--limit K` | `events=True`, optional `event_tolerance_ms` and display `limit` for event evidence. |
| `--plot waveform\|spectrogram --output NEW.png` | `plot_comparison(a, b, result, kind=..., output=..., ...)` |
| `--excerpts NEW_A.wav NEW_B.wav --excerpt-frames FIRST STOP` | `render_comparison(a, b, result, outputs=..., excerpt_frames=..., ...)`, A source bounds and optional shared `--rate-hz`, `--gain`, `--cue-hz`. |

Choose at most one export per call. Select it with `--basis` (default
`original`) and `--view-pair I J` when more than one pair is mapped.
Use `basis` and `view_pair` in Python. Require an explicit pair of excerpt
bounds inside A. Reject invalid or inapplicable settings, booleans as
numbers, non-finite values, contradictory timing choices and impossible
indices before evidence-dependent checks. A valid requested operation
lacking signal support returns a reason. Never fall back to another view.

For example, to check a suspected change in A channel 2 against B channel
0 using an earlier reference on channel 1 of each recording at 48 kHz,
a caller can request

```bash
audio-investigation compare a.wav b.wav \
  --a-start-frame 48000 --a-stop-frame 96000 --a-channels 2 \
  --b-start-frame 96000 --b-stop-frame 144120 --b-channels 0 \
  --pair 2 0 --align --max-lag-frames 480 \
  --reference 1 24000 48000 1 72080 96000 --events
```

The lead-in starts 24000 frames before A's target and 23920 before
B's. A landmark at A frame 36000 and B frame 84120 gives +40 relative
to the lead-in starts and **+120** relative to the target starts. Only
the latter shift belongs on the target.

Return an immutable serialized snapshot with a fresh `summary()` after
close. Reuse `input_fields`, `method_versions` and `strict_json` for two
named inputs, settings, assumptions, support, methods, units, limitations
and findings. Give the comparison a stable identity binding the digests,
interpretations, selections, pair order, references, settings and method
revisions. Keep paths as locators. Each view records its parent, actual
operations and both maps. Keep attempted, accepted and applied adjustments
separate. Pass the original result to follow-ups and check both open
selections against its binding. A mutable summary, pair ordinal or
pathname alone is insufficient.

### 2. Keep the original result beside each adjustment

Use these [comparison views](specs/recording-comparison/spec.md). Keep
all applicable predecessors when producing a later one.

| View | Samples and coverage |
| --- | --- |
| `original` | Native full selections and zero-shift overlap from selection starts. Show both full durations, channel statistics and differences in like quantities. Label unequal coverage. Pointwise measures require equal rates. |
| `common_rate` | Only for explicit conversion of unequal rates. Zero shift on the eligible filtered interior, including conversion losses. |
| `aligned` | Apply an accepted estimate or supplied shift to the unscaled grid. Account for overlap again. Identify which timing assumption was used. |
| `gain_matched` | Multiply B by one positive factor on the selected unscaled parent. Keep exactly its paired support. |

An estimate-only request leaves the comparison at zero shift. If alignment
was requested but unsupported, dependent gain matching and aligned outputs
stay unavailable. A missing conversion or unusable reference leaves the
original comparison intact. Compare each requested pair independently
under the same timing and gain. Retain original measurements on all selected
tracks, including unpaired channels. A derived result can shrink because
of a shorter overlap. Show counts and exclusions. Compare residual
levels across views only on like support or qualify the change in
coverage as an alternative explanation.

Reuse the source-rate statistics reductions for native limits, zeros,
peak, RMS and exact signed mean. Extract the bounded accumulators from
`_statistics` and `_levels`. Calling `analyze` twice would allocate window
and loudness series for unrelated work. For a common grid feed paired
blocks to the scaled power and centred moment reductions. Use the existing
A-minus-B level convention. Report the signed coefficient, and qualify
polarity only for strong correlation at a stated credible timing basis.
Use the strength criterion in section 4. With suspected periodicity,
unresolved timing or weak similarity, retain the number and withhold the
polarity interpretation. Even a strong sign at supplied timing is
conditional on that timing.

Subtract the actual samples A minus B, including means. Accumulate peak,
first signed extremum and RMS from that difference. This preserves a small
difference that subtracting two large powers can lose. Report zero with
no peak location when every sample cancels. Return both nominal source
intervals for a nonzero maximum. Use original samples to locate a defect
before assigning an exact onset to a filtered peak.

For matching gain take the common-grid interval contained in the requested
A reference and require paired coverage throughout. Report any rounding.
Use the same measurements on B at the selected offset. Apply
`g = RMS(A_ref) / RMS(B_ref)` only if both levels are nonzero and the
positive ratio is representable. Report `20 log10(g)`, both reference
levels, and before/after differences there and over the remaining paired
material if any. Flag reuse of the tested region. A single factor retains
balance. Per-channel normalization, signed fits and minimizing the
residual on the suspected fault could erase the difference. Keep this
option numerical, including plots of its effect.

### 3. Carry two exact time maps

Let `a` and `b` be the original selection starts and `Fa` and `Fb` the
recorded rates. Selection starts define elapsed zero only. Do not infer
synchronized capture from metadata. For comparison rate R and delay d,
a row k has nominal source positions

```text
A(k) = a + k Fa/R
B(k) = b + (k+d) Fb/R
B(k)/Fb − A(k)/Fa = b/Fb − a/Fa + d/R
```

A positive d advances B for display and subtraction. Preserve the observed
delay separately from this correction. Use integer arithmetic and rational
steps, store fractions as numerator and denominator, and round only when
reporting covering source bounds. For [i, j) floor the first position and
ceil the end on each side, constrained to that selection. Report the exact
endpoints, rounding and the wider filter footprint separately. Seconds for
a source position always use its own rate. Rounding each hop separately
would accumulate timing error.

For each side find the contiguous valid grid range [u, v) before shifting.
Require the nominal frame interval and the actual filter taps to lie inside
the permitted source bounds. Intersect A's range with [uB−d, vB−d).
Report each side's paired frames, unmatched prefix and suffix, fractional
remainders and filter exclusions. If empty, give both full unpaired extents
and no samples. At different original rates compare elapsed coverage as
rational durations without pairing array rows. Never wrap or pad a shorter
selection to complete the measurement.

For explicit conversion choose R = min(Fa, Fb). Upsampling would increase
the number of possible lags without adding observed bandwidth. Use the
existing odd symmetric Kaiser FIR design from `_processing` with reduced
integer factors up to 4096, passband through 0.9 × R/2, stopband starting
at R/2 and 90 dB design attenuation. Apply the corresponding low-pass to
the lower-rate side too, so both sides exclude the transition band from
claims of faithful reproduction. Record the actual design, ratio, phase
origin, delay on its own clock, trims, zero residual delay and usable
band. Treat an unsupported ratio as unavailable for comparison. No rounded
rate substitutions.

Process tiles with enough neighboring input and a single phase origin per
selection. Trim filter delay once and emit only valid interiors. Derive
filter phases from absolute grid positions even for a negative index in
a lead-in. Resetting at a read boundary could masquerade as an aligned
defect. Conversion cannot recover lost bandwidth. Filter mismatch, edge
loss and sub-frame delay can leave a residual even for the same signal.

### 4. Require evidence for one delay

Use the sole mapped pair over the selections as the default reference
for a requested search. With multiple pairs require an explicit reference.
Check each named channel and interval against its own source. A reference
can be a separately authorized lead-in or a different channel outside the
target selection. Do not include it in target statistics. Express its
bounds on the **target** origins from section 3, with separate valid
filter support confined to the reference. Re-zeroing the reference at
its two starts would transfer the wrong delay to the target.

Report temporal overlap, shared channels, actual support and the assumed
relationship between clocks. Disjoint bounds alone cannot establish
independence or stable clocks. If testing an edit, measure the lead-in and
inspect the retained difference at the edit. If testing interchannel timing,
use a common reference across channels. A separate fit per driver could
remove the relative delay. With only the effect itself as reference,
describe a requested fit as exploratory and keep the unshifted evidence.

For each target report whether the fitted interval or channel changed
and whether the mapped signals still correlate strongly. Flag weak or
undefined target similarity independently of reference quality. A shared
pilot can synchronize unrelated takes. Report residuals under that timing
assumption and avoid interpreting them as isolated defects. Conversely,
a real change can lower similarity. Keep the contrary evidence without
refitting the target.

Check native variation before rate conversion so that filter ripple on
a constant reference never supplies a landmark. Also reject zero variance
on the actual comparison support.

For each integer d in [−L, +L], score the signed Pearson correlation of
the paired reference samples on their **actual** overlap. Rank by absolute
value so an inverted copy can win. Mean centring applies only to this
score and the reported correlation. Unnormalized cross-products favor
longer, louder overlaps. A circular FFT search would wrap unrelated ends
together. Use linear correlation on bounded A blocks with a B halo of L
on either side, retaining counts, sums, squared sums and products by lag.
Use scaled, centred data and guard against cancellation. Recheck close,
degenerate and decision-boundary candidates directly with stable paired
moments. A numerical failure cannot decide a winner.

Use the following initial revision for generated checks. These are
conservative screening choices, with no claimed calibration on field
recordings. Report the actual criteria and method revision. A different
profile needs fresh controls and a recorded revision. Apply the rows in
order for the primary status and retain additional failed checks. Keep
`not_requested` and `supplied` separate from all estimate outcomes.

| Decision | Proposed rule |
| --- | --- |
| Impossible | No lag has at least 64 valid pairs and half the shorter usable reference, or none of those lags has nonzero variance on both sides. Distinguish missing grid, insufficient overlap and flat signals. |
| Unreliable strength | The best eligible absolute correlation is below 0.80. Report the best observation and failed check. |
| Ambiguous | Distinct local maxima within 0.05 of the best absolute score, a tied maximum or a broad peak. Inspect both signs. Report the contiguous interval within 0.05 of the best and reject widths above three grid positions. |
| Unreliable support | A winner touches the search boundary, lacks eligible neighbors for comparison, or fails the consistency check below. Report every applicable warning. |
| Supported | A unique interior peak meets all checks. Only `--align` applies it. A supplied delay bypasses estimation and always carries a caller-assumption label. |

For the consistency check divide the usable A reference into three disjoint
time regions. Repeat the bounded search with the corresponding B halo
for each region, applying the overlap minimum to that region. Require
two informative regions with unique strong interior peaks, the same sign and lags
within one frame of the overall winner. Veto a conflicting informative
region even when the longest or loudest part dominates. Too little support
for replication leaves a single attack unreliable. Record unresolved
regions. These are diagnostics for the fixed offset, never local shifts.

Report candidate lags, signed scores, usable counts, margin to the next
competing peak, near-maximum width, local spread, boundary flags and
omissions. Keep the best and a distinct runner-up visible when available.
The grid spacing 1/R is resolution. It gives no accuracy bound on clock
error, an encoder delay or an incorrect reference. A narrow search can
hide alternative periods. For repetitive content check wider plausible
bounds or a distinctive marker before accepting a correspondence. Do
not widen scope automatically or interpret a stronger echo as the first
arrival.

### 5. Compare the original spectral and event evidence

Run these checks only on request. Reuse the single-recording methods,
with revisions, settings, scope and limitations recorded per source.
Reducing or re-detecting a filtered residual would conflate conversion
effects with observations on the originals.

**Spectra.** Use `spectrum` and `SpectralGrid` on native tracks. Default
to the common Nyquist band and 100 ms periodic Hann windows, half-window
hop and natural FFT. Convert a positive duration once per source to nearest
frames, ties up. Require four frames for an aperture. Reject a requested
band outside either clock. State which bandwidth remains unexamined.
Keep each full selection's findings even if its partner lacks support.

For a paired delta take the same elapsed interval on both originals under
the indicated timing map, reducing inward to shared source boundaries as
in section 6. Reuse full results when identical. Compare band powers
in FS² using `10 log10(PA/PB)` for positive powers, only with equivalent
physical apertures, bin coverage and averaging. Otherwise give both
measurements and the reason for withholding a delta. Compare prominent
lines by Hz and level with the larger main-lobe half-width as the
resolution tolerance. Qualify unresolved, multiple or omitted line
candidates. State support, leakage and the limits of unequal grids.
A comparison of two spectra cannot identify a transfer function.

**Events.** Share the complete scored record stream behind `detect_events`,
before the shortlist. Keep original selection bounds for both scans.
Changing the crop would also change flanks, cell placement and thresholds.
Retain scan IDs, settings, channel, category, event bounds, anchor, context
and limitations. Use revision 1 as installed with no ranking or sensitivity
changes. A default ten-place list can omit the very impulse under review.

Compare each mapped pair and identical category on each distinct timing
basis. Use original anchors p and q. A candidate offset remaining after
the stated shift is

```text
(q − b)/Fb − (p − a)/Fa − d/R       seconds
```

At original timing omit the last term, including for different clocks.
A positive difference means later in B. Use exact time differences and
an inclusive tolerance (initially 1 ms, caller may specify zero). Report
the tolerance separately from detector precision and timing uncertainty.
Keep out-of-overlap and truncated events separate. Check the partner's
search support for the same method before reporting a missing counterpart.
For each eligible anchor consider every partner in tolerance. Only mutual
singletons form a match. Keep all endpoints of competing associations
ambiguous. Nearest-neighbor selection could assign the same hit twice or
invent certainty among repeated attacks. Under an assumed start or
offset, label matches as conditional coincidences.

For long scans use a private temporary index of candidate records keyed
by side, channel, category and integer anchor, with bounded cache and
interval queries in source frames. SQLite already serves local listening
state. Use a separate temporary database with no connection to a run.
Count outcomes on both sides, preserve links to source hits and retain
bounded chronological examples with totals and omissions (default ten).
The display limit affects no pairing decision. Check omitted examples by
source bounds and the parent scan's full detail. No control labels or
held-out recordings enter this workflow.

### 6. Export a view or two listening copies

**[Comparative views](specs/signal-visualization/spec.md).** Use headless
panels for one named pair. Plot original samples on the union of elapsed
time ranges, preserving unmatched tails. For a derived basis feed the
same shifted, filtered or scaled blocks as the measurements to shared
waveform and spectral reductions. Shift B's horizontal origin by −d/R.
Shade unpaired ranges and mark excluded filter edges. Label the timing
assumption, gains and both absolute source origins. Do not stretch two
different durations to fill equal panel widths. Use joint FS limits,
preserve both signed extrema, and share Hz, density and color scales.
Retain per-panel column and spectral window maps, including the last
short hop. Withhold an unsupported paired image and explain why.

**[Matched listening](specs/listening-excerpts/spec.md).** Choose original
elapsed timing, converted zero-shift timing or the supported aligned
timing, including a labelled supplied offset. Use the timing map to
crop the originals directly. Rendering an already resampled analysis array
would filter it twice and break the existing source checks. Match timing
without carrying over the numerical gain fit. Reject `gain_matched` as a
listening basis.

For a requested A frame interval take its intersection with the chosen
paired coverage. Move the start inward to the first instant and the stop
to the last instant falling on both original frame boundaries. With
elapsed time t on A, require `t Fa` and `(t + d/R) Fb` both integral.
At zero shift common instants repeat every `1/gcd(Fa, Fb)` seconds. With
a shift on the lower clock solve for the first common instant using
the same rational steps, then use that spacing. For 44.1 and 48 kHz it
is 147 A frames or 160 B frames. Report both requested and actual spans,
any shortfall and filter edge effects. With no contained interval,
withhold both copies. Never pad a missing counterpart or recenter the
members on their own peaks.

Use two solo selections, normal speed, one chosen output rate (default
the lesser of 24 kHz and both source rates) and the existing shared
rendering and PCM16 headroom checks. Take the intersection of both usable
passbands, disclose any different roll-offs and reject a cue outside that
intersection. Verify equal rendered lengths, content maps, signs, requested
gain and common protective factor. Include both verified render summaries
and the comparison identity and timing choice. Apply `map_position` or
`map_interval` to each actual copy for follow-up. Do not count rounding,
padding or unavailable margins as shared evidence.

### 7. Keep work local and evidence separate

Use block reads and bounded windows throughout. At a fixed pair count,
lag bound L, FFT size, response limit, image dimensions and excerpt length,
retain block buffers, filter history, O(L) score and diagnostic arrays,
per-channel reductions and bounded examples. An FFT tile may grow with
L. Preflight sizes and expose resource failures. Event index disk use can
grow with detections. Preserve the existing decoder storage, statistics
budget and cleanup contracts. Keep intermediate data private outside the
checkout, installation and evidence directories.

For PNGs enter `local_output` outside both `open_audio` contexts. For WAVs
provide a corresponding paired output context. Factor group preparation,
staging and verification from `render_group` so publication can wait for
both source checks, encoding, summary serialization and successful closes.
Use fresh paths and the existing no-replace links with identity-checked
rollback. Two destinations cannot be published atomically together. Roll
back this call's first link on handled second-link failure and never
remove another writer's replacement. Keep stdout empty until commit of
the requested output. Reuse the existing error vocabulary and include the
affected side. Do not turn input, computation or I/O errors into evidence
limitations.

Add a short route in [the dispatcher](../../../skill/SKILL.md) and a
comparison reference alongside the existing specialist guides. Preserve
the direct path for impressions and the concealed procedure for blind
requests. For a numerical question clarify only consequential channel or
time ambiguity. State A/B order, scope, baseline, supported changes and
what remains open. If material differs, timing is unstable or a correction
could remove the effect, return useful original measurements and discuss
what an independent marker, unaffected passage or control could establish.
Keep alternative explanations such as an edit, codec padding or filtering
separate from observations. A control can challenge an explanation without
verifying a mechanism.

For requested listening save the initial impression before exposing
diagnostic clues where feasible. Add a sighted preparation action to
`skill/scripts/listen.py` using the checked comparison and both run
sources. Keep the two items in one batch with distinct opaque identities
and their verified render maps. Use existing reservations, per-item
receipts and recovery. Require both judgments for a comparative listening
answer. If necessary plan shorter matched, overlapping intervals on
the same timing basis and share protective gain across comparable parts.
Preserve pending work and disclose unmatched margins. Store the comparison
association privately. Keep it out of the conversation ledger and any
concealed handoff. The existing shuffled `pairs` action requires separate
controls and isolation. Two prepared WAVs alone confer no blind status.

### 8. Verify the measurements and their use

These are proposed acceptance checks. No recordings have been compared
for this plan. Construct small fixtures outside the checkout with a fixed
seed and a separate key of original frame positions and values. Pack
the PCM directly or evaluate a common time function independently at each
rate. Generate the clean counterpart before injecting a change. Check
digests, changed words and untouched tracks independently. Never derive
expected positions with the alignment, renderer, detector or mapping code
under test.

- **Offset and sign.** Write two 48 kHz streams from a seeded broadband
  sequence using independent indices, leaving headroom for exact integer
  halving. Delay B by 37 frames, invert it and halve its level. Search
  ±100. Require exactly +37, correlation −1 within 1e−10, A minus B
  +6.0206 dB within 0.001 dB and aligned residual RMS 1.5 times A's.
  Reverse the arguments to expose a lag sign or end-trimming error.
  In a separate control add a nonzero DC difference to catch unintended
  centring of the residual. Verify the original with and without
  transformations.
- **Independent timing.** Use the two crops from section 1, adding louder
  decoys outside them and on an unmapped track. Place an independent
  broadband lead-in on channel 1 with +120 delay. Verify an unchanged
  mapped channel, an extra +0.25 FS in B at 108120 and its clean control
  against the [residual example](specs/recording-comparison/spec.md#requirement-localize-the-signed-residual).
  Require the exact paired count, both one-frame intervals and RMS within
  1e−12 FS. In a separate variant move an impulse by 24 more frames.
  Fitting the target would erase that discrepancy. Change B's scale from
  0.5 to 0.25 after the gain reference and verify both level differences.
- **Refusal.** Use a fixed-period sequence spanning several searchable
  cycles and repeated separated broadband bursts with equal competing
  placements. Include a silent or constant reference, independently
  seeded unrelated passages, a unique peak exactly at L and a reference
  whose thirds disagree. Check the specific failure, competing offsets
  where present, absence of an applied shift and retention of original
  results. A supplied shift just past the last usable pair checks empty
  overlap independently of the estimator.
- **Two rates.** Sample a fixed sum of irregularly spaced tones below
  16 kHz independently at 44.1 and 48 kHz with B later by 10 ms. Require
  +441 on the comparison grid. Check the [fractional map](specs/recording-alignment/spec.md#requirement-map-derived-positions-to-both-sources)
  exactly, including the exclusive stop and a marker across a read seam.
  For the 96 to 48 kHz fold control, project the valid interior onto 2 kHz.
  With 0.5 FS probes allow 0.005 FS passband error and less than 0.0005 FS
  folded amplitude on the high-only control. A short crop must expose the
  filter support limit. Use a distinct 1 kHz line to check the native
  band-power difference within 0.01 dB.
- **Events and outputs.** Place detectable impulses on steady flanks,
  including one below a review cutoff, two competing anchors and an
  unmatched tail. Check counts independently of display limit. Trace
  a known marker through a reduced waveform, a spectral cell and decoded
  WAVs. Inspect the two PNGs once for shared scales and missing regions.
  Require the [excerpt positions](specs/listening-excerpts/spec.md#requirement-prepare-corresponding-passages-from-a-comparison)
  exactly for integral maps, a peak within one rendered frame for a
  band-limited pulse and within one PCM16 word of the expected same-rate
  relative scaling. Test replacement of B and a late output conflict.
- **Callers.** Check actual asymmetric raw flags, channels and measured
  results before comparing CLI JSON to Python. Exercise the installed
  skill on a numerical request, an ambiguous pair and a combined request
  with missing delivery. Verify methods and evidence boundaries separately
  from subjective wording. Reuse existing single-source, filtering, plot,
  ledger and retry tests. Add focused protection for cross-source binding,
  timing decisions and propagation through the callers.

## Risks / Trade-offs

- **False precision** → Show support, competing lags and uncertainty.
  A short stable lead-in cannot establish synchrony over an entire take.
- **An adjustment hides the symptom** → Retain original, converted,
  shifted and scaled measurements. Give fit and evaluation bounds and
  review changes outside the fit. Do not rank methods by smallest residual.
- **Conservative screening rejects a useful pair** → Keep alternatives
  and let the caller try a better reference or an explicitly conditional
  offset. Never promote a supplied offset to a measured result.
- **Long searches and dense event scans** → Make expensive comparisons
  opt-in, bound memory and clean temporary indexes. Report insufficient
  resources without shrinking scope.

## Migration Plan

Ship additive toolkit exports, one subcommand and one specialist route.
Update usage and evaluation examples together. Check the editable WSL
install and personal skill from an unrelated directory. No source,
checkpoint, ledger or detector revision migration is needed. Roll back
the new exports, route and command together, retaining prior source files,
run records and independently usable single-recording operations.

## Open Questions

- How often do the initial score and consistency rules decline useful
  offsets or accept a repeated motif on unfamiliar recordings? Record
  examples separately before considering a future method revision.
- How often does inward rounding leave too little listening context for
  short cues at unusual rate pairs? Track lost margins before considering
  a future renderer that supports fractional crop boundaries.
