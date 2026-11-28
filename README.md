# AIDO Code

An interactive terminal for AI Dev Orchestrator.

AIDO Code gives you a Claude Code / Codex-style terminal experience,
backed by a governed multi-worker development engine. It never writes
your code itself: it drives AI Dev Orchestrator, which does.

## How it works

```mermaid
flowchart TD
    U[User] --> C[AIDO Code]
    C --> E[AI Dev Orchestrator]
    E --> A[DEV A]
    A --> B[DEV B corrective review]
    B --> Q[Deterministic QA]
    Q --> M[Governed merge]
```

AIDO Code is the terminal: prompt, commands, output. AI Dev Orchestrator
is the engine: it picks workers, runs DEV A, DEV B review, QA, and the
merge. AIDO Code never makes any of those decisions itself; see
[`ARCHITECTURE.md`](ARCHITECTURE.md).

## Current status

| Milestone | Status |
|---|---|
| M1 — Minimal interactive shell | `DONE` |
| M1.1 — CLI conventions, standalone install | `DONE` |
| M1.2 — Rich provider quota status | `DONE` |
| M1.3 — Audit hardening | `DONE` |
| M1.4 — Autonomous AIDO project contract | `DONE` |
| M8 — `aido` command cutover | `DONE` |
| M2, M2.1, M2.2, M2.3 | `DONE` |
| M3 — Conversational piloting and live execution | `PARTIAL` — deterministic intent router delivered; live frontend WorkItems failed/blocked in the governed run |
| M3.1 — Live operational UX and conversational completion | `DONE` (governed acceptance 2026-10-10) |
| M3.2 — Conversational terminal interface (Textual, French by default) | `DONE` |
| M3.3 — Simplified display with on-demand details | `DONE` |
| M3.4 — AI plan quotas and execution time per provider | `DONE` |
| M4+ | Future |

Milestone detail, open work and acceptance criteria:
[`ROADMAP.md`](ROADMAP.md). Past governed runs are in Git history.

In an interactive terminal, `aido` opens a Textual interface, in French by
default (`--lang en` or `AIDO_LANG=en` for English): the input stays at the
bottom, the conversation and live engine events scroll above, Up/Down
recall previous lines, Ctrl+O switches between the simplified and the
detailed view, Ctrl+R refreshes the AI plan quota panel, and Ctrl+C
interrupts a run cleanly (the next `/run` resumes through the engine).
Ctrl+D, `/exit`, `/quit` or F10 quit; `/export` saves everything shown to
a text file, and Shift+drag uses the terminal's own selection.
After each run a table shows the AI execution time per provider for the
current milestone. Scripts and non-interactive input keep the classic
line interface and output.

### Product model (M1.4)

**AIDO is the user product; `ai-dev-orchestrator` is its internal
engine.** A project AIDO governs never references a worker, a provider,
a model, or a `workers.yaml` path — it declares a project identity, a
`ROADMAP.md` (the executable source of truth, parsed deterministically),
a `resources/` directory, and a first instruction. AIDO resolves its own
global worker pool separately. Full contract:
[`docs/PROJECT_CONTRACT.md`](docs/PROJECT_CONTRACT.md).

## What AIDO Code is

Not a single agent, and not itself an orchestrator: a thin, stateful
client over AI Dev Orchestrator's multi-worker, multi-provider engine
(DEV A, then DEV B corrective review, then deterministic QA, then a
governed Git merge). AIDO Code talks to exactly one public API,
`orchestrator.engine.OrchestratorEngine`; see
[`docs/ENGINE_CONTRACT.md`](docs/ENGINE_CONTRACT.md) for the exact
contract this project is built against.

## Why this project exists

AI Dev Orchestrator originally shipped its own CLI (`aido
init/validate/run/status`) directly. P13 of that project's own
`ROADMAP.md` split the two concerns for good: the orchestrator stays a
reusable, headless engine, and the interactive terminal experience
becomes its own product, here.

## Quick start

AIDO Code and its engine are published as GitHub Releases, not on PyPI.
Python 3.14 is the supported interpreter for this checkout. To install the
released v0.2.3 frontend and v0.2.2 engine in a fresh environment:

```bash
python3.14 -m venv .venv
. .venv/bin/activate
pip install \
  https://github.com/yannickameur/ai-dev-orchestrator/releases/download/v0.2.2/ai_dev_orchestrator-0.2.2-py3-none-any.whl \
  https://github.com/yannickameur/aido-code/releases/download/v0.2.3/aido_code-0.2.3-py3-none-any.whl
```

For rollback, keep the previous v0.2.2 AIDO environment and restore its
launcher and compatible global worker registry together; do not downgrade
packages in the new environment. See [BMAX deployment and rollback](docs/BMAX_DEPLOYMENT.md).

AIDO Code requires `ai-dev-orchestrator>=0.2.2,<0.3`. No sibling checkout
and no manual worker configuration are needed: AIDO Code resolves its own
global worker pool (see "Workers" below). For development, clone this
repository and install it editable next to an engine checkout
(`CONTRIBUTING.md`).

### Command names

Check the versions actually installed in AIDO’s Python environment, without opening a project or probing providers:

```bash
aido version   # full command
aido v         # short alias
```

Inside the interactive interface, use `/version` or `/v` for the same information (AIDO Code, engine and Python).


`aido` is the real command (M8, `DONE`). `aido-code`/`python -m
aido_code` remain a compatibility alias, kept indefinitely — both
resolve to the exact same entry point, never a duplicated
implementation.

```bash
aido init . myproject   # scaffold a new project (manifest, DRAFT ROADMAP.md, resources/, Git)
cd myproject
```

Then:

1. fill in `README.md` (what the project is, for humans);
2. add any real reference material under `resources/`;
3. fill in `ROADMAP.md` — objective, acceptance criteria, WorkItems,
   dependencies, QA (`docs/PROJECT_CONTRACT.md`);
4. flip the current milestone's `Status:` from `DRAFT` to `APPROVED`
   once it's ready to execute;
5. validate:
   ```bash
   aido validate   # Current milestone: APPROVED / Executable
   ```
6. commit the project definition:
   ```bash
   git add README.md ROADMAP.md aido.yaml resources/
   git commit -m "Define initial project"
   ```
7. start governed development:
   ```bash
   aido run
   ```

No worker/provider/model configuration ever belongs in the project
itself. Inside the terminal (`aido` with no arguments):

```
/status           project + roadmap milestone + all AIDO-configured workers, no provider call
/workers          AIDO's own configured workers (never a project's)
/status --probe   same, plus a live provider/quota probe
/config           manifest + roadmap + resources + loaded engine facts
/validate         same validation as the CLI-level `aido validate`
/run              start or resume the project — requires the roadmap's Current milestone: Status: APPROVED
```

`aido status`/`aido status --probe` are also available directly at the
CLI level (outside the REPL), rendering exactly the same output as
`/status`/`/status --probe` above — one shared implementation.

`/run` starts or resumes *project* execution, the engine's own WorkItem
flow — refused cleanly, before any provider call, while the current
milestone is still `DRAFT`. That is a different thing from session
resume (M2, not built yet), which restores AIDO Code's own minimal
frontend state; see [`ROADMAP.md`](ROADMAP.md), M2. Full
manifest/`ROADMAP.md` contract:
[`docs/PROJECT_CONTRACT.md`](docs/PROJECT_CONTRACT.md).

## Status and quota

`/status` and `/workers` list the configured workers: display name,
provider, model. Add `--probe` for live facts: provider availability
and quota, utilization, remaining, reset time, and reset credits where
a provider reports them.

- `/status`, `/workers`: no provider call.
- `/status --probe`, `/workers --probe`: one explicit, live provider
  probe.

## Workers

Workers belong to AIDO itself (`docs/PROJECT_CONTRACT.md` §4):
`$XDG_CONFIG_HOME/aido/workers.yaml` (or `~/.config/aido/workers.yaml`),
falling back — with nothing ever auto-materialized — to AIDO Code's own
packaged default workers below. A project never references a worker,
provider, model, or `workers.yaml` path again.

| Worker ID | Name | Provider | Default model |
|---|---|---|---|
| alice | Alice | Anthropic | sonnet |
| bob | Lydie | Anthropic | sonnet |
| victor | Victor | OpenAI | gpt-6-sol |
| oscar | Yannick | OpenAI | gpt-6-sol |
| milo | Nathaniel | Mistral | vibe-default |
| juno | Juno | Mistral | vibe-default |
| gravity_primary | Arthur | Gravity | claude-sonnet-4-6 |
| gravity_secondary | Nora | Gravity | claude-sonnet-4-6 |

All eight workers are enabled, from four providers. See
[`CONTRIBUTORS.md`](CONTRIBUTORS.md) for who actually built AIDO Code
so far.

### BMAX local Qwen opt-in

On BMAX, copy [`examples/bmax-workers.yaml`](examples/bmax-workers.yaml) to
`$XDG_CONFIG_HOME/aido/workers.yaml`, or to `~/.config/aido/workers.yaml`
when `XDG_CONFIG_HOME` is unset. The example keeps the eight cloud workers
and enables `qwen_developer` and `qwen_reviewer`, both using Ollama's
`qwen3.5:9b` through the Codex backend. Its global
`selection.preferred_provider: ollama` makes eligible local workers first
for both development roles; the engine still enforces distinct worker IDs
and falls back to available cloud workers when local workers are unavailable
or ineligible. The packaged default above has no Ollama workers or local
preference, so other installations retain their current routing.

Set `CODEX_OSS_BASE_URL` in the AIDO/Ralph environment to the reachable
Ollama `/v1` endpoint (for example `http://127.0.0.1:11434/v1` after
checking that address on BMAX), and confirm `qwen3.5:9b` appears in
Ollama's model list. Run `aido validate` in a project, then inspect
`/workers` and `/status --probe`. No Ollama address or worker setting
belongs in project `aido.yaml`. To restore the packaged behavior, remove
the global override; to keep custom cloud settings, remove the two Qwen
entries and `selection.preferred_provider` from the override.

## Documentation

| Document | Purpose |
|---|---|
| [`ROADMAP.md`](ROADMAP.md) | where the project stands, what's next |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | AIDO Code / engine boundary |
| [`docs/PROJECT_CONTRACT.md`](docs/PROJECT_CONTRACT.md) | M1.4: manifest, `ROADMAP.md` grammar, resources, AIDO's own worker config |
| [`docs/CLI_SPEC.md`](docs/CLI_SPEC.md) | command/flag reference |
| [`docs/ENGINE_CONTRACT.md`](docs/ENGINE_CONTRACT.md) | the engine API AIDO Code consumes |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | how to work on this project |
| [`CONTRIBUTORS.md`](CONTRIBUTORS.md) | who/what actually built it |

## How this project gets built

Not by a human or an assistant writing code directly into this
repository. AI Dev Orchestrator governs its own development the same
way it governed Morpion Web 3D: DEV A implements, DEV B reviews and
corrects, deterministic QA decides PASS/FAIL, a governed merge lands
the result. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Contributors

See [`CONTRIBUTORS.md`](CONTRIBUTORS.md) for who/what actually produced
each governed commit (workers `Alice`/`Victor`, never a provider/vendor
name) and the project's own maintainer.

## Relationship to `ai-dev-orchestrator`

A separate Git repository, separate product, separate release cycle.
It depends on `ai-dev-orchestrator` as its engine, a normal Python
dependency. A sibling checkout of `ai-dev-orchestrator` is only a
developer convenience for working on both repositories at once (see
[`CONTRIBUTING.md`](CONTRIBUTING.md)) — not something a user needs. AIDO
Code never vendors or reimplements any orchestrator internals.
