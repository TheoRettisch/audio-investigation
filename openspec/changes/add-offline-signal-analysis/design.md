# Design

## Context

See the [proposal](proposal.md), [offline architecture](../../../docs/architecture.md#offline-analysis)
and [confirmed decisions](../../../docs/decisions.md#product-and-ownership).
The [foundation](../archive/2026-12-12-establish-audio-investigation-foundation/design.md)
already validates the entire file, even for a crop. It can read a checked
window or describe it without allocating samples. The
[listening increment](../archive/2026-12-12-add-native-audio-listening/design.md)
can mix, filter, attenuate and quantize that window. Its peak check protects
the copy. It cannot answer how large the original samples were.

The choices below define the step 3 plan. The only audio found in this
checkout was a three-second 48 kHz PCM16 stereo WAV with unknown roles
(metadata inspection only). The [listening research](../../../docs/research/native-listening.md)
discusses 16/24 kHz copies. The [architecture](../../../docs/architecture.md#timing-and-reference-choices)
describes a 48 kHz graph with five driver feeds and possible microphone
and reference channels. Those feeds need not form a programme. This is
limited evidence of use cases. It establishes neither a distribution of
future inputs nor a right to inspect project recordings.

**Feasibility environment, 12 December 2026.** Ubuntu 26.04 on x86-64
WSL2 (Linux 6.18.58.1, i3-12300, about 7.7 GiB RAM). The existing
`~/.venvs/audio-investigation` had Python 3.14.4, audio-investigation
0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0, libsndfile
1.2.2, zstandard 0.26.0 and pyloudnorm 0.2.0. Host FFmpeg
8.0.1-3ubuntu2 provided `ebur128`. Temporary probes in a private directory
under `/tmp` used generated signals and arrays with OpenBLAS and OpenMP
thread counts set to one. No audio presentation or project qualification
was involved.

## Goals / Non-Goals

**Goals**

- Keep a measurement bound to one interpretation of the supplied bytes.
  Make independent Python use, CLI output and the skill's answer agree on
  what was measured, including what a particular metric left out.
- Scan long selections without holding the recording in RAM. Keep the
  summary proportional to channel count. Budget the retained result
  separately for exact statistics and later detail export.
- Let a user distinguish a valid zero, a missing basis for a measurement
  and a failed analysis before drawing a conclusion.

**Non-Goals**

- No transformed listening inputs, event locations, dropout diagnosis,
  detailed spectra, plots, delay search, recording comparisons or DSP design.
- No true-peak meter, compliance certificate, acoustic calibration, SPL,
  perceptual threshold, new persistence service or listening-state format.

## Decisions

### 1. One selection in, one independent result out

Follow [offline signal analysis](specs/offline-signal-analysis/spec.md).
Export `analyze(selection, *, quiet_dbfs=None, loudness_weights=None)`
from `audio_investigation`. Accept the same open selection as `render`.
An unlabelled array would lose
the original word width, source coordinates, roles and decoder restrictions.

```python
from audio_investigation import analyze, open_audio

with open_audio("capture.wav") as source:
    window = source.select(48000, 76800, channels=[2, 0])
    result = analyze(window, quiet_dbfs=-60)

summary = result.summary()
```

```bash
audio-investigation analyze capture.wav --start-frame 48000 --stop-frame 76800 \
  --channels 2,0 --quiet-dbfs -60
```

Use `source.select()` for the whole recording. Reuse `_cli._input_options`,
`RawPCM`, `open_audio` and `source.select` unchanged. The command binds
arguments, calls the public operations and serializes once after the
context closes. Extending `inspect` with implicit analysis would change
the established summary and cost of a metadata request.

Read blocks using the selection's existing value conversion and column
mapping. Factor a private block iterator into `_selection.py` so one read
can supply native words and FS values without reimplementing scaling or
opening the file twice. Preserve checks for source changes, short reads
and non-finite data. Bound reads by stored channel count. Accumulate
across blocks, carrying partial windows, filter state and overlap from
the selection start. A decoder block edge has no measurement meaning.

Keep scalar accumulators per channel and reference pair. The result owns
compact, chronological window and block statistics until released. No
samples, decoder handles or scratch files survive source close. See the
[resource model](#retained-statistics-and-working-memory) for the practical
costs and the choice against automatic spill.

### 2. State the level convention before interpreting limits

Use [signal statistics](specs/signal-statistics/spec.md). All unweighted
reductions operate on the selected source grid, including tails, DC,
zeros and samples beyond unity. Keep each channel separate. A mean mix
can cancel an inverted channel, and averaging dB values loses the power
and weighting information needed to combine levels.

| Quantity | Definition and interpretation |
| --- | --- |
| Sample peak | Maximum absolute FS value. No reconstruction between samples. |
| RMS and DC | Square root of mean square, and signed mean in FS. A constant has RMS equal to its magnitude. An offset on a short crop can simply reflect the waveform phase. |
| dBFS | `20 log10(A / 1 FS)` for positive peak or RMS. Unity constant magnitude is 0 dBFS. A unity-peak sine reads roughly −3.01 dBFS RMS. A sine-referenced convention would move RMS by about 3.01 dB. |
| Signed PCM | FS is the signed word divided by `2^(B−1)`. Count lower and upper rail hits on exact native words at B bits, including FLAC and packed raw PCM. The positive rail is one code step below +1 FS. |
| Float and MP3 | Preserve all finite values with unity nominal. Count equality and excess separately by magnitude. Lossy decoding can produce overs. No pre-encoding words or bit-identity claims. |

Do comparisons before formatting. Counting `abs(x) >= 1` would miss the
positive PCM endpoint. Applying integer absolute value to the most negative
word can overflow. Neither a rail hit nor its absence settles whether an
earlier stage clipped. Return counts and denominators, with no arbitrary
near-rail threshold or automatic defect classification.

For A equal to the first selected channel, compare A with every subsequent
B. Subtract their RMS levels in that order. Compute Pearson correlation
on simultaneous, mean-centred samples. It measures linear association at
zero lag. A large negative result can suggest investigating cancellation.
It cannot establish wiring, delay or causality. Selecting two indices
directly gives any desired pair without a quadratic matrix.

Use binary64 with scaled sums of squares and stable centred block moments
for variance and covariance. Handle constant inputs explicitly. Use log
differences for ratios. Avoid squaring unscaled extreme floats, subtracting
large nearly equal raw moments or treating an underflow as silence. If
arithmetic cannot yield a reliable representable result, report a computation
error instead of publishing bogus zeros or non-finite values.

### 3. Keep silence and dynamics interpretable on small selections

Count exact zeros on each channel and jointly across the selected channels
at each frame. Isolated zero crossings contribute to the count. Only the
all-zero case establishes digital silence for an entire view. For a quiet
criterion, accept an explicit finite `quiet_dbfs` and compare window RMS
in the same uncorrected dBFS convention, inclusive at the threshold.
Include zero windows as quiet. Never infer a floor from the peak, word
width, MP3 contents or loudness gate.

Use adjacent rectangular windows of nominally 100 ms anchored to the crop,
rounding once to the nearest frame with ties up and a one-frame minimum.
Report the actual width, number of complete windows and remainder. A crop
with no complete window has no quiet fraction. Keep the remainder in
sample statistics. Padding with zeros would make the last window quieter.

Distinguish two questions about dynamics.

- **How far above the average is the highest sample?** Crest factor is the
  difference between sample peak and RMS in dB. Silence has no such ratio.
- **How much do typical levels change over time?** Report the P90–P10
  spread of window RMS levels in dB. Use the specified nearest ranks on
  linear RMS, then subtract their dB levels. For W windows compute ranks
  as `(W + 9) // 10` and `(9*W + 9) // 10`. Require ten windows for a
  full decile of support. Keep zero windows in the distribution.
  When P10 is zero, distinguish an all-zero upper reference
  from an unbounded spread to a positive P90 and give no finite spread.

This window length trades time resolution for averaging. Deciles reduce
the influence of isolated extremes compared with min–max but depend on
crop boundaries and can hide rare excursions. Report both percentiles
and the supporting count. This describes recorded content. Device dynamic
range needs a noise reference. [EBU Loudness Range](https://tech.ebu.ch/docs/tech/tech3342.pdf)
uses a different, gated short-term loudness distribution and is outside
this proposal.

### 4. Use a scoped integrated loudness meter

[Integrated loudness](specs/integrated-loudness/spec.md) is a programme
estimate for the selected channels. [ITU-R BS.1770-5](https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1770-5-202311-I%21%21PDF-E.pdf)
Annex 1 gives the two 48 kHz filter sections, calls for equivalent response
at other rates, defines the gates and cautions against predicting the
subjective loudness of tones. Annex 3 extends channel weighting.
[EBU Tech 3341](https://tech.ebu.ch/files/live/sites/tech/files/shared/tech/tech3341.pdf)
§§2.3, 2.5 and 2.9–10 supply the LUFS convention, gate guidance and
reference signals. The clock range, rounding of fractional hops, filter
conversion, tolerance and interpretation of speaker labels are engineering
decisions. No EBU Mode, true-peak or object-rendering claim follows.

#### Rate support and weighting

Use the same native-rate method at **every integer clock from 8000 to
1048575 Hz** accepted by the foundation. This includes off-grid captures.
There is no additional decoder support. Below and above the evaluated
range, give a loudness limitation and continue unweighted analysis.

| Use case | Examples in kHz and basis |
| --- | --- |
| Speech and lower-rate files | 8 and 16 occur in [telephony](https://www.itu.int/dms_pubrec/itu-t/rec/g/T-REC-G.711.1-201209-I%21%21SUM-HTM-E.htm). The existing MP3 frame parser also recognizes 8, 11.025, 12, 22.05 and 24. |
| Programme and measurement PCM | 32, 44.1, 48, 64, 88.2, 96, 128, 176.4 and 192. WAV, FLAC and described raw sources keep their actual rates. |
| High-rate converters | 352.8, 384, 705.6 and 768 appear in [RME's published PCM clocks](https://rme-audio.de/downloads/adi2profsr_e.pdf#page=31). K-weighting does not remove ultrasound. Energy above the evaluated band can affect the result. |

**Method.** Use the Annex 1 tables verbatim at 48000 Hz. Else convert
each biquad's poles and zeros individually by
`z_new = exp(log(z_48) × 48000 / R)` (principal complex logarithm).
Preserve conjugate pairs and the double zero at DC. Reconstruct real
sections and set their combined magnitude at 997 Hz to the value of
the tabulated cascade at 997 Hz. This fixed filter calibration uses no
information about signal level. Validate finite coefficients and poles
inside the unit circle. Use binary64 SciPy `sosfilt` with zero initial
state at the crop, retaining state across reads. Record method revision
and rate in the summary and coefficients in detail. A crop can differ
from a running meter because of startup.

**Why this conversion.** Compare magnitude in dB at the same physical
frequencies against the two 48 kHz tables. Choose a 0.1 dB response
target over 20 Hz through min(20 kHz, Nyquist), comparable in scale to
the EBU tone checks. It cannot guarantee identical phase, transient
response, gates or LUFS for arbitrary content. An input resampler would
need its own bandwidth, edge and timing policy. Reusing the 48 kHz
coefficients at 384 kHz gave −39.09 LUFS for a 40 Hz unity-peak sine
instead of about −9.27.

| Rate (Hz) | Largest absolute gain difference, [De Man](https://aes.org/publications/elibrary-page/?id=19790) (dB) | Mapped poles and zeros (dB) |
| --- | ---: | ---: |
| 8000 | 0.501 | 0.067 |
| 11025 | 0.292 | 0.018 |
| 12000 | 0.253 | 0.013 |
| 16000 | 0.152 | 0.004 |
| 22050 | 0.082 | 0.001 |
| 48000 | 0 | 0 |
| 352800 / 384000 | 0.046 | <0.00005 |

- Evaluated 25000 linearly spaced frequencies including both ends at
  415 distinct rates. Combine 257 rounded geometric steps including
  both endpoints of the rate range, every 100 Hz from 8000 to 22000,
  the examples above and 12347 and 47999 Hz. The mapped cascade's
  largest sampled deviation was 0.06695 dB at 4 kHz for 8 kHz input.
  Its largest sampled pole radius was 0.999772. The comparison column
  used the De Man formulation at the listed rates. A separate three-point
  shelf fit at 997, 1682 and 2500 Hz reduced the 8 kHz error to 0.026 dB
  but required a solver and was sensitive to the fit points.
- 6000 and 7000 Hz missed the response target (0.202 and 0.113 dB).
  The 8 kHz speech clock gives margin. The high endpoint covers the
  [FLAC rate field](https://www.rfc-editor.org/rfc/rfc9639.html#section-8.2)
  and the converter examples. It marks the upper extent of the main
  sweep. At extreme rates poles approach unity and binary64 loses
  precision. The sweep cannot prove a bound at every frequency and clock.
- Generated three-second, zero-phase, unity-peak mono sines at 40, 614,
  997, 2500 and 3700 Hz at the example rates, 12347, 47999 and 1048575 Hz.
  Compare against `−0.691 + 20 log10|H48(f)| − 10 log10(2)` for the
  tabulated steady-state response. Maximum observed error including
  startup was 0.048 LU. The 997 Hz results rounded to −3.010 LUFS.
  At 8 kHz a three-second 2500 Hz sine at −70 dBFS peak passed all 27 blocks with
  De Man (−69.625 LUFS, FFmpeg −69.6). The mapped and 48 kHz reference
  probes admitted none. Agreement between meters using similar filters
  alone would have hidden the error. FFmpeg and pyloudnorm DeMan
  agree closely on ordinary aligned probes because both use related
  [rate-dependent sections](https://github.com/FFmpeg/FFmpeg/blob/n8.0.1/libavfilter/f_ebur128.c).
- At 8000, 11025, 12347, 48000, 384000 and 1048575 Hz, periodic
  random-phase noise (NumPy default RNG seed 1770, equal energy at
  integer Hz from 1 through min(20000, floor(R/2) − 1)) differed by
  at most 0.018 dB in second-period power from summing the tabulated
  gains in power. On two seconds of seeded uniform noise, preserving
  state across 8191-frame chunks reproduced one-shot filtering exactly.

#### Programme assignments

Annex 1 weights left, centre and right by 1 and surrounds by 1.41 in
power. Annex 3 tables 4–5 give 1.41 for absolute azimuth 60° through
120° at absolute elevation below 30°, and 1 for other non-LFE positions.
Exclude LFE. The following interpretations are stated assumptions about
nominal positions. Speaker labels alone do not measure angles.

| Source evidence, before selection | Decision for selected channels |
| --- | --- |
| Unknown mono/stereo, including raw or decoded MP3 | Assume 1 each unless assigned. Disclose unknowns. A solo stays single. |
| Declared fronts including off-centre, back centre, top positions | Use 1, assuming frontal, 180° rear or elevated positions respectively. |
| Sides, including 5.0 and 5.1 side (`0x60f` with LFE) | Use 1.41, as for 90° or 110° surrounds. |
| Back left/right with both sides, including 7.1 (`0x63f`) | Use 1 for the distinct 135° rears even in a solo. Sides retain 1.41. |
| Back left/right without both sides, including quad and 5.1 back (`0x3f`) | Require assignments for a view including these positions. Conventional surrounds take 1.41 and true rears 1. [Microsoft documents both interpretations](https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/mapping-stream-formats-to-speaker-configurations). |
| Unknown on a larger source | Require assignments even for a solo. Explicit raw interleaving says nothing about speaker roles. The foundation also reports unknown FLAC roles. [FLAC ordering can be overridden](https://www.rfc-editor.org/rfc/rfc9639.html#section-8.6.2). No secondary metadata parser or channel-count guess. |

Offer one optional sequence of `(source_index, power_weight)` pairs,
e.g. `loudness_weights=[(0, 1), (2, 1.41)]` for selection [2, 0].
The CLI parses `--loudness-weights 0=1,2=1.41` into pairs, preserving
duplicates for API validation. Require exact coverage of selected indices,
unique integers and finite numeric weights from the profile, excluding
booleans. A zero asserts LFE. Reject contradictions of fixed assignments.
This covers explicit programme roles without a second role dictionary,
arbitrary gains or mutable source metadata. Disclose the basis per index.
Choose a programme subset first for mixed feeds. Do not use zero to hide
microphones or unassigned tracks.

**Channel probes.** Opened one-second generated 48 kHz PCM16 extensible
WAVs through the foundation. Moving a 0.5 FS peak 997 Hz sine from
front to side changed −9.031 to −7.539 LUFS, matching
`10 log10(1.41)`. FFmpeg displayed −7.5 for either side or back in
7.1, including the position we treat as a distinct rear. Reordering
[3, 6, 4, 0] to [0, 4, 6, 3] preserved −5.099 LUFS with respective
original-index peak amplitudes 0.75, 0.5, 0.125 and 0.5 FS in the first
order. Varying only excluded LFE left loudness unchanged. An inverted
duplicate added 3.0103 LU despite cancelling in a mean mix. On four-track
raw, FLAC and ordinary WAV, roles were unknown. For the [reordered raw
example](specs/offline-signal-analysis/spec.md#scenario-reordered-raw-tracks-have-unequal-power),
correct weighting gave −7.719 LUFS. Swapping weights gave −6.830.

#### Blocks and gates

For N selected frames at R Hz use width `D = (4*R + 5) // 10` and
start offset `(j*R + 5) // 10` for nonnegative j. Only keep blocks
ending by N. This approximates 75% overlap to source-frame precision
without accumulating error. At 11025 Hz hops alternate 1103 and 1102,
where repeating 1103 drifts by 18000 frames per hour. Keep this grid
separate from the fixed-width RMS grid. Split reductions at actual
boundaries and carry partial sums for the few active blocks across reads.
No full 400 ms sample buffer is necessary.

Compute `P = sum(G_i × mean(y_i²))` on the filtered contributors.
Use `L(P) = −0.691 + 10 log10(P)` for positive power. Pass only blocks
above −70 LUFS, then above both that and `L(mean(P_absolute)) − 10`.
Apply L to the final mean power. Keep exact counts, thresholds when
defined, absolute coverage and unused frames. Report absent gates and
values explicitly. A meter display of −70 for no survivors is misleading.

**Cross-checks.** At 48 kHz the original 997 Hz probe gave −3.052 LUFS
with pyloudnorm defaults, −3.010 with DeMan and −3.0 on FFmpeg. For
19200 zeros then 3840 samples of a 0.5 FS peak 1 kHz tone, pyloudnorm
DeMan rounded up to two blocks and returned −16.015. Only the silent
first block fits. Its input copy and fixed five-column maximum also
conflict with the intended access pattern. Keep external meters for
verification only.

Generated EBU Tech 3341 table 1 test 3 (in-phase stereo 1 kHz at
−36/−23/−36 dBFS peak for 10/60/10 s) gave −23.014 LUFS, 797 absolute
and 603 final survivors at 48 kHz and at 8000, 11025, 16000, 384000 and
1048575 Hz. The latter are rate variants. Test 6 (20 s, 1 kHz, L/R
−28, centre −24, surrounds −30 dBFS) gave −23.016 at 48 kHz, matching
pyloudnorm DeMan. FFmpeg displayed −23.0 for both 48 kHz checks.
Both integrated targets are −23.0 ±0.1 LUFS.

### 5. Separate a useful summary from optional detail

Keep one machine-readable summary. The table gives proposed field groups.

| Group | Contents |
| --- | --- |
| `input`, durations | Intact `Selection.summary()`, source and selected frame counts divided by the recorded rate for durations in seconds. Preserve wrapper identity, raw interpretation, unknown roles and MP3 timing caveats. |
| `method`, `limitations` | Method revision, toolkit and numerical library versions, units and references, window conventions, actual threshold if supplied and relevant assumptions. |
| `channels`, `joint_zero_frames`, `pairs` | Ordered source identifiers, labelled levels and counts, crest and window statistics, joint count, identified pair results. |
| `loudness` | LUFS, profile, weights and their basis, exclusions, filter start, gate and block information, effective interval and unused frames. |
| `details` | Path to a completed local export when requested. |

Name units explicitly, e.g. `peak_fs`, `rms_dbfs`, `dc_fs`, `crest_db`,
`integrated_lufs`. Keep numeric precision until display. Use finite
numbers for values and a null plus a machine-readable reason for absent
quantities. For example, `zero_amplitude` means a level tends to −∞ dBFS,
`zero_variance` leaves correlation undefined, `too_short` lacks a whole
window, `below_gate` has no survivors, and `not_requested` means no quiet
criterion. A measured 0 dBFS, an empty pair list and a count of zero
are valid. After validating any explicit options, distinguish
`unsupported_rate`, `missing_assignment` (identify the affected indices),
`all_excluded`, `too_short` and `below_gate` in that order. Keep these
limitations local to loudness. Serialize with strict JSON in both interfaces.

#### Retained statistics and working memory

**Decision.** Use preallocated binary64 arrays in memory. The result
retains chronological data for exact aggregation and optional detail
after source close. Keep one number per channel per complete RMS window
and one aggregate weighted power per evaluated loudness block. Preserve
neither intermediate filtered samples nor a per-channel loudness history.
The summary contains scalars, channel records and first-channel pairs.

For N selected frames, source rate R in Hz and C selected channels,

- `W = N // max(1, (R + 5) // 10)` complete RMS windows.
- `B = 0` if ineligible or N < D. Otherwise
  `B = 1 + (10*(N − D) + 4) // R` from the rounded start rule.
- Retained payload is `8 × (C × W + B)` bytes. At integral hops this
  costs about 288000 bytes per hour per RMS channel plus 288000 per
  hour for loudness. Silence, quiet counts, thresholds and pair results
  add no series. For 24 h at 11025 Hz W is 863608 and B is 863997.
- Reuse one contiguous `8 × W` byte copy for in-place selection of both
  ranks, one channel at a time. Preserve the originals for export.
  Reduce powers and survivor counts in bounded chunks (65536 values in
  the probes). Recompute decisions for detail using the same comparisons.
  Avoid full-array masks, collections of records and approximate quantiles.

**Measurements.** Fresh Python processes used Linux `ru_maxrss` (MiB)
and elapsed `perf_counter` seconds. These runs modelled 48 kHz grids
directly, without decoding day-long files. NumPy `default_rng(1770)`
filled channel rows then block powers in chunks of 65536 uniforms on
[0, 1), zeroing every 37th entry from each chunk start. Powers used the
sixth power to exercise both gates. Baselines were 35.3–35.6 MiB after
imports. Times are single observations on the local filesystem.

| Duration × channels | Storage | Payload MiB | Peak RSS MiB | Fill / ranks / gates (s) |
| --- | --- | ---: | ---: | --- |
| 1 h × 2 | RAM | 0.82 | 37.45 | 0.001 / 0.001 / <0.001 |
| 6 h × 8 | RAM | 14.83 | 53.49 | 0.012 / 0.021 / 0.002 |
| 24 h × 8 | RAM, RMS only | 52.73 | 95.14 | 0.024 / 0.084 / — |
| 24 h × 8 | RAM | 59.33 | 101.97 | 0.046 / 0.081 / 0.008 |
| 24 h × 8 | Whole temporary file mapped | 59.33 | 102.25 | 0.058 / 0.078 / 0.008 |
| 24 h × 8 | Buffered temporary file | 59.33 | 39.02 | 0.044 / 0.287 / 0.010 |
| 24 h × 32 | RAM | 217.53 | 260.22 | 0.139 / 0.314 / 0.008 |

The 24 h × 8 RAM peak rose from 35.35 to 95.50 after fill, 101.72
after ranks and 101.97 after gating. All three storage approaches gave
the same rank checksum, 781610 absolute survivors, 421501 final survivors
and mean surviving power 0.28254249. Separate rank probes at 11, 216000
and 864000 values matched inverse empirical CDF quantiles exactly.
Use twelve distinct levels in the small regression example. The exact
spread was 14.8073 dB versus 14.3041 with NumPy's default interpolation.

Mapping all pages allowed reclamation but gave no peak saving here.
Buffered reads with bytewise radix selection of nonnegative binary64
values held process memory down at the cost of eight passes per rank,
extra code and filesystem traffic. Both file variants needed another
59.33 MiB of logical disk space and would require private file lifetime
management after source close, handling disk limits and cleanup. Cache
can mask I/O costs and RSS excludes unmapped filesystem cache. A second
source scan would bind export to the original decoder. A histogram
would lose exact ranks or gate boundaries. For this increment keep the
simpler in-memory result with no automatic spill or configuration knob.

**Other costs.** Bound reads as for foundation validation, at most
`max(1, 65536 // stored_channels)` frames. A typical 65536-sample
int32 carrier costs 0.25 MiB, each binary64 input, output or temporary
square buffer 0.5 MiB. Allow for any reordered copy, decoder buffers
and O(C) partial reductions and filter state. Duration drives retained
statistics. Rate and stored channel count drive decode work, and rate
and contributor count drive filtering work.

Separate processes with scientific imports used 105–107 MiB before
opening generated interleaved s16le raw fixtures. Timed checked reads,
FS conversion, two-section filtering and squared sums of original and
filtered samples, resetting per replay. At 48 kHz the four-second stereo
and eight-channel inputs averaged 7.65 and 27.54 ms for 25 cached scans.
At 384 kHz eight channels took 52.96 ms per second over five scans.
Peak RSS was 107–109 MiB. Initial open and validation took 2.0, 5.7
and 9.8 ms separately. These kernel timings omit other reductions, cold
storage and export. They do not predict end-to-end throughput. The
two sets of RSS figures include different imports and cannot be added.

**Practical envelope.** Budget per live result, leaving room for imports
and bounded working buffers. One day at 48 kHz with eight selected
channels needs 59.33 MiB retained and 6.59 MiB extra for ranks. The
s16le input alone would occupy 61.8 GiB, beyond ordinary RIFF limits.
Use representable sources such as described raw for this workload.
Seven days × 32 channels would retain about 1.49 GiB plus 46 MiB for
ranks. Prefer narrower selections when that exceeds available headroom.
No hard duration cap or guaranteed success under arbitrary memory pressure.
Whole-source validation remains mandatory. Zstandard still needs its
expanded payload and MP3 needs 8 bytes per decoded sample in private
temporary storage, independent of the crop.

Check addressable sizes before allocating. Report recoverable allocation
or size failure as `resource_exhausted`, identifying the phase and
suggesting a smaller view or more memory. With address space restricted
to current usage plus 8 MiB in a child process, the 52.73 MiB RMS
allocation raised `MemoryError`. OS termination after overcommit cannot
promise an exception or cleanup. Reconsider bounded file passes if real
workloads regularly exceed the available process budget.

#### Detail publication and failures

For `--details PATH`, use `result.write_details(path)` after a successful
source close. Return the summary with the published path. Include the
summary and indexed window and block records with bounds, units, channel
bindings and gate decisions in the file. Emit one strict JSON record at
a time. Check finite values, bounds and counts while writing. Avoid
building or reparsing an entire document. Stage privately on the destination
filesystem, flush and close before atomic no-replace publication as for
listening outputs. Refuse existing paths including aliases. Register
cleanup as soon as staging succeeds, independently of stream close.
Preserve the completed Python result if a later export fails.

Compact JSON probes used one channel list, window objects with start,
stop and an RMS vector and block objects with start, stop, power and
two gate flags. One hour of stereo wrote 6.08 MiB to a temporary file
in 0.166 s (peak RSS 37.70 MiB). Encoding the day × 8 example to a
byte counter took 5.55 s for 243.68 MiB, with peak RSS unchanged at
102.05 MiB after gating. The latter omits disk writes and both examples
omit summary metadata. Allow space for the complete staged output.
In a process with an 8 KiB file-size limit, attempting three 4 KiB
writes raised `EFBIG`. Default named temporary-file cleanup left a path
on close failure. Explicit unlink in an outer cleanup handler removed it.

Propagate foundation `AudioError` codes. Use `invalid_analysis` for bad
options (including booleans or non-finite thresholds) and an occupied
destination, `io_error` for storage failure and `analysis_failed` for
arithmetic failure. Emit the public code and message on stderr with
exit 1, reserve 2 for syntax and buffer stdout until success.

### 6. Keep the skill's answer proportional to the question

Add one installed `skill/references/signal-analysis.md` and route to it
from the dispatcher. Show the installed command with a raw and a cropped
example. Use `inspect` for metadata alone. For measurements call `analyze`
on the supplied path directly. Skip listening preparation and use the
installed toolkit without a parallel script. Read only the relevant
summary fields into the conversation, using Python to select them for
wide recordings. Keep local detail out of the conversation by default.

| Question | Evidence to use |
| --- | --- |
| “How hot is channel 2?” | Confirm index or role, give sample peak and RMS with reference, and report relevant endpoint evidence. |
| “Is it silent?” | Give the exact zero count in the requested view. For quiet material obtain a meaningful criterion or state a conditional example. No gap location follows from the count. |
| “How dynamic is it?” | Separate peak headroom, crest and changes in window levels. State the method, support and influence of silence. |
| “How loud is the programme?” | Give the measured view, weighting assumptions and effective coverage. For missing assignments, name the channels and seek their programme roles. Explain rate limitations separately. |
| “Will these channels cancel?” | Compare the specified pair, its signed level difference and correlation. Avoid diagnosing polarity or claiming a mix was heard. |

Follow the [diagnostic time convention](../../../skill/references/diagnostics.md#limit-the-selection).
Use exact decimal fractions with the reported source rate, floor the
start and ceil the exclusive stop, then validate. Clarify unclear channel
numbering or assignments. Use actual returned indices, bounds and units.
Keep direct listening short. For mixed requests, preserve an initial
impression where feasible and label any prior clues. Keep measurements
outside a blinded listener's context. A missing presentation leaves a
listening question open, even on a measured all-zero interval.

Do not automatically update a listening checkpoint. For an existing
sighted run use `Run.examined` only after successful numerical inspection
and verification of the same source identity, interpretation, channel
view and contained absolute interval. Limit any metric-specific claim to
its actual coverage. A measured solo cannot stand for a mix, protected
pair or unmeasured channel. Report unmatched work separately. The existing
ledger, judgments, retries and coverage unions keep their meanings.

### 7. Check the calculation and its callers independently

Use small generated fixtures, retaining the oracles in the
[statistics](specs/signal-statistics/spec.md) and
[loudness](specs/integrated-loudness/spec.md) scenarios. Check counts,
indices, ranks, reasons and identities exactly. On well-conditioned
analytic examples allow 1e−12 absolute error in FS or correlation and
1e−6 dB against unrounded ratios. Verify distinct low bits and very
small nonzero values with exact or relative checks where an absolute
tolerance would admit zero. Use 0.1 LU for meter references.

- Check a known nonzero DC offset, one-frame crop, silent and constant
  cases, integer endpoints, adjacent 32-bit words and float overs. Check
  a DC-shifted inverted pair to catch uncentred similarity. Put a level
  change across a read boundary and check complete-window counts and
  the final incomplete tail against source indices.
- Use the tabulated 48 kHz transfer function for independent magnitude
  and sine references. Check 997 Hz, the 8 kHz near-gate example and a
  high-rate low-frequency tone. Check a fractional hop, partial tail,
  startup and state across reads. Exercise both strict gate equalities
  with controlled block powers. Use the rate sweep and EBU examples as
  one-off verification. Restrict meter comparisons to compatible cases.
- Bind 5.1 and 7.1 probes to original indices, including solos and reordering,
  an LFE change and ambiguous back labels. Compare against the analytic
  power ratios. For the raw CLI assignment, the louder channel has four
  times the power of the other. Expect a gain of
  `10 log10(1 + 1.41/4)` over its solo. A comparison against Python alone
  could miss a shared binding error.
- Verify exact ranks with deliberately unordered, distinct levels and
  check chronological export after source close. Use small deterministic
  failures at allocation and final write or close. Inspect bounded reads
  and the storage formula, then profile generated statistics and streamed
  output once outside routine tests. Keep host RSS and timing out of
  pass/fail thresholds.
- Existing `test_input.py` checks words, malformed data, mapping and
  compressed identity. Extend the relevant compressed cases only for
  propagation to analysis. `test_cli.py` covers other subcommands. Drive
  the actual analysis branch with a crop, reordered unequal levels and
  louder decoys, checking measured quantities before comparing summaries.
- Check the installed skill separately with a fresh three-channel fixture
  and the time prompt in [offline access](specs/offline-signal-analysis/spec.md).
  Repeat [0, 0.5, 0, −0.5] FS on channel 2 within the intended crop and
  put larger markers immediately outside and on other channels. Inspect
  the invoked selection. Expect −9.0309 dBFS RMS to displayed precision.
  Reporting the peak would give −6.0206 dBFS. In a text-only
  mixed request verify an unheard disclosure and measurement with no new
  presentation charge. Check a short or ambiguous case for overclaiming.
  Evaluate observed calls and answers independently of exact wording.

## Risks / Trade-offs

- **Apparent precision** → Report support, method, source limitations
  and effective resolution. Preserve uncertainty when channels, prior
  clipping or audibility cannot be resolved.
- **Library differences and gate boundaries** → Record versions and
  conventions. Check complete blocks and independently known thresholds.
  Review differences before changing the method or tolerances.
- **Long or wide selections** → Estimate retained statistics and output
  separately. Release results after use. A crop reduces analysis work
  but whole-source validation still costs a full pass.
- **Uncertain programme interpretation** → Preserve original roles and
  disclose caller and positional assumptions. Separate measurement feeds
  from loudspeaker programmes before interpreting LUFS.

## Migration Plan

Add the public operation, CLI subcommand and relative skill reference
together. Update installation examples and pending capability lists.
Check the editable WSL package and personal skill link from an unrelated
directory. No dependency, data migration or listening state change is
needed. Roll back the new routing, command and API together. Leave existing
run records, source files and caller-owned exports intact.
