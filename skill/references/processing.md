# Offline DSP

Use supplied files only. Check [coverage](projects.md) before relying
on a partial source and [acoustic support](acoustics.md) before making
acoustic claims. Keep the unchanged baseline and all contrary evidence.
The DSP extra reads YAML. Example commands for an existing graph and
a separately emitted set with a supplied equipment profile follow.

```bash
tool=~/.venvs/audio-investigation/bin/audio-investigation
"$tool" dsp inspect current.yml --hz 80 100 120
"$tool" dsp diff current.yml proposed.yml
"$tool" dsp verify emitted --rates 48000 96000
"$tool" dsp decide emitted optimization --profile limits.json --rates 48000 96000
```

## Trace the actual path

- Use `import` for a new design file. Bind each external kernel explicitly
  by name, rate in Hz and file. Inspect stage order, mixing, polarity,
  gain, delay units and dependencies. Unsupported stages limit the
  affected claims. Use `emit` for separate variants and `inspect --rate`
  on a multi-rate set. Reopen files before relying on them.
- Use `verify` for numerical probes and `render` for a saved recording.
  Report initial conditions, unshifted error, latency and tail coverage.
  Only `engine` with an explicitly chosen, verified CamillaDSP executable
  and file endpoints supplies engine evidence. Never substitute a
  device endpoint. A missed check stays outstanding. A measured failure
  remains a failure. Neither result establishes applied behavior.
- Use `budget` for simultaneous peaks at every sum, sourced limits,
  noise, precision and protection. Recheck a proposed `rebalance`.
  Preserve protective stages. A quiet example cannot certify headroom.
  Use `options` and `decide` for current constraints and exact bindings.
  An ineligible baseline is evidence only. Say when nothing qualifies.
  Even an eligible optimization, playback or apply decision is advisory.
  It grants no authority and performs no action.

## Compare proposals

For `design`, compare permitted IIR, FIR, hybrid and unchanged options at
the same physical frequencies and delays. Check protection, resources
and latency at every rate. Avoid chasing a null that moves with position.
For `targets`, separate neutral, baseline, confirmed context-specific
curves, level and environment. Count compensation once. Never infer
preferences or absolute SPL from a relative setting.

Use `crossover-emit` and `crossover` with supplied settings and positions.
For inspection without ranking use `"mode": "conventional"` in a separate
request. Require comparable fixed phase, timing, level and overlap for
coherent sums. Show actual level, signed loss relative to in-phase
addition and worst dip for each position, side and affected group.
Distinguish cancellation, silence and insufficient support.

Use `prediction-reserve` before fitting, then `prediction-freeze` before
independent verification. Count each processing stage once. Rebind
sources with `prediction-verify` and `prediction-review`. Record an
explicit control withdrawal with `prediction-withdraw`. Keep whole
held-out positions independent. Report signed, absolute and RMS error,
missing support and control outcomes. Prediction agreement alone cannot
establish benefit, preference or subjective imaging.
