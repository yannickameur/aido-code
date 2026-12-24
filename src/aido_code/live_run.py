"""Live rendering of one governed run: the single path shared by
``aido run`` and the REPL's ``/run``.

``LiveRunRenderer`` is the ``on_event`` callback handed to
``OrchestratorEngine.run()`` (via ``EngineClient.run``). It renders only
public ``EngineEvent`` fields as they arrive, and ``format_diagnostics``
renders ``RunResult.diagnostics`` and ``RunResult.check_diagnostics``. Nothing here reads Git,
SQLite, ``.ralph`` or subprocess output, classifies backend text, or
infers a cause the engine did not report. Every dynamic value goes
through ``sanitize_for_terminal()``.
"""

from __future__ import annotations

from typing import Any, TextIO

from aido_code.i18n import event_label, t
from aido_code.repl import check_facts, check_output_lines
from aido_code.repl import sanitize_for_terminal as _clean

_METADATA_FIELDS = (
    ("worker", "worker_display_name"),
    ("worker_id", "worker_id"),
    ("provider", "provider"),
    ("backend", "backend"),
    ("profile", "profile_id"),
    ("model", "model"),
    ("tier", "quality_tier"),
    ("effort", "reasoning_effort"),
    ("commit", "commit_sha"),
)


def _get(obj: object, name: str) -> Any:
    return getattr(obj, name, None)


def simplified_event_sentence(event: object, *, lang: str = "en") -> str | None:
    """Return one short sentence from public engine facts, if applicable.

    This is a pure, defensive presentation helper. It deliberately ignores
    arbitrary payload text, including execution output.
    """
    try:
        kind = _get(event, "kind")
        if not isinstance(kind, str):
            return None
        if kind in {"execution.output", "execution.heartbeat", "execution.output_truncated"} or kind.endswith(".selected"):
            return None
        if kind in _DEADLINE_KINDS:
            return _deadline_sentence(event, kind, lang)
        if kind.startswith(("campaign.", "post_merge.")):
            return _campaign_sentence(event, kind, lang)

        worker = _get(event, "worker_display_name")
        worker = _clean(worker) if isinstance(worker, str) and worker.strip() else None
        key = {
            "work_item.started": "simple.work_item.started",
            "work_item.completed": "simple.work_item.completed",
            "work_item.needs_rework": "simple.work_item.needs_rework",
            "qa.started": "simple.qa.started",
            "qa.pass": "simple.qa.pass",
            "qa.fail": "simple.qa.fail",
            "qa.inconclusive": "simple.qa.inconclusive",
            "git.merge_completed": "simple.git.merge_completed",
            "run.interruption_requested": "simple.run.interruption_requested",
            "run.interrupted": "simple.run.interrupted",
        }.get(kind)
        if key is None:
            for phase in ("dev_a", "dev_b", "dev_fix"):
                if kind in (f"{phase}.started", f"{phase}.completed"):
                    key = f"simple.{phase}.{kind.rsplit('.', 1)[1]}" if worker else f"simple.{phase}.neutral"
                    break
        if key is None and kind.endswith(".interrupted"):
            key = "simple.phase.interrupted"
        failure = kind in {
            "work_item.failed", "work_item.blocked", "work_item.waiting",
            "work_item.recovery_required", "dev_a.failed", "dev_b.failed",
            "dev_fix.failed", "qa.failed", "qa.fail", "waiting_for_provider",
        } or any(word in kind.lower() for word in ("failed", "error", "blocked"))
        if key is None and failure:
            key = f"simple.{kind}" if f"simple.{kind}" in _SIMPLE_FAILURE_KEYS else "simple.error"
        if key is None:
            return None

        item = _get(event, "work_item_id")
        payload = _get(event, "payload")
        payload = payload if isinstance(payload, dict) else {}
        facts = []
        if item is not None and (failure or kind == "work_item.started" or kind.endswith(".interrupted")):
            facts.append(t("simple.fact.work_item", lang, value=_clean(item)))
        if worker and (failure or kind.endswith(".interrupted")):
            facts.append(t("simple.fact.worker", lang, value=worker))
        if failure:
            reason = payload.get("blocked_reason") or payload.get("reason")
            eligible = payload.get("wait_eligible_at") or payload.get("eligible_at")
            if reason is not None:
                facts.append(t("simple.fact.reason", lang, value=_clean(reason)))
            if eligible is not None:
                facts.append(t("simple.fact.eligible_at", lang, value=_clean(eligible)))
        sentence = t(key, lang, worker=worker, work_item=_clean(item) if item is not None else t("simple.unknown_item", lang), kind=_clean(kind))
        return sentence + (f" ({'; '.join(facts)})" if facts and kind != "work_item.started" else "")
    except Exception:
        return None


_CAMPAIGN_KINDS = frozenset({
    "campaign.command_started", "campaign.command_finished", "post_merge.passed", "post_merge.failed",
})


def _campaign_sentence(event: object, kind: str, lang: str) -> str | None:
    if kind not in _CAMPAIGN_KINDS:
        return None
    payload = _get(event, "payload")
    payload = payload if isinstance(payload, dict) else {}
    return t(
        f"simple.{kind}", lang,
        command=_clean(payload.get("command_id")), status=_clean(payload.get("status")),
    )


_DEADLINE_KINDS = frozenset({"execution.deadline_extended", "execution.deadline_reached"})


def _deadline_sentence(event: object, kind: str, lang: str) -> str | None:
    payload = _get(event, "payload")
    payload = payload if isinstance(payload, dict) else {}
    if kind == "execution.deadline_extended":
        return t(
            "simple.execution.deadline_extended", lang,
            used=_clean(payload.get("extensions")), maximum=_clean(payload.get("max_extensions")),
        )
    reason = payload.get("reason")
    if reason not in ("no_new_progress", "max_extensions"):
        return None
    return t(f"simple.execution.deadline_{reason}", lang)


_SIMPLE_FAILURE_KEYS = {
    "simple.work_item.failed", "simple.work_item.blocked", "simple.work_item.waiting",
    "simple.work_item.recovery_required", "simple.dev_a.failed", "simple.dev_b.failed",
    "simple.dev_fix.failed", "simple.qa.failed", "simple.waiting_for_provider",
}


def _metadata(event: object) -> str:
    parts = []
    for label, attr in _METADATA_FIELDS:
        value = _get(event, attr)
        if value is not None:
            parts.append(f"{label}={_clean(value)}")
    return " ".join(parts)


def _payload_items(event: object) -> str:
    payload = _get(event, "payload")
    if not isinstance(payload, dict):
        return ""
    return " ".join(f"{_clean(key)}={_clean(value)}" for key, value in sorted(payload.items(), key=lambda kv: str(kv[0])))


def _output_line(event: object) -> str:
    payload = _get(event, "payload")
    payload = payload if isinstance(payload, dict) else {}
    text = payload.get("text")
    stream = payload.get("stream")
    text = "" if text is None else (text if isinstance(text, str) else str(text))
    label = _clean(stream) if stream is not None else "output"
    return f"    [{label}] {_clean(text)}"


def render_event(event: object, *, lang: str = "en") -> str:
    """One display block for one ``EngineEvent``; never raises for a
    well-formed event and tolerates missing/odd fields on a future one."""
    kind = _get(event, "kind")
    work_item = _get(event, "work_item_id")
    if kind == "execution.output":
        return _output_line(event)
    if kind == "execution.heartbeat":
        payload = _get(event, "payload")
        elapsed = payload.get("elapsed_seconds") if isinstance(payload, dict) else None
        suffix = f" (elapsed {_clean(elapsed)}s)" if elapsed is not None else ""
        return f"    {t('event.execution.heartbeat', lang).lower() if lang != 'en' else 'still running'}{suffix}"
    if kind == "execution.output_truncated":
        payload = _get(event, "payload")
        payload = payload if isinstance(payload, dict) else {}
        return (
            f"    {t('event.execution.output_truncated', lang).lower() if lang != 'en' else 'output truncated'}: reason={_clean(payload.get('reason'))} "
            f"delivered_events={_clean(payload.get('delivered_events'))} "
            f"delivered_chars={_clean(payload.get('delivered_chars'))}"
        )
    head = f"[{_clean(kind)}]"
    label = event_label(kind, lang) if lang != "en" else None
    if label is not None:
        head += f" {label}"
    if work_item is not None:
        head += f" {_clean(work_item)}"
    tail = " ".join(part for part in (_metadata(event), _payload_items(event)) if part)
    if kind in _DEADLINE_KINDS:
        sentence = _deadline_sentence(event, kind, lang)
        tail = f"{tail} | {sentence}" if sentence else tail
    return f"{head} {tail}" if tail else head


class LiveRunRenderer:
    """Callable ``on_event`` sink that writes one flushed block per event.

    A presentation failure is swallowed (after one plain-text fallback
    attempt) so it can never abort a governed run."""

    def __init__(self, stream: TextIO, *, lang: str = "en") -> None:
        self._stream = stream
        self._lang = lang
        self.render_errors = 0

    def __call__(self, event: object) -> None:
        try:
            text = render_event(event, lang=self._lang)
        except Exception:
            self.render_errors += 1
            text = f"[unrenderable event: {_clean(type(event).__name__)}]"
        try:
            self._stream.write(text + "\n")
            self._stream.flush()
        except Exception:
            self.render_errors += 1


INTERRUPTED_NOTICE = (
    "Interrupted. Output already shown is preserved. The governed engine state "
    "determines recovery: the next `aido run` (or `/run`) calls the engine's "
    "existing recovery path unchanged. `aido resume` and `/resume` only reopen "
    "a session; they do not recover project execution."
)


def run_interruptibly(client: Any, sink: object | None, interrupt: object | None = None) -> Any | None:
    """The one Ctrl+C handler shared by ``aido run`` and ``/run``: runs
    ``client.run`` and returns its ``RunResult``, or ``None`` after a
    ``KeyboardInterrupt``. AIDO keeps no recovery state of its own; any
    ``*.interrupted`` events the engine emitted were already rendered."""
    try:
        if interrupt is None:
            return client.run(on_event=sink)
        return client.run(on_event=sink, interrupt=interrupt)
    except KeyboardInterrupt:
        return None


def format_diagnostics(diagnostics: object, *, checks: object = (), lang: str = "en") -> str:
    """Render every ``FailureDiagnostic`` and failed QA ``CheckDiagnostic``;
    ``""`` when there are none."""
    entries = list(diagnostics or ())
    failed_checks = list(checks or ())
    if not entries and not failed_checks:
        return ""
    lines = [t("diag.title", lang)]
    for diag in entries:
        try:
            lines.extend(_format_diagnostic(diag, lang=lang))
        except Exception:
            lines.append(f"  {_clean(_get(diag, 'work_item_id'))}: {t('diag.unrenderable', lang)}")
    for check in failed_checks:
        try:
            lines.extend(_format_check(check, lang=lang))
        except Exception:
            lines.append(f"  {_clean(_get(check, 'work_item_id'))}: {t('diag.unrenderable', lang)}")
    return "\n".join(lines)


def _format_check(check: object, *, lang: str) -> list[str]:
    head = (
        f"  {_clean(_get(check, 'work_item_id'))}: {t('diag.check', lang)} "
        f"{_clean(_get(check, 'command_id'))} {_clean(_get(check, 'status'))}"
        + check_facts(_get(check, "duration_ms"), _get(check, "exit_code"))
    )
    if _get(check, "recovered"):
        head += f" ({t('diag.check_recovered', lang)})"
    return [head, *check_output_lines(_get(check, "output_tail") or "")]


def _format_diagnostic(diag: object, *, lang: str = "en") -> list[str]:
    def opt(label: str, attr: str) -> str:
        value = _get(diag, attr)
        return f"{label}={_clean(value)}" if value is not None else ""

    def row(*parts: str) -> str:
        return "    " + " ".join(part for part in parts if part)

    if _get(diag, "recovered"):
        # Resumed successfully: an interruption, not a failure of the run.
        return [
            f"  {_clean(_get(diag, 'work_item_id'))}: {t('diag.resumed_in', lang)} {_clean(_get(diag, 'phase'))}",
            row(opt("worker", "worker_display_name"), opt("worker_id", "worker_id"), opt("provider", "provider")),
            f"    {t('diag.summary', lang)}: {_clean(_get(diag, 'summary'))}",
        ]

    lines = [
        f"  {_clean(_get(diag, 'work_item_id'))}: {t('diag.failed_in', lang)} {_clean(_get(diag, 'phase'))}",
        row(opt("worker", "worker_display_name"), opt("worker_id", "worker_id"), opt("provider", "provider"),
            opt("backend", "backend"), opt("profile", "profile_id"), opt("model", "model")),
        row(opt("execution_status", "execution_status"),
            f"exit_code={_clean(_get(diag, 'exit_code'))}" if _get(diag, "exit_code") is not None else "exit_code=unknown",
            opt("business_verdict", "business_verdict")),
    ]
    if _get(diag, "ralph_termination_reason") is not None or _get(diag, "ralph_iterations") is not None:
        lines.append(row(opt("ralph_termination_reason", "ralph_termination_reason"),
                         opt("ralph_iterations", "ralph_iterations")))
    last_output = _get(diag, "last_output")
    if last_output:
        stream = _get(diag, "last_output_stream")
        label = _clean(stream) if stream is not None else "output"
        lines.append(f"    {t('diag.last_output', lang)} [{label}]: {_clean(last_output)}")
    lines.append(f"    {t('diag.summary', lang)}: {_clean(_get(diag, 'summary'))}")
    lines.append(f"    {t('diag.next_action', lang)}: {_clean(_get(diag, 'next_action'))}")
    failures = _get(diag, "output_delivery_failures")
    if failures:
        lines.append(
            f"    {t('diag.output_display_failures', lang)}: {_clean(failures)} "
            f"(last: {_clean(_get(diag, 'last_output_delivery_error'))})"
        )
    return [line for line in lines if line.strip()]
