# Tasks

Use `~/.venvs/audio-investigation`, temporary standalone workspaces and
the [design's verification criteria](design.md#7-check-the-calculation-and-its-callers-independently).
Reuse existing input, CLI and listening checks. Add focused checks only
for new failure mechanisms. Keep generated recordings and reports outside
the repository and skill installation.

## 1. Source-bound Python statistics

- [x] 1.1 Add a private bounded read path sharing `Selection` validation, word conversion and column mapping. Verify a multi-block crop with reordered channels and a final partial block against independently packed samples. Check that selecting a solo still bounds each read by stored width. Run the existing input checks for unchanged reads and failures.
- [x] 1.2 Expose `analyze(selection)` and its independent result. Retain `Selection.summary()`, source and selected durations, units and method versions. Verify full and cropped results survive source close. Extend existing wrapped raw and MP3 checks for outer identity, decoded frame scope, actual measured values and applicable limitations without duplicating decoder tests.
- [x] 1.3 Implement [per-channel levels](specs/signal-statistics/spec.md) with stable accumulation and strict numeric status reporting. Check the offset example, unity-peak sine, one-frame float over unity and a finite extreme that would overflow or underflow a naive square. Verify arithmetic failure cannot publish fabricated levels.
- [x] 1.4 Count native PCM endpoints and distinguish nominal float or decoded MP3 hits and overs. Verify both asymmetric endpoints and a neighbouring code at the recorded width, including adjacent high 32-bit values. Confirm no peak normalization or clipping inference.
- [x] 1.5 Compute per-channel and simultaneous zero counts and first-channel pair results. Check staggered zeros, one silent channel, mono, a constant and a reordered inverted pair with unequal levels. Add a DC shift to distinguish Pearson correlation from uncentred similarity. Check the signed difference independently.
- [x] 1.6 Document the standalone Python example, lifetime, source coordinates, FS, dBFS and clipping interpretation in `toolkit/README.md`. Run it from outside the checkout and check the original digest and absence of sidecars.

## 2. Windowed levels and dynamics

- [x] 2.1 Preallocate chronological RMS statistics using the [resource model](design.md#retained-statistics-and-working-memory). Accumulate complete selection-relative windows across reads. Check the 11025 Hz fixed width and unused tail, including the tail in full-interval values. Verify finite `quiet_dbfs`, inclusive comparison, requested versus absent threshold and non-finite rejection.
- [x] 2.2 Compute crest factor and exact nearest-rank P90–P10 with one reusable channel of workspace. Use the shuffled twelve-level example to distinguish ranks from interpolation. Check crest and spread on the two-level example, the nine-to-ten window boundary and a zero lower decile. Verify quiet threshold changes cannot remove windows from the spread.
- [x] 2.3 Document the window grid, zero and short cases, reference convention and limits of the dynamics description. Verify the worked example distinguishes crest factor, spread and a quiet-window count.

## 3. Integrated loudness

- [x] 3.1 Resolve the [clock and channel profile](specs/integrated-loudness/spec.md) from full source roles and selected indices. Check both rate boundaries, disclosed mono/stereo assumptions, an unlabelled multichannel subset, ambiguous back positions and LFE alone. Verify distinct reasons and intact signal statistics.
- [x] 3.2 Accept optional `loudness_weights` pairs through Python. Resolve back-only 5.1 against a side layout while preserving source labels. Reject missing, extra or duplicate indices, invalid weights and fixed-role conflicts before eligibility shortcuts. Include a short selection to expose skipped validation.
- [x] 3.3 Implement the [native-rate K filter](design.md#rate-support-and-weighting) with rest at crop start and state across reads. Check the 997 Hz reference between louder passages and the 384000 Hz bass response against the independent values in the design. Include a read boundary inside an active block.
- [x] 3.4 Accumulate complete weighted blocks on the independently rounded grid. Reuse the 11025 Hz crop to check alternating hops against absolute indices. Check the 19199/19200 boundary, a tone confined to a partial tail, inverted duplicate gain and a reordered 7.1 selection. Vary LFE alone and verify the analytic side versus rear power ratio on solos.
- [x] 3.5 Gate the retained powers in bounded passes. Check strict comparisons at both boundaries, counts, thresholds and power averaging with unequal surviving levels. Use the 8000 Hz near-gate tone for a nonzero signal with no survivors or relative threshold. This also exposes weighting errors hidden at 997 Hz.
- [x] 3.6 Run the design's response sweep and EBU tests 3 and 6 once, recording versions and deviations. Compare tabulated gains across the band and compatible examples against an independent meter. Keep external meters and large fixtures out of runtime dependencies and routine tests.
- [x] 3.7 Document the LUFS profile, startup, grid, coverage, exclusions, bandwidth and assignment limits. Run one ambiguous example with and without verified weights and check that a short eligible view gives a distinct duration reason.

### Section 3 verification, 13 December 2026

Used the editable WSL toolkit 0.1.0.dev0 with Python 3.14.4, NumPy 2.5.5,
SciPy 1.18.1, SoundFile 0.14.0 and libsndfile 1.2.2. OpenBLAS and OpenMP
used one thread each. Generated fixtures stayed in temporary directories.

- For the [design sweep](design.md#rate-support-and-weighting), compared
  SciPy's response of the implemented sections to direct evaluation of
  the Annex 1 tables at 25,000 frequencies per rate across 415 rates.
  Largest absolute difference was 0.06695 dB at 4 kHz for 8 kHz input.
  Maximum pole radius was 0.999772. This samples the profile, without
  proving a continuous error bound.
- Across 110 three-second binary64 sine probes the largest deviation from
  the tabulated steady-state level was 0.04766 LU at 3700 Hz on the 8 kHz
  clock. The six periodic noise probes differed by at most 0.01800 dB.
  Filtering seeded noise in 8191-frame reads matched one-shot output exactly.
- Through `analyze` on generated signed 32-bit raw PCM at 48 kHz,
  [EBU Tech 3341](https://tech.ebu.ch/files/live/sites/tech/files/shared/tech/tech3341.pdf)
  table 1 tests 3 and 6 measured −23.01387 and −23.01627 LUFS respectively.
  Both met −23.0 ±0.1 LUFS. Absolute/final survivor counts were 797/603
  and 197/197. Differences from pyloudnorm 0.2.0 DeMan were below 1e−12 LU.
  FFmpeg 8.0.1-3ubuntu2 `ebur128` displayed −23.0 for both. Test 3 variants
  at 8000, 11025, 16000, 384000 and 1048575 Hz kept the same counts and
  rounded to −23.014 LUFS.

## 4. Results, export and command-line access

- [x] 4.1 Complete the [summary and optional detail](specs/offline-signal-analysis/spec.md). Check strict JSON on silence and short input, explicit units, weights, reasons and the absence of series in the summary. Stream detail after source close. Verify absolute chronology after ranking and block bounds and gate decisions against a known nonzero crop.
- [x] 4.2 Publish `result.write_details(path)` only to a new path. Exercise a source alias, occupied destination and interrupted write including a final flush or close failure. Check intact originals and existing outputs, usable prior result, actionable errors and cleanup even if close raises.
- [x] 4.3 Add `audio-investigation analyze` using the shared input arguments and public Python operations. Extend `test_cli.py` with the specified raw [7, 11) crop and channels [2, 0]. Check the actual indices, durations, unequal peak and RMS, signed difference, units and quiet threshold against fixture values before comparing stdout with Python.
- [x] 4.4 Forward `--loudness-weights` as source-indexed pairs. Use the one-second raw example with the opposite selection and assignment orders. Check −7.72 LUFS, unknown source roles and reported basis before comparing to Python. Verify a repeated index reaches validation without collapsing into a single entry.
- [x] 4.5 Handle unaddressable sizes and recoverable allocations as `resource_exhausted`. Inject a rank allocation failure on small input through the command. Verify that this, invalid selection, malformed data beyond the crop and a failed export preserve distinct codes, stderr, exit 1, empty stdout and no partial output. Keep malformed syntax at exit 2. Reuse shared decoder coverage.
- [x] 4.6 Check the retained payload and one-channel workspace against independent counts with and without eligible loudness. As a one-off check, profile synthetic statistics for several hours and a full day of eight channels, streaming detail to a byte counter. Record peak RSS and costs separately from a small decode/filter run. Investigate extra duration-sized copies or scratch files without machine-specific timing or RSS assertions.
- [x] 4.7 Document installed CLI and Python equivalents, output fields, ownership, errors and resource estimates including decoder storage. Run both examples in a fresh directory, including `--details`, and check summary agreement and the exact set of files created.

### Section 4 verification, 13 December 2026

Used the editable WSL environment and versions in section 3, with one
OpenBLAS and OpenMP thread each. On two seconds of three-channel 11025 Hz
raw PCM, 19 complete windows retained 456 bytes. Resolving all weights
added 17 blocks (136 bytes). Both runs allocated one 152-byte rank row.

In fresh processes, filled the toolkit's eight-channel 48 kHz grids
directly using the [design probe](design.md#retained-statistics-and-working-memory).
Used NumPy `default_rng(1770)` row by row, zeroing every 37th value starting
at offset zero in each 65536-value chunk. Stored cubed uniforms as block
RMS for sixth-power energies. Timed each phase with `perf_counter` and
sampled Linux `ru_maxrss`. Streamed records with grid and meter metadata to
a UTF-8 byte counter. These runs exclude decoding, filtering and disk I/O.

| Duration and eligibility | Retained + rank MiB | RSS MiB after imports / fill / ranks / gates / export | Fill / ranks / gates / export (s) | Detail MiB |
| --- | ---: | --- | --- | ---: |
| 6 h, eligible | 14.83 + 1.65 | 38.98 / 54.99 / 57.03 / 57.03 / 57.03 | 0.012 / 0.020 / 0.004 / 1.423 | 75.97 |
| 24 h, unresolved | 52.73 + 6.59 | 39.00 / 91.88 / 98.89 / 98.89 / 98.89 | 0.025 / 0.080 / — / 3.765 | 187.20 |
| 24 h, eligible | 59.33 + 6.59 | 39.10 / 99.66 / 106.73 / 106.73 / 106.73 | 0.038 / 0.081 / 0.015 / 6.212 | 307.16 |

The eligible day used 864000 windows per channel, 863997 blocks and
one 6912000-byte rank row (65.92 MiB total). One extra uniform draw
between the last channel and the first block reproduced the design's
781610 absolute and 421501 final survivors and mean power 0.28254249.
Without that draw the counts were 781595 and 421609, independently
confirmed by direct LUFS comparisons and `math.fsum` on sixth powers.
No further duration-sized allocation was evident during gating or export.
Python's open audit hook saw no file opened for writing in the profiled
runs, and the temporary workspaces stayed empty.

Separately, opening and validating four seconds of generated eight-channel
48 kHz s16le raw took 4.84 ms. Checked reads, conversion, K-filtering and
squared sums averaged 14.78 ms over 25 cached scans. One full `analyze`
call with unit weights took 68.37 ms. Peak RSS after scientific imports,
the kernel runs and full analysis was 105.66, 108.71 and 110.23 MiB
respectively. These local observations set no timing or RSS thresholds.

Ran the [toolkit examples](../../../../toolkit/README.md#measure-a-selection-from-the-command-line-or-python)
through the installed Python and CLI in separate fresh directories.
Both pairs of summaries matched and input digests stayed unchanged.
The crop left only `capture.wav`. The assigned raw example measured
−7.71943 LUFS and left only `programme.pcm` and `programme.json`.
Both exports were byte-identical with ten RMS windows and seven blocks.

## 5. Existing skill and user guidance

- [x] 5.1 Extend `skill/SKILL.md` discovery and routing and add `skill/references/signal-analysis.md` with the decision guidance in the design. Update diagnostics and presentation cross-references. Walk through metadata-only, numerical-only and simple impression prompts to verify each takes the appropriate path.
- [x] 5.2 Exercise the installed skill on the design's three-channel time request. Inspect the actual invocation and verify channel 2, frames [48000, 76800), RMS near −9.0309 dBFS, correct reference and no unrelated report or listening work. Check that an isolated endpoint is qualified and a multichannel capture prompts for missing assignments without inventing roles or withholding levels.
- [x] 5.3 Exercise a combined request with presentation unavailable. Verify separate measured and unheard scope, no invented receipt or charge, and no numerical credit for a different view. Check a sighted diagnostic follow-up preserves the initial judgment and that blind guidance keeps measurements out of the listener context.
- [x] 5.4 Update `README.md` and the installed evaluation guidance with repeatable numerical and missing-presentation examples. Check that supported analysis is discoverable, detail stays local and later event, spectrum, plot and alignment work remains identified as pending.

### Section 5 verification, 13 December 2026

Walked through the linked personal skill in this session with the
[three-channel fixture](../../../../docs/listening-evaluation.md#measure-a-known-selection)
in a temporary directory. Used the editable WSL environment from section 3
and Node 24.18.0. Metadata used `inspect`. A simple impression prepared
the full normal-speed mean mix without analysis.

- Traced the installed Python example to `select(48000, 76800, channels=[2])`
  and `analyze` only. RMS including DC was −9.0309 dBFS relative to 1 FS.
  The full channel's one positive endpoint hit left clipping and audible
  impact open. Raw tracks 2 and 0 returned levels and `missing_assignment`
  for both. Programme membership and positions are needed for LUFS.
- With presentation withheld, the mix stayed unheard over [48000, 76800).
  Measuring the solo added no attempts, receipts, judgments or charges.
  In a separate simulated follow-up, the saved mix judgment and balance
  survived. Only the matching solo gained numerical coverage. Three focused
  presentation and recovery tests passed, including the opaque pair handoff.
- Ran the published CLI example and checked unchanged input hashes.
  Only explicit export added a file, with six RMS windows and no loudness
  blocks. These walkthroughs used isolated test stores and simulated
  delivery for the saved answer. Live delivery and independent clean-session
  routing remain unverified.

## 6. Integrated verification

- [x] 6.1 Run `python -m unittest discover -s toolkit/tests` and the documented skill checks once in the WSL environment. Confirm existing inspection, rendering, coverage and listening checks still pass. Record versions, results, any skipped checks and unresolved limitations.
- [x] 6.2 From an unrelated directory exercise the installed API, command and skill on the same fresh recording without a project, hardware, service or presentation path. Verify source identity, actual measured scope, numerical agreement, evidence boundaries and cleanup. Record any unavailable live skill check as outstanding.

### Section 6 verification, 13 December 2026

Used Ubuntu 26.04 on WSL2 with the editable toolkit and versions in
section 3, zstandard 0.26.0, FFmpeg and FFprobe 8.0.1-3ubuntu2 and Node
24.18.0. `pip check` found no broken requirements.

All 97 toolkit tests passed, including MP3 input, inspection, rendering,
coverage, accounting and recovery. All eight [installed caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline)
passed from outside the checkout. Neither suite skipped any tests. The
caller checks used real temporary ledgers and checkpoints with simulated
transport and audio delivery.

Generated the [known selection](../../../../docs/listening-evaluation.md#measure-a-known-selection)
in an empty directory under `/tmp` with `PYTHONPATH` unset. No project,
device or service was needed. With presentation withheld for the combined
request, the mono mix over [48000, 76800) remained unheard and unmeasured.
There was no attempt, receipt, judgment or charge.

- `inspect` identified 76801 frames at 48 kHz across three channels.
  Traced the installed skill's time example to `analyze` on original
  channel 2 alone over [48000, 76800). The skill example, installed CLI
  and Python result after source close returned identical summaries.
  All matched the WAV SHA-256 and the expected 28800 frames. Half were
  zero and half had magnitude 0.5 FS, giving RMS including DC of
  0.5/√2 FS (−9.0309 dBFS relative to 1 FS).
- Across the full solo, one positive endpoint and no negative hits left
  prior clipping and audible impact unresolved. Raw tracks 2 and 0 matched
  independent PCM sums of squares at −13.2884 and −2.4988 dBFS RMS.
  Both lacked programme assignments, so LUFS remained unavailable.
- Both input hashes stayed unchanged. Only explicit export added
  `crop.json`, with six consecutive 4800-frame windows from frame 48000
  and no loudness blocks. Verified removal of the temporary directory.

[Live checks](../../../../docs/listening-evaluation.md#exercise-live-presentation)
remain outstanding for independent clean-session routing, actual receipt
and follow-up, concealed listening, transport loss and cross-conversation
recovery. This was a sighted offline walkthrough in the current session.
