"""Update facts presented from a simulated engine report: no network."""

from __future__ import annotations

import asyncio
import io
import threading
from datetime import datetime, timedelta, timezone

import pytest
from orchestrator.engine import ChangeEvidence, Subject, UpdateItem, UpdateReport, UpdateStatus
from textual.widgets import Input

from aido_code import __main__ as entrypoint
from aido_code import engine_client, repl, tui, update_view
from aido_code.session import SessionStore
from aido_code.tui import AidoApp, Message

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _item(name, status, *, latest="2.0", change=ChangeEvidence.NONE, subject=Subject.ENGINE, detail=None):
    return UpdateItem(
        subject=subject, name=name, installed="1.0", latest=latest, status=status, change=change,
        source_url=f"https://example.test/{name}", observed_at=NOW, detail=detail,
    )


def _report() -> UpdateReport:
    return UpdateReport(checked_at=NOW, items=(
        _item("aido-code", UpdateStatus.UPDATE_AVAILABLE, subject=Subject.AIDO_CODE),
        _item("ai-dev-orchestrator", UpdateStatus.INCOMPATIBLE, detail="outside the installed range <2"),
        _item("ollama", UpdateStatus.UP_TO_DATE, latest="1.0", subject=Subject.OLLAMA_RUNTIME),
        _item("qwen:4b", UpdateStatus.UNKNOWN, change=ChangeEvidence.DIGEST_DIFFERS, subject=Subject.LOCAL_MODEL),
        _item("lfm:1b", UpdateStatus.UNKNOWN, latest=None, subject=Subject.LOCAL_MODEL, detail="timeout"),
    ))


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))


@pytest.fixture
def engine(monkeypatch):
    calls = []

    def fake():
        calls.append(1)
        return _report()

    monkeypatch.setattr(engine_client, "check_updates", fake)
    return calls


def test_check_lists_every_item_with_source_and_reason():
    text = "\n".join(update_view.report_lines(_report(), lang="fr"))
    for expected in (
        "aido-code: 1.0 -> 2.0 [mise à jour disponible]", "[incompatible]", "ollama: 1.0 -> 1.0 [à jour]",
        "qwen:4b: 1.0 -> 2.0 [modification détectée]", "lfm:1b: 1.0 -> ? [inconnu]", "timeout",
        "https://example.test/qwen:4b",
    ):
        assert expected in text
    assert "qwen:4b: 1.0 -> 2.0 [mise à jour" not in text


@pytest.mark.parametrize(("report", "expected"), [
    (UpdateReport(items=(), checked_at=NOW, enabled=False), "disabled"),
    (UpdateReport(items=(), checked_at=NOW), "No update information"),
])
def test_opt_out_and_empty_report(report, expected):
    assert expected in update_view.report_lines(report)[0]
    assert update_view.notice_line(report, now=NOW) is None


def test_one_notice_line_once_per_version_and_period():
    line = update_view.notice_line(_report(), now=NOW)
    assert "aido-code 2.0 available" in line and "ai-dev-orchestrator 2.0 is outside" in line
    assert "ollama" not in line and "qwen" not in line and "\n" not in line
    assert update_view.notice_line(_report(), now=NOW + timedelta(hours=23)) is None
    assert update_view.notice_line(_report(), now=NOW + timedelta(hours=25)) == line


def test_a_slow_or_broken_engine_never_delays_or_prints(monkeypatch):
    release = threading.Event()
    shown: list[str] = []

    def slow():
        release.wait(5)
        raise RuntimeError("boom")

    monkeypatch.setattr(engine_client, "check_updates", slow)
    thread = update_view.start_update_notice(shown.append)
    assert thread.daemon and thread.is_alive()
    release.set()
    thread.join(5)
    assert shown == []


def test_version_check_on_the_command_line(engine, capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert entrypoint.main(["version", "--check"]) == 0
    out = capsys.readouterr().out
    assert "AIDO Code           :" in out and "[update available]" in out
    assert engine == [1]


def test_plain_version_and_non_interactive_commands_never_check(engine, capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert entrypoint.main(["version"]) == 0
    entrypoint.main(["-p", "status"])
    entrypoint.main(["status"])
    monkeypatch.setattr("sys.stdin", io.StringIO("/version\n/exit\n"))
    entrypoint.main([])
    capsys.readouterr()
    assert engine == []


def test_engine_failure_is_said_on_an_explicit_check(monkeypatch):
    monkeypatch.setattr(engine_client, "check_updates", lambda: (_ for _ in ()).throw(OSError("x")))
    assert update_view.checked_lines() == ["Update check failed (OSError)."]


@pytest.mark.parametrize("command", ["/version --check", "/v --check"])
def test_repl_check(engine, tmp_path, command):
    state = repl.ReplState(config_path=str(tmp_path / "absent.yaml"), store=SessionStore(tmp_path / "s"))
    out = io.StringIO()
    assert repl.dispatch_line(command, state, io.StringIO(), out, lang="fr")
    assert "modification détectée" in out.getvalue() and engine == [1]


def test_remote_text_cannot_drive_the_terminal(monkeypatch, tmp_path):
    report = UpdateReport(checked_at=NOW, items=(_item("x", UpdateStatus.UPDATE_AVAILABLE, latest="2\x1b[2J"),))
    monkeypatch.setattr(engine_client, "check_updates", lambda: report)
    out = io.StringIO()
    repl.dispatch_line(
        "/version --check", repl.ReplState(store=SessionStore(tmp_path / "s")), io.StringIO(), out,
    )
    assert "\x1b" not in out.getvalue()


@pytest.mark.parametrize("notify", [True, False])
def test_the_terminal_announces_only_when_asked_to(engine, tmp_path, notify):
    async def scenario():
        app = AidoApp(repl.ReplState(store=SessionStore(tmp_path / "s")), "en", notify_updates=notify)
        async with app.run_test() as pilot:
            await pilot.pause(0.3)
            rendered = "\n".join(str(m.render()) for m in app.query(Message))
            assert ("aido-code 2.0 available" in rendered) is notify
            app.query_one("#prompt", Input).focus()

    asyncio.run(scenario())
    assert engine == ([1] if notify else [])


def test_the_real_terminal_front_end_asks_for_notices(monkeypatch, tmp_path):
    seen = {}

    class Stub:
        def __init__(self, state, lang, **kwargs):
            seen.update(kwargs)
            raise SystemExit(0)

    monkeypatch.setattr(tui, "AidoApp", Stub)
    with pytest.raises(SystemExit):
        tui.run_tui(repl.ReplState(store=SessionStore(tmp_path / "s")), "en")
    assert seen == {"notify_updates": True}


def test_frontend_identity_and_engine_range_come_from_metadata(monkeypatch):
    seen = []
    monkeypatch.setattr(engine_client, "requires", lambda name: ["ai-dev-orchestrator<0.3,>=0.2.25", "textual"])
    monkeypatch.setattr(engine_client, "installed_version", lambda name: "0.2.16")
    monkeypatch.setattr(engine_client.OrchestratorEngine, "check_updates", staticmethod(seen.append))

    engine_client.check_updates()

    [frontend] = seen
    assert (frontend.name, frontend.version, frontend.engine_range) == ("aido-code", "0.2.16", "<0.3,>=0.2.25")
