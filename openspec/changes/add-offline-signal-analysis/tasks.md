# Tasks

Use `~/.venvs/audio-investigation`, temporary standalone workspaces and
the [design's verification criteria](design.md#7-check-the-calculation-and-its-callers-independently).
Reuse existing input, CLI and listening checks. Add focused checks only
for new failure mechanisms. Keep generated recordings and reports outside
the repository and skill installation.

## 1. Source-bound Python statistics

- [ ] 1.1 Add a private bounded read path sharing `Selection` validation, word conversion and column mapping. Verify a multi-block crop with reordered channels and a final partial block against independently packed samples. Run the existing input checks for unchanged reads and failures.
- [ ] 1.2 Expose `analyze(selection)` and its independent result. Retain `Selection.summary()`, source and selected durations, units and method versions. Verify full and cropped results survive source close. Extend existing wrapped raw and MP3 checks for outer identity, decoded frame scope, actual measured values and applicable limitations without duplicating decoder tests.
- [ ] 1.3 Implement [per-channel levels](specs/signal-statistics/spec.md) with stable accumulation and strict numeric status reporting. Check the offset example, unity-peak sine, one-frame float over unity and a finite extreme that would overflow or underflow a naive square. Verify arithmetic failure cannot publish fabricated levels.
- [ ] 1.4 Count native PCM endpoints and distinguish nominal float or decoded MP3 hits and overs. Verify both asymmetric endpoints and a neighbouring code at the recorded width, including adjacent high 32-bit values. Confirm no peak normalization or clipping inference.
- [ ] 1.5 Compute per-channel and simultaneous zero counts and first-channel pair results. Check staggered zeros, one silent channel, mono, a constant and a reordered inverted pair with unequal levels. Add a DC shift to distinguish Pearson correlation from uncentred similarity. Check the signed difference independently.
- [ ] 1.6 Document the standalone Python example, lifetime, source coordinates, FS, dBFS and clipping interpretation in `toolkit/README.md`. Run it from outside the checkout and check the original digest and absence of sidecars.

## 2. Windowed levels and dynamics

- [ ] 2.1 Accumulate complete selection-relative RMS windows and accept an optional finite `quiet_dbfs`. Check the inclusive boundary, requested versus absent threshold, non-finite rejection and a crop crossing a read boundary with an incomplete tail. Verify full-interval statistics still include the tail.
- [ ] 2.2 Compute crest factor and nearest-rank P90–P10 spread with supporting percentiles and counts. Check the two-level example, the nine-to-ten window boundary and a zero lower decile. Verify quiet threshold changes cannot remove windows from the spread.
- [ ] 2.3 Document the window grid, zero and short cases, reference convention and limits of the dynamics description. Verify the worked example distinguishes crest factor, spread and a quiet-window count.

## 3. Integrated loudness

- [ ] 3.1 Bind the [supported rate and role profile](specs/integrated-loudness/spec.md) to selected source indices. Check disclosed mono and stereo assumptions, an unlabelled multichannel subset, an unsupported clock and LFE alone. Confirm unsupported loudness preserves the other measurements.
- [ ] 3.2 Add rate-specific K-weighting with state carried across reads and reset at the crop start. Form complete 400 ms blocks at 100 ms hops. Verify the first-block boundary, a tone confined to the incomplete tail and independence from louder material outside a crop.
- [ ] 3.3 Apply channel power weights and both gates, including thresholds, counts and no-survivor reasons. Check the 997 Hz reference, inverted duplicate gain, a nonzero below-gate tone and a reordered declared layout. Change LFE alone and compare isolated side and front contributions against the 1.41 power ratio.
- [ ] 3.4 Cross-check an off-reference frequency at a non-48 kHz rate and the EBU relative-gate sequence with the independent meter and tolerances in the design. Confirm the selected rates with small generated probes. Record versions and deviations without adding a runtime meter dependency or a long routine test.
- [ ] 3.5 Document the LUFS method, supported rates and roles, startup, tail handling, exclusions and limitations. Run an example with no complete block and one with an ambiguous layout and verify distinct reported reasons.

## 4. Results, export and command-line access

- [ ] 4.1 Complete the [summary and optional detail](specs/offline-signal-analysis/spec.md). Check strict JSON on silence and short input, explicit units and reasons, and the absence of sample or window series in the summary. Match exported bounds and gate decisions to a known nonzero crop.
- [ ] 4.2 Publish `result.write_details(path)` only to a new path. Exercise a source alias, occupied destination and interrupted write. Check intact originals and existing outputs, actionable error codes and cleanup of unfinished files.
- [ ] 4.3 Add `audio-investigation analyze` using the shared input arguments and public Python operations. Extend `test_cli.py` with the specified raw [7, 11) crop and channels [2, 0]. Check the actual indices, durations, unequal peak and RMS, signed difference, units and quiet threshold against fixture values before comparing stdout with Python.
- [ ] 4.4 Verify analysis failure propagation through the command. Include invalid selection, malformed data beyond a requested crop and an unsuccessful detail request. Check empty stdout, matching error and exit 1, no partial output and distinct usage errors. Reuse coverage of shared parsing and individual decoder failures.
- [ ] 4.5 Document installed CLI and Python equivalents, output fields, file ownership, errors and resource costs. Run both examples in a fresh directory, including `--details`, and check summary agreement and the exact set of files created.

## 5. Existing skill and user guidance

- [ ] 5.1 Extend `skill/SKILL.md` discovery and routing and add `skill/references/signal-analysis.md` with the decision guidance in the design. Update diagnostics and presentation cross-references. Walk through metadata-only, numerical-only and simple impression prompts to verify each takes the appropriate path.
- [ ] 5.2 Exercise the installed skill on the design's three-channel time request. Inspect the actual invocation and verify channel 2, frames [48000, 76800), RMS near −9.0309 dBFS, correct reference and no unrelated report or listening work. Check that an isolated endpoint and ambiguous loudness are qualified in the answer.
- [ ] 5.3 Exercise a combined request with presentation unavailable. Verify separate measured and unheard scope, no invented receipt or charge, and no numerical credit for a different view. Check a sighted diagnostic follow-up preserves the initial judgment and that blind guidance keeps measurements out of the listener context.
- [ ] 5.4 Update `README.md` and the installed evaluation guidance with repeatable numerical and missing-presentation examples. Check that supported analysis is discoverable, detail stays local and later event, spectrum, plot and alignment work remains identified as pending.

## 6. Integrated verification

- [ ] 6.1 Run `python -m unittest discover -s toolkit/tests` and the documented skill checks once in the WSL environment. Confirm existing inspection, rendering, coverage and listening checks still pass. Record versions, results, any skipped checks and unresolved limitations.
- [ ] 6.2 From an unrelated directory exercise the installed API, command and skill on the same fresh recording without a project, hardware, service or presentation path. Verify source identity, actual measured scope, numerical agreement, evidence boundaries and cleanup. Record any unavailable live skill check as outstanding.
