# integrated-loudness Specification

## Purpose

Provide a reproducible integrated loudness estimate where the selected
recording, channel assignments and available duration support it.

## Requirements

### Requirement: Estimate loudness over the selected programme

The toolkit SHALL estimate integrated LUFS relative to nominal full scale
using ITU-R BS.1770-5 Annex 1 K-weighting and gating with the channel
profile below. Use only selected samples at the recorded rate, starting
at rest, without gain adjustment or resampling. Report the rate, method,
startup and bandwidth limitations. The estimate SHALL carry no claim of
compliance, audibility or subjective loudness of tones.

#### Scenario: An isolated mono reference

- **WHEN** a caller selects exactly three seconds of a unity-peak 997 Hz mono sine at 48000 Hz between louder passages
- **THEN** the estimate is −3.01 LUFS within 0.1 LU and changing only the surrounding samples has no effect

### Requirement: Support a continuous range of source clocks

The meter SHALL support every integer rate from 8000 through 1048575 Hz
accepted by recording input. The K-weighting magnitude response SHALL
match the 48000 Hz reference within 0.1 dB from 20 Hz to the lesser of
20000 Hz and source Nyquist. This profile tolerance concerns filter gain.
It does not bound changes in gate membership. Outside this range of
clocks, report `unsupported_rate` for loudness.

#### Scenario: Low-rate speech and high-rate measurement clocks

- **WHEN** a mono recording contains three seconds of a unity-peak sine at 2500 Hz sampled at 8000 Hz, or at 40 Hz sampled at 384000 Hz
- **THEN** the respective estimates are −0.12 and −9.27 LUFS within 0.1 LU
- **AND** the reported scope is the original sample grid in each case

#### Scenario: An unsupported clock

- **WHEN** the caller analyzes a valid 6000 Hz recording
- **THEN** the result identifies the clock outside the loudness profile and retains signal statistics at 6000 Hz

### Requirement: Associate channel weights with the source

The toolkit SHALL report each selected source index, role, power weight,
basis and exclusions. Resolve positions against the full source layout.
Weight declared fronts (including left/right of centre), back centre and
top channels by 1, sides by 1.41 and LFE by 0. Treat back left/right as
distinct rears at weight 1 when both sides are present in the source.
Disclose position assumptions. Sum selected powers without mixing,
duplicating a solo or compensating for channel count.

#### Scenario: A stereo signal cancels in mono

- **WHEN** an unlabelled stereo recording contains a steady sine on one channel and its exact inverse on the other, both well above the gates
- **THEN** the two-channel estimate is approximately 3.0103 LU above either channel alone
- **AND** the result identifies the assumed weights and the solo as a different scope

#### Scenario: A declared LFE is first in the selection

- **WHEN** a selection reorders a declared LFE, side right and front left channel in that order
- **THEN** the first contributes no loudness power, the second has weight 1.41 and the third has weight 1
- **AND** changing only LFE amplitude affects its sample statistics while leaving integrated loudness unchanged

#### Scenario: A rear solo keeps its 7.1 context

- **WHEN** equal isolated tones well above the gates are measured separately on source channels 4 and 6 of WAVE mask `0x63f` (back left and side left)
- **THEN** channel 6 reads about 1.4922 LU higher than channel 4 even though each selection contains one channel

### Requirement: Distinguish missing assignments from exclusions

Without caller assignments, the toolkit SHALL assume weight 1 for unknown
roles only on one- or two-channel sources and disclose this assumption.
Selected unknowns on larger sources and back left/right without both
sides require assignments. Report `missing_assignment` with unresolved
indices and withhold loudness for the selection. If all weights resolve
to zero, report `all_excluded`. Never infer roles from a crop, selection
order, filename or signal content.

#### Scenario: Two tracks of a multichannel capture

- **WHEN** a caller selects [2, 0] from unlabelled four-channel raw PCM
- **THEN** the result reports the missing assignment and still provides statistics for both channels and their relationship

#### Scenario: The sole surround pair is marked as back

- **WHEN** a 5.1 WAVE with mask `0x3f` is analyzed without caller assignments
- **THEN** the result identifies channels 4 and 5 as needing a surround or rear interpretation
- **AND** selecting just the three fronts needs no extra metadata, while a `0x60f` 5.1 side pair already has weight 1.41

#### Scenario: A subwoofer channel alone

- **WHEN** the only selected channel is declared low frequency effects
- **THEN** loudness is unavailable because all selected channels are excluded, even if its RMS is high

### Requirement: Accept explicit programme weights

An optional assignment SHALL bind exactly one power weight per selected
source index. Accept 1, 1.41 and 0 (LFE only). Caller weights replace
unknown-role assumptions and resolve ambiguous backs to 1 or 1.41.
Reject incomplete, extra, duplicate, non-numeric, boolean, out-of-profile
or conflicting assignments as `invalid_analysis`, including attempts to
change fixed weights. Keep input roles and raw interpretation intact.
Identify caller assignments in summary and detail.

#### Scenario: A caller identifies the conventional surround pair

- **WHEN** a caller identifies the two back positions in mask `0x3f` as 3/2 surrounds by assigning 1.41 to each, 1 to each front and 0 to LFE
- **THEN** the loudness matches the same signals in a 5.1 side layout and the original back roles remain recorded

#### Scenario: A conflicting assignment is supplied

- **WHEN** a caller gives a declared LFE weight 1 or omits a selected index from an explicit assignment
- **THEN** analysis fails with an invalid option even if the recording is too short for loudness

### Requirement: Use complete loudness blocks

For rate R in Hz, loudness SHALL use complete blocks of round(4R/10)
frames at offsets round(jR/10) from the selection start for j = 0, 1, …
Round to nearest frame with ties up, independently for each start. Report
width, hop rule and actual step sizes, count, absolute covered bounds
and unused tail. With no complete block report `too_short` and no
covered interval. Never pad or admit a partial block.

#### Scenario: The first complete block

- **WHEN** a 48000 Hz selection grows from 19199 to 19200 frames
- **THEN** coverage changes from no eligible block to exactly one candidate block

#### Scenario: A half-frame hop must not accumulate drift

- **WHEN** the selection is [100, 6715) at 11025 Hz
- **THEN** three blocks of 4410 frames start at 100, 1203 and 2305, ending coverage exactly at 6715
- **AND** removing the last frame leaves two blocks and 1101 unused frames

#### Scenario: The signal begins in a partial tail

- **WHEN** frames [48000, 67200) at 48000 Hz are silent and [67200, 71040) contain a tone, and the caller selects [48000, 71040)
- **THEN** only [48000, 67200) contributes a candidate block, with 3840 unused frames and no gated loudness value
- **AND** sample peak and RMS still reflect the tone

### Requirement: Make gating outcomes interpretable

For block power P (sum of weighted channel mean squares), use
L(P) = −0.691 + 10 log10(P) LUFS. Zero fails both gates. The toolkit
SHALL keep blocks strictly above −70 LUFS, then those survivors strictly
above L(their mean power) minus 10 LU. Return L(the final mean power).
Report both survivor counts and thresholds when defined. If no blocks
survive, report `below_gate` and no finite loudness.

#### Scenario: A nonzero signal below the gate

- **WHEN** a three-second mono sine has a peak of −90 dBFS at 997 Hz and 48000 Hz
- **THEN** the absolute gate admits no blocks, the relative threshold is unavailable and no finite loudness is returned
- **AND** the channel is not classified as digitally silent

#### Scenario: Quiet sections pass only the absolute gate

- **WHEN** both stereo channels carry the same 1 kHz sine at −36 dBFS peak for 10 s, −23 dBFS for 60 s and −36 dBFS for 10 s at 48000 Hz
- **THEN** fewer blocks pass both gates than pass the absolute gate and the result is −23.0 LUFS within 0.1 LU
