# recording-comparison Specification

## Purpose

Compare two supplied recordings while keeping differences in the original
evidence distinguishable from the effects of timing and level adjustments.

## Requirements

### Requirement: Bind both selections and their channel correspondence

The toolkit SHALL accept two independently validated selections A and B,
each defaulting to the entire recording. Retain both source summaries,
absolute half-open frame bounds and ordered channels. Accept ordered
one-to-one pairs of selected source indices. Only two solos imply a pair.
Require an explicit map otherwise. Report selected but unpaired channels,
declared roles and unknown or conflicting roles. Never infer a mix, swap
or role from similarity.

#### Scenario: Different layouts and recording origins

- **WHEN** A selects [48000, 96000) in order [2, 0, 3] and B selects [96000, 144120) in order [1, 0] with pairs (2, 0) and (0, 1)
- **THEN** the first pair uses A channel 2 and B channel 0, the second A channel 0 and B channel 1, and A channel 3 is unpaired
- **AND** an unknown track stays unlabeled even if its partner has a declared speaker role

#### Scenario: An ambiguous or invalid map

- **WHEN** a caller omits the map for two stereo selections, repeats a channel in two pairs or names an unselected channel
- **THEN** the request fails with the offending mapping or missing correspondence identified, without pairing by position

### Requirement: Retain an unmodified comparison in every result

The toolkit SHALL report original sample peak, RMS including DC, signed
mean, exact zeros and representation-specific limit counts per selected
channel over each full selection at its own rate and level. Also compare
mapped pairs at zero shift from the selection starts over their shared
duration. Keep requested source evidence, unmatched regions and original
results unchanged and available beside every derivative, including when
a requested adjustment is unavailable.

#### Scenario: A loud tail has no counterpart

- **WHEN** A has 48000 frames at 48 kHz and B has 60000 at that rate with its only overload in the last 12000
- **THEN** B's original peak and limit counts include the overload and the zero-shift pair covers only the first 48000 frames
- **AND** requesting alignment leaves the original measurements and the identified B-only tail unchanged

#### Scenario: Rates differ

- **WHEN** two one-second selections contain 44100 and 48000 frames respectively
- **THEN** both original summaries and their common one-second extent are available
- **AND** native pointwise measures are unavailable with a rate mismatch reason even if a separate converted comparison succeeds

### Requirement: Measure relationships on the actual paired samples

For each available common grid and timing basis the toolkit SHALL report
pair count, both RMS levels, A minus B in dB and signed mean-centred
Pearson correlation. Withhold the ratio at zero RMS and correlation below
two samples or at zero variance. Qualify same or opposite polarity evidence
by the measured sign, strength and timing support. Leave polarity
unresolved for weak or ambiguous evidence. Never flip a signal implicitly
or diagnose wiring.

#### Scenario: An inverted quieter counterpart

- **WHEN** after supported alignment a varying B equals −0.5 times A throughout the overlap
- **THEN** correlation is −1, the RMS difference is about +6.0206 dB and the result identifies evidence of opposing polarity on this interval
- **AND** exchanging A and B reverses the level difference while preserving the correlation

#### Scenario: Flat material

- **WHEN** A is silent and B is constant at 0.125 FS
- **THEN** the ratio, correlation and polarity are unavailable with reasons while the RMS levels remain 0 and 0.125 FS

### Requirement: Localize the signed residual

For every pointwise comparison the toolkit SHALL measure A minus B on the
stated grid using only paired samples, retaining DC and polarity. Report
RMS and absolute peak in FS and dBFS, signed value and both source locations
at the earliest nonzero maximum. Identify a zero residual without inventing
an event or finite log floor. Keep the unscaled aligned residual available
after matching gain. Cancellation alone SHALL NOT establish bit identity,
audibility or cause.

#### Scenario: A defect remains after a fixed shift

- **GIVEN** 48 kHz selections starting at A frame 48000 and B frame 96000 with 48000 paired frames at a B delay of 120 frames
- **WHEN** the only change after that shift is an extra +0.25 FS in B at frame 108120
- **THEN** the peak residual is −0.25 FS at A [60000, 60001) and B [108120, 108121), and RMS is 0.25/√48000 FS
- **AND** the otherwise identical control without the change yields zero residual on that overlap

#### Scenario: Correlation conceals a DC difference

- **WHEN** a varying signal in B equals A plus 0.125 FS at every paired frame
- **THEN** correlation is +1 while the signed residual remains −0.125 FS with RMS 0.125 FS

### Requirement: Separate optional gain matching from measured levels

Only on explicit request the toolkit SHALL derive a single positive B
multiplier from RMS(A) divided by RMS(B) on one specified pair and reference
interval within paired coverage. Apply it to all B pairs in a separate
numerical comparison. Record the parent result, reference on both sources,
levels, factor, dB change and risk of fitting away a difference. Withhold
the adjustment for missing support or zero reference levels. Preserve the
original interchannel balance.

#### Scenario: A level change follows the reference

- **WHEN** B has half A's amplitude on the reference but one quarter on a later passage
- **THEN** gain matching multiplies B by two on both passages, retaining the later 6.0206 dB deficit and its uncompensated 12.0412 dB difference for that passage
- **AND** using the changed passage itself as reference discloses that the fit can conceal the effect there

#### Scenario: A silent reference

- **WHEN** the stated pair has zero B energy on the reference and measurable energy elsewhere
- **THEN** gain matching is unavailable without selecting a louder interval or losing the unscaled result

### Requirement: Compare spectral properties with compatible support

On request the toolkit SHALL compare original per-channel band power and
prominent frequencies and levels over a stated common Hz range. Report
source intervals, window duration, bin spacing, resolution, scaling and
coverage on each side. Compare equivalent support and units for numerical
deltas. Identify bandwidth exclusions, unresolved lines and inadequate
support instead of inferring a missing component or comparing bin numbers
across unlike grids.

#### Scenario: The same component at different rates

- **WHEN** one-second 44.1 and 48 kHz solos contain a 1 kHz sine of 0.5 and 0.25 FS peak respectively, measured with 100 ms Hann windows in 900–1100 Hz
- **THEN** both report the 1 kHz line within one bin and A has about 6.0206 dB more band power than B
- **AND** a component above 22050 Hz in B cannot be reported as missing from A

#### Scenario: One side lacks the aperture

- **WHEN** only one recording supports the requested observation length
- **THEN** that side's spectrum is available and the other side and the difference give insufficient support

### Requirement: Relate detected events without erasing uncertainty

On request the toolkit SHALL compare original detections by mapped channel,
category and timing basis using a disclosed tolerance. Link both anchors,
intervals, scan identities and signed timing difference for unique matches.
Distinguish competing matches, unmatched detections, out-of-overlap and
unsupported regions. Consider all detections before limiting display.
Report search settings, support, counts and omissions. A missing candidate
SHALL NOT establish absence of a defect.

#### Scenario: Ranking hides a counterpart

- **WHEN** a corresponding impulse at the chosen delay falls below B's review limit because earlier gaps fill the shortlist
- **THEN** the comparison can still associate the two impulses and preserves both original locations
- **AND** reducing the display limit changes neither the association nor the counts

#### Scenario: Repeated attacks and a missing tail

- **WHEN** two B impulses fall within tolerance of a single A impulse and a later A event falls beyond B's coverage
- **THEN** the first association is ambiguous without reusing a detection or selecting by rank, and the later event has no coverage in B
- **AND** neither outcome counts as a unique match or a confirmed loss

### Requirement: Distinguish an impossible counterpart from a missed detection

In each direction the toolkit SHALL use the same eligibility rules for
search support and association. An eligible anchor must lie within the
inclusive elapsed-time tolerance on the mapped channel and admit a
complete event of that category inside paired coverage. Require detector
support and observable edges on the original selection. With no candidate,
report `unsupported` if no eligible anchor exists and `unmatched` otherwise.

#### Scenario: The repeated interval misses the paired stop by one frame

- **GIVEN** solos starting at zero with a 64-frame repeat at A [128, 192) at 48 kHz and B [64, 128) at 24 kHz, with both preceding blocks observed
- **WHEN** A contains 254 frames, B contains at least 128, the shortest searched repeat is 64 frames and tolerance is zero
- **THEN** paired B coverage is [0, 127), A's repeat is `unsupported` and B's repeat is `truncated`
- **AND** extending A to 256 frames admits [0, 128) on B and the two unique repeats are `matched`

#### Scenario: The search fits but the samples differ

- **GIVEN** the same aligned anchors and full paired B coverage through frame 127
- **WHEN** a single changed sample breaks B's only possible 64-frame repeat and no other repeat is detected within zero tolerance
- **THEN** the complete A repeat is `unmatched` and there is no matched repeat on either side

#### Scenario: Context extends beyond overlap

- **WHEN** two otherwise unique impulses coincide within tolerance and both excursions fit, but one return is observed at the exclusive paired stop inside its original selection
- **THEN** the two impulses remain eligible and match
- **AND** if the other scan has no room to observe any return at a tolerated anchor, the complete impulse has an `unsupported` search

#### Scenario: The last eligible cell is too short for the event

- **WHEN** a tolerated burst onset has the required flanks in the original selection but no tolerated cell start leaves two complete elevated cells in paired coverage
- **THEN** the search is `unsupported` even though the onset itself fits
- **AND** a longer detected burst crossing the paired stop remains `truncated` on its own side

### Requirement: Compare native peak distances at the inclusive resolution limit

The toolkit SHALL compare the exact frequency difference between
reported peak bins on their respective native grids with the larger
first-null half-width. Equality SHALL qualify on either side of a peak.
Reporting precision SHALL NOT break a tie or turn competing lines into
a unique association. Existing limits on numerical differences and
incomplete peak lists still apply.

#### Scenario: Two lines are equally far from one counterpart

- **GIVEN** 1103-frame Hann windows at 11025 Hz without padding and complete line lists
- **WHEN** A has a peak at bin 101 and B has peaks at bins 99 and 103
- **THEN** both distances equal the first-null half-width of 22050/1103 Hz, and the association is ambiguous with no unique match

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
