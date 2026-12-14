# artifact-candidates Specification

## Purpose

Direct a listener to suspicious passages in a single recording and show
which original samples and assumptions support each candidate.

## Requirements

### Requirement: Localize abrupt changes on each selected channel

The toolkit SHALL search independently at the source rate for brief
impulses or clicks, step-like discontinuities and transient bursts.
Identify the original channel and an absolute half-open event interval,
distinguishing the observed peak or join from any estimated onset, end
or wider measurement support. Preserve separate events when the signal
returns to baseline between distinct resolved peaks.

#### Scenario: Opposite impulses survive channel selection

- **GIVEN** a 48 kHz recording with isolated +0.75 FS samples at frames 60000 and 61920 on channel 2 and their negatives on channel 0 against zero
- **WHEN** the scan covers [48000, 76800) in order [2, 0]
- **THEN** it locates both one-frame impulses on each channel at 1.250 and 1.290 s with the correct signs, even though their mean would cancel
- **AND** a larger spike on channel 1 or at frame 76800 contributes nothing

#### Scenario: A jump persists

- **WHEN** a steady −0.25 FS value steps to +0.25 FS at frame 2400 between two 50 ms plateaus at 48 kHz
- **THEN** the discontinuity identifies frame 2400 as the first changed frame and reports a +0.5 FS jump
- **AND** it leaves the reason for the change open

### Requirement: Distinguish gaps from reduced level

The scan SHALL locate contiguous exact zeros separately from a short,
nonzero level collapse between active flanks. Report the measured run
length or level contrast, units, reference intervals and timing precision.
A quiet window, isolated zero crossing or aggregate zero count alone
SHALL NOT establish a gap, dropout or missing samples.

#### Scenario: A mute and an attenuation have different evidence

- **GIVEN** a steady alternating ±0.25 FS signal at 48 kHz with 50 ms of unchanged material on both sides of [4800, 5280)
- **WHEN** that interval is zeroed on channel 0 and reduced to ±0.0025 FS on channel 1
- **THEN** channel 0 has an exact 480-frame zero run over [4800, 5280) and channel 1 has a nonzero dropout candidate overlapping the interval
- **AND** the latter estimates both edges within 2 ms and identifies approximately 40 dB of interior attenuation relative to its flanks

#### Scenario: A fade reaches silence

- **WHEN** a selection ends partway through a run of zeros after a gradual fade
- **THEN** any reported run ends at the selection stop with its continuation and recovery unknown
- **AND** the scan makes no claim of an interruption between two active passages

### Requirement: Find decaying oscillations and brief energy changes

The toolkit SHALL localize short energy bursts and examine concentrated
oscillatory tails for ringing candidates. Report measured time support,
level change and, for ringing, the dominant frequency and evidence of
decay with their resolution. Preserve plausible alternatives including
natural resonance and intentional attacks. The spread of dominant bins
across all attack windows SHALL pass the frequency test up to and
including one exact first-null half-width.

#### Scenario: Decay follows an isolated excitation

- **GIVEN** a 48 kHz quiet baseline, an impulse at frame 4800 and a 3000 Hz tail starting there at 0.5 FS peak with a 10 ms exponential time constant
- **WHEN** the scan includes the next 50 ms and surrounding quiet
- **THEN** it identifies decaying energy near 3000 Hz within one reported resolution width and locates the start within 5 ms of frame 4800
- **AND** it distinguishes the tail from the excitation and leaves its origin unresolved

#### Scenario: A burst has no tonal tail

- **WHEN** a 5 ms broadband burst interrupts steady low noise without a decaying line
- **THEN** a transient candidate overlaps the burst with elevated energy relative to the surroundings
- **AND** the level change alone produces no ringing classification

#### Scenario: Equivalent sweeps touch the first null

- **GIVEN** two decaying attacks at 44100 Hz meeting all other ringing criteria in eleven 221-frame Hann windows without padding
- **WHEN** the dominant bins range from 10 to 12 in one attack and from 14 to 16 in the other
- **THEN** both are ringing candidates with a spread of 88200/221 Hz, equal to the reported tolerance before rounding
- **AND** neither becomes a burst alone because of its center frequency

#### Scenario: An intermediate window exceeds the limit

- **WHEN** the dominant bin starts at 10, reaches 13 and returns to 11 on the same grid
- **THEN** the three-bin spread fails the ringing frequency test even though the endpoints differ by only one bin
- **AND** an independently qualifying burst remains reportable

### Requirement: Verify adjacent repeated sequences

For requested block lengths the scan SHALL check adjacent sequences at
arbitrary source offsets. Report both matching intervals, length,
channel, comparison basis and search limits. Verify exact native matches
at stored precision where available. Distinguish constant or periodic
content from evidence of an anomalous repeat. Matching samples alone
SHALL NOT establish duplication by a device.

#### Scenario: A copied block starts off the read grid

- **WHEN** a nonperiodic 64-frame signed PCM block at [1021, 1085) repeats at [1085, 1149) amid unrelated samples and length 64 is searched
- **THEN** the scan identifies both intervals and the exact native match even if a read ends inside the second copy
- **AND** changing one low bit of a high-valued 32-bit word defeats that exact match

#### Scenario: A periodic source or a lossy decode

- **WHEN** a periodic tone or constant sequence produces many successive matches
- **THEN** the result suppresses or qualifies the recurring pattern without claiming independent playback faults
- **AND** for MP3 any equality finding is limited to decoded samples with native comparison unavailable

### Requirement: Require a sequence expectation for missing values

The toolkit SHALL support a caller-declared signed integer PCM channel
that counts up by one per frame without resets or wrap in the selected
interval. Report forward skips relative to that assumption, showing both
observed neighbors and the absent values. Without a supported expectation,
keep the amount of any loss unresolved. Never invent samples, assign
source frames to absent values or move later coordinates.

#### Scenario: A counter skips over three values

- **WHEN** a declared counter reads 99, 100, 104, 105 at source frames [900, 904)
- **THEN** the result locates the join between 901 and 902 and identifies 101 through 103 as missing under the declared progression
- **AND** source frame 902 still holds 104 and loss from other channels or a physical cause remains unproven

#### Scenario: A join admits other explanations

- **WHEN** an ordinary waveform jumps, a declared counter goes backwards or a run of zeros occupies recorded frames
- **THEN** the observation supplies no unique count of omitted frames
- **AND** a reset or wrap that contradicts the counter assumption is flagged rather than converted into a large loss

### Requirement: Explain priority and sensitivity

The toolkit SHALL rank candidates deterministically for review with
stable tie handling, category, source binding, measured values and units,
score basis, effective criteria, local reference and uncertainty. Disclose
how context and signal level affect thresholds, including behavior at zero
baseline. Give totals and omissions when limiting results. Rank SHALL NOT
represent a probability, perceptual judgment or finding of fault.

#### Scenario: The strongest event comes last

- **WHEN** otherwise identical isolated impulses of 0.2 and 0.8 FS occur far apart in equal quiet backgrounds and the limit is one
- **THEN** the stronger impulse ranks first even if it arrives in the final read, with the omitted count and both events available in requested detail
- **AND** changing only the limit leaves the evidence and relative order unchanged

#### Scenario: A threshold can miss events

- **WHEN** a brief excursion clears its local criterion in a quiet passage but falls below the effective criterion in dense material
- **THEN** the scan discloses the sensitivity and local basis and leaves possible masked or weaker events unresolved
- **AND** a sharp intentional attack that clears the criterion remains a candidate with ambiguous interpretation

### Requirement: State actual detector support

For each method the scan SHALL disclose examined channels and intervals,
insufficient or one-sided context and unsearched regions. Results SHALL
be independent of internal read boundaries. Use only selected samples.
Do not manufacture transitions at boundaries or report insufficient
support as a clean result. Even a completed scan with no candidates
SHALL leave undetected events possible.

#### Scenario: An abrupt crop of steady material

- **WHEN** the selected interval is constant and nonzero but has very different neighbors just outside both ends
- **THEN** neither the crop edges nor internal read seams produce artificial impulses, dropouts or ringing
- **AND** a one-frame crop lacks support for a jump comparison

#### Scenario: A clean control crosses a read boundary

- **WHEN** a steady 1 kHz sine spans several reads at 48 kHz with no injected event
- **THEN** the scan yields no isolated jump, gap or decaying tail at a seam or zero crossing and distinguishes any periodic matches from unusual repeats

### Requirement: Distinguish corrected detections from the frozen baseline

The toolkit SHALL identify scans using the corrected ringing decision
with a method revision distinct from the frozen revision 1 scanner.
Scan identifiers and candidate bindings SHALL reflect that distinction
even when the two methods happen to find the same events.

#### Scenario: A baseline candidate is revisited

- **WHEN** the same selection and detection settings are scanned under the frozen and corrected methods
- **THEN** the summaries and detail records identify their respective scans and a baseline candidate cannot be attributed to the corrected scan
