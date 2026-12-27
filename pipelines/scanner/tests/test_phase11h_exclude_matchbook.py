from datetime import datetime, timedelta, timezone

import pytest

from pipelines.scanner import backfill_clv_evidence_bfe as bfe
from pipelines.scanner import fair_price_telemetry as telemetry
from pipelines.scanner import run_7day_scan as scanner
from pipelines.scanner.bookmaker_offers import EXCHANGES, is_exchange, rank_offers


NOW = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)


def test_exchange_fallback_to_non_exchange_soft_book():
    books = {
        "pinnacle": [2.00],
        "matchbook": [2.20],
        "betfair_ex_eu": [2.25],
        "unibet_nl": [2.10],
        "betano": [2.06],
    }
    best, summary = rank_offers(books, 0, 0.5, 2.0, lambda _: NOW.isoformat())
    assert best is not None
    assert best["bookmaker_key"] == "unibet_nl"
    assert best["bookmaker_role"] == "SOFT_RETAIL"
    assert summary["playable_books_count"] == 2
    by_key = {o["bookmaker_key"]: o for o in summary["offers"]}
    for ex_key in ("matchbook", "betfair_ex_eu"):
        assert by_key[ex_key]["bookmaker_role"] == "EXCHANGE"
        assert by_key[ex_key]["execution_band"] == "SKIP"
        assert by_key[ex_key]["is_best_price"] is False
    # Retail sportsbooks (incl. betfair_sb_uk & onexbet) MUST NOT be classified as exchanges.
    assert is_exchange("betfair_sb_uk") is False
    assert is_exchange("onexbet") is False


def test_skip_entirely_when_only_exchanges_clear_ev_threshold(monkeypatch):
    def unexpected_call(*args, **kwargs):
        pytest.fail("No external API calls allowed")

    monkeypatch.setattr(scanner, "request", unexpected_call)
    monkeypatch.setattr(scanner, "archive_anchor", lambda *args: (None, "MID_SEASON"))
    monkeypatch.setattr(scanner, "fit_live_league_params", lambda *args: (-0.05, 0.0))
    saved = []
    monkeypatch.setattr(scanner, "insert_pick", lambda conn, row: saved.append(row))

    class EmptyDb:
        def execute(self, *args):
            return []

    kickoff = NOW + timedelta(hours=3)
    ts = (NOW - timedelta(minutes=2)).isoformat()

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

    fixture = dict(
        fixtureId=99,
        tournamentId=scanner.LEAGUES["E0"].tournament,
        participant1Name="Home FC",
        participant2Name="Away FC",
        sportId=10,
        statusId=0,
        startTime=kickoff.isoformat(),
    )
    quotes = {
        "pinnacle": board(2.05, 3.50, 4.00),
        "matchbook": board(2.25, 3.30, 3.80),
        "betfair_ex_eu": board(2.28, 3.20, 3.70),
        "smarkets": board(2.22, 3.20, 3.70),
        "unibet_nl": board(2.02, 3.30, 3.75),  # Below +2% EV
    }
    scanner.evaluate(EmptyDb(), [[dict(fixture, bookmakerOdds=quotes)]], ["E0"], NOW, kickoff + timedelta(hours=1), publish=True)
    assert saved == []


def test_case_insensitive_consistency_with_fair_price_telemetry():
    assert is_exchange("Matchbook") is True
    assert is_exchange("MATCHBOOK") is True
    assert is_exchange("betfair_ex_uk") is True
    assert is_exchange("betfair_ex_au") is True
    assert is_exchange("betdaq") is True
    assert is_exchange("smarkets") is True
    assert telemetry.EXCHANGES is EXCHANGES

    best, summary = rank_offers(
        {"Matchbook": [2.25], "Betfair_Ex_EU": [2.22], "bet365": [2.10], "unibet_nl": [2.08], "leovegas_se": [2.06]},
        0,
        0.5,
        2.0,
        lambda _: NOW.isoformat(),
    )
    assert best["bookmaker_key"] == "bet365"
    assert summary["playable_books_count"] == 3

    obs, _ = telemetry.build_observations(
        {("ML", None): {"pinnacle": [2.0, 3.4, 4.0], "Matchbook": [99.0, 99.0, 99.0], "bet365": [2.1, 3.2, 4.0]}},
        None,
        {},
        fixture_key="oddspapi:p11h",
        code="E0",
        home="Home FC",
        away="Away FC",
        kickoff=NOW + timedelta(hours=24),
        observed_at=NOW,
        provider="oddspapi",
    )
    assert obs[0]["best_bookmaker"] == "bet365"
    assert obs[0]["best_soft_odds"] == 2.1
    assert obs[0]["soft_book_count"] == 1


def test_sharp_pinnacle_and_bfe_closing_clv_remain_untouched():
    for sharp_key in ("pinnacle", "pinnacle+30"):
        obs, _ = telemetry.build_observations(
            {("ML", None): {sharp_key: [2.0, 3.4, 4.0], "betano": [2.1, 3.3, 4.0]}},
            None,
            {},
            fixture_key=f"oddspapi:{sharp_key}",
            code="E0",
            home="Home FC",
            away="Away FC",
            kickoff=NOW + timedelta(hours=24),
            observed_at=NOW,
            provider="oddspapi",
        )
        assert obs and obs[0]["sharp_source"] == sharp_key
    assert bfe.SOURCE == "betfair_exchange_close"
