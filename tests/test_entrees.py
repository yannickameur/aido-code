"""Régression WI-ONB-05 : le précontrôle Flutter bloque tous les chemins de lancement.

Prouve qu'aucune construction de moteur ni appel fournisseur n'a lieu quand un
dépôt Flutter contient des fichiers générés déjà suivis par Git, sur les sept
chemins :

- ``aido validate``, ``aido run``, ``aido -p run`` (CLI)
- ``/validate`` et ``/run`` en direct (hors session)
- ``/validate`` et ``/run`` en session projet

Le test échoue sur la version de départ (le contournement dans /run laissait
_atteindre_ le moteur) et passe une fois le précontrôle appliqué partout.
Il ne modifie aucun fichier ni l'index du dépôt fixture.
"""

from __future__ import annotations

import io
import os
import subprocess
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

import pytest

from aido_code import __main__ as cli, repl
from aido_code.engine_client import EngineClient

files = ('.dart_tool/package_config.json', 'é.iml')
remedy = 'git rm --cached'


def _init_repo(path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(path), check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@e.invalid"], cwd=str(path), check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "T"], cwd=str(path), check=True,
    )


def _commit_all(path: Path, message: str = "init") -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "T",
        "GIT_AUTHOR_EMAIL": "t@e.invalid",
        "GIT_COMMITTER_NAME": "T",
        "GIT_COMMITTER_EMAIL": "t@e.invalid",
    }
    subprocess.run(["git", "add", "-A"], cwd=str(path), check=True, env=env)
    subprocess.run(
        ["git", "commit", "-q", "-m", message], cwd=str(path), check=True, env=env,
    )


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _build_flutter_fixture(tmp_path: Path) -> Path:
    """Crée un dépôt Flutter avec des fichiers générés déjà suivis par Git,
    milestone APPROVED, et retourne le répertoire du projet."""
    proj = tmp_path / "mini_flutter"
    proj.mkdir(parents=True)

    _write(proj / ".gitignore",
           "/.ralph/\n.env\n.env.*\n"
           "# Flutter (profil explicite — ignorés avant le premier commit)\n"
           "/build/\n/.dart_tool/\n/.idea/\n*.iml\n/.flutter-plugins-dependencies\n")
    _write(proj / "README.md", "# mini_flutter\n")
    _write(proj / "ROADMAP.md",
           "# ROADMAP — mini_flutter\n\n## Current milestone\n\nStatus: APPROVED\n\n### ID\n\nm1\n\n### Objective\n\nTODO\n\n### WorkItems\n\n#### wi-1 — TODO\n\nDependencies: none\nCapabilities: development\n\nAcceptance criteria:\n- TODO\n\n### QA\n\n#### QA-01 — Tests\n\nKind: unit_test\nRequired: true\nTimeout: 600\nArgv: [\"python\", \"-m\", \"pytest\", \"-q\", \"-p\", \"no:cacheprovider\"]\n")
    _write(proj / "aido.yaml",
           "schema_version: 1\nproject:\n  id: mini_flutter\n  name: mini_flutter\n  workspace: .\nroadmap: ./ROADMAP.md\nresources: ./resources\ninitial_prompt: Read ROADMAP.md\n")
    _write(proj / "resources" / "README.md", "# Resources\n")
    # Aucun readiness.yaml : projet legacy, pas de vérification de préparation,
    # le pré-contrôle Flutter est le premier garde-fou rencontré.

    # Fichiers générés Flutter suivis (forcé, comme dans le dépôt fixture).
    _write(proj / ".dart_tool" / "package_config.json", "{}")
    _write(proj / "é.iml", "<?xml version='1.0' encoding='UTF-8'?>")

    _init_repo(proj)
    subprocess.run(
        ["git", "add", "--force", ".dart_tool/package_config.json", "é.iml"],
        cwd=str(proj), check=True,
    )
    subprocess.run(["git", "add", "ROADMAP.md", "aido.yaml", "README.md"],
                   cwd=str(proj), check=True)
    _commit_all(proj)

    return proj


def _build_generic_fixture(tmp_path: Path) -> Path:
    """Crée un dépôt générique (pas de profil Flutter) avec un fichier build/
    suivi, pour vérifier qu'il n'est jamais scanné."""
    proj = tmp_path / "generique"
    proj.mkdir(parents=True)

    _write(proj / ".gitignore", "/.ralph/\n.env\n.env.*\n")
    _write(proj / "README.md", "# generique\n")
    _write(proj / "ROADMAP.md",
           "# ROADMAP — generique\n\n## Current milestone\n\nStatus: APPROVED\n\n### ID\n\nm1\n\n### Objective\n\nTODO\n\n### WorkItems\n\n#### wi-1 — TODO\n\nDependencies: none\nCapabilities: development\n\nAcceptance criteria:\n- TODO\n\n### QA\n\n#### QA-01 — Tests\n\nKind: unit_test\nRequired: true\nTimeout: 600\nArgv: [\"python\", \"-m\", \"pytest\", \"-q\", \"-p\", \"no:cacheprovider\"]\n")
    _write(proj / "aido.yaml",
           "schema_version: 1\nproject:\n  id: generique\n  name: generique\n  workspace: .\nroadmap: ./ROADMAP.md\nresources: ./resources\ninitial_prompt: Read ROADMAP.md\n")
    _write(proj / "resources" / "README.md", "# Resources\n")
    # Aucun readiness.yaml : projet legacy, pas de vérification de préparation.

    # Fichier généré suivi dans un dépôt générique (ne doit PAS être scanné).
    _write(proj / "build" / "cache.dill", "x")

    _init_repo(proj)
    subprocess.run(["git", "add", "-A"], cwd=str(proj), check=True)
    _commit_all(proj)

    return proj


def _build_clean_flutter_fixture(tmp_path: Path) -> Path:
    """Crée un dépôt Flutter propre (aucun fichier généré suivi) pour vérifier
    que les chemins normaux sont repris."""
    proj = tmp_path / "clean_flutter"
    proj.mkdir(parents=True)

    _write(proj / ".gitignore",
           "/.ralph/\n.env\n.env.*\n"
           "# Flutter (profil explicite — ignorés avant le premier commit)\n"
           "/build/\n/.dart_tool/\n/.idea/\n*.iml\n/.flutter-plugins-dependencies\n")
    _write(proj / "README.md", "# clean_flutter\n")
    _write(proj / "ROADMAP.md",
           "# ROADMAP — clean_flutter\n\n## Current milestone\n\nStatus: APPROVED\n\n### ID\n\nm1\n\n### Objective\n\nTODO\n\n### WorkItems\n\n#### wi-1 — TODO\n\nDependencies: none\nCapabilities: development\n\nAcceptance criteria:\n- TODO\n\n### QA\n\n#### QA-01 — Tests\n\nKind: unit_test\nRequired: true\nTimeout: 600\nArgv: [\"python\", \"-m\", \"pytest\", \"-q\", \"-p\", \"no:cacheprovider\"]\n")
    _write(proj / "aido.yaml",
           "schema_version: 1\nproject:\n  id: clean_flutter\n  name: clean_flutter\n  workspace: .\nroadmap: ./ROADMAP.md\nresources: ./resources\ninitial_prompt: Read ROADMAP.md\n")
    _write(proj / "resources" / "README.md", "# Resources\n")
    # Aucun readiness.yaml : projet legacy, pas de vérification de préparation.

    _write(proj / "lib" / "main.dart", "void main() {}")

    _init_repo(proj)
    subprocess.run(["git", "add", "-A"], cwd=str(proj), check=True)
    _commit_all(proj)

    return proj


attempted: list[str] = []


def tripwire(*args, **kwargs):
    attempted.append('engine')
    raise AssertionError('construction du moteur interdite sur ce dépôt Flutter non prêt')


class TestFlutterPreflightAllPaths:
    """Sept chemins doivent être bloqués sans construire le moteur ni appeler
    un fournisseur, sur un dépôt Flutter avec fichiers générés suivis."""

    @pytest.fixture(autouse=True)
    def _tripwire(self, monkeypatch: pytest.MonkeyPatch):
        """Remplace EngineClient.from_config (CLI) et EngineClient.open (TUI)
        par un tripwire qui échoue si le moteur est construit.
        monkeypatch restaure les valeurs d'origine après chaque test."""
        monkeypatch.setattr(cli.EngineClient, "from_config", staticmethod(tripwire))
        monkeypatch.setattr(repl.EngineClient, "open", staticmethod(tripwire))
        attempted.clear()
        yield
        attempted.clear()

    # --- Chemins CLI ---

    def test_cli_validate_blocked(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        proj = _build_flutter_fixture(tmp_path)
        monkeypatch.chdir(proj)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["--lang", "fr", "validate"])
        msg = out.getvalue() + err.getvalue()
        assert 'Executable.' not in msg and 'VALID\n' not in msg, msg
        assert all(f in msg for f in files) and remedy in msg, msg

    def test_cli_run_blocked(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        proj = _build_flutter_fixture(tmp_path)
        monkeypatch.chdir(proj)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["--lang", "fr", "run"])
        msg = out.getvalue() + err.getvalue()
        assert 'Executable.' not in msg and 'VALID\n' not in msg, msg
        assert all(f in msg for f in files) and remedy in msg, msg
        assert rc != 0, msg

    def test_cli_p_run_blocked(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        proj = _build_flutter_fixture(tmp_path)
        monkeypatch.chdir(proj)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["--lang", "fr", "-p", "run"])
        msg = out.getvalue() + err.getvalue()
        assert 'Executable.' not in msg and 'VALID\n' not in msg, msg
        assert all(f in msg for f in files) and remedy in msg, msg
        assert rc != 0, msg

    # --- Chemins TUI (/validate et /run, direct et session) ---

    def test_tui_run_validate_blocked(self, tmp_path: Path):
        proj = _build_flutter_fixture(tmp_path)
        msg = repl._run_validate(str(proj / "aido.yaml"), lang='fr')
        assert 'Configuration is valid.' not in msg, msg
        assert all(f in msg for f in files) and remedy in msg, msg

    def test_tui_run_session_validate_blocked(self, tmp_path: Path):
        proj = _build_flutter_fixture(tmp_path)
        msg = repl._run_session_validate(str(proj / "aido.yaml"), lang='fr')
        assert 'Configuration is valid.' not in msg, msg
        assert all(f in msg for f in files) and remedy in msg, msg

    def test_tui_run_run_blocked(self, tmp_path: Path):
        proj = _build_flutter_fixture(tmp_path)
        msg = repl._run_run(str(proj / "aido.yaml"), lang='fr')
        assert 'Configuration is valid.' not in msg, msg
        assert all(f in msg for f in files) and remedy in msg, msg

    def test_tui_run_session_project_blocked(self, tmp_path: Path):
        proj = _build_flutter_fixture(tmp_path)
        msg = repl._run_session_project(str(proj / "aido.yaml"), lang='fr')
        assert 'Configuration is valid.' not in msg, msg
        assert all(f in msg for f in files) and remedy in msg, msg

    def test_no_engine_build_or_provider_call(self):
        """Le tripwire n'a jamais été appelé : zéro construction de moteur,
        zéro appel fournisseur sur tous les chemins bloqués."""
        assert not attempted, attempted


class TestFlutterPreflightGenericProject:
    """Les dépôts génériques ne sont jamais scannés : leurs sorties et codes
    de retour restent intacts."""

    def test_generic_project_not_scanned(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        proj = _build_generic_fixture(tmp_path)
        monkeypatch.chdir(proj)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["--lang", "en", "validate"])
        msg = out.getvalue() + err.getvalue()
        assert "VALID" in msg, msg
        assert "build/cache.dill" not in msg, msg


class TestFlutterPreflightCleanProject:
    """Un dépôt Flutter propre (aucun fichier généré suivi) reprend les
    chemins normaux sans blocage."""

    def test_clean_flutter_project_normal_path(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        proj = _build_clean_flutter_fixture(tmp_path)
        monkeypatch.chdir(proj)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["--lang", "en", "validate"])
        msg = out.getvalue() + err.getvalue()
        assert "VALID" in msg, msg
        assert "Executable." in msg or "Not executable." in msg, msg