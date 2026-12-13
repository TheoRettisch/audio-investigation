# Acoustic measurement and DSP design

**Proposed for [later releases](roadmap.md#later-milestones).** This design
builds on the [tuning decisions](decisions.md#dsp-design-and-tuning). For
0.4, work offline with saved evidence. Reserve acquisition, live changes
and live verification for later authorized [hardware sessions](architecture.md#hardware-sessions).

Consider a dip where the subwoofer meets the front speakers. Does it repeat
at the same point? Does it move as the listener moves? Is it present in a
single driver or only when both paths play together? The answers determine
whether to investigate the measurement, change alignment, try EQ or leave
the system alone.

## Establish what the measurement supports

Keep the original capture or export. Link each response to its source
channels and frames where available, stimulus, driver and route, processing
and capture rates, active filters, gains, position, orientation, repeat,
[calibration](architecture.md#microphone-and-calibration) and
[timing reference](architecture.md#timing-and-reference-choices). Preserve
time shifts, windowing and smoothing. Relative delay needs a shared time
base. If an export centers each driver on its own peak and loses
the offsets, retain usable magnitudes but withhold alignment and phase-based
summation.

For repeated sweeps at one fixed position with a clean reference and
uncorrelated output noise, evaluate the [H1 estimator](https://www.mathworks.com/help/signal/ref/tfestimate.html).
Average cross and reference power spectra before division. Record usable
frequencies, excitation, noise, repeat scatter and reasons for exclusions.
Use [coherence](https://www.mathworks.com/help/signal/ref/mscohere.html)
only with sufficient independent averages. A single spectral estimate can
give unity even for an unreliable measurement.

| View | Question and limits |
| --- | --- |
| Direct arrival | When did the first credible wavefront arrive? Inspect the impulse response for reflections and filter pre-ringing. Leave the arrival unresolved where these overlap. |
| Gated response | How do the paths combine over a selected interval? Report the anchor, window shape, duration or cycle count and usable resolution. Early reflections may remain. A short gate can exclude the bass range of interest. |
| Steady-state response | What tonal balance and interference occur in the cabin? Include enough of the decay and disclose truncation. Keep individual positions available. |

Preserve the common time origin across drivers in every view. Apply the
candidate processing before [windowing the impulse response](https://www.roomeqwizard.com/help/help_en-GB/html/primer.html)
so the gate treats filter ringing as it would in a new measurement. When
checking a predicted sum against a recorded pair, use the same window on
the same timeline for both.

**Protection stays active.** With a reference upstream of a protective
filter, the measured transfer includes that filter. Keep it when predicting
the unchanged path. With a reference downstream, the filter is common to
both signals and cancels in the ratio. To study a path with a known filter
factored out, divide by its complex response only if present and only in a
separate offline view. Limit inverse gain and exclude poorly excited or
noise-dominated bands. Never turn this inverse into playback EQ or infer
that the driver can operate outside its protected band.

## Evaluate a crossover

Use fixed measurements from the same position with a common input, timing
and level reference. Form each complex contribution from its measured path
and the proposed routing, gain, polarity, delay and filters, counting each
stage once. For two coherent contributions $H_1$ and $H_2$ at frequency
$f$, report the signed summation loss relative to perfect in-phase addition.

$$
L_{\mathrm{sum}}(f) = 20\log_{10}
\frac{|H_1(f)+H_2(f)|}{|H_1(f)|+|H_2(f)|}\;\mathrm{dB}
$$

Equal amplitudes give 0 dB in phase and −3.01 dB at 90°. Distinguish exact
cancellation (zero amplitude, −∞ dB) from two silent inputs (undefined)
and a sum below the measurement floor. Require usable overlap from both
paths. Muting one also gives 0 dB and provides no alignment evidence.
Show the actual summed level, loss and worst dip over the same declared
band for each candidate. Flag lost coverage.

For the subwoofer example, suppose both paths have equal level at the
crossover but differ in phase by 120°. The pair measures at the same
level as either path alone, 6.02 dB below the in-phase sum. Check delay
and polarity across the overlap before considering a bass boost.

This follows [Resonalyze's magnitude reference](https://github.com/DIMOSUS/Resonalyze/blob/v0.8.8/dsp/VirtualCrossoverAnalysis.cs#L2355-L2369).
[Autosound's verification](https://github.com/ayukhno/autosound-tuning-skill/blob/v3.3.4/skills/autosound-tuning/rew_tool/verify_prediction.py#L430-L469)
uses the power sum of the solos as its reference. Equal in-phase signals
are **+3.01 dB** above that reference. Use the same definition on both sides
of a prediction check.

### Driver alignment and end-to-end latency

**Estimate arrival and propose a correction separately.** Compare
band-limited arrivals with correlation estimates such as GCC-PHAT.
Check both polarities, fractional delay, plausible reflections and competing
offsets a cycle away. Include crossover group delay. At processing rate
$f_s$, a symmetric $N$-tap FIR has a [group delay](https://www.mathworks.com/help/comm/ug/group-delay.html)
of $(N-1)/2$ samples or $(N-1)/(2 f_s)$ seconds. For 481 taps this is
240 samples, or 5 ms at 48 kHz and 2.5 ms at 96 kHz.

Report which path would be delayed and by how much relative to the other.
Base confidence on signal quality, spread across repeats and separation
from the next plausible delay or polarity. If alternatives remain
indistinguishable, withhold automatic alignment and say what could resolve
them. For Carmilla, check each side's midwoofer and tweeter, then the
subwoofer against the front sum for the specified stimulus and routing.
Recheck earlier crossovers and left/right balance after a change.

A common delay cancels in relative alignment but counts toward end-to-end
latency when it lies between the chosen endpoints. Name those endpoints.
Account for filter group delay, explicit delays, any extra latency from
the convolution implementation, buffering, scheduling, interface or
converter delay and acoustic travel as applicable. Keep FIR delay in the
simulation and count delays already in a measured response only once.
Identify unknown contributions and label partial estimates.

## Compare candidates across positions

Repeat the center measurement without moving the microphone, then return
to the center between nearby positions. This helps distinguish measurement
noise, repositioning error and variation across the head region. Track
peak and dip frequency, width and depth at each point, as in
[Autosound's spatial analysis](https://github.com/ayukhno/autosound-tuning-skill/blob/v3.3.4/skills/autosound-tuning/rew_tool/ellipsoid.py).
Drifting center measurements call for a setup check. A narrow null that
moves argues against boosting it. Limit correction strength and bandwidth
to what persists above measurement uncertainty. Use moving-microphone
averages for tonal trends only. Evaluate complex sums at each fixed point
before summarizing across positions.

Enforce [graph constraints](architecture.md#dsp-capabilities-and-applied-state)
before ranking candidates. Compare feasible alternatives with the unchanged
baseline over the same bands and positions. Show trade-offs among target
error, left/right balance, crossover loss, ripple, spatial variation,
headroom, latency and complexity. Show each seat alongside any weighted
result. State which improvements are too small to resolve. Keeping the
baseline is a valid choice.

## Check predictions against fresh evidence

**Calculated** digital behavior and headroom apply to the declared graph
and input conditions. **Simulated** acoustic responses combine that
behavior with a model or saved measurements. For each prediction, state
the valid frequency range, position, level, timing reference and graph
assumptions as applicable.

**Measured** results describe the recorded setup. Assess compression and
nonlinear distortion using measurements at multiple drive levels. Rattles
need physical confirmation. Fatigue and preference require **human
listening**. Leave unsupported conclusions unresolved.

1. **Before fitting**, reserve whole positions for any claim about a
   listening region. Use unchanged repeats to estimate uncertainty by band.
   Define meaningful errors, required coverage and acceptance limits before
   seeing verification results. If repeatability cannot resolve a difference
   that matters, report the limitation.
2. **Freeze the prediction** for the exact graph and measurement conditions.
   Compare processed solos, an independently recorded pair at each crossover
   and the complete system with their respective predictions. Match the
   stimulus, point, reference, window and level. Retain absolute discrepancies
   alongside any level-matched view. Report signed bias and RMS error by
   sub-band so opposite errors cannot hide a mismatch. Missing coverage remains
   unverified.
3. **Investigate disagreement** before further optimization. Check the
   applied state and timing. Where synchronized feeds exist, compare the
   predicted and recorded digital outputs. A mismatch there directs attention
   to routing or processing. Agreement there leaves the downstream path and
   measurement setup to investigate. Neither observation alone proves a cause.
4. **Verify the benefit** against the baseline at the reserved positions
   and with [fresh listening comparisons](vision.md#choose-a-human-listening-method)
   for preference claims. A prediction can be accurate and the result
   disliked. If verification results guide another adjustment, reserve fresh
   evidence for the next check.

## Independent checks

Use small analytical cases for the numerical work. A delayed, inverted
path with a louder echo can expose alignment to the wrong arrival. A noisy
or periodic case should allow abstention. A known high-pass measured from
either side tests double compensation and rejection of the stopband.
A symmetric FIR with a known delay tests timing across processing rates.
An unchanged graph should reproduce the baseline within measurement
uncertainty. A moving null alongside a persistent peak tests whether the
method can distinguish the two.

Use versioned external implementations for comparison. Autosound
[documents shared algorithms and a pinned Resonalyze fork](https://github.com/ayukhno/autosound-tuning-skill/blob/v3.3.4/LICENSES/NOTICE.md#L31-L62).
Agreement on those paths can reproduce a shared error. Derive expected
results independently and verify physical claims on the actual system
under the owner's protocol.
