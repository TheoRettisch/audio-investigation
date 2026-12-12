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

The definitions below are proposed for step 3. The roadmap leaves the
measurement conventions open. The observations about specific library
versions motivate the choices and carry no project qualification authority.

## Goals / Non-Goals

**Goals**

- Keep a measurement bound to one interpretation of the supplied bytes.
  Make independent Python use, CLI output and the skill's answer agree on
  what was measured, including what a particular metric left out.
- Scan long selections without holding the recording in RAM. Keep the
  ordinary result proportional to the channel count.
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
Export `analyze(selection, *, quiet_dbfs=None)` from `audio_investigation`.
Accept the same open selection as `render`. An unlabelled array would lose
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

Keep scalar accumulators per channel and pair, plus packed arrays of one
RMS per channel per complete window and one weighted power per complete
loudness block. These allow exact ranks, two gates and later detail export.
For a typical rate the RMS values cost about 288 kB per channel per hour
in binary64. This is a linear cost in duration, much smaller than retaining
the waveform. No sample arrays, decoder handles or temporary file handles
need to survive close. Existing wrapper and MP3 temporary costs still apply.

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
  linear RMS, then subtract their dB levels. Require ten windows to give
  the lower decile at least one observation. Keep zero windows in the
  distribution. When P10 is zero, distinguish an all-zero upper reference
  from an unbounded spread to a positive P90 and give no finite spread.

This window length trades time resolution for averaging. Deciles reduce
the influence of isolated extremes compared with min–max but depend on
crop boundaries and can hide rare excursions. Report both percentiles
and the supporting count. This describes recorded content. Device dynamic
range needs a noise reference. [EBU Loudness Range](https://tech.ebu.ch/docs/tech/tech3342.pdf)
uses a different, gated short-term loudness distribution and is outside
this proposal.

### 4. Use a scoped integrated loudness meter

Follow [integrated loudness](specs/integrated-loudness/spec.md) and
[ITU-R BS.1770-5, Annex 1](https://www.itu.int/dms_pubrec/itu-r/rec/bs/R-REC-BS.1770-5-202311-I%21%21PDF-E.pdf).
Use the LUFS convention of [EBU Tech 3341](https://tech.ebu.ch/files/live/sites/tech/files/shared/tech/tech3341.pdf).
This is a numerical estimate for a stated programme view. It gives no
listening judgment or claim of a compliant EBU Mode meter.

1. Resolve weights by source index before filtering. Map declared
   `front_left`, `front_right`, `front_center` to unity and `side_left`,
   `side_right` to 1.41 in power. Omit `low_frequency` from loudness only.
   Treat back, height and other unmapped assignments as unsupported for
   this profile. For unlabelled sources of one or two channels explicitly
   assume ordinary main channels, including for described raw input. Flag
   the assumption even when both weights are equal. A solo retains its
   own contribution without dual-mono gain. Selecting two tracks of a
   larger unlabelled recording cannot establish a stereo programme.
2. Use SciPy's `sosfilt` for the two causal K-weighting stages at the
   original rate. Start at rest at the crop boundary. Use the Annex 1
   tables at 48 kHz and the [De Man rate-dependent formulation](https://aes.org/publications/elibrary-page/?id=19790)
   at the other listed rates. Record the coefficient method, rate and
   actual coefficients in detail. The proposed rates cover common clocks
   from 16 to 192 kHz with integral 100 ms hops. Keep unsupported clocks
   explicit. Resampling or applying 48 kHz coefficients at a different
   rate would change what is measured.
3. For each complete four-hop block calculate `P = sum(G_i × mean(y_i²))`
   on the filtered channels. Advance one hop in integer frames. Retain
   the first and exclusive last covered source frame and the omitted
   remainder. Filter startup can affect short selections. Measuring a
   crop independently can differ from reading a running meter mid-file.
4. Use `L(P) = −0.691 + 10 log10(P)` for positive power. Zero fails both
   gates. Take blocks strictly above −70 LUFS, compute `L(mean(P)) − 10`
   over those blocks and keep only blocks strictly above both thresholds.
   Apply `L` to their arithmetic mean power. Record counts and thresholds.
   A gate that admits nothing leaves loudness unavailable. Shortening
   blocks, averaging decibels or substituting RMS changes the question.

**WSL observations on 12 December 2026.** The existing environment has
Python 3.14.4, audio-investigation 0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1,
SoundFile 0.14.0, libsndfile 1.2.2, zstandard 0.26.0 and pyloudnorm 0.2.0.
Host FFmpeg 8.0.1-3ubuntu2 includes `ebur128`. The following checks used
generated binary64 signals in memory, without a project recording or
audio presentation.

| Probe | Observed result and decision |
| --- | --- |
| Three seconds of unity-peak 997 Hz mono sine at 48 kHz | pyloudnorm default gave −3.052 LUFS, its DeMan filter gave −3.010 and FFmpeg displayed −3.0. The DeMan estimate with an inverted duplicate was about 0 LUFS. Verify against the Annex 1 reference and the independent +3.0103 LU power ratio. |
| 19200 zeros then 3840 samples of a 0.5 FS peak 1 kHz sine at 48 kHz | pyloudnorm with DeMan returned −16.015 LUFS for the 480 ms selection. It rounded the block count up to two. Only the silent first block fits. The same meter rejected 19199 frames and returned negative infinity for 19200 zeros. |
| In-phase stereo 1 kHz at peak levels −36, −23, −36 dBFS for 10, 60, 10 s at 48 kHz | FFmpeg reported −23.0 LUFS, agreeing with the integrated target of EBU Tech 3341 test 3. Use this longer check once for verification. |

Use NumPy and SciPy already required by the toolkit. Own the small amount
of block and gating logic so the caller can audit exact coverage, channel
weights and empty gates. The installed pyloudnorm meter also copies the
input and expects up to five columns in fixed roles. Retain it as a
cross-check on compatible, block-aligned examples. FFmpeg is an independent
check on generated signals. Making its formatted output the API would
introduce a subprocess and a host dependency even for WAV. No additional
runtime package or second decoder is proposed.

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
are valid. Handle unsupported layout or rate locally to loudness. Serialize
with strict JSON in both interfaces.

For `--details PATH`, use `result.write_details(path)` after a successful
source close. Return the summary with the published path. Include the
summary and indexed window and block records with bounds, units, channel
bindings and gate decisions in the file. Stream the export to a private
staging file on the destination filesystem, close and validate before
atomic no-replace publication, as for listening outputs. Refuse existing
paths including aliases and clean up on error. Keep scratch private,
prefer temporary standalone storage and retain only explicitly requested
exports in the caller's workspace. No automatic sidecars or report archive.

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
| “How loud is the programme?” | Use integrated LUFS only with the reported weighting assumptions and effective coverage. Explain a withheld value. |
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
- Check 997 Hz, the duplicate power ratio, LFE exclusion, reordered
  surround weighting and below-gate signals. At 48 kHz one block is
  19200 frames. Use the tail probe to distinguish complete coverage from
  rounding. Compare a non-48 kHz tone away from 1 kHz to an independent
  meter to expose wrong coefficients. Use the EBU sequence for relative
  gating. Never use a second call to the production routine as the oracle.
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
- **Large reports or slow scans** → Use a bounded sample working set,
  linear pair summaries, explicit detail output and validated crops.
  Whole-source validation still costs a full pass.

## Migration Plan

Add the public operation, CLI subcommand and relative skill reference
together. Update installation examples and pending capability lists.
Check the editable WSL package and personal skill link from an unrelated
directory. No dependency, data migration or listening state change is
needed. Roll back the new routing, command and API together. Leave existing
run records, source files and caller-owned exports intact.

## Open Questions

- Which additional channel assignments or unusual sample clocks recur in
  future recordings often enough to justify validating an extended meter
  profile? This version reports unsupported cases explicitly.
- On representative long captures, when would compact window storage
  justify spilling to private scratch? Measure before adding that complexity.
