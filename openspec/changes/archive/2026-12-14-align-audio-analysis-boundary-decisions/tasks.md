# Tasks

## 1. Align event search support and association

- [x] 1.1 Extend `toolkit/tests/test_comparison.py` with the [mixed-rate repeat](specs/recording-comparison/spec.md) at zero tolerance. Reproduce the incorrect A miss at 254 frames. Check `unsupported` and `truncated` there, mutual matching at 256 frames and a genuine `unmatched` result after breaking the only eligible repeat.
- [x] 1.2 Derive eligible anchors in `_comparison_events.py` for the [seven categories or groups](design.md#derive-eligible-anchors-once-per-query). Check the minimum extent, original scan context and cell alignment at the paired stop, including refined attenuation onsets and the final ringing window.
- [x] 1.3 Use that geometry for lookup, empty searches and reverse uniqueness. Keep actual interval and observed-edge checks before limiting witnesses. Run the new repeat case and existing zero-run, impulse, exact-tolerance, ambiguity, omission and index-failure checks. Verify each physical hit counts once across overlapping ranges.
- [x] 1.4 Update the comparison method revision and the event association guidance in `toolkit/README.md`. Check the example and reported counts distinguish a geometrically impossible search from a supported miss without claiming a loss.

## 2. Make frequency boundaries consistent

- [x] 2.1 Give `WindowGrid` exact spacing, bin center and first-null calculations. Apply the same decimal edge convention to FFT and native band bounds and check background masks, nearest-bin ties and flank offsets. Verify the [fractional band edge](specs/spectral-analysis/spec.md) and existing padded, odd-FFT and Nyquist cases. Extend `test_spectrum.py` only for an uncovered rounding failure.
- [x] 2.2 Use those operations in `_lines.py` and `_comparison_spectrum.py`, carrying exact distances and widths through each decision. Run existing fractional harmonic, alias, cross-grid tie and incompatible support cases. Verify strict JSON retains numeric Hz values and padding leaves physical resolution unchanged.
- [x] 2.3 Extend `toolkit/tests/test_events.py` with small generated 44.1 kHz decays using 221-frame Hann windows. Reproduce the disagreement between bins 10–12 and 14–16 and include a spread beyond two bins that otherwise meets the ringing criteria.
- [x] 2.4 Keep peak bins integral throughout the ringing decision in `_transients.py`. Verify both two-bin cases qualify, a wider intermediate excursion fails and existing burst, decay and steady-line controls retain their expected evidence. Check reported ranges and tolerance in Hz.

## 3. Preserve method provenance across operations

- [x] 3.1 Assign a distinct corrected event revision, propagate it through summaries, detail and candidate validation, and identify any changed spectrum or plot methods. Check that the same selection has distinct scan IDs under the two revisions, a mismatched candidate cannot be rebound and comparison references the corrected scan.
- [x] 3.2 Update the toolkit's detector and spectrum guidance with the inclusive boundary rules and revision distinction. Check a temporary generated fixture through Python and the CLI for consistent findings and method identities. Record the environment versions used.
- [x] 3.3 Verify the [trial plan](../../../../docs/research/artifact-trial-plan.md#comparisons) and evaluator still select scanner commit `543520b` and revision 1 independently of the corrected toolkit. Keep the validation installation isolated, the holdout closed and thresholds, ranking and searched lengths unchanged.

## Verification environment

On 14 December 2026, the Python and CLI checks used the WSL2 development
environment with toolkit 0.1.0, Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1,
SoundFile 0.14.0, libsndfile 1.2.2, Matplotlib 3.11.2 and Zstandard 0.26.0.
On the generated 44.1 kHz decay, both interfaces returned the same findings
and method revisions. The single and paired spectrogram PNGs each matched
byte for byte across interfaces.
