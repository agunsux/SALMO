from collections import Counter
from datetime import datetime, timedelta, timezone

import pytest

from pipelines.scanner import run_7day_scan as scanner
from pipelines.scanner.bookmaker_offers import rank_offers


def test_offer_bands_commission_and_exact_floor():
    best, summary = rank_offers({"betfair": [2.10], "other": [2.07], "outlier": [2.31],
                                 "marginal": [2.01], "skip": [1.90], "boundary": [2.30]},
                                0, 0.5, 2.5, lambda _: "2026-11-30T12:15:00Z")
    offers = {o["bookmaker_key"]: o for o in summary["offers"]}
    assert offers["betfair"]["net_odds"] == pytest.approx(1 + (2.10 - 1) * .98)
    assert offers["betfair"]["bookmaker_role"] == "EXCHANGE"
    assert offers["betfair"]["execution_band"] == "SKIP"
    assert offers["betfair"]["is_best_price"] is False
    assert offers["outlier"]["execution_band"] == "OUTLIER_REJECTED"
    assert best is offers["boundary"] and best["ev_pct"] == 15
    assert offers["marginal"]["execution_band"] == "MARGINAL"
    assert offers["skip"]["execution_band"] == "SKIP"
    assert summary["min_playable_odds"] == pytest.approx((1 + .025) / .5)
    assert summary["fair_odds"] == 2
    assert summary["playable_books_count"] == 2


def test_existing_payload_supplies_off_roster_exchange_and_partial_quotes_without_api_calls(monkeypatch):
    def unexpected_call(*args, **kwargs):
        pytest.fail("Offer extraction issued an extra OddsPapi request")

    monkeypatch.setattr(scanner, "request", unexpected_call)
    monkeypatch.setattr(scanner, "archive_anchor", lambda *args: (None, "MID_SEASON"))
    monkeypatch.setattr(scanner, "fit_live_league_params", lambda *args: (-.05, 0.0))
    saved = []
    monkeypatch.setattr(scanner, "insert_pick", lambda conn, row: saved.append(row))

    class EmptyDb:
        def execute(self, *args):
            return []

    now = datetime.now(timezone.utc)
    kickoff = now + timedelta(hours=3)
    quote_time = (now - timedelta(minutes=3)).isoformat()

    def board(*prices, ts=quote_time):
        return {"bookmakerIsActive": True, "suspended": False, "markets": {"101": {
            "marketActive": True, "outcomes": {str(101+i): {"players": {"0": {
                "active": True, "price": price, "bookmakerChangedAt": ts}}} for i, price in enumerate(prices)}}}}

    fixture = dict(fixtureId=1, tournamentId=scanner.LEAGUES["SC0"].tournament, participant1Name="Home",
                   participant2Name="Away", sportId=10, statusId=0, startTime=kickoff.isoformat())
    quotes = {"pinnacle": board(2.05, 3.50, 4.00), "22bet": board(2.20, 3.15, 3.60),
              "betfair-ex": board(2.31), "off-roster": board(2.60)}
    older = {"betfair-ex": board(2.00, ts=(now - timedelta(minutes=5)).isoformat())}
    scanner.evaluate(EmptyDb(), [[dict(fixture, bookmakerOdds=quotes)], [dict(fixture, bookmakerOdds=older)]],
                     ["SC0"], now, kickoff + timedelta(hours=1), publish=True)
    assert len(saved) == 1
    pick = saved[0]
    assert pick["status"] == "SHADOW"
    assert pick["book"] == "22bet"
    assert pick["odds"] == pytest.approx(2.20)
    assert pick["total_books_quoted"] == 4
    assert pick["playable_books_count"] == 1
    assert pick["offers"][0]["bookmaker_key"] == "off-roster"
    assert pick["offers"][0]["execution_band"] == "OUTLIER_REJECTED"
    bf_offer = next(o for o in pick["offers"] if o["bookmaker_key"] == "betfair-ex")
    assert bf_offer["bookmaker_role"] == "EXCHANGE" and bf_offer["execution_band"] == "SKIP"
    assert next(o for o in pick["offers"] if o["is_best_price"])["quoted_at"] == quote_time