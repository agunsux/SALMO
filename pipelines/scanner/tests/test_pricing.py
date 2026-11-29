from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from pipelines.quant.score_matrix import dixon_coles_matrix
from pipelines.scanner.pricing import (
    anchor,
    devig_market,
    distribution,
    exact_ev,
    power,
    score_matrix_from_sharp_odds,
    settle_asian_handicap,
    settle_asian_total,
    shin_devig_3way,
)
from pipelines.scanner.probe_oddspapi import resolve_bookmaker_roster
from pipelines.scanner.run_7day_scan import MARKETS, parse_boards, prices_for_fixture, read_policy
from pipelines.scanner.seal import digest
from pipelines.scanner.settle_picks import extract_closing_sharp_prob


@pytest.mark.parametrize(
    "line,goals,over,under",
    [
        (0.75, 0, "LOSS", "WIN"),
        (0.75, 1, "HALF_WIN", "HALF_LOSS"),
        (1.0, 1, "PUSH", "PUSH"),
        (1.25, 1, "HALF_LOSS", "HALF_WIN"),
        (1.5, 2, "WIN", "LOSS"),
        (1.75, 2, "HALF_WIN", "HALF_LOSS"),
        (2.0, 2, "PUSH", "PUSH"),
        (2.25, 2, "HALF_LOSS", "HALF_WIN"),
        (2.5, 3, "WIN", "LOSS"),
        (2.75, 3, "HALF_WIN", "HALF_LOSS"),
        (3.0, 3, "PUSH", "PUSH"),
        (3.25, 3, "HALF_LOSS", "HALF_WIN"),
        (3.75, 4, "HALF_WIN", "HALF_LOSS"),
        (4.0, 4, "PUSH", "PUSH"),
        (4.25, 4, "HALF_LOSS", "HALF_WIN"),
        (4.5, 5, "WIN", "LOSS"),
    ],
)
def test_asian_totals_all_quarter_and_integer_lines(line, goals, over, under):
    s_over, p_over = settle_asian_total(goals, 0, line, "OVER", 2.0)
    s_under, p_under = settle_asian_total(0, goals, line, "UNDER", 2.0)
    assert s_over == over
    assert s_under == under
    if over == "HALF_WIN":
        assert p_over == Decimal("0.5")
    elif over == "PUSH":
        assert p_over == Decimal("0")
    elif over == "HALF_LOSS":
        assert p_over == Decimal("-0.5")


def test_handicap_and_canonical_hash():
    assert settle_asian_handicap(1, 0, -0.75, "HOME", "1.88") == ("HALF_WIN", Decimal("0.44"))
    assert settle_asian_handicap(1, 0, 0.75, "AWAY", "1.88") == ("HALF_LOSS", Decimal("-0.5"))
    assert settle_asian_handicap(1, 1, 0.0, "HOME", "1.95") == ("PUSH", Decimal("0"))
    assert digest("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.mark.parametrize("line", [0.75, 1.0, 1.75, 2.0, 2.25, 2.75, 3.0, 3.25, 4.0])
def test_split_ev_and_zero_ev_fair_anchor(line):
    dist = distribution(dixon_coles_matrix(1.35, 1.15), "OU", line, "OVER")
    assert sum(dist.values()) == pytest.approx(1.0)
    fair, _ = power([1.94, 1.95])
    settled = anchor(dist, fair)
    assert sum(settled.values()) == pytest.approx(1.0)
    assert exact_ev(settled, 1.0 / fair) == pytest.approx(0.0, abs=1e-9)
    expected = (fair * 2.2 - 1.0) * (1.0 - dist["PUSH"] - 0.5 * (dist["HALF_LOSS"] + dist["HALF_WIN"]))
    assert exact_ev(settled, 2.2) == pytest.approx(expected, abs=1e-9)


def test_shin_devig_and_sharp_matrix_fallback():
    probs = shin_devig_3way([1.85, 3.60, 4.40])
    assert sum(probs) == pytest.approx(1.0)
    assert probs[0] > probs[1] > probs[2]
    mat = score_matrix_from_sharp_odds(probs, 0.52)
    assert mat is not None and mat.shape == (11, 11) and float(mat.sum()) == pytest.approx(1.0)


def test_roster_resolution_pinnacle_and_5_non_clone_soft_books():
    entitled = {"pinnacle", "22bet", "unibet", "bet365", "betano", "betway", "betsson", "singbet"}
    sharp, soft = resolve_bookmaker_roster(entitled)
    assert sharp == "pinnacle"
    assert soft == ["22bet", "unibet", "bet365", "betano", "betway"]

    # Delayed pinnacle+30 fallback + betsson fallback when betway absent
    sharp2, soft2 = resolve_bookmaker_roster({"pinnacle+30", "22bet", "unibet", "bet365", "betano", "betsson"})
    assert sharp2 == "pinnacle+30"
    assert soft2 == ["22bet", "unibet", "bet365", "betano", "betsson"]


def test_dynamic_line_selection_tiers_outlier_guard_and_stale_filter():
    pockets, weights = read_policy()
    grid = dixon_coles_matrix(1.4, 1.1)
    metrics = Counter()
    # Two Asian Total lines: OU 2.25 (+5.1% EV) vs OU 2.5 (+3.2% EV, below 4.0% OU 2.5 floor!),
    # plus ML outlier >15% EV (must be rejected by FeedOutlierGuard), plus BTTS (must stay SHADOW).
    boards = {
        ("OU", 2.25): {"pinnacle": [1.95, 1.95], "22bet": [2.12, 1.75]},
        ("OU", 2.5): {"pinnacle": [1.95, 1.95], "22bet": [2.03, 1.80]},
        ("ML", None): {"pinnacle": [2.00, 3.40, 3.80], "22bet": [2.60, 3.10, 3.20]},  # >15% EV outlier on Home
        ("BTTS", None): {"pinnacle": [1.85, 2.02], "22bet": [2.05, 1.75]},
    }
    picks = {r["market"]: r for r in prices_for_fixture(boards, grid, "I1", "MID_SEASON", pockets, weights, metrics)}
    assert "OU" in picks
    assert picks["OU"]["line"] == 2.25
    assert picks["OU"]["tier"] == "HIGH_CONFIDENCE"
    assert picks["OU"]["published"] is True
    assert "ML" not in picks  # FeedOutlierGuard rejected >15% EV
    assert metrics["outlier_rejections"] >= 1
    assert picks["BTTS"]["tier"] == "SHADOW" and picks["BTTS"]["published"] is False

    # Stale-odds filter check: suspended=True or active=False MUST be ignored
    now = datetime.now(timezone.utc)
    ko = now + timedelta(hours=6)
    ts = (now - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    item = {
        "bookmakerOdds": {
            "pinnacle": {
                "bookmakerIsActive": True,
                "suspended": True,  # MUST be ignored
                "markets": {"101": {"marketActive": True, "outcomes": {"101": {"players": {"0": {"active": True, "price": 2.0, "changedAt": ts}}}, "102": {"players": {"0": {"active": True, "price": 3.2, "changedAt": ts}}}, "103": {"players": {"0": {"active": True, "price": 3.8, "changedAt": ts}}}}}},
            }
        }
    }
    assert list(parse_boards(item, now, ko)) == []


def test_zero_quota_historical_clv_extraction():
    ko = datetime(2026, 12, 1, 19, 0, tzinfo=timezone.utc)
    payload = {
        "fixtureId": "id123",
        "bookmakers": {
            "pinnacle": {
                "markets": {
                    "10170": {  # OU 2.25
                        "outcomes": {
                            "10170": {"players": {"0": [
                                {"createdAt": "2026-12-01T18:55:00Z", "price": 1.90, "active": True},
                                {"createdAt": "2026-12-01T19:01:00Z", "price": 1.40, "active": True},  # post-kickoff ignored
                            ]}},
                            "10171": {"players": {"0": [
                                {"createdAt": "2026-12-01T18:55:00Z", "price": 2.02, "active": True},
                                {"createdAt": "2026-12-01T18:59:00Z", "price": 2.50, "active": False},  # inactive ignored
                            ]}},
                        }
                    }
                }
            }
        },
    }
    p_close = extract_closing_sharp_prob(payload, ko, "OU", 2.25, "OVER")
    assert p_close is not None
    assert p_close == pytest.approx(devig_market("OU", [1.90, 2.02])[0], abs=1e-9)
    assert len(MARKETS) == 68 and MARKETS[10182] == ("OU", 4.25) and MARKETS[1066] == ("AH", -0.75)
