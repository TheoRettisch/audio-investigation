---
name: audio-investigation
description: >-
  Inspect supplied audio files, measure peak, RMS, DC, clipping indicators,
  silence, dynamics, channel correlation or integrated loudness (LUFS), listen
  to a passage, judge concealed clips and pairs, or resume a run. Use only
  for questions about recording content. Exclude audio software development,
  ALSA setup, hardware qualification, and review of system timing or logs.
---

# Audio investigation

Resolve attachments to readable local files. Ask for inaccessible bytes or
missing raw PCM details (rate, channel count, signed or float sample format
including width and byte order, interleaving and order). Preserve originals.
No device access, services, delegation or new chats are needed for file work.

- For concealed single clips or pairs, read
  [concealed listening](references/pairs.md) first. Keep measurements
  and all other clues outside the listener's context.
- For metadata alone, run
  `~/.venvs/audio-investigation/bin/audio-investigation inspect PATH`.
  See [signal analysis](references/signal-analysis.md) for raw options or
  measurements on the original. Neither path requires listening preparation
  or a ledger.
- For “What do you hear?”, follow [presentation](references/presentation.md)
  alone. Start with the full recording at normal speed unless the user
  limited the request. Give a brief impression. Disclose a mix or conversion.
  Skip measurements and reports for a simple impression.
- For targeted listening, transforms or diagnosis by ear, also use
  [diagnostics](references/diagnostics.md). When both listening and measurement
  are requested, save an initial impression before inspecting clues where
  feasible. Label prior information and prompted passes.
- For a listening handoff, failure, interruption or budget hold, use
  [recovery](references/recovery.md). Never replay answered items.

Only claim listening after an identifiable complete audio result and saved
matching answer. Share one private conversation ledger across runs and
compaction. Stop presentation on unknown usage, failed persistence or an
unavailable path. Say which views and intervals remain unheard or unanswered.
Continue requested measurements separately. Missing delivery says nothing
about silence or defects.

Separate direct impressions, measurements on originals, inference and open
questions. Mark cues heard only after processing. Perceived timing is rough.
Avoid conclusions about cause, human audibility or preference from model
listening alone. Event detection, spectra, plots and automatic alignment
are pending. Keep payloads, arrays, logs and private evidence out of answers.
