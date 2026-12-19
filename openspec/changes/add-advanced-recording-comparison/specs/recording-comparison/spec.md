# Spec Delta

## ADDED Requirements

### Requirement: Compare on the applied timing model

A requested, supported fractional or drift correction SHALL add a
separate unscaled comparison with levels, signed correlation, polarity
evidence and localized A minus B residuals on the actual paired rows.
Retain native and applicable zero-shift converted results. Identify
changes in coverage and bandwidth before interpreting residual changes.
Keep reference support distinct from the similarity of each target.

#### Scenario: An unrelated target shares the pilot

- **WHEN** a supported drift correction from a common pilot aligns one target pair but another contains independent takes
- **THEN** both pairs use the same timing and have separate similarity and residual evidence
- **AND** the weak pair retains its measured difference without a polarity verdict or inference that a new defect occurred

#### Scenario: A shorter comparison excludes a defect

- **WHEN** the original contains a peak outside the corrected overlap
- **THEN** the original still includes the peak, the corrected counts exclude it and the result discloses the lost coverage
- **AND** a lower residual on the shorter interval does not establish that the correction removed the defect

### Requirement: Keep a gain reference inside the corrected fit interval

When gain matching follows a requested advanced alignment the toolkit
SHALL use only corrected rows fully supported inside the gain reference
on both sources, including all filter inputs. Apply the single positive
factor to all B pairs in a separate view. Preserve the unscaled result.
Withhold gain matching when its timing or reference is unavailable.

#### Scenario: A loud neighbor belongs to the test passage

- **WHEN** the corrected B signal has half A's amplitude inside an unaffected reference and a loud change immediately beyond the mapped stop
- **THEN** the fit excludes every row influenced by the change and recovers a factor of two within measurement tolerance
- **AND** if trimming leaves no eligible rows the fit is unavailable without widening the reference

### Requirement: Relate original events through corrected timing

On request the toolkit SHALL keep original event comparisons and use
the inverse of the applied map to relate native anchors in elapsed A
seconds. Apply inclusive tolerance and complete-event eligibility in
both directions before rounding or limiting display. Retain native scan
identities, both anchors, the predicted position and exact signed
discrepancies in A seconds and each source's native frames.
Do not rescan interpolated samples as original evidence.

#### Scenario: A moved marker falls just inside tolerance

- **GIVEN** equal 48 kHz rates, B row = 0.5 + 1.00005 times A row, and unique eligible anchors at A row 470000 and B row 470048
- **WHEN** the caller compares events at a tolerance of 0.5 ms
- **THEN** the corrected prediction is B row 470024 and the remaining +24 B frames correspond to 24 / (48000 × 1.00005) seconds on A, within tolerance
- **AND** the A displacement is exactly 24 / 1.00005 native frames, distinct from the 24 native B frames
- **AND** the original +48-frame difference is outside tolerance and a corrected tolerance of 0.4999 ms also excludes the pair

#### Scenario: The mapped overlap clips an event

- **WHEN** a tolerated native anchor lies inside corrected coverage but its full event extends past the mapped exclusive stop
- **THEN** that event is truncated and cannot supply a match
- **AND** the other side distinguishes lack of any eligible placement from an eligible search with no detection

#### Scenario: An anchor has no unique counterpart

- **WHEN** a displayed corrected event is ambiguous, unsupported, unmatched, truncated or outside paired coverage
- **THEN** the example retains its actual side, scan ID, candidate key, basis, pair and status without requiring a second detection
- **AND** possible partner keys do not supply a measured displacement

### Requirement: Recognize the same measurement across previews

The toolkit SHALL preserve each comparison's own identity and expose
enough context to recognize the same measurement across display limits.
Use the ordered sources and selections, pair, basis, maps, support,
measurement method, effective measurement settings and selected quantity
or event identities. Presentation choices SHALL NOT change that
equivalence. Preserve existing identity rules for existing requests.

#### Scenario: Two previews contain the same marker

- **WHEN** a revision 6 comparison with an 11 ms event search displays the same mutual match at limits 10 and 20
- **THEN** the distinct original comparison IDs remain valid for their respective results and both identify equivalent marker evidence
- **AND** changing the search tolerance or timing basis changes the measurement context even if the anchors agree

#### Scenario: A corrected comparison has a larger preview

- **WHEN** only the event example limit changes on a drift-corrected comparison
- **THEN** the extended comparison ID and the measured associations remain the same
- **AND** each result still identifies its own displayed and omitted examples

### Requirement: Distinguish native spectra from paired spectral measurements

The toolkit SHALL preserve requested original spectra on their native
clocks. Identify the timing basis, support and bandwidth of every
paired spectral result. If corrected intervals cannot provide equivalent
native apertures and coverage, give the limitation and withhold the
unsupported native delta.

#### Scenario: Different elapsed durations

- **WHEN** drift makes a common corrected interval span unequal native durations
- **THEN** the original spectra remain available and the toolkit identifies any unsupported corrected native comparison
- **AND** the frequencies of a resampled spectrogram never replace the native estimates

### Requirement: Resolve phase and coherence by frequency

On request the toolkit SHALL report B relative to A phase in degrees
and magnitude-squared coherence from averaged cross and auto spectra
for each mapped pair on the unscaled common grid and each available
aligned or corrected grid. Give exact bin frequencies, sign convention,
windowing, resolution, averaging, support, timing basis and limitations.
Keep the original timing evidence visible. Do not silently align,
invert or compensate a channel.

#### Scenario: A phase lag reverses with channel order

- **GIVEN** simultaneous 48 kHz channels with stable 1 kHz energy, B lagging A by 12 frames across sufficient windows
- **WHEN** the caller pairs the two channels from the same recording without alignment
- **THEN** B relative to A is −90 degrees at 1 kHz and reversing the pairing gives +90 degrees with the same coherence
- **AND** no delay is estimated or applied

#### Scenario: Inverted broadband channels

- **WHEN** B is an inverted, attenuated copy of A over many distinct broadband windows
- **THEN** bins with sufficient excitation and distributed support show a half-cycle phase difference modulo one turn and coherence near one
- **AND** those results alone establish neither the wiring nor a causal explanation

### Requirement: Withhold unsupported spectral conclusions

The toolkit SHALL report the admissible band, excitation and replication
criteria, contributing counts and exclusion reasons. Withhold coherence
and phase without sufficient distinct observations or energy on both
sides. Report supported low coherence while withholding unreliable phase.
Qualify all results by timing uncertainty. A high coherence value alone
SHALL NOT establish common timing, audibility or probability of a cause.

#### Scenario: A single complete window

- **WHEN** a pair contains one complete window with energy on both sides
- **THEN** the result identifies insufficient averaging and supplies neither a unity coherence claim nor a supported phase

#### Scenario: One silent channel

- **WHEN** one channel has no energy in the requested band
- **THEN** the result identifies unavailable bins without reporting zero coherence or a zero-degree offset

#### Scenario: Unrelated broadband signals

- **WHEN** independently generated noise passages provide adequate averaging and excitation but low coherence
- **THEN** the coherence measurement remains visible, phase is unresolved and no channel is shifted to improve the score

### Requirement: Check which windows support the aggregate

The toolkit SHALL include all complete windows in the aggregate.
For each bin require jointly excited windows to supply at least 90%
of each channel's power and of the sum of cross-product magnitudes.
No single pair of windows, including exact repeats, may supply over
50% of any jointly excited total. Report limits, shares and reasons.
On failure withhold both measurements and local departure. Keep
diagnostic coherence separate from supported values.

#### Scenario: One excluded window determines the angle

- **GIVEN** eight distinct jointly excited windows with cancelling cross-products and a ninth failing excitation but contributing over 99% of both powers
- **WHEN** the all-window coherence exceeds 0.99
- **THEN** the result exposes the concentration and diagnostic coherence without granting either quantity measurement support

#### Scenario: One observation dominates even among excited windows

- **WHEN** eight distinct observations qualify but one accounts for more than half of a channel's jointly excited power, alone or through identical repeats
- **THEN** the bin fails the distribution check even if the coherence calculation gives unity
- **AND** eight distinct equally weighted observations can pass the same check

### Requirement: Expose variation hidden by aggregate phase

For each bin with supported aggregate phase the toolkit SHALL give
the largest circular departure from that angle among jointly excited
windows, the earliest corresponding interval on both sources, examined
and excluded counts and remaining gaps. Keep this diagnostic distinct
from an independently supported phase or coherence measurement of one
window. Withhold it when aggregate phase is unavailable.

#### Scenario: A brief inversion survives a high coherence score

- **GIVEN** 64 distinct equal-power windows at the selected bin and common timing
- **WHEN** B copies A except for inversion in the 41st window
- **THEN** the aggregate phase is zero degrees and coherence is about 0.93848 while the diagnostic identifies a half-turn departure in the 41st window
- **AND** a single isolated window cannot supply that diagnostic by itself
