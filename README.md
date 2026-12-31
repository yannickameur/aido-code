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

See the [roadmap](ROADMAP.md) for current work, acceptance criteria and
governed delivery records.

## Available capabilities

| Area | Available behavior |
|---|---|
| Governed execution | Worker selection by capability and availability; DEV A, independent DEV B, DEV FIX and durable resume. |
| Quality | Deterministic SHA-bound QA, protected-test change approval, workitem/post-merge/release campaigns, and a release gate that does not publish. |
| Git recovery | Governed merge, explicit `reconcile` after a manual delivery, `cancel` for abandoned work and `reopen` for eligible failed work. |
| Worker reliability | Progress-gated DEV budgets, failure causes passed to DEV FIX, structured Codex quota refusal, closed stdin, NVIDIA model response check before assignment. |
| Interfaces | Project-declared visual references and scoped UX/UI guides; the reviewer checks the referenced screens. Native backend skills are not automatically loaded by AIDO. |
| Observability | Worker/provider status and optional live probes, version checks, and structured `--output json` / `stream-json` output. |

A probe reports only the provider facts it can observe; it does not prove
that every configured worker can complete a development task. `aido doctor`
is not yet implemented. Its proposed diagnostic contract is in
[`docs/CLI_SPEC.md`](docs/CLI_SPEC.md#aido-doctor-planned-not-implemented).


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

## Quick start

AIDO Code and its engine are published as GitHub Releases, not on PyPI.
Python 3.14 is the supported interpreter for this checkout. To install the
released AIDO Code frontend and the current stable engine in a fresh environment:

```bash
python3.14 -m venv .venv
. .venv/bin/activate
pip install \
  https://github.com/yannickameur/ai-dev-orchestrator/releases/download/v0.2.28/ai_dev_orchestrator-0.2.28-py3-none-any.whl \
  https://github.com/yannickameur/aido-code/releases/download/v0.2.18/aido_code-0.2.18-py3-none-any.whl
```

For rollback, keep the previous AIDO environment and restore its
launcher and compatible global worker registry together; do not downgrade
packages in the new environment. See [BMAX deployment and rollback](docs/BMAX_DEPLOYMENT.md).

This checkout targets AIDO Code v0.2.18 and requires
`ai-dev-orchestrator>=0.2.28,<0.3`; the commands above install the current
releases. No sibling checkout
and no manual worker configuration are needed: AIDO Code resolves its own
global worker pool (see "Workers" below). For development, clone this
repository and install it editable next to an engine checkout
(`CONTRIBUTING.md`).

### Development time budget

Each development phase (DEV A, DEV B, DEV FIX) starts with 900 s. When that is
about to expire, AIDO adds 300 s, at most twice (1500 s in all), only if the
worker produced something new during the last 300 s: a successful tool action
never seen in that execution, or a new content state of the repository. Output,
heartbeats and repeated commands do not count. To change it, in `aido.yaml`:

```yaml
execution:
  dev_budget:
    timeout_seconds: 900     # initial budget
    extension_seconds: 300   # at least 60
    max_extensions: 2        # 0 disables extensions
```

`aido validate` prints the budget in force. Local Ollama workers keep their
qualified limit, and QA command timeouts are unaffected. See the engine's
`docs/ENGINE_EVENTS.md` for the evidence each provider offers.

### Command names

Check the versions actually installed in AIDO's Python environment, without opening a project or probing providers:

```bash
aido version   # full command
aido v         # short alias
```

Inside the interactive interface, use `/version` or `/v` for the same information (AIDO Code, engine and Python).

### Updates

`aido version --check` (or `/version --check`) lists what the engine found for
AIDO Code, the engine, the local Ollama runtime and its models, with each source.
The interactive terminal also shows one line, once a day per version, when a
newer or unsupported release exists; it never waits for the check, and nothing
is printed under `-p`, without a TTY or by other commands. Nothing is ever
downloaded or installed. A model whose digest changed reads as a detected
change, not as an update. Turn every check off with `AIDO_UPDATE_CHECK=0` or
`check_updates: false` in `~/.config/ai-dev-orchestrator/config.yaml`.

`aido` is the real command. `aido-code`/`python -m
aido_code` remain a compatibility alias, kept indefinitely — both
resolve to the exact same entry point, never a duplicated
implementation.

[Create and prepare a project](docs/CREATE_PROJECT.md): initialize the repository, add references and acceptance criteria, check workers, and validate before running.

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
resume, which restores AIDO Code's own frontend state with `aido resume`
or `aido --continue`. Full
manifest/`ROADMAP.md` contract:
[`docs/PROJECT_CONTRACT.md`](docs/PROJECT_CONTRACT.md).

## Test cadence and releases

Keep fast tests and impacted critical UI tests before merge, a smoke after
merge, and the exhaustive campaign for releases, so deterministic checks are
not replayed by a model:

```markdown
### QA

#### QA-01 — Fast tests

Kind: unit_test
Required: true
Timeout: 600
Argv: ["./scripts/test-fast.sh"]

#### QA-02 — Smoke

Kind: smoke
Required: true
Timeout: 600
Argv: ["./scripts/smoke.sh"]
Stage: post_merge

#### QA-03 — Full end-to-end matrix

Kind: integration_test
Required: true
Timeout: 3600
Argv: ["./scripts/e2e-matrix.sh"]
Stage: release
```

`aido run` plays the first before each merge and the second after it. `aido
release` requires all three to pass on the exact commit of `main`; it never
tags or publishes. `aido campaign release` replays the campaign outside any
cycle (by hand or from your CI). The scripts are yours: AIDO only reads their
exit status. A combinatorial matrix a model replays by hand stays expensive
until it is scripted and removed from the WorkItem acceptance criteria. See
[section 3.3 of the project contract](docs/PROJECT_CONTRACT.md).

## A delivery merged by hand

If `aido run` stops because the base branch diverged and you merged the work
branch yourself, record it with `aido reconcile` (preflight with `--dry-run`).
See [section 6 of the project guide](docs/CREATE_PROJECT.md).

## A WorkItem that must not run again

Work delivered or dropped outside AIDO stays open and the next `aido run`
would resume it. Close it with `aido cancel` (preflight with `--dry-run`).
See [section 6 of the project guide](docs/CREATE_PROJECT.md).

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

All eight packaged workers are enabled, from four providers. An operator's
global registry may differ. See [`CONTRIBUTORS.md`](CONTRIBUTORS.md) for who
actually built AIDO Code so far.

### Local Ollama workers

The global registry on the reference host declares four local workers
(`provider: ollama`, `development` capability only):

| Worker ID | Name | Model |
|---|---|---|
| quentin | Quentin | qwen3.5:4b |
| gemma | Gemma | gemma4:26b-a4b |
| leo | Léo | lfm2.5:24b |
| lina | Lina | lfm3:1.7b |

None is qualified for governed runs yet, so the engine does not admit them
and falls back to other providers. The engine alone decides eligibility. For
the dedicated Ollama endpoint, the registry and the rollback procedure, use
the [BMAX deployment guide](docs/BMAX_DEPLOYMENT.md#current-local-workers).

### NVIDIA workers

The global registry on the reference host also declares four workers through
OpenCode (`provider: nvidia`, `development` capability only):

| Worker ID | Name | Model |
|---|---|---|
| vivi | Vivi | nemotron-3.5-super-vl-120b-a12b |
| vidia | Vidia | nemotron-3.5-super-vl-120b-a12b |
| vans | Vans | nemotron-3-ultra-550b-a55b |
| vlad | Vlad | nemotron-3-ultra-550b-a55b |

They need the `opencode` command and `NVIDIA_API_KEY` in the environment. Two
workers on the same model never review each other: Vans or Vlad can review Vivi
or Vidia, and the reverse. Before handing work to one of them, the engine
(0.2.28 or later) checks that its model answers, and otherwise picks another
worker. See the engine's
[worker selection guide](https://github.com/yannickameur/ai-dev-orchestrator/blob/main/docs/PROJECT_CONFIG.md#worker-selection).

## Documentation

| Document | Purpose |
|---|---|
| [`ROADMAP.md`](ROADMAP.md) | where the project stands, what's next |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | AIDO Code / engine boundary |
| [`docs/PROJECT_CONTRACT.md`](docs/PROJECT_CONTRACT.md) | manifest, `ROADMAP.md` grammar, resources, AIDO's own worker config |
| [`docs/CLI_SPEC.md`](docs/CLI_SPEC.md) | command/flag reference |
| [`docs/ENGINE_CONTRACT.md`](docs/ENGINE_CONTRACT.md) | the engine API AIDO Code consumes |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | how to work on this project |
| [`CONTRIBUTORS.md`](CONTRIBUTORS.md) | who/what actually built it |

## Contributors

See [`CONTRIBUTORS.md`](CONTRIBUTORS.md) for who/what actually produced
each governed commit (workers `Alice`/`Victor`, never a provider/vendor
name) and the project's own maintainer.