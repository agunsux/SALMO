import ast
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import pytest

from pipelines.tennis import guards
from pipelines.tennis import run_daily_tennis as runner
from pipelines.tennis.elo import k_factor
from pipelines.tennis.guards import PlayerHistory, evaluate_tennis_signal
from pipelines.tennis.pricing import power_devig
from pipelines.tennis.settlement import RetirementRule


NOW = datetime(2027, 1, 17, 1, 0, tzinfo=timezone.utc)
STARTS = NOW + timedelta(hours=4)


class FakeResponse:
    def __init__(self, status_code, payload, headers=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.text = text

    def json(self):
        return self._payload


class FakeResult:
    def __init__(self, rows=None, rowcount=1):
        self._rows = list(rows or [])
        self.rowcount = rowcount

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class FakeTx:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeTennisDb:
    def __init__(self, *, football_used=0, tennis_used=0, monthly_limit=500, ratings=None, pending_rows=None):
        self.football_used = football_used
        self.tennis_used = tennis_used
        self.monthly_limit = monthly_limit
        self.ratings = dict(ratings or {})
        self.pending_rows = list(pending_rows or [])
        self.inserted_picks = []
        self.quota_logs = []
        self.settled_updates = []

    def transaction(self):
        return FakeTx()

    def close(self):
        pass

    def execute(self, sql, params=None):
        norm = " ".join(sql.split()).lower()
        if "from public.api_quota_ledger" in norm and "from public.salmo_tennis_quota_ledger" in norm:
            return FakeResult([(self.football_used, self.tennis_used, self.monthly_limit)])
        if "insert into public.salmo_tennis_quota_ledger" in norm:
            self.quota_logs.append(params)
            self.tennis_used += int(params[2])
            return FakeResult(rowcount=1)
        if "select event_id from public.salmo_tennis_picks_ledger" in norm:
            return FakeResult([(r[3],) for r in self.pending_rows])
        if "from public.salmo_tennis_player_ratings" in norm and "for update" in norm:
            tour, names = params
            found = [
                (name, self.ratings[(tour, name)][0], self.ratings[(tour, name)][1])
                for name in names
                if (tour, name) in self.ratings
            ]
            return FakeResult(found)
        if "select tour, player_name, elo_rating" in norm and "from public.salmo_tennis_player_ratings" in norm:
            tours, names = params
            found = [
                (t, n, vals[0], vals[1], vals[2], vals[3])
                for (t, n), vals in self.ratings.items()
                if t in tours and n in names
            ]
            return FakeResult(found)
        if "insert into public.salmo_tennis_picks_ledger" in norm:
            self.inserted_picks.append(params)
            return FakeResult([(f"11111111-1111-4111-8111-{len(self.inserted_picks):012d}", params["seal_hash"])])
        if "select pick_id::text, tour, sport_key, event_id" in norm:
            return FakeResult(self.pending_rows)
        if "update public.salmo_tennis_picks_ledger" in norm:
            self.settled_updates.append(params)
            return FakeResult(rowcount=1)
        if "insert into public.salmo_tennis_player_ratings" in norm:
            tour, pname, new_elo, new_n, match_at, retired = params
            self.ratings[(tour, pname)] = (float(new_elo), int(new_n), match_at, bool(retired))
            return FakeResult(rowcount=1)
        raise AssertionError(f"Unexpected SQL in FakeTennisDb: {norm}")


def test_zero_football_imports_and_zero_oddspapi_in_runner():
    src = Path(runner.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported_modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.append(node.module)
    for mod in imported_modules:
        assert not mod.startswith(("pipelines.scanner", "pipelines.quant", "pipelines.archive")), mod
    lower_src = src.lower()
    assert "oddspapi.io" not in lower_src
    assert "oddspapi_api_key" not in lower_src
    assert "odds_papi_key" not in lower_src


def test_discovery_filters_main_tour_singles_only():
    sports_payload = [
        {"key": "tennis_atp_aus_open_singles", "active": True, "title": "ATP Australian Open"},
        {"key": "tennis_wta_aus_open_singles", "active": True, "title": "WTA Australian Open"},
        {"key": "tennis_atp_qatar_open", "active": True, "title": "ATP Qatar Open"},
        {"key": "tennis_wta_qatar_open", "active": True, "title": "WTA Qatar Open"},
        {"key": "tennis_atp_dubai", "active": True, "title": "ATP Dubai"},
        {"key": "tennis_wta_dubai", "active": True, "title": "WTA Dubai"},
        {"key": "tennis_atp_french_open", "active": True, "title": "ATP French Open"},
        {"key": "tennis_wta_wimbledon", "active": True, "title": "WTA Wimbledon"},
        {"key": "tennis_atp_us_open", "active": True, "title": "ATP US Open"},
        {"key": "tennis_atp_indian_wells", "active": True, "title": "ATP Indian Wells"},
        {"key": "tennis_atp_miami_open", "active": True, "title": "ATP Miami Open"},
        {"key": "tennis_atp_monte_carlo_masters", "active": True, "title": "ATP Monte Carlo Masters"},
        {"key": "tennis_atp_madrid_open", "active": True, "title": "ATP Madrid Open"},
        {"key": "tennis_atp_italian_open", "active": True, "title": "ATP Italian Open"},
        {"key": "tennis_atp_cincinnati_open", "active": True, "title": "ATP Cincinnati Open"},
        {"key": "tennis_atp_aus_open_doubles", "active": True, "title": "ATP Doubles"},
        {"key": "tennis_wta_mixed_doubles", "active": True, "title": "WTA Mixed"},
        {"key": "tennis_atp_rio_open", "active": True, "title": "ATP Rio Open Doubles"},
        {"key": "tennis_atp_challenger_phoenix", "active": True, "title": "ATP Challenger"},
        {"key": "tennis_atp_itf_futures", "active": True, "title": "ITF Men"},
        {"key": "tennis_atp_aus_open_qualifying", "active": True, "title": "AO Qualifying"},
        {"key": "tennis_wta_exhibition_cup", "active": True, "title": "Exhibition"},
        {"key": "tennis_wta_junior_open", "active": True, "title": "Junior Open"},
        {"key": "tennis_atp_wheelchair_open", "active": True, "title": "Wheelchair"},
        {"key": "tennis_atp_french_open_singles", "active": False, "title": "French Open"},
        {"key": "tennis_challenger_singles", "active": True, "title": "Challenger"},
        {"key": "soccer_epl", "active": True, "title": "EPL"},
    ]

    def fake_get(url, **kwargs):
        assert url.endswith("/sports")
        return FakeResponse(200, sports_payload, headers={"x-requests-remaining": "320", "x-requests-used": "180"})

    discovered, used, rem = runner.discover_tennis_tournaments("key", http_get=fake_get)
    keys = [t["sport_key"] for t in discovered]
    assert keys[:4] == [
        "tennis_atp_aus_open_singles",
        "tennis_atp_french_open",
        "tennis_atp_us_open",
        "tennis_wta_aus_open_singles",
    ]
    assert "tennis_wta_wimbledon" in keys
    assert "tennis_atp_qatar_open" in keys
    assert "tennis_wta_qatar_open" in keys
    assert "tennis_atp_dubai" in keys
    assert "tennis_wta_dubai" in keys
    assert "tennis_atp_indian_wells" in keys
    assert "tennis_atp_miami_open" in keys
    assert "tennis_atp_monte_carlo_masters" in keys
    assert "tennis_atp_madrid_open" in keys
    assert "tennis_atp_italian_open" in keys
    assert "tennis_atp_cincinnati_open" in keys
    assert len(keys) == 15
    assert discovered[0]["best_of"] == "5"
    assert discovered[1]["best_of"] == "5"
    assert discovered[3]["best_of"] == "3"
    assert runner.infer_tour_from_sport_key("tennis_atp_qatar_open") == "ATP"
    with pytest.raises(ValueError):
        runner.infer_tour_from_sport_key("tennis_atp_aus_open_doubles")
    assert (used, rem) == (180, 320)


def test_organic_elo_upsert_preserves_newer_last_match_retired():
    class CaptureDb:
        def __init__(self):
            self.sqls = []

        def execute(self, sql, params=None):
            self.sqls.append(" ".join(sql.split()))
            if "for update" in sql.lower():
                return FakeResult([])
            return FakeResult(rowcount=1)

    db = CaptureDb()
    runner.apply_organic_elo_update(
        db,
        tour="ATP",
        player_a="Player One",
        player_b="Player Two",
        winner="Player One",
        match_status="COMPLETED",
        retired=None,
        match_at=NOW,
    )
    upsert_sql = next(s for s in db.sqls if "ON CONFLICT" in s)
    assert "EXCLUDED.last_match_at >= public.salmo_tennis_player_ratings.last_match_at" in upsert_sql
    assert "THEN EXCLUDED.last_match_retired" in upsert_sql


def test_residual_quota_guard_protects_125_football_reserve_and_85_monthly_cap():
    # Exact football reserve floor (125) -> 0 allowed calls
    at_floor = runner.compute_residual_quota_budget(reported_remaining=125, reported_used=375)
    assert at_floor.allowed_calls == 0
    assert at_floor.reason == "FOOTBALL_RESERVE_REACHED"

    # 126 remaining -> 1 scan credit (1), 0 score calls (cost=2)
    one_above = runner.compute_residual_quota_budget(reported_remaining=126, reported_used=374, cost_per_call=1)
    assert one_above.allowed_calls == 1
    assert runner.compute_residual_quota_budget(reported_remaining=126, reported_used=374, cost_per_call=2).allowed_calls == 0

    # Monthly tennis cap (85) reached even when football credits are abundant
    capped = runner.compute_residual_quota_budget(reported_remaining=350, reported_used=150, tennis_monthly_used=85)
    assert capped.allowed_calls == 0
    assert capped.reason == "TENNIS_MONTHLY_CAP_REACHED"

    # 83 tennis used -> at most 2 credits left
    near_cap = runner.compute_residual_quota_budget(reported_remaining=350, reported_used=150, tennis_monthly_used=83)
    assert near_cap.allowed_calls == 2

    # Daily limit max 4 tournaments/day even with large headroom
    healthy = runner.compute_residual_quota_budget(reported_remaining=400, reported_used=100, tennis_monthly_used=0)
    assert healthy.allowed_calls == 4

    # Missing quota header fails closed
    missing = runner.compute_residual_quota_budget(reported_remaining=None)
    assert missing.allowed_calls == 0
    assert missing.reason == "MISSING_REMAINING_CREDITS"

    # Concurrent local football ledger reservation overrides optimistic header
    stale_hdr = runner.compute_residual_quota_budget(
        reported_remaining=200, reported_used=300, football_ledger_used=374, monthly_limit=500
    )
    assert stale_hdr.allowed_calls == 1


def test_cold_start_guard_policy_warming_up_vs_active():
    # Cold-start (< 5 matches): |p_elo - p_sharp| = 0.25 bypasses MODEL_DISAGREEMENT, returns WARMING_UP
    ok, reasons, meta = evaluate_tennis_signal(
        ev_pct=0.05,
        best_soft_odds=2.10,
        p_elo=0.75,
        p_sharp=0.50,
        soft_book="unibet_eu",
        match_at=STARTS,
        a=PlayerHistory(),
        b=PlayerHistory(),
        book_rules=runner.PHASE9B_BOOK_RULES,
        matches_played_a=0,
        matches_played_b=4,
    )
    assert ok and not reasons
    assert meta["elo_status"] == "WARMING_UP"
    assert meta["model_agreement_enforced"] is False

    # Cold-start STILL strictly enforces EV, Odds, and Retirement Rule checks
    bad_ev, r_ev, _ = evaluate_tennis_signal(
        ev_pct=0.02, best_soft_odds=2.10, p_elo=0.75, p_sharp=0.50,
        soft_book="unibet_eu", match_at=STARTS, a=PlayerHistory(), b=PlayerHistory(),
        book_rules=runner.PHASE9B_BOOK_RULES, matches_played_a=0, matches_played_b=0,
    )
    assert not bad_ev and "EV_RANGE" in r_ev

    bad_book, r_book, _ = evaluate_tennis_signal(
        ev_pct=0.05, best_soft_odds=2.10, p_elo=0.75, p_sharp=0.50,
        soft_book="circa", match_at=STARTS, a=PlayerHistory(), b=PlayerHistory(),
        book_rules=runner.PHASE9B_BOOK_RULES, matches_played_a=0, matches_played_b=0,
    )
    assert not bad_book and "RETIREMENT_RULE_UNKNOWN" in r_book

    # Mature Elo (both >= 5): enforces |p_elo - p_sharp| <= 0.12 strictly
    rejected, r_active, m_active = evaluate_tennis_signal(
        ev_pct=0.05, best_soft_odds=2.10, p_elo=0.63, p_sharp=0.50,
        soft_book="unibet_eu", match_at=STARTS, a=PlayerHistory(), b=PlayerHistory(),
        book_rules=runner.PHASE9B_BOOK_RULES, matches_played_a=5, matches_played_b=5,
    )
    assert not rejected and "MODEL_DISAGREEMENT" in r_active
    assert m_active["elo_status"] == "ACTIVE"
    assert m_active["model_agreement_enforced"] is True

    accepted, r_ok, m_ok = evaluate_tennis_signal(
        ev_pct=0.05, best_soft_odds=2.10, p_elo=0.60, p_sharp=0.50,
        soft_book="unibet_eu", match_at=STARTS, a=PlayerHistory(), b=PlayerHistory(),
        book_rules=runner.PHASE9B_BOOK_RULES, matches_played_a=5, matches_played_b=6,
    )
    assert accepted and not r_ok and m_ok["elo_status"] == "ACTIVE"


def test_evaluate_tournament_events_power_devig_commission_and_seal():
    p_sharp_a, _ = power_devig(1.50, 2.75)
    # Use Betfair Exchange (2% net commission): gross 2.25 -> net = 1 + 1.25 * 0.98 = 2.225
    events = [
        {
            "id": "evt-utf8|1",
            "sport_key": "tennis_atp_aus_open_singles",
            "commence_time": STARTS.isoformat().replace("+00:00", "Z"),
            "home_team": "Tomáš Macháč",
            "away_team": "Player Beta",
            "bookmakers": [
                {
                    "key": "pinnacle",
                    "last_update": NOW.isoformat().replace("+00:00", "Z"),
                    "markets": [{"key": "h2h", "outcomes": [
                        {"name": "Tomáš Macháč", "price": 1.50},
                        {"name": "Player Beta", "price": 2.75},
                    ]}],
                },
                {
                    "key": "betfair_ex_eu",
                    "last_update": NOW.isoformat().replace("+00:00", "Z"),
                    "markets": [{"key": "h2h", "outcomes": [
                        {"name": "Tomáš Macháč", "price": 1.62},  # net ~1.6076 -> EV ~ +4.1%
                        {"name": "Player Beta", "price": 2.40},
                    ]}],
                },
                {
                    "key": "unknown_book",
                    "last_update": NOW.isoformat().replace("+00:00", "Z"),
                    "markets": [{"key": "h2h", "outcomes": [
                        {"name": "Tomáš Macháč", "price": 1.90},
                        {"name": "Player Beta", "price": 2.10},
                    ]}],
                },
            ],
        }
    ]

    # Case 1: Cold-start (both 0 matches -> WARMING_UP). Elo=0.50 vs p_sharp~0.647 (gap ~0.147 > 0.12) passes via WARMING_UP!
    picks, stats = runner.evaluate_tournament_events(
        events,
        tour="ATP",
        sport_key="tennis_atp_aus_open_singles",
        tournament_name="ATP Australian Open",
        surface="Hard",
        best_of=5,
        ratings_map={},
        now_utc=NOW,
    )
    assert len(picks) == 1
    p = picks[0]
    assert p["elo_status"] == "WARMING_UP"
    assert p["soft_book"] == "betfair_ex_eu"
    assert float(p["soft_odds"]) == pytest.approx(1.6076, rel=1e-6)
    assert float(p["sharp_prob"]) == pytest.approx(p_sharp_a, rel=1e-6)
    assert "Tom%C3%A1%C5%A1%20Mach%C3%A1%C4%8D" in p["seal_payload"]
    assert "evt-utf8%7C1" in p["seal_payload"]
    assert p["seal_hash"] == sha256(p["seal_payload"].encode("utf-8")).hexdigest()
    assert stats["warming_up"] == 1

    # Case 2: Both players >= 5 matches at 1500 Elo (p_elo=0.50 vs p_sharp~0.647 -> gap 0.147 > 0.12) -> blocked!
    ratings = {
        ("ATP", "Tomáš Macháč"): runner.PlayerRatingState("ATP", "Tomáš Macháč", 1500.0, 5, NOW - timedelta(days=2), False),
        ("ATP", "Player Beta"): runner.PlayerRatingState("ATP", "Player Beta", 1500.0, 5, NOW - timedelta(days=2), False),
    }
    picks_active, stats_active = runner.evaluate_tournament_events(
        events,
        tour="ATP",
        sport_key="tennis_atp_aus_open_singles",
        tournament_name="ATP Australian Open",
        surface="Hard",
        best_of=5,
        ratings_map=ratings,
        now_utc=NOW,
    )
    assert picks_active == []
    assert stats_active["rejected_guards"] == 1


def test_dry_run_makes_zero_paid_calls_and_zero_db_writes():
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if url.endswith("/sports"):
            return FakeResponse(
                200,
                [{"key": "tennis_atp_adelaide_singles", "active": True, "title": "ATP Adelaide"}],
                headers={"x-requests-remaining": "300", "x-requests-used": "200"},
            )
        if url.endswith("/events"):
            return FakeResponse(
                200,
                [{"id": "e1", "commence_time": STARTS.isoformat().replace("+00:00", "Z")}],
                headers={"x-requests-remaining": "300", "x-requests-used": "200"},
            )
        raise AssertionError(f"Paid endpoint called during dry-run: {url}")

    db = FakeTennisDb()
    settle_res = runner.run_tennis_settlement(db, api_key="k", dry_run=True, http_get=fake_get, now_utc=NOW)
    scan_res = runner.run_tennis_scan(db, api_key="k", dry_run=True, http_get=fake_get, now_utc=NOW)

    assert settle_res["credits_spent"] == 0
    assert scan_res["credits_spent"] == 0
    assert scan_res["oddspapi_requests"] == 0
    assert db.inserted_picks == []
    assert db.quota_logs == []
    assert all(not u.endswith("/odds") and "/scores" not in u for u in calls)


def test_settlement_and_organic_plain_elo_update():
    past_start = NOW - timedelta(hours=5)
    pending_row = (
        "22222222-2222-4222-8222-222222222222",
        "ATP",
        "tennis_atp_adelaide_singles",
        "evt-done-1",
        "Player One",
        "Player Two",
        "Player One",
        RetirementRule.ONE_SET_COMPLETED.value,
        2.10,
        past_start,
    )
    db = FakeTennisDb(pending_rows=[pending_row])

    def fake_get(url, **kwargs):
        if url.endswith("/sports"):
            return FakeResponse(200, [], headers={"x-requests-remaining": "300", "x-requests-used": "200"})
        if "/scores/" in url:
            return FakeResponse(
                200,
                [{
                    "id": "evt-done-1",
                    "completed": True,
                    "home_team": "Player One",
                    "away_team": "Player Two",
                    "scores": [{"name": "Player One", "score": "2"}, {"name": "Player Two", "score": "1"}],
                }],
                headers={"x-requests-remaining": "298", "x-requests-used": "202"},
            )
        raise AssertionError(f"Unexpected URL: {url}")

    res = runner.run_tennis_settlement(db, api_key="k", dry_run=False, http_get=fake_get, now_utc=NOW)
    assert res["settled_count"] == 1
    assert res["elo_updates"] == 1
    assert res["credits_spent"] == 2
    assert len(db.settled_updates) == 1
    assert db.settled_updates[0][0] == "WIN"
    assert float(db.settled_updates[0][5]) == pytest.approx(1.10)

    # Organic Plain Overall Elo updated from 1500.0 (k_factor(0) * 0.5)
    expected_delta = k_factor(0) * 0.5
    p1 = db.ratings[("ATP", "Player One")]
    p2 = db.ratings[("ATP", "Player Two")]
    assert p1[0] == pytest.approx(1500.0 + expected_delta, abs=1e-3)
    assert p2[0] == pytest.approx(1500.0 - expected_delta, abs=1e-3)
    assert p1[1] == 1 and p2[1] == 1
    assert p1[3] is False and p2[3] is False

    # Zero overdue pending -> 0 HTTP calls fast exit
    db_empty = FakeTennisDb(pending_rows=[])
    res_empty = runner.run_tennis_settlement(
        db_empty,
        api_key="k",
        dry_run=False,
        http_get=lambda *a, **k: (_ for _ in ()).throw(AssertionError("Must not call HTTP")),
        now_utc=NOW,
    )
    assert res_empty["status"] == "zero_overdue_pending"
    assert res_empty["credits_spent"] == 0


def test_jan_2027_australian_swing_discovery_and_exclusions():
    sports_payload = [
        {"key": "tennis_atp_aus_open_singles", "active": True, "title": "ATP Aus Open"},
        {"key": "tennis_wta_aus_open_singles", "active": True, "title": "WTA Aus Open"},
        {"key": "tennis_atp_australian_open", "active": True, "title": "ATP Australian Open"},
        {"key": "tennis_wta_australian_open", "active": True, "title": "WTA Australian Open"},
        {"key": "tennis_atp_brisbane", "active": True, "title": "ATP Brisbane International"},
        {"key": "tennis_wta_brisbane", "active": True, "title": "WTA Brisbane International"},
        {"key": "tennis_atp_adelaide", "active": True, "title": "ATP Adelaide International"},
        {"key": "tennis_wta_adelaide", "active": True, "title": "WTA Adelaide International"},
        {"key": "tennis_atp_auckland", "active": True, "title": "ASB Classic Auckland"},
        {"key": "tennis_wta_auckland", "active": True, "title": "ASB Classic Auckland"},
        {"key": "tennis_atp_united_cup", "active": True, "title": "United Cup"},
        {"key": "tennis_wta_united_cup", "active": True, "title": "United Cup"},
        {"key": "tennis_atp_hong_kong", "active": True, "title": "Hong Kong Open"},
        {"key": "tennis_wta_hobart", "active": True, "title": "Hobart International"},
        # Excluded formats
        {"key": "tennis_atp_aus_open_doubles", "active": True, "title": "AO Doubles"},
        {"key": "tennis_wta_mixed_doubles", "active": True, "title": "AO Mixed Doubles"},
        {"key": "tennis_atp_canberra_challenger", "active": True, "title": "Challenger"},
        {"key": "tennis_wta_canberra_wta_125", "active": True, "title": "Canberra WTA 125"},
        {"key": "tennis_wta_canberra_open", "active": True, "title": "Canberra WTA125"},
        {"key": "tennis_atp_itf_melbourne", "active": True, "title": "ITF"},
        {"key": "tennis_atp_aus_open_qualifying", "active": True, "title": "AO Qualifying"},
    ]

    discovered, _, _ = runner.discover_tennis_tournaments(
        "k",
        http_get=lambda url, **kw: FakeResponse(200, sports_payload, headers={"x-requests-remaining": "400", "x-requests-used": "100"}),
    )
    by_key = {t["sport_key"]: t for t in discovered}
    assert len(by_key) == 14
    assert by_key["tennis_atp_australian_open"]["best_of"] == "5"
    assert by_key["tennis_atp_australian_open"]["surface"] == "Hard"
    assert by_key["tennis_wta_australian_open"]["best_of"] == "3"
    assert all(k not in by_key for k in (
        "tennis_atp_aus_open_doubles",
        "tennis_wta_mixed_doubles",
        "tennis_atp_canberra_challenger",
        "tennis_wta_canberra_wta_125",
        "tennis_wta_canberra_open",
        "tennis_atp_itf_melbourne",
        "tennis_atp_aus_open_qualifying",
    ))


def test_ret_zero_sets_and_walkover_settle_void_without_elo_update():
    past_start = NOW - timedelta(hours=5)
    pending_rows = [
        (
            "33333333-3333-4333-8333-333333333333",
            "ATP",
            "tennis_atp_brisbane",
            "evt-ret-0",
            "Player A",
            "Player B",
            "Player A",
            RetirementRule.ONE_SET_COMPLETED.value,
            2.05,
            past_start,
        ),
        (
            "44444444-4444-4444-8444-444444444444",
            "WTA",
            "tennis_wta_brisbane",
            "evt-wo",
            "Player C",
            "Player D",
            "Player C",
            RetirementRule.ONE_SET_COMPLETED.value,
            1.90,
            past_start,
        ),
    ]
    db = FakeTennisDb(pending_rows=pending_rows)

    def fake_get(url, **kwargs):
        if url.endswith("/sports"):
            return FakeResponse(200, [], headers={"x-requests-remaining": "300", "x-requests-used": "200"})
        if "tennis_atp_brisbane/scores/" in url:
            return FakeResponse(
                200,
                [{
                    "id": "evt-ret-0",
                    "completed": True,
                    "status": "RET",
                    "home_team": "Player A",
                    "away_team": "Player B",
                    "scores": [{"name": "Player A", "score": "0"}, {"name": "Player B", "score": "0"}],
                }],
                headers={"x-requests-remaining": "298", "x-requests-used": "202"},
            )
        if "tennis_wta_brisbane/scores/" in url:
            return FakeResponse(
                200,
                [{
                    "id": "evt-wo",
                    "completed": False,
                    "status": "W/O",
                    "home_team": "Player C",
                    "away_team": "Player D",
                }],
                headers={"x-requests-remaining": "296", "x-requests-used": "204"},
            )
        raise AssertionError(f"Unexpected URL: {url}")

    res = runner.run_tennis_settlement(db, api_key="k", dry_run=False, http_get=fake_get, now_utc=NOW)
    assert res["settled_count"] == 2
    assert res["elo_updates"] == 0
    assert db.ratings == {}
    assert [u[0] for u in db.settled_updates] == ["VOID", "VOID"]
    assert [float(u[5]) for u in db.settled_updates] == [0.0, 0.0]


def test_paid_stage1_residual_quota_cap_stays_85_on_toa_free():
    assert runner._resolve_tennis_quota_config({
        "THE_ODDS_API_MONTHLY_BUDGET": "500",
        "TENNIS_MONTHLY_CREDIT_CAP": "150",
    }) == (500, 85)
    assert runner._resolve_tennis_quota_config({
        "THE_ODDS_API_MONTHLY_BUDGET": "500",
        "TENNIS_MONTHLY_CREDIT_CAP": "85",
    }) == (500, 85)
    assert runner._resolve_tennis_quota_config({
        "THE_ODDS_API_MONTHLY_BUDGET": "20000",
        "TENNIS_MONTHLY_CREDIT_CAP": "160",
    }) == (20000, 160)
