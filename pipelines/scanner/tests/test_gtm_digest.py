"""Unit tests for SALMO Zero-Quota Weekly GTM Proof Digest Generator."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import urllib.request

import httpx
import pytest

from pipelines.scanner import generate_gtm_digest as digest


class _Cursor:
    def __init__(self, rows):
        self._rows = list(rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _FakeDigestConn:
    def __init__(self, kpi_row, settled_rows=None, upcoming_rows=None):
        self.kpi_row = kpi_row
        self.settled_rows = settled_rows or []
        self.upcoming_rows = upcoming_rows or []

    def execute(self, sql: str, params=()):
        norm = " ".join(sql.split())
        if "FROM public.v_salmo_ledger_kpis" in norm:
            return _Cursor([self.kpi_row] if self.kpi_row is not None else [])
        if "settlement_status <> 'PENDING'" in norm:
            return _Cursor(self.settled_rows)
        if "settlement_status = 'PENDING'" in norm:
            return _Cursor(self.upcoming_rows)
        raise AssertionError(f"Unexpected SQL: {norm}")


def test_digest_rendering_accuracy_and_zero_external_http_calls(monkeypatch):
    def forbid_http(*args, **kwargs):
        raise AssertionError("GTM digest must make ZERO external HTTP calls")

    monkeypatch.setattr(httpx, "get", forbid_http)
    monkeypatch.setattr(urllib.request, "urlopen", forbid_http)

    now = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
    conn = _FakeDigestConn(
        kpi_row=(
            6, 18, 1, 0, 0, 0, 5, 0,
            Decimal("6"), Decimal("-2.00"), Decimal("-33.3333"), Decimal("16.67"), Decimal("2.88"), Decimal("1.18"),
        ),
        settled_rows=[
            (
                "E0", "Arsenal", "Chelsea", "ML", None, "HOME",
                "betfair_exchange", Decimal("4.00"), "WIN", Decimal("3.00"), Decimal("2.15"), "abcdef1234567890" * 4,
            ),
            (
                "SP1", "Sevilla", "Betis", "OU", Decimal("2.25"), "OVER",
                "unibet_eu", Decimal("1.95"), "HALF_LOSS", Decimal("-0.50"), Decimal("1.90"), "1234567890abcdef" * 4,
            ),
        ],
        upcoming_rows=[
            (
                "I1", "Inter Milan", "Napoli", now + timedelta(days=2), "ML", None, "HOME",
                "unibet_eu", Decimal("2.18"), Decimal("4.85"), "HIGH_CONFIDENCE", "fedcba0987654321" * 4,
            ),
        ],
    )

    snap = digest.fetch_digest_snapshot(conn, now_utc=now)
    out = digest.render_gtm_digest(snap)

    assert "1W-0HW-0P-0HL-5L" in out
    assert "-2.00 U" in out
    assert "-33.33%" in out
    assert "+1.18%" in out
    assert "sha256:abcdef123456" in out
    assert "sha256:fedcba098765" in out
    assert "https://salmo.dev/en/ledger" in out
    assert "Global English Telegram Channel Broadcast" in out
    assert "https://salmo.dev/en/picks" in out
    assert "https://salmo.dev/id/" not in out
    assert "https://salmo.dev/api/public/proof" in out
    assert "18+" in out
    assert "guaranteed" not in out.lower()


def test_digest_graceful_zero_settled_state():
    now = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
    conn = _FakeDigestConn(kpi_row=None, settled_rows=[], upcoming_rows=[])
    snap = digest.fetch_digest_snapshot(conn, now_utc=now)
    out = digest.render_gtm_digest(snap)
    assert "0W-0HW-0P-0HL-0L" in out
    assert "0.00% (0 settled)" in out
    assert "No picks settled in the last 7 days" in out
    assert "NaN" not in out and "None" not in out


def test_weekly_gtm_digest_workflow_contract():
    wf = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "salmo-weekly-gtm-digest.yml"
    text = wf.read_text(encoding="utf-8")
    assert "'0 8 * * 1'" in text
    assert "workflow_dispatch:" in text
    assert "pip install -r pipelines/archive/requirements.txt" in text
    assert "python pipelines/scanner/generate_gtm_digest.py --help" in text
    assert "pipelines/scanner/generate_gtm_digest.py" in text


def test_telegram_post_is_disabled_without_credentials_or_in_dry_run(monkeypatch):
    def forbid(*args, **kwargs):
        pytest.fail("Telegram network call attempted")
    monkeypatch.setattr(digest, "urlopen", forbid)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHANNEL_ID", raising=False)
    assert digest.post_telegram("unused") is False
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "@test_channel")
    assert digest.post_telegram("unused", dry_run=True) is False
