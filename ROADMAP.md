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
| 0.2.15 | 0.2.24 | QA `Stage:`, `aido campaign`, `aido release` | Published (GitHub Release) |
| 0.2.16 | 0.2.25, 0.2.26 | Cause of a failed or cut check, `version --check` and start-up update notice, screen WorkItem template | Published (GitHub Release) |
| 0.2.17 | 0.2.27 | Requires the engine that always closes worker stdin, so Codex never waits at start-up | Published (GitHub Release) |
| 0.2.18 | 0.2.28 | `aido reopen` and `aido approve-test-change`; a resumed review always starts on the WorkItem's branch; an NVIDIA model must answer before it gets work | Published (GitHub Release) |

CI installs the engine wheel from its GitHub Release: the engine release a
version requires has to exist before that AIDO Code version is pushed.

`aido reconcile` and `aido cancel` stay the supported way back to a
consistent state after a manual unblock.

## Current milestone

Status: DRAFT

### ID

phase-metrics-frontend

### Objective

P2, frontend half of the engine lot `phase-metrics`: show per WorkItem the elapsed time of each phase the engine reports. Depends on an engine release that contains `phase-metrics` and on this repository requiring it. DRAFT until the operator approves; flipping this line to APPROVED is the activation.

### Acceptance criteria

- Durations come only from a public engine snapshot, sanitized for the terminal; a value the engine does not provide reads as unknown.
- AIDO Code reads no engine store, decides nothing and keeps the same exit codes.

### WorkItems

#### WI-PHASE-02 — Render the per-phase durations

Dependencies: none
Capabilities: development

Acceptance criteria:

- Require the engine release that exposes the snapshot in `pyproject.toml` before using it.
- Offline tests with a simulated engine, including a missing value, in both languages.

### QA

#### QA-FRONTEND — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- Any engine change, monetary cost and any automatic decision.

## Next proposed lot — M6 Doctor

Status: DRAFT (not executable).

Implement `aido doctor` as a read-only diagnostic command using the engine's
public health report. The initial local mode must not contact a provider or
run a model. Optional `--probe` (provider checks and one ping per
configured model, announced first) and `--project` only request engine checks;
unavailable facts remain UNKNOWN.

- WI-DOC-03: implement CLI rendering and exit codes after the engine publishes
  its WI-DOC-01 and WI-DOC-02 health API.
- Required QA: full offline frontend suite on Python 3.14 and simulated engine
  cases for unavailable providers, absent projects, incomplete config, partial
  probe failures, and output in French and English.
- Scope and acceptance criteria: [engine Doctor specification](https://github.com/yannickameur/ai-dev-orchestrator/blob/main/docs/DOCTOR_SPEC.md).

This proposal does not activate or replace the current `phase-metrics-frontend`
milestone. Operator approval and a compatible published engine are required
before implementation.

## Future work

### With other engine lots

- `quota-failover` (engine 0.2.25): render `provider.quota_refused` (excluded
  provider and known reset) and `execution.cleanup` in the simplified view; the
  detailed view already shows them as generic events.

### Beyond that

- Structured output (`text`/`json`/`stream-json`) is already described as implemented in `docs/CLI_SPEC.md`; no new milestone is needed for the existing interface.
- M6 — `aido doctor`: prepared as a DRAFT proposed lot above, not implemented.
- M9+: only per real, demonstrated need: `À VOTER`.
