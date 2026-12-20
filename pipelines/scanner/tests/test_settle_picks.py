"""Unit tests for SALMO 3-Tier Zero-Cost Auto-Settlement & Zero-Quota Pinnacle CLV Engine."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import re
from typing import Any, List, Optional, Tuple

import pytest

from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.scanner.providers import (
    ODDSPAPI_ALLOWED_ENDPOINTS,
    THE_ODDS_API_SCORES_RE,
    request as provider_request,
    the_odds_api_quota_available,
)
from pipelines.scanner.settle_picks import (
    CLV_SLEEP_SECONDS,
    LEAGUE_SPORT_KEYS,
    TIER3_SLEEP_SECONDS,
    parse_oddspapi_score,
    parse_the_odds_api_score,
    settle_pending_picks,
    teams_match,
)

# The exact 7 mutable columns permitted by `public.salmo_guard_sealed_pick()` trigger
TRIGGER_ALLOWED_MUTABLE_COLS = frozenset(
    {
        "settlement_status",
        "final_home_goals",
        "final_away_goals",
        "pnl_units",
        "closing_sharp_prob",
        "clv_pct",
        "settled_at",
    }
)


class _FakeCursor:
    def __init__(self, rows: List[tuple], rowcount: int = 1):
        self._rows = rows
        self.rowcount = rowcount

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


class _FakeConn:
    """In-memory DB double supporting `conn.transaction()` and SQL assertions."""

    def __init__(
        self,
        pending_rows: List[tuple],
        archive_exact: Optional[dict] = None,
        archive_window: Optional[dict] = None,
        oddspapi_monthly_used: int = 50,
        archive_close: Optional[dict] = None,
    ):
        self.pending_rows = pending_rows
        self.archive_exact = archive_exact or {}
        self.archive_window = archive_window or {}
        self.oddspapi_monthly_used = oddspapi_monthly_used
        self.archive_close = archive_close or {}
        self.updates: List[Tuple[str, tuple]] = []
        self.quota_updates: List[tuple] = []

    @contextmanager
    def transaction(self):
        yield self

    def execute(self, sql: str, params: tuple = ()):
        norm = " ".join(sql.split())
        if "FROM public.salmo_picks_ledger" in norm:
            return _FakeCursor(self.pending_rows)
        if "SELECT home_goals, away_goals FROM archive.matches_canonical" in norm:
            code, _, _, _, _, home, _, away, _ = params
            hit = self.archive_exact.get((code, home.lower(), away.lower()))
            return _FakeCursor([hit] if hit else [])
        if "SELECT home_team_name, away_team_name, home_goals, away_goals FROM archive.matches_canonical" in norm:
            code = params[0]
            return _FakeCursor(self.archive_window.get(code, []))
        if "SELECT home_team_name, away_team_name, pin_close_h, pin_close_d, pin_close_a" in norm:
            return _FakeCursor(self.archive_close.get(params[0], []))
        if "SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger" in norm:
            return _FakeCursor([(self.oddspapi_monthly_used,)])
        if "UPDATE public.api_quota_ledger SET reported_count=" in norm:
            self.quota_updates.append(params)
            return _FakeCursor([], rowcount=1)
        if "UPDATE public.salmo_picks_ledger" in norm:
            self.updates.append((norm, params))
            return _FakeCursor([], rowcount=1)
        raise AssertionError(f"Unexpected SQL in FakeConn: {norm}")


def _sample_pick(
    pick_id: str,
    league_code: str,
    kickoff: datetime,
    home: str,
    away: str,
    market: str,
    line: Optional[float],
    selection: str,
    odds: float = 2.0,
    provider_fid: str = "fix-1001",
    data_provider: str = "oddspapi",
) -> tuple:
    return (
        pick_id,
        provider_fid,
        league_code,
        kickoff,
        home,
        away,
        market,
        line,
        selection,
        Decimal(str(odds)),
        data_provider,
    )


def test_all_10_target_league_sport_keys_and_provider_guards():
    expected = {
        # Active 15 leagues (Phase 10.8B 3 batches: 8 published + 7 SHADOW)
        "E0": "soccer_epl",
        "E1": "soccer_efl_champ",
        "E2": "soccer_england_league1",
        "E3": "soccer_england_league2",
        "I1": "soccer_italy_serie_a",
        "I2": "soccer_italy_serie_b",
        "D1": "soccer_germany_bundesliga",
        "T1": "soccer_turkey_super_league",
        "P1": "soccer_portugal_primeira_liga",
        "G1": "soccer_greece_super_league",
        "SC0": "soccer_spl",
        "POL": "soccer_poland_ekstraklasa",
        "SWZ": "soccer_switzerland_superleague",
        "DNK": "soccer_denmark_superliga",
        "JPN": "soccer_japan_j_league",
        "AUT": "soccer_austria_bundesliga",
        # Retired leagues preserved strictly for settling remaining PENDING picks
        "SP1": "soccer_spain_la_liga",
        "F1": "soccer_france_ligue_one",
        "B1": "soccer_belgium_first_div",
    }
    assert LEAGUE_SPORT_KEYS == expected
    for sk in expected.values():
        assert THE_ODDS_API_SCORES_RE.fullmatch(f"/sports/{sk}/scores/")

    assert "/scores" in ODDSPAPI_ALLOWED_ENDPOINTS
    assert the_odds_api_quota_available(423, 0, 2) is True
    assert the_odds_api_quota_available(424, 0, 2) is False
    assert the_odds_api_quota_available(100, 424, 2) is False

    # API-Football must be completely rejected by transport layer
    with pytest.raises(ValueError, match="not permitted"):
        provider_request(None, "api_football", "/fixtures", "run", 10, {}, "dummy")


def test_zero_overdue_picks_makes_zero_external_api_calls():
    conn = _FakeConn(pending_rows=[])
    calls: List[tuple] = []

    def fail_if_called(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("External API must NOT be called when 0 overdue picks exist")

    stats = settle_pending_picks(
        conn,
        odds_api_key="test-odds-key",
        oddspapi_key="test-op-key",
        req_fn=fail_if_called,
        matcher=TeamMatcher(),
    )
    assert stats == {"eligible": 0}
    assert calls == []
    assert conn.updates == []


def test_tier1_the_odds_api_parsing_normalization_and_incomplete_ignored():
    ko = datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc)
    matcher = TeamMatcher()
    records = [
        # Incomplete fixture MUST be ignored even if scores exist
        {
            "id": "live1",
            "sport_key": "soccer_epl",
            "commence_time": "2026-11-28T15:00:00Z",
            "completed": False,
            "home_team": "Arsenal",
            "away_team": "Chelsea",
            "scores": [{"name": "Arsenal", "score": "1"}, {"name": "Chelsea", "score": "0"}],
        },
        # Completed fixture with reversed score list order & alias team names
        {
            "id": "ft1",
            "sport_key": "soccer_epl",
            "commence_time": "2026-11-28T15:00:00Z",
            "completed": True,
            "home_team": "Manchester City",
            "away_team": "Wolverhampton Wanderers",
            "scores": [
                {"name": "Wolverhampton Wanderers", "score": "1"},
                {"name": "Manchester City", "score": "3"},
            ],
        },
    ]

    # Live / incomplete ignored
    assert parse_the_odds_api_score(records, "E0", ko, "Arsenal", "Chelsea", matcher=matcher) is None

    # Alias + reversed scores array resolves exact (3, 1)
    assert parse_the_odds_api_score(records, "E0", ko, "Man City", "Wolves", matcher=matcher) == ("FT", 3, 1)

    # Anti-collision guard: Man United must NOT match Man City
    assert not teams_match("Manchester City", "Wolves", "Man United", "Wolves", "E0", matcher=matcher)
    # Accent & club affix normalization
    assert teams_match("Beşiktaş JK", "Galatasaray SK", "Besiktas", "Galatasaray", "T1", matcher=matcher)
    assert teams_match("AC Milan", "Inter Milan", "Milan", "Inter", "I1", matcher=matcher)
    assert not teams_match("AC Milan", "Juventus", "Inter Milan", "Juventus", "I1", matcher=matcher)


def test_tier1_groups_by_league_once_and_settles_all_markets_trigger_safely():
    now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    ko = now - timedelta(hours=5)

    # 5 picks across 1 league (E0) covering ML, AH -0.75, Asian O/U 2.25, Asian O/U 3.0, BTTS
    # Score will be Home 2 - 1 Away (3 total goals, home margin +1):
    # - ML HOME @ 2.10 -> WIN (+1.10)
    # - AH -0.75 HOME @ 2.00 -> HALF_WIN (+0.50)
    # - OU 2.25 OVER @ 1.90 -> WIN (+0.90)
    # - OU 3.00 UNDER @ 1.95 -> PUSH (0)
    # - BTTS YES @ 1.80 -> WIN (+0.80)
    rows = [
        _sample_pick("p-ml", "E0", ko, "Man City", "Wolves", "ML", None, "HOME", 2.10, "op-1"),
        _sample_pick("p-ah", "E0", ko, "Man City", "Wolves", "AH", -0.75, "HOME", 2.00, "op-1"),
        _sample_pick("p-ou225", "E0", ko, "Man City", "Wolves", "OU", 2.25, "OVER", 1.90, "op-1"),
        _sample_pick("p-ou30", "E0", ko, "Man City", "Wolves", "OU", 3.00, "UNDER", 1.95, "op-1"),
        _sample_pick("p-btts", "E0", ko, "Man City", "Wolves", "BTTS", None, "YES", 1.80, "op-1"),
    ]
    conn = _FakeConn(pending_rows=rows)
    api_calls: List[Tuple[str, str]] = []
    sleeps: List[float] = []

    hist_payload = {
        "bookmakers": {
            "pinnacle": {
                "markets": {
                    "101": {
                        "outcomes": {
                            "101": {"players": {"0": [{"active": True, "createdAt": (ko - timedelta(minutes=2)).isoformat(), "price": 1.95}]}},
                            "102": {"players": {"0": [{"active": True, "createdAt": (ko - timedelta(minutes=2)).isoformat(), "price": 3.80}]}},
                            "103": {"players": {"0": [{"active": True, "createdAt": (ko - timedelta(minutes=2)).isoformat(), "price": 4.10}]}},
                        }
                    }
                }
            }
        }
    }

    def fake_req(c, provider, endpoint, run, cap, params, key):
        api_calls.append((provider, endpoint))
        if provider == "the_odds_api":
            assert endpoint == "/sports/soccer_epl/scores/"
            assert params == {"daysFrom": 3}
            return (
                [
                    {
                        "id": "epl-1",
                        "commence_time": ko.isoformat().replace("+00:00", "Z"),
                        "completed": True,
                        "home_team": "Manchester City",
                        "away_team": "Wolverhampton Wanderers",
                        "scores": [
                            {"name": "Manchester City", "score": "2"},
                            {"name": "Wolverhampton Wanderers", "score": "1"},
                        ],
                    }
                ],
                "ledger-t1",
            )
        if provider == "oddspapi" and endpoint == "/historical-odds":
            return hist_payload, "ledger-clv"
        raise AssertionError(f"Unexpected API call: {provider} {endpoint}")

    stats = settle_pending_picks(
        conn,
        odds_api_key="test-odds-key",
        oddspapi_key="test-op-key",
        req_fn=fake_req,
        sleep_fn=sleeps.append,
        now_utc=now,
        matcher=TeamMatcher(),
    )

    assert stats["eligible"] == 5
    assert stats["tier1_api_calls"] == 1  # Grouped: ONLY 1 The Odds API call for all 5 E0 picks!
    assert stats["tier1_resolved"] == 5
    assert stats["settled"] == 5
    assert stats["clv_fetches"] == 1  # Cached per fixture_id
    assert sleeps == [CLV_SLEEP_SECONDS]
    assert api_calls == [
        ("the_odds_api", "/sports/soccer_epl/scores/"),
        ("oddspapi", "/historical-odds"),
    ]

    # Verify exact 5-outcome settlements & PnL + trigger-safe SQL UPDATE columns
    by_id = {params[6]: (sql, params) for sql, params in conn.updates}
    assert by_id["p-ml"][1][0] == "WIN"
    assert by_id["p-ml"][1][3] == Decimal("1.10")
    assert by_id["p-ml"][1][4] is not None  # closing_sharp_prob computed from /historical-odds
    assert by_id["p-ml"][1][5] is not None  # clv_pct computed

    assert by_id["p-ah"][1][0] == "HALF_WIN"
    assert by_id["p-ah"][1][3] == Decimal("0.50")

    assert by_id["p-ou225"][1][0] == "WIN"
    assert by_id["p-ou225"][1][3] == Decimal("0.90")

    assert by_id["p-ou30"][1][0] == "PUSH"
    assert by_id["p-ou30"][1][3] == Decimal("0")

    assert by_id["p-btts"][1][0] == "WIN"
    assert by_id["p-btts"][1][3] == Decimal("0.80")

    for sql, _params in conn.updates:
        set_clause = sql.split("SET ", 1)[1].split(" WHERE ", 1)[0]
        touched_cols = {part.split("=")[0].strip() for part in set_clause.split(",")}
        assert touched_cols <= TRIGGER_ALLOWED_MUTABLE_COLS
        assert "WHERE pick_id = %s AND settlement_status = 'PENDING'" in sql


def test_tier1_to_tier2_archive_fallback_when_key_missing_or_older_than_3_days():
    now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    old_ko = now - timedelta(days=5)  # Older than Tier 1 3-day window
    recent_ko = now - timedelta(hours=6)

    # Asian O/U 0.75 (1 goal -> HALF_WIN) and Asian O/U 2.25 (2 goals -> HALF_LOSS)
    rows = [
        _sample_pick("p-old", "I1", old_ko, "AC Milan", "Inter Milan", "OU", 0.75, "OVER", 1.80, "op-old"),
        _sample_pick("p-recent", "D1", recent_ko, "Bayern Munich", "Borussia Dortmund", "OU", 2.25, "OVER", 2.00, "op-rec"),
    ]
    conn = _FakeConn(
        pending_rows=rows,
        archive_exact={("I1", "ac milan", "inter milan"): (1, 0)},
        archive_window={"D1": [("Bayern Munich", "Dortmund", 1, 1)]},
    )
    api_calls: List[Tuple[str, str]] = []

    def fake_req(c, provider, endpoint, run, cap, params, key):
        api_calls.append((provider, endpoint))
        if provider == "the_odds_api":
            # Simulate Tier 1 missing the Bundesliga fixture
            return [], "ledger-t1"
        raise AssertionError(f"Tier 3 should not run when Tier 2 resolves: {provider} {endpoint}")

    stats = settle_pending_picks(
        conn,
        skip_clv=True,
        odds_api_key="test-odds-key",
        oddspapi_key="test-op-key",
        req_fn=fake_req,
        now_utc=now,
        matcher=TeamMatcher(),
    )

    # I1 (>3.5d old) skipped Tier 1 automatically; only D1 called Tier 1, missed, and resolved in Tier 2!
    assert api_calls == [("the_odds_api", "/sports/soccer_germany_bundesliga/scores/")]
    assert stats["tier1_api_calls"] == 1
    assert stats["tier2_resolved"] == 2
    assert stats["settled"] == 2

    by_id = {params[6]: params for _sql, params in conn.updates}
    assert by_id["p-old"][0] == "HALF_WIN"
    assert by_id["p-old"][3] == Decimal("0.40")
    assert by_id["p-recent"][0] == "HALF_LOSS"
    assert by_id["p-recent"][3] == Decimal("-0.5")


def test_tier3_oddspapi_fallback_rate_limit_and_quota_guard():
    now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    ko = now - timedelta(hours=6)

    # Case A: Tier 1 absent (no key) + Tier 2 miss -> Tier 3 resolves via OddsPapi /scores with >= 1.1s sleep
    rows = [_sample_pick("p-t3", "T1", ko, "Fenerbahce", "Trabzonspor", "OU", 4.0, "UNDER", 1.90, "op-t3-1")]
    conn = _FakeConn(pending_rows=rows, oddspapi_monthly_used=120)
    calls: List[Tuple[str, str]] = []
    sleeps: List[float] = []

    def fake_req_ok(c, provider, endpoint, run, cap, params, key):
        calls.append((provider, endpoint))
        if endpoint == "/account":
            return (
                {
                    "current_subscription_id": "sub1",
                    "subscriptions": [{"subscription_id": "sub1", "is_active": True, "request_count": 120, "request_limit": 250}],
                },
                "acct-1",
            )
        if endpoint == "/scores":
            assert params == {"fixtureId": "op-t3-1"}
            return {"fixtureId": "op-t3-1", "status": "FT", "score": {"fulltime": {"home": 2, "away": 2}}}, "score-1"
        raise AssertionError(f"Unexpected call: {provider} {endpoint}")

    stats = settle_pending_picks(
        conn,
        skip_clv=True,
        odds_api_key=None,
        oddspapi_key="test-op-key",
        req_fn=fake_req_ok,
        sleep_fn=sleeps.append,
        now_utc=now,
        matcher=TeamMatcher(),
    )
    assert stats["tier3_api_calls"] == 1
    assert stats["tier3_resolved"] == 1
    assert stats["settled"] == 1
    assert calls == [("oddspapi", "/account"), ("oddspapi", "/scores")]
    assert len(sleeps) == 1 and sleeps[0] >= 1.1
    assert sleeps[0] == TIER3_SLEEP_SECONDS
    # 4 total goals on Asian O/U 4.0 UNDER -> exact PUSH (0)
    assert conn.updates[0][1][0] == "PUSH"
    assert conn.updates[0][1][3] == Decimal("0")

    # Case B: OddsPapi monthly ledger at 230/250 -> Tier 3 MUST NOT call /scores or /account
    conn_capped = _FakeConn(pending_rows=rows, oddspapi_monthly_used=230)
    capped_calls: List[tuple] = []

    def fail_if_called(*args, **kwargs):
        capped_calls.append(args)
        raise AssertionError("OddsPapi must not be called when monthly usage >= 230")

    stats_capped = settle_pending_picks(
        conn_capped,
        skip_clv=True,
        odds_api_key=None,
        oddspapi_key="test-op-key",
        req_fn=fail_if_called,
        now_utc=now,
        matcher=TeamMatcher(),
    )
    assert stats_capped["tier3_skipped_quota"] == 1
    assert stats_capped["unresolved"] == 1
    assert stats_capped.get("settled", 0) == 0
    assert capped_calls == []


@pytest.mark.parametrize("archived_close", [True, False])
def test_foreign_pick_settles_and_uses_archived_pinnacle_close(archived_close):
    from pipelines.scanner.pricing import devig_market

    now = datetime.now(timezone.utc)
    kickoff = now - timedelta(hours=4)
    pick = _sample_pick("pick", "T1", kickoff, "Fenerbahce", "Besiktas", "ML", None, "HOME",
                        provider_fid="foreign-id", data_provider="the_odds_api")
    prices = (1.9, 3.6, 4.3)
    conn = _FakeConn([pick], archive_window={"T1": [("Fenerbahçe", "Beşiktaş", 2, 0)]},
                     archive_close={"T1": [("Fenerbahçe", "Beşiktaş", *prices)]} if archived_close else {})

    def no_requests(*_):
        pytest.fail("Foreign fixture must not be sent to OddsPapi for scores or historical odds")

    stats = settle_pending_picks(conn, now_utc=now, oddspapi_key="test", req_fn=no_requests, matcher=TeamMatcher())
    assert stats["tier2_resolved"] == stats["settled"] == 1
    _, update = conn.updates[0]
    assert update[:4] == ("WIN", 2, 0, 1)
    if archived_close:
        fair = devig_market("ML", prices)[0]
        assert update[4:6] == (fair, round((fair * 2 - 1) * 100, 4))
    else:
        assert update[4:6] == (None, None)


def test_parse_oddspapi_score_variants_and_unfinished_rejection():
    ko = datetime(2026, 11, 29, 14, 0, tzinfo=timezone.utc)
    assert parse_oddspapi_score({"status": "LIVE", "homeScore": 1, "awayScore": 0}) is None
    assert parse_oddspapi_score({"status": "CANCELLED"}) == ("VOID", None, None)
    assert parse_oddspapi_score(
        {"data": [{"fixtureId": "f9", "statusId": 2, "participant1Score": 2, "participant2Score": 0}]},
        fixture_id="f9",
    ) == ("FT", 2, 0)
    # Official OddsPapi v4 `/v4/scores` numeric period schema ("0"=FT, "1"=1H, "2"=2H)
    assert parse_oddspapi_score(
        {
            "fixtureId": "f10",
            "scores": {
                "0": {"participant1Score": 3, "participant2Score": 1, "updatedAt": "2026-11-29T15:52:00Z"},
                "1": {"participant1Score": 1, "participant2Score": 1, "updatedAt": "2026-11-29T14:47:00Z"},
                "2": {"participant1Score": 2, "participant2Score": 0, "updatedAt": "2026-11-29T15:52:00Z"},
            },
        },
        fixture_id="f10",
        kickoff=ko,
    ) == ("FT", 3, 1)
    # Halftime-only numeric period schema (missing "2" and updatedAt < kickoff+105m) must NOT settle prematurely
    assert (
        parse_oddspapi_score(
            {
                "fixtureId": "f11",
                "scores": {
                    "0": {"participant1Score": 1, "participant2Score": 0, "updatedAt": "2026-11-29T14:46:00Z"},
                    "1": {"participant1Score": 1, "participant2Score": 0, "updatedAt": "2026-11-29T14:46:00Z"},
                },
            },
            fixture_id="f11",
            kickoff=ko,
        )
        is None
    )
    # Period-named `scores.periods.fulltime` regulation score
    assert parse_oddspapi_score(
        {
            "fixtureId": "f12",
            "statusId": 2,
            "scores": {"periods": {"fulltime": {"home": 1, "away": 1}, "result": {"home": 2, "away": 1}}},
        },
        fixture_id="f12",
        kickoff=ko,
    ) == ("FT", 1, 1)


@pytest.mark.parametrize("archived_close", [False, True])
def test_tier1_settles_the_odds_api_pick_without_oddspapi_calls(archived_close):
    from pipelines.scanner.pricing import devig_market

    now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    ko = now - timedelta(hours=5)
    pick = _sample_pick(
        "p-toa-t1",
        "E0",
        ko,
        "Arsenal",
        "Chelsea",
        "ML",
        None,
        "HOME",
        odds=2.10,
        provider_fid="toa-evt-99",
        data_provider="the_odds_api",
    )
    prices = (1.95, 3.60, 4.20)
    conn = _FakeConn(
        pending_rows=[pick],
        archive_close={"E0": [("Arsenal", "Chelsea", *prices)]} if archived_close else {},
    )
    api_calls: List[Tuple[str, str]] = []

    def fake_req(c, provider, endpoint, run, cap, params, key):
        api_calls.append((provider, endpoint))
        if provider == "the_odds_api" and endpoint == "/sports/soccer_epl/scores/":
            return (
                [
                    {
                        "id": "toa-evt-99",
                        "commence_time": ko.isoformat().replace("+00:00", "Z"),
                        "completed": True,
                        "home_team": "Arsenal",
                        "away_team": "Chelsea",
                        "scores": [
                            {"name": "Arsenal", "score": "2"},
                            {"name": "Chelsea", "score": "0"},
                        ],
                    }
                ],
                "ledger-t1",
            )
        raise AssertionError(f"Unexpected API call for the_odds_api pick: {provider} {endpoint}")

    stats = settle_pending_picks(
        conn,
        odds_api_key="test-odds-key",
        oddspapi_key="test-op-key",
        req_fn=fake_req,
        sleep_fn=lambda _: None,
        now_utc=now,
        matcher=TeamMatcher(),
    )

    assert api_calls == [("the_odds_api", "/sports/soccer_epl/scores/")]
    assert stats["tier1_resolved"] == 1
    assert stats["settled"] == 1
    _, update = conn.updates[0]
    assert update[:4] == ("WIN", 2, 0, Decimal("1.10"))
    if archived_close:
        fair = devig_market("ML", prices)[0]
        assert update[4:6] == (fair, round((fair * 2.10 - 1) * 100, 4))
    else:
        assert update[4:6] == (None, None)
