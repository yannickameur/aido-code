"""Presents the engine's update report. No network, no decision: every fact and
status comes from ``OrchestratorEngine.check_updates()``."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from aido_code import engine_client
from aido_code.i18n import t

#: A version is announced once per period, the engine's own cache duration.
NOTICE_PERIOD = timedelta(hours=24)
_NOTIFIED = ("update_available", "incompatible")


def _status_text(item: object, lang: str) -> str:
    if item.change.value == "digest_differs":
        return t("updates.digest_differs", lang)
    return t(f"updates.status.{item.status.value}", lang)


def report_lines(report: object, *, lang: str = "en") -> list[str]:
    """Every item with its status, source and, when unknown, the reason."""
    if not report.enabled:
        return [t("updates.disabled", lang)]
    if not report.items:
        return [t("updates.none", lang)]
    lines = [t("updates.title", lang)]
    for item in report.items:
        lines.append(
            f"  {item.name}: {item.installed or '?'} -> {item.latest or '?'} [{_status_text(item, lang)}]"
        )
        if item.detail:
            lines.append(f"      {item.detail}")
        if item.source_url:
            observed = item.observed_at.strftime("%Y-%m-%d %H:%M %Z")
            cached = t("updates.cached", lang) if item.from_cache else ""
            lines.append(f"      {t('updates.source', lang, url=item.source_url, at=observed)}{cached}")
    return lines


def checked_lines(*, lang: str = "en") -> list[str]:
    """``--check``: an explicit request, so a failure is said, not hidden."""
    try:
        report = engine_client.check_updates()
    except Exception as exc:
        return [t("updates.failed", lang, error=type(exc).__name__)]
    return report_lines(report, lang=lang)


def _notices_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".local" / "state"
    return root / "aido" / "update-notices.json"


def _recent_notices(path: Path, now: datetime) -> dict[str, str]:
    try:
        entries = json.loads(path.read_text())
        return {
            key: value for key, value in entries.items()
            if timedelta(0) <= now - datetime.fromisoformat(value) < NOTICE_PERIOD
        }
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _remember(path: Path, entries: dict[str, str]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
        try:
            with os.fdopen(descriptor, "w") as handle:
                json.dump(entries, handle)
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
    except OSError:
        pass  # At worst the same version is announced again.


def notice_line(report: object, *, lang: str = "en", now: datetime | None = None) -> str | None:
    """One line for the versions not yet announced, else ``None``."""
    now = now or datetime.now(timezone.utc)
    path = _notices_path()
    seen = _recent_notices(path, now)
    fresh = []
    for item in report.items:
        key = f"{item.subject.value}:{item.name}:{item.latest}"
        if item.status.value not in _NOTIFIED or key in seen:
            continue
        seen[key] = now.isoformat()
        fresh.append(t(f"updates.notice.{item.status.value}", lang, name=item.name, version=item.latest))
    if not fresh:
        return None
    _remember(path, seen)
    return t("updates.notice", lang, items=", ".join(fresh))


def start_update_notice(show: Callable[[str], None], *, lang: str = "en") -> threading.Thread:
    """Checks on a daemon thread: the terminal never waits and never sees an error."""

    def check() -> None:
        try:
            line = notice_line(engine_client.check_updates(), lang=lang)
            if line is not None:
                show(line)
        except Exception:
            pass  # A notice is never worth disturbing the session.

    thread = threading.Thread(target=check, daemon=True, name="aido-update-notice")
    thread.start()
    return thread
