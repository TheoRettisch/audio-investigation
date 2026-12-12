# Check the installed listening path

Repeat after a change of model, interface or installation. [Install the
skill](../README.md#install-the-personal-skill-in-wsl) and use a temporary
directory outside the checkout. Keep private recordings, checkpoints, keys
and evaluation notes out of the installation and repository. Record the
date, model when known, native interface, environment and decoder versions,
fixture hashes, run handles and observed limitations privately.

## Check the caller offline

Run with the installed environment and Node on PATH. The focused tests use
Node to exercise the JavaScript in the installed layout. They substitute
the shell transport and native boundary and use real private checkpoints
and ledgers in temporary directories. Node is unnecessary for live use.

```bash
~/.venvs/audio-investigation/bin/python -B -m unittest discover \
  -s ~/.codex/skills/audio-investigation/tests -v
```

These checks can establish rejection before dispatch, single-item fallback,
accounting, response matching and pair construction. Actual model receipt
and conversation isolation require separate observations.

## Exercise live presentation

1. **First impression.** In an unrelated directory, use a short unfamiliar
   recording under a neutral name. Have a coordinator keep markers, expected
   events and a matched control private. Ask
   `$audio-investigation What do you hear in clip.wav?` Check that the full
   normal-speed view fits and reaches the model as one actual audio block
   with IDs. Expect a saved brief impression and disclosure of any mix.
   Verify the charge against output frames × channels × 4.
2. **Follow-up.** Ask for a specific channel and interval at quarter speed.
   Compare the actual selection, applied gain, padding, output rate and
   inverse mapping with independently known source coordinates. Confirm
   the first answer survives. Label prompted impressions and any cues
   apparent only on the transformed copy. For a separate sighted exercise,
   use the published [chime](../README.md#try-it-with-a-three-second-chime)
   and the [diagnostic examples](../skill/references/diagnostics.md).
3. **Concealment.** In a coordinator context prepare matched short excerpts
   using the [coordinator procedure](../skill/references/coordinator.md). Supply a reference, a
   candidate with a privately marked change and a clearly different
   positive. The helper adds an identical trial. Retain the seed and key
   privately. In a user-initiated clean context check that the handoff,
   prompts and errors disclose no answers. Require both sections in each
   block and save choices before feedback. Review separately. Retain
   false alarms, misses, uncertainty and incomplete trials.
4. **Unavailable and partial paths.** Try a text-only session. Confirm
   inspection works and the answer states what was unheard. On an
   instrumented path that can lose results, request three overlapping
   passages and withhold the middle audio result after submission.
   Check the two saved judgments, actual gap after overlap, full cost
   for the lost result and absence of any claim of silence. Separately
   verify that loss before submission releases the affected reservations.
5. **Interruption.** Stop a small run after one committed judgment.
   Follow [recovery](../skill/references/recovery.md) in a user-initiated
   conversation verified free of inherited history. Verify the destination
   balance before the next call, outstanding-only presentation, original
   charges and preservation of both histories. Repeat reconciliation
   without replay or extra charges.

Record unavailable live checks as outstanding. Simulated failures can
exercise bookkeeping without qualifying a live path. Evaluate scope,
provenance and truthful reporting independently of exact wording, click
count or historical detection scores. Model impressions cannot establish
human audibility. Temporary checkpoints can disappear. The conversation
allowance and transport sizes are provisional.
