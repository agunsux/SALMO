"""Unit tests for Phase 7C Option A 3-for-3 Zero-Quota Slot Swap (B1/SP1/F1 -> I2/E2/G1)."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.quant.features import LEAGUE_TOTAL_MATCHWEEKS
from pipelines.scanner.league_registry import (
    LEAGUES,
    RETIRED_LEAGUES,
    SETTLEMENT_LEAGUES,
    TOURNAMENT_BATCHES,
    build_league_batches,
)
from pipelines.scanner.providers import THE_ODDS_API_ODDS_ENDPOINTS
from pipelines.scanner.run_7day_scan import pocket_status, read_policy, select_leagues
from pipelines.scanner.settle_picks import LEAGUE_SPORT_KEYS, settle_pending_picks, teams_match


def test_active_15_league_registry_and_exact_three_batches():
    assert len(LEAGUES) == 15
    assert set(LEAGUES.keys()) == {
        "I1", "T1", "E1", "I2", "E2",
        "E0", "D1", "SC0", "E3", "G1",
        "POL", "SWZ", "DNK", "JPN", "AUT",
    }

    # Retired leagues MUST NOT be scanned
    for retired in ("B1", "SP1", "F1", "P1"):
        assert retired not in LEAGUES
        assert retired in RETIRED_LEAGUES
        assert retired in SETTLEMENT_LEAGUES
        assert f"/sports/{RETIRED_LEAGUES[retired].sport_key}/odds" not in THE_ODDS_API_ODDS_ENDPOINTS

    # Exact 3 batches x 5 = 15 leagues (Phase 10.8B Free-Tier 2x/wk OP schedule)
    batches = build_league_batches(list(LEAGUES.keys()), batch_size=5)
    assert len(batches) == 3
    assert all(len(b) == 5 for b in batches)
    assert batches == [list(b) for b in TOURNAMENT_BATCHES]
    assert batches[0] == ["I1", "T1", "E1", "I2", "E2"]
    assert batches[1] == ["E0", "D1", "SC0", "E3", "G1"]
    assert batches[2] == ["POL", "SWZ", "DNK", "JPN", "AUT"]


def test_verified_provider_mappings_for_i2_e2_g1():
    assert LEAGUES["I2"].tournament == 53
    assert LEAGUES["I2"].sport_key == "soccer_italy_serie_b"
    assert LEAGUES["I2"].api_football == 136

    assert LEAGUES["E2"].tournament == 24
    assert LEAGUES["E2"].sport_key == "soccer_england_league1"
    assert LEAGUES["E2"].api_football == 41
    assert LEAGUE_TOTAL_MATCHWEEKS["E2"] == 46

    assert LEAGUES["G1"].tournament == 185
    assert LEAGUES["G1"].sport_key == "soccer_greece_super_league"
    assert LEAGUES["G1"].api_football == 197


def test_phase7c_edge_policy_statuses_for_i2_e2_g1_and_markets():
    pockets, _ = read_policy()

    assert pockets[("I2", "ML")]["status"] == "GO"
    assert pocket_status(pockets, "I2", "ML") == "ACTIVE"

    assert pockets[("E2", "ML")]["status"] == "PILOT_WATCHLIST"
    assert pocket_status(pockets, "E2", "ML") == "PILOT"

    assert pockets[("G1", "ML")]["status"] == "SHADOW"
    assert pocket_status(pockets, "G1", "ML") == "SHADOW"

    # AH & OU25 remain strictly DISABLED; BTTS stays SHADOW (research-only)
    for lg in ("I2", "E2", "G1"):
        assert pockets[(lg, "AH")]["status"] == "DISABLED"
        assert pockets[(lg, "OU25")]["status"] == "DISABLED"
        assert pocket_status(pockets, lg, "AH") == "DISABLED"
        assert pocket_status(pockets, lg, "OU") == "DISABLED"
        assert pocket_status(pockets, lg, "BTTS") == "SHADOW"

    assert set(select_leagues(list(LEAGUES.keys()), core_only=True)) == {"I1", "T1", "E1", "I2", "E0", "D1"}


def test_retired_leagues_pending_picks_still_settle_via_tier1():
    # Hard Guardrail #1: retired leagues B1/SP1/F1 retain sport_keys for settling remaining PENDING picks.
    assert LEAGUE_SPORT_KEYS["B1"] == "soccer_belgium_first_div"
    assert LEAGUE_SPORT_KEYS["SP1"] == "soccer_spain_la_liga"
    assert LEAGUE_SPORT_KEYS["F1"] == "soccer_france_ligue_one"

    now = datetime(2026, 12, 6, 23, 0, tzinfo=timezone.utc)
    ko_sp1 = now - timedelta(hours=5)
    ko_f1 = now - timedelta(hours=6)

    pending = [
        (
            "pick-sp1-pending",
            "op-sp1-1",
            "SP1",
            ko_sp1,
            "Sevilla",
            "Real Betis",
            "ML",
            None,
            "HOME",
            Decimal("2.30"),
            "oddspapi",
        ),
        (
            "pick-f1-pending",
            "op-f1-1",
            "F1",
            ko_f1,
            "Lyon",
            "Marseille",
            "ML",
            None,
            "DRAW",
            Decimal("3.40"),
            "oddspapi",
        ),
    ]

    class _FakeCursor:
        def __init__(self, rows, rowcount=1):
            self._rows = rows
            self.rowcount = rowcount

        def fetchall(self):
            return list(self._rows)

        def fetchone(self):
            return self._rows[0] if self._rows else None

    class _FakeConn:
        def __init__(self):
            self.updates = []

        @contextmanager
        def transaction(self):
            yield self

        def execute(self, sql, params=()):
            norm = " ".join(sql.split())
            if "FROM public.salmo_picks_ledger" in norm:
                return _FakeCursor(pending)
            if "FROM archive.matches_canonical" in norm:
                return _FakeCursor([])
            if "UPDATE public.salmo_picks_ledger" in norm:
                self.updates.append(params)
                return _FakeCursor([], rowcount=1)
            raise AssertionError(f"Unexpected SQL: {norm}")

    called_endpoints = []

    def fake_req(_conn, provider, endpoint, *_args):
        called_endpoints.append((provider, endpoint))
        if endpoint == "/sports/soccer_spain_la_liga/scores/":
            return (
                [
                    {
                        "completed": True,
                        "commence_time": ko_sp1.isoformat().replace("+00:00", "Z"),
                        "home_team": "Sevilla",
                        "away_team": "Real Betis",
                        "scores": [
                            {"name": "Sevilla", "score": "2"},
                            {"name": "Real Betis", "score": "0"},
                        ],
                    }
                ],
                "q1",
            )
        if endpoint == "/sports/soccer_france_ligue_one/scores/":
            return (
                [
                    {
                        "completed": True,
                        "commence_time": ko_f1.isoformat().replace("+00:00", "Z"),
                        "home_team": "Lyon",
                        "away_team": "Marseille",
                        "scores": [
                            {"name": "Lyon", "score": "1"},
                            {"name": "Marseille", "score": "1"},
                        ],
                    }
                ],
                "q2",
            )
        if endpoint == "/historical-odds":
            return {}, "q-clv"
        raise AssertionError(f"Unexpected provider call: {(provider, endpoint)}")

    conn = _FakeConn()
    stats = settle_pending_picks(
        conn,
        now_utc=now,
        odds_api_key="mock-toa",
        oddspapi_key="",
        matcher=TeamMatcher(),
        req_fn=fake_req,
        sleep_fn=lambda _: None,
    )
    assert stats["settled"] == 2
    assert stats["tier1_resolved"] == 2
    assert ("the_odds_api", "/sports/soccer_spain_la_liga/scores/") in called_endpoints
    assert ("the_odds_api", "/sports/soccer_france_ligue_one/scores/") in called_endpoints
    assert len(conn.updates) == 2


@pytest.mark.parametrize(
    "league,provider_home,provider_away,fd_home,fd_away",
    [
        ("I2", "FC Südtirol", "US Catanzaro 1929", "Sudtirol", "Catanzaro"),
        ("I2", "Carrarese Calcio 1908", "AC Reggiana 1919", "Carrarese", "Reggiana"),
        ("E2", "Bristol Rovers", "Peterborough United", "Bristol Rvs", "Peterboro"),
        ("E2", "Sheffield Wednesday", "Wycombe Wanderers", "Sheffield Weds", "Wycombe"),
        ("E2", "Bolton Wanderers", "MK Dons", "Bolton", "Milton Keynes Dons"),
        ("G1", "Olympiacos Piraeus", "PAOK Thessaloniki", "Olympiakos", "PAOK"),
        ("G1", "AEK Athens", "Asteras Aktor", "AEK", "Asteras Tripolis"),
        ("G1", "AEL Larissa", "Volos NPS", "Larisa", "Volos NFC"),
    ],
)
def test_deterministic_team_matching_for_i2_e2_g1(league, provider_home, provider_away, fd_home, fd_away):
    matcher = TeamMatcher()
    assert teams_match(provider_home, provider_away, fd_home, fd_away, league, matcher)
