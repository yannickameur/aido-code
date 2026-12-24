"""WI-ONB-02: opted-in launch-preflight readiness checks.

Integration tests in disposable repos: opted-in UI without review
capability/evidence blocks and calls no provider, missing reference
blocks, language mismatch is actionable, a prepared case proceeds with
a fake worker, non-UI project does not require vision, old project
stays compatible. No real provider quota use in tests.
"""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent
from types import SimpleNamespace

import pytest
from orchestrator.engine import RunResult, WorkItemSnapshot, WorkItemStatus
from orchestrator.git_governance import GitGovernanceService
from orchestrator.providers.contracts import QuotaWindow, UnavailabilityReason
from orchestrator.worker_registry import WorkerRegistryError

from aido_code import __main__ as entrypoint
from aido_code import project_init
from aido_code.engine_client import EngineClient
from aido_code.project_command import load_project_command_context
from aido_code.readiness import ReadinessError
from tests.conftest import (
    REGISTRY_TWO_WORKERS, FakeAdapter, ScriptedRalphRunner, UnavailableAdapter,
    commit_action, init_git_repo,
)

READINESS_RECORD = """\
schema_version: 1
language: "fr"
visual_review:
  required: true
  references:
    - resources/mockups/home.png
  manual_reviewer: "Alice <alice@example.invalid>"
  evidence: "Compare committed PNGs against references at all declared scales."
qa:
  - kind: unit_test
    required: true
    timeout: 600
    argv: ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
"""

READINESS_RECORD_NO_VISION = """\
schema_version: 1
language: "en"
visual_review:
  required: false
  references: []
qa:
  - kind: unit_test
    required: true
    timeout: 600
    argv: ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
"""

REGISTRY_DEV_AND_REVIEW = dedent(
    """
    workers:
      - worker_id: alice
        display_name: Alice
        provider: anthropic
        backend: claude_code
        capabilities: [development]
        profiles:
          standard: {quality_tier: STANDARD, model: sonnet}
      - worker_id: bob
        display_name: Bob
        provider: anthropic
        backend: claude_code
        capabilities: [review]
        profiles:
          standard: {quality_tier: STANDARD, model: sonnet}
    """
)

REGISTRY_DEV_ONLY = dedent(
    """
    workers:
      - worker_id: alice
        display_name: Alice
        provider: anthropic
        backend: claude_code
        capabilities: [development]
        profiles:
          standard: {quality_tier: STANDARD, model: sonnet}
    """
)

ROADMAP_APPROVED_WITH_QA = """\
# ROADMAP — RoadmapLab

## Current milestone

Status: APPROVED

### ID

m1

### Objective

Ship the first milestone.

### WorkItems

#### wi-1 — First task

Dependencies: none
Capabilities: development

Acceptance criteria:
- Something is true.

### QA

#### QA-01 — Tests

Kind: unit_test
Required: true
Timeout: 600
Argv: ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
"""


def _manifest() -> str:
    return dedent(
        """
        schema_version: 1

        project:
          id: roadmaplab
          name: RoadmapLab
          workspace: "."

        roadmap: "./ROADMAP.md"

        resources: "./resources"

        initial_prompt: >
          Read ROADMAP.md before doing any work.
        """
    ).lstrip()


def _make_project(
    tmp_path: Path,
    *,
    readiness_content: str | None = None,
    roadmap_text: str = ROADMAP_APPROVED_WITH_QA,
    name: str = "roadmaplab",
) -> Path:
    """Lays out a full AIDO project with everything written before the
    initial git commit (so the engine's git governance sees a clean tree)."""
    project_dir = tmp_path / name
    project_dir.mkdir()
    (project_dir / "resources").mkdir()
    (project_dir / "resources" / "mockups").mkdir(parents=True, exist_ok=True)
    (project_dir / "ROADMAP.md").write_text(roadmap_text, encoding="utf-8")
    (project_dir / "aido.yaml").write_text(_manifest(), encoding="utf-8")
    if readiness_content is not None:
        (project_dir / "resources" / "readiness.yaml").write_text(
            readiness_content, encoding="utf-8",
        )
    # tests/conftest.py's own init_git_repo() writes a pyproject.toml stub
    # before the initial commit so the engine's QA phase has a detectable
    # stack even for a trivial QA command.
    init_git_repo(project_dir)
    return project_dir


def _set_worker_registry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, registry: str) -> None:
    xdg_home = tmp_path / "xdg"
    aido_dir = xdg_home / "aido"
    aido_dir.mkdir(parents=True)
    (aido_dir / "workers.yaml").write_text(registry)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg_home))


def _pin_fake_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "fake-home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))


class TestOldProjectStaysCompatible:
    """No readiness record -> legacy behavior, unchanged exit/output contract."""

    def test_no_readiness_record_validates_legacy(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = _make_project(tmp_path, readiness_content=None)
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_TWO_WORKERS)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        assert entrypoint.main(["validate"]) == 0
        assert capsys.readouterr().out == "VALID\nCurrent milestone: APPROVED\nExecutable.\nDEV budget: 900s, up to 2 x 300s on new progress (ceiling 1500s).\n"

    def test_no_readiness_record_run_reaches_engine(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = _make_project(tmp_path, readiness_content=None)
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_TWO_WORKERS)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        opened = []

        class _StubClient:
            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                return False

            def run(self, on_event=None):
                return RunResult(
                    cycles_run=0, all_terminal=True, reached_max_cycles=False,
                    work_items=(WorkItemSnapshot("wi-1", WorkItemStatus.COMPLETED, None),),
                )

        def _capturing_from_config(config, *, worker_registry, **kwargs):
            opened.append(True)
            assert worker_registry.enabled_workers()
            return _StubClient()

        monkeypatch.setattr(EngineClient, "from_config", _capturing_from_config)
        assert entrypoint.main(["run"]) == 0
        assert opened


class TestOptedInUIBlocksWithoutReviewEvidence:
    """Opted-in UI with visual_review.required but missing dev/review candidates blocks."""

    def test_blocks_and_calls_no_provider(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = _make_project(tmp_path, readiness_content=READINESS_RECORD)
        # Registry has only a development worker -> no distinct review candidate.
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_ONLY)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        never_called = FakeAdapter(available=True)
        original_from_config = EngineClient.from_config

        def _poisoned_from_config(config, *, worker_registry, **kwargs):
            return original_from_config(
                config, worker_registry=worker_registry,
                provider_adapters={"anthropic": never_called},
                subprocess_runner=ScriptedRalphRunner([]),
            )

        monkeypatch.setattr(EngineClient, "from_config", _poisoned_from_config)

        exit_code = entrypoint.main(["run", "--lang", "fr"])
        assert exit_code != 0
        assert never_called.calls == 0  # no provider contact
        err = capsys.readouterr().err
        assert "not ready to launch" in err or "review" in err.lower()


class TestMissingReferenceBlocks:
    """A declared ## Sources reference that does not exist blocks."""

    def test_missing_sources_reference_blocks(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        roadmap_text = ROADMAP_APPROVED_WITH_QA + "\n## Sources\n\n- resources/missing.md\n"
        target = _make_project(tmp_path, readiness_content=READINESS_RECORD, roadmap_text=roadmap_text)
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        assert entrypoint.main(["validate"]) != 0
        assert capsys.readouterr().err.startswith("Error: ")


class TestLanguageMismatchIsActionable:
    """Readiness record language expectation vs effective language mismatch."""

    def test_language_mismatch_blocks_with_remedy(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = _make_project(tmp_path, readiness_content=READINESS_RECORD)  # language: "fr"
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        # Effective language is en (CLI default for non-interactive), record expects fr.
        assert entrypoint.main(["run", "--lang", "en"]) != 0
        err = capsys.readouterr().err
        assert "not ready to launch" in err
        assert "fr" in err and "en" in err

    def test_matching_language_proceeds(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = _make_project(tmp_path, readiness_content=READINESS_RECORD)  # language: "fr"
        (target / "resources" / "mockups" / "home.png").write_bytes(b"\x89PNG fake")
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        original_from_config = EngineClient.from_config
        opened = []

        class _StubClient:
            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                return False

            def run(self, on_event=None):
                return RunResult(
                    cycles_run=0, all_terminal=True, reached_max_cycles=False,
                    work_items=(WorkItemSnapshot("wi-1", WorkItemStatus.COMPLETED, None),),
                )

        def _capturing_from_config(config, *, worker_registry, **kwargs):
            opened.append(True)
            assert worker_registry.enabled_workers()
            return _StubClient()

        monkeypatch.setattr(EngineClient, "from_config", _capturing_from_config)
        # --lang fr matches the record's language expectation
        assert entrypoint.main(["run", "--lang", "fr"]) == 0
        assert opened


class TestPreparedCaseProceedsWithFakeWorker:
    """Everything in order: readiness record valid, QA declared, dev+review workers, language matches."""

    def test_prepared_opted_in_run_proceeds(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = _make_project(tmp_path, readiness_content=READINESS_RECORD)
        (target / "resources" / "mockups" / "home.png").write_bytes(b"\x89PNG fake")
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        opened = []

        class _StubClient:
            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                return False

            def run(self, on_event=None):
                return RunResult(
                    cycles_run=0, all_terminal=True, reached_max_cycles=False,
                    work_items=(WorkItemSnapshot("wi-1", WorkItemStatus.COMPLETED, None),),
                )

        def _capturing_from_config(config, *, worker_registry, **kwargs):
            opened.append(True)
            assert worker_registry.enabled_workers()
            return _StubClient()

        monkeypatch.setattr(EngineClient, "from_config", _capturing_from_config)
        assert entrypoint.main(["run", "--lang", "fr"]) == 0
        assert opened


class TestNonUIProjectDoesNotRequireVision:
    """visual_review.required: false -> no vision check even without manual_reviewer/evidence."""

    def test_non_ui_ready_without_vision(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = _make_project(tmp_path, readiness_content=READINESS_RECORD_NO_VISION)  # language: "en"
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        original_from_config = EngineClient.from_config
        opened = []

        class _StubClient:
            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                return False

            def run(self, on_event=None):
                return RunResult(
                    cycles_run=0, all_terminal=True, reached_max_cycles=False,
                    work_items=(WorkItemSnapshot("wi-1", WorkItemStatus.COMPLETED, None),),
                )

        def _fake_from_config(config, *, worker_registry, **kwargs):
            opened.append(True)
            assert worker_registry.enabled_workers()
            return _StubClient()

        monkeypatch.setattr(EngineClient, "from_config", _fake_from_config)
        assert entrypoint.main(["run"]) == 0
        assert opened


class TestUnknownOrInvalidReadinessSettingsFailClearly:
    """Unknown/invalid opt-in settings never silently default."""

    def test_unknown_field_fails(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = _make_project(tmp_path, readiness_content="schema_version: 1\nbogus_field: true\n")
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_TWO_WORKERS)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        assert entrypoint.main(["validate"]) != 0
        assert "unknown readiness record field" in capsys.readouterr().err

    def test_unsupported_schema_version_fails(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = _make_project(tmp_path, readiness_content="schema_version: 2\n")
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_TWO_WORKERS)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        assert entrypoint.main(["validate"]) != 0
        assert "schema_version" in capsys.readouterr().err

    def test_invalid_language_fails(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = _make_project(
            tmp_path, readiness_content='schema_version: 1\nlanguage: "de"\n'
        )
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_TWO_WORKERS)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        assert entrypoint.main(["validate"]) != 0
        assert "language" in capsys.readouterr().err

    def test_visual_review_required_without_manual_path_fails(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        roadmap_text = ROADMAP_APPROVED_WITH_QA
        target = _make_project(tmp_path, roadmap_text=roadmap_text)
        # visual_review.required: true but no manual_reviewer/evidence
        (target / "resources" / "readiness.yaml").write_text(
            dedent(
                """
                schema_version: 1
                language: "en"
                visual_review:
                  required: true
                  references: []
                qa:
                  - kind: unit_test
                    required: true
                    argv: ["python", "-m", "pytest", "-q"]
                """
            ),
            encoding="utf-8",
        )
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        assert entrypoint.main(["run"]) != 0
        err = capsys.readouterr().err
        assert "manual reviewer" in err.lower() or "evidence" in err.lower()


class TestReadinessModuleUnit:
    """Unit-level checks for the readiness module itself."""

    def test_load_readiness_record_absent_returns_none(self, tmp_path: Path) -> None:
        from aido_code.readiness import load_readiness_record
        assert load_readiness_record(tmp_path / "resources") is None

    def test_evaluate_readiness_no_record_is_noop(self, tmp_path: Path) -> None:
        from aido_code.readiness import evaluate_readiness
        context = SimpleNamespace(
            manifest=SimpleNamespace(resources=tmp_path / "resources"),
            roadmap=SimpleNamespace(milestone=SimpleNamespace(qa_commands=(),)),
            worker_registry=SimpleNamespace(enabled_workers=lambda: ()),
        )
        # Should not raise: no record = legacy project.
        evaluate_readiness(context, None, lang="en")

    def test_readiness_blocker_has_reason_and_remedy(self) -> None:
        from aido_code.readiness import ReadinessBlocker
        blocker = ReadinessBlocker(reason="something is wrong", remedy="fix it")
        assert blocker.reason == "something is wrong"
        assert blocker.remedy == "fix it"


class TestInteractiveWithoutSessionIsGated:
    """The engine-direct interactive /validate and /run honour the opt-in gate."""

    def _blocked_project(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        target = _make_project(tmp_path, readiness_content=READINESS_RECORD)
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_ONLY)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)
        return target

    def test_validate_blocks(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from aido_code import repl

        self._blocked_project(tmp_path, monkeypatch)
        out = repl._run_validate("aido.yaml", lang="fr")
        assert out.startswith("Validation failed: project is not ready to launch")

    def test_run_blocks_before_engine(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from aido_code import repl

        self._blocked_project(tmp_path, monkeypatch)

        def _boom(*a, **k):
            raise AssertionError("engine must not be opened")

        monkeypatch.setattr(EngineClient, "open", _boom)
        out = repl._run_run("aido.yaml", lang="fr")
        assert out.startswith("Error: project is not ready to launch")
