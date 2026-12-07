"""Kiro facts stay engine-owned in both terminal surfaces."""

from orchestrator.engine import ProviderSnapshot, QuotaWindowSnapshot, WorkerSnapshot

from aido_code.repl import format_provider_quotas, format_workers
from aido_code.tui import format_quota_line


def test_kiro_known_and_unknown_credit_facts() -> None:
    known = ProviderSnapshot("kiro", True, "available", days_remaining=12,
                             daily_credit_allowance=5.0, daily_credit_remaining=2.5)
    unknown = ProviderSnapshot("kiro", False, "credit_balance_unknown")
    assert "days remaining: 12" in format_provider_quotas((known,))
    assert "daily credits remaining: 2.5 / 5.0" in format_provider_quotas((known,))
    assert "daily credits remaining: unknown / unknown" in format_provider_quotas((unknown,))
    assert "credit_balance_unknown" in format_provider_quotas((unknown,))
    assert "days remaining 12" in format_quota_line(known, "en")
    assert "daily credits remaining unknown/unknown" in format_quota_line(unknown, "en")


def test_kiro_probe_keeps_reset_and_unavailability_reason() -> None:
    snapshot = ProviderSnapshot(
        "kiro", False, "credit_balance_unknown",
        quota_windows=(QuotaWindowSnapshot("free_credits", None, None, "2030-01-02T03:04:00+00:00", "test"),),
    )
    assert "reset" in format_quota_line(snapshot, "en")
    assert "2030-01-02T03:04:00+00:00" in format_provider_quotas((snapshot,))
    worker = WorkerSnapshot("kiro", "Kiro", True, "kiro", "kiro", ("development",), 60,
                            "standard", "qwen3-coder-next")
    assert "probe=credit_balance_unknown" in format_workers((worker,), {"kiro": snapshot})
    failed = ProviderSnapshot("kiro", False, "probe_error: unavailable")
    assert "days remaining unknown" in format_quota_line(failed, "en")
