"""Unit tests for Phase 10.8B 15-slot 3-batch SHADOW activation, priority, radar, and 0-credit verification."""
from __future__ import annotations

from calendar import monthrange
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re
from uuid import uuid4

import httpx
import pytest

from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.quant.features import LEAGUE_TOTAL_MATCHWEEKS
from pipelines.scanner import providers, run_7day_scan as scan
from pipelines.scanner.league_registry import (
    BATCH3_SHADOW_LEAGUES,
    LEAGUES,
    PUBLISHED_LEAGUES,
    SHADOW_LEAGUES,
    TOURNAMENT_BATCHES,
    build_league_batches,
    is_league_in_season,
)
from pipelines.scanner.telegram_notify import filter_public_football_picks

ROOT = Path(__file__).resolve().parents[3]


def test_15_slots_3_batches_and_strict_shadow_isolation():
    assert len(LEAGUES) == 15
    assert len(PUBLISHED_LEAGUES) == 8
    assert len(SHADOW_LEAGUES) == 7
    assert BATCH3_SHADOW_LEAGUES == frozenset({"POL", "SWZ", "DNK", "JPN", "AUT"})
    assert PUBLISHED_LEAGUES.isdisjoint(SHADOW_LEAGUES)
    assert PUBLISHED_LEAGUES | SHADOW_LEAGUES == set(LEAGUES.keys())
    assert len(TOURNAMENT_BATCHES) == 3
    assert build_league_batches(list(LEAGUES.keys()), batch_size=5) == [list(b) for b in TOURNAMENT_BATCHES]

    assert LEAGUES["POL"].tournament == 202 and LEAGUES["POL"].sport_key == "soccer_poland_ekstraklasa"
    assert LEAGUES["SWZ"].tournament == 215 and LEAGUES["SWZ"].sport_key == "soccer_switzerland_superleague"
    assert LEAGUES["DNK"].tournament == 39 and LEAGUES["DNK"].sport_key == "soccer_denmark_superliga"
    assert LEAGUES["JPN"].tournament == 196 and LEAGUES["JPN"].sport_key == "soccer_japan_j_league"
    assert LEAGUES["AUT"].tournament == 45 and LEAGUES["AUT"].sport_key == "soccer_austria_bundesliga"

    for code in ("AUT", "DNK", "JPN", "POL", "SWZ"):
        assert code in LEAGUE_TOTAL_MATCHWEEKS

    # JPN 2026-27 calendar: active in August-December & Feb-June, winter break in Jan
    assert is_league_in_season("JPN", date(2027, 1, 10)) is False
    assert is_league_in_season("JPN", date(2027, 2, 20)) is True

    # Batch-3 pockets are strictly SHADOW (never ACTIVE/PILOT) without editing src/edgePolicyConfig.ts
    pockets, weights = scan.read_policy()
    for code in BATCH3_SHADOW_LEAGUES:
        for market in ("ML", "AH", "OU", "BTTS"):
            assert scan.pocket_status(pockets, code, market) == "SHADOW"

    # Evaluate a value quote for POL -> must stay SHADOW, is_published=False, zero KeyError, zero Telegram leak
    boards = {("ML", None): {"pinnacle": [2.00, 3.60, 4.00], "unibet": [2.25, 3.40, 3.70]}}
    picks = scan.prices_for_fixture(boards, None, "POL", "MID_SEASON", pockets, weights, __import__("collections").Counter())
    assert len(picks) == 1
    p = picks[0]
    assert p["tier"] == "SHADOW"
    assert p["status"] == "SHADOW"
    assert p["published"] is False

    # Double-lock check: even if someone flipped flags, public Telegram & seal chain drop all Batch-3 rows
    forged_rows = [
        {
            "pick_id": "p-batch3-leak-test",
            "league_code": code,
            "market": "ML",
            "confidence_tier": "HIGH_CONFIDENCE",
            "is_published": True,
            "status": "ACTIVE",
            "kickoff_utc": "2027-02-01T15:00:00Z",
            "seal_hash": "a" * 64,
        }
        for code in sorted(SHADOW_LEAGUES)
    ]
    assert filter_public_football_picks(forged_rows) == []


def test_ml_booster_always_prioritizes_8_published_leagues_over_shadow(monkeypatch):
    monkeypatch.setenv("THE_ODDS_API_MONTHLY_BUDGET", "500")
    monkeypatch.setenv("SCANNER_HARD_STOP_PCT", "80")
    monkeypatch.setenv("QUOTA_HARD_STOP_PCT", "85")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    now = datetime.now(timezone.utc) + timedelta(minutes=30)
    ko = (now + timedelta(hours=12)).isoformat()
    called_sports: list[str] = []

    class _FakeCur:
        def __init__(self, rows=None):
            self._rows = list(rows or [])

        def fetchone(self):
            return self._rows[0] if self._rows else None

        def fetchall(self):
            return list(self._rows)

    class _Conn:
        def __init__(self):
            self.rows = []

        @contextmanager
        def transaction(self):
            yield self

        def execute(self, sql, params=()):
            norm = " ".join(sql.split())
            if "pg_advisory_xact_lock" in norm or "UPDATE public.api_quota_ledger" in norm:
                return _FakeCur()
            if "SELECT clock_timestamp() AT TIME ZONE 'UTC'" in norm:
                return _FakeCur([(datetime.now(timezone.utc).replace(tzinfo=None),)])
            if "FROM public.api_quota_ledger" in norm and "WITH utc" in norm:
                return _FakeCur([(0, 0, 500)])
            if "SELECT COUNT(*) FROM public.api_quota_ledger" in norm:
                return _FakeCur([(len(self.rows),)])
            if "SELECT COALESCE(SUM(cost_units), 0)" in norm:
                return _FakeCur([(sum(self.rows),)])
            if "SELECT reported_count, reported_limit" in norm:
                return _FakeCur([(0, 500)])
            if "INSERT INTO public.api_quota_ledger" in norm:
                cost = params[-1]
                if cost > 0:
                    self.rows.append(cost)
                return _FakeCur([(len(self.rows),)])
            if "FROM public.salmo_picks_ledger" in norm:
                return _FakeCur([])
            raise AssertionError(f"Unexpected SQL: {norm}")

    def fake_get(url, **_):
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": lg.sport_key, "active": True} for lg in LEAGUES.values()])
        if url.endswith("/events"):
            return httpx.Response(200, json=[{"id": "ev1", "commence_time": ko, "home_team": "A", "away_team": "B"}])
        if url.endswith("/odds"):
            called_sports.append(url.split("/sports/")[1].split("/odds")[0])
            return httpx.Response(200, json=[], headers={"x-requests-used": "1", "x-requests-remaining": "499"})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    _, report = scan.fetch_scan_boards(
        _Conn(), uuid4(), list(LEAGUES.keys()), 8, "the_odds_api",
        mode="ml-booster", start=now, end=now + timedelta(days=4),
    )
    assert report["billable_calls_used"] == 8
    published_keys = {LEAGUES[c].sport_key for c in PUBLISHED_LEAGUES}
    assert set(called_sports) == published_keys


def test_oddspapi_3batch_radar_skips_idle_batch3_saving_6_req(monkeypatch, tmp_path):
    monkeypatch.setenv("ODDSPAPI_API_KEY", "mock-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    monkeypatch.delenv("ODDSPAPI_PAUSED", raising=False)
    monkeypatch.setattr(scan, "DEFAULT_CACHE_DIR", tmp_path)
    monkeypatch.setattr(scan.time, "sleep", lambda _: None)
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)
    monkeypatch.setattr(
        scan,
        "probe",
        lambda conn, run, cap, ensure_tournament_cache=False: {
            "plan": "free",
            "used": 0,
            "limit": 250,
            "roster": {"sharp_slug": "pinnacle", "all_scan_slugs": ["pinnacle", "b1", "b2", "b3", "b4", "b5"]},
        },
    )

    now = datetime.now(timezone.utc) + timedelta(minutes=30)
    ko = (now + timedelta(hours=10)).isoformat()
    batch3_keys = {LEAGUES[c].sport_key for c in BATCH3_SHADOW_LEAGUES}

    class _Cur:
        def __init__(self, rows=None):
            self._rows = list(rows or [])

        def fetchone(self):
            return self._rows[0] if self._rows else None

        def fetchall(self):
            return list(self._rows)

    class _Conn:
        def __init__(self):
            self.op_calls = 0

        @contextmanager
        def transaction(self):
            yield self

        def execute(self, sql, params=()):
            norm = " ".join(sql.split())
            if "pg_advisory_xact_lock" in norm or "UPDATE public.api_quota_ledger" in norm:
                return _Cur()
            if "SELECT clock_timestamp() AT TIME ZONE 'UTC'" in norm:
                return _Cur([(datetime.now(timezone.utc).replace(tzinfo=None),)])
            if "provider='oddspapi'" in norm and "WITH utc" in norm:
                return _Cur([(0, 250, 0, 0, 0, 0, 212)])
            if "SELECT COUNT(*) FROM public.api_quota_ledger" in norm:
                return _Cur([(self.op_calls,)])
            if "SELECT reported_count, reported_limit, created_at FROM public.api_quota_ledger" in norm:
                return _Cur([(0, 250, datetime.now(timezone.utc))])
            if "SELECT consumed, reserved, safe_limit FROM public.quota_state" in norm:
                return _Cur([])
            if "SELECT COALESCE(SUM(cost_units), 0)" in norm:
                return _Cur([(0,)])
            if "INSERT INTO public.api_quota_ledger" in norm:
                if params[0] == "oddspapi" and params[-1] > 0:
                    self.op_calls += 1
                return _Cur([(self.op_calls,)])
            if "FROM public.salmo_picks_ledger" in norm:
                return _Cur([])
            raise AssertionError(f"Unexpected SQL: {norm}")

    def fake_get(url, **_):
        if "oddspapi" in url:
            return httpx.Response(200, json=[])
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": lg.sport_key, "active": True} for lg in LEAGUES.values()])
        if url.endswith("/events"):
            skey = url.split("/sports/")[1].split("/events")[0]
            if skey in batch3_keys:
                return httpx.Response(200, json=[])  # Winter break idle Batch-3!
            return httpx.Response(200, json=[{"id": f"e-{skey}", "commence_time": ko, "home_team": "A", "away_team": "B"}])
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    _, report = scan.fetch_scan_boards(
        _Conn(), uuid4(), list(LEAGUES.keys()), 18, "auto", mode="full", start=now, end=now + timedelta(days=4)
    )
    assert len(report["batches"]) == 2
    assert report["skipped_batches_count"] == 1
    assert report["billable_calls_used"] == 12


def test_january_2027_peak_31_day_15_slot_simulation_stays_under_80pct_caps():
    all_leagues = list(LEAGUES.keys())
    op_scan, op_settle = 0, 8
    toa_scan, toa_settle, tennis_cap = 0, 165, 85
    for d in range(1, monthrange(2027, 1)[1] + 1):
        day = date(2027, 1, d)
        wd = day.weekday()
        if wd in providers.ODDSPAPI_SCHEDULED_WEEKDAYS:
            plan = providers.compute_throttle_plan(
                op_scan, 250, 80, provider="oddspapi", today_utc=day, base_max_calls=18, leagues=all_leagues
            )
            assert not plan.skip_scan
            op_scan += plan.effective_max_calls
        if wd in providers.THE_ODDS_API_SCHEDULED_WEEKDAYS:
            plan = providers.compute_throttle_plan(
                toa_scan + tennis_cap, 500, 80, provider="the_odds_api", today_utc=day, base_max_calls=8, leagues=all_leagues
            )
            assert not plan.skip_scan
            toa_scan += plan.effective_max_calls
    assert op_scan <= 200 and (op_scan + op_settle) <= 212
    assert (toa_scan + tennis_cap) <= 400 and (toa_scan + toa_settle + tennis_cap) <= 425


def test_verify_batch3_readiness_zero_credits_and_independent_calibration(monkeypatch):
    monkeypatch.setenv("THE_ODDS_API_KEY", "mock-toa")
    calls: list[str] = []

    def fake_get(url, params=None, **_):
        calls.append(url)
        assert "/odds" not in url and "/scores" not in url
        assert params and params.get("all") == "true"
        return httpx.Response(
            200,
            json=[{"key": lg.sport_key, "active": True, "title": lg.name} for lg in LEAGUES.values()],
            headers={"x-requests-last": "0", "x-requests-used": "151", "x-requests-remaining": "349"},
        )

    class _Cur:
        def __init__(self, rows):
            self._rows = rows

        def fetchall(self):
            return self._rows

    class _ReadOnlyConn:
        @contextmanager
        def transaction(self):
            yield self

        def execute(self, sql, params=()):
            if "SET TRANSACTION READ ONLY" in sql:
                return _Cur([])
            code = params[0]
            score_patterns = {
                "E0": lambda i: ((i % 4), (i % 2)),
                "AUT": lambda i: ((i % 5) + (1 if i % 4 == 0 else 0), (i % 3)),
                "DNK": lambda i: ((i % 3), ((i + 1) % 3)),
                "JPN": lambda i: ((i % 2) + (1 if i % 5 == 0 else 0), ((i + 2) % 4)),
                "POL": lambda i: ((i % 6), (0 if i % 4 else 1)),
                "SWZ": lambda i: (((i * 2) % 5), (0 if i % 3 else 2)),
            }
            hg_fn = score_patterns[code]
            rows = [
                (f"{code}_h{i%6}", f"{code}_a{(i+1)%6}", hg_fn(i)[0], hg_fn(i)[1], f"H{i}", f"A{i}", "2526", date(2025, 8, 1) + timedelta(days=i))
                for i in range(90)
            ]
            return _Cur(rows)

    @contextmanager
    def _fake_connect():
        yield _ReadOnlyConn()

    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://mock-only")
    monkeypatch.setattr(scan, "connect", _fake_connect)
    res = scan.verify_batch3_readiness(http_get=fake_get, db_conn=None, now_utc=datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert calls == ["https://api.the-odds-api.com/v4/sports"]
    assert res["paid_api_calls"] == 0
    assert res["sports_api"]["x_requests_last"] == "0"
    assert res["sports_api"]["all_15_present"] is True
    assert res["sports_api"]["batch3_all_present"] is True
    assert all(res["independent_from_e0"].values())
    cal = res["calibration"]
    tuples = {(cal[c]["rho"], cal[c]["lambda_3"], cal[c]["mu"]) for c in ("E0", "AUT", "DNK", "JPN", "POL", "SWZ")}
    assert len(tuples) == 6


def test_batch3_provider_aliases_sql_idempotent_and_exact():
    sql_a = (ROOT / "db/migrations/archive/20261220000002_seed_batch3_team_aliases.sql").read_text(encoding="utf-8")
    sql_p = (ROOT / "db/migrations/archive/20261220000003_seed_batch3_provider_aliases.sql").read_text(encoding="utf-8")
    assert "ON CONFLICT (source, source_team_name, league_code) DO NOTHING" in sql_p

    base_rows = re.findall(r"\('([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)'\)", sql_a)
    prov_rows = re.findall(r"\('([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)'\)", sql_p)

    base_cids = {(r[0], r[4]) for r in base_rows}
    op_cids = {(r[0], r[4]) for r in prov_rows if r[2] == "oddspapi"}
    toa_cids = {(r[0], r[4]) for r in prov_rows if r[2] == "the_odds_api"}
    assert op_cids == base_cids
    assert toa_cids == base_cids

    matcher = TeamMatcher(aliases=base_rows + prov_rows)
    assert matcher.resolve("oddspapi", "FC Red Bull Salzburg", "AUT").canonical_team_id == "aut_salzburg"
    assert matcher.resolve("the_odds_api", "FC København", "DNK").canonical_team_id == "dnk_fc_copenhagen"
    assert matcher.resolve("oddspapi", "Legia Warszawa", "POL").canonical_team_id == "pol_legia_warsaw"
    assert matcher.resolve("the_odds_api", "FC Basel 1893", "SWZ").canonical_team_id == "swz_basel"
    assert matcher.resolve("oddspapi", "Vissel Kobe", "JPN").canonical_team_id == "jpn_vissel_kobe"
