# Concealed listening

For pair preparation and for review of either trial type, the coordinator
uses [the separate procedure](coordinator.md). Skip that file when listening.

## Listener

Use just the neutral prompt, opaque handle and [presentation](presentation.md)
steps. Resume as in [recovery](recovery.md). Never inspect paths, scripts,
payload text, trial mappings, coverage, prior answers or results. Leave
all measurements to separate review, even if presentation fails. If you have
seen clues, say the pass is sighted or offer a user-initiated clean handoff.
Random labels cannot undo prior knowledge.

Present each remaining item singly and follow the requested trial structure.
If the request does not identify the structure, clarify before presenting.

### Single clips

For a presence question, hear the entire clip before answering. Save
your own choice of present, absent or uncertain, description, confidence
(low, medium or high) and rough time in seconds from the start or null.

```bash
"${listen[@]}" observe '{"handle":"RUN","item":"ITEM","attempt":"ATTEMPT","evidence":"received","answer":{"description":"Your impression","choice":"uncertain","confidence":"low","time_seconds":null}}'
```

Use `"evidence":"missing"` for absent audio or `"ambiguous"` for an
incomplete or uncertain receipt. Omit the answer in either case. Save each
response before continuing. Report completion or remaining work only.
Stop here during the listening pass.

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
For absent audio use `"missing"`. Report completion or remaining work only.
Stop here during the listening pass.
