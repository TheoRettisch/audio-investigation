# Tasks

Follow the [skill contract](specs/audio-investigation-skill/spec.md),
[recovery additions](specs/listening-recovery/spec.md) and
[design](design.md). Use the existing WSL environment and private
temporary directories outside the checkout and installation. Keep
unavailable required checks open and continue independent work.

## 1. Complete personal installation and objective routing

- [x] 1.1 Check the editable toolkit in `~/.venvs/audio-investigation`, the target of `~/.codex/skills/audio-investigation`, relative references and helper paths. Update the README and toolkit installation instructions for setup, refresh and mismatches. Verify `python -m pip check`, the imported checkout and installed CLI from an unrelated directory. Preserve any different installation.
- [x] 1.2 Refine `skill/SKILL.md` and the reference links using the [routing decisions](design.md#1-keep-one-dispatcher-and-put-each-procedure-in-one-place). Preserve explicit invocation. Walk a direct impression, a limited solo and a concealed resume from the installed layout. Verify the common path needs no diagnostic examples and the listener never opens coordinator guidance.
- [x] 1.3 Separate preparation for listening from explicit offline exports in the presentation, diagnostics and comparison guides. Add user examples for a requested view and saved copy. With audio unavailable, verify the plot and export routes each create only the requested file with correct selection and no run or reservation.
- [x] 1.4 Reconcile outdated planning language in the architecture, decisions and roadmap with the installed paths, supported formats and commands. Check links to the authoritative toolkit examples and keep proposed defaults, dated observations and later milestones distinct.

## 2. Connect methods and interpret the evidence

- [x] 2.1 Give the installed guides one neutral selection convention and clear handling of ambiguous inputs, missing decoders and unavailable metrics. Exercise metadata, the [known RMS crop](../../../../docs/listening-evaluation.md#measure-a-known-selection), incomplete raw input and missing programme roles. Check the actual bounds, ordered indices, units and supported partial answers with no listening state.
- [x] 2.2 Connect event, spectral and diagnostic guidance to source verification, controls, proportional follow-up and stopping. Walk the omitted impulse from full detail to original words, waveform and bound solo. Verify the same scan, channel, margins and mapping, and that changed evidence stops reuse.
- [x] 2.3 Document and check the measured high-band route through skill preparation. Use a focused caller check for the original cue, signed shift before speed, solo selection, output rate and mapped burst. Verify the unsuitable direct rate is refused without an attempt. Reuse existing renderer checks for filter rejection and image tolerances.
- [x] 2.4 Connect comparison guidance to explicit timing bases, mapped views, matched listening and unavailable exports. Exercise a weak or tied fit with no substitute file and the independent lead-in with a remaining discrepancy. Check both source maps and the preserved original against the [comparison examples](../../../../docs/listening-evaluation.md#compare-two-recordings).
- [x] 2.5 Update combined-answer examples and guidance on numerical coverage. Inspect a successful mix followed by a narrower solo measurement and a mismatched source or view. Verify the initial answer survives, only actual matching support can receive numerical credit and absent or conflicting evidence stays unresolved.

## 3. Preserve prompted work across interruptions

- [x] 3.1 Retain the checked event identity and per-window intersection with each committed sighted candidate item. Extend the existing split-candidate caller check to reopen without the preparation response. Verify a partial hit, a complete hit and a context-only tail against independent bounds, with no association in the ledger or listener handoff.
- [x] 3.2 Preserve the intended extent of a sighted split request. Expose unregistered portions and checked event links in private sighted review through the installed helper. Extend the interrupted-append check to verify the missing tail after the saved prefix is judged. Check earlier work, charges, cleanup, rejection of inconsistent links and how a legacy run without the new metadata is reported.
- [x] 3.3 Update recovery and presentation guidance for private reconciliation, empty handoffs, holds and cleanup. Exercise receipt without response at retry exhaustion and unknown destination usage. Confirm no false completion, replay, ledger reset or disclosure of earlier answers. Reuse recovery tests for settlement, matching and shared reservations.
- [x] 3.4 Document the neutral handoff and a practical resume example in the README and installed evaluation guide. Inspect protected and sighted handoffs for opaque references only. Verify unresolved state and original charges survive cleanup of a separate completed run.

## 4. Evaluate the installed workflow

- [x] 4.1 Extend `docs/listening-evaluation.md` with the [eight short requests](design.md#5-exercise-short-requests-end-to-end), private fixture setup, independent oracles, evidence types and [release criteria](design.md#6-decide-release-readiness-explicitly). Walk the instructions without project data. Keep prompts separate from markers, anticipated answers and scoring.
- [x] 4.2 Run the portable examples from a fresh directory without project setup, display or import-path overrides. Compare installed Python and CLI on the same new selection against independent source values, then each other. Check an actionable failure, output files, source digests and cleanup. Reuse existing decoder and numerical coverage.
- [x] 4.3 Verify explicit skill discovery in a fresh session outside the checkout. Observe references, actual tool arguments, results and answer scope for the narrow routes, omitted click, ambiguous recording and uncertain comparison. Check the requested images and preserve provisional timing and detector limits. Where explicitly authorized and useful, use independent agent evaluation with withheld answers. Record isolation and any prior clues.
- [x] 4.4 Exercise the unavailable mix and solo request on a text-only or deliberately disabled path. Confirm no automatic preparation, impression, receipt or charge. Separately exercise pre-call rejection and simulated loss after dispatch with overlapping passages. Verify the actual unheard gap, surviving judgments, one charge per possible call and pending-only retries.
- [x] 4.5 With real model-facing delivery, evaluate the unfamiliar direct impression, suspected dropout and prompted translation. Verify matched receipts, first answers before diagnostic clues where feasible, controls, transformed-only attribution, brief direct reporting and the shared ledger. Use representative authorized recordings in place where appropriate after portable checks. Record any limits without using reserved study material.
- [x] 4.6 Interrupt a small live investigation after a committed answer. Continue in a verified isolated user-initiated conversation. Check the destination balance before dispatch, pending-only calls, preserved answers and original charges. Reconcile again without replay or duplicate cost. Keep this check outstanding if live receipt or isolation is unavailable.

## 5. Determine release readiness

- [x] 5.1 Run `python -B -m unittest discover -s toolkit/tests` and the [installed caller checks](../../../../docs/listening-evaluation.md#check-the-caller-offline) once for final integration in WSL. Run `openspec validate add-audio-investigation-skill --strict`. Record versions, results and skips, and resolve failures affecting required behavior.
- [x] 5.2 Check the working tree and installation for stray evidence. Record a nonprivate summary for each gate and objective with the reviewed revision, evidence type, limitations, blockers and next check for any outstanding item. Report both calibration decisions separately and general shortlist quality as unresolved. Confirm all required gates passed before declaring readiness. Leave versioning and publication untouched.

## Section 1 checks on 13 December 2026

Base `17f1237` with these guide edits. WSL2 on Ubuntu 26.04, Python
3.14.4, toolkit 0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1, SoundFile 0.14.0
with libsndfile 1.2.2, Matplotlib 3.11.2, Zstandard 0.26.0 and Node
24.18.0. Used generated files in private temporary directories.

- **Installation.** The personal link, helpers and editable import resolved
  to this checkout. `pip check` passed. Python and the installed CLI agreed
  on a two-frame crop in channel order 1, 0 outside the checkout. Checked
  relative links and toolkit example anchors.
- **Sighted listening.** Followed the installed presentation guide for
  a full two-second mix and a separate channel 1 solo over [48000, 76800)
  at 48 kHz. Both arrived through `functions.exec` and `audio()` with
  matching saved answers. The shared ledger retained 249,600 estimated
  bytes and no reservations after cleanup. The fixture was known.
- **Simulated concealed resume.** After one saved pair response, the
  listener used the entry point, pairs, recovery and presentation guides.
  Only the two remaining pairs were offered. No coordinator guide or
  private review was needed.
- **File work with presentation disabled.** The documented spectrogram
  and half-speed solo each created only the named file. Checked the PNG,
  119 windows, all 28,800 PCM16 words and unchanged source hashes. File
  traces showed no run or ledger access. Seven focused CLI and installed
  caller tests passed.

Fresh-session discovery, unfamiliar listening and live isolated continuation
remain separate checks in section 4.

## Section 2 checks on 13 December 2026

Base `36b5b8f` with these guide and caller test edits. Used the section 1
WSL environment, FFmpeg and ffprobe 8.0.1-3ubuntu2 and OpenSpec 2.2.0.
Checked generated recordings outside the checkout with the installed
toolkit and linked skill. Eight focused caller, renderer and coverage
tests passed.

- **File work.** Confirmed 48 kHz, three channels and −9.0309 dBFS RMS
  for channel 2 over [48000, 76800). Raw channels 2, 0 kept their order
  and levels with LUFS unavailable. Omitting the raw rate and hiding the
  MP3 tools gave distinct errors. WAV analysis still worked. File traces
  showed no run or ledger access.
- **Event.** Revision 1 returned ten channel 3 gaps and omitted 138 of
  148 detections. The full record, stored samples and waveform located
  the channel 0 impulse at frame 54611, +0.5 FS against the control.
  Verified the same scan, 960 and 959 frames of context and the solo map.
  Replaced bytes and a different scan ID each blocked reuse.
- **Translation.** Checked the spectrogram and measured 17 kHz on
  channel 1. Direct 24 kHz preparation failed before rendering. The
  −15 kHz shift then half speed produced 1 kHz at 16 kHz output.
  Verified the 13 kHz control, filter edges and [1600, 8000) mapping
  back to [2400, 12000). This was an offline preparation check.
- **Comparison.** Weak correlation yielded no shift, aligned PNG, copies
  or listening items. The independent lead-in supported +120 frames
  over 23880 reference pairs. The original +144 and remaining +24 frames
  agreed with both plots' source maps and matched copies. Timing transfer
  remains conditional, with weak target similarity.
- **Sighted mix.** A known generated mix reached the model via `audio()`.
  The saved judgment survived the narrower channel 2 measurement. The
  mix earned no numerical credit. A separate offline solo check credited
  only [57600, 62400) and left the solo unheard. Checked mismatched bytes
  and raw clocks. After cleanup the ledger retained 57600 estimated bytes
  and no reservations.

These checks use known fixtures. Live prompted translation, unfamiliar
material and isolated continuation remain in section 4.

## Section 3 checks on 13 December 2026

Base `20c74ec` with these recovery changes. Used the section 1 WSL
environment, SQLite 3.46.1 and OpenSpec 2.2.0. Six installed caller
checks and 18 focused recovery, ledger and event tests passed. Used
generated fixtures and isolated temporary stores with simulated delivery
and conversation identities.

- **Prompted solo.** Reopened without the preparation response. Verified
  the same channel 1 gap, hits at [3800, 4000) and [3800, 4280), and a
  context-only tail. Changed scan ID, channel, bounds, margins or
  intersection blocked review. The ledger contained no event link.
- **Interrupted append.** A failed insert left the judged mix and saved
  solo prefix intact. After judging that prefix the offer was empty but
  [4000, 7400) remained unregistered, even with separate same-view work.
  A keyboard interruption after commit also kept only the saved WAV.
  Legacy review retained the map, judgment and charge with unknown extent
  and no inferred event.
- **Holds.** Receipt without a response on the last retry left
  [3000, 5000) unanswered despite full delivery and measurement. Repeated
  recovery kept three charges totaling 32,800 estimated bytes. Unknown
  destination usage blocked listening without creating a ledger. The
  independent solo RMS check succeeded.
- **Handoff and cleanup.** Both handoffs contained only opaque references.
  The two-clip example counted 28,800 distinct judged frames and charged
  36,000 and 28,800 estimated bytes to the respective ledgers. Removing
  only that completed run preserved both charges, unresolved histories,
  originals and an export. Live isolated continuation remains in section 4.

## Section 4 checks on 13 December 2026

Base `a925022` with evaluation and presentation guide edits. Used the
section 1 WSL environment, FFmpeg and ffprobe 8.0.1-3ubuntu2, SQLite
3.46.1 and OpenSpec 2.2.0. The three user-initiated evaluation chats reported
`gpt-6.3-astra` in Codex. Generated private fixtures only. No representative
project files, reserved material or delegated evaluation. Eight focused
toolkit tests, three installed caller tests and strict change validation
passed.

- **Portable access.** From a fresh directory without display or import
  overrides, checked the link, editable import, console command and
  `pip check`. Python after close and CLI each matched stored PCM16 words
  on [48001, 76798), channels 2, 0, then matched each other. Missing raw
  rate gave `invalid_raw` with empty stdout. Supplying 48 kHz worked.
  Verified digests, named outputs and cleanup of the disposable walkthrough.
- **Discovery.** A fresh user-initiated WSL chat outside the checkout
  explicitly selected the linked skill. Only the entry point and installed
  `inspect` ran. The digest matched the fixture and the answer gave just
  48 kHz and three channels. No listening ledger was created.
- **Sighted routes.** Used installed guidance with prior knowledge of the
  examples. Checked `inspect` alone, `analyze` on channel 2 over [48000, 76800),
  six requested detail windows, the 119-window PNG and every word of the
  half-speed mono export. No run or ledger database access in file traces.
- **Events.** Verified revision 1 across five channels. Ten channel 3
  gaps left 138 of 148 records outside the shortlist. The sample waveform
  and control confirmed +0.5 FS at channel 0 frame 54611. Re-encoding
  the binding through JavaScript changed numeric types and blocked reuse.
  Passing the original Python JSON preserved the scan and both margins
  through the live prompted solo. Four channel 3 attacks in the first
  second matched the control, with a similar decay at 1.1 s. The intended
  event and fault status remain unresolved. General ranking quality and
  repeat detection beyond the default 64/128/256 frames remain open.
- **Timing.** The ±480-frame channel 0 search found weak competing fits.
  Original levels remained available without a shift or aligned PNG.
  The independent channel 1 lead-in supported +120 frames on 23880 pairs.
  A channel 2 and B channel 0 markers differed by +144 frames from their
  crop origins and +24 after transfer on 47880 paired frames. Target
  similarity was weak. Screening and timing transfer remain provisional.
- **Disabled and simulated paths.** With presentation disabled the
  [48000, 76800) mix stayed unheard. Only channel 2 measured −9.0309 dBFS
  RMS. No preparation, run, receipt or charge. Pre-call corruption released
  the reservation. Simulated middle loss left [5000, 8000) unheard with
  two saved judgments and 56,000 estimated bytes charged. Only the middle
  item retried. Repeated recovery preserved the outer answers and 76,000
  bytes total with no reservations.
- **Unfamiliar impression.** In a separate user-initiated chat, the
  relative filename was ambiguous. The user supplied the absolute path.
  The listener saw the entry point, presentation and recovery guidance
  without the key or diagnostic examples. Verified full normal-speed
  mono delivery, one matched brief answer and one charge of 192,000
  estimated bytes. The recording was generated. This chat opened in
  the checkout.
- **Live sighted checks.** Used single-item `functions.exec` and `audio()`
  with matched saved responses. The generator and diagnostic examples were
  known. On a new two-second mono file the brief answer preceded the random
  key and disagreed with its count. The first dropout judgment remained
  uncertain after checking 480 consecutive zeros, active neighbors and
  0.03946 FS control RMS. The 17 kHz spectrogram and source measurement
  preceded the −15 kHz shift and half-speed solo. Verified the 1 kHz copy,
  13 kHz image rejection and [1600, 8000) to [2400, 12000) map. Only the
  transformed condition supports that impression. Direct audibility is open.
- **Live continuation.** The user opened a separate conversation in the
  checkout. Its sole opening request contained the neutral instruction
  and handle. No earlier answers or diagnostic findings entered the pass.
  Verified a zero destination balance after settlement, one pending-only
  dispatch and a matched receipt and response. Private review confirmed
  both judgments and 28,800 distinct frames. Two more reconciliations
  offered nothing and changed neither history. The first 36,000 estimated
  bytes stayed within the original ledger's 289,440 total. The destination
  retained 28,800 bytes. Neither ledger had reservations.
- **First use.** Both new chats tried `balance` before a ledger existed
  and received the generic storage hold. Each verified clean history,
  initialized once and completed its pass. Updated presentation guidance
  to start with initialization only on verified first use. Checked the
  revised sequence through the installed helper in isolated test stores.
  Duplicate creation and conflicting IDs preserved a reservation. Unknown
  usage created no ledger. The two live passes preceded this wording change.

## Section 5 checks on 13 December 2026

Reviewed `e126a9c` on WSL2 (Ubuntu 26.04 LTS, kernel 6.18.58.1),
Python 3.14.4, editable toolkit 0.1.0.dev0, NumPy 2.5.5, SciPy 1.18.1,
SoundFile 0.14.0 with libsndfile 1.2.2, Matplotlib 3.11.2, Zstandard
0.26.0, SQLite 3.46.1, FFmpeg and ffprobe 8.0.1-3ubuntu2, Node 24.18.0
and OpenSpec 2.2.0.

**Final integration passed.** With private temporary directories and
`PYTHONPATH` and display variables unset, all 176 toolkit tests and
15 installed caller tests passed with no skips. The caller tests
simulate the native boundary. Strict change validation and `pip check`
passed.

**Evidence review.** Rechecked the editable import and CLI from outside
the checkout. The personal link resolved to the tracked skill. Found no
stray evidence in the working tree, ignored files or installation.

For request 8 the user authorized one independent offline evaluation.
A fresh agent with no inherited conversation received the installed
skill, the question and two generated WAVs without the key or scan.
Its four candidate times and exact channel 3 match agreed with independent
sample checks. A separate interval starting at 1.1 s showed a similar
decay. Verified both digests and removed the temporary set.

**Ready for the 0.1 offline analyst scope.** The [release review](../../../../docs/listening-evaluation.md#release-review-on-13-december-2026)
records all four gates and eight requests as passed, the limits of the
section 4 live evidence and both calibration decisions. No required
checks remain open. Versioning and publication are unchanged.
