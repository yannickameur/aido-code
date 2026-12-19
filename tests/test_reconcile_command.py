"""``aido reconcile``: a fictitious project whose base branch moved before the
fast-forward, merged by hand, then reconciled. Offline, fake worker."""

from __future__ import annotations

import subprocess

import pytest

from aido_code import __main__ as entrypoint
from aido_code.engine_client import EngineClient
from tests.conftest import FakeAdapter, ScriptedRalphRunner, commit_action
from tests.test_run_command import _make_project, _set_worker_registry_override


def _git(repo, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=e2e@example.invalid", "-c", "user.name=E2E", *args],
        cwd=repo, check=True, capture_output=True, text=True,
    ).stdout.strip()


@pytest.fixture
def merged_outside_aido(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    project = _make_project(tmp_path, status="APPROVED")
    _set_worker_registry_override(tmp_path, monkeypatch)
    monkeypatch.chdir(project)
    runner = ScriptedRalphRunner([
        {"topic": "work.completed", "mutate": commit_action("feature.py", "x = 1\n", "DEV A")},
        {"topic": "work.completed"},
    ])
    original = EngineClient.from_config.__func__
    monkeypatch.setattr(EngineClient, "from_config", classmethod(
        lambda cls, config, *, worker_registry: original(
            cls, config, worker_registry=worker_registry,
            provider_adapters={"anthropic": FakeAdapter(available=True)},
            subprocess_runner=runner,
        )
    ))
    real_run = EngineClient.run

    def run_while_base_moves(self, *, on_event=None, **kwargs):
        def diverge(event):
            if event.kind == "qa.started":
                work = _git(project, "rev-parse", "--abbrev-ref", "HEAD")
                _git(project, "switch", "main")
                _git(project, "commit", "--allow-empty", "-m", "base moved")
                _git(project, "switch", work)
            if on_event is not None:
                on_event(event)
        return real_run(self, on_event=diverge, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(EngineClient, "run", run_while_base_moves)
        assert entrypoint.main(["run"]) == 1
    _git(project, "switch", "main")
    _git(project, "merge", "--no-ff", "-m", "manual merge", "work/wi-1")
    return project


def test_preflight_then_apply_then_run_again(merged_outside_aido, capsys):
    capsys.readouterr()

    assert entrypoint.main(["reconcile", "wi-1", "--dry-run"]) == 0
    assert "Preflight only: nothing was written." in capsys.readouterr().out

    assert entrypoint.main(["reconcile", "wi-1", "--reason", "merged by hand"]) == 0
    assert "wi-1: reconciled" in capsys.readouterr().out

    assert entrypoint.main(["reconcile", "wi-1", "--reason", "merged by hand"]) == 0
    assert "wi-1: already_integrated" in capsys.readouterr().out
    assert entrypoint.main(["run"]) == 0


def test_refusal_is_reported_without_traceback(merged_outside_aido, capsys):
    (merged_outside_aido / "local.txt").write_text("uncommitted\n")
    capsys.readouterr()

    assert entrypoint.main(["reconcile", "wi-1", "--reason", "merged by hand"]) == 1

    error = capsys.readouterr().err
    assert error.startswith("Error: the checkout is not clean")
    assert "Traceback" not in error


@pytest.mark.parametrize("argv", [
    ["reconcile"],
    ["reconcile", "wi-1"],
    ["reconcile", "wi-1", "--reason", "  "],
    ["reconcile", "wi-1", "wi-2", "--dry-run"],
    ["reconcile", "wi-1", "--force"],
    ["reconcile", "wi-1", "--reason", "--requalify-with-merged-checks"],
])
def test_usage_errors(argv, capsys):
    assert entrypoint.main(argv) == 2
    assert "usage:" in capsys.readouterr().err
