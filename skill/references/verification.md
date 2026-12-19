# Check a prediction

Use this route for sighted verification. Keep a file fact, simple
measurement or listening request on its existing route. For a substantial
question, identify the decision, alternatives, assumptions and requested
[depth](investigation.md). Pursue a distinguishing check when practical,
warranted and authorized. Use existing evidence first.

## Bind the check

- With a supplied plan, use its original limits, ordered roles, conditions
  and complete controls. Check the exact linked prediction revision before
  combining later history. Otherwise use the recorded prediction directly.
  Keep the original text. Attribute any separate numerical interpretation
  and disclose what was already known when choosing the method and limits.
- Use completed measurements or recorded observations. Match the actual
  inputs, raw clocks, channels, bounds, settings, view and usable support.
  Select both event identities for a match. An unsupported one-sided
  association is a displacement gap. A preview omission needs more detail
  or an explicit gap. A recipe describes intended changes only.
- For [paired bins](comparison.md#do-the-channels-stay-in-phase) repeat
  `bin`, `rate_hz` and `fft_frames` in check settings. Use `unitless`
  coherence limits in [0, 1]. For phase in `degrees` compare the entire
  arc to a target with `absolute_tolerance` from 0 to 180. For physical
  phase set `physical_timing` true. Include justified `timing_seconds`
  across the passage in trial uncertainty, separate from `minus` and
  `plus` in degrees and the `reason`. Unknown required timing leaves the
  check open. Report local departures even if the average passes.
- Run the installed `audio-investigation verify check REQUEST.json` with
  `--plan PLAN.json`, `--record RECORD.json` or both. Repeat `--source ID PATH`,
  `--result NAME JSON`, `--raw ID RATE CHANNELS FORMAT LAYOUT` and
  `--manifest NAME FILE` as applicable. Include the actual preparation
  control, variant and any original parent, even for indirect controls.
  Use `--full` for selections, maps, values, controls and reasons. Export
  only on request to a fresh `--output` path. `verify show REPORT.json`
  inspects history alone.
- For a [record update](investigation.md#keep-a-local-account), cite a full
  report by name, fingerprint and row ID. Bind every observation for the
  same trial and target, including competing predictions and prerequisite
  controls. Preserve the lead across larger previews and retain contrary
  rows even when assessing only one. Supply the same manifest and files
  again on dependent conclusions.

## Review the result

Read each prediction against its own controls. An invalid or unresolved
trial cannot support either direction. A +2-frame lead where zero was
required invalidates the dependent −480-frame displacement even though
the marker was measured. Preserve independent counts on other channels.
Seek an unaffected simultaneous timing reference.

For valid checks, distinguish a limit met, a contradiction and an interval
that straddles the limit. State units, uncertainty and evidence quality.
Preserve conflicting trials. Explain why a result favors an alternative or
fits several. At 48 kHz a 17 kHz line fits both an in-band tone and the
fold of 31 kHz. A simultaneous upstream observation at a rate above
62 kHz with usable bandwidth could distinguish them. The line alone
locates the component in the file and leaves its origin open.

If results conflict, revisit coverage, timing reference, filtering,
normalization, processing, control integrity and prior exposure. Retain
both readings. Explain the changed method or threshold and fix it before
examining reserved material. Pass the earlier report via `--previous`
with check correspondence and the reason for revision. A renamed file,
recrop, shared programme or larger preview gives reanalysis. Disclose
uncertain ancestry. Report a valid fresh contradiction even if the
development case agreed. A trial used to adjust the method belongs to
development for the next check.

## Answer and stop

State requested and achieved depth. Distinguish localization, mechanism
identification, causal verification under stated conditions and unresolved
work. For a causal claim require direct evidence or a controlled change on
the claimed target that tests a distinguishing prediction and rules out
relevant alternatives. Deleting 480 frames alone on a verified pair can
explain that pair's marker advance. A similar advance elsewhere leaves
the original cause open. Explain confidence using actual controls,
limitations and contrary evidence. Leave judgments to the analyst.

Report symptom suppression, programme cost, mechanism and hearing
separately. If a longer mute removes 192 additional nonzero programme
frames at 48 kHz, report 4 ms lost. Without [presentation](presentation.md)
leave audibility unresolved. Preserve existing receipts, recovery,
concealment and accounting boundaries.

Stop when the decision is supported or further permitted work is unlikely
to change it. Name the most useful missing observation. If only a
simultaneous capture before and after a suspected stage can localize a
fault, say so and stop that branch without operating equipment.
