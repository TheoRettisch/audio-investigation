# Vision

A listener can bring a new recording and ask, “What do you hear?” They can
also ask where a dropout started, why it happened, or whether a correction
made the system sound better. Combine the model's direct impressions with
repeatable local measurements. Support fault investigation and sound quality
engineering, including acoustics and digital signal processing (DSP), in
Carmilla and in general audio work.

[Release 0.1](roadmap.md#release-01--complete-offline-analyst) delivers the
complete offline analyst. This vision spans the first release and longer-term
capabilities. The [decision record](decisions.md) identifies settled choices.

## Start with the question

| Capability | What the user can ask for |
| --- | --- |
| A · Analyst | Listen to, measure, visualize or describe supplied recordings. |
| B · Investigator | Compare saved evidence, develop explanations and recommend discriminating experiments. |
| C · Engineer | Design experiments, prepare stimuli, operate authorized equipment, acquire recordings and adapt to the results. |

Both analyst and investigator work with saved files alone. A request can
start and finish in any appropriate mode. The user's objective determines how
far to take a correction.

1. Diagnose the problem and show the supporting evidence.
2. Develop possible solutions and compare trade-offs.
3. Test experimental corrections within the authorized scope.
4. Collaborate on a production correction and verify it through the owning
   project's development and qualification process.

Check the original symptom and consequential regressions. Extending a mute
might suppress a tick while cutting off more of the music.

## Give the smallest sufficient answer

For an impression, [present the audio](research/native-listening.md) and
answer directly. A short question can end with a short answer. A plot, report
or equipment session should serve a specific need. Keep the original question
in view and separate incidental findings.

Distinguish **heard** (by whom, under what presentation), **measured** (on
which signal, with what reference), **inferred** (the interpretation) and
**unresolved** (what the evidence cannot establish). Use these distinctions
even when a formal report would be excessive. A failed presentation leaves the
listening question unanswered. Report available numerical findings separately.
Keep exploratory findings separate from the project owner's listening
responses and formal qualification. A model impression cannot establish
human audibility or personal preference.

For example, “I hear a click near the start” can guide a search. A precise
location needs the original samples. Finding it on both recordings raises a
question about the common path. Establishing a cause requires further evidence.

## Investigate a cause

For substantial work, state the question and what finding would change the
decision. Start with existing evidence. Develop competing explanations,
including a measurement or playback artifact. Write down what each predicts.
Prefer a low-risk experiment that separates several explanations at once.
Consider information value, discrimination, cost, risk and reproducibility
without requiring a score.

| Depth | Evidence needed |
| --- | --- |
| A · Localization | Identify where the effect first appears along the observed signal path. |
| B · Mechanism identification | Explain how it arises. **This is the normal root-cause objective.** |
| C · Causal verification | Use direct evidence or a controlled intervention to test a distinguishing prediction within the stated conditions. |

Pursue verification automatically when practical, authorized and justified by
the consequences, especially for driver protection, costly hardware changes or
production corrections. State the depth actually achieved separately from the
requested depth. A mitigation can work while the mechanism remains unresolved.
Similar symptoms can have different causes.

After each experiment, compare observations with predictions. Keep contrary
evidence. Revisit coverage, controls, timing, filtering, normalization,
equipment state and the observer's effect when results conflict. Preserve the
original analysis when revising a method. Seek independent confirmation on
fresh material.

**Method observation.** In a historical 48 kHz hard-cut comparison on the left
channel, using local timing from an independent lead-in changed the
event-to-baseline ratio from 0.82 to 106.4. Fresh controls tested the revised method.
This illustrates why the choice of timing reference deserves scrutiny. The
underlying reviews remain in audioGuard under `docs/reviews/` in
`mvp-physical-method-followup-20261118.md` and
`mvp-method-confirmation-20261118.md`.

**Proposed vocabulary.** Where useful, mark a hypothesis as proposed,
supported, strongly supported, confirmed, contradicted or unresolved. Revise
the assessment as evidence changes.

Stop when the objective is met or further work is unlikely to change the
decision. Identify residual uncertainty and what could resolve it. Surface
disproportionate cost, exhausted budgets, missing evidence or a required
physical intervention. Continue independent work where possible.

## Understand a listener's report

Keep the listener's own words separate from possible causes. “Slow bass” could
motivate checks of decay, resonances, relative delay or crossover integration.
Load the relevant concepts only when they help distinguish explanations.

| Listener's question | What to consider |
| --- | --- |
| Why does a click disappear under music? | Spectral and temporal masking, auditory filters, event duration, playback level and background noise. |
| Why does the tuning change with volume or road noise? | Equal-loudness contours, specific loudness, masking and the measured listening environment. |
| Why does the center image move or lose focus? | Binaural cues, arrival times, reflections and the precedence effect. Check in the actual seat. |
| What makes a sound harsh, buzzy or tiring? | Sharpness, roughness, tonality, adaptation and extended listening. |
| How small a change can I distinguish? | Just-noticeable differences and adaptive threshold estimates for this listener, material and setup. |

Document input calibration and assumptions for perceptual models. Separate
their predictions, physical measurements, model impressions and human
responses. When the listener hears an effect the analysis misses, revisit
coverage, uncontrolled variables and repeatability. When a measured change
goes unheard, report the tested conditions and consider whether more work
would affect the decision. Retain disagreement between sighted and blind
judgments. Within engineering constraints, the user decides personal preference.

For Carmilla, consider tonal balance, spatial presentation, dynamics, unwanted
artifacts and comfort and enjoyment over longer sessions. Account for seat,
volume, material, HVAC and road noise. **Run interactive trials while
stationary.** Keep those results distinct from observations during ordinary
driving.

## Choose a human listening method

| Objective | Appropriate method |
| --- | --- |
| Describe or explore an adjustment | Informal listening or sighted A/B. |
| Detect an event | Individual excerpts with matched controls. Record detection, uncertainty, rough location and character. |
| Distinguish versions | ABX or triangle tests. Separate forced choices from confidence and preference. |
| Choose a preferred version | Blind paired comparisons with a no-preference option. |
| Judge degradation against a reference | Hidden references for subtle changes, or MUSHRA-style evaluation for multiple candidates with suitable references and anchors. |
| Estimate a threshold | Adaptive trials. |
| Assess comfort or persistence of a preference | Extended listening. |

For example, if the bass sounds detached, record the listener's initial
description before showing a [crossover prediction](acoustics.md#evaluate-a-crossover).
Use a diagnostic pass to identify passages where the effect recurs.
For a preference decision, compare the baseline and a validated alternative
anonymously. Match levels in an unaffected band when the bass level itself
is under test. Check the choice on fresh material in the intended seat and
leave room for no preference. A headphone simulation can suggest what to
try in the car. Only the in-seat trial answers the question for that seat.

For controlled work, address appropriate level matching, familiarization,
order, concealment, positive and negative controls, fatigue, statistical
uncertainty and stopping criteria. Check for clues from playback gaps,
switches, clicks and displayed measurements. The planned [listening application](architecture.md#human-listening-application)
will support these protocols. Formal acceptance follows the owning project's
protocol, such as audioGuard's `docs/mvp-listening-protocol.md`. A simplified
personal experiment carries no claim of standards compliance.

Method references include [ITU-R BS.2399 on perceptual attributes](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BS.2399-2017-PDF-E.pdf),
[BS.1284 on subjective assessment](https://www.itu.int/rec/R-REC-BS.1284),
[BS.1116 on small impairments](https://www.itu.int/rec/R-REC-BS.1116-3-201502-I/en),
[BS.1534 on intermediate quality](https://www.itu.int/rec/R-REC-BS.1534)
and [ISO 532-1 on loudness](https://www.iso.org/standard/63077.html).
