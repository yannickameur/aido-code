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

This checkout targets AIDO Code v0.2.6 and requires
`ai-dev-orchestrator>=0.2.6,<0.2.7`. Until the engine 0.2.6 release is
published, install this checkout with the approved engine commit after the
operator publishes that commit to GitHub:

```bash
python3.14 -m venv .venv
. .venv/bin/activate
pip install https://github.com/yannickameur/ai-dev-orchestrator/archive/27be617b201f65a42df9c883fd259ff595793ee3.tar.gz
pip install .
```

No sibling checkout or manual worker configuration is needed: AIDO Code resolves its own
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
resume, which restores AIDO Code's own frontend state with `aido resume`
or `aido --continue`. Full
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
| kiro | Kiro | Kiro | qwen3-coder-next |

The first eight workers are enabled; Kiro is disabled by default. To opt in, copy the packaged
worker registry to your AIDO user override and set `kiro.enabled: true`. Kiro's model can be
changed through its eight normal worker profiles; the complex profile uses native
`claude-sonnet-4.5`. The engine requires explicit Free account and
no-paid-credit confirmations, a model catalogue, a usage snapshot, and a
conservative credit bound for each model used in routing before a Kiro launch.
For example, add to the project's `aido.yaml`:

```yaml
execution:
  kiro_free_confirmed: true
  kiro_no_paid_credits_confirmed: true
  kiro_model_catalogue:
    - {model_id: qwen3-coder-next, context_window_tokens: 262144, rate_multiplier: 1}
  kiro_credit_bounds:
    - {model_id: qwen3-coder-next, max_credits: 1.0}
  kiro_usage_snapshot: /absolute/path/to/kiro-usage.json
```

Kiro uses standard permissions by default. Local YOLO launch requires both
`permission_mode: unrestricted` and `kiro_trust_all_tools: true` in `execution`.
The engine performs the launch gate and computes credit availability; AIDO displays only its
reported values. See
[`CONTRIBUTORS.md`](CONTRIBUTORS.md) for who actually built AIDO Code
so far.

### BMAX local Qwen opt-in

For the global registry, dedicated Ollama endpoint and rollback procedure,
use the [BMAX deployment guide](docs/BMAX_DEPLOYMENT.md#local-configuration).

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

## Contributors

See [`CONTRIBUTORS.md`](CONTRIBUTORS.md) for who/what actually produced
each governed commit (workers `Alice`/`Victor`, never a provider/vendor
name) and the project's own maintainer.
