# Design

## Context

See [the proposal](proposal.md) and the [foundation design](../2026-12-12-establish-audio-investigation-foundation/design.md).
The [agreed scope](../../../../docs/decisions.md#product-and-ownership) includes
one progressively disclosed skill, offline preparation, traceability and
bounded, recoverable listening. The checkout currently offers Python input
and selection plus `audio-investigation inspect`. The top-level chime example
describes the intended experience and reveals the answers.

The [listening trials](../../../../docs/research/native-listening.md) observed
channel cancellation, late misses, imprecise timing, false alarms and
benefits from slowing or translation on particular material. A conversation
failed after compaction and a later transfer omitted one payload. These are
reasons to cover failure modes. They establish no cause, internal conversion,
model bandwidth, reliable detection threshold or service quota. The defaults
and mechanisms below are proposals for this increment.

## Goals / Non-Goals

**Goals**

- Keep preparation reproducible without Codex. Make the native step small
  enough to inspect and repeat when the interface changes.
- Recover from a stop on either side of an external call. Prefer an
  unresolved trial and a conservative charge to a guessed judgment.
- Let later analysis tools consume the same selection and return findings
  through this skill without conditioning a first impression unnecessarily.

**Non-Goals**

- No new decoders, general signal analysis, event detector, alignment,
  pitch-preserving stretch, hearing model or formal human qualification.
- No persistent investigation memory, listener delegation, automatic chat
  creation, hardware playback, human listening app, adapters or services.

## Decisions

### 1. Put the listening decision in the skill

Install the proposed `skill/` directory as the personal
`~/.codex/skills/audio-investigation/` with relative references. Keep
`SKILL.md` to discovery metadata, question routing, the presentation and
accounting rules, evidence limits and where to go next. Use a short
presentation reference with a runnable Codex example for the common path.
Load diagnostic transforms, concealed comparisons or recovery details only
on those branches. An installed user needs neither the checkout's docs
nor routine inspection of implementation files.

For [native listening](specs/native-listening/spec.md) the common path is
a readable supplied file, a validated selection, a bounded copy, a reserved
native call, a receipt and a short saved impression. Resolve attachments to
readable local files first. Ask for missing raw fields or inaccessible
bytes. Convert requested time ranges to covering source intervals (floor
start, ceil exclusive stop), report the actual bounds and pass them through
normal selection validation. Keep arrays, logs and encoded audio out of
prose. Route measurement requests through this same skill as tools arrive.
Today, label unavailable methods and never present file validation as a
diagnostic scan.

| Boundary | Reuse | Missing capability supplied here |
| --- | --- | --- |
| Source | `open_audio`, `RawPCM`, `source.select`, `Selection.samples` while open | Offline renderer over bounded selections, including a full selection when it fits |
| Provenance | `Selection.summary()` with source, selection, units, operations and limitations | Separate listening result with the intact summary, ordered derivative operations, output dimensions, digest and inverse map |
| Access | Public Python package, `AudioError`, CLI parsing and JSON conventions | Public render and mapping functions and a thin `audio-investigation render PATH` command |
| Orchestration | No foundation equivalent | Shared Python planning and reconciliation operations, small skill helper for run state, transfer and responses, Codex for presentation |

Use the same raw and selection options as `inspect`. Give `render` explicit
mix, rate, speed, band/shift, gain and padding options and a caller-specified
new output location. Return a compact JSON result identifying the WAV and
mapping, with the same error routing as `inspect` and a distinct invalid
render error. Stage and verify complete outputs before publishing. Refuse
source aliases and overwrites. Keep decoder and processing scratch private
and clean it up on close or failure. Requested exports and skill-owned run
records have their own lifetime. Opening, selecting and inspecting still
leave no files or project changes.

Use the installed WSL environment's executables from any working directory.
Expose narrow helper actions for preparing a plan, reserving and fetching
pending items, recording outcomes and resuming by run handle. Return only
the fields needed for the action. Keeping state ownership with the caller
avoids adding chat dependencies to the reading API or teaching the model
to edit accounting files by hand.

### 2. Render for the question and preserve the original comparison

Follow [listening-excerpts](specs/listening-excerpts/spec.md). Keep a
normal-speed, unshifted reference and the original source selections
available. Present this baseline first for ordinary impressions. A request
for a specific transformation can go directly to that copy. Preserve the
first response before revealing diagnostic clues where practical. Label
prior knowledge and follow-ups, including differences heard only after
processing. Check exact times, counts and levels against original samples
when possible. Otherwise leave them open.

Proposed starting points are short PCM16 mono WAVs, 16 kHz for midband
material or 24 kHz for more bandwidth. Adapt to the question and verified
path. Use mono as supplied, or disclose an equal-weight mix for a general
multichannel impression. For spatial, cancellation or channel questions
use separate solos and explicit mid/side views. Avoid assuming that a
stereo file delivers two independent percepts. Try quarter speed for close
events. For a known suspect region, overlap short windows and try placing
the event about 0.5–1 s into one where possible. These are listening
strategies, never guarantees about a model.

Use binary64 throughout the following stages, with SciPy as a proposed
unpinned dependency alongside NumPy and SoundFile. A library resampler and
explicit filters give timing and rejection parameters that a playback-rate
header edit or an implicit player conversion would hide.

1. Bind each weight to a selected source index. Mix once in linear FS.
   Keep the ordered weights, including signs, and avoid guessing speaker
   roles. Reject inconsistent dimensions, non-finite arithmetic or invalid
   rates, gains and speeds.
2. For translation at input rate `Fs`, isolate the positive-frequency band
   with a complex linear-phase FIR, scale for the retained half-spectrum,
   shift by signed `Δ` Hz using complex modulation, then take the real part.
   A real cosine alone also produces a mirror. Require transition room
   inside (0, Fs/2) before and after the shift and in the final passband.
   Record band edges, filter design, phase origin and signed offset.
3. For playback speed `s` (source seconds per rendered second) and output
   rate `Fo`, resample by the reduced ratio `Fo / (Fs × s)`. Use a
   polyphase low-pass filter with transition ending by the tighter of
   `Fs/2` and `Fo/(2s)` in pre-speed Hz. This covers speed-up at unchanged
   file rate too. Bound the rational factors, reject unsupported precision
   and report the achieved ratio. In-band output frequency is
   `s × (f_source + Δ)`. Slowing lowers pitch. Reducing sample rate alone
   preserves in-band pitch.
4. Use explicit zero extension at selection edges, trim compensated
   delay and document filter support and edge uncertainty. Add requested
   presentation padding in output frames. Check finite sample peaks after
   all processing. Start with unity or the requested linear gain. Reduce
   it if necessary to leave headroom (proposed peak at most 0.99 FS).
   For a comparison or split recording, find the worst processed peak
   across the group in a bounded first pass, then apply one gain to all
   members, including retries. Keep these checks out of the first-impression
   prompt. Skip division for silence. Record requested and applied gain,
   peak and attenuation.
   Check rounded PCM16 words before casting, then verify the encoded copy
   against them. A failed bound or write blocks dispatch. Per-item peak
   normalization could erase the difference being tested.

### 3. Keep the two time axes explicit

For a selection `[a,b)`, use `ceil((b-a) × Fo / (Fs × s))` content frames.
Use integer or rational arithmetic until display. Record both rates, speed,
all trim and padding counts, delay in its own stage's units and residual
delay `d` in output frames. For leading presentation padding `P`, the
nominal source coordinate of rendered frame `k` is

```text
x = a + (k - P - d) × Fs × s / Fo
source seconds = x / Fs
```

Compensate to `d = 0` for the proposed centered filters. Exclude padding
before mapping. Map interval edges outward (floor start, ceil stop),
intersect with `[a,b)` and mark affected edges and rounding uncertainty.
Keep the fractional position for a point. Filter support describes a
neighborhood, so a coordinate cannot prove which sample caused a sound.
For example, 1.1 s into a quarter-speed copy with 0.1 s leading padding
and source start 1 s maps to 1.25 s. A perceived time remains a rough
search hint even with exact arithmetic. Retain the outer digest and raw
interpretation or decoded MP3 origin and its uncertainty.

### 4. Plan by rendered cost across the entire conversation

Use the [budget contract](specs/listening-budget/spec.md). Keep a private
temporary ledger keyed by a stable opaque conversation reference. For this
host, evaluate `CODEX_THREAD_ID` as a lookup hint across calls, directory
changes and compaction. Its presence or a changed value alone cannot
establish isolation. Bind the reference to a single ledger in private
temporary storage. Carry its handle across compaction when needed. If
the binding conflicts with the known history, stop and reconcile. Never
infer freshness from a new shell, token balance, run directory, project
or missing file. Initialize only for a known clean
conversation or reconcile known prior usage. If neither is possible, pause.

Make the policy explicit per ledger. Use integer estimated bytes for all
decisions. Derive costs from the verified copy, separately recording WAV
bytes, actual decoded PCM bytes and encoded transport bytes when known.

```text
cost = rendered frames × rendered channels × 4
projected = charged + still reserved + sum(new costs)
```

The proposed policy uses 1,048,576 bytes per MiB. Below 20 MiB, plan
ordinary work. From 20 through 25 MiB, allow only completion of a batch
already underway or necessary retries. Above 25 MiB, hold and replan.
Never relabel a new batch as completion. Record the policy with decisions
so later calibration cannot rewrite history. The previously discussed
40 MiB margin is unvalidated and unused.

Plan from source metadata before allocating large arrays. Bound each
transport separately from the conversation allowance. Split on the source
grid with a positive overlap smaller than each advancing window, always
including the tail. Validate the union against the original request.
Record parent and child IDs when splitting and keep already judged work
intact. Lower the rate only if the cue survives filtering. Render a
fitting subset, recheck actual dimensions and reserve it transactionally.
If nothing suitable fits, checkpoint and stop. A five-minute mono item
costs 27.47 MiB at 24 kHz before overlap. At 16 kHz it costs 18.31 MiB
if the bandwidth suffices. Splitting alone saves no conversation budget.

### 5. Separate the native call from receipt and judgment

The available `functions.exec` interface accepts an audio data URL through
`audio()`. Python and the shell can prepare bytes but cannot assert that
the model received them. Keep this boundary in an installed reference,
with a small helper to avoid hand-copying payloads or trusting unbounded
command output.

1. Preflight the path, run state and allowance. Save the attempt and
   reservation before dispatch. Verify the manifest binding to the actual
   WAV (including rate, frames, channels and hash). Fetch each WAV as
   bounded base64 chunks via `tools.exec_command` inside the execution
   cell. Keep data within that cell. Check successful completion, item
   and attempt IDs, chunk order, lengths, complete set and content digest
   against the reserved render before the first native call. Fail the
   entire transfer on missing, corrupt, duplicate or unexpected data.
   Avoid emitting payload text or identifying metadata.
2. Emit the opaque item and attempt IDs and
   `audio("data:audio/wav;base64," + payload)` in a dedicated result.
   Default to one item per result. The interface exposes no guaranteed
   per-item acknowledgment from that function. Only group submissions
   when individual audio results can be independently identified.
3. On the receiving side, record an explicit observation of an actual
   audio block bound to that invocation and its unique request. A lone
   text marker, a wrapper's sent count or a return from `audio()` cannot
   supply this observation. If the context cannot confirm the association
   or the audio is detectably incomplete, record ambiguous delivery.
   Never substitute computer playback, transcription or a plotted signal.
4. Save the response against that same pair of IDs. A received quiet
   clip can yield a valid “I hear no clear cue” or an uncertain impression.
   A missing block cannot. Report the specific delivery limit and what
   remains pending even when independent measurements are available.

### 6. Recover at item boundaries

Implement [listening recovery](specs/listening-recovery/spec.md) with two
separate lifetimes. Use small local SQLite stores with transactional
updates and unique keys for this proposal. Loose rewritten batch files
risk losing early answers and racing reservations. Keep the two stores
independent so a new conversation can continue an existing investigation.

| Owner | Contents | Lifetime |
| --- | --- | --- |
| Conversation | Opaque ledger, run, item and attempt identifiers, policy, sizes, reservations and settlement status | Private temporary workspace shared across runs until conversation work is finished |
| Investigation | Versioned manifest, question, source interpretation and hashes, mappings, render references, plan, attempts with ledger references, receipts, append-only answers, pending work and protected trial material | Private standalone temporary directory retained for continuation or an explicitly authorized project experiment workspace |

Store neither in this checkout, the installation or beside an input by
default. Restrict access to the owner. Keep the blind key and seed separate
from listener exports. Give the user a compact resume handle when pausing.
Clean up completed standalone work unless retention is requested. Preserve
the conversation balance after a run ends. Project retention stays with
the owner.

Use one active writer per run and serialize budget check and reservation
in the ledger. Create the pending attempt in the run first. Require both
records before a call. Persist a dispatch marker before crossing the
external boundary. Never redispatch an uncertain attempt. Save receipt
and response events promptly, commit each accepted judgment before the
next trial and derive pending work from the manifest and committed events.
A failure to persist stops further calls.

| Evidence | Ledger effect | Run effect |
| --- | --- | --- |
| Affirmative pre-call rejection | Release, zero charge | Keep failure and pending item |
| Failed or possible call, missing or ambiguous receipt | Full once | Flag and leave pending |
| Receipt alone | Full once | Save delivery, still pending |
| Unique request, receipt and matching answer | Full once | Commit judgment and remove from pending |

There is no atomic transaction with Codex. Reconcile by attempt ID before
retry. A reservation still counts while unsettled. Convert an orphan with
uncertain dispatch to a charge, never add a second debit or expire it on
a timer. A proven pre-call failure can release it. Replay of a saved event
is idempotent. Reject an inconsistent or unreadable history for affected
work and preserve intact records. A late conflicting answer remains
attributed for review. Keep unique successes from partial batches, even
out of order. Retry outstanding items singly with a new attempt and fresh
budget check, proposing one automatic retry per item across resumptions.
Stop earlier if progress is blocked. A deliberate new listening pass gets
its own item and never replaces an earlier judgment.

On resume validate the manifest version, supplied digest, interpretation,
decoder timeline, render hashes and plan before reusing material. Carry
ledger IDs with attempts. Settle earlier charges against their original
ledger only. New attempts use the destination's balance. If the prior
ledger is unavailable, preserve its obligations in the checkpoint and
require verified isolation to proceed without recovering its balance.
Use a user-initiated clean conversation with a minimal handoff and
verified absence of inherited history for fresh capacity. Keep accounting
isolation and blindness separate. A known balance cannot establish that a
listener is unprimed.

Compute coverage by unions of half-open intervals per source interpretation,
channel view and listening condition. Exclude synthetic padding. Report
delivered and judged extents separately from numerical work and untouched
regions. A whole-recording impression needs the requested time coverage in
the stated view. Overlap counts once here and every time in the ledger.

### 7. Conceal only where the question calls for it

Use simple sighted listening for exploration. For a blind difference
question, have the preparation helper shuffle anonymous pairs containing
the candidate comparison, an obvious positive and an indistinguishable
control. Use comparable durations, channels, encoding, transformations
and common gain. Conceal file names, metadata and incidental order or
level clues. Store the seed and mapping privately with the run. Present
only neutral prompts, trial structure, opaque handles and necessary audio.
Use the same restricted view on continuation, omitting earlier answers.

To keep a comparison together even on a single-item path, prepare one
bounded trial WAV with two sections separated by a fixed quiet gap.
Give it one opaque item ID and one attempt per presentation. Keep a
segment map to both original selections, with no source for the gap.
Count the whole WAV including the gap. If either section is missing,
withhold the comparison. If a pair cannot fit, prepare shorter matched
passages when they still address the question or defer the trial.

Record description, choice including uncertainty, confidence and optional
time separately. Keep the key and scoring in a separate review step outside
the listening context after answers are committed. Retain false alarms
and misses. If labels, numerical hints or historical answers have leaked,
use a clean handoff or describe the limitation and keep the result sighted.
Randomizing labels in an already informed context cannot remove those clues.

### 8. Verify the signal, the protocol and the live path separately

- **Signals.** Reuse foundation coverage for decoding and selection. Check
  rendered words and known markers independently of renderer metadata.
  Use an interior impulse with nonzero crop, padding, a nonintegral rate
  ratio and speed change. Allow one output frame for peak placement after
  compensation. Check interval rounding and source edges separately. Use
  coherent tones and matched nulls away from filter edges. Proposed fixture
  criteria are passband level within 1% at known gain and unwanted tone
  amplitude at least 60 dB below a half-scale in-band reference. Measure
  on the encoded copy using independent tone projections. Check images and
  speed-induced folding as well as ordinary decimation. These are DSP
  checks, independent of perceptual scores.
- **Protocol.** Exercise the real planner and state transitions with an
  instrumented native boundary. Count calls and inspect saved records at
  interruption points. Use counts alone for 40, 80 and 96 mono items of
  86,400 frames (13.18, 26.37 and 31.64 MiB respectively). Check the
  oversized single item, competing runs and preservation of prior answers
  through a fresh allowance. No large recordings or historical replay.
- **Live skill.** From outside the checkout, use a short unfamiliar,
  neutrally named fixture with a concealed, obvious change and a matched
  control. Ask “What do you hear?” before showing any markers. Observe the
  actual audio result, bound acknowledgment, concise impression and stored
  judgment. Inspect the hidden reference afterward in review. Separately
  exercise channel cancellation and a transformed passage with the
  [chime](../../../../docs/chime.wav) or fresh markers. Use the public chime
  only for a sighted check. Exercise an unavailable path and a lost item
  independently and inspect the resulting coverage and limitations.
- **Continuation.** Interrupt a small run after a saved answer. Use an
  isolated conversation to finish outstanding work and check both ledgers
  and the listener-visible handoff. Record environment, interface, model
  when known, seed and observations outside the checkout. Verify behavior
  and evidence, without prescribing words, click counts or historical
  accuracy. A mock cannot qualify native delivery. Record any unavailable
  live check as outstanding.

## Risks / Trade-offs

- A path can drop, combine or change audio → use small verified transfers,
  fall back to single items and repeat the live check on path changes.
- Filter transients or a mix can hide or introduce a cue → flag edge
  regions, keep the baseline, use solo views and matched nulls.
- Conservatively charged interruptions reduce available listening time →
  disclose the balance, checkpoint and continue in isolation.
- Temporary storage can disappear → provide a resume handle and explain
  its lifetime. Stop on missing evidence and preserve surviving answers.

## Migration Plan

Add the renderer and helper without changing existing input commands or
summaries. Document the WSL editable reinstall, personal skill installation
and an out-of-tree check. Verify the skill against the installed package.
There is no earlier run format to migrate. On rollback, disable the new
skill and restore the previous toolkit after preserving unfinished external
runs. Never reinterpret an unknown checkpoint version or reset a live
ledger during an upgrade.

## Open Questions

- Which interfaces give reliable item-level delivery evidence and stable
  conversation identity across compaction? Retain the single-item and
  unknown-usage safeguards until each path is verified.
- What measured transfer sizes, conversation allowances and excerpt
  placements work well on later paths? Revisit these defaults with fresh
  probes, including stereo and late events, without generalizing from the
  original trials.
