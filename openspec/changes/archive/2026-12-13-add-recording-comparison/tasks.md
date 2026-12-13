# Tasks

Use the [design and independent checks](design.md#8-verify-the-measurements-and-their-use)
in `~/.venvs/audio-investigation` under WSL. Generate small recordings
and independent keys in temporary workspaces outside the checkout.
Reuse existing coverage for one-source behavior. Keep the detector study
and its reserved material separate.

## 1. Bind two inputs and preserve the original comparison

- [x] 1.1 Expose Python `compare` with [two selections and ordered source pairs](specs/recording-comparison/spec.md). Verify whole-file solos, reordered unequal layouts, unmapped channels and rejection of missing, repeated or unselected endpoints. Check independent digests, roles, raw settings and decoded timeline caveats using existing input fixtures.
- [x] 1.2 Share bounded original statistics and paired moment reductions. Verify the extra tail changes only full-selection measurements, DC survives subtraction and a silent or constant side gives the appropriate undefined results. Run the existing statistics checks after factoring shared code.
- [x] 1.3 Return a source-bound, strict JSON result with per-view operations and support. Check that the summary survives both closes, cannot be changed through an earlier snapshot and leaves the input hashes and directory unchanged. Confirm unlike rates keep native results with no pointwise pairing.
- [x] 1.4 Document the Python example, A-minus-B convention, channel mapping and coverage in `toolkit/README.md`. Run the example from an unrelated temporary directory and verify both source indices and the signed values against the fixture key.

## 2. Establish the timing grid and overlap

- [x] 2.1 Implement [exact two-source maps](specs/recording-alignment/spec.md) and conditional supplied delays. Check the nonzero crop origins, signed delays in both directions, leading and trailing losses and the transition from one remaining pair to no overlap. Verify no synthetic samples enter the count.
- [x] 2.2 Measure paired residuals across reads. Check the +0.25 FS injection at B frame 108120 against its clean control, including A frame 60000, residual sign, exact count, RMS and peak tie handling. Confirm the original comparison is unchanged.
- [x] 2.3 Add opt-in bounded conversion and record both filters, rate ratios, delays and dropped edges. Verify passband and fold controls, unsupported conversion and insufficient interior. Move a read seam across a marker and check the fractional B position and covering interval independently.
- [x] 2.4 Document the timing origin, positive B delay and nominal versus filter support. Reproduce the 44.1/48 kHz mapping example using the public result and check that unequal clocks are never silently converted.

## 3. Estimate a delay and isolate optional gain matching

- [x] 3.1 Implement [bounded signed correlation](design.md#4-require-evidence-for-one-delay) over actual reference overlap. Check the delayed inverted broadband pair at +37, its reversal and an interior zero delay. Verify estimation alone changes no samples and explicit alignment gives the predicted correlation, level difference and unflipped residual.
- [x] 3.2 Implement support, competing peak, boundary and consistency decisions with reasons and uncertainty. Exercise periodic and repeated alternatives, featureless and unrelated references, a peak on the limit and conflicting thirds. Check the specific status, alternate evidence and absence of an applied shift or dependent result.
- [x] 3.3 Bind explicit reference intervals and channels to the original target origins. Check the lead-in's +40 becomes +120 on every mapped channel while a later +24-frame discrepancy survives. Flag an unrelated target despite the strong reference. Confirm a failed reference never switches to the target, and target reuse is disclosed.
- [x] 3.4 Verify the independently sampled 10 ms mixed-rate case recovers +441 comparison frames and maps the difference to both originals. Compare the native, converted zero-shift and aligned results to check their separate support and transformation history.
- [x] 3.5 Add the optional positive gain fit on one named pair and interval. Verify the twofold correction leaves the later 6.0206 dB deficit, preserves other channels' balance and keeps the raw and unscaled evidence. Check refusal on a silent reference.
- [x] 3.6 Document how to choose independent timing and gain references and read the measured, supplied and withheld results. Run one supported and one ambiguous example and check their stated limits against the actual summaries.

## 4. Compare spectra and events on the originals

- [x] 4.1 Add [spectral comparisons](design.md#5-compare-the-original-spectral-and-event-evidence) with physical apertures, common bandwidth, line evidence and qualified band-power differences. Verify the two-rate 1 kHz example and retain single-side findings when a compatible delta lacks support. Document the settings and limitations with that example.
- [x] 4.2 Expose the complete scored detector stream internally without changing the existing scan. Implement bounded candidate association with original IDs, support and elapsed-time tolerance. Run existing event checks and verify that changing the display limit cannot hide a valid counterpart from the comparison counts.
- [x] 4.3 Exercise ambiguous attacks, a controlled one-sided event, an unsupported region and an event beyond overlap. Check both anchors and the signed time remaining after the reference shift. Document how to trace an omitted candidate and why unmatched detections leave the cause open.
- [x] 4.4 Check a long generated scan once with fixed settings and a late residual peak. Record resource use separately from decoder storage. Verify complete counts, bounded summaries, index cleanup and explicit failure without truncation on a simulated storage error.

### Section 4 verification, 13 December 2026

Used fresh WSL2 processes outside the checkout with Python 3.14.4,
editable toolkit 0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0,
libsndfile 1.2.2, SQLite 3.46.1 and one OpenBLAS thread. Compared two
mono 48 kHz s16le inputs at zero shift. Set each sample to +4096
except for +12288 impulses every 480 frames starting at frame 241.
Changed B's last impulse to +20480. Used 100 ms Hann windows in 900–1100 Hz,
the default revision 1 scans, 1 ms tolerance and a display limit of five.

| Observation | 5 s | 300 s |
| --- | ---: | ---: |
| Peak process RSS through input validation, KiB | 40,664 | 40,844 |
| Peak process RSS through comparison, KiB | 51,428 | 51,480 |
| Comparison time, seconds | 0.37 | 18.52 |
| Temporary index bytes at close | 827,392 | 49,172,480 |
| Serialized summary bytes | 44,182 | 44,413 |
| Complete windows per side | 99 | 5,999 |
| Unique matches / omitted examples | 500 / 495 | 30,000 / 29,995 |

Both raw inputs used direct reads with no decoder scratch files.
Compressed input storage remains separate. These process high-water
marks include Python and the decoder. The index used a 2 MiB page cache
and held all 60,000 long-scan hits on disk. Both summaries kept five
chronological matches. The long scan measured −0.25 FS at frame
14,399,761 on both sides and RMS 0.25/√14,400,000 FS. Checked input
hashes and index directory removal. A separate three-page SQLite limit
forced `SQLITE_FULL` during B's scan. The comparison returned `io_error`,
removed its index and produced no partial result.

## 5. Produce requested views and matched excerpts

- [x] 5.1 Add checked comparison reuse for exports. Verify a replaced B, altered raw interpretation or incorrect pair prevents output before rendering. Keep the earlier result usable and check that neither source can serve as a destination.
- [x] 5.2 Implement [paired waveforms and spectrograms](specs/signal-visualization/spec.md). Verify original and shifted marker times, absolute frame and cell mappings, common scales and unmatched tails. Inspect a headless output of each kind and confirm unsupported or unrequested views leave no image.
- [x] 5.3 Implement [matched excerpts](specs/listening-excerpts/spec.md) from both original selections. Check inward rounding at unequal rates, the disclosed context loss, a passage with no shared boundaries and the two exact 24 kHz marker positions after independent alignment.
- [x] 5.4 Share group gain, encoding and staged publication for the two outputs. Decode both WAVs to verify sign, headroom and the original level ratio after a numerical gain fit. Check an excluded cue, a late second-path collision and source validation failure leave no partial pair. Run existing rendering checks.
- [x] 5.5 Add Python plot and listening examples to the toolkit guide. Run both against the generated crops and verify only the named files appear, the reported paths and maps agree with them and preparation creates no listening obligation.

### Section 5 verification, 13 December 2026

Ran the toolkit guide examples outside the checkout in WSL with the
editable toolkit 0.1.0.dev0, Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1,
Matplotlib 3.11.2 (Agg), SoundFile 0.14.0 and libsndfile 1.2.2. Used
48 kHz PCM16 crops with a seeded broadband lead-in on channel 1,
A channel 2 at frame 60000 and B channel 0 at frame 108144. The lead-in
gave +120 frames. The original waveform placed the peaks at 250 and
253 ms. The aligned spectrogram traced the peak windows to [57600, 62400)
and [105720, 110520). The 24 kHz copies retained the move at output
frames 1200 and 1212. Checked both PNGs, WAV digests and decoded samples,
unchanged inputs and exactly four named outputs. No presentation or
listening work was started.

## 6. Connect the CLI and personal skill

- [x] 6.1 Wire [the comparison command](specs/offline-signal-analysis/spec.md) to the public API. Extend CLI checks with the asymmetric raw crop and decoys. Verify the expected mapped values before JSON parity, and distinguish invalid options, a B input error and syntax errors by exit, stdout and stderr.
- [x] 6.2 Forward the timing, conversion, gain, spectrum, event and export controls. Exercise the documented lead-in command, a requested aligned image on ambiguous input and a matched export. Check actual settings, support, files and no substitute output. Verify the original commands still accept their existing flags.
- [x] 6.3 Add a concise skill route and specialist comparison reference. Update the root README and `docs/listening-evaluation.md` with numerical, moved-cut and unrelated-take prompts. Check the chosen sources, methods, assumptions and distinctions between observation and explanation without starting presentation.
- [x] 6.4 Add the sighted matched preparation action with verified source maps, shared gain and opaque item IDs. Extend caller checks for a transformed pair and incomplete delivery. Verify earlier answers, per-member coverage and outstanding work survive, no clues enter concealed work and measurements grant no listening credit. Document the handoff and unavailable-path behavior.

### Section 6 verification, 13 December 2026

Used the editable WSL toolkit 0.1.0.dev0 with Python 3.14.4, NumPy 2.5.5,
SciPy 1.18.1, Matplotlib 3.11.2, SoundFile 0.14.0, libsndfile 1.2.2,
SQLite 3.46.1 and Node 24.18.0. All 59 focused toolkit and seven caller
checks passed. The installed CLI matched Python on the asymmetric raw
crop outside the checkout. The lead-in recovered +120 frames and left
the +24-frame move. The unrelated take gave unreliable timing.

Checked the documented skill commands with generated inputs and isolated
temporary state. Mixed-rate windows kept shared boundaries. An unavailable
fit left no new run. Replacing B at close preserved prior work and added
no items. Simulated partial delivery retained the first judgment and
left the missing member pending and charged. No live presentation or
independent listener evaluation took place.

## 7. Check the installed workflow

- [x] 7.1 From outside the checkout use one fresh keyed pair through installed Python, CLI and skill. Trace a difference through the original and aligned summaries, both requested plots and the decoded excerpts. Check unchanged originals, environment and decoder versions, actual output paths and cleanup.
- [x] 7.2 Exercise the combined skill with missing presentation and separately with verified delivery when available. Record heard, measured, inferred and unresolved scope. Mark simulated or unavailable live observations explicitly and confirm the numerical path still completes.
- [x] 7.3 Run the toolkit and skill test suites once for final integration and `openspec validate add-recording-comparison --strict`. Record outcomes and outstanding limitations, including provisional alignment criteria and the separate detector shortlist decision. Confirm generated evidence and run state remain outside the repository.

### Section 7 verification, 13 December 2026

**7.1 — Installed workflow.** I ran the editable toolkit 0.1.0.dev0
(`compare` revision 4), CLI and linked personal skill from a private
directory under `/tmp` in WSL2. Used Python 3.14.4, NumPy 2.5.5,
SciPy 1.18.1, Matplotlib 3.11.2 (Agg), SoundFile 0.14.0, libsndfile
1.2.2 and SQLite 3.46.1. Wrote fresh 48 kHz PCM16 WAVs with Python
`wave` and a separate key (seed 731213). Moving B’s impulse changed
exactly two PCM words relative to the control. I checked the other
tracks, louder decoys and input SHA-256 digests. CLI and Python agreed
after close, including the original view with and without alignment.

| Measured on the originals | A channel 2 | B channel 0 |
| --- | ---: | ---: |
| Selection in frames | [48000, 96000) | [96000, 144000) |
| Impulse frame | 79200 | 127254 |
| Signed amplitude in FS | −0.5 | −0.25 |
| Elapsed time in ms | 650 | 651.125 |

The ±480-frame search used channel 1 at A [24000, 48000) and
B [72080, 96000). Each third supported a B delay of +96 frames
relative to the crop starts. The full lead-in gave correlation +1
over 23,904 pairs. The next peak was +0.021 at −468 frames.
B’s impulse was 54 frames later at zero shift, outside the 1 ms
event tolerance. After alignment it matched 42 frames earlier
(−0.875 ms). The control gave zero separation.
The −0.5 FS A-minus-B extremum at A 79200 paired with B 127200
before and B 127296 after alignment. Paired counts fell from 48,000
to 47,904, excluding B’s first and A’s last 96 frames. The RMS
difference stayed at +6.0206 dB.

I inspected both PNGs and checked all four reported paths in the
temporary `outputs/` directory. `original.png` placed the waveform peaks
in columns 650 and 651. In `aligned.png` the peak spectral cells mapped
to A [76800, 81600) and B [124896, 129696). The 100 ms Hann windows
cannot resolve the move. I decoded the 24 kHz mono exports `a.wav`
and `b.wav` from aligned A [52800, 91200) and B [100896, 139296).
Each had 19,200 frames at unity gain. The peaks at 13200 and 13179
(−7782 and −3891 in PCM16) mapped back to the keyed impulses.
Both WAV digests matched. Only the four requested files appeared.

**7.2 — Combined skill.** Followed the
[sighted handoff](../../../../docs/listening-evaluation.md#check-a-sighted-handoff)
on the same pair.

- **Presentation withheld (simulated text-only path).** Both full
  selections remained unheard. No preparation, run, ledger, reservation
  or attempt was started. The comparison completed and its JSON matched
  the later run byte for byte.
- **Heard (live).** Received each 24 kHz normal-speed solo separately
  through the installed caller and `audio()`. Saved both one-second
  judgments before opening the key, measurements or plots. The fixture
  design was known. I heard a brief pop in A and a faint click in B.
  I heard a click in each prompted 0.8 s matched excerpt as well.
  I could not resolve the timing difference by ear.
- **Measured.** Both full selections were measured. The channel 1
  lead-ins supplied timing only and remained unheard. Both prompted
  copies matched the exported WAV hashes.
- **Delivery.** Measurement and preparation preserved both initial
  answers and the 192,000-byte charge. After A’s follow-up, B’s
  remained pending. Once B arrived, all four receipts matched saved
  answers covering their full intervals. The ledger recorded 345,600
  estimated bytes with no reservations or outstanding items.
- **Inferred and unresolved.** Transferring the lead-in delay to the
  targets puts B’s marker earlier, assuming stable clocks and a common
  timing relationship. Target correlation was weak. The measurements
  alone cannot establish a shared cause, device latency or polarity.
  This sighted check leaves human audibility and preference open.

**7.3 — Integration and limits.** One full run passed all 176 toolkit
tests and all 14 installed skill tests with no skips. The caller tests
used Node 24.18.0 and simulated delivery. FFmpeg and FFprobe were
8.0.1-3ubuntu2. `pip check` found no broken requirements and
`openspec validate add-recording-comparison --strict` passed. I rechecked
the input hashes and empty scratch directory, then removed the generated
workspace. The reviewed run was also removed. The conversation ledger
remains under `/tmp`. No evidence or run state entered the checkout.

Revision 1 alignment screening remains provisional. One frame is the
search resolution, with no accuracy guarantee on field recordings.
The [detector decision](../../../../docs/research/artifact-calibration.md#release-decisions-on-13-december-2026)
is separate. Keep revision 1. General shortlist quality remains open,
and neither family-first ranking nor wider repeat search has qualified.
This check used no reserved study material.
