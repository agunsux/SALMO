from datetime import datetime, timedelta, timezone

import pytest

from pipelines.scanner import run_7day_scan as scanner
from pipelines.scanner.team_dedupe import (
    fixtures_match_for_dedupe,
    normalize_team_for_dedupe,
    teams_match_for_dedupe,
)


KO = datetime(2026, 12, 29, 19, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "league,home_a,away_a,home_b,away_b,delta_min",
    [
        ("E0", "Tottenham Hotspur", "Brighton & Hove Albion", "Tottenham Hotspur", "Brighton and Hove Albion", 0),
        ("E1", "Burnley", "Lincoln City", "Burnley FC", "Lincoln City", 0),
        ("I2", "Südtirol", "Carrarese", "FC Sudtirol Bolzano", "Carrarese Calcio", 0),
        ("I2", "Modena FC", "Palermo FC", "Modena", "Palermo", 0),
        ("E2", "Wigan Athletic", "Notts County", "Wigan Athletic FC", "Notts County FC", 15),
        ("T1", "Erzurum BB", "Kocaelispor", "Erzurumspor FK", "Kocaelispor", 0),
    ],
)
def test_positive_cross_provider_duplicates_detected(league, home_a, away_a, home_b, away_b, delta_min):
    assert fixtures_match_for_dedupe(
        league, KO, home_a, away_a,
        league, KO + timedelta(minutes=delta_min), home_b, away_b,
    ) is True


@pytest.mark.parametrize(
    "league,home_a,away_a,home_b,away_b,delta_hours",
    [
        ("E0", "Manchester United", "Arsenal", "Manchester City", "Arsenal", 0),
        ("E1", "Sheffield United", "Leeds United", "Sheffield Wednesday", "Leeds United", 0),
        ("E1", "Bristol City", "Stoke City", "Bristol Rovers", "Stoke City", 0),
        ("SC0", "Dundee FC", "Celtic", "Dundee United", "Celtic", 0),
        ("I1", "AC Milan", "AS Roma", "Inter Milan", "AS Roma", 0),
        ("E2", "Notts County", "Wigan Athletic", "Nottingham Forest", "Wigan Athletic", 0),
        ("E0", "Tottenham Hotspur", "Brighton & Hove Albion", "Tottenham Hotspur", "Brighton and Hove Albion", 49),
    ],
)
def test_negative_citymates_and_rematches_not_falsely_blocked(league, home_a, away_a, home_b, away_b, delta_hours):
    assert fixtures_match_for_dedupe(
        league, KO, home_a, away_a,
        league, KO + timedelta(hours=delta_hours), home_b, away_b,
    ) is False


def test_connector_diacritics_and_abbreviations_normalized():
    assert normalize_team_for_dedupe("Brighton & Hove Albion") == "brighton and hove albion"
    assert normalize_team_for_dedupe("Brighton and Hove Albion") == "brighton and hove albion"
    assert normalize_team_for_dedupe("Brighton + Hove Albion") == "brighton and hove albion"
    assert normalize_team_for_dedupe("Südtirol") == "sudtirol"
    assert normalize_team_for_dedupe("Carrarese Calcio") == "carrarese"
    assert normalize_team_for_dedupe("Barrow AFC") == "barrow"
    assert teams_match_for_dedupe("Sheffield Utd", "Sheffield United") is True
    assert teams_match_for_dedupe("St Mirren", "Saint Mirren") is True
    assert teams_match_for_dedupe("Real Madrid", "Atletico Madrid") is False
    assert teams_match_for_dedupe("FC Barcelona", "FC Barcelona B") is False


def test_evaluate_blocks_brighton_duplicate_and_preserves_shadow_btts_vs_active_ml(monkeypatch):
    monkeypatch.setattr(scanner, "request", lambda *a, **kw: pytest.fail("no external calls"))
    monkeypatch.setattr(scanner, "archive_anchor", lambda *args: (None, "MID_SEASON"))
    monkeypatch.setattr(scanner, "fit_live_league_params", lambda *args: (-0.05, 0.0))

    now = datetime.now(timezone.utc)
    ko = now + timedelta(hours=12)
    ts = (now - timedelta(minutes=2)).isoformat()

    def board(*prices):
        return {
            "bookmakerIsActive": True,
            "suspended": False,
            "markets": {
                "101": {
                    "marketActive": True,
                    "outcomes": {
                        str(101 + i): {"players": {"0": {"active": True, "price": p, "bookmakerChangedAt": ts}}}
                        for i, p in enumerate(prices)
                    },
                }
            },
        }

    saved = []
    monkeypatch.setattr(scanner, "insert_pick", lambda conn, row: saved.append(row))

    class DbWithCrossMl:
        def execute(self, sql, params=None):
            if "fixture_key LIKE" in sql:
                return [("E0", ko, "Tottenham Hotspur", "Brighton & Hove Albion", "ML", "DRAW")]
            return []

    fix = dict(
        fixtureId="toa-123",
        tournamentId=scanner.LEAGUES["E0"].tournament,
        participant1Name="Tottenham Hotspur",
        participant2Name="Brighton and Hove Albion",
        sportId=10,
        statusId=0,
        startTime=ko.isoformat(),
        bookmakerOdds={
            "pinnacle": board(2.05, 3.50, 3.80),
            "unibet_nl": board(2.00, 3.85, 3.50),
        },
    )

    # Case 0: empty DB confirms the fixture genuinely produces 1 ACTIVE ML DRAW pick.
    class DbEmpty:
        def execute(self, sql, params=None):
            return []

    scanner.evaluate(DbEmpty(), [[fix]], ["E0"], now, ko + timedelta(hours=1), publish=True, data_provider="the_odds_api")
    assert len(saved) == 1 and saved[0]["market"] == "ML" and saved[0]["published"] is True
    saved.clear()

    # Case 1: existing oddspapi ML DRAW on Brighton & Hove Albion MUST block the_odds_api Brighton and Hove Albion.
    scanner.evaluate(DbWithCrossMl(), [[fix]], ["E0"], now, ko + timedelta(hours=1), publish=True, data_provider="the_odds_api")
    assert saved == []

    # Case 2: existing SHADOW BTTS on same fixture MUST NOT block ACTIVE ML DRAW.
    saved.clear()

    class DbWithShadowBtts:
        def execute(self, sql, params=None):
            if "fixture_key LIKE" in sql:
                return [("E0", ko, "Tottenham Hotspur", "Brighton & Hove Albion", "BTTS", "YES")]
            return []

    scanner.evaluate(DbWithShadowBtts(), [[fix]], ["E0"], now, ko + timedelta(hours=1), publish=True, data_provider="the_odds_api")
    assert len(saved) == 1
    assert saved[0]["market"] == "ML"
    assert saved[0]["published"] is True
