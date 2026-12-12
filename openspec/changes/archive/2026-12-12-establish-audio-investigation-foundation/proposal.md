# Proposal

## Why

Every release 0.1 tool needs to identify the same sample in the same recording.
A silent channel swap, rounded PCM word or ambiguous time origin would undermine
both a listening follow-up and a numerical finding.

## What Changes

- Package an offline Python toolkit and a thin `audio-investigation inspect`
  command for use from the existing WSL environment, including outside this
  checkout.
- Read local WAV, FLAC and explicitly described raw PCM, either directly or
  inside a single Zstandard wrapper. Accept standalone MP3 with a documented
  decoded timeline and limits on what can be recovered.
- Preserve the supplied bytes, channel order, rate and exact lossless sample
  values. Give callers a common numerical view with explicit units and a
  way to retrieve native PCM words.
- Select a frame interval and ordered channels. Return enough information to
  trace any selected sample to the supplied source. Expose that same metadata
  through the CLI without dumping audio arrays.
- Reject unsupported, incomplete or ambiguous input and invalid selections
  with actionable errors. Verify the contracts on small generated recordings.

## Capabilities

### New Capabilities

- `recording-input` — Identify, validate and decode supplied recordings while
  preserving their identity and distinguishing lossless data from MP3 output.
- `source-selection` — Represent samples and units, select frames and
  channels, and map results to the source timeline.
- `offline-recording-access` — Provide standalone Python access and a concise
  CLI with shared selection, provenance and failure behavior.

### Modified Capabilities

## Impact

This is [step 1 of the roadmap](../../../../docs/roadmap.md#recommended-openspec-sequence).
It introduces the first package, public API, command, usage guidance and
portable checks under `toolkit/`. The proposed runtime uses NumPy, SoundFile
with libsndfile, and Zstandard. Only MP3 requires host FFprobe and FFmpeg.
No existing API, spec or project adapter changes.

Later increments can use this source reference for listening copies, event
locations and comparisons. This change ends at reading and selection. It
adds no Codex skill, presentation, transforms, listening state, measurements,
plots, alignment, project discovery, hardware access, services or private
storage.
