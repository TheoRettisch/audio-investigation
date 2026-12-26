# Proposal

## Why

A saved response can establish a level difference even when calibration,
phase or the common timing reference is missing. Users need to know
which of their questions the available measurements can answer.

## What Changes

- Exchange tables and WAVs, check calibration, prepare excitation files
  and analyze saved trials (A01–A03).
- Compare clock and arrival estimates, analyze reflections, report
  quality by use and plan the next microphone position (A04–A07).

## Capabilities

### New Capabilities

- `saved-acoustics` — Interpret and qualify acoustic measurements from files.

### Modified Capabilities

None.

## Impact

Add `audio_investigation.acoustics` and the `acoustics` commands on the
existing scientific dependencies. Use verified contiguous inputs for
partial sources. Acquisition and stimulus playback stay outside this work.
