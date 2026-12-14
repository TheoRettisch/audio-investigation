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
