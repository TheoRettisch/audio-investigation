# Spec Delta

## Purpose

Recover the original frame and channel coordinates of verified samples in
a partial recording and identify exactly where evidence is missing.

## ADDED Requirements

### Requirement: Partition the owner's native timeline

Each descriptor SHALL account for each channel throughout each clock
epoch in ordered, half-open native frames at its declared Hz. Bind
owner, capture, clock, revisions, file interpretation and equal-length
stored ranges. Require reasons for missing spans. Reject overlaps, implicit
gaps, reused samples, contradictory interpretations and out-of-range maps.

#### Scenario: An edit and a loss leave the same bytes

- **WHEN** an intentional deletion shortens the owner's timeline by 480 frames and a writer loss instead removes stored frames [480, 960) from one channel
- **THEN** the edit advances the following position by 480 and the loss preserves that position with a missing interval
- **AND** zeros recorded by the other channel remain measured samples

#### Scenario: A clock restarts at a different rate

- **WHEN** frame zero recurs at 44100 Hz after a 48000 Hz epoch
- **THEN** each result names its own epoch and rate and no continuous time or alignment is inferred across the reset

### Requirement: Recheck explicit payloads on use

An owner declaration alone SHALL supply no verified samples. Recheck
bound bytes, decoding, channel, rate, size, revision and extent. Report
unavailable dependencies while retaining independent supported runs.
Detect alias conflicts without exporting host file identities.

#### Scenario: Two filenames address the same storage

- **WHEN** two keys map the same stored channel frames twice or describe one raw file with conflicting clocks
- **THEN** the conflicting mapping is rejected even through a hard link

#### Scenario: A file disappears or changes in place

- **WHEN** a required file is omitted or replaced by different bytes of the same size
- **THEN** its intervals are unavailable on reopening and an independent file remains verifiable

### Requirement: Keep windows and exports within support

Analysis, detection, comparison and preparation SHALL split or withhold
runs lacking required channels, alignment references, gain support,
filter history, interpolation or tails. Preserve native and stored bounds,
exclusions and the descriptor binding. Never bridge boundaries or infer a
signal event from missing samples. Publish separate mapped copies only.

#### Scenario: Required context crosses a hole

- **WHEN** requested frames exist but the preceding filter context or a comparison pilot crosses the missing interval
- **THEN** the affected result is withheld even if the stored bytes are adjacent

#### Scenario: A solo includes two surviving runs

- **WHEN** the caller requests prepared copies of that channel
- **THEN** the copies reopen separately at the native rate with exact source maps, the loss stays excluded and no presentation credit is granted
