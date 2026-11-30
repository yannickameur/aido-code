"""WI-M4-01: request input is validated before interactive setup."""

from __future__ import annotations

import io

import pytest

from aido_code import __main__ as entrypoint


class Input(io.StringIO):
    def __init__(self, value: str = "", *, tty: bool = False):
        super().__init__(value)
        self.tty = tty
        self.reads = 0

    def isatty(self) -> bool:
        return self.tty

    def read(self, *args, **kwargs) -> str:
        self.reads += 1
        return super().read(*args, **kwargs)


@pytest.fixture
def isolated(monkeypatch):
    calls = []
    monkeypatch.delenv("AIDO_LANG", raising=False)
    monkeypatch.setattr(entrypoint, "_prompt_command", lambda request, lang: calls.append((request, lang)) or 0)
    monkeypatch.setattr(entrypoint, "SessionStore", lambda *a, **k: pytest.fail("session access"))
    monkeypatch.setattr(entrypoint, "_run_interactive", lambda *a, **k: pytest.fail("interactive access"))
    monkeypatch.setattr(entrypoint, "load_project_command_context", lambda *a, **k: pytest.fail("project access"))
    return calls


def test_argument_precedes_stdin_and_preserves_lang(isolated, monkeypatch, capsys):
    stream = Input("ignored", tty=True)
    monkeypatch.setattr(entrypoint.sys, "stdin", stream)
    assert entrypoint.main(["--lang", "fr", "-p", "  status  "]) == 0
    assert isolated == [("status", "fr")]
    assert stream.reads == 0
    assert capsys.readouterr() == ("", "")


def test_pipe_reads_to_eof(isolated, monkeypatch, capsys):
    stream = Input(" \nstatus\n ")
    monkeypatch.setattr(entrypoint.sys, "stdin", stream)
    assert entrypoint.main(["-p", "--lang=en"]) == 0
    assert isolated == [("status", "en")]
    assert stream.reads == 1
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("args,value,tty", [
    (["-p", ""], "ignored", False),
    (["-p", "  "], "ignored", False),
    (["-p", "one\ntwo"], "ignored", False),
    (["-p", "status", "extra"], "ignored", False),
    (["-p", "--bogus"], "ignored", False),
    (["-p"], "", False),
    (["-p"], " \n ", False),
    (["-p"], "one\ntwo", False),
    (["-p"], "status", True),
])
def test_invalid_request_is_usage_error(isolated, monkeypatch, capsys, args, value, tty):
    stream = Input(value, tty=tty)
    monkeypatch.setattr(entrypoint.sys, "stdin", stream)
    assert entrypoint.main(args) == 2
    assert isolated == []
    out, err = capsys.readouterr()
    assert out == ""
    assert "usage:" in err
    if tty or len(args) > 1:
        assert stream.reads == 0


@pytest.mark.parametrize("error", [OSError("broken pipe"), UnicodeError("bad encoding"), ValueError("closed stdin")])
def test_read_error_is_io_error(isolated, monkeypatch, capsys, error):
    stream = Input()
    monkeypatch.setattr(stream, "read", lambda: (_ for _ in ()).throw(error))
    monkeypatch.setattr(entrypoint.sys, "stdin", stream)
    assert entrypoint.main(["-p"]) == 1
    assert isolated == []
    out, err = capsys.readouterr()
    assert out == ""
    assert "could not read request" in err


def test_interrupt_during_request_read(isolated, monkeypatch, capsys):
    class InterruptedInput(Input):
        def read(self):
            raise KeyboardInterrupt

    monkeypatch.setattr(entrypoint.sys, "stdin", InterruptedInput())
    assert entrypoint.main(["-p"]) == 130
    assert isolated == []
    assert capsys.readouterr() == ("", entrypoint.INTERRUPTED_NOTICE + "\n")


@pytest.mark.parametrize("request_text", [
    "don't run the project",
    "ne continue pas le projet",
    "run the project and show status",
    "show status and lancer le projet",
    "continue the project 不要",
    "status and delete everything",
    "status workers",
    "which workers are available?",
    "why is WI-01 waiting?",
    "hello",
    "\x1b[2Jhello",
])
def test_unsupported_intent_never_opens_project(monkeypatch, capsys, request_text):
    monkeypatch.setattr(entrypoint, "load_project_command_context", lambda *a: pytest.fail("project access"))
    monkeypatch.setattr(entrypoint, "build_status_output", lambda *a, **k: pytest.fail("status access"))
    monkeypatch.setattr(entrypoint.EngineClient, "from_config", lambda *a, **k: pytest.fail("engine access"))
    assert entrypoint.main(["-p", request_text]) == 2
    out, err = capsys.readouterr()
    assert not out
    assert "unsupported request" in err
    assert "\x1b" not in err
