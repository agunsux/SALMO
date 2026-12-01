"""Rank one side of one board, using one common fair probability."""
from decimal import Decimal


SHARP_BOOKS = ("pinnacle", "pinnacle+30", "singbet", "sbobet")
EXCHANGES = {"betfair", "betfair-ex", "betfair_exchange", "matchbook", "betdaq", "smarkets"}
BOOK_LABELS = {"pinnacle+30": "Pinnacle +30", "betfair": "Betfair", "betfair-ex": "Betfair Exchange",
               "betfair_exchange": "Betfair Exchange", "sbobet": "SBOBET", "22bet": "22Bet",
               "bet365": "bet365", "williamhill": "William Hill", "onexbet": "1xBet",
               "unibet_eu": "Unibet EU", "betway": "Betway", "betsson": "Betsson"}


def rank_offers(books, side_index, fair, min_ev_pct, quoted_at, *, min_odds: float = 1.45, max_odds: float = 4.50):
    # The execution strip uses EV per unit at risk. For Asian lines, fair is
    # the effective cover probability; settlement still handles refunds and halves.
    fair_odds = 1 / fair
    min_odds_ev = (1 + min_ev_pct / 100) / fair
    offers = []
    for book, board in books.items():
        raw = board[side_index]
        if raw is None:
            continue
        role = "EXCHANGE" if book in EXCHANGES else "SHARP_ANCHOR" if book in SHARP_BOOKS else "SOFT_RETAIL"
        odds = Decimal(str(raw)).quantize(Decimal("0.00000001"))
        net = odds if book not in {"betfair", "betfair-ex", "betfair_exchange"} else 1 + (odds - 1) * Decimal("0.98")
        net = float(round(net, 8))
        if net <= 1:
            continue
        ev = round(100 * (fair * net - 1), 8)
        band = ("OUTLIER_REJECTED" if ev > 15 else
                "SKIP" if ev <= 0 or not min_odds <= net <= max_odds else
                "MARGINAL" if ev < min_ev_pct else "PLAYABLE")
        label = BOOK_LABELS.get(book, book.replace("-", " ").replace("_", " ").title())
        offers.append(dict(bookmaker_key=book, bookmaker_label=label,
                           bookmaker_role=role, decimal_odds=float(odds), net_odds=net, ev_pct=ev,
                           execution_band=band, is_best_price=False, quoted_at=quoted_at(book)))
    offers.sort(key=lambda o: (-o["net_odds"], o["bookmaker_key"]))
    best = next((o for o in offers if o["execution_band"] == "PLAYABLE"), None)
    if best:
        best["is_best_price"] = True
    return best, dict(fair_odds=round(fair_odds, 3), min_playable_odds=round(min_odds_ev, 3),
                      playable_books_count=sum(o["execution_band"] == "PLAYABLE" for o in offers),
                      total_books_quoted=len(offers), offers=offers)