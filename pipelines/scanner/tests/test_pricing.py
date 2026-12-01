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
    settle_btts,
    settle_moneyline,
    shin_devig_3way,
)
from pipelines.scanner.probe_oddspapi import resolve_bookmaker_roster
from pipelines.scanner.run_7day_scan import (
    MARKETS,
    correlated_side_group,
    evaluate,
    parse_boards,
    prices_for_fixture,
    read_policy,
)
from pipelines.scanner.seal import digest
from pipelines.scanner.settle_picks import extract_closing_sharp_prob


@pytest.mark.parametrize(
    "line,goals,over,under",
    [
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
        (3.5, 3, "LOSS", "WIN"),
        (3.75, 4, "HALF_WIN", "HALF_LOSS"),
        (4.0, 4, "PUSH", "PUSH"),
        (4.25, 4, "HALF_LOSS", "HALF_WIN"),
        (4.5, 5, "WIN", "LOSS"),
    ],
)
def test_asian_totals_all_lines_settlement(line, goals, over, under):
    s_o, p_o = settle_asian_total(goals, 0, line, "OVER", "1.96")
    s_u, p_u = settle_asian_total(0, goals, line, "UNDER", "1.96")
    assert s_o == over
    assert s_u == under
    expected_pnl = {
        "WIN": Decimal("0.96"),
        "HALF_WIN": Decimal("0.48"),
        "PUSH": Decimal("0"),
        "HALF_LOSS": Decimal("-0.5"),
        "LOSS": Decimal("-1"),
    }
    assert p_o == expected_pnl[over]
    assert p_u == expected_pnl[under]


def test_handicap_ml_btts_and_canonical_hash():
    assert settle_asian_handicap(1, 0, -0.75, "HOME", "1.88") == ("HALF_WIN", Decimal("0.44"))
    assert settle_asian_handicap(1, 0, 0.75, "AWAY", "1.88") == ("HALF_LOSS", Decimal("-0.5"))
    assert settle_asian_handicap(1, 1, 0.0, "HOME", "1.95") == ("PUSH", Decimal("0"))
    assert settle_moneyline(2, 1, "HOME", "2.10") == ("WIN", Decimal("1.10"))
    assert settle_btts(2, 1, "YES", "1.80") == ("WIN", Decimal("0.80"))
    assert digest("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


@pytest.mark.parametrize("line", [0.75, 1.25, 1.75, 2.0, 2.25, 2.75, 3.0, 3.25, 4.0])
def test_split_line_exact_ev_zero_at_fair_odds(line):
    dist = distribution(dixon_coles_matrix(1.4, 1.15), "OU", line, "OVER")
    assert sum(dist.values()) == pytest.approx(1.0)
    fair, _ = power([1.94, 1.95])
    settled = anchor(dist, fair)
    assert sum(settled.values()) == pytest.approx(1.0)
    assert exact_ev(settled, 1.0 / fair) == pytest.approx(0.0, abs=1e-9)
    risk = 1.0 - dist["PUSH"] - 0.5 * (dist["HALF_LOSS"] + dist["HALF_WIN"])
    assert exact_ev(settled, 2.20) == pytest.approx((fair * 2.20 - 1.0) * risk, abs=1e-9)


def test_shin_3way_and_sharp_matrix_fallback():
    probs = shin_devig_3way([1.85, 3.60, 4.50])
    assert sum(probs) == pytest.approx(1.0)
    assert probs[0] > probs[1] > probs[2] > 0
    assert devig_market("ML", [1.85, 3.60, 4.50]) == pytest.approx(probs)
    grid = score_matrix_from_sharp_odds(ml_probs=probs, ou25_over_prob=0.52)
    assert grid.shape == (11, 11)
    assert float(grid.sum()) == pytest.approx(1.0)


def test_stale_odds_filter_and_dynamic_line_selection():
    now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    ko = now + timedelta(days=2)
    ts_ok = (now - timedelta(hours=2)).isoformat().replace("+00:00", "Z")
    item = {
        "bookmakerOdds": {
            "pinnacle": {
                "bookmakerIsActive": True,
                "suspended": False,
                "markets": {
                    "101": {
                        "marketActive": True,
                        "outcomes": {
                            "101": {"players": {"0": {"price": 2.00, "active": True, "changedAt": ts_ok}}},
                            "102": {"players": {"0": {"price": 3.50, "active": True, "changedAt": ts_ok}}},
                            "103": {"players": {"0": {"price": 3.90, "active": True, "changedAt": ts_ok}}},
                        },
                    }
                },
            },
            "22bet": {
                "bookmakerIsActive": True,
                "suspended": True,  # MUST be ignored!
                "markets": {
                    "101": {
                        "marketActive": True,
                        "outcomes": {
                            "101": {"players": {"0": {"price": 2.30, "active": True, "changedAt": ts_ok}}},
                            "102": {"players": {"0": {"price": 3.50, "active": True, "changedAt": ts_ok}}},
                            "103": {"players": {"0": {"price": 3.90, "active": True, "changedAt": ts_ok}}},
                        },
                    }
                },
            },
        }
    }
    parsed = list(parse_boards(item, now, ko))
    assert len(parsed) == 1
    assert parsed[0][1] == "pinnacle"

    # Dynamic line selection & guards:
    # - OU 2.5 at +3.2% EV rejected (< 4.0% strict floor)
    # - OU 2.25 at +4.5% EV promoted as HIGH_CONFIDENCE
    # - OU 2.75 at +18% EV rejected by FeedOutlierGuard (> 15%)
    # - ML odds < 1.45 rejected
    # - BTTS quarantined as SHADOW
    boards = {
        ("OU", 2.5): {"pinnacle": [1.95, 1.95], "22bet": [2.01, 1.85]},       # ~3.08% EV -> filtered (<4%)
        ("OU", 2.25): {"pinnacle": [1.95, 1.95], "22bet": [2.10, 1.78]},      # ~6.2% split EV -> HIGH_CONFIDENCE
        ("OU", 2.75): {"pinnacle": [1.95, 1.95], "betano": [2.55, 1.55]},     # >15% EV -> FeedOutlierGuard
        ("ML", None): {"pinnacle": [1.30, 5.50, 10.0], "22bet": [1.44, 5.0, 9.0]},  # odds < 1.45 -> rejected
        ("BTTS", None): {"pinnacle": [1.90, 2.00], "betway": [2.05, 1.85]},   # BTTS -> SHADOW
    }
    _, weights = read_policy()
    pockets = {("I1", market): {"status": "GO"} for market in ("ML", "AH", "OU25")}
    pockets[("I1", "BTTS")] = {"status": "SHADOW"}
    metrics = Counter()
    grid = dixon_coles_matrix(1.35, 1.15)
    selected = {r["market"]: r for r in prices_for_fixture(boards, grid, "I1", "MID_SEASON", pockets, weights, metrics)}
    assert "ML" not in selected
    assert selected["OU"]["line"] == 2.25
    assert selected["OU"]["tier"] == "HIGH_CONFIDENCE"
    assert selected["OU"]["published"] is True
    assert selected["BTTS"]["tier"] == "SHADOW"
    assert selected["BTTS"]["published"] is False
    assert metrics["outlier_rejections"] >= 1
    assert metrics["ou25_strict_filtered"] >= 1


def test_roster_resolution_and_zero_quota_clv():
    roster = resolve_bookmaker_roster({"pinnacle+30", "22bet", "unibet", "bet365", "betano", "betsson"})
    assert roster["sharp_slug"] == "pinnacle+30"
    assert roster["soft_slugs"] == ["22bet", "unibet", "bet365", "betano", "betsson"]

    ko = datetime(2026, 12, 1, 19, 45, tzinfo=timezone.utc)
    hist = {
        "bookmakers": {
            "pinnacle": {
                "markets": {
                    "10170": {  # OU 2.25
                        "outcomes": {
                            "10170": {"players": {"0": [
                                {"createdAt": "2026-12-01T19:40:00Z", "price": 1.90, "active": True},
                                {"createdAt": "2026-12-01T19:46:00Z", "price": 2.40, "active": True},  # post-ko ignored!
                            ]}},
                            "10171": {"players": {"0": [
                                {"createdAt": "2026-12-01T19:40:00Z", "price": 2.00, "active": True},
                                {"createdAt": "2026-12-01T19:44:00Z", "price": 1.98, "active": False},  # inactive ignored!
                            ]}},
                        }
                    }
                }
            }
        }
    }
    p_close = extract_closing_sharp_prob(hist, "OU", 2.25, "OVER", ko)
    assert p_close is not None
    expected = power([1.90, 2.00])[0]
    assert p_close == pytest.approx(expected, abs=1e-6)
    assert len(MARKETS) == 68 and MARKETS[10182] == ("OU", 4.25) and MARKETS[1066] == ("AH", -0.75)


def test_correlated_side_bankroll_guardrail(monkeypatch):
    assert correlated_side_group("ML", "HOME") == "SIDE_HOME"
    assert correlated_side_group("AH", "HOME") == "SIDE_HOME"
    assert correlated_side_group("ML", "AWAY") == "SIDE_AWAY"
    assert correlated_side_group("AH", "AWAY") == "SIDE_AWAY"
    assert correlated_side_group("OU", "OVER") == "TOTAL"
    assert correlated_side_group("BTTS", "YES") == "BTTS"

    _, weights = read_policy()
    pockets = {("I1", market): {"status": "GO"} for market in ("ML", "AH", "OU25")}
    pockets[("I1", "BTTS")] = {"status": "SHADOW"}
    monkeypatch.setattr("pipelines.scanner.run_7day_scan.read_policy", lambda source: (pockets, weights))
    grid = dixon_coles_matrix(1.45, 1.10)
    metrics = Counter()

    # Correlated HOME exposure: ML HOME (~7.2% EV) AND AH HOME +0.5 (~4.7% EV) on same match,
    # PLUS orthogonal Asian O/U 2.25 OVER (~6.2% EV) and BTTS YES (SHADOW).
    # Guardrail must keep only single highest-EV pick on SIDE_HOME (ML HOME) while keeping OU and BTTS!
    boards = {
        ("ML", None): {"pinnacle": [2.05, 3.50, 4.00], "22bet": [2.25, 3.20, 3.60]},
        ("AH", 0.5): {"pinnacle": [1.58, 2.50], "22bet": [1.70, 2.20]},
        ("OU", 2.25): {"pinnacle": [1.95, 1.95], "22bet": [2.10, 1.78]},
        ("BTTS", None): {"pinnacle": [1.90, 2.00], "betway": [2.05, 1.85]},
    }
    selected = prices_for_fixture(boards, grid, "I1", "MID_SEASON", pockets, weights, metrics)
    selected_by_mkt = {r["market"]: r for r in selected}

    assert "ML" in selected_by_mkt and selected_by_mkt["ML"]["side"] == "HOME"
    assert "AH" not in selected_by_mkt
    assert "OU" in selected_by_mkt
    assert "BTTS" in selected_by_mkt
    assert metrics["correlated_side_pruned"] >= 1

    # Reverse dominance check: AH AWAY -0.25 (HIGH_CONFIDENCE) beats ML AWAY (STANDARD_VALUE)
    metrics2 = Counter()
    boards_away = {
        ("ML", None): {"pinnacle": [2.05, 3.50, 4.00], "22bet": [1.95, 3.30, 4.25]},
        ("AH", 0.25): {"pinnacle": [1.90, 1.98], "22bet": [1.80, 2.15]},
    }
    selected_away = prices_for_fixture(boards_away, grid, "I1", "MID_SEASON", pockets, weights, metrics2)
    assert len(selected_away) == 1
    assert selected_away[0]["market"] == "AH"
    assert selected_away[0]["side"] == "AWAY"
    assert metrics2["correlated_side_pruned"] == 1

    # Repeat-scan DB cross-check in evaluate(): if ML HOME is already sealed in DB,
    # a subsequent scan proposing AH HOME +0.5 on the same fixture is skipped!
    now = datetime.now(timezone.utc)
    ko_iso = (now + timedelta(hours=12)).isoformat().replace("+00:00", "Z")
    ts_iso = (now - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    page = [
        {
            "fixtureId": "fix-corr-1",
            "tournamentId": 23,
            "sportId": 10,
            "statusId": 0,
            "startTime": ko_iso,
            "participant1Name": "AC Milan",
            "participant2Name": "Juventus",
            "bookmakerOdds": {
                "pinnacle": {
                    "bookmakerIsActive": True,
                    "suspended": False,
                    "markets": {
                        "101": {
                            "marketActive": True,
                            "outcomes": {
                                "101": {"players": {"0": {"price": 2.10, "active": True, "changedAt": ts_iso}}},
                                "102": {"players": {"0": {"price": 3.50, "active": True, "changedAt": ts_iso}}},
                                "103": {"players": {"0": {"price": 3.60, "active": True, "changedAt": ts_iso}}},
                            },
                        },
                        "1010": {  # OU 2.5
                            "marketActive": True,
                            "outcomes": {
                                "1010": {"players": {"0": {"price": 1.95, "active": True, "changedAt": ts_iso}}},
                                "1011": {"players": {"0": {"price": 1.95, "active": True, "changedAt": ts_iso}}},
                            },
                        },
                        "1060": {  # AH -1.5
                            "marketActive": True,
                            "outcomes": {
                                "1060": {"players": {"0": {"price": 1.95, "active": True, "changedAt": ts_iso}}},
                                "1061": {"players": {"0": {"price": 1.95, "active": True, "changedAt": ts_iso}}},
                            },
                        },
                        "10170": {  # OU 2.25
                            "marketActive": True,
                            "outcomes": {
                                "10170": {"players": {"0": {"price": 1.95, "active": True, "changedAt": ts_iso}}},
                                "10171": {"players": {"0": {"price": 1.95, "active": True, "changedAt": ts_iso}}},
                            },
                        },
                    },
                },
                "22bet": {
                    "bookmakerIsActive": True,
                    "suspended": False,
                    "markets": {
                        "1060": {
                            "marketActive": True,
                            "outcomes": {
                                "1060": {"players": {"0": {"price": 2.12, "active": True, "changedAt": ts_iso}}},
                                "1061": {"players": {"0": {"price": 1.78, "active": True, "changedAt": ts_iso}}},
                            },
                        },
                        "10170": {
                            "marketActive": True,
                            "outcomes": {
                                "10170": {"players": {"0": {"price": 2.10, "active": True, "changedAt": ts_iso}}},
                                "10171": {"players": {"0": {"price": 1.78, "active": True, "changedAt": ts_iso}}},
                            },
                        },
                    },
                },
            },
        }
    ]
    assert MARKETS[1060] == ("AH", -1.5)

    class _StubEvalConn:
        def execute(self, sql, params=None):
            if "WHERE fixture_key = ANY" in sql:
                return [("oddspapi:fix-corr-1", "ML", "HOME")]
            return []

    ev_res = evaluate(
        _StubEvalConn(),
        [page],
        ["I1"],
        now,
        now + timedelta(days=7),
        publish=False,
    )
    assert ev_res["counts"].get("correlated_side_db_skipped") == 1
    assert [p["market"] for p in ev_res["preview_high_confidence"]] == ["OU"]
