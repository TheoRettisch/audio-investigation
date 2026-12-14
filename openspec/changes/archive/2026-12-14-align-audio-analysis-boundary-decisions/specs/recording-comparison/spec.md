# Spec Delta

## ADDED Requirements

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
