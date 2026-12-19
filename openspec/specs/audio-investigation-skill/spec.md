# audio-investigation-skill Specification

## Purpose

Help a user investigate supplied recordings with one personal skill, choosing
the least work that answers the question and keeping each conclusion tied to
the evidence that supports it.

## Requirements

### Requirement: Use the installed skill across working directories

The personal skill SHALL support explicit invocation as `$audio-investigation`
in a new Codex session using the existing WSL Python environment. Its
guidance and tools SHALL work outside the checkout without a project,
device, adapter or running analysis service. The skill SHALL identify
missing prerequisites and limit the failure to affected work.

#### Scenario: An unrelated directory

- **WHEN** a user explicitly invokes the installed skill on a readable local file from an unrelated directory
- **THEN** the needed specialist guidance and installed operations are usable without reading project documentation, inspecting implementation code for instructions or changing import paths
- **AND** file analysis runs without starting project code or probing equipment

#### Scenario: A decoder is missing

- **WHEN** an MP3 cannot be opened because the required decoder is unavailable and the user also asked for levels on a readable WAV
- **THEN** the skill names the missing capability, withholds findings that depend on the MP3 and gives the independent WAV result

### Requirement: Route by objective and disclose guidance progressively

The skill SHALL distinguish a request for perception, a file fact, an
investigation, a view, a saved derivative and a continuation. Load only
the procedures needed at the current stage. Respect requested order and
scope, resolve material ambiguity before affected work and avoid unrelated
analysis, artifacts and listening state. Concealment and resume constraints
SHALL take precedence over ordinary diagnostic routing.

#### Scenario: A short unfamiliar file

- **WHEN** the user asks only “What do you hear?” about a supported file that fits and presentation is available
- **THEN** only common listening guidance is needed to present the whole file at normal speed and save the matched judgment
- **AND** the response gives the impression directly with relevant mix or conversion limits, without a diagnostic survey, plot, report or prescribed headings

#### Scenario: A plot is the answer

- **WHEN** the user asks only for a spectrogram of channel 1 in a passage
- **THEN** the skill returns the requested view with its actual scope and resolution or explains the unavailable support
- **AND** it requires no separate event search, listening, ledger or investigation checkpoint

#### Scenario: A copy is the answer

- **WHEN** a user requests only a saved slowed solo on a text-only interface
- **THEN** the skill can deliver the requested offline export at a fresh destination with the original scope and applied changes
- **AND** it starts no presentation or listening run and gives no impression

#### Scenario: Resume concealed pairs

- **WHEN** an opaque continuation asks for judgments of concealed pairs
- **THEN** the listener follows the protected continuation procedure without accessing file comparisons, mappings, earlier answers or review material
- **AND** a missing trial structure prompts clarification without opening the key

### Requirement: Carry the requested source through a change of method

When combining results the skill SHALL verify the actual returned source
identity and interpretation, absolute half-open bounds, ordered original
channels and contributions, time basis and relevant settings. Retain the
original and trace derived positions through each transformation. Keep
different views and supports distinct. A changed input or ambiguous
association SHALL stop the affected join without invalidating independent
observations.

#### Scenario: Measure one channel after hearing a mix

- **WHEN** the user requests a mix from 1.00001 to 1.59999 seconds at 48 kHz followed by the RMS of original zero-based channel 2 there
- **THEN** the skill preserves the first judgment before inspecting levels where feasible and binds both selections to [48000, 76800)
- **AND** it reports the source solo RMS with reference and units without crediting the mix with that measurement or the solo with the mix judgment

#### Scenario: A recording changes before a follow-up

- **WHEN** the same path now names different bytes or the same raw bytes are interpreted at another rate
- **THEN** the skill withholds the association to the previous result, identifies the conflict and preserves the earlier evidence
- **AND** it neither presents the replacement as the old target nor credits the old selection with a new measurement

#### Scenario: The requested roles are unclear

- **WHEN** a request identifies two tracks of a multichannel capture for individual levels but leaves programme membership and speaker assignments unknown
- **THEN** the skill reports the available levels for the named tracks and asks for the missing information needed for programme loudness without assigning roles from position

### Requirement: Deepen the investigation only for a reason

The skill SHALL select a further check when the requested precision,
a conflict, limited coverage or a plausible alternative warrants it.
Preserve contrary evidence, use appropriate independent controls when
available and disclose missing support. Stop when the objective is met
or further in-scope work is unlikely to resolve it. Identify a useful
next discriminator for a material open question.

#### Scenario: Locate a click absent from a short list

- **WHEN** the reported region has no visible hit because intentional gaps occupy the first ten places
- **THEN** the skill checks omissions, full evidence for the same scan and original samples on the relevant channel against available control material
- **AND** it distinguishes a detected but omitted impulse from an unsearched region or a miss, locating the excursion by source frame and time without assigning that precision to perception

#### Scenario: Investigate an apparent dropout

- **WHEN** a short interruption is suspected and a corresponding control passage is available
- **THEN** the skill checks the original interval, contiguous samples, both flanks where supported, relevant channels and the control
- **AND** it distinguishes recorded zeros, reduced level, limited coverage and possible intent from lost delivery, omitted frames and a playback fault

#### Scenario: Several attacks fit the description

- **WHEN** comparable attacks also occur in an unaffected passage and the evidence cannot identify which one prompted the report
- **THEN** the answer gives the supported candidate regions and competing explanation, leaves the perceived event and cause unresolved and identifies what narrower cue could distinguish them
- **AND** it stops without declaring a defect, a clean recording or a need for equipment access

### Requirement: Preserve the baseline across diagnostic transformations

The skill SHALL keep a first impression when feasible before diagnostic
clues, disclose prior clues and distinguish prompted and transformed
passes. Preserve unmodified measurements and comparison results alongside
requested adjustments. Check the support of a transformed view before
using it and withhold conclusions that require an unsupported mapping.

#### Scenario: Examine a high band by translation

- **WHEN** a user asks to investigate and hear a suspected 17 kHz component in a 48 kHz recording
- **THEN** the skill measures the source band and checks isolation, passband, images, time mapping and an available matched control before interpreting a translated solo
- **AND** it relates a −15 kHz shift at half speed to 1 kHz in the copy and attributes any new impression only to that delivered condition, leaving direct audibility open

#### Scenario: Timing is not identifiable

- **WHEN** two mapped passages have competing plausible delays and the user requests alignment and an aligned view
- **THEN** the skill reports useful original differences, both origins, timing ambiguity and the consequence for correspondence
- **AND** it withholds an automatic shift and the dependent view without silently substituting another basis or attributing a residual to a fault

#### Scenario: An independent reference is supplied later

- **WHEN** the user provides an unaffected lead-in and asks if an edit moved
- **THEN** the skill retains the original result, uses the reference for the requested fixed alignment and traces any remaining discrepancy to both target timelines
- **AND** it states the transfer assumption, paired support and unmatched regions without fitting away the change or claiming physical latency

### Requirement: Answer from attributable evidence when work is incomplete

The skill SHALL distinguish heard, measured, inferred and unresolved
findings in proportion to the question. Identify material limits by source,
channel view, condition and interval. Only matched saved responses support
listening claims. Continue independent requested file work where permitted.
A missing capability, scan, plot or prepared copy SHALL NOT supply a
judgment or establish that a defect is absent. Leave human audibility
and preference open without human evidence.

#### Scenario: Presentation is unavailable at the outset

- **WHEN** the user requests an impression and a measurement on an interface without identifiable model-facing audio
- **THEN** the skill identifies what could not be heard, leaves the impression open and gives any supported measurement separately
- **AND** it initiates no automatic preparation, run, reservation or call

#### Scenario: One member of a listening comparison is lost

- **WHEN** both passages were measured but only A has a matching receipt and answer after both were dispatched
- **THEN** the skill preserves A's judgment and both accounting obligations, identifies B's unanswered scope and leaves the listening comparison open
- **AND** only eligible outstanding work can be retried under the existing listening budget and recovery rules

### Requirement: Provide reproducible guidance for the installed workflows

Users SHALL have practical installation, verification and troubleshooting
instructions for the personal skill and independent Python and CLI use.
Examples SHALL identify required inputs, expected observable results,
limitations, output locations and how to continue interrupted work.
They SHALL work without access to project evidence or private memory.

#### Scenario: Check installation without an audio interface

- **WHEN** a user follows the documented examples on a new selection outside the checkout without Codex
- **THEN** the installed Python API and CLI independently produce consistent results for the same source, bounds, channels and units without presentation or listening state
- **AND** the guidance distinguishes that success from verification of native listening

#### Scenario: Choose what to retain

- **WHEN** a user follows a listening example that pauses after a partial result
- **THEN** the guidance explains the private temporary handle, what can disappear, what to keep for continuation and how to preserve originals, requested exports and accounting during cleanup

### Requirement: Frame a substantial causal investigation

For a substantial investigation the skill SHALL establish the question,
the decision a finding could change and the requested depth. Start with
available evidence, consider plausible alternatives including measurement
or playback artifacts and record distinguishing predictions and assumptions.
Aim for mechanism identification by default on root-cause requests.
Keep the record temporary unless the user requests an export.

#### Scenario: An interruption could have several causes

- **WHEN** a user asks why an interruption occurred and supplies an affected recording and a control
- **THEN** the skill considers competing explanations and records what would distinguish them before inspecting new decisive evidence where feasible
- **AND** it distinguishes the initial report from measured timing and identifies prior clues

#### Scenario: A measurement answers the question

- **WHEN** the user asks only how many frames in a selection are exactly zero
- **THEN** the skill returns the scoped count without requiring a hypothesis, investigation file or listening run

### Requirement: Explain an assessment and its limits

The skill SHALL distinguish heard, measured, inferred and unresolved
findings, including contrary evidence and changes in method. Identify the
depth reached and relevant conditions. Reserve causal verification for
direct evidence or a controlled intervention testing a distinguishing
prediction. Stop when the objective is met or further permitted work is
unlikely to change the decision. Identify the most useful missing check
when it matters.

#### Scenario: The apparent mechanism changes

- **WHEN** a different timing reference challenges the first account of a moved edit
- **THEN** the answer explains what changed, preserves the earlier result and its limitations and states which alternatives remain credible
- **AND** the analyst can trace each interpretation to its own evidence

#### Scenario: Mitigation with an unresolved cause

- **WHEN** a longer mute removes a measured transient and suppresses additional programme material
- **THEN** the answer gives both effects and leaves mechanism and audibility open without sufficient independent evidence
- **AND** a missing listening presentation does not prevent the numerical answer

### Requirement: Reuse saved history within its evidence boundaries

The skill SHALL open investigation history only for an explicit sighted
request. Distinguish reviewing an earlier account from using its findings
with new evidence. Check affected sources and disclose unverified links.
Keep model listening claims tied to matched saved judgments and their
actual presentation conditions. Keep records, hypotheses and prior
answers outside concealed passes and neutral continuation handoffs.

#### Scenario: A follow-up lacks one original

- **WHEN** a user supplies a saved comparison record and asks whether a new measurement changes its conclusion but one original is inaccessible
- **THEN** the skill attributes the earlier account to the record, identifies the blocked comparison and continues supported independent work
- **AND** it grants no new measurement or listening coverage from the saved account

#### Scenario: A blind pass follows a diagnosis

- **WHEN** a concealed listening request arrives with a saved investigation record
- **THEN** the listener follows the protected handoff without reading the record, revealing the predictions or importing earlier answers
- **AND** if the listener already knows the diagnostic history the skill discloses the exposure and withholds a blind claim

### Requirement: Choose an informative offline experiment

The skill SHALL start with the decision and existing evidence. Prefer
a low-risk check that separates plausible explanations. Explain the
choice in terms of expected discrimination, information, cost, risk and
repeatability as relevant. State the control, variables, method, expected
observations, invalid conditions and stopping point. Honor requests for
planning alone and identify any prerequisite beyond the offline scope.

#### Scenario: An independent reference is already available

- **WHEN** a user asks how to distinguish a mute from a deletion and has supplied a corresponding passage with a shared lead-in and later marker
- **THEN** the skill proposes checking marker displacement using the unaffected reference and explains what would invalidate that check
- **AND** a planning-only request generates no audio and performs no trial

#### Scenario: The decision requires a fresh capture

- **WHEN** testing the proposed device mechanism requires an input-side recording that is missing
- **THEN** the skill identifies what should be observed and what the available files can still establish
- **AND** it does not probe equipment, play a stimulus or start acquisition

### Requirement: Prepare only the requested material and explain its limits

The skill SHALL support direct offline stimulus requests and controlled
variants of synthetic signals or selected passages. Resolve material
ambiguities before generation. Report the control, actual changes,
coordinates and limitations proportionately. Keep plans and intervention
keys out of concealed listening. Preparation SHALL NOT grant listening
credit or verify the cause of an unrelated recording.

#### Scenario: A repeat could change the duration

- **WHEN** the user wants a copy with a repeated passage and the intended effect on subsequent timing is unclear
- **THEN** the skill distinguishes insertion from overwrite and resolves which is wanted before preparing that copy
- **AND** it preserves an independent control and identifies the timing effect of the chosen operation

#### Scenario: Only channel markers were requested

- **WHEN** a user requests a short offline WAV identifying three channels
- **THEN** the skill prepares the requested markers, gives the channel and frame key and identifies the new files
- **AND** it requires no causal investigation, listening attempt or persistent memory

#### Scenario: A synthetic click resembles the report

- **WHEN** an injected click produces a similar waveform to a reported event
- **THEN** the skill distinguishes the known injection from the observation on the supplied recording and states what evidence would discriminate causes there
- **AND** it leaves audibility open without a relevant listening judgment

### Requirement: Review the prediction in its original conditions

The skill SHALL compare each relevant observation with the recorded
prediction, assumptions, competing explanations and validity conditions.
Use a saved plan when supplied or check a prediction directly. Separate
numerical results from the analyst's assessment. Explain contrary evidence,
missing support and confidence in terms of actual evidence and limitations.
Preserve simple measurement and listening requests on their existing paths.

#### Scenario: An apparent contradiction depends on a failed control

- **WHEN** a later marker moves but the assumed common timing reference also shifts unexpectedly
- **THEN** the skill explains why the marker cannot decide between the proposed edits and identifies the timing evidence needed
- **AND** it keeps valid observations on other channels available

#### Scenario: Two mechanisms predict the same line

- **WHEN** a measured line at 17 kHz on a 48 kHz recording fits both an in-band tone and a proposed fold of 31 kHz
- **THEN** the skill explains why a matching frequency cannot choose between them and names an independent observation that would discriminate

### Requirement: Test a revised method on fresh material

When results conflict the skill SHALL revisit control validity, coverage,
timing, processing and prior exposure as applicable. Preserve the earlier
analysis and explain the change. Establish the revised criteria before
checking fresh material when available. Disclose reuse or uncertain
independence and withhold independent confirmation where unsupported.

#### Scenario: The suspected edit biased alignment

- **WHEN** changing the reference reverses an earlier result and the same recording is available under two names
- **THEN** the skill identifies the rerun as reanalysis, retains both outcomes and seeks an independent check where permitted
- **AND** if none is available it names the missing material and limits the claim

#### Scenario: A reserved trial disagrees

- **WHEN** the revised method succeeds on the development example and fails a valid check on reserved material
- **THEN** the answer includes the failed prediction and explains what it changes
- **AND** any further adjustment informed by that trial requires new evidence for independent confirmation

### Requirement: Match the conclusion to the target and stop deliberately

The skill SHALL distinguish localization, mechanism identification,
causal verification and unresolved work. Pursue verification when
practical, warranted and authorized. Require direct evidence or a
controlled intervention testing a distinguishing prediction on the
claimed target. Separate mitigation, cost and audibility. Stop when the
objective is met or further permitted work is unlikely to change the
decision. State any useful next check.

#### Scenario: A controlled result establishes a limited cause

- **WHEN** a known deletion alone advances a marker by exactly 480 frames on a verified control pair and competing predictions are excluded for that pair
- **THEN** the skill can attribute that displacement to the controlled deletion under the tested conditions
- **AND** a similar displacement in a supplied recording leaves the cause there open without target-specific evidence

#### Scenario: The numerical symptom is mitigated

- **WHEN** a longer mute suppresses the measured transient and removes 192 additional frames of known programme content at 48 kHz while presentation is unavailable
- **THEN** the answer reports the suppression and 4 ms of programme loss separately from the original mechanism and unanswered listening question
- **AND** it gives the requested and achieved depth without creating a listening claim or continuing beyond the decision

#### Scenario: A useful next test would require equipment

- **WHEN** further file checks cannot distinguish faults upstream and downstream of a missing observation point
- **THEN** the skill states which simultaneous observation could distinguish them and ends the affected investigation without operating hardware

### Requirement: Choose an entry point and stop at the requested outcome

The installed skill SHALL accept a recording, an explicitly supplied
record or plan, or a request requiring no recording. Choose only the
steps needed for the decision. Honor planning, generation, inspection
and direct verification as separate objectives. A narrow question SHALL
remain answerable without starting a full investigation.

#### Scenario: A plan without a recording

- **WHEN** a user asks only how to test whether a longer mute would lose wanted music
- **THEN** the skill proposes a control, competing outcomes, checks for the transient and lost programme, validity conditions and a stopping point
- **AND** it creates no audio, runs no trial and requires no attachment or saved record

#### Scenario: Check an existing prediction

- **WHEN** the user supplies a record and fresh measurements with the necessary sources and asks whether they contradict a specific prediction
- **THEN** the skill checks that prediction directly and explains the result and material limits
- **AND** it requires no new plan, generated control, listening run or persistent update

### Requirement: Test useful alternatives within the offline request

For a causal investigation the skill SHALL first use supplied evidence,
then carry out a feasible, low-risk offline check when it could change
the decision and fits the request. This includes preparing temporary
controls and measuring them independently. Preserve the alternatives,
prior knowledge and prediction before the check. Keep control results
distinct from evidence on the target. Stop on reaching the objective
or exhausting useful authorized checks.

#### Scenario: A timing measurement might miss the difference

- **WHEN** a shared marker is available but the method's ability to distinguish a mute from a deletion on this material is in doubt
- **THEN** the skill can check known temporary variants of a copy against the clean control, then apply the validated method to the target if supported
- **AND** it reports any failed control, the target evidence, the requested and achieved depth and any remaining discriminator without altering the input

#### Scenario: The target lacks a reference

- **WHEN** temporary controls demonstrate a timing signature but no trustworthy correspondence exists for the supplied interruption
- **THEN** the skill explains the demonstrated mechanism, keeps the target alternatives open and identifies the needed timing evidence
- **AND** it neither treats the synthetic match as causal verification nor starts acquisition

#### Scenario: A drift fit could erase the evidence

- **WHEN** an independent pilot supports drift and the user asks for an estimate of whether a separate edit moved
- **THEN** the skill retains the unadjusted comparison, distinguishes the fitted trend from local evidence and explains what a correction would test
- **AND** it applies correction only on request and keeps any corrected measurements and plots separate from listening copies

#### Scenario: The average hides a reversal

- **WHEN** the user asks whether the channels stay in phase and one of 64 windows reverses despite high aggregate coherence
- **THEN** the skill reports the average and local departure with the affected interval, resolution and gaps
- **AND** it withholds continuous agreement even if a numerical check of the average passed

### Requirement: Keep the investigation under explicit user control

The skill SHALL use private temporary working files by default and
export only requested outputs to fresh destinations. Explain which
files are needed to reuse evidence. Continue from explicitly supplied
history without automatic lookup or cross-session memory. Clean up
only disposable working material while preserving originals, requested
outputs and dependencies of unfinished work.

#### Scenario: Save only the record

- **WHEN** the user requests the investigation record after checks using temporary variants
- **THEN** the skill saves the requested revision, identifies which observations depend on temporary files and explains the limits on later rechecking them
- **AND** it makes no additional durable copies and includes no private listening state

#### Scenario: Resuming with a different source

- **WHEN** a supplied history describes an earlier result and the current file at its path has changed
- **THEN** the skill can explain the historical assessment, identifies the blocked association and continues independent work
- **AND** it preserves the old conclusion and labels any new interpretation separately

#### Scenario: The earlier marker depended on a failed lead

- **WHEN** the user reopens a record without the original verification report and asks whether the stored marker proves deletion
- **THEN** the skill explains the failed lead and retains the measured displacement as historical even if only the competing mute prediction was assessed
- **AND** an unresolved control is distinguished from a failed one and neither permits a directional claim

#### Scenario: A saved intervention needs its control

- **WHEN** a user supplies a record and muted variant but the manifest or original control needed to check the intervention is missing
- **THEN** the skill identifies the missing input and attributes the earlier programme loss to the saved account
- **AND** it may measure the available file independently without inferring which material was removed

### Requirement: Protect listening across an investigation

The skill SHALL resolve concealment and recovery before opening sighted
investigation material. Preserve first impressions before diagnostic
clues where feasible and disclose prior exposure. Retain the shared
listening budget, receipts, matched answers and pending scope across
changes of method. Continue independent sighted checks where permitted
when presentation stops. No experiment artifact confers listening credit.

#### Scenario: Listen before checking a proposed fix

- **WHEN** a user requests an impression first and then an explanation of what a longer mute changed
- **THEN** the skill preserves the first answer before consulting the intervention key or numerical results where feasible
- **AND** it identifies the actual heard conditions, measures both effects and distinguishes mitigation, cause and unresolved audibility

#### Scenario: Delivery stops during a follow-up

- **WHEN** a comparison has two measured conditions but only the first has a matching delivered item and saved answer
- **THEN** the skill keeps that judgment and the measurements, identifies the unanswered condition and leaves the listening comparison open
- **AND** switching to verification cannot reset charges, replay answered items or bypass a hold

#### Scenario: A concealed continuation includes a record reference

- **WHEN** a listener receives a pending-only handoff alongside a reference to a diagnostic record
- **THEN** the listener uses only the permitted neutral handoff and opaque items, keeping predictions, mappings, earlier answers and intervention keys out of the listening context

### Requirement: Make the installed investigation reproducible

The installed guidance SHALL show how to follow a question from
prediction through a direct or planned check and a reasoned assessment
outside the checkout. Include expected outcomes, evidence limits,
temporary and saved inputs, and a way to review incomplete work.
Distinguish successful presentation, disabled presentation and
simulated interruptions in the review.

#### Scenario: Walk through the offline examples

- **WHEN** a user follows the installed examples without a presentation path
- **THEN** the examples show how to separate drift from an edit, interpret channel phase, distinguish a mute from a deletion, repeat a saved experiment and check for additional programme loss
- **AND** the user can identify which conclusions follow from measurements alone and what remains unheard

#### Scenario: Review delivery separately

- **WHEN** offline results agree and simulated recovery succeeds but current live delivery or isolated continuation has not been witnessed
- **THEN** the review identifies the missing evidence and leaves readiness outstanding
