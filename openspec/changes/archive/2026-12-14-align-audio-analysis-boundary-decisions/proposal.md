# Proposal

## Why

An event comparison can report a missed repeat where no complete repeat
could fit. At 44.1 kHz, rounding two peak frequencies before subtraction
can also turn one two-bin decay into a burst while an equally wide decay
qualifies as ringing.

## What Changes

- Use the same event geometry to find counterparts and decide whether
  a search was possible. Distinguish an impossible placement from a
  supported search with no detection on the mapped channel.
- Make inclusive frequency decisions from exact bin positions and
  window support across ringing, line matching, band selection and
  background estimates. Keep numerical transforms in NumPy.
- Distinguish corrected methods and their results from earlier ones.
  Preserve the [frozen scanner and trial plan](../../../../docs/research/artifact-trial-plan.md#comparisons)
  for independent validation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `recording-comparison` — Define when a complete counterpart fits and
  how to compare peak frequencies on different native grids.
- `artifact-candidates` — Apply the inclusive first-null limit to the
  full sequence of dominant bins used to identify ringing.
- `spectral-analysis` — Use consistent exact frequency boundaries for
  in-band support, background counts and line decisions.

## Impact

Second in the review sequence. Python and the CLI can report different
categories, associations, support and method identities at these
boundaries. Retain the current interfaces, bounded event index, numerical
units and distinction between candidates and listening judgments.
Thresholds, review order, repeat lengths and adoption decisions stay
outside this work. [Detector validation](../../validate-audio-artifact-detection/proposal.md)
continues separately.
