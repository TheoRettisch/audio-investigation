# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Distinguish corrected detections from the frozen baseline

The toolkit SHALL identify scans using the corrected ringing decision
with a method revision distinct from the frozen revision 1 scanner.
Scan identifiers and candidate bindings SHALL reflect that distinction
even when the two methods happen to find the same events.

#### Scenario: A baseline candidate is revisited

- **WHEN** the same selection and detection settings are scanned under the frozen and corrected methods
- **THEN** the summaries and detail records identify their respective scans and a baseline candidate cannot be attributed to the corrected scan
