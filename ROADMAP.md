# ROADMAP — AIDO Code

AIDO Code is the interactive terminal frontend (`aido`) for AI Dev
Orchestrator: the terminal UI, commands and routing that drive governed
project execution in the engine. Orchestration, worker selection, QA and
Git decisions belong to the engine; AIDO Code only renders public engine
facts. See `README.md` for usage and `ARCHITECTURE.md` for the boundary
it never crosses. Git history and tags keep the past.

Only `## Current milestone` is an executable contract; every other section
is plan. Lot priorities and engine lots are in the
[engine roadmap](https://github.com/yannickameur/ai-dev-orchestrator/blob/main/ROADMAP.md).

## Release state

| AIDO Code | Engine | Content | State |
|---|---|---|---|
| 0.2.13 | 0.2.22 | `aido reconcile` (0.2.12), `aido cancel` (0.2.13) | Published (GitHub Release) |
| 0.2.14 | 0.2.23 | Per-project DEV budget, shown by `validate` and live runs | On local `main`, not pushed or published |
| 0.2.15 | 0.2.24 | QA `Stage:`, `aido campaign`, `aido release` | On local `main`, not pushed or published |

CI installs the engine wheel from its GitHub Release: the engine 0.2.24
release has to exist before AIDO Code 0.2.15 is pushed.

`aido reconcile` and `aido cancel` stay the supported way back to a
consistent state after a manual unblock.

## Current milestone

Status: DRAFT

### ID

run-diagnostics-frontend

### Objective

P0, frontend half of the engine lot `qa-evidence`. An operator reads why a check failed or was cut, without replaying it, and can tell a recovered stop from an open failure. Depends on an engine release that contains `qa-evidence` and on this repository requiring it. DRAFT until the operator approves; flipping this line to APPROVED is the activation.

### Acceptance criteria

- A failed, errored or timed-out check shows its command id, status, duration, exit code and the bounded end of its output, in run and campaign output, sanitized for the terminal.
- A stop that the engine reports as recovered is shown as interrupted then resumed, never as a failure of the run.
- AIDO Code reads no engine store, decides nothing and keeps the same exit codes.

### WorkItems

#### WI-DIAG-01 — Render the cause of a failed or cut check

Dependencies: none
Capabilities: development

Acceptance criteria:

- Require the engine release that exposes these facts in `pyproject.toml` before using them.
- Offline tests with a simulated engine for `failed`, `error`, `timeout`, empty output, control sequences, a recovered stop and an open failure, in both languages and in line and TUI rendering.

### QA

#### QA-FRONTEND — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- Any engine change, any new log or evidence store, the Updates cycle.

## Next milestone — Updates (updates-frontend)

Status: DRAFT

### ID

updates-frontend

### Objective

Show the update facts the engine verifies, at interactive start-up and through `aido version --check`. AIDO Code never opens a network connection for this, never updates anything and decides nothing: it presents what the engine's `check_updates()` returns. Specification and data contract: `docs/UPDATES_CYCLE.md` in the engine repository. Depends on an engine release that contains `check_updates()` (engine WI-UPD-04) and on this repository requiring it. DRAFT until the operator approves and that engine release is published; flipping this line to APPROVED is the activation.

### Acceptance criteria

- At interactive start-up a daemon thread calls `check_updates()` and the terminal never waits for it. Nothing is printed under `aido -p`, with non-TTY input or output, or for any non-interactive command.
- One line per version, only for UPDATE_AVAILABLE and INCOMPATIBLE, shown at most once per version and cache period. A changed Ollama digest reads as a detected change, never as an available update.
- `aido version --check` and `/version --check` list every item with its provenance and the reason for UNKNOWN. Plain `version` stays offline as today.
- Historical state and delivery evidence are never rewritten. Existing independent review, SHA-bound QA, Git governance, permissions and routing are unchanged.

### WorkItems

#### WI-UPD-05 — Update notifications and the --check command

Dependencies: none
Capabilities: development

Acceptance criteria:

- Require the engine release that contains `check_updates()` in `pyproject.toml` before using it. Call it on a daemon thread at interactive start-up. A slow or failing engine call never delays or breaks start-up and prints nothing.
- Pass the engine this frontend's own name, version and engine range, read from its installed metadata. Never import engine private helpers and never read engine stores.
- Render the four states. A line only for UPDATE_AVAILABLE and INCOMPATIBLE, once per version and cache period. Digest changes use the wording "modification détectée". Honour the engine opt-out.
- Extend `aido version` and `/version` with `--check`, listing every item with source and reason. Without `--check` the commands stay offline and unchanged.
- Offline tests with a simulated engine for TTY and non-TTY, `-p`, opt-out, engine errors and the four states, plus `--check` with and without a result. No network and no provider call in tests.

### QA

#### QA-UPD-FRONTEND — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- Any network access from AIDO Code, any automatic update or installation.
- The engine side (WI-UPD-01 to 04), the doctor command and cloud checks.

## Future work

### With other engine lots

- `quota-failover`: render the engine event naming the excluded provider and
  its known reset.
- `ui-acceptance` (documentation only, P1): the project creation guide asks a
  UI WorkItem to list its approved references and to require DEV B to open them
  and give a verdict per screen. `Instruction scope: frontend` loads the guides,
  not the mock-ups.
- `phase-metrics` (P2): render elapsed time and consumption per phase.

### Beyond Updates

- M5 — Structured output (`text`/`json`/`stream-json`, built directly from `OrchestratorEngine` snapshot dataclasses): `À VOTER`.
- M6 — `aido doctor` (read-only diagnostics): `À VOTER`.
- M9+: only per real, demonstrated need: `À VOTER`.
