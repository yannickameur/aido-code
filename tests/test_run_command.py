"""WI-M1.4-07B: ``aido-code run`` integration + ``Status: APPROVED`` gate
(``aido_code.__main__._project_command("run")``). See ``docs/
PROJECT_CONTRACT.md`` §7 and ``ROADMAP.md`` WI-M1.4-07.

``run`` shares the exact ``aido_code.project_command.
load_project_command_context`` path WI-M1.4-07A extracted (manifest ->
ROADMAP.md -> resources -> AIDO WorkerRegistry) — this file proves the
command built on top of it: a ``DRAFT`` milestone is refused before any
engine/provider construction; an ``APPROVED`` milestone reaches a real
``OrchestratorEngine.run()`` WorkItem Flow cycle, injected via the same
``worker_registry=`` seam WI-M1.4-05 established.

Offline only, exactly this repository's own established convention
(``tests/conftest.py``'s ``FakeAdapter``/``NeverCalledAdapter``/
``ScriptedRalphRunner``, per ``CONTRIBUTING.md``): never a real Claude/
Codex/Vibe provider, never a real Ralph subprocess. ``HOME`` is pinned to
a fixed, empty ``tmp_path`` directory so the real engine call in
``TestApprovedRunReachesEngine`` never touches this machine's actual
``~/.local/state/ai-dev-orchestrator`` persisted state.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from textwrap import dedent
from threading import Event
from types import SimpleNamespace

import pytest

from orchestrator.engine import RunResult, WorkItemSnapshot

from aido_code import __main__ as entrypoint
from aido_code.engine_client import EngineClient
from tests.conftest import REGISTRY_TWO_WORKERS, FakeAdapter, ScriptedRalphRunner, commit_action, init_git_repo


def _roadmap_text(*, status: str) -> str:
    return dedent(
        f"""
        # ROADMAP — RoadmapLab

        ## Current milestone

        Status: {status}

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
        Timeout: 300
        Argv: ["{sys.executable}", "-c", "pass"]
        """
    ).lstrip()


def _make_project(tmp_path: Path, *, status: str) -> Path:
    """Lays out a full AIDO project (``aido.yaml`` + ``ROADMAP.md``, a
    real Git repo) directly under ``tmp_path`` — returns the project
    directory (the ``aido-code run`` CLI reads ``./aido.yaml`` from the
    current directory, like every other project command)."""
    project_dir = tmp_path / "roadmaplab"
    project_dir.mkdir()
    (project_dir / "resources").mkdir()
    (project_dir / "ROADMAP.md").write_text(_roadmap_text(status=status))
    (project_dir / "aido.yaml").write_text(
        dedent(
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
        )
    )
    # tests/conftest.py's own init_git_repo() also writes a pyproject.toml
    # stub before the initial commit: the real OrchestratorEngine's
    # internal QA phase needs a detectable stack even for a trivial,
    # already-passing QA command, or it fails closed at the
    # infrastructure/execution level (QARunStatus.FAILED) rather than
    # ever reaching the QA command itself.
    init_git_repo(project_dir)
    return project_dir


def _set_worker_registry_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    xdg_home = tmp_path / "xdg"
    aido_dir = xdg_home / "aido"
    aido_dir.mkdir(parents=True)
    (aido_dir / "workers.yaml").write_text(REGISTRY_TWO_WORKERS)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg_home))


def _pin_fake_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "fake-home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))


class TestDraftRunRefusesCleanly:
    @pytest.mark.parametrize("args", [["run"], ["-p", "continue le projet"]])
    def test_draft_run_exits_nonzero_without_touching_engine_or_provider(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
        args: list[str],
    ) -> None:
        target = _make_project(tmp_path, status="DRAFT")
        _set_worker_registry_override(tmp_path, monkeypatch)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)
        monkeypatch.setattr(
            entrypoint, "build_engine_plan",
            lambda *a, **k: pytest.fail("DRAFT run built an engine plan"),
        )
        monkeypatch.setattr(
            entrypoint.EngineClient, "from_config",
            lambda *a, **k: pytest.fail("DRAFT run constructed an engine"),
        )

        exit_code = entrypoint.main(args)

        assert exit_code == 1
        out, err = capsys.readouterr()
        assert not out
        assert "DRAFT" in err
        assert "Not executable" in err

    def test_draft_run_never_reaches_a_provider_probe(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = _make_project(tmp_path, status="DRAFT")
        _set_worker_registry_override(tmp_path, monkeypatch)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        never_called = FakeAdapter(available=True)
        original_from_config = EngineClient.from_config

        def _poisoned_from_config(config, *, worker_registry, **kwargs):
            return original_from_config(
                config, worker_registry=worker_registry, provider_adapters={"anthropic": never_called},
                subprocess_runner=ScriptedRalphRunner([]),
            )

        monkeypatch.setattr(entrypoint.EngineClient, "from_config", _poisoned_from_config)

        assert entrypoint.main(["run"]) != 0
        assert never_called.calls == 0


class TestApprovedRunReachesEngine:
    @pytest.mark.parametrize(("args", "interrupt_first"), [
        (["run"], False),
        (["-p", "continue le projet"], True),
    ])
    def test_approved_run_drives_a_real_workitem_to_completed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
        args: list[str], interrupt_first: bool,
    ) -> None:
        target = _make_project(tmp_path, status="APPROVED")
        _set_worker_registry_override(tmp_path, monkeypatch)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        runner = ScriptedRalphRunner(
            [
                {"topic": "work.completed", "mutate": commit_action("feature.py", "x = 1\n", "DEV A")},
                {"topic": "work.completed"},
            ]
        )

        original_from_config = EngineClient.from_config
        original_run = EngineClient.run
        opened = []
        runs = []
        interrupt = Event()

        async def interrupting_runner(args, cwd, timeout):
            interrupt.set()
            await asyncio.sleep(5)
            pytest.fail("the interrupted worker was not cancelled")

        def _fake_from_config(config, *, worker_registry, **kwargs):
            assert worker_registry is not None
            assert worker_registry.enabled_workers()
            opened.append((config.project.id, config.mvp.id, tuple(item.id for item in config.work_items)))
            first = interrupt_first and len(opened) == 1
            return original_from_config(
                config, worker_registry=worker_registry,
                provider_adapters={"anthropic": FakeAdapter(available=True)},
                subprocess_runner=interrupting_runner if first else runner,
            )

        def count_run(client, **kwargs):
            runs.append(client)
            if interrupt_first and len(runs) == 1:
                return original_run(client, interrupt=interrupt, **kwargs)
            return original_run(client, **kwargs)

        monkeypatch.setattr(entrypoint.EngineClient, "from_config", _fake_from_config)
        monkeypatch.setattr(entrypoint.EngineClient, "run", count_run)

        if interrupt_first:
            assert entrypoint.main(args) == 130
            out, err = capsys.readouterr()
            assert not out
            assert "[run.interrupted]" in err
            assert len(opened) == len(runs) == 1

        exit_code = entrypoint.main(args)

        assert exit_code == 0
        out, err = capsys.readouterr()
        assert "all_terminal: True" in out
        assert "wi-1: completed" in out
        progress = "[work_item.completed] wi-1"
        assert progress in (err if args[0] == "-p" else out)
        assert progress not in (out if args[0] == "-p" else err)
        assert len(runner.calls) == 2
        expected_runs = 2 if interrupt_first else 1
        assert len(opened) == len(runs) == expected_runs

        assert entrypoint.main(args) == 0
        resumed = capsys.readouterr().out
        assert "wi-1: completed" in resumed
        assert len(runner.calls) == 2
        assert len(opened) == len(runs) == expected_runs + 1
        assert set(opened) == {("roadmaplab", "m1", ("wi-1",))}
        assert len(set(runs)) == expected_runs + 1

    def test_approved_run_passes_the_typed_plan_and_injected_registry_to_from_config(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        target = _make_project(tmp_path, status="APPROVED")
        _set_worker_registry_override(tmp_path, monkeypatch)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        captured: dict[str, object] = {}

        class _StubClient:
            def __enter__(self) -> "_StubClient":
                return self

            def __exit__(self, *exc_info: object) -> bool:
                return False

            def run(self, on_event=None):
                return RunResult(cycles_run=0, all_terminal=True, reached_max_cycles=False, work_items=())

        def _capturing_from_config(config, *, worker_registry, **kwargs):
            captured["config"] = config
            captured["worker_registry"] = worker_registry
            return _StubClient()

        monkeypatch.setattr(entrypoint.EngineClient, "from_config", _capturing_from_config)

        assert entrypoint.main(["run"]) == 0
        assert captured["config"].project.id == "roadmaplab"
        assert captured["config"].mvp.id == "m1"
        assert captured["config"].work_items[0].id == "wi-1"
        assert captured["worker_registry"].enabled_workers()


@pytest.mark.parametrize("outcome", ["return", "error", "interrupt"])
def test_prompt_run_isolates_and_restores_fd_zero(tmp_path, monkeypatch, outcome):
    target = _make_project(tmp_path, status="APPROVED")
    _set_worker_registry_override(tmp_path, monkeypatch)
    monkeypatch.chdir(target)

    def execute(*, on_event):
        child = subprocess.run(
            [sys.executable, "-c", "import os, sys; sys.stdout.buffer.write(os.read(0, 1))"],
            stdout=subprocess.PIPE, check=True, timeout=5,
        )
        assert child.stdout == b""
        if outcome == "error":
            raise OSError("engine I/O error")
        if outcome == "interrupt":
            raise KeyboardInterrupt
        return RunResult(0, True, False, (WorkItemSnapshot("wi-1", "completed", None),))

    monkeypatch.setattr(
        EngineClient, "from_config", lambda *a, **k: nullcontext(SimpleNamespace(run=execute)),
    )
    inheritable = os.get_inheritable(0)
    saved = os.dup(0)
    read_fd, write_fd = os.pipe()
    try:
        os.write(write_fd, b"untouched")
        os.dup2(read_fd, 0, inheritable=False)
        expected = {"return": 0, "error": 1, "interrupt": 130}
        assert entrypoint.main(["-p", "continue the project"]) == expected[outcome]
        assert os.path.samestat(os.fstat(0), os.fstat(read_fd))
        assert not os.get_inheritable(0)
        assert os.read(0, len(b"untouched")) == b"untouched"
    finally:
        os.dup2(saved, 0, inheritable=inheritable)
        os.close(saved)
        os.close(read_fd)
        os.close(write_fd)


def test_prompt_status_matches_explicit_status_in_current_directory(tmp_path, monkeypatch, capsys):
    target = _make_project(tmp_path, status="DRAFT")
    _set_worker_registry_override(tmp_path, monkeypatch)
    _pin_fake_home(tmp_path, monkeypatch)
    monkeypatch.setattr(EngineClient, "probe_workers", lambda *a: pytest.fail("provider probe"))
    monkeypatch.chdir(tmp_path)
    assert entrypoint.main(["-p", "status"]) == 1
    assert not capsys.readouterr().out

    monkeypatch.chdir(target)
    assert entrypoint.main(["status"]) == 0
    explicit = capsys.readouterr()
    assert "NOT_INITIALIZED" in explicit.out
    assert entrypoint.main(["-p", "status"]) == 0
    assert capsys.readouterr() == explicit
    assert entrypoint.main(["-p", "L’état du projet ?"]) == 0
    assert capsys.readouterr() == explicit
