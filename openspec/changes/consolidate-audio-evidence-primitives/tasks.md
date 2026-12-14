# Tasks

## 1. Share comparison geometry

- [x] 1.1 Extract the lagged intersection into `_comparison_grid.py` and use it in `overlap()` and the filtered reference restriction in `_comparison_gain.py`. Run existing signed-lag, empty-overlap and mixed-rate gain-isolation checks in `toolkit/tests/test_comparison.py` for both rate orders.
- [x] 1.2 Centralize paired row and filter-footprint summaries using the existing grid mappings. Check the lead-in, mixed-rate timing and fractional mapping tests for unchanged origins, contributing intervals, exact ratios and edge exclusions. Extend a case only for an uncovered fractional-boundary interaction.
- [x] 1.3 Verify the independent timing reference still transfers a delay without refitting the target. Check separate gain failures for missing paired coverage, insufficient filter support and zero levels, plus unchanged results on the remaining intervals. Defer any extraction that complicates these distinct rules.

## 2. Share recording identity

- [x] 2.1 Before editing identity code, capture representative scan and comparison IDs, checkpoint bindings and a verified render in a temporary workspace. Record versions and settings so the same generated input can be checked after extraction under identical method revisions.
- [x] 2.2 Move the path-independent source projection to `_selection.py` and use it for scan, comparison and render bindings. Compare digest inputs and identifiers against the saved examples, including ordered channels and raw interpretation. Keep output-path handling local to the renderer.
- [x] 2.3 Use the projection in `_checkpoint.py` and `_coverage.py`. Verify a previously saved render still passes validation. Run existing alias-union, changed-source, changed-clock, candidate, comparison-export and swapped-render checks. Confirm coverage retains all submitted paths and separates distinct listening views.
- [x] 2.4 Inspect the resulting dependencies and serialized results. Confirm source identity no longer depends on a renderer utility, locator checks still run where required and no evidence migration is needed. Resolve any digest discrepancy before keeping the extraction. Add a focused compatibility case only if a concrete risk remains uncovered.
