---
name: audio-investigation
description: >-
  Listen to supplied recordings, measure levels and loudness, investigate
  artifacts or spectra, compare takes, plot a passage or save a transformed
  copy. Review supplied records or plans, check predictions directly and
  investigate causes offline. Plan a test or generate a stimulus even without
  a recording. Check incomplete recordings, saved acoustic measurements and
  proposed DSP changes offline. Also use for concealed listening and continuation
  of listening runs. Exclude software development, hardware setup and log review.
---

# Audio investigation

## Check for a handoff first

For concealment or a run handle, establish the role before opening source
files or diagnostic examples. Clarify an unknown role without requesting
a key.

- For concealed clips or pairs, start with [concealed listening](references/pairs.md).
  Keep investigation records, plans, intervention keys and diagnostic history
  outside the pass.
  Only the coordinator opens the trial preparation and review guide. A listener
  uses the neutral prompt and opaque references, even after a failure.
- For any continuation, interruption or budget hold, follow
  [recovery](references/recovery.md) before further preparation or calls.
  Never replay answered items. Keep earlier answers out of handoffs.
- On `audio_too_large`, [stop listening in this conversation](references/recovery.md#audio-size-failure).
  For a new question about sound after compaction, [check the relevant
  audio](references/recovery.md#follow-ups-after-compaction).

## Choose the next action

For ordinary file work, resolve attachments to readable local files. Preserve
originals. Ask for inaccessible bytes or missing facts that change the
result, such as raw layout, channel numbering, time origin or correspondence.
Continue independent requests. Do not run project code, start services,
probe devices, delegate or create chats.

Respect the requested order. Load only the guidance needed now. If the
user wants both an impression and analysis, save the impression before
opening predictions, intervention keys, examples or measurement results where
feasible. Disclose prior clues and label prompted passes.

- For a partial source or coverage descriptor, check [recording
  coverage](references/projects.md) **before** any whole-file route.
  Keep missing intervals separate from recorded silence. Never send
  the descriptor or a packed payload to the ordinary listener.
- For saved responses, calibration, excitation, arrival times, reflections
  or a microphone layout, use [acoustics](references/acoustics.md).
- For a proposed filter, crossover, target, CamillaDSP graph or a check
  against saved measurements, use [offline DSP](references/processing.md).
  Eligibility is advisory. Never play, apply or deploy a proposal.
- For “What do you hear?”, follow [presentation](references/presentation.md)
  alone, including for a specified passage or solo. Use normal speed and
  the whole source unless limited. Answer briefly, disclose any mix or
  conversion and skip unrelated scans, plots and reports.
- For a transformed pass or diagnostic follow-up by ear, use
  [diagnostics](references/diagnostics.md) with presentation. Go directly
  to the requested condition if that is all the user wants.
- For a saved copy of one recording, use offline
  [render](references/diagnostics.md#save-a-copy).
- For a waveform or spectrogram of one recording, go straight to
  [plot](references/spectra.md#choose-a-view).
- For metadata alone, run
  `~/.venvs/audio-investigation/bin/audio-investigation inspect PATH`.
  See [signal analysis](references/signal-analysis.md) for raw options,
  levels, silence counts, channel statistics or loudness.
- For an explicit sighted review open only the supplied [record](references/investigation.md#keep-review-sighted),
  [plan](references/experiments.md) or [report](references/verification.md).
  Inspection needs no recording. Never retrieve earlier sessions.
- For a cause, [record alternatives](references/investigation.md) and
  aim to identify the mechanism. Start with supplied evidence. When useful,
  test the method on temporary controls before applying it to the target.
- For an offline test plan, stimulus or controlled variant, use
  [experiments](references/experiments.md). Planning alone stops before
  generation or testing. A plan or synthetic signal needs no attachment.
- To check a prediction, revisit contrary evidence or assess a proposed
  fix, use [verification](references/verification.md) directly or with a
  supplied plan. Keep the original conditions, validity controls and
  cost of the intervention visible.
- For clicks, gaps, ringing or possible repeats, use
  [event candidates](references/artifacts.md). Check the original samples.
- For a whine, harmonics, background density or possible aliasing, use
  [spectra](references/spectra.md).
- For differences between recordings, timing drift, alignment, phase or
  coherence between channels, mapped views or matched copies, use
  [sighted comparison](references/comparison.md). Preserve the original
  comparison. Estimate first and correct only on request.

## Stop and report

Keep [working files private](references/investigation.md#keep-working-files-separate).
Export only requested outputs at fresh paths. For file work alone skip
listening, listening copies, ledgers and checkpoints.
Only claim listening after an identifiable complete audio result and saved
matching answer. Share one private conversation ledger across runs and
compaction. Include user audio and other tools' audio in context.
Stop presentation on unknown usage, failed persistence or an
unavailable path. Say which views and intervals remain unheard or unanswered.
Continue independent file work outside concealed listening. Missing
delivery says nothing about silence or defects.

For a conflict or precision request, choose the smallest check that could
resolve it. Stop when answered or further work cannot change the conclusion.
Lead with the answer. Distinguish what you heard, measured on the original,
inferred or left open. Identify cues heard only after processing. Perceived
times are rough. Model listening alone cannot establish cause, human
audibility or preference. Keep payloads, arrays, logs and private evidence local.
