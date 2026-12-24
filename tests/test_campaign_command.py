"""``aido campaign`` / ``aido release`` and ``Stage:`` in ``ROADMAP.md``.

Offline: a fictitious project, fake workers, and QA commands that only append
their id to a log outside the repository.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from aido_code import __main__ as entrypoint
from aido_code.engine_client import EngineClient
from aido_code.live_run import simplified_event_sentence
from aido_code.roadmap import InvalidRoadmapError, parse_roadmap
from tests.conftest import FakeAdapter, ScriptedRalphRunner, commit_action
from tests.test_run_command import _make_project, _pin_fake_home, _set_worker_registry_override


class Project:
    def __init__(self, path: Path, log: Path, monkeypatch) -> None:
        self.path, self.log = path, log
        self.steps: list[dict] = []
        original = EngineClient.from_config.__func__
        monkeypatch.setattr(EngineClient, "from_config", classmethod(
            lambda cls, config, *, worker_registry, **_: original(
                cls, config, worker_registry=worker_registry,
                provider_adapters={"anthropic": FakeAdapter(available=True)},
                subprocess_runner=ScriptedRalphRunner(self.steps),
            )
        ))

    def qa(self, *commands: tuple[str, str | None, str]) -> None:
        """``(id, stage, code)``; a ``None`` stage writes no ``Stage:`` line."""
        blocks = []
        for name, stage, code in commands:
            script = f"open({str(self.log)!r}, 'a').write({name!r} + '\\n')\n{code}"
            block = (
                f"#### {name} — {name}\n\nKind: custom\nRequired: true\nTimeout: 60\n"
                f"Argv: {json.dumps([sys.executable, '-c', script])}\n"
            )
            blocks.append(block + (f"Stage: {stage}\n" if stage else ""))
        roadmap = self.path / "ROADMAP.md"
        head, rest = roadmap.read_text().split("### QA\n", 1)
        tail = rest[rest.index("\n### "):] if "\n### " in rest else ""
        roadmap.write_text(head + "### QA\n\n" + "\n".join(blocks) + tail)
        commit_action("ROADMAP.md", roadmap.read_text(), "qa")(self.path)

    def delivers(self) -> None:
        self.steps[:] = [
            {"topic": "work.completed", "mutate": commit_action("feature.py", "x = 1\n", "DEV A")},
            {"topic": "work.completed"},
        ]

    def ran(self) -> list[str]:
        lines = self.log.read_text().split() if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        return lines


STAGED = (("unit", None, "pass"), ("smoke", "post_merge", "pass"), ("e2e", "release", "pass"))


@pytest.fixture
def project(tmp_path, monkeypatch) -> Project:
    _pin_fake_home(tmp_path, monkeypatch)
    path = _make_project(tmp_path, status="APPROVED")
    _set_worker_registry_override(tmp_path, monkeypatch)
    monkeypatch.chdir(path)
    return Project(path, tmp_path / "executions.log", monkeypatch)


def test_stage_is_optional_and_parsed(project) -> None:
    project.qa(*STAGED)
    commands = parse_roadmap(project.path / "ROADMAP.md").milestone.qa_commands
    assert [(c.id, c.stage) for c in commands] == [
        ("unit", "workitem"), ("smoke", "post_merge"), ("e2e", "release"),
    ]


@pytest.mark.parametrize("commands,message", [
    ((("unit", None, "pass"), ("e2e", "nightly", "pass")), "unknown Stage"),
    ((("e2e", "release", "pass"),), "at least one required 'workitem'"),
    ((("unit", None, "pass"), ("unit", "release", "pass")), "duplicate QA id"),
])
def test_invalid_stage_is_refused(project, commands, message) -> None:
    project.qa(*commands)
    with pytest.raises(InvalidRoadmapError, match=message):
        parse_roadmap(project.path / "ROADMAP.md")


def test_run_then_release_keeps_each_stage_in_its_place(project, capsys) -> None:
    project.qa(*STAGED)

    assert entrypoint.main(["validate"]) == 0
    assert "QA stages: 1 workitem, 1 post_merge, 1 release command(s)." in capsys.readouterr().out
    assert entrypoint.main(["status"]) == 0
    assert "release: NOT PASSED" in capsys.readouterr().out and project.ran() == []

    project.delivers()
    assert entrypoint.main(["run"]) == 0
    output = capsys.readouterr().out
    assert project.ran() == ["unit", "smoke"]
    assert "[post_merge.passed]" in output and "post_merge: passed on " in output

    assert entrypoint.main(["release"]) == 0
    output = capsys.readouterr().out
    assert project.ran() == ["unit", "smoke", "e2e"]
    assert "[campaign.command_started]" in output
    assert ": PASSED" in output and "Nothing was tagged, pushed or published." in output

    assert entrypoint.main(["--lang", "fr", "release"]) == 0
    output = capsys.readouterr().out
    assert project.ran() == []
    assert "Porte de release sur " in output and "[résultat réutilisé]" in output
    assert "Aucun tag, push ni publication" in output

    assert entrypoint.main(["campaign", "release", "--rerun"]) == 0
    assert project.ran() == ["unit", "smoke", "e2e"]

    assert entrypoint.main(["--lang", "fr", "status"]) == 0
    assert "release : VALIDÉE" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["run"], ["-p", "continue le projet"]])
def test_failed_smoke_fails_the_run_and_refuses_the_release(project, capsys, argv) -> None:
    project.qa(("unit", None, "pass"), ("smoke", "post_merge", "print('login broken'); raise SystemExit(1)"))
    project.delivers()

    assert entrypoint.main(argv) == 1
    out, err = capsys.readouterr()
    assert "post_merge: FAILED on " in out and "smoke=failed" in out
    assert "wi-1: completed" in out

    assert entrypoint.main(["release"]) == 1
    output = capsys.readouterr().out
    assert "REFUSED" in output and "[KO] release-campaign-passed" in output
    assert "| login broken" in output


def test_without_stage_nothing_changes(project, capsys) -> None:
    project.delivers()
    assert entrypoint.main(["run"]) == 0
    assert "post_merge" not in capsys.readouterr().out
    assert entrypoint.main(["validate"]) == 0
    assert "QA stages" not in capsys.readouterr().out
    assert entrypoint.main(["status"]) == 0
    assert "campaigns" not in capsys.readouterr().out
    assert entrypoint.main(["campaign", "post_merge"]) == 1
    assert "no post_merge command is configured" in capsys.readouterr().err


def test_interrupted_campaign_exits_130(project, capsys, monkeypatch) -> None:
    project.qa(*STAGED)

    def interrupt(client, stage, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(EngineClient, "run_campaign", interrupt)
    assert entrypoint.main(["--lang", "fr", "campaign", "release"]) == 130
    assert "relancez la même commande" in capsys.readouterr().err


def test_draft_milestone_plays_no_campaign(project, capsys) -> None:
    project.qa(*STAGED)
    roadmap = project.path / "ROADMAP.md"
    roadmap.write_text(roadmap.read_text().replace("Status: APPROVED", "Status: DRAFT"))
    for argv in (["campaign", "release"], ["release"]):
        assert entrypoint.main(argv) == 1
        assert "DRAFT" in capsys.readouterr().err
    assert project.ran() == []


@pytest.mark.parametrize("argv", [
    ["campaign"], ["campaign", "workitem"], ["campaign", "release", "post_merge"],
    ["campaign", "release", "--now"], ["release", "v1"],
])
def test_usage_errors(argv, capsys) -> None:
    assert entrypoint.main(argv) == 2
    assert capsys.readouterr().err.startswith("Error: usage:")


@pytest.mark.parametrize("lang,expected", [("en", "Check e2e: failed"), ("fr", "Contrôle e2e : failed")])
def test_simplified_view_names_the_check(lang, expected) -> None:
    event = SimpleNamespace(
        kind="campaign.command_finished", work_item_id=None, payload={"command_id": "e2e", "status": "failed"},
    )
    assert simplified_event_sentence(event, lang=lang) == expected
