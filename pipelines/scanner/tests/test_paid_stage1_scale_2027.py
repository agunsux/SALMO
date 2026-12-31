"""Unit & mock simulation tests for 2027 Paid Stage #1 (20L shadow interlock, graduation report, AH gates)."""
from __future__ import annotations

from calendar import monthrange
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
import yaml

from pipelines.quant import analyze_shadow_ev_buckets as ah_analyzer
from pipelines.quant.features import LEAGUE_TOTAL_MATCHWEEKS
from pipelines.scanner import providers, run_7day_scan as scan, shadow_graduation_report as grad
from pipelines.scanner.league_registry import (
    ALL_SCAN_LEAGUES,
    ALL_SHADOW_LEAGUES,
    BASELINE_10_LEAGUES,
    EXPANSION_WAVE1_CODES,
    EXPANSION_WAVE2_CODES,
    LEAGUES,
    PAID_STAGE1_20_BATCHES,
    PAID_STAGE1_EXTRA_LEAGUES,
    PAID_STAGE1_WAVE1_BATCHES,
    PUBLISHED_LEAGUES,
    SETTLEMENT_LEAGUES,
    SHADOW_EXPANSION_CODES,
    SHADOW_EXPANSION_LEAGUES,
    build_league_batches,
    is_league_in_season,
)
from pipelines.scanner.telegram_notify import filter_public_football_picks
from scripts.research import settle_and_report_shadow_matrix as ah_matrix

ROOT = Path(__file__).resolve().parents[3]


class _FakeCur:
    def __init__(self, rows=None):
        self._rows = list(rows or [])

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class _Stage1Conn:
    def __init__(self, *, op_used: int = 0, op_limit: int = 10000, safe_limit: int = 230):
        self.op_used = op_used
        self.op_limit = op_limit
        self.safe_limit = safe_limit
        self.ledger_rows: list[dict] = []
        self._next_id = 1

    @contextmanager
    def transaction(self):
        yield self

    def execute(self, sql: str, params=()):
        norm = " ".join(sql.split())
        if "pg_advisory_xact_lock" in norm or "UPDATE public.api_quota_ledger" in norm or "UPDATE public.quota_state" in norm:
            return _FakeCur()
        if "SELECT clock_timestamp() AT TIME ZONE 'UTC'" in norm:
            return _FakeCur([(datetime.now(timezone.utc).replace(tzinfo=None),)])
        if "provider='oddspapi'" in norm and "WITH utc" in norm:
            return _FakeCur([(self.op_used, self.op_limit, self.op_used, 0, 0, 0, self.safe_limit)])
        if "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s AND cost_units > 0" in norm:
            provider, scan_id = params
            count = sum(1 for r in self.ledger_rows if r["provider"] == provider and r["scan_id"] == scan_id and r["cost"] > 0)
            return _FakeCur([(count,)])
        if "SELECT reported_count, reported_limit, created_at FROM public.api_quota_ledger" in norm:
            return _FakeCur([(self.op_used, self.op_limit, datetime.now(timezone.utc))])
        if "SELECT consumed, reserved, safe_limit FROM public.quota_state" in norm:
            return _FakeCur([(0, 0, self.safe_limit)])
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger WHERE provider=%s AND created_at >=" in norm:
            return _FakeCur([(0,)])
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger WHERE provider=%s AND month_key=%s" in norm:
            delta = sum(r["cost"] for r in self.ledger_rows if r["provider"] == params[0])
            return _FakeCur([(self.op_used + delta,)])
        if "INSERT INTO public.api_quota_ledger" in norm:
            provider, endpoint, month, run, cost = params
            rid = self._next_id
            self._next_id += 1
            self.ledger_rows.append({"id": rid, "provider": provider, "endpoint": endpoint, "scan_id": run, "cost": cost})
            return _FakeCur([(rid,)])
        if "FROM public.salmo_picks_ledger" in norm:
            return _FakeCur([])
        raise AssertionError(f"Unexpected SQL in _Stage1Conn: {norm}")


def test_expansion_registry_10_leagues_shadow_isolation_and_summer_regimes():
    expected_ids = {
        "BRA": 325, "USA": 242, "SWE": 40, "POL": 202, "DNK": 39,
        "AUT": 45, "SWZ": 215, "JPN": 196, "NOR": 20, "SC1": 206,
    }
    assert set(EXPANSION_WAVE1_CODES) == {"BRA", "USA", "SWE", "POL", "DNK"}
    assert set(EXPANSION_WAVE2_CODES) == {"AUT", "SWZ", "JPN", "NOR", "SC1"}
    assert set(SHADOW_EXPANSION_LEAGUES.keys()) == set(expected_ids.keys())
    assert SHADOW_EXPANSION_CODES == set(expected_ids.keys())
    assert SHADOW_EXPANSION_CODES.isdisjoint(PUBLISHED_LEAGUES)
    assert set(ALL_SCAN_LEAGUES.keys()) == set(LEAGUES.keys()) | set(PAID_STAGE1_EXTRA_LEAGUES.keys())
    assert len(ALL_SCAN_LEAGUES) == 20
    assert len(ALL_SHADOW_LEAGUES) == 12
    assert SHADOW_EXPANSION_CODES.issubset(SETTLEMENT_LEAGUES.keys())

    for code, tid in expected_ids.items():
        assert SHADOW_EXPANSION_LEAGUES[code].tournament == tid
        assert code in LEAGUE_TOTAL_MATCHWEEKS

    # Unverified TOA sport_keys remain explicitly marked False
    for code in ("BRA", "USA", "SWE", "NOR", "SC1"):
        assert PAID_STAGE1_EXTRA_LEAGUES[code].toa_sport_key_verified is False

    # Canonical batch splits
    assert build_league_batches([*BASELINE_10_LEAGUES, *EXPANSION_WAVE1_CODES], batch_size=5) == [
        list(b) for b in PAID_STAGE1_WAVE1_BATCHES
    ]
    assert build_league_batches(list(ALL_SCAN_LEAGUES.keys()), batch_size=5) == [
        list(b) for b in PAID_STAGE1_20_BATCHES
    ]

    # Summer league calendars and regime fallback avoid misclassifying May/June as LATE_SEASON
    assert is_league_in_season("BRA", date(2027, 6, 15)) is True
    assert is_league_in_season("USA", date(2027, 2, 25)) is True
    assert is_league_in_season("SWE", date(2027, 1, 15)) is False
    assert is_league_in_season("NOR", date(2027, 3, 15)) is True

    assert scan._calendar_regime_fallback(datetime(2027, 5, 15, tzinfo=timezone.utc), "BRA") == "EARLY_SEASON"
    assert scan._calendar_regime_fallback(datetime(2027, 6, 15, tzinfo=timezone.utc), "USA") == "MID_SEASON"
    assert scan._calendar_regime_fallback(datetime(2027, 6, 15, tzinfo=timezone.utc), "SWE") == "MID_SEASON"
    assert scan._calendar_regime_fallback(datetime(2027, 5, 15, tzinfo=timezone.utc), "NOR") == "MID_SEASON"
    assert scan._calendar_regime_fallback(datetime(2027, 5, 15, tzinfo=timezone.utc), "E0") == "LATE_SEASON"

    # Strict SHADOW isolation across all 10 expansion leagues
    pockets, weights = scan.read_policy()
    boards = {("ML", None): {"pinnacle": [2.00, 3.60, 4.00], "unibet": [2.25, 3.40, 3.70]}}
    for code in sorted(SHADOW_EXPANSION_CODES):
        for market in ("ML", "AH", "OU", "BTTS"):
            assert scan.pocket_status(pockets, code, market) == "SHADOW"
        picks = scan.prices_for_fixture(boards, None, code, "MID_SEASON", pockets, weights, Counter())
        assert len(picks) == 1
        assert picks[0]["status"] == "SHADOW"
        assert picks[0]["tier"] == "SHADOW"
        assert picks[0]["published"] is False

    forged = [
        {
            "pick_id": f"leak-{code}",
            "league_code": code,
            "market": "ML",
            "confidence_tier": "HIGH_CONFIDENCE",
            "is_published": True,
            "status": "ACTIVE",
            "kickoff_utc": "2027-05-01T15:00:00Z",
            "seal_hash": "a" * 64,
        }
        for code in sorted(SHADOW_EXPANSION_CODES)
    ]
    assert filter_public_football_picks(forged) == []


def test_paid_stage1_quota_interlock_policy_and_live_guard(monkeypatch, tmp_path):
    # 1. Default Free Tier env -> inactive
    default_pol = providers.resolve_expansion_shadow_policy({})
    assert default_pol.active is False
    assert default_pol.expansion_leagues == ()
    assert default_pol.target_leagues == BASELINE_10_LEAGUES
    assert default_pol.reason == "EXPANSION_SHADOW_DISABLED"

    # 2. Flag true BUT budget=250 -> hard interlock blocks expansion
    blocked_pol = providers.resolve_expansion_shadow_policy({
        "EXPANSION_SHADOW_ENABLED": "true",
        "ODDSPAPI_MONTHLY_BUDGET": "250",
    })
    assert blocked_pol.active is False
    assert blocked_pol.expansion_leagues == ()
    assert blocked_pol.target_leagues == BASELINE_10_LEAGUES
    assert blocked_pol.reason == "INTERLOCK_BLOCKED_BUDGET_LT_10000"

    # 3. Budget=10000 BUT flag false -> inactive (explicit opt-in required)
    opt_in_pol = providers.resolve_expansion_shadow_policy({
        "EXPANSION_SHADOW_ENABLED": "false",
        "ODDSPAPI_MONTHLY_BUDGET": "10000",
    })
    assert opt_in_pol.active is False
    assert opt_in_pol.reason == "EXPANSION_SHADOW_DISABLED"

    # 4. Flag true + budget=10000 -> wave1 (15L/3b/18) and wave2/default (20L/4b/24)
    w1 = providers.resolve_expansion_shadow_policy({
        "EXPANSION_SHADOW_ENABLED": "true",
        "EXPANSION_SHADOW_WAVE": "wave1",
        "ODDSPAPI_MONTHLY_BUDGET": "10000",
    })
    assert w1.active is True
    assert len(w1.target_leagues) == 15
    assert w1.oddspapi_batches == 3
    assert w1.recommended_max_calls == 18

    w2 = providers.resolve_expansion_shadow_policy({
        "EXPANSION_SHADOW_ENABLED": "true",
        "ODDSPAPI_MONTHLY_BUDGET": "10000",
    })
    assert w2.active is True
    assert w2.wave == "wave2"
    assert len(w2.target_leagues) == 20
    assert w2.oddspapi_batches == 4
    assert w2.recommended_max_calls == 24
    assert w2.oddspapi_runs_per_week == 6

    # 5. Live /account request_limit=250 blocks expansion even if env budget=10000
    live_blocked = providers.resolve_expansion_shadow_policy(
        {"EXPANSION_SHADOW_ENABLED": "true", "ODDSPAPI_MONTHLY_BUDGET": "10000"},
        account_limit=250,
    )
    assert live_blocked.active is False
    assert live_blocked.reason == "INTERLOCK_BLOCKED_ACCOUNT_LIMIT_LT_10000"

    # 6. fetch_scan_boards interlock on ODDSPAPI_MONTHLY_BUDGET=250 strips all expansion SHADOW leagues
    monkeypatch.setenv("EXPANSION_SHADOW_ENABLED", "true")
    monkeypatch.setenv("ODDSPAPI_MONTHLY_BUDGET", "250")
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

    now = datetime(2027, 5, 7, 8, 17, tzinfo=timezone.utc)
    ko = (now + timedelta(hours=10)).isoformat()

    def fake_get_free(url, **_):
        if "oddspapi" in url:
            return httpx.Response(200, json=[])
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": lg.sport_key, "active": True} for lg in LEAGUES.values()])
        if url.endswith("/events"):
            return httpx.Response(200, json=[{"id": "ev-1", "commence_time": ko, "home_team": "A", "away_team": "B"}])
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get_free)
    _, rep_blocked = scan.fetch_scan_boards(
        _Stage1Conn(op_used=0, op_limit=250, safe_limit=230),
        uuid4(),
        list(ALL_SCAN_LEAGUES.keys()),
        24,
        "auto",
        mode="full",
        start=now,
        end=now + timedelta(days=4),
    )
    assert rep_blocked["expansion_shadow"]["active"] is False
    assert rep_blocked["expansion_shadow"]["reason"] == "INTERLOCK_BLOCKED_BUDGET_LT_10000"
    assert len(rep_blocked["batches"]) == 2
    assert set(c for b in rep_blocked["batches"] for c in b) == set(BASELINE_10_LEAGUES)
    assert rep_blocked["billable_calls_used"] == 12

    # 7. Active Paid Stage #1 (10000 env + 10000 live account) runs all 4 batches = 24 calls even with stale quota_state.safe_limit=230
    monkeypatch.setenv("ODDSPAPI_MONTHLY_BUDGET", "10000")
    monkeypatch.setattr(
        scan,
        "probe",
        lambda conn, run, cap, ensure_tournament_cache=False: {
            "plan": "pro",
            "used": 300,
            "limit": 10000,
            "roster": {"sharp_slug": "pinnacle", "all_scan_slugs": ["pinnacle", "b1", "b2", "b3", "b4", "b5"]},
        },
    )
    seen_event_urls: list[str] = []

    def fake_get_pro(url, **_):
        if "oddspapi" in url:
            return httpx.Response(200, json=[])
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": lg.sport_key, "active": True} for lg in LEAGUES.values()])
        if url.endswith("/events"):
            seen_event_urls.append(url)
            return httpx.Response(200, json=[{"id": "ev-1", "commence_time": ko, "home_team": "A", "away_team": "B"}])
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get_pro)
    _, rep_pro = scan.fetch_scan_boards(
        _Stage1Conn(op_used=300, op_limit=10000, safe_limit=230),
        uuid4(),
        list(ALL_SCAN_LEAGUES.keys()),
        24,
        "auto",
        mode="full",
        start=now,
        end=now + timedelta(days=4),
    )
    assert rep_pro["expansion_shadow"]["active"] is True
    assert rep_pro["expansion_shadow"]["live_active"] is True
    assert len(rep_pro["batches"]) == 4
    assert rep_pro["billable_calls_used"] == 24
    # Unverified TOA sport keys must never be queried on /events during preflight
    for bad in ("soccer_brazil_campeonato", "soccer_usa_mls"):
        assert all(bad not in u for u in seen_event_urls)


@pytest.mark.parametrize("year,month", [(2027, 1), (2027, 4)])
def test_30_31_day_paid_stage1_quota_simulation_20_leagues_6x_wk(year, month):
    """
    Simulate full 30/31-day Paid Stage #1 month:
      - OddsPapi Pro: 10,000 req/mo, 20 leagues (4 batches x 6 books = 24 req/scan) x 6x/wk
        + ~320 req/mo /scores settlement + 0 req /historical-odds CLV -> strictly < 1,200 req (< 12%).
      - The Odds API Free: 500 cr/mo, 0 ML booster scan + 0-credit radar
        + <=120 cr backup football /scores + <=85 cr Tennis Beta -> strictly < 300/500 cr.
    """
    env = {"EXPANSION_SHADOW_ENABLED": "true", "ODDSPAPI_MONTHLY_BUDGET": "10000"}
    pol = providers.resolve_expansion_shadow_policy(env)
    assert pol.active is True and len(pol.target_leagues) == 20

    days_in_month = monthrange(year, month)[1]
    op_scan = 0
    op_settle = 320
    for d in range(1, days_in_month + 1):
        day = date(year, month, d)
        if day.weekday() in providers.PAID_STAGE1_ODDSPAPI_SCHEDULED_WEEKDAYS:
            plan = providers.compute_throttle_plan(
                op_scan,
                10000,
                80,
                provider="oddspapi",
                today_utc=day,
                base_max_calls=24,
                leagues=list(pol.target_leagues),
                env=env,
            )
            assert plan.mode == "normal"
            assert not plan.skip_scan
            assert plan.effective_max_calls == 24
            op_scan += plan.effective_max_calls

    op_total = op_scan + op_settle
    toa_scan = 0
    toa_settle = 120
    toa_tennis = 85
    toa_total = toa_scan + toa_settle + toa_tennis

    assert op_total < 1200
    assert op_total / 10000.0 < 0.12
    assert toa_total < 300
    assert toa_total <= 425


def test_shadow_graduation_report_gates_and_zero_transport():
    src = Path(grad.__file__).read_text(encoding="utf-8")
    assert "import httpx" not in src and "import requests" not in src
    assert "from pipelines.scanner.providers" not in src

    base_dt = datetime(2027, 2, 1, 15, 0, tzinfo=timezone.utc)
    rows = []
    # BRA: 65 settled across 10 weeks, 100% CLV, mean +2.2%, positive ROI -> GRADUATION_ELIGIBLE_PILOT_WATCHLIST
    for i in range(65):
        rows.append({
            "league_code": "BRA",
            "market": "ML",
            "status": "SHADOW",
            "is_published": False,
            "settlement_status": "WIN" if i % 2 == 0 else "LOSS",
            "kickoff_utc": (base_dt + timedelta(weeks=i % 10, days=i % 3)).isoformat(),
            "clv_pct": 1.8 + (i % 3) * 0.4,
            "pnl_units": 1.10 if i % 2 == 0 else -1.0,
        })
    # NOR: 45 settled across 8 weeks, mean CLV -0.8% -> AUTO_PRUNE_RECOMMENDED
    for i in range(45):
        rows.append({
            "league_code": "NOR",
            "market": "ML",
            "status": "SHADOW",
            "is_published": False,
            "settlement_status": "LOSS",
            "kickoff_utc": (base_dt + timedelta(weeks=i % 8)).isoformat(),
            "clv_pct": -0.8 - (i % 2) * 0.2,
            "pnl_units": -1.0,
        })
    # SWE: 25 settled -> BUILDING_SAMPLE
    for i in range(25):
        rows.append({
            "league_code": "SWE",
            "market": "ML",
            "status": "SHADOW",
            "is_published": False,
            "settlement_status": "WIN",
            "kickoff_utc": (base_dt + timedelta(weeks=i % 5)).isoformat(),
            "clv_pct": 2.0,
            "pnl_units": 0.9,
        })
    # Public ACTIVE row must be ignored completely
    rows.append({
        "league_code": "SWE",
        "market": "ML",
        "status": "ACTIVE",
        "is_published": True,
        "settlement_status": "LOSS",
        "kickoff_utc": base_dt.isoformat(),
        "clv_pct": -15.0,
        "pnl_units": -1.0,
    })

    report = grad.build_shadow_graduation_report(rows, resamples=500)
    assert report["auto_promote_authorized"] is False
    assert report["by_league"]["BRA"]["status"] == "GRADUATION_ELIGIBLE_PILOT_WATCHLIST"
    assert report["by_league"]["BRA"]["auto_promote_authorized"] is False
    assert all(report["by_league"]["BRA"]["gates"].values())
    assert report["by_league"]["NOR"]["status"] == "AUTO_PRUNE_RECOMMENDED"
    assert report["by_league"]["SWE"]["status"] == "BUILDING_SAMPLE"
    assert report["by_league"]["SWE"]["n_settled"] == 25


def test_ah_shadow_gate_phase11_and_phase11k_never_auto_promote():
    now = datetime(2027, 2, 1, 12, 0, tzinfo=timezone.utc)

    # Phase 11 analyze_shadow_ev_buckets: PIN vs BFE strictly separated
    ev_rows = []
    for i in range(205):
        ev_rows.append({
            "candidate_id": f"pin-{i}",
            "fixture_key": f"oddspapi:fx-{i}",
            "league_code": "E0",
            "home_team": f"Home{i}",
            "away_team": f"Away{i}",
            "kickoff_utc": (now + timedelta(days=i)).isoformat(),
            "market": "AH",
            "selection": "HOME",
            "line_key": "-0.500",
            "observed_at": now.isoformat(),
            "ev_bucket": "EV_15_20",
            "timing_bucket": "H24_48",
            "soft_median_spread_pct": 1.0,
            "model_prob": None,
            "model_prob_source": "unavailable",
            "ev_vs_sharp_pct": 1.8,
            "ev_vs_model_pct": None,
            "benchmark_source": "PIN",
            "clv_pct": 2.0 + (i % 3) * 0.2,
        })
    ev_rows.append({**ev_rows[0], "candidate_id": "bfe-1", "benchmark_source": "BFE", "clv_pct": -5.0})

    p11_pass = ah_analyzer.analyze(ev_rows, resamples=200)
    gate_pass = p11_pass["ah_shadow_gate"]
    assert gate_pass["blended"] is False
    assert gate_pass["auto_promote_public"] is False
    assert gate_pass["pinnacle"]["unique_fixtures_settled"] == 205
    assert gate_pass["pinnacle"]["gate_status"] == "GATE_PASSED_MANUAL_REVIEW"
    assert gate_pass["betfair_exchange"]["unique_fixtures_settled"] == 1

    p11_small = ah_analyzer.analyze(ev_rows[:50], resamples=200)
    assert p11_small["ah_shadow_gate"]["pinnacle"]["gate_status"] == "BUILDING_SAMPLE"
    assert p11_small["ah_shadow_gate"]["auto_promote_public"] is False

    # Phase 11K build_clv_report: pilot (n>=100), full (n>=200), hold (<1.5% CLV)
    def _ah_matrix_rows(n: int, clv: float):
        return [
            {
                "observed_at": now + timedelta(minutes=i),
                "fixture_key": f"oddspapi:m-{i}",
                "market": "AH",
                "pricing_type": "DIRECT_SHARP",
                "is_outlier": False,
                "experiment_rule_version": "phase11k_v1",
                "clv_pct": clv + (i % 3) * 0.1,
                "naive_clv_pct": clv + 0.2,
                "settled_result": "WIN" if i % 2 == 0 else "LOSS",
                "pnl_units": 1.05 if i % 2 == 0 else -1.0,
            }
            for i in range(n)
        ]

    rep_pilot = ah_matrix.build_clv_report(_ah_matrix_rows(105, 2.2), resamples=200)
    assert rep_pilot["ah_shadow_gate"]["pilot_gate_passed"] is True
    assert rep_pilot["ah_shadow_gate"]["full_gate_passed"] is False
    assert rep_pilot["ah_shadow_gate"]["gate_status"] == "PILOT_GATE_PASSED_MANUAL_REVIEW"
    assert rep_pilot["ah_shadow_gate"]["auto_promote_public"] is False

    rep_full = ah_matrix.build_clv_report(_ah_matrix_rows(205, 2.2), resamples=200)
    assert rep_full["ah_shadow_gate"]["full_gate_passed"] is True
    assert rep_full["ah_shadow_gate"]["gate_status"] == "FULL_GATE_PASSED_MANUAL_REVIEW"
    assert rep_full["ah_shadow_gate"]["auto_promote_public"] is False

    rep_hold = ah_matrix.build_clv_report(_ah_matrix_rows(105, 0.8), resamples=200)
    assert rep_hold["ah_shadow_gate"]["pilot_gate_passed"] is False
    assert rep_hold["ah_shadow_gate"]["gate_status"] == "HOLD_OR_FAIL"
    assert rep_hold["ah_shadow_gate"]["auto_promote_public"] is False


def test_workflow_paid_stage1_variables_and_wednesday_guard():
    wf_path = ROOT / ".github" / "workflows" / "salmo-prematch-scan-and-settle.yml"
    text = wf_path.read_text(encoding="utf-8")
    parsed = yaml.safe_load(text)
    assert "forward" in parsed["jobs"]
    assert "vars.EXPANSION_SHADOW_ENABLED" in text
    assert "vars.EXPANSION_SHADOW_WAVE" in text
    assert "'17 8 * * 3'" in text
    assert "--max-calls 24" in text
    assert "(github.event.schedule != '17 8 * * 3' || vars.EXPANSION_SHADOW_ENABLED == 'true')" in text
