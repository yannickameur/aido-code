# Engine contract

**TL;DR: AIDO Code imports one public facade:
`orchestrator.engine.OrchestratorEngine`.**

This is the exact public surface AIDO Code is built against, from the
`ai-dev-orchestrator` package. This document mirrors that
module's own docstrings; if the two ever disagree, the orchestrator's
source is authoritative and this file is stale and needs updating.

A Python API, not a subprocess/RPC boundary: AIDO Code imports
`orchestrator.engine` directly. Nothing here is called over a socket or
a CLI subprocess.

## Construction

```python
from orchestrator.engine import OrchestratorEngine

engine = OrchestratorEngine.open("path/to/aido.yaml")
```

`.open()` loads and validates `aido.yaml` eagerly. It is read-only: no
`state_dir`, no SQLite file, no provider call. It raises
`EngineConfigError` for any structural problem, never a bare
`ProjectConfigError`/`WorkerRegistryError` (orchestrator-internal types
AIDO Code must never import). This `config_path` shape is the engine's
own legacy, file-based path — **AIDO
Code's own product path never uses it** (see below).

### `worker_registry=` injection — the path AIDO Code uses

Since the engine's own P13.5, `workers:` is optional in a
legacy `aido.yaml`, and both the constructor and `.open()` accept an
already-built `orchestrator.worker_registry.WorkerRegistry` directly:

```python
from orchestrator.project_config import ProjectConfig
from orchestrator.worker_registry import WorkerRegistry

config: ProjectConfig = ...      # AIDO Code's own typed plan (docs/PROJECT_CONTRACT.md §6)
registry: WorkerRegistry = ...   # AIDO Code's own global worker configuration (§4)

engine = OrchestratorEngine(config, worker_registry=registry)
```

`config` here is a `ProjectConfig` built through its own **plain Python
constructor** (`ProjectIdentity`/`ExecutionConfig`/`GitConfig`/
`MVPConfig`/`WorkItemConfig`/`ValidationCommand`, all exported from
`orchestrator.project_config`/`orchestrator.validation` unchanged) —
never `ProjectConfig.load(path)` (there is no `ProjectConfig`-shaped
YAML file in the product path), and never a second, parallel
"engine plan" type (REUSE FIRST). `config.workers_registry_path` stays
`None`; `WorkerSelector` remains the engine's own, sole owner of *which*
worker is picked — this seam only supplies *what's available*, from
whatever source AIDO Code resolved it (its own global config, §4),
never a caller-side selection decision. `.open(config_path,
worker_registry=...)` accepts the same keyword for the legacy,
file-based construction path too, but the product path never uses `.open()` at all.

## Methods

| Method | Returns | Side effect |
|---|---|---|
| `.validate()` | `ProjectSnapshot` | none |
| `.workers()` | `tuple[WorkerSnapshot, ...]` | none, never a provider probe |
| `.probe_workers()` | `tuple[ProviderSnapshot, ...]` | a real, explicit provider probe (network/CLI), no SQLite |
| `.status()` | `ProjectStatusSnapshot` | none, strictly read-only, matches `aido status` |
| `.reconcile_delivery(work_item_id, reason=None, dry_run=False, requalify_with_merged_checks=False)` | `DeliveryReconciliation` | `dry_run`: none. Otherwise SQLite and one local tag; `requalify_with_merged_checks` also runs the configured QA commands. No provider, no worker, no branch change |
| `.cancel_work_item(work_item_id, reason=None, dry_run=False)` | `WorkItemCancellation` | `dry_run`: none. Otherwise SQLite only. No provider, no worker, no Git change |
| `.reopen_work_item(work_item_id, reason=...)` | `WorkItemSnapshot` | SQLite only: a `failed` WorkItem, or one left `running` by a refused execution, becomes resumable. No provider, no worker, no Git change |
| `.approve_test_change(work_item_id, path=..., commit_sha=..., reason=None, dry_run=False)` | `ProtectedChangeApproval` | (engine >= 0.2.28) `dry_run`: none. Otherwise SQLite only. No provider, no worker, no Git change |
| `.run(max_cycles=50, on_event=None, interrupt=None)` | `RunResult` | writes SQLite and Git and runs real provider executions; optional synchronous live events; setting the optional `threading.Event` interrupts like Ctrl+C from another thread (raises `KeyboardInterrupt`). `RunResult.post_merge` reports the smoke campaign of the last merge, when configured. (engine >= 0.2.25) `RunResult.check_diagnostics` names each QA command that did not pass with the end of its output, and `recovered` marks a check or a development stop overcome later in the same call |
| `.run_campaign(stage, rerun=False, on_event=None)` | `CampaignReport` | (engine >= 0.2.24) runs the configured `post_merge`/`release` commands and records results. No provider, no worker, no Git change |
| `.campaign_status()` | `tuple[CampaignReport, ...]` | none, strictly read-only: recorded evidence for the checked-out commit |
| `.release(rerun=False, on_event=None)` | `ReleaseSnapshot` | release gate: runs the complete campaign once WorkItems are closed, records the attempt, marks the milestone released on PASS. No tag, push or publication |
| `.execution_times()` | `ExecutionTimeSnapshot` | none, strictly read-only: AI execution time per provider for the current MVP (DEV A/B/FIX, every attempt) |
| `.close()` | `None` | none, a documented no-op (no persistent connection is ever held) |
| `OrchestratorEngine.check_updates(frontend=None)` | `UpdateReport` | (engine >= 0.2.25) static, needs no project. Read-only requests to GitHub Releases, the local Ollama and its registry, bounded to a few seconds, cached 24 h in the engine state directory; never raises for a network error, downloads nothing. `frontend=FrontendInfo(name, version, engine_range)` adds the caller's own release and lets a newer engine outside its range read `incompatible` |

`OrchestratorEngine` also supports `with OrchestratorEngine.open(...)
as engine:` for symmetry, even though `.close()` does nothing today.

### AIDO Code's own `EngineClient` wrapper

`aido_code.engine_client.EngineClient` is the only place the rest of
this package is allowed to import `orchestrator.engine` from. It is a
thin, 1:1 wrapper: `.validate()`/`.status()`/`.workers()`/
`.probe_workers()`/`.run()`/`.close()` on `EngineClient` each delegate
directly to the identically-named method above, with no local
provider/quota/network logic, extra caching, or fabricated data of its
own. `EngineClient.probe_workers()` is the only thing `/status --probe`
and `/workers --probe` (see `docs/CLI_SPEC.md`) ever call to reach
`OrchestratorEngine.probe_workers()`.

The product path extends `EngineClient`'s own construction to accept
the already-built `ProjectConfig`/`WorkerRegistry` pair (the
`worker_registry=` injection above) alongside its existing
`provider_adapters`/`subprocess_runner` test seams — still a thin,
1:1 wrapper, never local orchestration logic.

### `.run()` is also resume

There is no separate "resume" call at the engine level. Calling
`.run()` again against the same `aido.yaml` reopens the same persisted
state and continues via the engine's own `WAITING`/`RECOVERY_REQUIRED`
handling. AIDO Code's own session resume is a different, UX-level
concept; see `ARCHITECTURE.md`.

## Errors

- `EngineConfigError` (subclass of `EngineError`): invalid `aido.yaml`,
  invalid/unreadable worker registry, or a configured provider that
  could not be resolved (e.g. an enabled worker whose provider has no
  usable adapter or credentials).
- `EngineError`: a runtime composition failure surfaced by `.run()`
  (e.g. a persisted-state/config conflict).

AIDO Code must catch these two types at its own boundary and render a
clean message. It must never let a raw orchestrator traceback reach
the terminal UI unhandled.

## Snapshot types (all `@dataclass(frozen=True, slots=True)`)

Every field is a plain `str`/`int`/`bool`/`tuple`/nested-snapshot
value, JSON-serializable by construction, safe for `json`/`stream-json`
output with no adapter layer needed. AIDO Code never receives a
live Store, SQLite connection, or any dataclass from
`orchestrator.project_state`/`orchestrator.execution_store`/
`orchestrator.wait` directly.

- **`ProjectSnapshot`**: `project_id`, `name`, `workspace`,
  `state_dir`, `mvp_id`, `work_item_count`, `qa_command_count`,
  `enabled_worker_count`, `providers`, `permission_mode`,
  `base_branch`.
- **`WorkerSnapshot`**: `worker_id`, `display_name`, `enabled`,
  `provider`, `backend`, `capabilities`, `priority`,
  `default_profile_id`, `model`.
- **`ProviderSnapshot`**: `provider`, `available`, `reason`
  (`"available"`, an `UnavailabilityReason` value, or
  `"probe_error: ..."`, never fabricated), `reset_at` (ISO timestamps,
  possibly empty), `quota_windows` (`tuple[QuotaWindowSnapshot, ...]`,
  possibly empty), `reset_credits` (`tuple[ResetCreditSnapshot, ...]`,
  possibly empty). The latter two are what `/status --probe`
  and `/workers --probe` render; `EngineClient` re-exports
  both nested types unchanged, with no provider-specific logic of
  its own.
- **`QuotaWindowSnapshot`**: `window_type`, `utilization` (`float |
  None`, a 0-1 fraction, never fabricated when unknown), `remaining`
  (`float | None`, also 0-1), `reset_at` (`str | None`, ISO
  timestamp), `source`.
- **`ResetCreditSnapshot`**: `title`, `status`, `available_count`
  (`int | None`, never fabricated when unknown). Purely descriptive —
  this contract never consumes or proposes consuming a reset credit.
- **`ExecutionSnapshot`**: `execution_id`, `worker_id`,
  `worker_display_name` (`str | None`, the worker's `display_name`
  resolved from the *current* worker registry — `None` if that
  `worker_id` no longer exists there or the registry cannot be loaded,
  never fabricated/guessed),
  `provider`, `status`, `permission_mode`, `started_at`, `finished_at`.
- **`WaitSnapshot`**: `wait_id`, `phase`, `eligible_at`, `providers`.
- **`WorkItemSnapshot`**: `work_item_id`, `status`, `blocked_reason`,
  `last_execution` (`ExecutionSnapshot | None`), `wait`
  (`WaitSnapshot | None`).
- **`MVPStatusSnapshot`**: `mvp_id`, `status` (`None` when the MVP is
  configured but never actually created yet).
- **`ProjectStatusSnapshot`**: `initialized`, `project_id`,
  `project_name`, `mvp` (`MVPStatusSnapshot | None`), `work_items`
  (`tuple[WorkItemSnapshot, ...]`).
- **`EngineEvent`**: `kind` — either the original coarse
  `"work_item.<status>"` (still the only thing `RunResult.events` ever
  contains) or, delivered live via `on_event` only, a finer
  `"dev_a.<status>"`/`"dev_b.<status>"`/`"dev_fix.<status>"`/
  `"qa.<status>"`/`"git.<status>"`/`"run.<status>"` value, or
  `"execution.output"`/`"execution.output_truncated"`/
  `"execution.heartbeat"` — plus
  `timestamp`, `project_id`, `mvp_id`, `work_item_id`, `payload` (a
  plain `dict`), and optional metadata (`None` when genuinely unknown,
  never fabricated/guessed from `worker_id`): `execution_id`, `phase`,
  `status`, `worker_id`, `worker_display_name`, `provider`, `backend`,
  `profile_id`, `model`, `quality_tier`, `reasoning_effort`,
  `commit_sha`. See "Events" in `ARCHITECTURE.md`.
- **`RunResult`**: `cycles_run`, `all_terminal`, `reached_max_cycles`,
  `work_items` (`tuple[WorkItemSnapshot, ...]`), `events`
  (`tuple[EngineEvent, ...]`) — still the coarse per-WorkItem tuple,
  regardless of whether `on_event` is used — and `diagnostics`
  (`tuple[FailureDiagnostic, ...]`) for failures in the current run.

## Live events and graceful interruption

- `OrchestratorEngine.run(*, max_cycles=..., on_event=None)` — an
  optional `on_event: Callable[[EngineEvent], None]` callback, called
  synchronously in the same thread, once per real live progress fact,
  in the exact order those facts occur, never batched/reordered/from a
  separate thread. An exception raised by the transition callback itself
  propagates immediately to `.run()`'s own caller, never swallowed.
- Graceful interruption: a `Ctrl+C`/`asyncio.CancelledError` during
  `.run()` is now handled explicitly inside the engine (POSIX
  process-group cleanup for Ralph and QA subprocess trees; no orphaned
  OS processes). `RecoveryCoordinator` was **extended** (never a second
  recovery mechanism) to also reconcile an interrupted/orphaned QA run
  (via the engine's own existing `QARunStore`), not just an interrupted
  DEV execution as before — the next `.run()` call resumes exactly
  where it left off (QA-only resume when DEV already succeeded; DEV is
  never replayed).

## Live worker output and failed-run diagnostics

`OrchestratorEngine.run(*, max_cycles=50, on_event=None)` has the callback and `RunResult.diagnostics` is a tuple of
`FailureDiagnostic`. The public `EngineEvent` payloads are exactly:

- `execution.output`: `stream` (`stdout` or `stderr`), `text` (observed output).
- `execution.output_truncated`: `reason`, `delivered_events`, `delivered_chars`.
- `execution.heartbeat`: `elapsed_seconds` (time elapsed, not claimed activity).

`FailureDiagnostic` fields, in the loaded engine: `work_item_id`,
`phase`, `execution_id`, `worker_id`, `worker_display_name`, `provider`,
`backend`, `profile_id`, `model`, `execution_status`, `exit_code`,
`business_verdict`, `ralph_termination_reason`, `ralph_iterations`,
`last_output`, `last_output_stream`, `summary`, `next_action`,
`output_delivery_failures`, `last_output_delivery_error`. Unknown facts
remain `None`; a missing business verdict is reported as `absent`, not
inferred from an exit code. No other field is assumed by the product.

**AIDO Code consumption delivered through the governed flow**:
`EngineClient.run()` forwards `on_event`, `LiveRunRenderer` renders the
public events, and `run_interruptibly` shares CLI/REPL Ctrl+C handling.
A loaded engine missing the checked API fails closed.

## Packaging

AIDO Code depends on the engine release `ai-dev-orchestrator>=0.2.28,<0.3`;
`pyproject.toml` holds the current floor. Publish the engine first: the CI
installs its released wheel.

## What this contract does not give AIDO Code (yet)

- A public `.init()` method. This contract's methods today are exactly
  `.validate()`/`.status()`/`.workers()`/`.probe_workers()`/`.run()`/
  `.execution_times()`/`.close()` — there is no engine-level equivalent of the
  orchestrator's own `aido init`. This turned out not to block the
  `aido` command cutover: `aido init` is entirely AIDO Code's
  own logic (`aido_code.project_init`), never a call into the engine —
  see `ROADMAP.md`. AIDO Code must still never import
  `orchestrator.cli`'s private helpers to work around this gap.
- Push/streaming updates over a socket/RPC boundary. `.run()` remains a
  single blocking Python call with an optional in-process `on_event`
  callback. The product uses that callback during a run and fresh `.status()`
  snapshots while idle; it adds no polling loop.

None of these are invented here. They are real, still-open
orchestrator-side gaps; AIDO Code must never work around them by
reaching past this contract (parsing stdout/Git/SQLite, guessing a
value).