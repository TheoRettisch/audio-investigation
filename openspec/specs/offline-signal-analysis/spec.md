# offline-signal-analysis Specification

## Purpose

Let Python users, command-line callers and the existing Codex skill
inspect a supplied recording offline and trace every finding to its source.

## Requirements

### Requirement: Analyze one validated source selection independently

The installed Python package SHALL analyze an open source selection
without a CLI, Codex, project, device, network, running service or listening
state. It SHALL provide signal statistics and a loudness result or
limitation for the whole recording by default or the exact half-open
interval and ordered channels selected. Retain the selection summary and
distinguish source duration from selected duration in seconds, each
derived from frames and Hz.

#### Scenario: An unfamiliar recording from another directory

- **WHEN** a caller analyzes the default selection of a 96000-frame, 48000 Hz stereo WAV from a temporary directory
- **THEN** both durations are 2 s and the result identifies the supplied bytes, format, encoding, precision, rate, channel order, roles and decoder
- **AND** the caller can use the results after closing the source without creating a listening run

#### Scenario: A selection inside compressed evidence

- **WHEN** a caller analyzes [1000, 5410) of channel 1 in a 44100 Hz stereo MP3
- **THEN** the selected duration is 0.1 s and only channel 1 contributes
- **AND** the result retains the file digest, decoded extent, decoder version and delay and padding caveat, with no native-word claim

### Requirement: Provide a concise and interpretable result

The toolkit SHALL return a strict JSON-compatible summary containing
measurements, units, references, method and version information, assumptions
and limitations. Distinguish finite values including zero from logarithmic
zero amplitude, undefined, unavailable and unrequested results by explicit
status or reason with null for missing numbers. No sample arrays, per-window
series, NaN, infinity tokens or fabricated finite substitutes SHALL appear
in the summary.

#### Scenario: Silence is valid input

- **WHEN** a supported mono selection is one second of zeros
- **THEN** the summary distinguishes zero linear RMS, logarithmic zero amplitude, undefined crest factor, no loudness survivors and an unrequested quiet threshold
- **AND** it parses as standard JSON with no external state needed to interpret the values

### Requirement: Use the public operation from the command line

`audio-investigation analyze PATH` SHALL accept the same raw description,
frame and ordered channel options as `inspect`, plus `--quiet-dbfs`,
`--loudness-weights` and `--details`. It SHALL pass them to the public
Python operations, exit zero on success and print one JSON object equal
to the Python summary for the same request. The existing `inspect` and
`render` contracts SHALL remain unchanged.

#### Scenario: Selection order and bounds affect the measurements

- **GIVEN** three-channel interleaved signed 16-bit little-endian raw PCM at 48000 Hz, with larger peaks outside [7, 11) and on channel 1
- **AND** the selected words on channel 2 are [0, 8192, 0, −8192] and on channel 0 are [−16384, −16384, 16384, 16384]
- **WHEN** the caller supplies those raw options and `--start-frame 7 --stop-frame 11 --channels 2,0 --quiet-dbfs -50`
- **THEN** the summary reports those four frames in channel order [2, 0] with respective peaks 0.25 and 0.5 FS, RMS levels about −15.0515 and −6.0206 dBFS and a difference of −9.0309 dB
- **AND** it records the −50 dBFS threshold with insufficient window length and agrees with Python

### Requirement: Bind explicit weights by source index

Python SHALL accept optional `loudness_weights` as pairs of source index
and power weight. The CLI SHALL forward `--loudness-weights I=G,J=G,...`
with the same meaning, preserving duplicate indices for rejection.
Both interfaces SHALL apply integrated loudness validation even when
the measurement is unavailable. These assignments affect loudness only.
They cannot replace any raw field, change channel order or mix samples.

#### Scenario: Reordered raw tracks have unequal power

- **GIVEN** one second of four-channel 48000 Hz interleaved signed 16-bit little-endian raw PCM with 997 Hz sines peaking at 0.5 FS on channel 0 and 0.25 FS on channel 2
- **WHEN** the caller describes the raw input, selects [2, 0] and supplies `--loudness-weights 0=1,2=1.41` or `loudness_weights=[(0, 1), (2, 1.41)]`
- **THEN** both summaries keep the unknown source roles, show weights [1.41, 1] in selection order and report −7.72 LUFS within 0.1 LU
- **AND** omitting the assignments withholds LUFS while preserving the same per-channel and pair results

#### Scenario: Repeated indices cannot silently replace a weight

- **WHEN** a caller supplies `--loudness-weights 0=1,0=1.41` for a solo of channel 0
- **THEN** the command reports `invalid_analysis` without applying either assignment

### Requirement: Bound analysis resources for long selections

The toolkit SHALL bound sample and filter workspace independently of
duration. For C selected channels, W complete RMS windows and B evaluated
loudness blocks, duration-dependent numeric storage SHALL use at most
8 × (C × W + B + W) bytes including rank workspace. The summary SHALL
scale with channel count alone. Analysis SHALL use no statistics scratch
files. Existing input validation and decoder storage still apply.

#### Scenario: A day of multichannel data

- **WHEN** a caller analyzes 24 hours of eight selected channels at 48000 Hz with resolved contributors
- **THEN** 864000 RMS windows per channel and 863997 loudness blocks fit within 66 MiB of duration-dependent numeric storage, with exact ranks and both gates
- **AND** no waveform or per-block or per-window series enters the summary

### Requirement: Keep requested detail local

By default analysis SHALL leave no files or persistent state. On explicit
request the result SHALL support writing a new local JSON file after
source close, with memory overhead independent of record count. Include
the summary plus chronological RMS windows and applicable loudness blocks
with absolute bounds, channel bindings and gate outcomes. Identify the
completed file. Refuse overwrites and source aliases, preserve originals
and remove unfinished output on handled failure.

#### Scenario: Save a cropped analysis

- **WHEN** a caller requests details for [24000, 48000) of channel 1 at 48000 Hz
- **THEN** the detail identifies that source channel and starts its first RMS window at frame 24000
- **AND** the summary gives the requested path and aggregate results without the series

#### Scenario: A result path already exists

- **WHEN** the destination is an existing file or a link to the input
- **THEN** the request fails and both the destination and original remain unchanged

#### Scenario: Storage fails during final flush

- **WHEN** writing or closing an unfinished export fails for lack of storage
- **THEN** the caller receives `io_error`, the new file is unpublished and staging data is removed
- **AND** a previously completed Python result remains usable without reopening the source

### Requirement: Preserve actionable failures

Invalid or incomplete source data, ambiguous raw input, unsupported
formats, unavailable decoders, invalid selections and I/O failures SHALL
retain the foundation's error distinctions. Invalid analysis options and
failed computation SHALL produce actionable machine-readable errors.
The CLI SHALL exit 1 with matching JSON code and message on stderr, or 2
with usage for syntax errors. Failures SHALL leave stdout empty and
publish no result.

#### Scenario: The bad data lies outside the crop

- **WHEN** a requested prefix is readable but the recording contains a non-finite value after the exclusive stop
- **THEN** analysis fails with invalid data without releasing measurements of the prefix

#### Scenario: A parameter cannot represent a real threshold

- **WHEN** the caller supplies a non-finite numerical quiet threshold
- **THEN** Python and the command report an invalid analysis option without silently disabling the threshold

#### Scenario: Ambiguous input or an invalid channel

- **WHEN** an incomplete raw description is given or a requested channel does not exist
- **THEN** the corresponding raw or selection error reaches the caller without a guessed format or substitute channel

### Requirement: Fail explicitly under memory pressure

If required storage exceeds addressable sizes or allocation fails
recoverably, the toolkit SHALL report `resource_exhausted` with the
affected operation and guidance to reduce the selection or free memory.
It SHALL NOT substitute approximate ranks, skip channels, truncate the
selection or publish partial results.

#### Scenario: An exact calculation cannot finish

- **WHEN** the percentile workspace allocation fails after a successful scan
- **THEN** the command exits 1 with the resource error, empty stdout and no detail file

### Requirement: Route and interpret measurements proportionately

The personal skill SHALL load specialist signal guidance on demand, use
the original recording, resolve ambiguous channels or time references
before claiming a result, and report relevant measurements with actual
scope, units and material limitations. It SHALL keep detailed data local
and separate observation, inference and uncertainty. Numerical requests
SHALL work without preparing audio, reserving a listening budget or
requiring an impression. Simple listening SHALL remain independent.

#### Scenario: A narrow level request

- **WHEN** the user asks for RMS on zero-based channel 2 from 1.00001 s to 1.59999 s at 48000 Hz, with louder adjacent material and other channels
- **THEN** the skill measures only that channel over [48000, 76800), reports the actual scope and RMS reference, and avoids unrelated findings and listening work

#### Scenario: The evidence cannot prove clipping

- **WHEN** a user asks whether a recording clipped and one positive PCM endpoint was observed
- **THEN** the answer gives the channel, interval and indicator and leaves the cause and audible impact unresolved

#### Scenario: A capture has no programme layout

- **WHEN** the user asks for levels and loudness of unlabelled multichannel raw PCM with a complete decoding description
- **THEN** the skill gives the requested levels, identifies which assignments are missing and seeks programme information before claiming LUFS
- **AND** it never invents weights for microphone, reference or driver feeds

### Requirement: Preserve listening evidence boundaries

When listening is also requested, the skill SHALL preserve first-impression
and blind-pass safeguards, disclose missing or incomplete presentation,
and continue useful numerical work separately. Only measured source
intervals and matching views SHALL count as numerically examined. Numerical
results SHALL NOT create receipts, consume presentation allowance, replace
judgments, fill unheard gaps or expose clues to a concealed listener.

#### Scenario: A requested passage never arrives

- **WHEN** native delivery is unavailable for a requested listening and level check but the original can be analyzed
- **THEN** the skill identifies what remains unheard, gives the measured levels for the requested selection and makes no listening claim

#### Scenario: A diagnostic solo follows a mix

- **WHEN** the skill measures one original channel after an initial mixed listening pass
- **THEN** it preserves the earlier judgment and attributes the measurements only to that solo interval
- **AND** neither the mix nor any unmeasured channel gains numerical coverage from the solo

### Requirement: Offer independent offline artifact operations

The installed Python API SHALL expose event scanning, spectral inspection
and plotting over an open selection. The thin CLI SHALL call these
operations through `audio-investigation events PATH`, `spectrum PATH` and
`plot PATH` with the same raw, frame and ordered channel options as
`inspect`. Each SHALL work without a project, service, device, network,
Codex or listening state. Existing commands and the resource contract
for statistics and loudness SHALL remain unchanged.

#### Scenario: A reordered raw selection

- **GIVEN** three-channel 48 kHz interleaved s16le, a single isolated positive impulse at frame 60000 on channel 2 and a stronger one on channel 1
- **WHEN** the installed command runs `events` with that raw description and `--channels 2,0 --start-frame 48000 --stop-frame 76800` outside the checkout
- **THEN** it reports the candidate on original channel 2 at 60000 and excludes channel 1
- **AND** the selection, measurements and ranking agree with the public Python result after source close

#### Scenario: A targeted spectrum and a corresponding image

- **WHEN** the caller selects channel 1 of a 48 kHz recording and requests `spectrum` and `plot --kind spectrogram --output band.png` with `--window-frames 4800 --band-hz 16000 18000`
- **THEN** both operations use that channel, band and aperture, agreeing with Python on the support and location of a 17 kHz line
- **AND** only the requested image is published

### Requirement: Bound investigation summaries and processing

Artifact operations SHALL return concise strict JSON summaries retaining
the input selection summary, method revision, versions, parameters, units,
scope, limitations and explicit reasons for absent values. At fixed channel
count, method settings, result limits and image dimensions, working storage
and summary size SHALL be bounded independently of recording duration.
Existing input validation and decoder storage still apply.

#### Scenario: A long event-rich recording

- **WHEN** many more events and time slices occur than fit the requested summary or figure
- **THEN** the full selection is processed, omissions and reductions are quantified, and no audio, unbounded event list or spectral matrix appears in stdout
- **AND** success exits zero with one JSON object equal to the corresponding Python summary

#### Scenario: An MP3 result is revisited

- **WHEN** an event or line is reported inside a decoded MP3 crop
- **THEN** the result identifies the supplied file digest, decoder and version, emitted frame grid, selected channels and the uncertainty about encoder delay and padding

### Requirement: Publish only requested local investigation outputs

Events and spectra SHALL leave no output by default. Python and CLI
callers SHALL be able to request local JSON detail with full candidate
evidence or individual spectra, or a named PNG for a requested plot.
Identify the completed output and its provenance. Refuse existing
destinations and source aliases, publish only complete files and clean
up staging on handled failure.

#### Scenario: The summary excludes a candidate

- **WHEN** `events --limit 1 --details scan.json` completes with multiple candidates
- **THEN** the new file links every candidate and its ranking evidence to the same source and parameters as the returned summary, including the one shown
- **AND** `spectrum --details` with a new path similarly retains all measured slices, bin coordinates, units and absolute bounds locally

#### Scenario: The destination becomes occupied

- **WHEN** another writer claims the requested image name during rendering
- **THEN** the request fails without replacing that file, changing the recording or reporting publication

### Requirement: Keep investigation failures actionable

Artifact operations SHALL propagate existing source and selection errors,
report invalid settings as `invalid_analysis`, numerical failure as
`analysis_failed`, recoverable allocation failure as `resource_exhausted`
and storage failure as `io_error`. The CLI SHALL give the Python code and
message as JSON on stderr with exit 1, or usage with exit 2 for syntax
errors. Failures SHALL leave stdout empty and publish no partial output.

#### Scenario: A late failure follows usable windows

- **WHEN** processing exhausts memory or a staged detail file fails to close
- **THEN** the command reports the corresponding error without a partial success, a shorter scan or a coarser substitute

#### Scenario: A requested counter is outside the selected channels

- **WHEN** the caller selects [2, 0] but declares channel 1 as a sequence counter
- **THEN** both interfaces reject the option even on a selection too short for sequence checks

### Requirement: Route artifact questions through specialist guidance

The personal skill SHALL load specialist guidance on demand to choose
detectors, controls, spectral settings and views for the question. Use
original selections, clarify ambiguous coordinates, return relevant
findings and keep large details local. Separate measured properties,
candidate interpretations, perceived artifacts, inferred causes and
unresolved alternatives. Preserve the direct path for simple impressions.

#### Scenario: Was that a dropout

- **WHEN** the source contains 480 consecutive zeros between active passages at 48 kHz
- **THEN** the answer identifies the channel, bounds and 10 ms run separately from a possible dropout, intentional silence and any listening judgment
- **AND** the scan alone establishes neither lost samples nor a playback fault

#### Scenario: A listener reports a click outside the shortlist

- **WHEN** the user asks where a perceived click started but the reported region has no returned candidate
- **THEN** the skill checks the original region, search coverage, threshold and result limit independently of the shortlist
- **AND** it identifies plausible misses or competing transients and leaves the onset unresolved if the samples do not distinguish it

### Requirement: Preserve independent evidence in diagnostic follow-up

For combined investigations the skill SHALL preserve an initial
impression before exposing clues where feasible, flag prompted or
transformed passes and keep findings and plots out of concealed listening.
Use existing accounting and receipt rules. Report scanned, judged,
unheard and unexamined scope by source, channel and view. A plot, prepared
copy or scan SHALL NOT grant listening credit or imply exhaustive detection.

#### Scenario: Delivery fails after a numerical scan

- **WHEN** the source was scanned in full but one prompted solo excerpt fails to arrive
- **THEN** the answer identifies that unheard interval, keeps prior judgments and reports numerical evidence separately
- **AND** it infers no signal gap from missing delivery and grants no numerical coverage to a different mix

#### Scenario: Presentation is unavailable from the outset

- **WHEN** a user requests listening and high-band inspection on a text-only path
- **THEN** the skill gives supported source measurements, states which material remains unheard and starts no preparation, reservation or attempt

#### Scenario: Only a translated copy reveals a cue

- **WHEN** an initial mix has a saved judgment and a prompted, filtered solo shifted down from 17 kHz elicits a new impression
- **THEN** the answer preserves the first judgment, identifies the measured source band, channel and interval and attributes that cue only to the delivered transformed view
- **AND** it discloses the shift, speed, bandwidth and relevant control results without claiming human audibility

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

### Requirement: Select advanced timing explicitly

Python `compare` and the CLI SHALL accept equivalent `timing_model` and
`--timing-model` choices of `integer` (default), `fractional` and `drift`.
The last two require estimation or alignment and a finite lag search.
Drift also requires a positive `max_drift_ppm` or `--max-drift-ppm`.
Preserve integer defaults, supplied whole-frame delays and existing
reference and conversion rules. Bind the model, settings and method
revision to the comparison identity.

#### Scenario: Explicit drift with asymmetric inputs

- **WHEN** a caller supplies a WAV and described raw PCM with unequal crop origins, a reordered mapping, independent reference channels, `--align --timing-model drift --max-lag-frames 64 --max-drift-ppm 100`
- **THEN** the CLI uses the specified original indices, origins, bounds and model, and returns the same strict JSON summary as Python for the same request
- **AND** changing only the drift bound produces a different comparison identity

#### Scenario: Existing calls retain integer behavior

- **WHEN** a caller uses the existing estimate or alignment options with no new settings
- **THEN** the whole-frame search, refusal rules, timing fields, derived views and export choices retain their existing meaning without automatic drift fitting

#### Scenario: Conflicting options on flat input

- **WHEN** the caller combines a supplied integer lag with fractional estimation or requests drift without a valid rate bound
- **THEN** the toolkit reports invalid analysis before testing signal suitability and publishes no output

### Requirement: Expose corrected measurements and paired spectral evidence

Both interfaces SHALL expose `phase_coherence` or `--phase-coherence`
independently of timing searches, with a selectable band and window.
An applied advanced correction SHALL produce a separate `corrected`
view usable for measurements and named plots. Report estimated and
applied coefficients separately with units and reasons for absent
results. A valid request lacking evidence SHALL retain independent
results without silently changing basis.

#### Scenario: Unequal nominal rates

- **WHEN** phase and coherence are requested on unequal-rate recordings without explicit rate conversion
- **THEN** the result retains the native measurements and gives the missing common grid as the limitation
- **AND** explicit conversion permits analysis only on the supported shared grid

#### Scenario: A reference is inconclusive

- **WHEN** the caller requests drift alignment, phase and coherence, and a corrected waveform but competing offsets prevent correction
- **THEN** the command succeeds with the original comparison, available uncorrected spectral evidence, the timing limitation and an unavailable export
- **AND** no PNG or listening state is created

### Requirement: Keep the full diagnostics available on request

The comparison SHALL provide bounded summaries with counts, representative
observations, exclusions and omissions. On request through Python or
`compare --details` publish local JSON with the same comparison identity
and complete requested local timing and phase/coherence records, including
unsupported observations. Retain bounded working memory at fixed settings
and existing fresh-output and source-close guarantees.

#### Scenario: The conflict is outside the preview

- **WHEN** one informative window absent from the preview contradicts the drift fit
- **THEN** it still affects the timing decision and appears with both source locations and its discrepancy in requested detail
- **AND** the same analysis without detail has the same decision and comparison identity and creates no file

#### Scenario: A source fails its closing check

- **WHEN** a source validation error propagates after detail preparation
- **THEN** no detail file or success output is published and the existing error identifies the affected side

### Requirement: Keep advanced correction separate from listening copies

Matched WAV export and listening preparation SHALL retain their original,
common-rate and fixed integer alignment choices. Reject a request to render
the new corrected basis without rounding the model to whole frames,
substituting original timing, publishing either copy or adding listening
work. A numerical gain fit remains separate from listening gain.

#### Scenario: A corrected view exists only for analysis

- **WHEN** a supported fractional comparison is passed to matched preparation with `basis="corrected"`
- **THEN** the caller receives an invalid analysis error and neither member becomes a listening item
- **AND** an explicit original-basis request remains available with the original maps and shared protective gain

### Requirement: Explain the timing distinction in the skill

The skill SHALL distinguish gradual drift, local discrepancies and
uncertain correspondence. Preserve the baseline, explain the reference,
any fitting on the suspected effect and any withheld correction. Identify
the pair, timing and frequency support for phase or coherence claims.
Check local departures before describing stability over time.
Continue independent numerical work if listening is unavailable.

#### Scenario: Did an edit move or did the clocks drift

- **WHEN** the reference supports a gradual change and a mapped target retains an additional displacement
- **THEN** the answer gives the trend and remaining displacement separately, identifies both original locations and states the transfer assumption
- **AND** it leaves physical cause and audibility open without independent evidence

#### Scenario: A user asks whether two channels stay in phase

- **WHEN** the average angle is near zero but one excited window departs by half a turn
- **THEN** the skill reports the departure, location, window duration and gaps and withholds a claim of continuous agreement
