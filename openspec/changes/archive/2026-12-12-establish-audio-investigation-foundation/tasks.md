# Tasks

Use small generated fixtures in temporary workspaces. Add focused `unittest`
cases under `toolkit/tests/` alongside the behavior they protect. Reuse
fixtures and reserve installed-command checks for actual integration.

## 1. Installable toolkit

- [x] 1.1 Add `toolkit/pyproject.toml`, the `src/audio_investigation/` package and unpinned runtime dependencies from the [design](design.md). Document activation and editable installation in the toolkit README. Verify the documented install, `python -m pip check` and an import from outside the checkout in the existing WSL environment.

## 2. Read-only lossless input

- [x] 2.1 Implement context-managed `open_audio`, source metadata, content-based dispatch and `AudioError`. Start with a generated integer WAV. Check the digest against the fixture bytes, replacement at the same path, unchanged originals on success and failure, and distinct missing-file and unsupported-format errors.
- [x] 2.2 Complete RIFF/WAVE and extensible WAVE validation and decoding per [recording-input](specs/recording-input/spec.md). Use independently packed samples to verify declared and unknown channel roles, exact 32-bit low bits and float values above unity. Check a truncated final frame, a contradictory mask and non-finite data.
- [x] 2.3 Add FLAC handling with precision and frame-count checks. Verify a generated 24-bit file under a misleading suffix against the original signed words, including −1 and both extremes. Check that a short decode cannot satisfy a known longer total.
- [x] 2.4 Add `RawPCM`, explicit byte order and interleaving validation. Test known big-endian bytes and packed 24-bit input, the time basis under two supplied rates, and rejection of missing fields, partial frames and container conflicts.
- [x] 2.5 Document the supported encodings, raw field values and failure categories in the README. Run the raw example against a small temporary payload and confirm it reports the supplied interpretation.

## 3. Source selections and Python results

- [x] 3.1 Implement `source.select` and the native and binary64 sample views per [source-selection](specs/source-selection/spec.md). Reuse the lossless fixtures to check full-scale references, adjacent integer values, default channel order and a final one-frame mono read with shape (1, 1).
- [x] 3.2 Implement absolute bounds, channel mapping and `summary()`. Test a crop and channel reorder with known multichannel markers. Check the returned values, original frame and channel positions, seconds, operations and digest. Verify a subsequent full read retains the original order.
- [x] 3.3 Reject invalid indices before slicing. Check that negative, empty or overlong ranges and duplicate or missing channel positions report selection errors without returning partial results.
- [x] 3.4 Document Python usage, context lifetime, units and indexing. Execute the example and verify the returned arrays and JSON-compatible summary remain usable after close.

## 4. Compressed evidence

- [x] 4.1 Add single-frame Zstandard detection, streaming expansion, completion checks and temporary-file cleanup. Compare wrapped WAV, FLAC and described raw inputs with their direct inputs for sample and coordinate equality while checking the outer digest and unwrap record.
- [x] 4.2 Exercise the wrapper boundary with incomplete or trailing data, a nested wrapper and a disallowed inner format. Verify failure releases temporary resources, leaves the input intact and exposes no partial recording.
- [x] 4.3 Add MP3 probing and sequential decoding using the host tools. With a short generated variable-bitrate MP3 without a Xing header, compare the emitted count and a late window to a separate linear decode. Check the lossy timing limitation, decoder version and unavailable native words.
- [x] 4.4 Handle missing host tools, failed decoding and partial output. Verify MP3 failures propagate with the correct codes, temporary output is released and a WAV still opens without FFmpeg on the path.
- [x] 4.5 Document the wrapper policy, MP3 prerequisites, decoded frame origin and temporary storage costs. Run a wrapped and an MP3 example and confirm each summary identifies the supplied file and its interpretation.

## 5. Thin CLI and standalone verification

- [x] 5.1 Register `audio-investigation inspect` and bind its options to the public API from [offline-recording-access](specs/offline-recording-access/spec.md). Exercise non-default raw settings, a nonzero start and reordered channels together. Check the selected bounds and channel indices independently and compare the single stdout JSON object with the Python summary.
- [x] 5.2 Implement CLI error handling. Verify an invalid selection preserves the Python code and message on stderr with empty stdout and exit 1, and malformed syntax exits 2 with usage guidance.
- [x] 5.3 Document the command, JSON fields, exit behavior and test invocation. Reinstall the entry point, then run the documented command on a new generated file from an unrelated temporary directory. Verify no project, hardware, service, presentation path or persistent output is needed.
- [x] 5.4 Run `python -m unittest discover -s toolkit/tests` and record the actual Python, toolkit, decoder and dependency versions with the verification results. Check that only reusable package, guidance and test files remain in the checkout and all generated evidence stayed in temporary workspaces.

### WSL verification, 2026-12-12

All 25 tests passed, including the MP3 integration checks. `python -m pip check`
found no broken requirements. From a temporary directory, the installed
command matched Python for the documented WAV and raw PCM examples. Invalid
selection and malformed syntax produced exits 1 and 2 respectively with
empty stdout. The inputs remained unchanged and no sidecars or generated
recordings were left in the checkout.

- Python 3.14.4, audio-investigation 0.1.0.dev0, NumPy 2.5.5
- SoundFile 0.14.0, libsndfile 1.2.2, FFmpeg and FFprobe 8.0.1-3ubuntu2
- zstandard 0.26.0, libzstd 1.6.0
- cffi 2.1.1, pycparser 3.12, typing-extensions 4.16.0
