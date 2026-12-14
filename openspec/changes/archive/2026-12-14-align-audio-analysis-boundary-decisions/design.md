# Design

## Context

[Event comparison](../../../../toolkit/src/audio_investigation/_comparison_events.py)
filters real hits by containment, then estimates search support separately
when it finds none. The latter can accept a repeat start without room for
the repeated block. Meanwhile, line analysis uses rational frequencies,
comparison rounds the distance and tolerance, and ringing subtracts
rounded centers. The [proposal](proposal.md) describes the consequences.

## Goals / Non-Goals

Keep association symmetric on the original source grids. Make boundary
decisions reproducible from the disclosed settings while keeping memory
bounded. Preserve detector thresholds, family definitions, ranking,
repeat lengths, FFT scaling and the separation of measurements from
listening evidence. No calibration trial belongs in this change.

## Decisions

### Derive eligible anchors once per query

In `_comparison_events.py`, use one private calculation for both
directions of [event association](specs/recording-comparison/spec.md).
Map the anchor and inclusive tolerance to the other selection using
exact elapsed time, the shift and its own rate. Round the lower bound up
and the upper bound down. A complete integer interval must start at or
after the ceiling of the paired start and end at or before the floor of
the paired stop. Apply the original scan's support and settings for the
mapped channel. Preserve disjoint ranges and cell alignment.

| Category | Geometry for a possible event |
| --- | --- |
| Impulse | A supported change anchor, at least one excursion frame in the pair and room for an observed return in the scan. |
| Step | A supported transition with its first changed frame in the pair. |
| Gap or zero run | Fit the minimum run and observe both edges in the scan. A gap also needs room for two complete activity cells on either side. |
| Repeat | For each searched length `d`, require the preceding block in the scan and the second block `[anchor, anchor + d)` in the pair. |
| Attenuation | Fit at least two complete interior cells with the required scan flanks. Allow a refined onset up to one cell minus one frame before the interior. Apply tolerance to that onset. |
| Burst | Fit at least two complete elevated cells on the scan grid with the required flanks. |
| Ringing | Fit all eleven windows, spanning ten hops plus one window, from a supported cell start. |

Compute ranges from [scan support](../../../../toolkit/src/audio_investigation/_events.py)
and the detector's actual cell origin. Keep the existing same-category
rule for repeats. Consider the union of searched lengths with feasible
placements. Requiring the incoming hit's length alone could report no
support where a different configured length could match. Never require
flanks or the preceding witness to fit in the overlap. Rescanning a crop
would discard valid context and change the scan identity.

Keep the indexed SQLite query over the bounded search interval. Filter
by actual full bounds and observed edges and enforce eligible placements
before taking at most two distinct witnesses. A longer detected event
can fail containment even if a shorter one could fit. Use the same
geometry for the reverse uniqueness check. Avoid counting a hit twice
in overlapping ranges or enumerating individual frames.

Classify the hit itself as `out_of_overlap` or `truncated` first where
applicable. For a complete hit, empty geometry gives `unsupported`.
Nonempty geometry with no eligible detection gives `unmatched`. Keep
mutual singletons, ambiguity, chronological examples, counts and
omissions independent of display limits.

### Use the window grid for exact frequency decisions

Let [WindowGrid](../../../../toolkit/src/audio_investigation/_spectral.py)
own small exact operations. For rate `R`, aperture `N`, transform length
`F` and first null `q` native bins (Hann 2, boxcar 1), spacing is
`R/F`, center `k*R/F` and half-width `q*R/N`. Allow callers with saved
integer grid settings to use the same operations without a new FFT.

- In `_transients.py` keep integer peak indices across the eleven windows.
  Exclude DC and an actual Nyquist bin. Accept the spread exactly when
  `(max_bin - min_bin) * N <= q * F`. Preserve the attack, prominence,
  decay and burst checks. Convert median and range to Hz for the
  [ringing evidence](specs/artifact-candidates/spec.md).
- In `_lines.py` and `_comparison_spectrum.py` use those exact centers and
  widths for harmonics, folds and cross-grid matching. Compare the exact
  distance to the larger exact half-width before formatting. Keep the
  existing aperture, averaging, endpoint weighting and ambiguity checks.
- For [band and background support](specs/spectral-analysis/spec.md),
  use the existing decimal convention for validated settings
  (`Fraction(str(value))`). Derive inclusive integer bounds separately
  for FFT and native centers. Count only eligible native centers whose
  nearest FFT bins survive the background mask. Preserve nearest-bin
  tie handling and the odd-FFT endpoint. Check any rounding of flank
  offsets against the same geometry.

A floating-point epsilon would also accept some genuinely wider spreads.
Keep exact arithmetic at discrete boundaries, with NumPy arrays for
transforms, powers and masks, and ordinary numeric Hz fields in JSON.
Avoid per-bin arrays of rational objects.

### Separate corrected methods from frozen evidence

Advance the event revision from 1 and bind the new revision to scan IDs,
detail and candidate checks. Advance comparison and any affected
spectral or plot method revisions where observable decisions change.
Preserve existing verification of candidate identity. Keep historical
records under their recorded method and require a fresh scan for a new
follow-up if its earlier binding is unsupported.

The [active study](../../validate-audio-artifact-detection/design.md)
calls for revision 1 to remain installed throughout validation. Keep
that study environment pinned and isolate corrected-method checks from
it. The [trial plan](../../../../docs/research/artifact-trial-plan.md#comparisons)
and [evaluator](../../../../evaluation/measure.py) pin the baseline scanner
to `543520b8d6068f3c3ae076dafbbdff22c69d9f6d`. Revision 1 alone cannot
identify that code because later fixes retained the same number. Do
not replace the pin, relabel old scans or use the correction as evidence
for adopting any trial policy.

## Risks / Trade-offs

- Ranges and actual detector output can drift apart → derive support
  from scan settings and check real mixed-rate detections on both sides
  of the exclusive stop, including an eligible miss.
- Other consumers share the spectral grid → check affected views and
  serialized settings as well as native and padded spectra. Preserve
  existing failure reasons for inadequate support.
- A new method changes identifiers even on unchanged material → explain
  the revision boundary in the toolkit guidance and keep the frozen
  scanner independently reproducible.

## Migration Plan

Apply the association and frequency fixes in reviewable steps with their
method identities. Verify on generated controls outside the study.
Rollback restores the earlier code and method identities together.
Never rewrite existing findings or mix outputs across revisions.
