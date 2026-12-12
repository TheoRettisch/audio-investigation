# Tasks

Use the existing WSL environment and temporary workspaces outside the
checkout. Follow the [design](design.md) for proposed defaults and test
tolerances. Reuse the foundation's input and selection coverage. Add focused
checks where a new transformation, caller or state transition can fail.

## 1. Listening copies and source coordinates

- [x] 1.1 Add SciPy to the toolkit dependencies and document the editable reinstall. Run the documented installation and `python -m pip check` in `~/.venvs/audio-investigation` and confirm imports outside the checkout.
- [x] 1.2 Implement public rendering from an open selection and a separate [listening result](specs/listening-excerpts/spec.md). Verify full and cropped WAV output, intact source summary, ordered operations, actual dimensions, digest and unmodified originals. Reuse compressed fixtures to check propagation of the decoded timeline and outer identity.
- [x] 1.3 Bind solo, mid, side and weighted mixes to source indices. Check signed output against known common and opposite-polarity components with reordered channels. Reject mismatched or non-finite weights.
- [x] 1.4 Implement speed and rate conversion, anti-alias filtering, delay compensation and padding. Use an independently placed marker and burst pair to verify placement, pitch and spacing. Check stopband rejection for downsampling and speed-up at fixed output rate against a passband control.
- [x] 1.5 Add isolated-band frequency translation before resampling. Verify a 17 kHz probe shifted to 2 kHz, a matched out-of-band control, unwanted images and a combined shift and speed change. Reject a band crossing a processing limit.
- [x] 1.6 Apply requested and protective gain after processing with a common peak check across comparable copies. Decode the written words to check headroom, relative levels, silence and a transform that would overflow despite safe input peaks. Confirm failure leaves no usable partial output.
- [x] 1.7 Expose the inverse time map with explicit units and uncertainty. Check a nonzero crop, leading padding, compensated filter delay, nonintegral resampling and the last fractional interval against known source coordinates. Confirm padding contributes no source coverage.
- [x] 1.8 Add the thin `render` command and Python and CLI examples to the toolkit README. Run a raw, reordered, cropped and transformed example from a temporary directory. Independently verify the chosen channels and marker, compare the Python result, and check error propagation and source overwrite refusal. Confirm `inspect` remains unchanged.

## 2. Bounded planning and conversation accounting

- [x] 2.1 Implement [rendered byte accounting](specs/listening-budget/spec.md) and adjustable policy. Check exact byte boundaries for ordinary work, finishing and retries. Verify actual channels, padding and slowed length affect the estimate independently of PCM, file and transport sizes.
- [x] 2.2 Plan eligible subsets and overlapping source intervals. Use frame counts for the 40, 80 and 96 item examples and the five-minute 24 kHz item. Check gap-free progress through the tail, a bandwidth-preserving alternative, deferred work, repeated cost and a render that exceeds its forecast.
- [x] 2.3 Add the private conversation ledger and atomic reservation check. Exercise two investigations in different directories, a simulated compaction and competing reservations. Verify one balance, no sensitive run content, and a hold on missing or conflicting usage.
- [x] 2.4 Implement settlement by attempt ID. Check that only proven pre-call rejection releases cost and that failed calls, uncertain interruptions and repeated reconciliation retain exactly one full charge each. Document policy adjustment and the provisional nature of the estimates with a worked planning example.

## 3. Investigation checkpoints and continuation

- [x] 3.1 Implement the [run manifest and private checkpoint](specs/listening-recovery/spec.md) with stable item IDs, immutable render bindings, unique attempts and ledger references. Reopen after an interrupted write and verify earlier records survive. Hold mismatched source, raw interpretation or copy without altering prior judgments.
- [x] 3.2 Implement receipt and response matching, append-only judgment storage and reconstruction of pending work. Exercise out-of-order successes for items 1 and 3 of 3, unlabeled receipts, a receipt alone, a stale attempt and a late conflicting response. Check only unambiguous matches count.
- [x] 3.3 Add single-item retries with a persisted finite limit and a new reservation per attempt. Interrupt around reservation, dispatch and judgment commit. Recover twice and verify no double debit, replay of completed work or restart of exhausted retries.
- [x] 3.4 Compute interval unions per source, channel view and presentation condition. Verify overlapping clips with an unanswered tail, a fully delivered mix and a missing solo. Keep numerical coverage, padding and unexamined regions distinct.
- [x] 3.5 Add resume by handle, restricted pending-work export and cleanup guidance. Verify continuation in the same, already used and verified fresh conversations with separate ledgers. Check that previous charges stay put, answers survive privately and unknown usage without isolation stops presentation. Verify closing one run leaves the shared balance intact.

## 4. Personal skill and Codex presentation

- [x] 4.1 Add `skill/SKILL.md`, the common presentation reference and installation guidance. Check discovery as `$audio-investigation` from an unrelated directory and verify a simple request can reach the installed toolkit using only the common guidance.
- [x] 4.2 Connect the skill helper to validated selections, planning, reservations, bounded payload transfer and checkpoint updates. Verify the actual caller blocks dispatch on a failed reservation, failed checkpoint, wrong render or missing transfer chunk. Check nine payloads for ten requests cause zero native calls and recorded pre-call rejection.
- [x] 4.3 Provide a runnable `functions.exec` example using `audio()` and explicit receiving-side acknowledgment. Exercise [presentation failures](specs/native-listening/spec.md) at the call boundary. Confirm single-item fallback, full cost after an uncertain call and no judgment from text, sent status or ambiguous delivery.
- [x] 4.4 Add on-demand diagnostic and recovery guidance, including interval conversion, protective transforms and a minimal continuation handoff. Walk through a time-limited channel request and a prompted follow-up. Verify actual source bounds, first-impression preservation, transformed-only cues and clearly separated evidence and limits.
- [x] 4.5 Add concealed pair preparation, protected seed and key, structured responses and separate review. Check independent segment mappings, shared gain, gap cost, positive and identical controls, and an incomplete pair. Inspect listener-facing outputs and errors for clues. Verify uncertainty survives and results cannot be revealed during a blind pass.
- [x] 4.6 Document the repeatable live evaluation and current limitations alongside skill usage. Walk through the examples from the installed layout. Distinguish the published chime demonstration from a concealed trial and mark later analysis capabilities as pending.

## 5. End-to-end verification

- [x] 5.1 Run `python -m unittest discover -s toolkit/tests` and the focused skill helper checks. Record actual Python, toolkit, DSP library and relevant decoder versions. Verify file work still runs independently of native presentation and run artifacts stay outside the checkout and installation.
- [x] 5.2 Exercise the installed skill on a fresh short recording with “What do you hear?” and a selected, transformed follow-up. Verify actual audio receipt, proportionate responses, mapping and the distinction between initial and prompted listening. Exercise a concealed pair with controls and review the saved judgments separately. Record path and model when known without scoring exact language or historical detection rates.
- [x] 5.3 Exercise the unavailable path and an incomplete batch through the skill. Verify the answer identifies unheard regions, retains completed responses and never describes missing delivery as silence or a signal gap. Inspect the ledger for the corresponding attempts.
- [x] 5.4 Interrupt a small live run after one committed judgment and continue through a user-initiated isolated conversation. Verify a clean handoff, the destination allowance, outstanding-only presentation and preservation of both histories. Record unavailable native or isolation checks as outstanding. Simulations alone cannot complete live verification.
