# Saved acoustics

Use the supplied files only. For a partial recording, first check
[recording coverage](projects.md). Preserve original channel, frames,
rate, reference, processing history and uncertainty. Use the installed
command and choose just the relevant operation. These examples assume
a response table and a synchronous two-channel recording.

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
"$tool" acoustics exchange response left.txt
"$tool" acoustics level take.wav --channel 0 --weighting Z --band-hz 40 400
"$tool" acoustics estimate take.wav --channel 0 --reference-channel 1
```

## Check support first

- Use `exchange` with the actual kind and units. For headerless tables
  supply known columns such as `--columns hz,magnitude_db,phase_deg`.
  Check the phase origin, alignment, previous smoothing and calibration.
  An all-zero phase column may be a placeholder. Peak-centered exports
  cannot establish relative delay or coherent summation.
- Use `calibrate` for saved checks. Match current chain, microphone,
  orientation, gain, level range and pre/post evidence. Use `correct` for
  a bound profile once, with its sign and supported range. State A, C
  or Z weighting, band and uncertainty. Preserve relative dBFS when SPL
  is unsupported. Label estimates and reported levels explicitly.
- Use `generate` to check a recipe and write a signal only on request.
  Never start playback or recording. For `estimate` check matching frame
  support including tails, excitation and the actual reference. Add
  `--time-reference NAME` only with verified synchronization. A channel
  number alone cannot establish timing. Use `--independent` only for
  independent observations and supply matching repeat conditions for
  scatter. Withhold single-window coherence and unexcited bins.
- Use `products` for controlled tones, bursts or level steps. Keep clean
  controls, folds, floors and compression distinct. Use `moving` for
  magnitude trends only.

## Interpret by purpose

Use `clock` for marker drift, `timing` for first, strongest and competing
correlation arrivals and `reflections` for alternative gates and decay.
Check polarity, clock jumps, repetition, overlap and usable resolution.
Withhold ambiguous alignment. A later, louder echo need not be direct.

Use `quality` by band and purpose. Compare the proposed change against
unchanged repeats. With `layout`, record only confirmed locations,
orientation and precision. Separate same-point repeats from moves,
check a return to center and reserve independent positions before fitting.
For [DSP](processing.md), keep each position visible. Name the next
useful check and leave unsupported physical or listening claims open.
