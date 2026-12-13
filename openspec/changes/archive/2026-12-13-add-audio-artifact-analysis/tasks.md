# Tasks

Use the existing WSL environment and small generated recordings in temporary
workspaces outside the checkout. Follow the [design](design.md) for
proposed initial settings, independent oracles and tolerances. Reuse
existing decoding, rendering and listening-state checks. Extend them only
where a new caller or evidence boundary can fail.

## 1. Investigation results and local outputs

- [x] 1.1 Add the shared [offline result conventions](specs/offline-signal-analysis/spec.md) for open selections. Check a reordered crop after source close for the original digest, raw clock, channel indices, durations, method revision, units and strict JSON reasons. Preserve the existing statistics summary and storage contract.
- [x] 1.2 Provide the staged local output context for streamed detail and images. Reuse existing publication safeguards. Check that a late source failure, a failed final close and an occupied or aliased destination leave no new result or unfinished stage. Preserve completed output if only temporary link cleanup fails.
- [x] 1.3 Document the new result lifetime, optional file ownership, failure codes and decoder costs in the toolkit README. Check the documented context order against a temporary successful publication and a discarded stage.

## 2. Spectra and time-frequency evidence

- [x] 2.1 Implement the [spectral grid](specs/spectral-analysis/spec.md) using checked blocks. Verify the four known absolute windows of the cropped two-tone example, then a crop requiring a shorter final hop. Check an oversized explicit window, insufficient default support and invalid hop, FFT and band settings.
- [x] 2.2 Calculate one-sided line peaks, densities and linear averages with window metadata. Check the half-scale sine, integrated power, DC and Nyquist against analytic values. Verify that padding changes spacing without improving resolution, silence has no finite dB substitute and a near-unresolved pair is qualified.
- [x] 2.3 Estimate prominent lines, persistence and band background with explicit support and exclusions. Check seeded noise with and without a resolved line, the 6.02 dB change under amplitude doubling, an off-bin line and an insufficient background band.
- [x] 2.4 Add fundamental-relative matches and the optional alias hypothesis. Verify the 500 Hz series and unrelated 2130 Hz line, a 31 kHz hypothesis folding to 17 kHz and an unmatched 13 kHz control. Distinguish excluded bands, ambiguity and measured disagreement.
- [x] 2.5 Expose `spectrum` through Python and the thin CLI with optional streamed JSON detail. Extend CLI coverage to check actual source channel, frequency range, nondefault window and slice support against the generated signal before checking Python equality. Verify detail coordinates and summary-only cleanup.
- [x] 2.6 Add toolkit examples for choosing time versus frequency precision, interpreting levels and testing a possible fold. Run them from outside the checkout and compare units, peak and window counts with the fixture.

## 3. Event candidates and digital sequences

- [x] 3.1 Implement [per-channel event scanning](specs/artifact-candidates/spec.md) with bounded context, explicit effective thresholds and support. Verify the signed pair at 60000 and 61920 in [2, 0], the sustained step and decoys outside the selection. Move a read boundary through an event and check identical evidence without a duplicate.
- [x] 3.2 Track exact zero runs and contrast-based level drops separately. Check the 480-frame mute against the nonzero 40 dB reduction, a fade ending inside silence and a one-frame crop. Verify exact versus estimated bounds and missing flank disclosure.
- [x] 3.3 Add burst and ringing checks using the short-time measurements from section 2. Check onset, decay and frequency on the 3 kHz tail, a broadband burst without a tail and a steady tone without decay.
- [x] 3.4 Implement bounded adjacent sequence checks and explicit counter interpretation. Verify both intervals of an unaligned native repeat, a low-bit mismatch, periodic ambiguity, a three-value skip, a reset and the same signal without a declaration. Extend compressed coverage for decoded-only evidence and counter rejection.
- [x] 3.5 Group corroborating hits, assign stable source-bound keys, rank all eligible events and retain a limited summary plus requested full detail. Check equal-strength ties, a stronger late hit, exact omission counts and unchanged evidence at different limits. Verify that repeated zero runs cannot crowd out isolated events as duplicated blocks.
- [x] 3.6 Evaluate initial sensitivities against matched clean and injected signals using the design's one-to-one matching. Include intentional attacks, steady or silent controls, a masked or below-threshold mark and independent unflagged regions. Report misses, false alarms, duplicates, shortlist omissions and timing error separately. Recheck adjusted defaults with a fresh seed. Follow the [calibration protocol](../../../../docs/research/artifact-calibration.md) to compare thresholds, repeat lengths, ranking and spectral windows. Reserve whole recordings for later authorized validation.
- [x] 3.7 Expose `detect_events` and `events` with shared raw and selection handling, thresholds, repeat lengths, counter, limit and detail options. Check the installed CLI on the reordered raw example against known anchors and Python. Verify rejection of an unselected counter on short input, empty stdout on failure and no analysis side effects.
- [x] 3.8 Document search limits, sensitivity, ranking, sequence assumptions and evidence fields in the toolkit README. Run the examples with a limited summary and full local detail. Confirm the omitted event is recoverable with its source binding.

## 4. On-demand views

- [x] 4.1 Declare Matplotlib and load the headless renderer on demand. Document the editable reinstall and run it in `~/.venvs/audio-investigation` with `python -m pip check`. Confirm summary-only work creates no plot or project files without a display.
- [x] 4.2 Implement [waveform views](specs/signal-visualization/spec.md) with aligned panels and signed extrema. Check both polarities in one reduced column, a floating overshoot, a last-frame spike and a sample-level crop against independent source frames and amplitudes.
- [x] 4.3 Render spectrograms from section 2 with explicit scaling and bounded peak aggregation. Check a localized high-band burst against the contributing slice, a shortened last hop, shared color limits and the difference between digital silence and insufficient support.
- [x] 4.4 Expose `plot` in Python and the CLI and document full and cropped examples. Generate and inspect actual PNGs in a temporary directory. Verify channel order, absolute time, frequency and amplitude labels, reduction metadata, path and Python agreement. Check that a failed save or destination race publishes no partial image.

## 5. Candidate excerpts and listening transformations

- [x] 5.1 Add [candidate selection](specs/listening-excerpts/spec.md) to the toolkit. Reconstruct the scan binding and constrain only the requested context. Verify the solo, missing margin and retained event bounds. Reject replaced bytes, a changed raw clock, mismatched scan, unselected channel and out-of-range event before rendering.
- [x] 5.2 Connect the checked selector to `skill/scripts/listen.py` preparation. Extend the caller checks with a detected, reordered and cropped impulse. Decode the slowed padded copy, check placement near output frame 26400 and map its interval back to [60000, 60001). Verify padding has no source, the initial judgment survives and a rejected binding adds no item or charge.
- [x] 5.3 Exercise a candidate in a split overlap through the real planner. Check both item intersections and maps, single source coverage per matching view and separate presentation costs using existing run and budget helpers. Verify the private association stays out of concealed handoffs.
- [x] 5.4 Document the Python handoff and extend diagnostic guidance for a measured high band. Run the localized 17 kHz burst and matched 13 kHz control through the chosen band, −15 kHz shift and half speed. Check encoded 1 kHz amplitude, control rejection, common gain, temporal mapping and edge limits. Verify an unsuitable direct rate cannot silently lose the cue.

## 6. Specialist guidance and installed skill

- [x] 6.1 Update `skill/SKILL.md` and cross-link the signal, diagnostic and presentation references. Walk through simple impression, metadata, narrow measurement and plot requests from the installed layout. Check that only the needed guidance and operations run.
- [x] 6.2 Add `skill/references/artifacts.md` with detector selection, context, controls, follow-up and interpretation examples. Exercise “Where is the click?” outside a limited shortlist and “Was that a dropout?” on an intentional mute. Check actual frames and channels, uncertainty and separate consideration of missing delivery.
- [x] 6.3 Add `skill/references/spectra.md` with resolution, leakage, background, interference, alias and view selection guidance. Exercise a high-band question with and without listening. Verify source measurements, prompted-only observations when delivered, and no invented impression or attempt when presentation is unavailable.
- [x] 6.4 Update the root README and `docs/listening-evaluation.md` with repeatable prompts, controls and remaining release limits. Check the documented commands and inspect coverage from a mixed request. Preserve prior judgments and let only actually measured matching intervals receive numerical credit. Document and verify the [placement study](../../../../docs/listening-evaluation.md#compare-event-positions) offline, including matched controls, mapped centers and actual rendered cost.

## 7. Integrated verification

- [x] 7.1 From an unrelated temporary directory exercise installed Python, CLI and skill on one fresh multichannel file. Follow a known marker from the scan through both views and a contextual copy. Compare the actual selections, original hashes, output files and mapped positions. Record environment and decoder versions.
- [x] 7.2 Profile a short and longer generated scan, spectrum, requested detail and overview at fixed settings. Confirm bounded working storage and a bounded number of summary records as duration grows, including a dense event stream. Exercise a recoverable allocation failure through the CLI with no partial publication or silent reduction.
- [x] 7.3 Exercise the installed combined workflow with actual receipt when available and separately with unavailable or lost delivery. Check first versus prompted judgments, blind isolation, coverage gaps and unchanged accounting semantics. Record unavailable live observations as outstanding and distinguish simulated delivery. Where isolated listening is available, compare placements per verified path. Separate cue misses, false alarms and timing error from delivery failures. Keep outstanding replications in [open questions](../../../../docs/open-questions.md).
- [x] 7.4 Run `python -m unittest discover -s toolkit/tests` and the [installed caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline) once in WSL. Record results, skips and remaining limits. Confirm existing inspection, default analysis, rendering and recovery contracts still hold.

### Section 7 verification, 13 December 2026

Used Ubuntu 26.04 LTS on WSL2, Python 3.14.4 in the existing venv, editable
toolkit 0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1 and Matplotlib 3.11.2.
SoundFile 0.14.0 with libsndfile 1.2.2 decoded the PCM WAV. FFmpeg and
FFprobe reported 8.0.1-3ubuntu2. Used the installed skill and CLI from a
private directory under `/tmp` with `PYTHONPATH` and `DISPLAY` unset.

**7.1 — Marker and source identity.** Generated 115200 three-channel
48 kHz PCM16 frames with low random noise and three impulses. Only the
+26000 sample on channel 2 at [49297, 49298) belonged to the scan of
[24000, 96000) in order [2, 0]. The scan found that one impulse.
Python summaries after close and CLI JSON agreed apart from requested
paths. Both detail record sets and both pairs of PNG hashes matched.
Checked the unchanged source SHA-256 against each result and both
verified listening copies.

- Inspected both PNGs. Waveform column 351 covers [49272, 49344) and
  retains +0.793457 FS. The 0–6 kHz spectrogram peak matched the streamed
  density in Hann slice 104, [48960, 49440), among 299 slices at hop 240.
  Only the source samples give the exact position.
- The installed candidate handoff selected channel 2 over [41497, 60697).
  At quarter speed and 24 kHz with 2400 leading silent frames, the decoded
  40800-frame WAV peaked at frame 18000 (0.75 s). Output [18000, 18002)
  mapped back to [49297, 49298). Padding mapped to no source.

**7.2 — Duration and memory.** Profiled fresh installed CLI processes
with GNU time (maximum RSS, one OpenBLAS thread). Used the first 8 s
and all 80 s of one mono 48 kHz PCM16 WAV. NumPy `default_rng(713)`
drew int16 words uniformly from −150 through 150. Set every 480th word
from frame 241 to +22000. Used default detectors with limit 5 and the
same 480/240 Hann grid and 0–6 kHz band as above.

| Operation | Peak MiB, 8 s / 80 s | Stdout bytes, 8 s / 80 s |
| --- | --- | --- |
| Events | 42.37 / 42.37 | 9050 / 9129 |
| Events with detail | 42.36 / 42.69 | 9076 / 9156 |
| Spectrum | 43.26 / 43.13 | 4430 / 4435 |
| Spectrum with detail | 43.31 / 43.32 | 4458 / 4464 |
| Waveform | 80.20 / 80.14 | 1732 / 1743 |
| Spectrogram | 86.34 / 86.23 | 3433 / 3448 |

Verified all 800 / 8000 impulse anchors in detail, five retained and
795 / 7995 omitted. Both spectra returned one channel and no prominent
lines. Detail covered all 1599 / 15999 slices through the exclusive stop.
Export preserved each summary apart from its path. Event and spectral
files grew from 0.60 to 6.05 MiB and 4.36 to 43.60 MiB respectively.
Both views kept 1000 columns, with 61 spectrogram rows and up to 2 / 16
slices per column. The measurements agree with the bounded read context,
lag state, top-K heap, per-bin accumulators and fixed raster in the code.
These measurements apply to the tested WAV settings. Other decoder
storage costs still apply.

With a 256 MiB address-space limit, requested spectral detail for channel
2 of the first fixture with a 480-frame window, 67108864-point FFT and
0–1 Hz band. Allocation failed with exit 1, `resource_exhausted` JSON on
stderr, empty stdout, unchanged input and an empty destination directory.
No reduced result was returned.

**7.3 — Receipt and recovery.** On the WSL `functions.exec` path, received
two identifiable audio results and saved both judgments. The full 2.4 s
equal-weight mono mix was judged before opening the marker key, scan or
plots. The fixture design was known. Adding the prompted 1.7 s solo
preserved the first judgment. Both views had unity gain and complete
judged coverage.
The ledger charged 230400 then 163200 estimated bytes, including padding,
with no reservations left. A separate level check credited [49000, 49480)
on the verified solo only. Measurement and resume preserved both answers
and the balance.

- With presentation withheld for a separate channel 1 request over
  [96000, 110400), the scan located frame 100000. That solo remained
  unheard with no preparation, attempt or charge.
- Simulated loss after dispatch with the installed JavaScript caller,
  substituted transport and temporary stores. Three 7200-frame prompted
  windows overlapped by 1200 frames each. With only the outer two judged,
  [48697, 53497) remained unheard even after numerical inspection.
  Two resumptions offered only the missing middle item and kept the
  simulated mix and three attempts charged once each (432000 bytes total).
- Verified opaque protected handoff and rejection of early key access,
  coverage disclosure and sighted additions. Offline placement checks
  passed eight blocks each at 24 and 16 kHz, including controls, mapped
  centers and estimated totals of 16588800 and 11059200 bytes. No isolated
  listening contexts were available. Live misses, false alarms and timing
  errors remain unscored. See [outstanding replications](../../../../docs/open-questions.md#can-the-combined-workflow-be-replicated-without-prior-clues).

**7.4 — Regression checks.** One WSL run of
`python -m unittest discover -s toolkit/tests` passed all 139 tests,
including inspection, MP3 decoding, default analysis, rendering and
recovery. All 12 [installed caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline)
passed outside the checkout with Node 24.18.0, including pre-call
rejection, retry accounting and separate concealed review. Neither suite
skipped any tests. `pip check` found no broken requirements. The caller
suite simulates transport and native delivery. Only the two sighted
items above exercised actual receipt.
