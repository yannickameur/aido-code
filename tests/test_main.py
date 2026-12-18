"""WI-M1.3-01: CLI launch argument validation. WI-M1.4-06 adds ``init``
dispatch (the actual scaffolding behavior lives in
``tests/test_project_init.py``; this file only proves ``main()`` routes
to it correctly).

An unrecognized CLI launch argument (flag or positional) is rejected
with a clear message and a standard non-zero exit code, never silently
ignored and never a traceback. A normal, no-argument launch is
now creates a frontend session. M2 adds resume and continue; --resume/-r
remain unsupported (see docs/CLI_SPEC.md, ROADMAP.md "M2").

Offline only: project-command loading/repl.run()/run_init() are stubbed so
no real project/provider/Ralph/filesystem call happens anywhere in this
file.
"""

from __future__ import annotations

from aido_code import __main__ as entrypoint


def test_main_valid_no_argument_launch_is_unchanged(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint, "load_project_command_context", lambda *a, **k: object())
    ran: dict[str, bool] = {}
    monkeypatch.setattr(entrypoint, "run", lambda *a, **k: ran.__setitem__("called", True))

    exit_code = entrypoint.main([])

    assert exit_code == 0
    assert ran.get("called") is True
    assert capsys.readouterr().err == ""


def test_main_rejects_unrecognized_flag(capsys) -> None:
    exit_code = entrypoint.main(["--bogus"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "--bogus" in err


def test_main_rejects_unrecognized_positional_argument(capsys) -> None:
    exit_code = entrypoint.main(["frobnicate"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "frobnicate" in err


def test_main_dispatches_init_to_run_init(monkeypatch, capsys) -> None:
    calls: dict[str, tuple[str, str]] = {}

    def fake_run_init(parent_path: str, project_name: str) -> int:
        calls["args"] = (parent_path, project_name)
        return 0

    monkeypatch.setattr(entrypoint, "run_init", fake_run_init)

    exit_code = entrypoint.main(["init", "/tmp/parent", "myproject"])

    assert exit_code == 0
    assert calls["args"] == ("/tmp/parent", "myproject")


def test_main_dispatches_init_with_flutter_to_run_init(monkeypatch, capsys) -> None:
    calls: dict[str, object] = {}

    def fake_run_init(parent_path: str, project_name: str, *, flutter: bool = False) -> int:
        calls["args"] = (parent_path, project_name)
        calls["flutter"] = flutter
        return 0

    monkeypatch.setattr(entrypoint, "run_init", fake_run_init)

    exit_code = entrypoint.main(["init", "--flutter", "/tmp/parent", "myflutter"])

    assert exit_code == 0
    assert calls["args"] == ("/tmp/parent", "myflutter")
    assert calls["flutter"] is True


def test_main_init_flutter_flag_position_independent(monkeypatch, capsys) -> None:
    calls: dict[str, object] = {}

    def fake_run_init(parent_path: str, project_name: str, *, flutter: bool = False) -> int:
        calls["flutter"] = flutter
        return 0

    monkeypatch.setattr(entrypoint, "run_init", fake_run_init)

    # --flutter after project name still recognised
    exit_code = entrypoint.main(["init", "/tmp/parent", "myflutter", "--flutter"])
    assert exit_code == 0
    assert calls["flutter"] is True


def test_main_init_propagates_nonzero_exit_from_run_init(monkeypatch) -> None:
    monkeypatch.setattr(entrypoint, "run_init", lambda *a, **k: 1)

    exit_code = entrypoint.main(["init", "/tmp/parent", "myproject"])

    assert exit_code == 1


def test_main_init_rejects_wrong_argument_count(capsys) -> None:
    exit_code = entrypoint.main(["init", "only-one-arg"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "usage" in err.lower()


def test_main_init_wrong_argument_count_reflects_aido_invocation(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", ["/usr/local/bin/aido", "init", "only-one-arg"])

    exit_code = entrypoint.main(["init", "only-one-arg"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "usage: aido init [--flutter] <parent-path> <project-name>" in err
    assert "aido-code" not in err


def test_main_init_wrong_argument_count_reflects_aido_code_invocation(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", ["/usr/local/bin/aido-code", "init", "only-one-arg"])

    exit_code = entrypoint.main(["init", "only-one-arg"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "usage: aido-code init [--flutter] <parent-path> <project-name>" in err


def test_main_validate_wrong_argument_count_reflects_aido_invocation(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", ["/usr/local/bin/aido", "validate", "extra"])

    exit_code = entrypoint.main(["validate", "extra"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "usage: aido validate" in err
    assert "aido-code" not in err


def test_main_run_wrong_argument_count_reflects_aido_code_invocation(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", ["/usr/local/bin/aido-code", "run", "extra"])

    exit_code = entrypoint.main(["run", "extra"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "usage: aido-code run" in err


def test_main_unrecognized_argument_reflects_aido_invocation(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", ["/usr/local/bin/aido", "frobnicate"])

    exit_code = entrypoint.main(["frobnicate"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "aido only accepts" in err
    assert "aido-code only accepts" not in err


def test_main_unrecognized_argument_reflects_aido_code_invocation(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", ["/usr/local/bin/aido-code", "frobnicate"])

    exit_code = entrypoint.main(["frobnicate"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "aido-code only accepts" in err


def test_main_program_name_falls_back_when_argv0_is_empty(monkeypatch, capsys) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", ["", "frobnicate"])

    exit_code = entrypoint.main(["frobnicate"])

    assert exit_code != 0
    err = capsys.readouterr().err
    assert "aido only accepts" in err


def test_program_name_falls_back_when_argv0_is_empty(monkeypatch) -> None:
    monkeypatch.setattr(entrypoint.sys, "argv", [""])

    assert entrypoint._program_name() == "aido"


def test_main_init_handles_filesystem_error_without_traceback(tmp_path, capsys) -> None:
    parent_file = tmp_path / "not-a-directory"
    parent_file.write_text("keep me")

    exit_code = entrypoint.main(["init", str(parent_file), "myproject"])

    assert exit_code != 0
    assert parent_file.read_text() == "keep me"
    err = capsys.readouterr().err
    assert "could not initialize project" in err
    assert "Traceback" not in err
