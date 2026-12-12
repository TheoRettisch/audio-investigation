# Spec Delta

## Purpose

Provide a reproducible integrated loudness estimate where the selected
recording, channel assignments and available duration support it.

## ADDED Requirements

### Requirement: Estimate loudness over the selected programme

The toolkit SHALL report integrated loudness in LUFS relative to nominal
digital full scale using ITU-R BS.1770-5 Annex 1 K-weighting and gating
for the supported subset. It SHALL use only selected source samples,
starting the filters at rest, without resampling or normalizing. Supported
rates in Hz are 16000, 22050, 24000, 32000, 44100, 48000, 88200, 96000,
176400 and 192000. Other rates SHALL yield an explicit limitation.

#### Scenario: An isolated mono reference

- **WHEN** a caller selects exactly three seconds of a unity-peak 997 Hz mono sine at 48000 Hz between louder passages
- **THEN** the estimate is −3.01 LUFS within 0.1 LU and changing only the surrounding samples has no effect

#### Scenario: An unsupported clock

- **WHEN** the caller analyzes a valid 8000 Hz recording
- **THEN** the result identifies the unsupported loudness rate and retains sample statistics at 8000 Hz

### Requirement: Associate channel weights with the source

The toolkit SHALL report each contributing source index, power weight
and basis, and any excluded channel. For declared front left, right and
centre use 1, for side left and right surround use 1.41 and exclude LFE.
For an unlabelled one- or two-channel source use 1 per selected channel
as a disclosed assumption, retaining unknown roles. Sum weighted powers
without downmixing, duplicating a solo or compensating for selection size.

#### Scenario: A stereo signal cancels in mono

- **WHEN** an unlabelled stereo recording contains a steady sine on one channel and its exact inverse on the other, both well above the gates
- **THEN** the two-channel estimate is approximately 3.0103 LU above either channel alone
- **AND** the result identifies the assumed weights and the solo as a different scope

#### Scenario: A declared LFE is first in the selection

- **WHEN** a selection reorders a declared LFE, side right and front left channel in that order
- **THEN** the first contributes no loudness power, the second has weight 1.41 and the third has weight 1
- **AND** changing only LFE amplitude affects its sample statistics while leaving integrated loudness unchanged

### Requirement: Withhold loudness for ambiguous assignments

If any selected role falls outside the supported mapping, a selected
role is unknown on a source with more than two channels, or no contributing
channel remains, the toolkit SHALL report loudness unavailable with the
reason. It SHALL NOT infer a layout from selected column count or order,
discard an unknown contributor or relabel an LFE as mono.

#### Scenario: Two tracks of a multichannel capture

- **WHEN** a caller selects [2, 0] from unlabelled four-channel raw PCM
- **THEN** the result reports the missing assignment and still provides statistics for both channels and their relationship

#### Scenario: A subwoofer channel alone

- **WHEN** the only selected channel is declared low frequency effects
- **THEN** loudness is unavailable because all selected channels are excluded, even if its RMS is high

### Requirement: Use complete loudness blocks

Loudness SHALL use complete 400 ms blocks starting at the selection start
and advancing by 100 ms. Report block and hop lengths in frames, count,
absolute covered bounds and unused tail length. A selection without a
complete block SHALL yield an insufficient-duration reason. The toolkit
SHALL NOT use partial blocks, pad the selection or shorten the gate.

#### Scenario: The first complete block

- **WHEN** a 48000 Hz selection grows from 19199 to 19200 frames
- **THEN** coverage changes from no eligible block to exactly one candidate block

#### Scenario: The signal begins in a partial tail

- **WHEN** frames [48000, 67200) at 48000 Hz are silent and [67200, 71040) contain a tone, and the caller selects [48000, 71040)
- **THEN** only [48000, 67200) contributes a candidate block, with 3840 unused frames and no gated loudness value
- **AND** sample peak and RMS still reflect the tone

### Requirement: Make gating outcomes interpretable

The toolkit SHALL use a strict absolute gate above −70 LUFS and a
relative gate strictly above the level of the absolute survivors' mean
weighted power minus 10 LU. Average the powers passing both gates before
conversion to LUFS. Report gate thresholds when defined and surviving
counts after each stage. If none survive, report that outcome separately
from zero amplitude, insufficient duration or unsupported layout.

#### Scenario: A nonzero signal below the gate

- **WHEN** a three-second mono sine has a peak of −90 dBFS at 997 Hz and 48000 Hz
- **THEN** the absolute gate admits no blocks, the relative threshold is unavailable and no finite loudness is returned
- **AND** the channel is not classified as digitally silent

#### Scenario: Quiet sections pass only the absolute gate

- **WHEN** both stereo channels carry the same 1 kHz sine at −36 dBFS peak for 10 s, −23 dBFS for 60 s and −36 dBFS for 10 s at 48000 Hz
- **THEN** fewer blocks pass both gates than pass the absolute gate and the result is −23.0 LUFS within 0.1 LU
