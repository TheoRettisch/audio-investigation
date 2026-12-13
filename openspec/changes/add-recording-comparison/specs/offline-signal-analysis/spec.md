# Spec Delta

## ADDED Requirements

### Requirement: Expose comparison through Python and the thin CLI

The installed package SHALL provide `compare` on two open selections and
public operations for comparative plots and matched excerpts. The command
`audio-investigation compare A B` SHALL call the same operations offline.
Support separate `--a-` and `--b-` prefixes for existing raw, frame and
channel options, repeatable `--pair I J` in A,B order and equivalent
comparison controls. Preserve all single-recording interfaces.

#### Scenario: Only B needs a raw description

- **GIVEN** A is a 48 kHz WAV with a marker on channel 2 at frame 60000 and B is 48 kHz stereo interleaved s16le with the corresponding marker on channel 0 at frame 108120
- **WHEN** the installed command selects A [48000, 96000) channels [2, 0] and B [96000, 144120) channel 0 with B's raw fields, `--pair 2 0 --lag-frames 120` from outside the checkout
- **THEN** the shifted pair uses exactly 48000 samples with the two markers coincident and the unshifted result retains their discrepancy
- **AND** exit 0 gives one strict JSON object on stdout equal to Python's summary after both recordings close

### Requirement: Make comparison options and results explicit

Both interfaces SHALL expose estimate-only, automatic alignment, supplied
delay, timing reference, search range, rate conversion, gain matching,
spectral and event comparison and optional views or listening copies.
Identify each view's parent, operations in order, effective settings,
software and method versions, units, support and limitations. Use null
and reasons for missing numbers. Distinguish unrequested work, measured
zeros, unsupported comparisons and invalid requests.

#### Scenario: Estimation fails on valid recordings

- **WHEN** the caller requests automatic alignment and an aligned waveform on ambiguous material
- **THEN** the command succeeds with the original measurements, alignment evidence, absent applied delay and the reason for the unavailable waveform
- **AND** it publishes no substitute image

#### Scenario: A conversion and gain change are requested together

- **WHEN** the caller requests rate conversion, a supported alignment and gain matching on different-rate sources
- **THEN** the result retains the native comparison, converted zero-shift comparison, aligned unscaled result and gain-matched result with the operations linking them

### Requirement: Bound comparison work and publish only complete outputs

At fixed channels, search range, method settings, display limits and
excerpt length, comparison SHALL bound working memory and summary size
independently of duration, subject to existing input storage. Process the
declared scope and count omissions. Keep arrays and full series out of
stdout. Use private temporary storage for intermediates and remove it on
completion or handled failure. Create no lasting output by default.

#### Scenario: A long recording with many detections

- **WHEN** more detections and residual peaks occur than fit a summary and the largest difference is near the end
- **THEN** the result includes that peak and covers all eligible events with bounded examples and omission counts
- **AND** no recording, plot, detail, sidecar or listening state is created beside the inputs

### Requirement: Protect both inputs and the requested outputs

The toolkit SHALL verify both sources, their interpretations and the
selected comparison before using a result for follow-up. A requested PNG
or pair of WAVs SHALL use fresh local destinations. Reject source aliases,
colliding outputs and overwrites. Report success only after validation,
complete encoding and publication. On handled failure remove unfinished
work and any new member of an incomplete pair without removing existing
files.

#### Scenario: A source changes after measurement

- **WHEN** B is replaced at the same path or the same raw bytes are reopened with a different clock before a plot or excerpt request
- **THEN** reuse fails without publishing a derivative or adding a listening item

#### Scenario: The second path becomes occupied

- **WHEN** another writer claims the second excerpt path during publication
- **THEN** the existing file and both recordings remain intact and no newly published first member survives the failed request

### Requirement: Propagate comparison failures consistently

The toolkit SHALL identify the affected side or option and preserve source,
selection, render and I/O error codes. Use `invalid_analysis` for conflicting
or invalid comparison settings, `analysis_failed` for failed calculations
and `resource_exhausted` for recoverable allocation failures. The CLI SHALL
exit 1 with matching JSON code and message on stderr, or 2 with usage on
syntax errors. Leave stdout empty and publish no comparison on failure.

#### Scenario: An inconsistency lies beyond B's crop

- **WHEN** B has non-finite data beyond the selected stop
- **THEN** validation reports invalid data for B without returning an A-only result

#### Scenario: A conflicting request could be skipped on silence

- **WHEN** both a supplied shift and automatic alignment are requested on two silent inputs
- **THEN** the interfaces report `invalid_analysis` before treating the alignment as unsupported

### Requirement: Choose a comparison that preserves the effect under study

The personal skill SHALL load comparison guidance on demand. Establish
the question, channel correspondence and time origins before drawing
conclusions. Prefer independent reference material and preserve timing,
polarity and level differences under investigation. Explain material
assumptions, uncertainty, contrary evidence and unexamined regions.
Separate measured differences from hypotheses, including measurement
artifacts, and state what remains unresolved.

#### Scenario: Did a cut move

- **WHEN** the user asks whether a cut moved and supplies an unaffected shared lead-in
- **THEN** the skill checks the original timing and uses the lead-in for any correction, reporting the remaining difference in both source coordinates
- **AND** it does not fit the cut to itself or interpret a file offset as device latency

#### Scenario: The recordings may contain different takes

- **WHEN** an attempted alignment has no credible common content
- **THEN** the answer gives only supported descriptive comparisons, explains why corresponding events or delays remain unresolved and identifies useful missing evidence

### Requirement: Keep comparison and listening coverage distinct

A numerical comparison SHALL work without presentation or listening
state. For combined requests the skill SHALL preserve first impressions
where feasible, identify prompted or transformed passes, keep clues out
of concealed work and follow existing budget, receipt and recovery rules.
Report measured, presented, judged and outstanding intervals separately
for each source and view. Do not infer audibility, preference or cause from
a residual or a missing judgment.

#### Scenario: A listening comparison is incomplete

- **WHEN** both files were measured but only one excerpt has a matching receipt and answer
- **THEN** the skill retains that judgment, identifies the missing member and leaves the listening comparison unanswered
- **AND** a numerical match grants no receipt, coverage or budget credit for that member

#### Scenario: A text-only path

- **WHEN** the user asks to hear and compare two takes but presentation is unavailable from the outset
- **THEN** the skill identifies both unheard selections, reports useful measurements separately and starts no automatic preparation, reservation or attempt
