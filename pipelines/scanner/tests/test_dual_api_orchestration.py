"""Unit tests for SALMO Dual-API Quota Orchestration (OddsPapi 230/250 + The Odds API 380 booster / 460 hard cap)."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys
from uuid import uuid4

import httpx
import pytest

from pipelines.scanner import providers, run_7day_scan as scan
from pipelines.scanner.league_registry import LEAGUES, League, is_league_in_season
from pipelines.scanner.pricing import devig_market


class _FakeCursor:
    def __init__(self, rows=None):
        self._rows = list(rows or [])

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class _QuotaLedgerConn:
    """In-memory connection double implementing api_quota_ledger + salmo_picks_ledger queries."""

    def __init__(
        self,
        *,
        oddspapi_used: int = 0,
        oddspapi_reported: int = 0,
        the_odds_api_used: int = 0,
        the_odds_api_reported: int = 0,
        the_odds_api_limit: int | None = 500,
        existing_same_provider: list[tuple] | None = None,
        existing_other_provider: list[tuple] | None = None,
    ):
        self.oddspapi_used = oddspapi_used
        self.oddspapi_reported = oddspapi_reported
        self.the_odds_api_used = the_odds_api_used
        self.the_odds_api_reported = the_odds_api_reported
        self.the_odds_api_limit = the_odds_api_limit
        self.existing_same_provider = list(existing_same_provider or [])
        self.existing_other_provider = list(existing_other_provider or [])
        self.ledger_rows: list[dict] = []
        self.inserted_picks: list[dict] = []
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
        if "FROM public.api_quota_ledger" in norm and "provider='oddspapi'" in norm:
            return _FakeCursor([(self.oddspapi_used, 250, self.oddspapi_reported, 0, 0, 0, 212)])
        if "FROM public.api_quota_ledger" in norm and "provider='the_odds_api'" in norm and "WITH utc" in norm:
            return _FakeCursor([(self.the_odds_api_used, self.the_odds_api_reported, self.the_odds_api_limit)])
        if "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s AND cost_units > 0" in norm:
            provider, scan_id = params
            count = sum(
                1 for r in self.ledger_rows if r["provider"] == provider and r["scan_id"] == scan_id and r["cost"] > 0
            )
            return _FakeCursor([(count,)])
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger WHERE provider=%s AND month_key=%s" in norm:
            provider = params[0]
            base = self.oddspapi_used if provider == "oddspapi" else self.the_odds_api_used
            delta = sum(r["cost"] for r in self.ledger_rows if r["provider"] == provider)
            return _FakeCursor([(base + delta,)])
        if "SELECT reported_count, reported_limit FROM public.api_quota_ledger WHERE provider=%s" in norm:
            provider = params[0]
            if provider == "the_odds_api" and self.the_odds_api_reported > 0:
                return _FakeCursor([(self.the_odds_api_reported, self.the_odds_api_limit)])
            return _FakeCursor([])
        if "INSERT INTO public.api_quota_ledger" in norm:
            provider, endpoint, month, run, cost = params
            rid = self._next_id
            self._next_id += 1
            self.ledger_rows.append(
                {"id": rid, "provider": provider, "endpoint": endpoint, "scan_id": run, "cost": cost}
            )
            return _FakeCursor([(rid,)])
        if "UPDATE public.api_quota_ledger" in norm:
            return _FakeCursor([])
        if "FROM archive.matches_canonical" in norm or "FROM archive.team_aliases" in norm:
            return _FakeCursor([])
        if "SELECT fixture_key, market, selection FROM public.salmo_picks_ledger" in norm:
            return _FakeCursor(self.existing_same_provider)
        if "SELECT league_code, kickoff_utc, home_team, away_team, market, selection FROM public.salmo_picks_ledger" in norm:
            return _FakeCursor(self.existing_other_provider)
        raise AssertionError(f"Unexpected SQL in _QuotaLedgerConn: {norm}")


def _eu_h2h_event(
    code: str,
    now: datetime,
    *,
    fid: str = "toa-evt-1",
    pinnacle_odds: tuple[float, float, float] | None = (2.00, 3.40, 3.90),
    soft_books: dict[str, tuple[float, float, float]] | None = None,
) -> dict:
    home, away = "Inter Milan", "Napoli"
    bookmakers = []
    if pinnacle_odds is not None:
        bookmakers.append(
            {
                "key": "pinnacle",
                "last_update": now.isoformat(),
                "markets": [
                    {
                        "key": "h2h",
                        "outcomes": [
                            {"name": away, "price": pinnacle_odds[2]},
                            {"name": home, "price": pinnacle_odds[0]},
                            {"name": "Draw", "price": pinnacle_odds[1]},
                        ],
                    }
                ],
            }
        )
    for bkey, odds in (soft_books or {}).items():
        bookmakers.append(
            {
                "key": bkey,
                "last_update": now.isoformat(),
                "markets": [
                    {
                        "key": "h2h",
                        "outcomes": [
                            {"name": home, "price": odds[0]},
                            {"name": "Draw", "price": odds[1]},
                            {"name": away, "price": odds[2]},
                        ],
                    }
                ],
            }
        )
    return {
        "id": fid,
        "sport_key": LEAGUES[code].sport_key,
        "commence_time": (now + timedelta(hours=5)).isoformat(),
        "home_team": home,
        "away_team": away,
        "bookmakers": bookmakers,
    }


def test_ml_booster_inserts_model_version_without_rewriting_24_existing_picks(monkeypatch):
    now = datetime.now(timezone.utc)
    raw = _eu_h2h_event("I1", now, soft_books={"unibet_eu": (2.18, 3.10, 3.40)})
    repeat = dict(raw, id="sealed-0")
    page = providers.TheOddsApiProvider.normalize("I1", [repeat, raw])
    monkeypatch.setattr(scan, "fit_live_league_params", lambda *_: (-0.05, 0.02))
    monkeypatch.setattr(scan, "archive_anchor", lambda *_: (None, "MID_SEASON"))
    old_picks = {
        (f"the_odds_api:sealed-{i}", "ML"): ("HOME", f"old-model-{i}") for i in range(24)
    }
    ledger = old_picks.copy()
    inserts = []

    class Conn(_QuotaLedgerConn):
        def execute(self, sql, params=()):
            if "insert into public.salmo_picks_ledger" in sql.lower():
                assert "%(model_version)s" in sql
                assert "on conflict (fixture_key,market) do nothing" in " ".join(sql.lower().split())
                key = (params["fixture_key"], params["market"])
                assert key not in ledger, "Existing ledger row must not be rewritten"
                ledger[key] = (params["side"], params["model_version"])
                inserts.append(params)
                return _FakeCursor([("pick-ml-booster", "a" * 64)])
            if "SELECT fixture_key, market, selection FROM public.salmo_picks_ledger" in " ".join(sql.split()):
                return _FakeCursor([(fixture, market, selection)
                                    for (fixture, market), (selection, _) in ledger.items()
                                    if fixture in params[0]])
            return super().execute(sql, params)

    result = scan.evaluate(Conn(), [page], ["I1"], now, now + timedelta(days=7), publish=True,
                           data_provider="the_odds_api", scan_mode="ml-booster")

    assert result["inserted_count"] == 1
    params, = inserts
    assert params["model_version"] == result["versions"]["model_version"] == "live-dc-elo-bivariate-v1"
    assert params["fixture_key"] == "the_odds_api:toa-evt-1"
    assert params["model_metadata"].obj["scan_mode"] == "ml-booster"
    assert len(ledger) == 25
    assert {key: ledger[key] for key in old_picks} == old_picks


def test_ml_booster_parsing_pinnacle_devig_ev_and_min_odds_150():
    now = datetime.now(timezone.utc)
    kickoff = now + timedelta(hours=5)
    pockets, weights = scan.read_policy()

    # 1. Valid soft EU books against Pinnacle (M4_TopDown_SharpOpen, EV in [+2%, +15%], odds >= 1.50)
    # Pinnacle (2.00, 3.40, 3.90) -> Shin fair home prob ~ 0.4836 -> fair odds ~ 2.0677
    # unibet_eu 2.18 -> EV ~ +5.4% (PLAYABLE HIGH_CONFIDENCE); onexbet 2.60 -> EV > 15% (OUTLIER_REJECTED)
    raw = _eu_h2h_event(
        "I1",
        now,
        pinnacle_odds=(2.00, 3.40, 3.90),
        soft_books={
            "unibet_eu": (2.18, 3.10, 3.40),
            "betway": (2.15, 3.15, 3.45),
            "betsson": (2.12, 3.10, 3.50),
            "williamhill": (2.05, 3.20, 3.50),
            "onexbet": (2.60, 3.10, 3.40),
        },
    )
    page = providers.TheOddsApiProvider.normalize("I1", [raw])
    boards, times = {}, {}
    for key, book, prices, ts in scan.parse_boards(page[0], now, kickoff, with_timestamps=True):
        boards.setdefault(key, {})[book] = prices
        times.setdefault(key, {})[book] = ts

    metrics = Counter()
    rows = scan.prices_for_fixture(
        boards, None, "I1", "MID_SEASON", pockets, weights, metrics, quote_times=times, scan_mode="ml-booster"
    )
    assert len(rows) == 1
    row = rows[0]
    expected_fair = devig_market("ML", [2.00, 3.40, 3.90])[0]
    assert row["market"] == "ML"
    assert row["side"] == "HOME"
    assert row["sharp"] == "pinnacle"
    assert row["strategy"] == "M4_TOPDOWN_SHARP"
    assert row["book"] == "unibet_eu"
    assert row["odds"] == 2.18
    assert row["prob"] == pytest.approx(expected_fair, abs=1e-6)
    assert 2.0 <= row["ev"] <= 15.0
    assert row["tier"] == "HIGH_CONFIDENCE"
    assert row["published"] is True
    assert metrics["outlier_rejections"] == 1
    offers_by_key = {o["bookmaker_key"]: o for o in row["offers"]}
    assert offers_by_key["onexbet"]["execution_band"] == "OUTLIER_REJECTED"
    assert offers_by_key["unibet_eu"]["is_best_price"] is True
    assert offers_by_key["unibet_eu"]["bookmaker_label"] == "Unibet EU"

    # 2. Strict odds >= 1.50 guard in ml-booster mode: 1.49 rejected, 1.50 accepted
    low_rejected = _eu_h2h_event(
        "E0",
        now,
        pinnacle_odds=(1.35, 5.20, 9.00),
        soft_books={"unibet_eu": (1.49, 4.80, 8.00)},
    )
    page_low = providers.TheOddsApiProvider.normalize("E0", [low_rejected])
    boards_low = {}
    for key, book, prices in scan.parse_boards(page_low[0], now, kickoff):
        boards_low.setdefault(key, {})[book] = prices
    assert scan.prices_for_fixture(boards_low, None, "E0", "MID_SEASON", pockets, weights, Counter(), scan_mode="ml-booster") == []

    boundary_ok = _eu_h2h_event(
        "E0",
        now,
        pinnacle_odds=(1.35, 5.20, 9.00),
        soft_books={"unibet_eu": (1.50, 4.80, 8.00)},
    )
    page_ok = providers.TheOddsApiProvider.normalize("E0", [boundary_ok])
    boards_ok = {}
    for key, book, prices in scan.parse_boards(page_ok[0], now, kickoff):
        boards_ok.setdefault(key, {})[book] = prices
    ok_rows = scan.prices_for_fixture(boards_ok, None, "E0", "MID_SEASON", pockets, weights, Counter(), scan_mode="ml-booster")
    assert len(ok_rows) == 1 and ok_rows[0]["odds"] == 1.50

    # 3. Pinnacle is strictly required in ml-booster mode (soft-only consensus skipped)
    no_pin = _eu_h2h_event(
        "I1",
        now,
        pinnacle_odds=None,
        soft_books={
            "unibet_eu": (2.18, 3.10, 3.40),
            "betway": (2.00, 3.40, 3.90),
            "betsson": (2.00, 3.40, 3.90),
            "williamhill": (2.00, 3.40, 3.90),
            "22bet": (2.00, 3.40, 3.90),
        },
    )
    page_np = providers.TheOddsApiProvider.normalize("I1", [no_pin])
    boards_np = {}
    for key, book, prices in scan.parse_boards(page_np[0], now, kickoff):
        boards_np.setdefault(key, {})[book] = prices
    np_metrics = Counter()
    assert scan.prices_for_fixture(boards_np, None, "I1", "MID_SEASON", pockets, weights, np_metrics, scan_mode="ml-booster") == []
    assert np_metrics["ml_booster_no_pinnacle"] == 1


def test_ml_booster_deduplicates_existing_fixture_market_and_cross_provider_picks(monkeypatch):
    now = datetime.now(timezone.utc)
    raw = _eu_h2h_event(
        "I1",
        now,
        fid="toa-dup-1",
        pinnacle_odds=(2.00, 3.40, 3.90),
        soft_books={"unibet_eu": (2.18, 3.10, 3.40)},
    )
    page = providers.TheOddsApiProvider.normalize("I1", [raw])
    monkeypatch.setattr(scan, "fit_live_league_params", lambda *_: (-0.05, 0.0))

    # Case A: Same-provider (fixture_key, market) already exists (even with different selection AWAY vs HOME) -> skipped!
    conn_same = _QuotaLedgerConn(existing_same_provider=[("the_odds_api:toa-dup-1", "ML", "AWAY")])
    saved_same = []
    monkeypatch.setattr(scan, "insert_pick", lambda c, row: saved_same.append(row) or ("pid-1", "a" * 64))
    res_same = scan.evaluate(
        conn_same, [page], ["I1"], now, now + timedelta(days=2), publish=True,
        data_provider="the_odds_api", scan_mode="ml-booster",
    )
    assert res_same["inserted_count"] == 0
    assert res_same["preview_count"] == 0
    assert saved_same == []
    assert res_same["counts"]["correlated_side_db_skipped"] == 1

    # Case B: Cross-provider OddsPapi pick already exists for Inter Milan vs Napoli ML -> skipped!
    conn_cross = _QuotaLedgerConn(
        existing_other_provider=[("I1", now + timedelta(hours=5), "Inter Milan", "Napoli", "ML", "HOME")]
    )
    saved_cross = []
    monkeypatch.setattr(scan, "insert_pick", lambda c, row: saved_cross.append(row) or ("pid-2", "b" * 64))
    res_cross = scan.evaluate(
        conn_cross, [page], ["I1"], now, now + timedelta(days=2), publish=True,
        data_provider="the_odds_api", scan_mode="ml-booster",
    )
    assert res_cross["inserted_count"] == 0
    assert saved_cross == []
    assert res_cross["counts"]["correlated_side_db_skipped"] == 1


def test_oddspapi_230_cap_triggers_automatic_fallback_to_ml_booster(monkeypatch, tmp_path):
    now = datetime.now(timezone.utc)
    monkeypatch.setenv("ODDSPAPI_API_KEY", "test-op")
    monkeypatch.setenv("THE_ODDS_API_KEY", "test-toa")
    monkeypatch.delenv("ODDSPAPI_PAUSED", raising=False)
    monkeypatch.setattr(scan, "DEFAULT_CACHE_DIR", tmp_path)
    monkeypatch.setattr(scan, "send_admin_alert", lambda *_: False)
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    # OddsPapi already at 230/250 -> must skip OddsPapi completely and fall back to The Odds API ml-booster
    conn = _QuotaLedgerConn(oddspapi_used=230, the_odds_api_used=100, the_odds_api_reported=100)
    urls_called = []

    def fake_get(url, *, params=None, **_):
        urls_called.append(url)
        assert "oddspapi.io" not in url, "OddsPapi must NOT be called when local usage >= 230"
        if url.endswith("/sports"):
            return httpx.Response(200, json=[{"key": LEAGUES["I1"].sport_key, "active": True}])
        if url.endswith("/events"):
            return httpx.Response(200, json=[{"id": "e1", "commence_time": (now + timedelta(hours=5)).isoformat()}])
        if url.endswith("/odds"):
            return httpx.Response(
                200,
                json=[_eu_h2h_event("I1", now, soft_books={"unibet_eu": (2.18, 3.10, 3.40)})],
                headers={"x-requests-used": "101", "x-requests-remaining": "399"},
            )
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    boards, report = scan.fetch_scan_boards(
        conn, uuid4(), ["I1"], 12, "auto", mode="full", start=now, end=now + timedelta(days=7)
    )
    assert report["data_provider"] == "the_odds_api"
    assert report["effective_mode"] == "ml-booster"
    assert report["quota_stopped"] is False
    assert report["billable_calls_used"] == 1
    assert len(boards) == 1
    assert "fallback_reason" in report
    assert any(u.endswith("/odds") for u in urls_called)


def test_the_odds_api_400_blocks_booster_while_preserving_425_settlement_reserve(monkeypatch):
    now = datetime.now(timezone.utc)
    monkeypatch.setenv("THE_ODDS_API_KEY", "test-toa")
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: False)

    # Pure unit boundary checks (80% scanner = 400/500, 85% settlement = 425/500, >=15% buffer untouched)
    assert providers.the_odds_api_booster_quota_available(399, 0, 1) is True
    assert providers.the_odds_api_booster_quota_available(400, 0, 1) is False
    assert providers.the_odds_api_booster_quota_available(100, 400, 1) is False
    assert providers.the_odds_api_quota_available(400, 400, 2) is True  # Settlement reserve intact!
    assert providers.the_odds_api_quota_available(423, 423, 2) is True
    assert providers.the_odds_api_quota_available(424, 0, 2) is False
    assert providers.the_odds_api_quota_available(0, 425, 2) is False

    # Booster at 400/500 -> blocked with ZERO network calls
    conn_400 = _QuotaLedgerConn(the_odds_api_used=400, the_odds_api_reported=400, the_odds_api_limit=500)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("No HTTP call allowed when ml-booster cap 400/500 is reached")

    monkeypatch.setattr(providers.httpx, "get", fail_if_called)
    boards, report = scan.fetch_scan_boards(
        conn_400, uuid4(), ["I1", "E0"], 10, "the_odds_api", mode="ml-booster", start=now, end=now + timedelta(days=7)
    )
    assert boards == []
    assert report["quota_stopped"] is True
    assert report["billable_calls_used"] == 0
    assert "400/500" in report["reason"]

    # Meanwhile at 400/500 (and up to 423/500), settlement `/scores` (cost 2) MUST STILL SUCCEED!
    scores_calls = []

    def fake_scores(url, **_):
        scores_calls.append(url)
        return httpx.Response(200, json=[], headers={"x-requests-used": "402", "x-requests-remaining": "98"})

    monkeypatch.setattr(providers.httpx, "get", fake_scores)
    payload, _ = providers.request(
        conn_400, "the_odds_api", "/sports/soccer_epl/scores/", uuid4(), 10, {"daysFrom": 3}, "test-toa"
    )
    assert payload == []
    assert len(scores_calls) == 1

    # And at 424/500, settlement `/scores` (cost 2 -> 426 > 425) MUST BE BLOCKED!
    conn_424 = _QuotaLedgerConn(the_odds_api_used=424, the_odds_api_reported=424, the_odds_api_limit=500)
    with pytest.raises(providers.TheOddsApiQuotaStop, match="425/500"):
        providers.request(
            conn_424, "the_odds_api", "/sports/soccer_epl/scores/", uuid4(), 10, {"daysFrom": 3}, "test-toa"
        )


def test_off_season_and_empty_schedule_guard_wastes_zero_credits(monkeypatch):
    # Static calendar guard: June is off-season for all European leagues; Dec is active
    assert is_league_in_season("E0", date(2026, 6, 15)) is False
    assert is_league_in_season("E0", date(2026, 12, 1)) is True

    now = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)

    class ScanClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz is not None else now.replace(tzinfo=None)

    monkeypatch.setattr(scan, "datetime", ScanClock)
    monkeypatch.setenv("THE_ODDS_API_KEY", "test-toa")
    # Flag G1 explicitly off-season; mark D1 inactive in /sports; mark E0 empty in /events; keep I1 active with 1 fixture
    patched = dict(LEAGUES)
    patched["G1"] = League(
        LEAGUES["G1"].name, LEAGUES["G1"].tournament, LEAGUES["G1"].sport_key,
        LEAGUES["G1"].api_football, LEAGUES["G1"].group, off_season=True,
    )
    monkeypatch.setattr(scan, "LEAGUES", patched)
    monkeypatch.setattr("pipelines.scanner.league_registry.LEAGUES", patched)

    conn = _QuotaLedgerConn(the_odds_api_used=20, the_odds_api_reported=20)
    odds_called = []

    def fake_get(url, **_):
        if url.endswith("/sports"):
            # Only I1 and E0 are active; D1 is off-season/inactive
            return httpx.Response(
                200,
                json=[
                    {"key": LEAGUES["I1"].sport_key, "active": True},
                    {"key": LEAGUES["E0"].sport_key, "active": True},
                    {"key": LEAGUES["D1"].sport_key, "active": False},
                ],
            )
        if url.endswith(f"/{LEAGUES['E0'].sport_key}/events"):
            return httpx.Response(200, json=[])  # Idle league -> 0 credits!
        if url.endswith(f"/{LEAGUES['I1'].sport_key}/events"):
            return httpx.Response(200, json=[{"id": "e-i1", "commence_time": (now + timedelta(days=2)).isoformat()}])
        if url.endswith(f"/{LEAGUES['I1'].sport_key}/odds"):
            odds_called.append(url)
            return httpx.Response(200, json=[], headers={"x-requests-used": "21", "x-requests-remaining": "479"})
        raise AssertionError(f"Unexpected URL (should have been skipped with 0 credits): {url}")

    monkeypatch.setattr(providers.httpx, "get", fake_get)
    _, report = scan.fetch_scan_boards(
        conn, uuid4(), ["G1", "D1", "E0", "I1"], 10, "the_odds_api",
        mode="ml-booster", start=now, end=now + timedelta(days=7),
    )
    assert report["skipped_off_season_leagues"] == ["G1", "D1"]
    assert report["skipped_empty_schedule_leagues"] == ["E0"]
    assert report["billable_calls_used"] == 1
    assert len(odds_called) == 1
    assert sum(r["cost"] for r in conn.ledger_rows) == 1


def test_cli_mode_validation_and_workflow_cron_schedule(monkeypatch):
    # --mode ml-booster cannot be combined with --provider oddspapi
    monkeypatch.setattr(sys, "argv", ["scan", "--mode", "ml-booster", "--provider", "oddspapi"])
    with pytest.raises(SystemExit) as exc:
        scan.main()
    assert exc.value.code == 2

    # Verify workflow YAML has exact 6-cron Phase 10.8B 15-slot schedule + workflow_dispatch + verify_batch3_readiness
    wf_path = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "salmo-prematch-scan-and-settle.yml"
    wf_text = wf_path.read_text(encoding="utf-8")
    for expected_cron in (
        "'17 8 * * 5'",   # Fri 08:17 UTC (15:17 WIB) Full 3-batch
        "'17 8 * * 6'",   # Sat 08:17 UTC (15:17 WIB) Full 3-batch (shared CF trigger with Fri)
        "'17 9 * * 2'",   # Tue 09:17 UTC (16:17 WIB) ML Booster
        "'17 9 * * 4'",   # Thu 09:17 UTC (16:17 WIB) ML Booster
        "'17 9 * * 0'",   # Sun 09:17 UTC (16:17 WIB) ML Booster
        "'17 23 * * *'",  # Daily 23:17 UTC H+1 Auto-Settlement
    ):
        assert expected_cron in wf_text, f"Missing cron {expected_cron}"
    assert "workflow_dispatch:" in wf_text
    assert "verify_batch3_readiness:" in wf_text
    assert "vars.SALMO_FORWARD_ENABLED == 'true'" in wf_text
    assert "--mode full" in wf_text
    assert "--mode ml-booster" in wf_text
    assert "--max-calls 18" in wf_text
    assert "--max-calls 8" in wf_text
    assert "python pipelines/scanner/settle_picks.py" in wf_text
