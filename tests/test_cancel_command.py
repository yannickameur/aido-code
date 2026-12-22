"""``aido cancel``: a fictitious project whose run died during development.
Offline, fake worker."""

from __future__ import annotations

import pytest

from aido_code import __main__ as entrypoint
from aido_code.engine_client import EngineClient
from tests.conftest import FakeAdapter, ScriptedRalphRunner
from tests.test_run_command import _make_project, _set_worker_registry_override


class _Killed(BaseException):
    """The run process dies while the developer is still working."""


@pytest.fixture
def abandoned_run(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    project = _make_project(tmp_path, status="APPROVED")
    _set_worker_registry_override(tmp_path, monkeypatch)
    monkeypatch.chdir(project)

    def die(cwd):
        raise _Killed

    runner = ScriptedRalphRunner([{"topic": "work.completed", "mutate": die}])
    original = EngineClient.from_config.__func__
    monkeypatch.setattr(EngineClient, "from_config", classmethod(
        lambda cls, config, *, worker_registry: original(
            cls, config, worker_registry=worker_registry,
            provider_adapters={"anthropic": FakeAdapter(available=True)},
            subprocess_runner=runner,
        )
    ))
    with pytest.raises(_Killed):
        entrypoint.main(["run"])
    return project


def test_preflight_then_cancel_on_a_draft_milestone_then_run(abandoned_run, capsys):
    capsys.readouterr()
    roadmap = abandoned_run / "ROADMAP.md"
    approved = roadmap.read_text()
    roadmap.write_text(approved.replace("Status: APPROVED", "Status: DRAFT"))

    assert entrypoint.main(["cancel", "wi-1", "--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "previous status: running" in output
    assert "Preflight only: nothing was written." in output

    assert entrypoint.main(["cancel", "wi-1", "--reason", "delivered elsewhere"]) == 0
    assert "wi-1: cancelled" in capsys.readouterr().out

    assert entrypoint.main(["cancel", "wi-1", "--reason", "delivered elsewhere"]) == 0
    assert "wi-1: already_cancelled" in capsys.readouterr().out

    roadmap.write_text(approved)
    assert entrypoint.main(["run"]) == 0


def test_refusal_is_reported_without_traceback(abandoned_run, capsys):
    capsys.readouterr()

    assert entrypoint.main(["cancel", "wi-9", "--dry-run"]) == 1

    error = capsys.readouterr().err
    assert error.startswith("Error:")
    assert "Traceback" not in error


@pytest.mark.parametrize("argv", [
    ["cancel"],
    ["cancel", "wi-1"],
    ["cancel", "wi-1", "--reason", "  "],
    ["cancel", "wi-1", "wi-2", "--dry-run"],
    ["cancel", "wi-1", "--requalify-with-merged-checks", "--dry-run"],
])
def test_usage_errors(argv, capsys):
    assert entrypoint.main(argv) == 2
    assert "usage:" in capsys.readouterr().err
