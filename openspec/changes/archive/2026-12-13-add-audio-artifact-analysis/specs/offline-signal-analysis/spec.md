# Spec Delta

## ADDED Requirements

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
