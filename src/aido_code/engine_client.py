"""The only orchestrator import the rest of this package is allowed to
use: a thin wrapper around ``orchestrator.engine.OrchestratorEngine``
(see ``docs/ENGINE_CONTRACT.md``).

This module never constructs ``MVPManager``/``WorkerSelector``/
``QuotaManager``/a ``ProviderAdapter`` and never reads a Store/SQLite file
directly; every fact returned here comes straight from
``OrchestratorEngine``'s own typed, frozen snapshots.
"""

from __future__ import annotations

import dataclasses
import inspect
import re
import threading
from importlib.metadata import PackageNotFoundError, requires, version as installed_version
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from orchestrator.engine import UpdateReport

from orchestrator.engine import (
    DEFAULT_MAX_CYCLES,
    EngineConfigError,
    EngineError,
    OrchestratorEngine,
    ProjectSnapshot,
    ProjectStatusSnapshot,
    ProviderSnapshot,
    QuotaWindowSnapshot,
    ResetCreditSnapshot,
    RunResult,
    WorkItemStatus,
    WorkerSnapshot,
)
from orchestrator.project_config import ProjectConfig
from orchestrator.worker_registry import WorkerRegistry

__all__ = [
    "EngineClient",
    "EngineConfigError",
    "EngineCompatibilityError",
    "EngineError",
    "ProjectSnapshot",
    "ProjectStatusSnapshot",
    "ProviderSnapshot",
    "QuotaWindowSnapshot",
    "ResetCreditSnapshot",
    "RunResult",
    "WorkItemStatus",
    "WorkerSnapshot",
]


_REQUIRED_EVENT_FIELDS = (
    "kind", "payload", "work_item_id", "phase", "worker_display_name", "provider", "backend",
    "profile_id", "model", "quality_tier", "reasoning_effort", "commit_sha",
)
_REQUIRED_DIAGNOSTIC_FIELDS = (
    "work_item_id", "phase", "worker_display_name", "provider", "backend", "model", "execution_status",
    "exit_code", "business_verdict", "ralph_termination_reason", "ralph_iterations", "last_output",
    "summary", "next_action", "recovered",
)


_ENGINE_REQUIREMENT = re.compile(r"ai-dev-orchestrator\s*\(?\s*([<>=!~][^;)]*)")


def _engine_range() -> str | None:
    try:
        declared = requires("aido-code") or []
    except PackageNotFoundError:
        return None
    matches = (_ENGINE_REQUIREMENT.match(requirement) for requirement in declared)
    return next((match.group(1).strip() for match in matches if match), None)


def check_updates() -> "UpdateReport":
    """The engine's update facts, told who is asking (installed metadata)."""
    from orchestrator.engine import FrontendInfo

    try:
        version = installed_version("aido-code")
    except PackageNotFoundError:
        version = "unknown"
    return OrchestratorEngine.check_updates(FrontendInfo("aido-code", version, _engine_range()))


class EngineCompatibilityError(EngineError):
    """The installed orchestrator lacks the live-run (P18/P21) public API."""


def _fields(cls: object) -> set[str]:
    return {f.name for f in dataclasses.fields(cls)} if dataclasses.is_dataclass(cls) else set()


def check_live_run_api(engine: object) -> None:
    """Fail closed unless ``engine.run(on_event=...)``, the ``EngineEvent``
    fields and ``RunResult.diagnostics`` (P21) all exist."""
    problems = []
    try:
        has_on_event = "on_event" in inspect.signature(engine.run).parameters  # type: ignore[attr-defined]
    except (TypeError, ValueError, AttributeError):
        has_on_event = False
    if not has_on_event:
        problems.append("OrchestratorEngine.run(on_event=...)")
    from orchestrator import engine_events

    event_cls = getattr(engine_events, "EngineEvent", None)
    missing = [n for n in _REQUIRED_EVENT_FIELDS if n not in _fields(event_cls)]
    if missing:
        problems.append("EngineEvent fields " + ", ".join(missing))
    problems.extend(
        f"RunResult.{n}" for n in ("diagnostics", "check_diagnostics") if n not in _fields(RunResult)
    )
    diag_cls = getattr(engine_events, "FailureDiagnostic", None)
    missing = [n for n in _REQUIRED_DIAGNOSTIC_FIELDS if n not in _fields(diag_cls)]
    if missing:
        problems.append("FailureDiagnostic fields " + ", ".join(missing))
    if problems:
        raise EngineCompatibilityError(
            "installed ai-dev-orchestrator is incompatible with live runs (P21 API required): missing "
            + "; ".join(problems) + ". Upgrade ai-dev-orchestrator."
        )


class EngineClient:
    """Wraps one ``OrchestratorEngine`` for the rest of this package,
    surfacing exactly its ``.validate()``/``.status()``/``.workers()``/
    ``.probe_workers()``/``.run()`` calls. Construct via ``.open()``."""

    def __init__(self, engine: OrchestratorEngine) -> None:
        self._engine = engine

    @classmethod
    def open(
        cls,
        config_path: str,
        *,
        provider_adapters: dict[str, Any] | None = None,
        subprocess_runner: object | None = None,
    ) -> "EngineClient":
        """Same contract as ``OrchestratorEngine.open()``: read-only, eager
        config/worker-registry validation, raises ``EngineConfigError`` on
        any structural problem. ``provider_adapters``/``subprocess_runner``
        are the engine's own test-only seams; production callers never set
        them."""
        engine = OrchestratorEngine.open(
            config_path, provider_adapters=provider_adapters, subprocess_runner=subprocess_runner,
        )
        return cls(engine)

    @classmethod
    def from_config(
        cls,
        config: ProjectConfig,
        *,
        worker_registry: WorkerRegistry,
        provider_adapters: dict[str, Any] | None = None,
        subprocess_runner: object | None = None,
    ) -> "EngineClient":
        """M1.4's own construction path (``docs/PROJECT_CONTRACT.md`` §6):
        an already-built typed engine plan
        (``aido_code.engine_plan.build_engine_plan``) and AIDO's own
        global ``WorkerRegistry``
        (``aido_code.worker_config.load_worker_registry``), injected
        directly into ``OrchestratorEngine``'s own plain constructor —
        never ``.open(config_path)``, since there is no
        ``ProjectConfig``-shaped YAML file anywhere in this product
        path. ``provider_adapters``/``subprocess_runner`` are the same
        test-only seams ``.open()`` accepts; production callers never
        set them."""
        engine = OrchestratorEngine(
            config, worker_registry=worker_registry,
            provider_adapters=provider_adapters, subprocess_runner=subprocess_runner,
        )
        return cls(engine)

    def validate(self) -> ProjectSnapshot:
        return self._engine.validate()

    def status(self) -> ProjectStatusSnapshot:
        return self._engine.status()

    def workers(self) -> tuple[WorkerSnapshot, ...]:
        return self._engine.workers()

    def probe_workers(self) -> tuple[ProviderSnapshot, ...]:
        return self._engine.probe_workers()

    def execution_times(self) -> Any:
        return self._engine.execution_times()

    def run(
        self, *, max_cycles: int = DEFAULT_MAX_CYCLES,
        on_event: Callable[[Any], None] | None = None,
        interrupt: threading.Event | None = None,
    ) -> RunResult:
        """The one run path: ``on_event`` goes straight to
        ``OrchestratorEngine.run(on_event=...)``. Raises
        ``EngineCompatibilityError`` before running if the engine lacks
        the P21 live-run API, or if ``interrupt`` is given and the
        engine's ``run`` cannot accept it (forwarded only when set, so
        the classic path never requires it)."""
        check_live_run_api(self._engine)
        if interrupt is None:
            return self._engine.run(max_cycles=max_cycles, on_event=on_event)
        try:
            has_interrupt = "interrupt" in inspect.signature(self._engine.run).parameters
        except (TypeError, ValueError):
            has_interrupt = False
        if not has_interrupt:
            raise EngineCompatibilityError(
                "installed ai-dev-orchestrator is incompatible with interruptible live runs: "
                "missing OrchestratorEngine.run(interrupt=...). Upgrade ai-dev-orchestrator."
            )
        return self._engine.run(max_cycles=max_cycles, on_event=on_event, interrupt=interrupt)

    def approve_test_change(
        self, work_item_id: str, *, path: str, commit_sha: str, reason: str | None = None, dry_run: bool = False,
    ) -> Any:
        """``OrchestratorEngine.approve_test_change`` (engine >= 0.2.28)."""
        approve = getattr(self._engine, "approve_test_change", None)
        if approve is None:
            raise EngineCompatibilityError(
                "installed ai-dev-orchestrator cannot approve a protected test change. Upgrade ai-dev-orchestrator."
            )
        return approve(work_item_id, path=path, commit_sha=commit_sha, reason=reason, dry_run=dry_run)

    def reopen_work_item(self, work_item_id: str, *, reason: str) -> Any:
        return self._engine.reopen_work_item(work_item_id, reason=reason)

    def reconcile_delivery(
        self, work_item_id: str, *, reason: str | None = None, dry_run: bool = False,
        requalify_with_merged_checks: bool = False,
    ) -> Any:
        """``OrchestratorEngine.reconcile_delivery`` (engine >= 0.2.21)."""
        reconcile = getattr(self._engine, "reconcile_delivery", None)
        if reconcile is None:
            raise EngineCompatibilityError(
                "installed ai-dev-orchestrator has no delivery reconciliation. Upgrade ai-dev-orchestrator."
            )
        return reconcile(
            work_item_id, reason=reason, dry_run=dry_run,
            requalify_with_merged_checks=requalify_with_merged_checks,
        )

    def cancel_work_item(
        self, work_item_id: str, *, reason: str | None = None, dry_run: bool = False,
    ) -> Any:
        """``OrchestratorEngine.cancel_work_item`` (engine >= 0.2.22)."""
        cancel = getattr(self._engine, "cancel_work_item", None)
        if cancel is None:
            raise EngineCompatibilityError(
                "installed ai-dev-orchestrator cannot cancel a WorkItem. Upgrade ai-dev-orchestrator."
            )
        return cancel(work_item_id, reason=reason, dry_run=dry_run)

    def _campaign_api(self, name: str) -> Any:
        method = getattr(self._engine, name, None)
        if method is None:
            raise EngineCompatibilityError(
                "installed ai-dev-orchestrator has no test campaigns. Upgrade ai-dev-orchestrator."
            )
        return method

    def run_campaign(
        self, stage: str, *, rerun: bool = False, on_event: Callable[[Any], None] | None = None,
    ) -> Any:
        """``OrchestratorEngine.run_campaign`` (engine >= 0.2.24)."""
        return self._campaign_api("run_campaign")(stage, rerun=rerun, on_event=on_event)

    def campaign_status(self) -> tuple[Any, ...]:
        """``OrchestratorEngine.campaign_status`` (engine >= 0.2.24), read-only."""
        return self._campaign_api("campaign_status")()

    def release(self, *, rerun: bool = False, on_event: Callable[[Any], None] | None = None) -> Any:
        """``OrchestratorEngine.release`` (engine >= 0.2.24): a gate, never a publication."""
        return self._campaign_api("release")(rerun=rerun, on_event=on_event)

    def close(self) -> None:
        self._engine.close()

    def __enter__(self) -> "EngineClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
