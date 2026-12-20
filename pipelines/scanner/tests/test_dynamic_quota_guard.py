"""Unit & mock tests for 85% Quota Guard Hard Ceiling (80% scanner stop, 80-85% settlement, >=15% buffer).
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
        if "pg_try_advisory_xact_lock" in norm:
            return _FakeCursor([(True,)])
        if "SELECT EXISTS" in norm and "FROM public.salmo_ops_runs" in norm:
            return _FakeCursor([(False,)])
        if "pg_advisory_xact_lock" in norm or norm == "SET TRANSACTION READ ONLY":
            return _FakeCursor([])
        if "SELECT clock_timestamp() AT TIME ZONE 'UTC'" in norm:
            return _FakeCursor([(datetime.now(timezone.utc).replace(tzinfo=None),)])
        if "FROM public.api_quota_ledger" in norm and "provider='oddspapi'" in norm and "WITH utc" in norm:
            return _FakeCursor([(self.op_used, self.op_limit, self.op_reported, 0, 0, 0, 212)])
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
    default_free = providers.resolve_quota_policy({})
    assert default_free.scanner_hard_stop_pct == 80
    assert default_free.hard_stop_pct == 85
    assert default_free.oddspapi_budget == 250
    assert default_free.oddspapi_scanner_cap == 200  # 80%
    assert default_free.oddspapi_settlement_cap == 212  # 85% (leaves 38 = 15.2% buffer)
    assert default_free.oddspapi_budget - default_free.oddspapi_settlement_cap >= 38
    assert default_free.the_odds_api_budget == 500
    assert default_free.the_odds_api_scanner_cap == 400  # 80%
    assert default_free.the_odds_api_settlement_cap == 425  # 85% (leaves 75 = 15.0% buffer)
    assert default_free.the_odds_api_budget - default_free.the_odds_api_settlement_cap >= 75

    free = providers.resolve_quota_policy(
        {
            "ODDSPAPI_MONTHLY_BUDGET": "250",
            "THE_ODDS_API_MONTHLY_BUDGET": "500",
            "SCANNER_HARD_STOP_PCT": "80",
            "QUOTA_HARD_STOP_PCT": "85",
        }
    )
    assert free.oddspapi_scanner_cap == 200
    assert free.oddspapi_settlement_cap == 212
    assert free.the_odds_api_scanner_cap == 400
    assert free.the_odds_api_settlement_cap == 425

    upgraded = providers.resolve_quota_policy(
        {
            "ODDSPAPI_MONTHLY_BUDGET": "2000",
            "THE_ODDS_API_MONTHLY_BUDGET": "20000",
            "SCANNER_HARD_STOP_PCT": "80",
            "QUOTA_HARD_STOP_PCT": "85",
        }
    )
    assert upgraded.oddspapi_scanner_cap == 1600
    assert upgraded.oddspapi_settlement_cap == 1700
    assert upgraded.the_odds_api_scanner_cap == 16000
    assert upgraded.the_odds_api_settlement_cap == 17000


def test_throttle_plan_scenarios_55pct_70pct_and_80pct_scanner_hard_stop():
    mid_month = date(2026, 12, 14)  # ~45.2% of December elapsed (days_remaining=18)
    all_leagues = list(LEAGUES.keys())

    # 1. Quota at 44% (110/250 OddsPapi, 220/500 TOA) -> normal full capacity
    op_44 = providers.compute_throttle_plan(110, 250, 80, provider="oddspapi", today_utc=mid_month, base_max_calls=18, leagues=all_leagues)
    assert op_44.mode == "normal"
    assert op_44.skip_scan is False
    assert op_44.effective_max_calls == 18
    assert len(op_44.selected_leagues) == 15

    toa_44 = providers.compute_throttle_plan(220, 500, 80, provider="the_odds_api", today_utc=mid_month, base_max_calls=10, leagues=all_leagues)
    assert toa_44.mode == "normal"
    assert toa_44.skip_scan is False
    assert toa_44.effective_max_calls == 10

    # 2. Light throttle at >= 55% with burn_ratio >= 1.15x (140/250 = 56% on Dec 14 -> ~1.24x burn)
    op_56 = providers.compute_throttle_plan(140, 250, 80, provider="oddspapi", today_utc=date(2026, 12, 7), base_max_calls=12, leagues=all_leagues)
    assert op_56.mode in ("throttled_light", "throttled_eco")
    assert op_56.skip_scan is False
    assert op_56.effective_max_calls <= 8

    # 3. Eco throttle at >= 70% (175/250 OddsPapi, 350/500 TOA) -> throttled_eco (top 5 High-Disparity)
    op_70 = providers.compute_throttle_plan(175, 250, 80, provider="oddspapi", today_utc=mid_month, base_max_calls=12, leagues=all_leagues)
    assert op_70.mode == "throttled_eco"
    assert op_70.skip_scan is False
    assert op_70.effective_max_calls == 6
    assert len(op_70.selected_leagues) == 5

    toa_70 = providers.compute_throttle_plan(350, 500, 80, provider="the_odds_api", today_utc=mid_month, base_max_calls=10, leagues=all_leagues)
    assert toa_70.mode == "throttled_eco"
    assert toa_70.skip_scan is False
    assert toa_70.effective_max_calls <= 5
    assert len(toa_70.selected_leagues) <= 5

    # 4. Scanner hard-stop at 80% (200/250 OddsPapi, 400/500 TOA) -> hard_stop graceful skip
    op_80 = providers.compute_throttle_plan(200, 250, 80, provider="oddspapi", today_utc=mid_month, base_max_calls=12, leagues=all_leagues)
    assert op_80.mode == "hard_stop"
    assert op_80.skip_scan is True
    assert op_80.effective_max_calls == 0

    toa_80 = providers.compute_throttle_plan(400, 500, 80, provider="the_odds_api", today_utc=mid_month, base_max_calls=10, leagues=all_leagues)
    assert toa_80.mode == "hard_stop"
    assert toa_80.skip_scan is True
    assert toa_80.effective_max_calls == 0


def test_scanner_hard_stop_80pct_graceful_skip_exits_zero_with_zero_api_calls(monkeypatch):
    monkeypatch.setenv("ODDSPAPI_MONTHLY_BUDGET", "250")
    monkeypatch.setenv("THE_ODDS_API_MONTHLY_BUDGET", "500")
    monkeypatch.setenv("SCANNER_HARD_STOP_PCT", "80")
    monkeypatch.setenv("QUOTA_HARD_STOP_PCT", "85")
    monkeypatch.setenv("ODDSPAPI_API_KEY", "mock-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.delenv("ODDSPAPI_PAUSED", raising=False)
    monkeypatch.setattr(scan, "send_admin_alert", lambda *_: False)
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    # Both providers at exact 80% (200/250 & 400/500) -> scanner stops strictly at 80%
    conn = _DynamicQuotaConn(op_used=200, op_reported=200, toa_used=400, toa_reported=400)

    def forbid_http(*args, **kwargs):
        raise AssertionError("No external HTTP call is allowed once 80% scanner hard-stop is reached!")

    monkeypatch.setattr(providers.httpx, "get", forbid_http)
    monkeypatch.setattr(scan, "configure", lambda: None)

    @contextmanager
    def fake_connect():
        yield conn

    monkeypatch.setattr(scan, "connect", fake_connect)
    monkeypatch.setattr(scan, "record_run", lambda *a, **kw: None)
    monkeypatch.setattr(sys, "argv", ["scan", "--days", "7", "--mode", "full", "--provider", "auto", "--max-calls", "12"])

    exit_code = scan.main()
    assert exit_code == 0, "Scanner 80% hard-stop must skip gracefully with exit code 0"
    assert conn.ledger_rows == []


def test_settlement_continues_at_82pct_and_all_stop_strictly_at_85pct(monkeypatch):
    monkeypatch.setenv("ODDSPAPI_MONTHLY_BUDGET", "250")
    monkeypatch.setenv("THE_ODDS_API_MONTHLY_BUDGET", "500")
    monkeypatch.setenv("SCANNER_HARD_STOP_PCT", "80")
    monkeypatch.setenv("QUOTA_HARD_STOP_PCT", "85")
    monkeypatch.setenv("ODDSPAPI_API_KEY", "mock-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)
    monkeypatch.setattr(settle_picks, "odds_papi_quota_alert", lambda *_: None)

    # 82% used on both providers: 205/250 OddsPapi, 410/500 The Odds API (inside 80-85% settlement slot)
    conn_82 = _DynamicQuotaConn(op_used=205, op_reported=205, toa_used=410, toa_reported=410)

    # 1. Scanner MUST be blocked at 82% (>= 80% scanner stop)
    with pytest.raises(providers.OddsPapiQuotaStop):
        providers.check_local_oddspapi_quota(conn_82, is_settlement=False)
    with pytest.raises(providers.TheOddsApiQuotaStop):
        providers.check_local_the_odds_api_quota(conn_82, is_settlement=False)

    # 2. The Odds API settlement `/scores/` (cost 2 -> 412 <= 425) MUST SUCCEED at 82%!
    called_urls: list[str] = []

    def fake_get(url, **_):
        called_urls.append(url)
        if url.endswith("/scores/"):
            return httpx.Response(200, json=[], headers={"x-requests-used": "412", "x-requests-remaining": "88"})
        if url.endswith("/account"):
            return httpx.Response(
                200,
                json={
                    "current_subscription_id": "sub1",
                    "subscriptions": [{"subscription_id": "sub1", "is_active": True, "request_count": 205, "request_limit": 250}],
                },
            )
        if url.endswith("/scores"):
            return httpx.Response(200, json={"status": "finished", "homeScore": 2, "awayScore": 1})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)

    toa_payload, _ = providers.request(
        conn_82, "the_odds_api", "/sports/soccer_epl/scores/", uuid4(), 10, {"daysFrom": 3}, "mock-toa"
    )
    assert toa_payload == []
    assert any(u.endswith("/scores/") for u in called_urls)

    # 3. OddsPapi Tier-3 settlement `/account` + `/scores` MUST ALSO SUCCEED at 82% (205/250 <= 212)!
    run_id = uuid4()
    state: dict = {}
    allowed = settle_picks._ensure_oddspapi_account_snapshot(conn_82, run_id, "mock-op", providers.request, state)
    assert allowed is True
    op_payload, _ = providers.request(
        conn_82, "oddspapi", "/scores", run_id, 12, {"fixtureId": "fix-123"}, "mock-op"
    )
    assert op_payload["homeScore"] == 2
    assert any(u.endswith("/scores") for u in called_urls)

    # 4. At 85% hard ceiling (212/250 OddsPapi & 425/500 TOA -> >=15% untouched buffer), BOTH settlement & scanner MUST STOP (exit 0)!
    conn_85 = _DynamicQuotaConn(op_used=212, op_reported=212, toa_used=425, toa_reported=425)
    with pytest.raises(providers.OddsPapiQuotaStop):
        providers.check_local_oddspapi_quota(conn_85, is_settlement=True)
    with pytest.raises(providers.TheOddsApiQuotaStop):
        providers.check_local_the_odds_api_quota(conn_85, is_settlement=True)

    # Even settle_pending_picks with an overdue OddsPapi/TOA fixture exits cleanly without touching remaining 15%+ buffer
    calls: list[str] = []

    class _SettleAt85Conn(_DynamicQuotaConn):
        def commit(self):
            calls.append("commit")

        def execute(self, sql: str, params=()):
            norm = " ".join(sql.split())
            if "FROM public.salmo_picks_ledger" in norm and "settlement_status = 'PENDING'" in norm:
                ko = datetime.now(timezone.utc) - timedelta(hours=5)
                return _FakeCursor([
                    ("pick-85", "fix-85", "E0", ko, "Arsenal", "Chelsea", "ML", None, "HOME", 2.0, "oddspapi"),
                ])
            return super().execute(sql, params)

    conn_85_settle = _SettleAt85Conn(op_used=212, op_reported=212, toa_used=425, toa_reported=425)
    monkeypatch.setattr(providers.httpx, "get", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("No HTTP allowed at 85%!")))
    monkeypatch.setattr(settle_picks, "configure", lambda: None)
    monkeypatch.setattr(settle_picks, "record_run", lambda *a, **kw: None)

    @contextmanager
    def fake_settle_connect():
        yield conn_85_settle

    def fake_notify_settlement(conn, settled_ids):
        assert conn is conn_85_settle
        assert settled_ids == []
        calls.append("notify_settlement")

    monkeypatch.setattr(settle_picks, "connect", fake_settle_connect)
    monkeypatch.setattr(settle_picks, "notify_settlement", fake_notify_settlement)
    monkeypatch.setattr(sys, "argv", ["settle_picks"])
    assert settle_picks.main() == 0
    assert calls == ["commit", "notify_settlement"]
    assert conn_85_settle.ledger_rows == []


def test_pre_api_fixture_deduplication_skips_already_sealed_leagues_with_zero_credits(monkeypatch):
    monkeypatch.setenv("THE_ODDS_API_MONTHLY_BUDGET", "500")
    monkeypatch.setenv("SCANNER_HARD_STOP_PCT", "80")
    monkeypatch.setenv("QUOTA_HARD_STOP_PCT", "85")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    now = datetime.now(timezone.utc) + timedelta(minutes=30)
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
    assert "vars.SCANNER_HARD_STOP_PCT || '80'" in text
    assert "vars.QUOTA_HARD_STOP_PCT || '85'" in text
