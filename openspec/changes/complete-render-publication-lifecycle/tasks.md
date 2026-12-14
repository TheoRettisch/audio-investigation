# Tasks

## 1. Validate immediate rendering before the first publication

- [x] 1.1 Extend `toolkit/tests/test_render.py` with a deterministic replacement after WAV staging. Confirm the current Python call returns before the error and leaves a WAV. Make the regression check the error from the call itself, independently of `open_audio()` exit, and the absence of output and staging files.
- [x] 1.2 Revalidate distinct open sources after the full group is staged in `_render.py`. Exercise a change to the earlier source during the last encode. Verify `io_error`, no published member and intact replacement bytes. Run the existing successful render and shared-gain cases.
- [x] 1.3 Document the immediate publication point in `toolkit/README.md`. Check that the existing single and group examples still return the same result shapes and usable files while inputs remain open.

## 2. Support publication after source closure

- [x] 2.1 Export the outer `render_output()` context and its single-use `stage()` operation using the existing staging stack and group defaults. Verify with a focused Python check that paths remain absent through source closure and that successful exit yields the described WAVs in order at one gain.
- [x] 2.2 Cover a source replacement after the public staging call in `test_render.py`. Verify failure on source exit cancels the entire group. Check that a propagated caller exception and rejected context reuse cannot publish unfinished copies.
- [x] 2.3 Add the nested example and failure handling to the toolkit guide and public docstrings. Run the example on temporary inputs and verify the reported mappings and file digests after exit.

## 3. Check publication across callers

- [x] 3.1 Run the existing CLI source-change and cleanup checks and the matched-pair close and conflict checks. If the new check catches the CLI fixture too early, move its replacement to summary serialization so it still exercises final source validation. Verify empty stdout on failure and preservation of competing files, including a replacement during rollback.
- [x] 3.2 Run the focused split-preparation and recovery checks. Confirm already registered work survives an interrupted append and no new publication boundary spans checkpoint writes.
