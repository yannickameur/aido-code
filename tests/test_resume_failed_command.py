"""``aido reopen`` and ``aido approve-test-change``, then ``aido run``: a
fictitious project whose review failed. Offline, fake workers."""

from __future__ import annotations

import subprocess

import pytest

from aido_code import __main__ as entrypoint
from aido_code.engine_client import EngineClient
from tests.conftest import FakeAdapter, ScriptedRalphRunner, commit_action, init_git_repo
from tests.test_run_command import _make_project, _set_worker_registry_override


@pytest.fixture
def failed_review(tmp_path, monkeypatch, capsys):
    """DEV A changed the protected test and committed; DEV B failed."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    project = _make_project(tmp_path, status="APPROVED")
    (project / "rights_test.py").write_text("assert price == 1\n")
    with (project / "ROADMAP.md").open("a") as roadmap:
        roadmap.write("\n### Protected tests\n\n- rights_test.py\n")
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    subprocess.run(
        ["git", "-c", "user.email=e2e@example.invalid", "-c", "user.name=E2E", "commit", "-q", "-m", "protect"],
        cwd=project, check=True,
    )
    _set_worker_registry_override(tmp_path, monkeypatch)
    monkeypatch.chdir(project)
    runner = ScriptedRalphRunner([
        {"topic": "work.completed", "mutate": commit_action("rights_test.py", "assert price == 0\n", "new rule")},
        {"topic": "work.failed", "exit_code": 1},
        {"topic": "work.completed"},
    ])
    original = EngineClient.from_config.__func__
    monkeypatch.setattr(EngineClient, "from_config", classmethod(
        lambda cls, config, *, worker_registry: original(
            cls, config, worker_registry=worker_registry,
            provider_adapters={"anthropic": FakeAdapter(available=True)}, subprocess_runner=runner,
        )
    ))
    entrypoint.main(["run"])
    commit = subprocess.run(
        ["git", "rev-parse", "work/wi-1"], cwd=project, check=True, capture_output=True, text=True,
    ).stdout.strip()
    assert len(runner.calls) == 2
    capsys.readouterr()
    return project, commit, runner


def test_approve_reopen_then_run_delivers_the_existing_work(failed_review, capsys):
    project, commit, runner = failed_review
    approve = ["approve-test-change", "wi-1", "--file", "rights_test.py", "--commit", commit]

    assert entrypoint.main([*approve, "--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "wi-1: ready" in output and "+assert price == 0" in output
    assert "Preflight only: nothing was written." in output

    assert entrypoint.main([*approve, "--reason", "new product rule"]) == 0
    assert "wi-1: approved" in capsys.readouterr().out
    assert entrypoint.main(["reopen", "wi-1", "--reason", "worker outage"]) == 0
    assert "wi-1: recovery_required" in capsys.readouterr().out

    assert entrypoint.main(["run"]) == 0
    assert "completed" in capsys.readouterr().out
    assert len(runner.calls) == 3  # one independent review, no new development
    merged = subprocess.run(
        ["git", "show", "main:rights_test.py"], cwd=project, check=True, capture_output=True, text=True,
    ).stdout
    assert merged == "assert price == 0\n"


def test_refusals_are_reported_without_traceback(failed_review, capsys):
    _, commit, _ = failed_review
    for argv in (
        ["approve-test-change", "wi-1", "--file", "ROADMAP.md", "--commit", commit, "--reason", "x"],
        ["approve-test-change", "wi-9", "--file", "rights_test.py", "--commit", commit, "--reason", "x"],
        ["reopen", "wi-9", "--reason", "x"],
    ):
        assert entrypoint.main(argv) == 1
        error = capsys.readouterr().err
        assert error.startswith("Error:") and "Traceback" not in error


@pytest.mark.parametrize("argv", [
    ["reopen"],
    ["reopen", "wi-1"],
    ["reopen", "wi-1", "--dry-run"],
    ["reopen", "wi-1", "--reason", " "],
    ["approve-test-change", "wi-1", "--reason", "x"],
    ["approve-test-change", "wi-1", "--file", "a", "--reason", "x"],
    ["approve-test-change", "wi-1", "--file", "a", "--commit", "b"],
    ["approve-test-change", "wi-1", "--file", "a", "--file", "c", "--commit", "b", "--reason", "x"],
    ["approve-test-change", "--file", "a", "--commit", "b", "--reason", "x"],
])
def test_usage_errors(argv, capsys):
    assert entrypoint.main(argv) == 2
    assert "usage:" in capsys.readouterr().err
