# Concealed listening

Keep listening separate from coordination. If the role or trial structure
is missing, ask whether to judge single clips or pairs, prepare a block
or review results. Never open a key to find out.

## Listener

Start with the neutral prompt, trial structure and opaque handle. Follow
[recovery](recovery.md) to get eligible IDs against the destination
balance, then use the [native call](presentation.md#native-call) for
one item at a time. Return here for the response. Skip all preparation,
file comparisons and coordinator guidance. Never inspect paths, script
contents, payload text, trial mappings, coverage, prior answers or results.
Leave all measurements to separate review, even if presentation fails.
If you have seen clues, say the pass is sighted or offer a user-initiated
clean handoff. Random labels cannot undo prior knowledge.

Check for `judged: true` after saving each matched answer. On failure
stop and follow [recovery](recovery.md). Report only progress on the
offered items. Leave overall completion to separate review.

### Single clips

For a presence question, hear the entire clip before answering. Save
your own choice of present, absent or uncertain, description, confidence
(low, medium or high) and rough time in seconds from the start or null.

```bash
"${listen[@]}" observe '{"handle":"RUN","item":"ITEM","attempt":"ATTEMPT","evidence":"received","answer":{"description":"Your impression","choice":"uncertain","confidence":"low","time_seconds":null}}'
```

Use `"evidence":"missing"` for absent audio or `"ambiguous"` for an
incomplete or uncertain receipt. Omit the answer in either case. Save each
response before continuing. Stop here during the listening pass.

### Pairs

Each pair is one WAV with two sections
separated by half a second of quiet. Hear **both** sections before answering.
Use this form in place of the ordinary observation, substituting your own
description and judgment before moving on.

```bash
"${listen[@]}" observe '{"handle":"RUN","item":"ITEM","attempt":"ATTEMPT","evidence":"both_received","answer":{"description":"Your impression","choice":"uncertain","confidence":"low","time_seconds":null}}'
```

Choose same, different or uncertain. Confidence is low, medium or high.
Use approximate seconds from the start of the entire presentation or null.
If either section is incomplete use `"evidence":"ambiguous"` with no answer.
For absent audio use `"missing"`. Stop here during the listening pass.

## Coordinator only

For pair preparation or review of either trial type in a separate context,
use [the coordinator procedure](coordinator.md).
