"""Offline tests for the shared live-run path (``aido run`` / ``/run``):
``aido_code.live_run`` plus ``EngineClient.run(on_event=...)``. Fake
engines only; zero real provider or Ralph calls."""

from __future__ import annotations

import io
from types import SimpleNamespace

import pytest

from orchestrator.engine import EngineEvent, RunResult
from orchestrator.engine_events import CheckDiagnostic, FailureDiagnostic

from aido_code.engine_client import EngineClient, EngineCompatibilityError
from aido_code.live_run import LiveRunRenderer, format_diagnostics, render_event, simplified_event_sentence
from aido_code.repl import format_campaign, format_post_merge, format_run


def _event(kind: str, payload: dict | None = None, **fields: object) -> EngineEvent:
    return EngineEvent(
        kind=kind, timestamp="2026-01-01T00:00:00+00:00", project_id="p", mvp_id="m",
        work_item_id="wi-1", payload=payload or {}, **fields,
    )


def _diag(**overrides: object) -> FailureDiagnostic:
    values = dict(
        work_item_id="wi-1", phase="dev_a", execution_id="e1", worker_id="alice",
        worker_display_name="Alice", provider="anthropic", backend="claude", profile_id="default",
        model="m-1", execution_status="failed", exit_code=3, business_verdict="absent",
        ralph_termination_reason="max_iterations", ralph_iterations=5, last_output="boom",
        last_output_stream="stderr", summary="DEV A did not finish", next_action="inspect and rerun",
    )
    values.update(overrides)
    return FailureDiagnostic(**values)


class _FakeEngine:
    def __init__(self, events, result=None) -> None:
        self.events, self.result = events, result or RunResult(1, True, False, ())

    def run(self, *, max_cycles: int = 1, on_event=None) -> RunResult:
        for event in self.events:
            on_event(event)
        return self.result

    def close(self) -> None:
        pass


class TestSharedPath:
    def test_events_render_progressively_before_run_returns(self) -> None:
        out = io.StringIO()
        seen_mid_run: list[str] = []

        class Engine(_FakeEngine):
            def run(self, *, max_cycles=1, on_event=None):
                on_event(_event("work_item.started"))
                seen_mid_run.append(out.getvalue())
                on_event(_event("dev_a.started"))
                seen_mid_run.append(out.getvalue())
                return RunResult(1, True, False, ())

        EngineClient(Engine([])).run(on_event=LiveRunRenderer(out))
        assert "[work_item.started] wi-1" in seen_mid_run[0]
        assert "dev_a.started" not in seen_mid_run[0]
        assert "[dev_a.started]" in seen_mid_run[1]

    def test_client_passes_on_event_through(self) -> None:
        sink = lambda event: None  # noqa: E731
        received = {}

        class Engine(_FakeEngine):
            def run(self, *, max_cycles=1, on_event=None):
                received["on_event"] = on_event
                return RunResult(0, True, False, ())

        EngineClient(Engine([])).run(on_event=sink)
        assert received["on_event"] is sink


class TestRendering:
    def test_metadata_only_from_real_fields(self) -> None:
        line = render_event(_event(
            "dev_a.selected", worker_display_name="Alice", provider="anthropic", backend="claude",
            profile_id="default", model="m-1", quality_tier="HIGH", reasoning_effort="low",
        ))
        for text in ("worker=Alice", "provider=anthropic", "backend=claude", "profile=default",
                     "model=m-1", "tier=HIGH", "effort=low"):
            assert text in line
        assert "commit=" not in line and "worker_id" not in line
        assert "commit=abc123" in render_event(_event("git.merge_completed", commit_sha="abc123"))

    def test_stdout_and_stderr_are_distinguished_without_semantic_labels(self) -> None:
        out = render_event(_event("execution.output", {"stream": "stdout", "text": "running pytest\n"}))
        err = render_event(_event("execution.output", {"stream": "stderr", "text": "oops\n"}))
        assert out == r"    [stdout] running pytest\n"
        assert err == r"    [stderr] oops\n"

    def test_output_preserves_chunk_boundaries_and_line_endings(self) -> None:
        first = render_event(_event("execution.output", {"stream": "stdout", "text": "part"}))
        second = render_event(_event("execution.output", {"stream": "stdout", "text": "ial\n\n"}))
        assert first == "    [stdout] part"
        assert second == r"    [stdout] ial\n\n"

    def test_heartbeat_is_only_still_running_with_elapsed(self) -> None:
        line = render_event(_event("execution.heartbeat", {"elapsed_seconds": 12.5}))
        assert line == "    still running (elapsed 12.5s)"

    def test_truncation_shows_reason_and_counts(self) -> None:
        line = render_event(_event("execution.output_truncated", {
            "reason": "max_chars", "delivered_events": 7, "delivered_chars": 4096}))
        assert "reason=max_chars" in line and "delivered_events=7" in line and "delivered_chars=4096" in line

    def test_all_dynamic_values_are_sanitized(self) -> None:
        esc = "\x1b[31mX\x1b]0;t\x07\r"
        out = io.StringIO()
        renderer = LiveRunRenderer(out)
        renderer(_event("execution.output", {"stream": "std\x1bout", "text": esc}))
        renderer(_event("dev_a.selected", {"k\x1b": esc}, worker_display_name=esc, model=esc))
        renderer(_event("execution.output_truncated", {"reason": esc}))
        assert "\x1b" not in out.getvalue() and "\x07" not in out.getvalue() and "\r" not in out.getvalue()

    def test_unknown_malformed_and_partial_events_do_not_raise(self) -> None:
        out = io.StringIO()
        renderer = LiveRunRenderer(out)
        renderer(_event("future.thing", {"a": 1}))
        renderer(_event("execution.output", {}))
        renderer(_event("execution.heartbeat", {}))
        renderer(_event("execution.output_truncated", None))
        renderer(SimpleNamespace(kind="partial"))
        renderer(object())
        renderer(_event("execution.output", {"text": object(), "stream": None}))
        assert "[future.thing] wi-1 a=1" in out.getvalue()
        assert renderer.render_errors == 0

    def test_broken_stream_never_kills_the_run(self) -> None:
        class Broken:
            def write(self, _text):
                raise BrokenPipeError

            def flush(self) -> None:
                raise BrokenPipeError

        renderer = LiveRunRenderer(Broken())
        EngineClient(_FakeEngine([_event("work_item.started")])).run(on_event=renderer)
        assert renderer.render_errors >= 1

    def test_summary_survives_after_stream(self) -> None:
        result = RunResult(1, True, False, (), events=(_event("work_item.completed"),))
        assert "cycles_run: 1" in format_run(result, include_events=False)
        assert "events:" not in format_run(result, include_events=False)
        assert "events:" in format_run(result)


class TestSimplifiedSentences:
    @pytest.mark.parametrize(("kind", "fr", "en"), [
        ("dev_a.started", "Alice développe…", "Alice is developing…"),
        ("dev_a.completed", "Alice a terminé son développement", "Alice finished development"),
        ("dev_b.started", "Alice vérifie le code…", "Alice is reviewing the code…"),
        ("dev_b.completed", "Alice a terminé sa vérification", "Alice finished reviewing"),
        ("dev_fix.started", "Alice corrige le code…", "Alice is fixing the code…"),
        ("dev_fix.completed", "Alice a terminé sa correction", "Alice finished the fix"),
        ("qa.started", "Tests en cours…", "Tests in progress…"),
        ("qa.pass", "Tests validés", "Tests passed"),
        ("qa.fail", "Tests en échec (tâche : wi-1; worker : Alice)", "Tests failed (task: wi-1; worker: Alice)"),
        ("qa.inconclusive", "Tests non concluants", "Tests inconclusive"),
        ("git.merge_completed", "Fusion du code terminée", "Code merge completed"),
        ("work_item.started", "Nouvelle tâche : wi-1", "New task: wi-1"),
        ("work_item.completed", "Tâche terminée", "Task completed"),
        ("work_item.needs_rework", "Tâche à reprendre", "Task needs rework"),
        ("run.interruption_requested", "Interruption de l'exécution demandée", "Run interruption requested"),
        ("run.interrupted", "Exécution interrompue (tâche : wi-1; worker : Alice)", "Run interrupted (task: wi-1; worker: Alice)"),
    ])
    def test_known_sentences(self, kind, fr, en) -> None:
        event = _event(kind, worker_display_name="Alice")
        assert simplified_event_sentence(event, lang="fr") == fr
        assert simplified_event_sentence(event, lang="en") == en

    def test_missing_worker_has_neutral_text(self) -> None:
        assert simplified_event_sentence(_event("dev_a.started"), lang="fr") == "Développement en cours…"
        assert "Alice" not in simplified_event_sentence(_event("dev_b.completed"), lang="en")

    @pytest.mark.parametrize("kind", [
        "work_item.failed", "work_item.blocked", "work_item.waiting",
        "work_item.recovery_required", "dev_a.failed", "dev_b.failed",
        "dev_fix.failed", "qa.failed", "waiting_for_provider",
    ])
    @pytest.mark.parametrize("lang", ["fr", "en"])
    def test_failure_facts(self, kind, lang) -> None:
        event = _event(kind, {"reason": "quota", "wait_eligible_at": "2026-01-02T10:00Z"}, worker_display_name="Alice")
        sentence = simplified_event_sentence(event, lang=lang)
        for fact in ("wi-1", "Alice", "quota", "2026-01-02T10:00Z"):
            assert fact in sentence

    @pytest.mark.parametrize("kind", ["execution.output", "execution.heartbeat", "execution.output_truncated", "dev_a.selected", "future.selected"])
    def test_suppressed_events(self, kind) -> None:
        assert simplified_event_sentence(_event(kind, {"text": "PRIVATE_REASONING_SENTINEL"})) is None

    def test_unknown_malformed_and_private_data(self) -> None:
        assert simplified_event_sentence(_event("future.failed"), lang="fr") == "Erreur (future.failed) (tâche : wi-1)"
        assert simplified_event_sentence(_event("future.thing")) is None
        assert simplified_event_sentence(SimpleNamespace(kind=42)) is None
        assert simplified_event_sentence(object()) is None
        event = _event("dev_a.failed", {"private_reasoning": "PRIVATE_REASONING_SENTINEL", "reason": "timeout"}, worker_display_name="Alice")
        assert "PRIVATE_REASONING_SENTINEL" not in simplified_event_sentence(event)
        assert "timeout" in simplified_event_sentence(event)
        private = SimpleNamespace(kind="dev_a.started", worker_display_name="Alice", private_reasoning="PRIVATE_REASONING_SENTINEL")
        assert "PRIVATE_REASONING_SENTINEL" not in simplified_event_sentence(private)

    def test_classic_output_unchanged(self) -> None:
        event = _event("dev_a.started", worker_display_name="Alice")
        assert render_event(event) == "[dev_a.started] wi-1 worker=Alice"


class TestDiagnostics:
    def test_every_diagnostic_is_rendered_with_all_facts(self) -> None:
        text = format_diagnostics((_diag(), _diag(work_item_id="wi-2", exit_code=None, last_output=None,
                                                  ralph_termination_reason=None, ralph_iterations=None)))
        for fragment in ("wi-1: failed in dev_a", "worker=Alice", "provider=anthropic", "backend=claude",
                         "model=m-1", "execution_status=failed", "exit_code=3", "business_verdict=absent",
                         "ralph_termination_reason=max_iterations", "ralph_iterations=5",
                         "last output [stderr]: boom", "summary: DEV A did not finish",
                         "next action: inspect and rerun", "wi-2: failed in dev_a", "exit_code=unknown"):
            assert fragment in text
        assert text.count("failed in") == 2
        assert "provider failed" not in text

    def test_diagnostics_are_sanitized_and_appear_in_summary(self) -> None:
        result = RunResult(1, False, False, (), diagnostics=(_diag(summary="\x1b[2Jbad", last_output="a\rb"),))
        text = format_run(result, include_events=False)
        assert "\x1b" not in text and "\r" not in text
        assert "summary: \\x1b[2Jbad" in text


class TestMissingP21Api:
    def test_engine_without_on_event_fails_closed_before_running(self) -> None:
        ran = []

        class Old:
            def run(self, *, max_cycles=1):
                ran.append(True)

        with pytest.raises(EngineCompatibilityError, match="on_event"):
            EngineClient(Old()).run(on_event=lambda e: None)
        assert not ran

    def test_missing_result_diagnostics_or_event_fields_fail_closed(self, monkeypatch) -> None:
        import dataclasses

        import aido_code.engine_client as module

        @dataclasses.dataclass
        class NoDiagnostics:
            cycles_run: int = 0

        monkeypatch.setattr(module, "RunResult", NoDiagnostics)
        with pytest.raises(EngineCompatibilityError, match="RunResult.diagnostics"):
            EngineClient(_FakeEngine([])).run()

    def test_missing_event_field_fails_closed(self, monkeypatch) -> None:
        monkeypatch.setattr(module_events(), "EngineEvent", type("EngineEvent", (), {}))
        with pytest.raises(EngineCompatibilityError, match="EngineEvent fields"):
            EngineClient(_FakeEngine([])).run()


def module_events():
    from orchestrator import engine_events

    return engine_events


def _check(**overrides: object) -> CheckDiagnostic:
    values = dict(
        work_item_id="wi-1", command_id="unit", status="failed", duration_ms=12_300, exit_code=2,
        output_tail="collected 3\nFAILED test_login",
    )
    values.update(overrides)
    return CheckDiagnostic(**values)


class TestCheckCause:
    @pytest.mark.parametrize("lang,label", [("en", "check unit"), ("fr", "contrôle unit")])
    @pytest.mark.parametrize("status,exit_code", [("failed", 2), ("error", None), ("timeout", None)])
    def test_a_failed_check_shows_its_facts_and_the_end_of_its_output(
        self, lang: str, label: str, status: str, exit_code: int | None,
    ) -> None:
        result = RunResult(1, False, False, (), check_diagnostics=(_check(status=status, exit_code=exit_code),))
        text = format_run(result, include_events=False, lang=lang)
        shown = "none" if exit_code is None else exit_code
        assert f"wi-1: {label} {status} 12.3s exit_code={shown}" in text
        assert "    | collected 3\n    | FAILED test_login" in text

    def test_empty_and_long_outputs_and_control_sequences(self) -> None:
        empty = format_diagnostics((), checks=(_check(output_tail=""),))
        assert "check unit failed" in empty and "|" not in empty
        long = format_diagnostics((), checks=(_check(output_tail="\n".join(f"line{i}" for i in range(50))),))
        assert "line29\n" not in long and "    | line30" in long and long.endswith("    | line49")
        hostile = format_diagnostics((), checks=(_check(command_id="u\x1b[2J", output_tail="a\rb\x1b]0;x\x07"),))
        assert "\x1b" not in hostile and "\r" not in hostile and "\x07" not in hostile

    @pytest.mark.parametrize("lang,resumed,failed", [
        ("en", "interrupted then resumed in", "failed in"),
        ("fr", "interrompu puis repris en phase", "échec en phase"),
    ])
    def test_a_recovered_stop_is_not_shown_as_a_failure(self, lang: str, resumed: str, failed: str) -> None:
        recovered = format_diagnostics((_diag(recovered=True),), lang=lang)
        assert f"wi-1: {resumed} dev_a" in recovered
        assert failed not in recovered and "inspect and rerun" not in recovered
        open_failure = format_diagnostics((_diag(),), lang=lang)
        assert f"wi-1: {failed} dev_a" in open_failure and resumed not in open_failure

    def test_a_check_passed_later_says_so(self) -> None:
        text = format_diagnostics((), checks=(_check(recovered=True),), lang="fr")
        assert "(réussi ensuite pendant ce run)" in text


class TestCampaignCause:
    def test_campaign_and_post_merge_name_the_cut_command(self) -> None:
        cut = SimpleNamespace(
            command_id="e2e", required=True, status="timeout", reused=True, duration_ms=600_000,
            exit_code=None, output="booting\x1b[31m\nwaiting for device",
        )
        passed = SimpleNamespace(
            command_id="unit", required=True, status="passed", reused=False, duration_ms=900,
            exit_code=0, output="",
        )
        report = SimpleNamespace(
            stage="post_merge", head_sha="abc", passed=False, commands=(passed, cut), problem=None,
        )
        for text in (format_campaign(report, lang="fr"), format_post_merge(report, lang="fr")):
            assert "600.0s exit_code=none" in text
            assert "    | waiting for device" in text and "\x1b" not in text
        assert "unit (obligatoire): passed 0.9s\n" in format_campaign(report, lang="fr")
