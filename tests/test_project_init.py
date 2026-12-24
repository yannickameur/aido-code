"""WI-M1.4-06: project bootstrap ``init`` (``aido_code.project_init``).
See ``docs/PROJECT_CONTRACT.md`` §7 and ``ROADMAP.md``, WI-M1.4-06.

Offline only: every case here uses a real ``tmp_path`` directory and a
real, local Git repository — never a network/provider call. Git's own
author/committer identity is supplied via environment variables so
these tests never depend on (or mutate) the host's global Git config.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

from aido_code import __main__ as entrypoint
from aido_code import project_init
from aido_code.engine_plan import build_engine_plan
from aido_code.project_manifest import load_project_manifest
from aido_code.project_resources import resolve_project_resources
from aido_code.roadmap import parse_roadmap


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



@pytest.fixture(autouse=True)
def _hermetic_git_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class TestSuccessfulBootstrap:
    def test_creates_every_expected_file_and_a_git_history(self, tmp_path: Path) -> None:
        exit_code = project_init.run_init(str(tmp_path), "roadmaplab")

        assert exit_code == 0
        target = tmp_path / "roadmaplab"
        assert (target / ".git").is_dir()
        assert (target / ".gitignore").is_file()
        assert (target / "README.md").is_file()
        assert (target / "ROADMAP.md").is_file()
        assert (target / "aido.yaml").is_file()
        assert (target / "resources").is_dir()
        assert (target / "resources" / "README.md").is_file()

        log = _git(["log", "--format=%s"], cwd=target).stdout.strip().splitlines()
        assert log == ["Initialize AIDO project"]

        tracked = set(_git(["ls-files"], cwd=target).stdout.split())
        assert tracked == {".gitignore", "README.md", "ROADMAP.md", "aido.yaml", "resources/README.md", "resources/readiness.yaml"}

        status = _git(["status", "--porcelain"], cwd=target).stdout
        assert status == ""

    def test_scaffold_validates_as_draft_and_not_executable(self, tmp_path: Path) -> None:
        assert project_init.run_init(str(tmp_path), "roadmaplab") == 0
        target = tmp_path / "roadmaplab"

        manifest = load_project_manifest(target / "aido.yaml")
        roadmap = parse_roadmap(manifest.roadmap)
        resolved = resolve_project_resources(manifest, roadmap)

        assert roadmap.milestone.status == "DRAFT"
        assert roadmap.milestone.is_executable is False

        # A "run" gate (WI-M1.4-07) only ever proceeds when is_executable is
        # True — proven False above, so this scaffold's own milestone must
        # never reach an engine/provider call in its current, unedited
        # state. The typed engine plan itself is still buildable (the
        # deeper structural proof of "validate succeeds"): workspace is a
        # real Git work tree by the time this assertion runs.
        plan = build_engine_plan(manifest, roadmap, resolved)
        assert plan.mvp.id == "m1"

    def test_real_cli_validates_and_refuses_draft_run(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert project_init.run_init(str(tmp_path), "roadmaplab") == 0
        target = tmp_path / "roadmaplab"
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        capsys.readouterr()
        monkeypatch.chdir(target)
        monkeypatch.setattr(
            entrypoint.EngineClient, "from_config",
            lambda *args, **kwargs: pytest.fail("DRAFT run constructed an engine"),
        )

        # --lang fr matches the readiness record's language expectation
        assert entrypoint.main(["validate", "--lang", "fr"]) == 0
        assert capsys.readouterr().out == "VALID\nCurrent milestone: DRAFT\nNot executable.\nBudget DEV : 900s, jusqu'à 2 x 300s si progression nouvelle (plafond 1500s).\n"
        assert entrypoint.main(["run", "--lang", "fr"]) != 0
        assert "Not executable" in capsys.readouterr().err

    def test_approved_run_reaches_engine(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        assert project_init.run_init(str(tmp_path), "roadmaplab") == 0
        target = tmp_path / "roadmaplab"
        roadmap_path = target / "ROADMAP.md"
        roadmap_path.write_text(
            roadmap_path.read_text().replace("Status: DRAFT", "Status: APPROVED"),
            encoding="utf-8",
        )
        _set_worker_registry(tmp_path, monkeypatch, REGISTRY_DEV_AND_REVIEW)
        _pin_fake_home(tmp_path, monkeypatch)
        monkeypatch.chdir(target)
        calls: list[object] = []

        class FakeClient:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def run(self, on_event=None):
                calls.append("run")
                return object()

        def fake_from_config(plan, *, worker_registry):
            calls.append(plan)
            assert worker_registry is not None
            return FakeClient()

        monkeypatch.setattr(entrypoint.EngineClient, "from_config", fake_from_config)
        monkeypatch.setattr(entrypoint, "format_run", lambda result, **kw: "RUN COMPLETE")

        # --lang fr matches the readiness record's language expectation
        assert entrypoint.main(["run", "--lang", "fr"]) == 0
        assert calls[0].mvp.id == "m1"
        assert calls[1] == "run"

    def test_project_name_with_spaces_produces_valid_manifest(self, tmp_path: Path) -> None:
        exit_code = project_init.run_init(str(tmp_path), "My Project")

        assert exit_code == 0
        target = tmp_path / "My Project"
        manifest = load_project_manifest(target / "aido.yaml")
        assert manifest.project.name == "My Project"
        assert manifest.project.id == "my-project"

    def test_expands_tilde_in_parent_path(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        exit_code = project_init.run_init("~", "roadmaplab")

        assert exit_code == 0
        assert (tmp_path / "roadmaplab" / "aido.yaml").is_file()


class TestGitMissing:
    def test_scaffold_kept_nonzero_exit_instructions_printed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(project_init.shutil, "which", lambda name: None)

        exit_code = project_init.run_init(str(tmp_path), "roadmaplab")

        assert exit_code != 0
        target = tmp_path / "roadmaplab"
        assert (target / "aido.yaml").is_file()
        assert not (target / ".git").exists()

        err = capsys.readouterr().err
        assert "Git is not installed" in err
        assert "git init -b main" in err
        assert "git add ." in err
        assert 'git commit -m "Initialize AIDO project"' in err


class TestGitStepFailing:
    def test_commit_failure_keeps_scaffold_and_prints_recovery(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    ) -> None:
        real_run = subprocess.run

        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess:
            if len(cmd) >= 2 and cmd[1] == "commit":
                raise subprocess.CalledProcessError(1, cmd, output="", stderr="simulated commit failure")
            return real_run(cmd, **kwargs)

        monkeypatch.setattr(project_init.subprocess, "run", fake_run)

        exit_code = project_init.run_init(str(tmp_path), "roadmaplab")

        assert exit_code != 0
        target = tmp_path / "roadmaplab"
        assert (target / "aido.yaml").is_file()
        assert (target / ".git").is_dir()

        err = capsys.readouterr().err
        assert "Git step 'commit' failed" in err
        assert "simulated commit failure" in err
        assert "git commit -m \"Initialize AIDO project\"" in err


class TestNonemptyTarget:
    def test_refused_no_files_touched(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str],
    ) -> None:
        target = tmp_path / "roadmaplab"
        target.mkdir()
        (target / "existing.txt").write_text("keep me")

        exit_code = project_init.run_init(str(tmp_path), "roadmaplab")

        assert exit_code != 0
        assert set(p.name for p in target.iterdir()) == {"existing.txt"}
        assert (target / "existing.txt").read_text() == "keep me"
        err = capsys.readouterr().err
        assert "already exists and is not empty" in err

    def test_existing_empty_directory_is_allowed(self, tmp_path: Path) -> None:
        target = tmp_path / "roadmaplab"
        target.mkdir()

        exit_code = project_init.run_init(str(tmp_path), "roadmaplab")

        assert exit_code == 0
        assert (target / "aido.yaml").is_file()

    def test_symlink_target_refused(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        real_dir = tmp_path / "elsewhere"
        real_dir.mkdir()
        target = tmp_path / "roadmaplab"
        target.symlink_to(real_dir, target_is_directory=True)

        exit_code = project_init.run_init(str(tmp_path), "roadmaplab")

        assert exit_code != 0
        assert not (real_dir / "aido.yaml").exists()
        err = capsys.readouterr().err
        assert "is a symlink" in err


class TestUnsafeProjectName:
    @pytest.mark.parametrize(
        "name",
        [
            "../evil",
            "..",
            ".",
            "a/b",
            "/absolute",
            ".hidden",
            "-leading-hyphen",
            "trailing-dot.",
            "trailing-space ",
        ],
    )
    def test_rejected(self, tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]) -> None:
        exit_code = project_init.run_init(str(tmp_path), name)

        assert exit_code != 0
        assert list(tmp_path.iterdir()) == []
        err = capsys.readouterr().err
        assert "safe directory name" in err


class TestFlutterProfile:
    """--flutter profile adds Flutter output rules to .gitignore, keeps generic rules."""

    def test_generic_profile_no_flutter_rules(self, tmp_path: Path) -> None:
        assert project_init.run_init(str(tmp_path), "generic") == 0
        target = tmp_path / "generic"
        gitignore = (target / ".gitignore").read_text(encoding="utf-8")
        assert "/.ralph/" in gitignore
        assert ".env" in gitignore
        assert "/build/" not in gitignore
        assert "/.dart_tool/" not in gitignore
        assert "/.idea/" not in gitignore
        assert "*.iml" not in gitignore
        assert "/.flutter-plugins-dependencies" not in gitignore
        assert "profil explicite" not in gitignore

    def test_flutter_profile_adds_root_rules(self, tmp_path: Path) -> None:
        assert project_init.run_init(str(tmp_path), "flutter_proj", flutter=True) == 0
        target = tmp_path / "flutter_proj"
        gitignore = (target / ".gitignore").read_text(encoding="utf-8")
        # Generic rules kept
        assert "/.ralph/" in gitignore
        assert ".env" in gitignore
        # Flutter rules added
        assert "/build/" in gitignore
        assert "/.dart_tool/" in gitignore
        assert "/.idea/" in gitignore
        assert "*.iml" in gitignore
        assert "/.flutter-plugins-dependencies" in gitignore
        assert "profil explicite" in gitignore
        # Sources, tests, resources, pubspec.lock remain tracked (not ignored)
        assert "lib/" not in gitignore
        assert "test/" not in gitignore
        assert "pubspec.lock" not in gitignore


class TestFlutterGitignoreDetection:
    """has_flutter_gitignore / detect_tracked_flutter_files unit checks."""

    def test_has_flutter_gitignore_true(self, tmp_path: Path) -> None:
        (tmp_path / ".gitignore").write_text(
            "/.ralph/\n.env\n# Flutter (profil explicite — ignorés avant le premier commit)\n/build/\n",
            encoding="utf-8",
        )
        assert project_init.has_flutter_gitignore(tmp_path) is True

    def test_has_flutter_gitignore_false_generic(self, tmp_path: Path) -> None:
        (tmp_path / ".gitignore").write_text("/.ralph/\n.env\n.env.*\n", encoding="utf-8")
        assert project_init.has_flutter_gitignore(tmp_path) is False

    def test_has_flutter_gitignore_false_missing(self, tmp_path: Path) -> None:
        assert project_init.has_flutter_gitignore(tmp_path) is False

    def test_detect_tracked_flutter_files(self, tmp_path: Path) -> None:
        """Simulate tracked Flutter-generated files in a git repo."""
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "config", "user.email", "t@e.invalid"], cwd=tmp_path, check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "T"], cwd=tmp_path, check=True,
        )
        # Create tracked Flutter-generated files
        (tmp_path / "build").mkdir()
        (tmp_path / "build" / "cache.dill").write_text("x")
        (tmp_path / ".dart_tool").mkdir()
        (tmp_path / ".dart_tool" / "package_config.json").write_text("{}")
        (tmp_path / ".idea").mkdir()
        (tmp_path / ".idea" / "workspace.xml").write_text("<x/>")
        (tmp_path / "android" / "app.iml").parent.mkdir(parents=True)
        (tmp_path / "android" / "app.iml").write_text("x")
        (tmp_path / ".flutter-plugins-dependencies").write_text("{}")
        # Also a tracked source file that must NOT match
        (tmp_path / "lib" / "main.dart").parent.mkdir()
        (tmp_path / "lib" / "main.dart").write_text("void main() {}")
        (tmp_path / "pubspec.lock").write_text("x")

        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "init"],
            cwd=tmp_path,
            check=True,
            env={**os.environ, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@e.invalid",
                 "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@e.invalid"},
        )

        found = project_init.detect_tracked_flutter_files(tmp_path)
        assert "build/cache.dill" in found
        assert ".dart_tool/package_config.json" in found
        assert ".idea/workspace.xml" in found
        assert "android/app.iml" in found
        assert ".flutter-plugins-dependencies" in found
        # Sources not flagged
        assert "lib/main.dart" not in found
        assert "pubspec.lock" not in found

    def test_detect_tracked_flutter_files_generic_project(self, tmp_path: Path) -> None:
        """A generic project (no Flutter .gitignore) is not scanned."""
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "config", "user.email", "t@e.invalid"], cwd=tmp_path, check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "T"], cwd=tmp_path, check=True,
        )
        (tmp_path / "build" / "cache.dill").parent.mkdir(parents=True)
        (tmp_path / "build" / "cache.dill").write_text("x")
        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "init"],
            cwd=tmp_path,
            check=True,
            env={**os.environ, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@e.invalid",
                 "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@e.invalid"},
        )
        # detect_tracked_flutter_files itself doesn't check .gitignore — it's a
        # pure file-pattern matcher. The "generic project not scanned" guarantee
        # is enforced by the caller (__main__._project_command) via
        # has_flutter_gitignore. Here we just verify the matcher works on paths.
        found = project_init.detect_tracked_flutter_files(tmp_path)
        assert "build/cache.dill" in found  # matcher flags build/ regardless


class TestFlutterTrackedConflict:
    """flutter_tracked_conflict centralise le pré-contrôle : détecte les
    fichiers générés Flutter déjà suivis uniquement pour les dépôts avec
    le profil explicite, jamais pour les dépôts génériques."""

    def _init_repo(self, tmp_path: Path) -> None:
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "config", "user.email", "t@e.invalid"], cwd=tmp_path, check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "T"], cwd=tmp_path, check=True,
        )

    def _commit_all(self, tmp_path: Path) -> None:
        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "init"],
            cwd=tmp_path, check=True,
            env={**os.environ, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@e.invalid",
                 "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@e.invalid"},
        )

    def test_flutter_conflict_none_for_generic_project(self, tmp_path: Path) -> None:
        """Un dépôt générique (pas de profil Flutter) n'est jamais scanné,
        même s'il contient des fichiers générés suivis."""
        (tmp_path / ".gitignore").write_text("/.ralph/\n.env\n.env.*\n", encoding="utf-8")
        (tmp_path / "build" / "cache.dill").parent.mkdir(parents=True)
        (tmp_path / "build" / "cache.dill").write_text("x")
        self._init_repo(tmp_path)
        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
        self._commit_all(tmp_path)
        assert project_init.flutter_tracked_conflict(tmp_path) is None

    def test_flutter_conflict_none_when_no_tracked_files(self, tmp_path: Path) -> None:
        """Profil Flutter mais aucun fichier généré suivi : pas de conflit."""
        (tmp_path / ".gitignore").write_text(
            "/.ralph/\n.env\n# Flutter (profil explicite — ignorés avant le premier commit)\n/build/\n",
            encoding="utf-8",
        )
        self._init_repo(tmp_path)
        (tmp_path / "lib" / "main.dart").parent.mkdir(parents=True)
        (tmp_path / "lib" / "main.dart").write_text("void main() {}")
        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
        self._commit_all(tmp_path)
        assert project_init.flutter_tracked_conflict(tmp_path) is None

    def test_flutter_conflict_returns_tracked_paths(self, tmp_path: Path) -> None:
        """Profil Flutter avec fichiers générés suivis : retourne les chemins."""
        (tmp_path / ".gitignore").write_text(
            "/.ralph/\n.env\n# Flutter (profil explicite — ignorés avant le premier commit)\n/build/\n/.dart_tool/\n",
            encoding="utf-8",
        )
        self._init_repo(tmp_path)
        (tmp_path / ".dart_tool").mkdir()
        (tmp_path / ".dart_tool" / "package_config.json").write_text("{}")
        (tmp_path / "lib" / "main.dart").parent.mkdir(parents=True)
        (tmp_path / "lib" / "main.dart").write_text("void main() {}")
        # Fichiers générés suivis malgré le .gitignore (ajout forcé, comme
        # dans le dépôt fixture).
        subprocess.run(
            ["git", "add", "--force", ".dart_tool/package_config.json"],
            cwd=tmp_path, check=True,
        )
        subprocess.run(["git", "add", "lib/main.dart"], cwd=tmp_path, check=True)
        self._commit_all(tmp_path)
        found = project_init.flutter_tracked_conflict(tmp_path)
        assert found is not None
        assert ".dart_tool/package_config.json" in found
        assert "lib/main.dart" not in found
