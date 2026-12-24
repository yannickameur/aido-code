"""The project's DEV time budget: manifest, engine plan and French display."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from orchestrator.project_config import DevBudget

from aido_code.live_run import render_event, simplified_event_sentence
from aido_code.project_manifest import InvalidProjectManifestError, load_project_manifest


def _manifest(tmp_path: Path, extra: str = "") -> Path:
    (tmp_path / "resources").mkdir()
    (tmp_path / "ROADMAP.md").write_text("# ROADMAP\n")
    path = tmp_path / "aido.yaml"
    path.write_text(
        "schema_version: 1\nproject: {id: p, name: P, workspace: '.'}\n"
        "roadmap: ./ROADMAP.md\nresources: ./resources\ninitial_prompt: go\n" + extra
    )
    return path


@pytest.mark.parametrize("extra, expected", [
    ("", DevBudget()),
    ("execution: {dev_budget: {timeout_seconds: 1500, extension_seconds: 300}}\n",
     DevBudget(timeout_seconds=1500, extension_seconds=300)),
    ("execution: {dev_budget: {max_extensions: 0}}\n", DevBudget(max_extensions=0)),
])
def test_manifest_budget(tmp_path: Path, extra: str, expected: DevBudget) -> None:
    assert load_project_manifest(_manifest(tmp_path, extra)).dev_budget == expected


@pytest.mark.parametrize("execution", [
    "null", "{permission_mode: unrestricted}", "{dev_budget: null}", "{dev_budget: {timeout: 900}}",
    "{dev_budget: {timeout_seconds: '900'}}", "{dev_budget: {max_extensions: -1}}",
])
def test_manifest_refuses_anything_else(tmp_path: Path, execution: str) -> None:
    with pytest.raises(InvalidProjectManifestError):
        load_project_manifest(_manifest(tmp_path, f"execution: {execution}\n"))


@pytest.mark.parametrize("kind, payload, expected", [
    ("execution.deadline_extended", {"extensions": 1, "max_extensions": 2},
     "Progression nouvelle : délai de développement prolongé (1/2)"),
    ("execution.deadline_reached", {"reason": "no_new_progress"},
     "Délai de développement atteint : aucune progression nouvelle"),
    ("execution.deadline_reached", {"reason": "max_extensions"},
     "Délai de développement atteint : prolongations épuisées"),
])
def test_deadline_events_read_in_french(kind: str, payload: dict, expected: str) -> None:
    event = SimpleNamespace(kind=kind, payload=payload, work_item_id="WI-1", phase="dev_a")
    assert simplified_event_sentence(event, lang="fr") == expected
    line = render_event(event, lang="fr")
    assert line.startswith(f"[{kind}] Budget DEV") and line.endswith(f"| {expected}")
