"""Unit tests for 30-Day Zero-Waste Quota Optimizer (0 live API calls)."""
from __future__ import annotations

from calendar import monthrange
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from pipelines.scanner import providers, run_7day_scan as scan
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


class _QuotaConn:
    def __init__(
        self,
        *,
        op_used: int = 0,
        toa_used: int = 0,
        existing_same: list[tuple] | None = None,
        existing_cross: list[tuple] | None = None,
    ):
        self.op_used = op_used
        self.toa_used = toa_used
        self.existing_same = list(existing_same or [])
        self.existing_cross = list(existing_cross or [])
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
            return _FakeCursor([(self.op_used, 250, self.op_used, 0, 0, 0, 212)])
        if "FROM public.api_quota_ledger" in norm and "provider = 'oddspapi'" in norm and "SUM(cost_units)" in norm:
            return _FakeCursor([(self.op_used,)])
        if "FROM public.api_quota_ledger" in norm and "provider='the_odds_api'" in norm and "WITH utc" in norm:
            return _FakeCursor([(self.toa_used, self.toa_used, 500)])
        if "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s AND cost_units > 0" in norm:
            provider, scan_id = params
            c = sum(1 for r in self.ledger_rows if r["provider"] == provider and r["scan_id"] == scan_id and r["cost"] > 0)
            return _FakeCursor([(c,)])
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger WHERE provider=%s AND month_key=%s" in norm:
            provider = params[0]
            base = self.op_used if provider == "oddspapi" else self.toa_used
            delta = sum(r["cost"] for r in self.ledger_rows if r["provider"] == provider)
            return _FakeCursor([(base + delta,)])
        if "SELECT reported_count, reported_limit, created_at FROM public.api_quota_ledger" in norm:
            return _FakeCursor([(self.op_used, 250, datetime.now(timezone.utc))])
        if "SELECT consumed, reserved, safe_limit FROM public.quota_state" in norm:
            return _FakeCursor([])
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger WHERE provider=%s AND created_at >=" in norm:
            return _FakeCursor([(0,)])
        if "SELECT reported_count, reported_limit FROM public.api_quota_ledger WHERE provider=%s" in norm:
            provider = params[0]
            if provider == "the_odds_api" and self.toa_used > 0:
                return _FakeCursor([(self.toa_used, 500)])
            return _FakeCursor([])
        if "INSERT INTO public.api_quota_ledger" in norm:
            provider, endpoint, month, run, cost = params
            rid = self._next_id
            self._next_id += 1
            self.ledger_rows.append({"id": rid, "provider": provider, "endpoint": endpoint, "scan_id": run, "cost": cost})
            return _FakeCursor([(rid,)])
        if "UPDATE public.api_quota_ledger" in norm:
            return _FakeCursor([])
        if "SELECT fixture_key, market, selection FROM public.salmo_picks_ledger" in norm:
            requested = set(params[0]) if params else set()
            return _FakeCursor([r for r in self.existing_same if not requested or r[0] in requested])
        if "SELECT league_code, kickoff_utc, home_team, away_team, market, selection FROM public.salmo_picks_ledger" in norm:
            code = params[0] if params else None
            return _FakeCursor([r for r in self.existing_cross if code is None or r[0] == code])
        raise AssertionError(f"Unexpected SQL: {norm}")


def test_oddspapi_skips_entire_scan_during_empty_week_with_zero_requests(monkeypatch, tmp_path):
    """International break / empty midweek: 0 fixtures in 72h window => 0 OddsPapi calls (saves 12 req)."""
    monkeypatch.setenv("ODDSPAPI_API_KEY", "mock-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.delenv("ODDSPAPI_PAUSED", raising=False)
    monkeypatch.setattr(scan, "DEFAULT_CACHE_DIR", tmp_path)
    monkeypatch.setattr(scan.time, "sleep", lambda _: None)
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    frozen_now = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)

    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen_now if tz is None else frozen_now.astimezone(tz)

    monkeypatch.setattr(scan, "datetime", _FrozenDatetime)
    now = frozen_now + timedelta(minutes=30)
    conn = _QuotaConn(op_used=36, toa_used=40)
    oddspapi_calls: list[str] = []

    def fake_get(url, **_):
        if "oddspapi" in url:
            oddspapi_calls.append(url)
            raise AssertionError(f"OddsPapi MUST NOT be called when 0 fixtures exist: {url}")
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": lg.sport_key, "active": True} for lg in LEAGUES.values()])
        if url.endswith("/events"):
            return httpx.Response(200, json=[])  # Empty international break / no midweek fixtures
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    boards, report = scan.fetch_scan_boards(
        conn, uuid4(), list(LEAGUES.keys()), 12, "oddspapi",
        mode="full", start=now, end=now + timedelta(days=3),
    )
    assert boards == []
    assert oddspapi_calls == []
    assert report["billable_calls_used"] == 0
    assert report["preflight_skipped"] is True
    assert report["skipped_batches_count"] == 3
    assert len(report["skipped_empty_schedule_leagues"]) == 15
    assert sum(r["cost"] for r in conn.ledger_rows) == 0


def test_oddspapi_packs_only_active_unsealed_leagues_into_single_batch(monkeypatch, tmp_path):
    """Partial midweek: 3 unsealed leagues (E1, I2, E2), 2 already sealed (I1, E0), 5 empty => 1 batch (6 req saved!)."""
    monkeypatch.setenv("ODDSPAPI_API_KEY", "mock-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.delenv("ODDSPAPI_PAUSED", raising=False)
    monkeypatch.setattr(scan, "DEFAULT_CACHE_DIR", tmp_path)
    monkeypatch.setattr(scan.time, "sleep", lambda _: None)
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    frozen_now = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)

    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen_now if tz is None else frozen_now.astimezone(tz)

    monkeypatch.setattr(scan, "datetime", _FrozenDatetime)
    now = frozen_now + timedelta(minutes=30)
    ko = now + timedelta(hours=30)

    conn = _QuotaConn(
        op_used=24,
        toa_used=30,
        existing_cross=[
            ("I1", ko, "Inter", "Napoli", "ML", "HOME"),
            ("E0", ko, "Arsenal", "Chelsea", "ML", "HOME"),
        ],
    )
    oddspapi_odds_calls: list[dict] = []

    def fake_get(url, *, params=None, **_):
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": lg.sport_key, "active": True} for lg in LEAGUES.values()])
        if url.endswith(f"/{LEAGUES['I1'].sport_key}/events"):
            return httpx.Response(200, json=[{"id": "ev-i1", "commence_time": ko.isoformat(), "home_team": "Inter", "away_team": "Napoli"}])
        if url.endswith(f"/{LEAGUES['E0'].sport_key}/events"):
            return httpx.Response(200, json=[{"id": "ev-e0", "commence_time": ko.isoformat(), "home_team": "Arsenal", "away_team": "Chelsea"}])
        for active_code in ("E1", "I2", "E2"):
            if url.endswith(f"/{LEAGUES[active_code].sport_key}/events"):
                return httpx.Response(
                    200,
                    json=[{"id": f"ev-{active_code}", "commence_time": ko.isoformat(), "home_team": "Home Club", "away_team": "Away Club"}],
                )
        if url.endswith("/events"):
            return httpx.Response(200, json=[])
        if url.endswith("/account"):
            return httpx.Response(
                200,
                json={
                    "subscriptions": [{
                        "is_active": True,
                        "request_count": 24,
                        "request_limit": 250,
                        "bookmakers": ["pinnacle", *scan.SOFT_SLUGS[:5]],
                    }]
                },
            )
        if url.endswith("/odds-by-tournaments"):
            oddspapi_odds_calls.append(dict(params or {}))
            return httpx.Response(200, json=[])
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    _, report = scan.fetch_scan_boards(
        conn, uuid4(), list(LEAGUES.keys()), 12, "oddspapi",
        mode="full", start=now, end=now + timedelta(days=3),
    )
    assert report["batches"] == [["E1", "I2", "E2"]]
    assert report["skipped_batches_count"] == 2
    assert set(report["skipped_deduplicated_leagues"]) == {"I1", "E0"}
    assert len(report["skipped_empty_schedule_leagues"]) == 10
    # Only 1 batch x 6 bookmakers = 6 billable calls instead of 12!
    assert report["billable_calls_used"] == 6
    assert len(oddspapi_odds_calls) == 6
    expected_tids = ",".join(str(LEAGUES[c].tournament) for c in ("E1", "I2", "E2"))
    assert all(c["tournamentIds"] == expected_tids for c in oddspapi_odds_calls)


def test_the_odds_api_cross_provider_normalized_dedup_skips_with_zero_credits(monkeypatch):
    """If OddsPapi already sealed E2 'Bolton vs Wycombe', TOA skips 'Bolton FC vs Wycombe FC' with 0 credits."""
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    now = datetime.now(timezone.utc) + timedelta(minutes=30)
    ko = now + timedelta(hours=10)
    conn = _QuotaConn(
        toa_used=60,
        existing_cross=[("E2", ko, "Bolton", "Wycombe", "ML", "HOME")],
    )

    def fake_get(url, **_):
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": LEAGUES["E2"].sport_key, "active": True}])
        if url.endswith(f"/{LEAGUES['E2'].sport_key}/events"):
            return httpx.Response(
                200,
                json=[{"id": "toa-e2-1", "commence_time": ko.isoformat(), "home_team": "Bolton FC", "away_team": "Wycombe FC"}],
            )
        raise AssertionError(f"/odds MUST NOT be called when league already sealed: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    _, report = scan.fetch_scan_boards(
        conn, uuid4(), ["E2"], 10, "the_odds_api",
        mode="ml-booster", start=now, end=now + timedelta(days=3),
    )
    assert report["skipped_deduplicated_leagues"] == ["E2"]
    assert report["preflight_skipped"] is True
    assert report["billable_calls_used"] == 0


def test_optimal_kickoff_windows_and_workflow_schedule_sync():
    # Phase 10.8B: Midweek Tue (1) & Sun (6) => 3d; Weekend Thu (3), Fri (4), Sat (5) => 4d
    assert providers.recommended_scan_days(1) == 3
    assert providers.recommended_scan_days(2) == 3
    assert providers.recommended_scan_days(3) == 4
    assert providers.recommended_scan_days(4) == 4
    assert providers.recommended_scan_days(5) == 4
    assert providers.recommended_scan_days(6) == 3

    wf_path = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "salmo-prematch-scan-and-settle.yml"
    text = wf_path.read_text(encoding="utf-8")
    # Scheduled steps must use tight 3d/4d windows (no wasteful 7d scheduled scans)
    assert "--days 4 --mode full --provider auto --max-calls 18" in text
    assert "--days 3 --mode ml-booster --max-calls 8" in text
    assert "--days 4 --mode ml-booster --max-calls 8" in text
    assert "--days 7 --mode full" not in text
    assert "--days 7 --mode ml-booster" not in text


@pytest.mark.parametrize("year,month", [(2026, 11), (2026, 12)])
def test_30_day_full_month_quota_simulation_never_exhausts_and_protects_settlement(year, month):
    """
    Simulate an entire 30/31-day calendar month under BOTH realistic operation AND high-burn stress
    (extra manual dispatches mid-month), proving:
      1. OddsPapi scanner strictly stays <= 200/250 (80%), settlement <= 212/250 (85%), preserving >=15% buffer (38 req).
      2. The Odds API scanner strictly stays <= 400/500 (80%), settlement <= 425/500 (85%), preserving >=15% buffer (75 credits).
      3. Published leagues (6 GO + 1 Pilot) are strictly prioritized over Shadow leagues during throttling.
    """
    days_in_month = monthrange(year, month)[1]
    all_leagues = list(LEAGUES.keys())

    # Scenario A: Realistic month (midweek Tuesday skips ~50% empty; weekend Fri/Sat full; daily settlement 2 TOA credits)
    op_used, toa_used = 0, 0
    op_scanner_total, toa_scanner_total = 0, 0
    op_settlement_total, toa_settlement_total = 0, 0
    tue_idx = 0

    for d in range(1, days_in_month + 1):
        day = date(year, month, d)
        wd = day.weekday()
        if wd in providers.ODDSPAPI_SCHEDULED_WEEKDAYS:
            plan = providers.compute_throttle_plan(
                op_used, 250, 80, provider="oddspapi", today_utc=day, base_max_calls=18, leagues=all_leagues
            )
            if not plan.skip_scan:
                # 15-slot 2x/wk (Fri/Sat): up to 3 batches (18 req)
                cost = min(18, plan.effective_max_calls)
                op_used += cost
                op_scanner_total += cost
        if wd in providers.THE_ODDS_API_SCHEDULED_WEEKDAYS:
            plan = providers.compute_throttle_plan(
                toa_used, 500, 80, provider="the_odds_api", today_utc=day, base_max_calls=8, leagues=all_leagues
            )
            if not plan.skip_scan:
                # Realistic pre-flight: Tue ~4 leagues, Thu ~8 leagues, Sun ~6 leagues (capped by plan)
                demand = 4 if wd == 1 else (8 if wd == 3 else 6)
                cost = min(demand, plan.effective_max_calls)
                toa_used += cost
                toa_scanner_total += cost
        # Daily settlement: ~2 TOA credits on matchdays (Sat/Sun/Mon/Thu), 0 on idle days
        if wd in (0, 3, 5, 6):
            toa_used += 2
            toa_settlement_total += 2

    assert op_scanner_total <= 200
    assert op_used <= 212
    assert toa_scanner_total <= 400
    assert toa_used <= 425
    # Verify realistic monthly savings stay comfortably well below caps
    assert op_scanner_total <= 180
    assert toa_used <= 220

    # Scenario B: Heavy-burn stress test (manual spike injects +130 OddsPapi & +280 TOA early in the month)
    op_stress, toa_stress = 130, 280
    saw_op_pacing, saw_toa_pacing = False, False
    for d in range(8, days_in_month + 1):
        day = date(year, month, d)
        wd = day.weekday()
        if wd in providers.ODDSPAPI_SCHEDULED_WEEKDAYS:
            plan = providers.compute_throttle_plan(
                op_stress, 250, 80, provider="oddspapi", today_utc=day, base_max_calls=12, leagues=all_leagues
            )
            if plan.mode in ("throttled_eco", "throttled_light"):
                saw_op_pacing = True
                assert set(plan.selected_leagues) <= {"I1", "T1", "E1", "I2", "E2", "E0", "D1", "E3"}
            if not plan.skip_scan:
                op_stress += plan.effective_max_calls
        if wd in providers.THE_ODDS_API_SCHEDULED_WEEKDAYS:
            plan = providers.compute_throttle_plan(
                toa_stress, 500, 80, provider="the_odds_api", today_utc=day, base_max_calls=10, leagues=all_leagues
            )
            if plan.mode in ("throttled_eco", "throttled_light"):
                saw_toa_pacing = True
                assert set(plan.selected_leagues) <= {"I1", "T1", "E1", "I2", "E2", "E0", "D1", "E3"}
            if not plan.skip_scan:
                toa_stress += plan.effective_max_calls

    assert saw_op_pacing is True
    assert saw_toa_pacing is True
    # Hard-stop MUST cap scanner strictly at or below 80% (200 & 400), leaving 80-85% settlement slot + >=15% untouched buffer!
    assert op_stress <= 200, f"OddsPapi scanner exceeded 80% cap: {op_stress}/250"
    assert toa_stress <= 400, f"The Odds API scanner exceeded 80% cap: {toa_stress}/500"
    assert op_settlement_total == 0
    assert toa_settlement_total > 0


def test_weekend_radar_thirty_day_envelope():
    from datetime import timedelta
    weekdays = providers.THE_ODDS_API_SCHEDULED_WEEKDAYS
    assert weekdays == {1, 3, 4, 5, 6}
    days = [date(2027, 1, 1) + timedelta(days=i) for i in range(30)]
    slots = sum(d.weekday() in weekdays for d in days)
    # Scenario envelope, not a bound on unscheduled failover or settlement demand.
    realistic = slots * 6 + 30 * 3
    scheduled_stress = sum(providers.compute_throttle_plan(0, 500, provider="the_odds_api", today_utc=d, base_max_calls=8).effective_max_calls for d in days if d.weekday() in weekdays) + 30 * 4
    assert realistic <= 280 and scheduled_stress <= 320
    print(f"30d: {slots} boosters, realistic={realistic}, scheduled stress={scheduled_stress}")
