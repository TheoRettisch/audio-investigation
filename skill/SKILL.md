---
name: audio-investigation
description: >-
  Inspect supplied audio files, measure peak, RMS, DC, clipping indicators,
  silence, dynamics, channel correlation or integrated loudness (LUFS),
  locate clicks, dropouts or repeats, investigate spectra and interference,
  compare recordings and check alignment, plot waveforms or spectrograms,
  listen to a passage, judge concealed clips and pairs, or resume a run.
  Use only for questions about recording
  content. Exclude audio software development, ALSA setup, hardware
  qualification, and review of system timing or logs.
---

# Audio investigation

Resolve attachments to readable local files. Ask for inaccessible bytes or
missing raw PCM details (rate, channel count, signed or float sample format
including width and byte order, interleaving and order). Preserve originals.
No device access, services, delegation or new chats are needed for file work.

- For concealed single clips or pairs, read
  [concealed listening](references/pairs.md) first. Keep measurements,
  plots, candidate locations and all other clues outside the listener's context.
- For “What do you hear?”, follow [presentation](references/presentation.md)
  alone. Start with the full recording at normal speed unless the user
  limited the request. Give a brief impression. Disclose a mix or conversion.
  Skip measurements and reports for a simple impression.
- For metadata alone, run
  `~/.venvs/audio-investigation/bin/audio-investigation inspect PATH`.
  See [signal analysis](references/signal-analysis.md) for raw options,
  levels, silence counts, channel statistics or loudness.
- To compare two recordings or cuts, check a delay or trace a difference,
  use [recording comparison](references/comparison.md). For combined work
  save first impressions before inspecting comparison clues where feasible.
- To locate clicks, gaps, level drops, steps, bursts, ringing or repeated
  or missing samples, use [event candidates](references/artifacts.md).
- For a whine, harmonics, background density or possible aliasing, use
  [spectra](references/spectra.md). For a waveform or spectrogram alone
  go straight to [views](references/spectra.md#choose-a-view).
- For targeted listening, transforms or diagnosis by ear, also use
  [diagnostics](references/diagnostics.md). When both listening and measurement
  are requested, save an initial impression before opening diagnostic
  guidance, results or plots where feasible. Label prior clues and
  prompted passes.
- For a listening handoff, failure, interruption or budget hold, use
  [recovery](references/recovery.md). Never replay answered items.

For file work alone skip listening preparation, ledgers and checkpoints.
Clarify ambiguous channels and time origins. Use the original recording.
Only claim listening after an identifiable complete audio result and saved
matching answer. Share one private conversation ledger across runs and
compaction. Stop presentation on unknown usage, failed persistence or an
unavailable path. Say which views and intervals remain unheard or unanswered.
Continue requested measurements separately. Missing delivery says nothing
about silence or defects.

Separate direct impressions, measurements on originals, inference and open
questions. Mark cues heard only after processing. Perceived timing is rough.
Avoid conclusions about cause, human audibility or preference from model
listening alone. Keep payloads, arrays, logs and private evidence out of answers.
