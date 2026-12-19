# Tasks

Use the existing WSL environment at `~/.venvs/audio-investigation`.
Keep generated material and exported records in temporary workspaces
outside the checkout. Extend existing checks where they cover the same
failure. Focus new coverage on record behavior and caller bindings.

## 1. Represent the investigation and its history

- [x] 1.1 Implement the [versioned record](design.md#1-use-a-versioned-snapshot-with-ordered-additions) in the toolkit, separate from individual results and listening runs. Document the v1 entries and show that a question with competing predictions can precede any evidence and preserve a later explanation's prior knowledge.
- [x] 1.2 Validate strict JSON, revision order, entry types, IDs, references and parent identity on load and update. Check that a forward reference, a foreign prediction and a different parent of the same length each fail without accepting earlier entries in the rejected update.
- [x] 1.3 Add attributed reports, historical listening citations, evidence gaps and reasoned links to predictions. Check that one observation can support one prediction and contradict another.
- [x] 1.4 Bind [controlled trials](design.md#preserve-controls-when-assessing-an-observation) as complete sets. Round-trip a failed lead and unresolved indirect control with only mute assessed. Reject missing membership, inconsistent validity and bare or relabeled support for deletion. Verify independent uses remain eligible and document the link format.
- [x] 1.5 Implement supersession, requested and achieved depth, scoped conclusions and pending review. Verify that a changed reference preserves the old links, a later contradiction remains visible until addressed and a control alone cannot establish cause for another target. Document how to read an unresolved assessment.
- [x] 1.6 Preserve [trial input roles](design.md#bind-recording-roles-within-a-trial) for targets and controls. Reject a different affected source in an indirect control on update and a conflicting saved assignment on load. Allow distinct marker intervals on one pair and a separately declared baseline.

## 2. Capture selected findings

- [x] 2.1 Implement [selection from supplied results](design.md#2-capture-selected-results-and-attributed-observations) with method, settings, selector, fingerprint, support and limitations. Use real analysis and spectrum summaries to check a cropped silent channel in order [2, 0], the missing logarithmic value and the actual spectral band and units. Reject unsupported method revisions.
- [x] 2.2 Resolve event candidates by scan identity and key. Check that a changed scan or omitted candidate cannot select a different event by rank and that a valid citation keeps the native anchor, evidence and coverage limits.
- [x] 2.3 Resolve comparison timing, residuals and event associations against the requested pair and basis. Check asymmetric crops, both source maps and an explicitly unavailable fit recorded as a gap. Reject the same residual selector on an estimate-only result. Confirm no fallback to another view and retain model details for supported corrected views.
- [x] 2.4 Extend the selector checks using existing competing-impulse and short-scan cases. Bind one-sided A and B statuses to gaps. Reject an invented partner, wrong scan, omitted association without a declared gap and incomplete matched identity. Verify either starting side preserves the same signed match.
- [x] 2.5 Document the supported selectors and limitations in `toolkit/README.md`. Check the examples against completed results and their JSON summaries, including the distinction between an unavailable measurement and an invalid selector.
- [x] 2.6 Recover [trial dependencies](design.md#recover-dependencies-on-reuse) across revision 6 previews. Reopen after assessing only mute at limit 10. Select the same marker from B at limit 20 and reject bare support for deletion. Preserve both IDs on a valid citation and reject a wrong parent or conflicting value.

## 3. Recheck evidence and expose the Python API

- [x] 3.1 Bind explicit local sources by label for imported measurements. Reconstruct each selection and check its interpretation, channel order, support and view. Verify a relocated identical source passes while the same raw bytes at a different rate fail with the affected label and entry.
- [x] 3.2 Follow [direct and indirect citations](design.md#3-separate-reading-history-from-reusing-evidence) through required controls before accepting an assessment or conclusion. Replace B at the same path and verify a conclusion using an earlier A/B assessment fails, a separate A-only update succeeds and an unrelated note needs no recordings.
- [x] 3.3 Expose `InvestigationRecord` creation, loading, extension, summary and full snapshots. Check that inspection with inaccessible originals preserves prior limits, reports checks outstanding and follows no embedded paths. Confirm caller mutations cannot change saved history or an earlier snapshot.
- [x] 3.4 Add explicit local export using staged publication. Exercise a failed source close and a destination claimed during export. Check no partial record, overwrite or success result escapes. Run the existing detail publication checks and verify a documented Python round trip in `toolkit/README.md`.
- [x] 3.5 Round-trip optional v1 [preparation links](design.md#preserve-preparation-history) on target and control uses as history without external files. Reject unvalidated direct and indirect claims while preserving ordinary file observations. Leave manifest validation and dependent reuse to verification.

## 4. Support the same workflow through the CLI

- [x] 4.1 Wire [create, show and extend](design.md#4-share-a-small-interface-across-python-and-the-cli) to the Python API with named results, sources, raw descriptions, full output and optional export. Extend CLI checks with distinct source labels and settings. Verify the selected value and channel independently before comparing Python and CLI output.
- [x] 4.2 Check a stale update and a source mismatch produce actionable stderr JSON, exit 1, empty stdout and no file. Check malformed command syntax exits 2. Document and run examples for inspecting history offline, extending it to a new file and obtaining a full snapshot without saving.

## 5. Guide the analyst

- [x] 5.1 Add a short route in `skill/SKILL.md` and an on-demand reference for the [investigation workflow](specs/audio-investigation-skill/spec.md). Walk through a direct count and a causal question. Verify only the latter needs competing predictions, contrary evidence, achieved depth and any useful next check.
- [x] 5.2 Cover sighted reuse, missing originals, matched listening judgments and concealment in the reference. Check a concealed handoff excludes the record, prior diagnostic exposure precludes a blind claim and unavailable presentation leaves independent measurements usable.
- [x] 5.3 Update `docs/architecture.md` and `docs/listening-evaluation.md` with record ownership and the [48 kHz control](design.md#6-check-one-investigation-across-interfaces). Confirm the instructions specify independent positions, a changed reference, an ambiguous case and the expected evidence limits without requiring a stimulus generator.

## 6. Check integration

- [x] 6.1 Run the installed Python-to-CLI-to-Python workflow outside the checkout. Confirm the marker stays at 72000 for the mute and advances to 71520 for deletion, with both explanations retained when timing is uncertain. Check revisions, contrary evidence, unchanged originals, prior export and listening state. Record versions and any unresolved limitations.
- [x] 6.2 Run `python -m unittest discover -s toolkit/tests`, the [offline caller checks](../../../docs/listening-evaluation.md#check-the-caller-offline), `openspec validate --specs --strict` and `openspec validate add-scientific-investigation --strict`. Resolve failures and identify any outstanding integration gaps.
