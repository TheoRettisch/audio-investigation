# Incomplete recordings

Ask for the owner's coverage descriptor and the local files by payload
ID. A shorter file alone cannot distinguish an edit from lost frames.
Use the installed command with the actual IDs, epoch and zero-based
source channels. For example, for payload `left` and epoch `c1`

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
"$tool" coverage payload left.wav
"$tool" coverage verify coverage.json --file left left.wav
"$tool" coverage events coverage.json --file left left.wav --epoch c1 --channels 0
```

- Bind each available ID with its own `--file ID PATH`. Check capture,
  revision, decoding, channel, epoch, rate and half-open native bounds.
  Recheck on reuse. Report unavailable bindings and losses separately.
- Use `analyze` or `events` under `coverage` for independent runs. Use
  `coverage compare` for exactly two channels in order. Intersect the
  needed support, including timing references, interpolation, gain,
  filter history and tail. Declare extra frames with `--context BEFORE AFTER`.
  Use a fresh start only where justified. Otherwise withhold the result.
- Report source coordinates from the maps. A writer loss leaves time
  missing. An intentional edit changes the timeline. Only stored samples
  can establish silence or an event. Never pad a hole, stitch pieces
  or infer continuity across a clock reset.
- For requested exports, `coverage prepare` needs a fresh `--output`
  directory. Check each separate native-rate PCM16 solo against
  `coverage.json`. Keep source maps and withheld periods. These copies
  have zero listening credit. Do not start a run or infer a receipt.
  For downstream work require a verified continuous window and its full
  context. Decline any operation that cannot retain this mapping.
