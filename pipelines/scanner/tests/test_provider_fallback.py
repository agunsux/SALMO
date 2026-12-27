from datetime import datetime, timedelta, timezone
import os
import sys
from uuid import uuid4

import httpx
import pytest

from pipelines.archive.db import get_connection
from pipelines.scanner import providers, run_7day_scan as scan
from pipelines.scanner.league_registry import LEAGUES
from pipelines.scanner.seal import verify_seal
from pipelines.scanner.settle_picks import settle_pending_picks


@pytest.fixture
def conn():
    url = os.getenv("SALMO_LEDGER_TEST_DB_URL")
    if not url:
        pytest.skip("requires migrated test database")
    with get_connection(url) as db, db.transaction(force_rollback=True):
        db.execute("UPDATE public.quota_state SET consumed=0, reserved=0 WHERE provider='oddspapi'")
        yield db


@pytest.fixture
def scan_env(monkeypatch, tmp_path):
    monkeypatch.setenv("ODDSPAPI_API_KEY", "test-oddspapi")
    monkeypatch.setenv("THE_ODDS_API_KEY", "test-odds-api")
    for name in ("ODDSPAPI_PAUSED", "PAUSE_ODDSPAPI", "ODDS_PAPI_PAUSED", "ODDS_PAPI_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(scan, "DEFAULT_CACHE_DIR", tmp_path)
    monkeypatch.setattr(scan.time, "sleep", lambda _: None)
    monkeypatch.setattr(providers, "send_admin_alert", lambda *_: None)


def account(used=10):
    return httpx.Response(200, json={"subscriptions": [{
        "is_active": True, "request_count": used, "request_limit": 250,
        "bookmakers": ["pinnacle", *scan.SOFT_SLUGS[:5]],
    }]})


def event(code, now, *, high_variance=False):
    # Put away first to verify name-based mapping, not positional mapping.
    betfair = (3.0, 2.0, 2.0) if high_variance else (2.27, 2.0, 2.0)
    anchor = (2.70, 3.3, 2.90) if high_variance else (2.0, 3.3, 3.8)
    home, away = "Home FC", "Away FC"
    return {"id": "foreign-" + code, "sport_key": LEAGUES[code].sport_key,
            "commence_time": (now + timedelta(hours=4)).isoformat(), "home_team": home, "away_team": away,
            "bookmakers": [
                {"key": book, "last_update": now.isoformat(), "markets": [
                    {"key": "h2h", "outcomes": [{"name": name, "price": price}
                                                for name, price in zip((away, home, "Draw"), (odds[2], *odds[:2]))]},
                    {"key": "h2h_lay", "outcomes": [{"name": home, "price": 9.0}]},
                ]} for book, odds in (("pinnacle", anchor), ("betfair_ex_eu", betfair), ("onexbet", (4.0, 2.0, 2.0)))
            ]}


def _active_sports_response():
    return httpx.Response(200, json=[{"key": lg.sport_key, "active": True} for lg in LEAGUES.values()])


def _upcoming_events_response(now):
    return httpx.Response(200, json=[{"id": "evt-1", "commence_time": (now + timedelta(hours=4)).isoformat()}])


@pytest.mark.parametrize("provider,cost", [("oddspapi", 12), ("the_odds_api", 6)])
def test_core_only_call_budget(conn, scan_env, monkeypatch, provider, cost):
    now = datetime.now(timezone.utc)
    calls = []

    def get(url, *, params, **_):
        if url.endswith("/account"):
            return account()
        if url.endswith("/sports"):
            return _active_sports_response()
        if url.endswith("/events"):
            return _upcoming_events_response(now)
        calls.append((url, params))
        return httpx.Response(200, json=[])

    monkeypatch.setattr(providers.httpx, "get", get)
    leagues = scan.select_leagues(list(LEAGUES), True)
    assert set(leagues) == {"I1", "D1", "E0", "E1", "T1", "I2"}
    assert scan.select_leagues(list(LEAGUES), False) == list(LEAGUES)
    run = uuid4()
    _, report = scan.fetch_scan_boards(conn, run, leagues, 12, provider)
    assert len(calls) == report["billable_calls_used"] == cost
    assert conn.execute("SELECT SUM(cost_units) FROM public.api_quota_ledger WHERE scan_id=%s", (run,)).fetchone()[0] == cost
    if provider == "oddspapi":
        assert len(report["batches"]) == 2
        assert [c for b in report["batches"] for c in b] == leagues
    else:
        assert {url for url, _ in calls} == {f"https://api.the-odds-api.com/v4/sports/{LEAGUES[c].sport_key}/odds" for c in leagues}
        assert all(params == {"apiKey": "test-odds-api", "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}
                   for _, params in calls)


@pytest.mark.parametrize("status,error", [(429, {}), (402, {}), (200, {"message": "Quota exhausted"}),
                                           (400, {"message": "Maximum of 3 tournament IDs"})])
def test_auto_fallback_and_emergency_buffer(conn, scan_env, monkeypatch, caplog, status, error):
    now = datetime.now(timezone.utc)
    calls, alerts = [], []

    def get(url, **_):
        if url.endswith("/sports"):
            return _active_sports_response()
        if url.endswith("/events"):
            return _upcoming_events_response(now)
        calls.append(url)
        if url.endswith("/account"):
            return account()
        if url.endswith("/odds-by-tournaments"):
            return httpx.Response(status, json=error)
        return httpx.Response(200, json=[event("I1", now)], headers={"x-requests-remaining": "14"})

    monkeypatch.setattr(providers.httpx, "get", get)
    monkeypatch.setattr(scan, "send_admin_alert", lambda *args: alerts.append(args))
    boards, report = scan.fetch_scan_boards(conn, uuid4(), ["I1", "D1"], 6, "auto")
    assert report["data_provider"] == "the_odds_api" and report["quota_stopped"]
    assert report["requests_remaining"] == 14 and len(calls) == 3 and len(alerts) == 1
    assert "Switching scan from OddsPapi to The Odds API" in caplog.text
    result = scan.evaluate(conn, boards, ["I1", "D1"], now, now + timedelta(days=1), True,
                           data_provider=report["data_provider"])
    assert result["inserted_count"] == 1
    assert conn.execute("SELECT model_metadata->>'data_provider' FROM public.salmo_picks_ledger WHERE pick_id=%s",
                        (result["inserted"][0]["pick_id"],)).fetchone() == ("the_odds_api",)
    _, next_report = scan.fetch_scan_boards(conn, uuid4(), ["I1"], 6, "the_odds_api")
    assert next_report["quota_stopped"] and next_report["billable_calls_used"] == 0
    assert len(calls) == 3


@pytest.mark.parametrize("stop", ["missing_key", "local_cap", "cached_account_cap", "fresh_account_near_cap"])
def test_auto_skips_oddspapi_before_network(conn, scan_env, monkeypatch, stop):
    now = datetime.now(timezone.utc)
    if stop == "missing_key":
        monkeypatch.delenv("ODDSPAPI_API_KEY")
    elif stop == "local_cap":
        conn.execute("""INSERT INTO public.api_quota_ledger(provider, endpoint, month_key, scan_id, cost_units)
                      VALUES ('oddspapi', '/odds-by-tournaments', date_trunc('month', now() AT TIME ZONE 'UTC'), %s, 230)""",
                     (uuid4(),))
    elif stop == "cached_account_cap":
        conn.execute("""INSERT INTO public.api_quota_ledger
                        (provider, endpoint, month_key, scan_id, cost_units, reported_count, reported_limit)
                        VALUES ('oddspapi', '/account', date_trunc('month', now() AT TIME ZONE 'UTC'), %s, 0, 230, 250)""",
                     (uuid4(),))

    calls = []
    def get(url, **_):
        if url.endswith("/sports"):
            return _active_sports_response()
        if url.endswith("/events"):
            return _upcoming_events_response(now)
        calls.append(url)
        if stop == "fresh_account_near_cap" and url.endswith("/account"):
            return account(used=226)
        assert "api.the-odds-api.com" in url
        return httpx.Response(200, json=[])

    monkeypatch.setattr(providers.httpx, "get", get)
    _, report = scan.fetch_scan_boards(conn, uuid4(), ["I1"], 6, "auto")
    assert report["data_provider"] == "the_odds_api" and report["billable_calls_used"] == 1
    assert len(calls) == (2 if stop == "fresh_account_near_cap" else 1)


@pytest.mark.parametrize("high_variance", [False, True])
def test_normalized_offers_persist_and_seal(conn, high_variance):
    now = datetime.now(timezone.utc)
    raw = event("I1", now, high_variance=high_variance)
    page = providers.TheOddsApiProvider.normalize("I1", [raw])
    result = scan.evaluate(conn, [page], ["I1"], now, now + timedelta(days=1), True, data_provider="the_odds_api")
    pick, = result["inserted"]
    pid = pick["pick_id"]
    payload, seal, tier, key = conn.execute(
        "SELECT seal_payload, seal_hash, risk_tier, fixture_key FROM public.salmo_picks_ledger WHERE pick_id=%s", (pid,),
    ).fetchone()
    assert verify_seal(payload, seal) and key == "the_odds_api:foreign-I1"
    assert tier == ("HIGH_VARIANCE" if high_variance else "CORE")
    offers = {row[0]: row[1:] for row in conn.execute(
        """SELECT bookmaker_key, bookmaker_role, decimal_odds, net_odds, execution_band, is_best_price
           FROM public.pick_bookmaker_offers WHERE pick_id=%s""", (pid,),
    )}
    role, raw_odds, net, band, best = offers["betfair_exchange"]
    assert (role, band, best) == ("EXCHANGE", "PLAYABLE", True)
    assert float(net) == pytest.approx(1 + (float(raw_odds) - 1) * 0.98)
    assert offers["pinnacle"][0] == "SHARP_ANCHOR"
    assert offers["onexbet"][-2:] == ("OUTLIER_REJECTED", False)
    # Switching back to OddsPapi must not reseal the same match under its different ID.
    page[0]["fixtureId"] = "odds-papi-id"
    result = scan.evaluate(conn, [page], ["I1"], now, now + timedelta(days=1), True)
    assert result["inserted_count"] == 0


def test_cli_core_only_live_preview(conn, monkeypatch):
    from contextlib import nullcontext

    def fetch(db, run, leagues, cap, provider, **kwargs):
        assert db is conn and set(leagues) == {"I1", "D1", "E0", "E1", "T1", "I2"}
        assert (cap, provider) == (6, "the_odds_api")
        return [], {"data_provider": provider, "effective_mode": "ml-booster"}

    monkeypatch.setattr(scan, "fetch_scan_boards", fetch)
    monkeypatch.setattr(scan, "connect", lambda: nullcontext(conn))
    monkeypatch.setattr(scan, "configure", lambda: None)
    monkeypatch.setattr(conn, "execute", lambda sql: None if sql == "SET TRANSACTION READ ONLY" else pytest.fail(sql))
    monkeypatch.setattr(scan, "evaluate", lambda *_, publish, data_provider, scan_mode="full": {
        "publish": publish, "provider": data_provider, "scan_mode": scan_mode
    })
    monkeypatch.setattr(sys, "argv", ["scan", "--core-only", "--provider", "the_odds_api", "--max-calls", "6", "--live-preview"])
    assert scan.main() == 0


def test_foreign_pick_clv_in_migrated_postgres(conn):
    now = datetime.now(timezone.utc)
    page = providers.TheOddsApiProvider.normalize("I1", [event("I1", now)])
    result = scan.evaluate(conn, [page], ["I1"], now, now + timedelta(days=1), True, data_provider="the_odds_api")
    pid = result["inserted"][0]["pick_id"]
    kickoff = now - timedelta(hours=4)
    # Age this synthetic pick, then re-enable the real settlement/immutability trigger.
    conn.execute("ALTER TABLE public.salmo_picks_ledger DISABLE TRIGGER USER")
    conn.execute("UPDATE public.salmo_picks_ledger SET kickoff_utc=%s, sealed_at=%s WHERE pick_id=%s",
                 (kickoff, kickoff - timedelta(hours=1), pid))
    conn.execute("ALTER TABLE public.salmo_picks_ledger ENABLE TRIGGER USER")
    conn.execute("""INSERT INTO archive.matches_canonical
                    (match_uid, league_code, season_code, match_date, kickoff_utc,
                     home_team_id, away_team_id, home_team_name, away_team_name, home_goals, away_goals,
                     outcome_1x2, btts_yes, over_25, goal_diff, pin_close_h, pin_close_d, pin_close_a)
                    VALUES (%s, 'I1', '2627', %s, %s, 'home', 'away', 'Home', 'Away',
                            2, 1, 'H', true, true, 1, 1.9, 3.6, 4.3)""",
                 (str(uuid4()), kickoff.date(), kickoff))
    # A nearby same-team row outside the kickoff window must not make score or CLV ambiguous.
    other = kickoff - timedelta(hours=12)
    conn.execute("""INSERT INTO archive.matches_canonical
                    (match_uid, league_code, season_code, match_date, kickoff_utc,
                     home_team_id, away_team_id, home_team_name, away_team_name, home_goals, away_goals,
                     outcome_1x2, btts_yes, over_25, goal_diff, pin_close_h, pin_close_d, pin_close_a)
                    VALUES (%s, 'I1', '2627', %s, %s, 'other-home', 'other-away', 'Home', 'Away',
                            0, 2, 'A', false, false, -2, 3.0, 3.6, 2.3)""",
                 (str(uuid4()), other.date(), other))

    def no_requests(*_):
        pytest.fail("Archive settlement and closing CLV must not require an OddsPapi call")

    stats = settle_pending_picks(conn, now_utc=now, oddspapi_key="test", req_fn=no_requests)
    assert stats["tier2_resolved"] == stats["settled"] == 1
    status, prob, clv, seal = conn.execute(
        "SELECT settlement_status, closing_sharp_prob, clv_pct, seal_hash FROM public.salmo_picks_ledger WHERE pick_id=%s",
        (pid,),
    ).fetchone()
    assert status == "WIN" and prob is not None and clv is not None
    assert seal == result["inserted"][0]["seal_hash"]


def test_core_only_and_the_odds_api_normalization_without_db():
    from collections import Counter
    from pipelines.scanner.league_registry import build_league_batches

    core_leagues = scan.select_leagues(list(LEAGUES), True)
    assert set(core_leagues) == {"I1", "D1", "E0", "E1", "T1", "I2"}
    assert len(build_league_batches(core_leagues, batch_size=5)) == 2
    assert scan.select_leagues(list(LEAGUES), False) == list(LEAGUES)

    now = datetime.now(timezone.utc)
    kickoff = now + timedelta(hours=4)
    pockets, weights = scan.read_policy()
    for high_variance, expected_tier in ((False, "CORE"), (True, "HIGH_VARIANCE")):
        page = providers.TheOddsApiProvider.normalize("I1", [event("I1", now, high_variance=high_variance)])
        assert len(page) == 1
        assert set(page[0]["bookmakerOdds"].keys()) == {"pinnacle", "betfair_exchange", "onexbet"}
        boards = {}
        times = {}
        for key, book, prices, ts in scan.parse_boards(page[0], now, kickoff, with_timestamps=True):
            boards.setdefault(key, {})[book] = prices
            times.setdefault(key, {})[book] = ts
        metrics = Counter()
        rows_ex_only = scan.prices_for_fixture(boards, None, "I1", "MID_SEASON", pockets, weights, metrics, quote_times=times)
        # Phase 11H: exchanges (betfair_exchange) are excluded from PLAYABLE selection.
        assert rows_ex_only == []
        assert metrics["outlier_rejections"] == 1

        # Add a non-exchange retail soft book matching the net price to verify CORE/HIGH_VARIANCE & offer metadata.
        soft_price = 2.96 if high_variance else 2.24
        boards[("ML", None)]["unibet_nl"] = [soft_price, 2.0, 2.0]
        times[("ML", None)]["unibet_nl"] = times[("ML", None)]["betfair_exchange"]
        metrics = Counter()
        rows = scan.prices_for_fixture(boards, None, "I1", "MID_SEASON", pockets, weights, metrics, quote_times=times)
        assert len(rows) == 1
        row = rows[0]
        assert row["book"] == "unibet_nl"
        assert row["sharp"] == "pinnacle"
        assert row["risk_tier"] == expected_tier
        assert row["ref_stake_u"] == (0.50 if high_variance else 1.00)
        assert metrics["outlier_rejections"] == 1
        offers = {o["bookmaker_key"]: o for o in row["offers"]}
        assert offers["pinnacle"]["bookmaker_role"] == "SHARP_ANCHOR"
        assert offers["betfair_exchange"]["bookmaker_role"] == "EXCHANGE"
        assert offers["betfair_exchange"]["execution_band"] == "SKIP"
        assert offers["betfair_exchange"]["net_odds"] == pytest.approx(
            1 + (offers["betfair_exchange"]["decimal_odds"] - 1) * 0.98
        )
        assert offers["onexbet"]["execution_band"] == "OUTLIER_REJECTED"
