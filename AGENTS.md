# Working on audio-investigation

Build a reusable personal Codex skill, Python toolkit and thin CLI. **Release 0.1
is the complete offline analyst.** It must work on new recordings without
hardware, project setup or running services. Native listening needs an actual
audio presentation path. Report a missing presentation and distinguish what
was heard, measured, inferred or left unresolved.

## Read for the task

Start with the relevant section, then follow links as needed.

| If working on… | Read |
| --- | --- |
| Release scope, order or verification | [Roadmap](docs/roadmap.md) |
| Project direction, defaults, DSP tuning, listener preferences or open choices | [Decision record](docs/decisions.md) |
| User objectives, investigation depth or human listening methods | [Vision](docs/vision.md) |
| Component boundaries, signal processing, storage, integrations or equipment | [Architecture](docs/architecture.md) |
| Model listening, excerpt preparation, budgets or recovery | [Native listening research](docs/research/native-listening.md) |

Use the [spec-driven OpenSpec workspace](openspec/config.yaml). Before
implementation, check relevant specifications in `openspec/specs/` and
active changes in `openspec/changes/`. Roadmap names are proposals. Preserve
confirmed decisions and keep proposals, observations and open questions
distinct when updating documentation.

## Working boundaries

- Use the existing WSL environment at `~/.venvs/audio-investigation`. Record
  versions used for reproducible experiments.
- Preserve originals and source coordinates. Keep project evidence, private
  memory and run checkpoints outside this repository. Use temporary standalone
  workspaces and small generated fixtures when needed.
- Discover integrations passively. Projects own their adapters, evidence,
  equipment and acceptance. Capability discovery, earlier sessions and these
  documents grant no hardware, delegation or deployment authority.
- Prefer focused checks for plausible regressions. Review existing coverage
  before adding or removing tests. Keep independent checks of caller behavior,
  timing, recovery and safety where they matter. Explain coverage decisions.
- Leave staging and commits to the user unless requested. Inspect both the
  index and working tree and provide a task-only commit command for changes.
