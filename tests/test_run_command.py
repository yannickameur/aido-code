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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from textwrap import dedent
from threading import Event
from types import SimpleNamespace

import pytest

from orchestrator.engine import RunResult, WaitSnapshot, WorkItemSnapshot
from orchestrator.git_governance import GitGovernanceService
from orchestrator.providers.contracts import QuotaWindow, UnavailabilityReason

from aido_code import __main__ as entrypoint
from aido_code.engine_client import EngineClient
from tests.conftest import (
    REGISTRY_TWO_WORKERS, FakeAdapter, ScriptedRalphRunner, UnavailableAdapter, commit_action, init_git_repo,
)


def _roadmap_text(*, status: str, qa_code: str) -> str:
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
        Argv: ["{sys.executable}", "-c", "{qa_code}"]
        """
    ).lstrip()


def _make_project(tmp_path: Path, *, status: str, qa_code: str = "pass") -> Path:
    """Lays out a full AIDO project (``aido.yaml`` + ``ROADMAP.md``, a
    real Git repo) directly under ``tmp_path`` — returns the project
    directory (the ``aido-code run`` CLI reads ``./aido.yaml`` from the
    current directory, like every other project command)."""
    project_dir = tmp_path / "roadmaplab"
    project_dir.mkdir()
    (project_dir / "resources").mkdir()
    (project_dir / "ROADMAP.md").write_text(_roadmap_text(status=status, qa_code=qa_code))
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
        qa_sha = tmp_path / "qa-sha"
        target = _make_project(
            tmp_path, status="APPROVED",
            qa_code=f"import pathlib, subprocess; pathlib.Path({str(qa_sha)!r}).write_bytes("
                    "subprocess.check_output(['git', 'rev-parse', 'HEAD']))",
        )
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
        events = []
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

        def count_run(client, *, on_event):
            runs.append(client)

            def record_event(event):
                events.append(event)
                on_event(event)

            if interrupt_first and len(runs) == 1:
                return original_run(client, interrupt=interrupt, on_event=record_event)
            return original_run(client, on_event=record_event)

        monkeypatch.setattr(entrypoint.EngineClient, "from_config", _fake_from_config)
        monkeypatch.setattr(entrypoint.EngineClient, "run", count_run)

        if interrupt_first:
            assert entrypoint.main(args) == 130
            out, err = capsys.readouterr()
            assert not out
            assert "[dev_a.started]" in err
            assert "[run.interrupted]" in err
            assert "Interrupted." in err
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
        completed = {event.kind: event for event in events}
        assert completed["dev_a.completed"].worker_id != completed["dev_b.completed"].worker_id
        main_sha = subprocess.check_output(["git", "rev-parse", "main"], text=True).strip()
        assert qa_sha.read_text().strip() == completed["dev_b.completed"].commit_sha == main_sha
        assert completed["git.merge_completed"].commit_sha == main_sha
        assert "qa.pass" in completed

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


@pytest.mark.parametrize(("statuses", "code", "reason"), [
    (("completed", "completed"), 0, ""),
    ((), 1, "no WorkItems"),
    (("failed",), 1, "wi-0=failed"),
    (("waiting", "failed"), 1, "wi-1=failed"),
    (("waiting", "blocked"), 1, "wi-1=blocked"),
    (("waiting", "future\x1bstatus"), 1, r"wi-1=future\x1bstatus"),
    (("recovery_required",), 1, "wi-0=recovery_required"),
    (("waiting", "ready"), 3, "Run waiting: wi-0=waiting"),
])
def test_prompt_run_uses_final_work_item_states(tmp_path, monkeypatch, capsys, statuses, code, reason):
    target = _make_project(tmp_path, status="APPROVED")
    _set_worker_registry_override(tmp_path, monkeypatch)
    monkeypatch.chdir(target)
    wait = WaitSnapshot("historical", "development", "2026-01-01T00:00:00Z", ("anthropic",))
    items = tuple(WorkItemSnapshot(f"wi-{i}", state, None, wait=wait) for i, state in enumerate(statuses))
    result = RunResult(0, True, False, items)
    monkeypatch.setattr(
        EngineClient, "from_config", lambda *a, **k: nullcontext(SimpleNamespace(run=lambda **kw: result)),
    )

    assert entrypoint.main(["-p", "continue the project"]) == code
    out, err = capsys.readouterr()
    assert "cycles_run: 0" in out
    if reason:
        assert reason in err
    else:
        assert err == ""
    assert "\x1b" not in out + err


def test_prompt_waits_and_status_read_still_succeeds(tmp_path, monkeypatch, capsys):
    target = _make_project(tmp_path, status="APPROVED")
    _set_worker_registry_override(tmp_path, monkeypatch)
    _pin_fake_home(tmp_path, monkeypatch)
    monkeypatch.chdir(target)
    now = datetime.now(timezone.utc)
    quota = QuotaWindow("five_hour", "fixture", now, utilization=1.0, reset_at=now + timedelta(hours=1))
    provider = UnavailableAdapter(UnavailabilityReason.QUOTA_EXHAUSTED, quota_windows=(quota,))
    runner = ScriptedRalphRunner([])
    original_from_config = EngineClient.from_config

    def offline_client(config, *, worker_registry, **kwargs):
        return original_from_config(
            config, worker_registry=worker_registry, provider_adapters={"anthropic": provider},
            subprocess_runner=runner,
        )

    monkeypatch.setattr(EngineClient, "from_config", offline_client)
    assert entrypoint.main(["-p", "continue the project"]) == 3
    out, err = capsys.readouterr()
    assert "wi-1: waiting" in out
    assert "Run waiting: wi-1=waiting" in err
    assert not runner.calls
    probes = provider.calls

    monkeypatch.setattr(EngineClient, "probe_workers", lambda *a: pytest.fail("provider probe"))
    assert entrypoint.main(["-p", "status"]) == 0
    out, err = capsys.readouterr()
    assert "wi-1: waiting" in out
    assert err == ""
    assert provider.calls == probes


@pytest.mark.parametrize(("failure", "args", "expected"), [
    ("worker", ["-p", "continue the project"], 1),
    ("worker", ["run"], 0),
    ("qa", ["-p", "continue the project"], 1),
    ("git", ["-p", "continue the project"], 1),
])
def test_failed_gate_keeps_changes_off_main(tmp_path, monkeypatch, capsys, failure, args, expected):
    target = _make_project(tmp_path, status="APPROVED", qa_code="raise SystemExit(1)" if failure == "qa" else "pass")
    _set_worker_registry_override(tmp_path, monkeypatch)
    _pin_fake_home(tmp_path, monkeypatch)
    monkeypatch.chdir(target)
    base_sha = subprocess.check_output(["git", "rev-parse", "main"], text=True).strip()

    original_merge = GitGovernanceService.merge

    def merge_after_base_advances(service, work_item_id, *, repository_path, **kwargs):
        new_base = subprocess.check_output([
            "git", "-c", "user.name=E2E", "-c", "user.email=e2e@example.invalid", "commit-tree",
            "main^{tree}", "-p", base_sha, "-m", "Concurrent base update",
        ], cwd=repository_path, text=True).strip()
        subprocess.run([
            "git", "update-ref", "refs/heads/main", new_base, base_sha,
        ], cwd=repository_path, check=True)
        return original_merge(service, work_item_id, repository_path=repository_path, **kwargs)

    if failure == "git":
        monkeypatch.setattr(GitGovernanceService, "merge", merge_after_base_advances)

    steps = [{"topic": "work.failed", "exit_code": 1, "stderr": b"Fixture worker error\x1b[2J"}]
    if failure != "worker":
        steps = [
            {"topic": "work.completed", "mutate": commit_action("feature.py", "x = 1\n", "DEV A")},
            {"topic": "work.completed"},
        ]
    runner = ScriptedRalphRunner(steps)
    original_from_config = EngineClient.from_config
    original_run = EngineClient.run
    monkeypatch.setattr(
        EngineClient, "from_config", lambda config, **kwargs: original_from_config(
            config, **kwargs, provider_adapters={"anthropic": FakeAdapter()}, subprocess_runner=runner,
        ),
    )
    monkeypatch.setattr(EngineClient, "run", lambda self, **kwargs: original_run(self, max_cycles=1, **kwargs))

    assert entrypoint.main(args) == expected
    out, err = capsys.readouterr()
    assert "Traceback" not in err
    assert "\x1b" not in out + err
    assert "[git.merge_completed]" not in err
    assert "feature.py" not in subprocess.check_output(["git", "ls-tree", "--name-only", "main"], text=True)
    if failure == "worker":
        assert "wi-1: failed" in out
        diagnostics, other_stream = (out, err) if args == ["run"] else (err, out)
        assert "failed in dev_a" in diagnostics
        assert "failed in dev_a" not in other_stream
        assert "business_verdict=failed" in diagnostics
    elif failure == "qa":
        assert "[qa.fail]" in err
        assert "cycle limit reached" in err
        assert "wi-1: needs_rework" in out
    else:
        assert "[qa.pass]" in err
        assert "delivery blocked by git governance" in err
        assert out == ""


@pytest.mark.parametrize("command", ["run", "validate"])
@pytest.mark.parametrize(
    "argv_extra, env, expected",
    [
        ([], None, "en"),
        (["--lang", "fr"], None, "fr"),
        (["--lang=en"], "fr", "en"),
        ([], "fr", "fr"),
    ],
)
def test_direct_command_hands_effective_lang_to_project_command(
    monkeypatch, command, argv_extra, env, expected,
):
    seen: dict[str, object] = {}

    def fake(cmd, *, prompt=False, lang="en"):
        seen.update(cmd=cmd, prompt=prompt, lang=lang)
        return 0

    monkeypatch.setattr(entrypoint, "_project_command", fake)
    monkeypatch.delenv("AIDO_LANG", raising=False)
    if env:
        monkeypatch.setenv("AIDO_LANG", env)

    assert entrypoint.main([command, *argv_extra]) == 0
    assert seen == {"cmd": command, "prompt": False, "lang": expected}


class TestDirectRunRendersEffectiveLanguage:
    """End-to-end rendering through the public entry point, in a disposable
    repository with simulated engine events: ``aido run --lang fr`` and
    ``aido run --lang en`` must render progress and final output in the
    effective language while event ids and raw tool output stay unchanged."""

    @pytest.mark.parametrize("lang,summary_title,work_items_header,event_label", [
        ("fr", "Résumé de l'exécution", "tâches :", "Tâche terminée"),
        ("en", None, "work items:", None),
    ])
    def test_run_renders_effective_lang_end_to_end(
        self, tmp_path, monkeypatch, capsys, lang, summary_title, work_items_header,
        event_label,
    ):
        target = _make_project(tmp_path, status="APPROVED")
        _set_worker_registry_override(tmp_path, monkeypatch)
        monkeypatch.chdir(target)

        wait = WaitSnapshot("historical", "development", "2026-01-01T00:00:00Z", ("anthropic",))
        items = (WorkItemSnapshot("wi-1", "completed", None, wait=wait),)
        events = (
            SimpleNamespace(kind="work_item.completed", work_item_id="wi-1",
                            worker_display_name="Alice", payload={"sha": "abc123"}),
        )
        result = RunResult(1, True, False, items, events=events)

        def fake_run(**kw):
            sink = kw.get("on_event")
            if sink is not None:
                for event in events:
                    sink(event)
            return result

        monkeypatch.setattr(
            EngineClient, "from_config",
            lambda *a, **k: nullcontext(SimpleNamespace(run=fake_run)),
        )

        assert entrypoint.main(["run", "--lang", lang]) == 0
        out, err = capsys.readouterr()
        if summary_title is not None:
            assert summary_title in out
        assert work_items_header in out
        if event_label is not None:
            assert event_label in out
        # Event ids and raw output are never translated.
        assert "[work_item.completed]" in out
        assert "wi-1" in out
        assert "abc123" in out
        # Direct run: progress + final summary on stdout, nothing on stderr.
        assert err == ""
