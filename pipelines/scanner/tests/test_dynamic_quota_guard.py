"""Unit & mock tests for Phase 6 Dynamic Quota Guard, Auto-Throttling, 90% Hard-Stop, 10% Settlement Reserve & Dedup.
Strictly 0 live external HTTP calls.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys
from uuid import uuid4

import httpx
import pytest

from pipelines.scanner import providers, run_7day_scan as scan, settle_picks
from pipelines.scanner.league_registry import LEAGUES


class _FakeCursor:
    def __init__(self, rows=None):
        self._rows = list(rows or [])

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class _DynamicQuotaConn:
    def __init__(
        self,
        *,
        op_used: int = 0,
        op_reported: int = 0,
        op_limit: int = 250,
        toa_used: int = 0,
        toa_reported: int = 0,
        toa_limit: int = 500,
        existing_same_provider: list[tuple] | None = None,
        existing_cross_provider: list[tuple] | None = None,
    ):
        self.op_used = op_used
        self.op_reported = op_reported
        self.op_limit = op_limit
        self.toa_used = toa_used
        self.toa_reported = toa_reported
        self.toa_limit = toa_limit
        self.existing_same_provider = list(existing_same_provider or [])
        self.existing_cross_provider = list(existing_cross_provider or [])
        self.ledger_rows: list[dict] = []
        self._next_id = 1

    @contextmanager
    def transaction(self):
        yield self

    def execute(self, sql: str, params=()):
        norm = " ".join(sql.split())
        if "pg_advisory_xact_lock" in norm or norm == "SET TRANSACTION READ ONLY":
            return _FakeCursor([])
        if "SELECT clock_timestamp() AT TIME ZONE 'UTC'" in norm:
            return _FakeCursor([(datetime.now(timezone.utc).replace(tzinfo=None),)])
        if "FROM public.api_quota_ledger" in norm and "provider='oddspapi'" in norm and "WITH utc" in norm:
            return _FakeCursor([(self.op_used, self.op_limit, self.op_reported, 0, 0, 0, 230)])
        if "FROM public.api_quota_ledger" in norm and "provider = 'oddspapi'" in norm and "SUM(cost_units)" in norm:
            return _FakeCursor([(self.op_used,)])
        if "FROM public.api_quota_ledger" in norm and "provider='the_odds_api'" in norm and "WITH utc" in norm:
            return _FakeCursor([(self.toa_used, self.toa_reported, self.toa_limit)])
        if "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s AND cost_units > 0" in norm:
            provider, scan_id = params
            c = sum(1 for r in self.ledger_rows if r["provider"] == provider and r["scan_id"] == scan_id and r["cost"] > 0)
            return _FakeCursor([(c,)])
        if "SELECT reported_count, reported_limit, created_at FROM public.api_quota_ledger" in norm:
            return _FakeCursor([(self.op_reported, self.op_limit, datetime.now(timezone.utc))])
        if "SELECT consumed, reserved, safe_limit FROM public.quota_state" in norm:
            return _FakeCursor([])
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger WHERE provider=%s AND created_at >=" in norm:
            return _FakeCursor([(0,)])
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger WHERE provider=%s AND month_key=%s" in norm:
            provider = params[0]
            base = self.op_used if provider == "oddspapi" else self.toa_used
            delta = sum(r["cost"] for r in self.ledger_rows if r["provider"] == provider)
            return _FakeCursor([(base + delta,)])
        if "SELECT reported_count, reported_limit FROM public.api_quota_ledger WHERE provider=%s" in norm:
            provider = params[0]
            if provider == "the_odds_api" and self.toa_reported > 0:
                return _FakeCursor([(self.toa_reported, self.toa_limit)])
            return _FakeCursor([])
        if "INSERT INTO public.api_quota_ledger" in norm:
            provider, endpoint, month, run, cost = params
            rid = self._next_id
            self._next_id += 1
            self.ledger_rows.append({"id": rid, "provider": provider, "endpoint": endpoint, "scan_id": run, "cost": cost})
            return _FakeCursor([(rid,)])
        if "UPDATE public.api_quota_ledger" in norm:
            return _FakeCursor([])
        if "INSERT INTO public.salmo_ops_runs" in norm:
            return _FakeCursor([])
        if "SELECT fixture_key, market, selection FROM public.salmo_picks_ledger" in norm:
            requested = set(params[0]) if params else set()
            matched = [row for row in self.existing_same_provider if not requested or row[0] in requested]
            return _FakeCursor(matched)
        if "SELECT league_code, kickoff_utc, home_team, away_team, market, selection FROM public.salmo_picks_ledger" in norm:
            code = params[0] if params else None
            matched = [row for row in self.existing_cross_provider if code is None or row[0] == code]
            return _FakeCursor(matched)
        if "FROM archive.matches_canonical" in norm or "FROM archive.team_aliases" in norm:
            return _FakeCursor([])
        raise AssertionError(f"Unexpected SQL: {norm}")


def test_dynamic_quota_policy_reads_github_vars_and_scales_on_upgrade():
    free = providers.resolve_quota_policy(
        {"ODDSPAPI_MONTHLY_BUDGET": "250", "THE_ODDS_API_MONTHLY_BUDGET": "500", "QUOTA_HARD_STOP_PCT": "90"}
    )
    assert free.oddspapi_budget == 250
    assert free.oddspapi_scanner_cap == 225  # 90%
    assert free.oddspapi_settlement_cap == 245  # reserves 10% for settlement
    assert free.the_odds_api_budget == 500
    assert free.the_odds_api_scanner_cap == 450  # 90%
    assert free.the_odds_api_settlement_cap == 485  # reserves 10% for settlement

    upgraded = providers.resolve_quota_policy(
        {"ODDSPAPI_MONTHLY_BUDGET": "2000", "THE_ODDS_API_MONTHLY_BUDGET": "20000", "QUOTA_HARD_STOP_PCT": "90"}
    )
    assert upgraded.oddspapi_scanner_cap == 1800
    assert upgraded.oddspapi_settlement_cap == 1960
    assert upgraded.the_odds_api_scanner_cap == 18000
    assert upgraded.the_odds_api_settlement_cap == 19985


def test_throttle_plan_scenarios_50pct_80pct_and_90pct_hard_stop():
    mid_month = date(2026, 12, 16)  # ~51.6% of December elapsed
    all_leagues = list(LEAGUES.keys())

    # 1. Quota at 50% (125/250 OddsPapi, 250/500 TOA) -> normal full capacity
    op_50 = providers.compute_throttle_plan(125, 250, 90, provider="oddspapi", today_utc=mid_month, base_max_calls=12, leagues=all_leagues)
    assert op_50.mode == "normal"
    assert op_50.skip_scan is False
    assert op_50.effective_max_calls == 12
    assert len(op_50.selected_leagues) == 10

    toa_50 = providers.compute_throttle_plan(250, 500, 90, provider="the_odds_api", today_utc=mid_month, base_max_calls=10, leagues=all_leagues)
    assert toa_50.mode == "normal"
    assert toa_50.skip_scan is False
    assert toa_50.effective_max_calls == 10

    # 2. Quota at 80% (200/250 OddsPapi, 400/500 TOA) -> throttled_eco (cuts calls & prioritizes High-Disparity)
    op_80 = providers.compute_throttle_plan(200, 250, 90, provider="oddspapi", today_utc=mid_month, base_max_calls=12, leagues=all_leagues)
    assert op_80.mode == "throttled_eco"
    assert op_80.skip_scan is False
    assert op_80.effective_max_calls == 6
    assert len(op_80.selected_leagues) == 5

    toa_80 = providers.compute_throttle_plan(400, 500, 90, provider="the_odds_api", today_utc=mid_month, base_max_calls=10, leagues=all_leagues)
    assert toa_80.mode == "throttled_eco"
    assert toa_80.skip_scan is False
    assert toa_80.effective_max_calls == 5
    assert len(toa_80.selected_leagues) == 5

    # 3. Quota at 90% (225/250 OddsPapi, 450/500 TOA) -> hard_stop graceful skip
    op_90 = providers.compute_throttle_plan(225, 250, 90, provider="oddspapi", today_utc=mid_month, base_max_calls=12, leagues=all_leagues)
    assert op_90.mode == "hard_stop"
    assert op_90.skip_scan is True
    assert op_90.effective_max_calls == 0

    toa_90 = providers.compute_throttle_plan(450, 500, 90, provider="the_odds_api", today_utc=mid_month, base_max_calls=10, leagues=all_leagues)
    assert toa_90.mode == "hard_stop"
    assert toa_90.skip_scan is True
    assert toa_90.effective_max_calls == 0


def test_hard_stop_90pct_graceful_skip_exits_zero_with_zero_api_calls(monkeypatch):
    monkeypatch.setenv("ODDSPAPI_MONTHLY_BUDGET", "250")
    monkeypatch.setenv("THE_ODDS_API_MONTHLY_BUDGET", "500")
    monkeypatch.setenv("QUOTA_HARD_STOP_PCT", "90")
    monkeypatch.setenv("ODDSPAPI_API_KEY", "mock-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.delenv("ODDSPAPI_PAUSED", raising=False)
    monkeypatch.setattr(scan, "send_admin_alert", lambda *_: False)
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    # Both providers at 90% (225/250 & 450/500)
    conn = _DynamicQuotaConn(op_used=225, op_reported=225, toa_used=450, toa_reported=450)

    def forbid_http(*args, **kwargs):
        raise AssertionError("No external HTTP call is allowed once 90% hard-stop is reached!")

    monkeypatch.setattr(providers.httpx, "get", forbid_http)
    monkeypatch.setattr(scan, "configure", lambda: None)

    @contextmanager
    def fake_connect():
        yield conn

    monkeypatch.setattr(scan, "connect", fake_connect)
    monkeypatch.setattr(scan, "record_run", lambda *a, **kw: None)
    monkeypatch.setattr(sys, "argv", ["scan", "--days", "7", "--mode", "full", "--provider", "auto", "--max-calls", "12"])

    exit_code = scan.main()
    assert exit_code == 0, "Hard-stop 90% must skip gracefully with exit code 0"
    assert conn.ledger_rows == []


def test_settlement_continues_at_92pct_using_reserved_10pct_budget(monkeypatch):
    monkeypatch.setenv("ODDSPAPI_MONTHLY_BUDGET", "250")
    monkeypatch.setenv("THE_ODDS_API_MONTHLY_BUDGET", "500")
    monkeypatch.setenv("QUOTA_HARD_STOP_PCT", "90")
    monkeypatch.setenv("ODDSPAPI_API_KEY", "mock-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)
    monkeypatch.setattr(settle_picks, "odds_papi_quota_alert", lambda *_: None)

    # Configuring a higher budget must not override the account limit.
    assert providers.quota_available(199, 0, 0, 0, 199, 200, 200, 1, is_settlement=True)
    assert not providers.quota_available(200, 0, 0, 0, 200, 200, 200, 1, is_settlement=True)

    # 92% used on both providers: 230/250 OddsPapi, 460/500 The Odds API
    conn_92 = _DynamicQuotaConn(op_used=230, op_reported=230, toa_used=460, toa_reported=460)

    # 1. Scanner MUST be blocked at 92%
    with pytest.raises(providers.OddsPapiQuotaStop):
        providers.check_local_oddspapi_quota(conn_92, is_settlement=False)
    with pytest.raises(providers.TheOddsApiQuotaStop):
        providers.check_local_the_odds_api_quota(conn_92, is_settlement=False)

    # 2. The Odds API settlement `/scores/` (cost 2 -> 462 <= 485) MUST SUCCEED at 92%!
    called_urls: list[str] = []

    def fake_get(url, **_):
        called_urls.append(url)
        if url.endswith("/scores/"):
            return httpx.Response(200, json=[], headers={"x-requests-used": "462", "x-requests-remaining": "38"})
        if url.endswith("/account"):
            return httpx.Response(
                200,
                json={
                    "current_subscription_id": "sub1",
                    "subscriptions": [{"subscription_id": "sub1", "is_active": True, "request_count": 230, "request_limit": 250}],
                },
            )
        if url.endswith("/scores"):
            return httpx.Response(200, json={"status": "finished", "homeScore": 2, "awayScore": 1})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)

    toa_payload, _ = providers.request(
        conn_92, "the_odds_api", "/sports/soccer_epl/scores/", uuid4(), 10, {"daysFrom": 3}, "mock-toa"
    )
    assert toa_payload == []
    assert any(u.endswith("/scores/") for u in called_urls)

    # 3. OddsPapi Tier-3 settlement `/account` + `/scores` MUST ALSO SUCCEED at 92% (230/250 <= 245)!
    run_id = uuid4()
    state: dict = {}
    allowed = settle_picks._ensure_oddspapi_account_snapshot(conn_92, run_id, "mock-op", providers.request, state)
    assert allowed is True
    op_payload, _ = providers.request(
        conn_92, "oddspapi", "/scores", run_id, 12, {"fixtureId": "fix-123"}, "mock-op"
    )
    assert op_payload["homeScore"] == 2
    assert any(u.endswith("/scores") for u in called_urls)


def test_pre_api_fixture_deduplication_skips_already_sealed_leagues_with_zero_credits(monkeypatch):
    monkeypatch.setenv("THE_ODDS_API_MONTHLY_BUDGET", "500")
    monkeypatch.setenv("QUOTA_HARD_STOP_PCT", "90")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    now = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)
    ko_1 = now + timedelta(hours=8)
    ko_2 = now + timedelta(hours=10)

    # I1 has 1 upcoming event that is ALREADY sealed; E0 has 1 unsealed upcoming event
    conn = _DynamicQuotaConn(
        toa_used=50,
        toa_reported=50,
        existing_same_provider=[("the_odds_api:evt-i1-sealed", "ML", "HOME")],
    )
    odds_urls: list[str] = []

    def fake_get(url, **_):
        if url.endswith("/sports"):
            return httpx.Response(
                200,
                json=[
                    {"key": LEAGUES["I1"].sport_key, "active": True},
                    {"key": LEAGUES["E0"].sport_key, "active": True},
                ],
            )
        if url.endswith(f"/{LEAGUES['I1'].sport_key}/events"):
            return httpx.Response(
                200,
                json=[{"id": "evt-i1-sealed", "commence_time": ko_1.isoformat(), "home_team": "Inter", "away_team": "Milan"}],
            )
        if url.endswith(f"/{LEAGUES['E0'].sport_key}/events"):
            return httpx.Response(
                200,
                json=[{"id": "evt-e0-new", "commence_time": ko_2.isoformat(), "home_team": "Arsenal", "away_team": "Chelsea"}],
            )
        if url.endswith("/odds"):
            odds_urls.append(url)
            return httpx.Response(200, json=[], headers={"x-requests-used": "51", "x-requests-remaining": "449"})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    _, report = scan.fetch_scan_boards(
        conn, uuid4(), ["I1", "E0"], 10, "the_odds_api",
        mode="ml-booster", start=now, end=now + timedelta(days=7),
    )
    assert report["skipped_deduplicated_leagues"] == ["I1"]
    assert report["billable_calls_used"] == 1
    assert len(odds_urls) == 1
    assert LEAGUES["E0"].sport_key in odds_urls[0]


def test_workflow_wires_dynamic_quota_github_variables():
    wf_path = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "salmo-prematch-scan-and-settle.yml"
    text = wf_path.read_text(encoding="utf-8")
    assert "vars.ODDSPAPI_MONTHLY_BUDGET" in text
    assert "vars.THE_ODDS_API_MONTHLY_BUDGET" in text
    assert "vars.QUOTA_HARD_STOP_PCT" in text
