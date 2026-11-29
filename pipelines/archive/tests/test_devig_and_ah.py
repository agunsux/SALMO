"""Tests for Power 2-way de-vigging, Shin 3-way de-vigging, and AH quarter-line settlement."""

from __future__ import annotations

import math
import pytest

from pipelines.archive.transform.devig import (
    compute_ah_profit,
    devig_power_2way,
    devig_shin_3way,
    settle_asian_handicap,
)


class TestPowerDevig2Way:
    def test_balanced_market_exact_half(self):
        res = devig_power_2way(1.95, 1.95)
        assert res is not None
        assert res.method == "power"
        assert math.isclose(res.prob_1, 0.5, abs_tol=1e-6)
        assert math.isclose(res.prob_2, 0.5, abs_tol=1e-6)
        assert math.isclose(res.prob_1 + res.prob_2, 1.0, abs_tol=1e-6)
        assert math.isclose(res.overround, 2.0 / 1.95, abs_tol=1e-5)
        assert res.exponent_k > 1.0

    def test_asymmetric_market_removes_longshot_bias_vs_multiplicative(self):
        # Heavy favorite vs underdog (e.g. Over/Under or deep AH)
        o1, o2 = 1.25, 4.20
        res = devig_power_2way(o1, o2)
        assert res is not None
        assert math.isclose(res.prob_1 + res.prob_2, 1.0, abs_tol=1e-6)

        # Verify Power equation (1/o1)^k + (1/o2)^k == 1.0
        reconstructed = (1.0 / o1) ** res.exponent_k + (1.0 / o2) ** res.exponent_k
        assert math.isclose(reconstructed, 1.0, abs_tol=1e-5)

        # Power method assigns slightly higher prob to favorite and lower to longshot than naive multiplicative
        mult_p1 = (1.0 / o1) / (1.0 / o1 + 1.0 / o2)
        assert res.prob_1 > mult_p1
        assert res.prob_2 < (1.0 - mult_p1)

    @pytest.mark.parametrize(
        "o1,o2",
        [
            (None, 1.95),
            (1.95, None),
            (1.0, 2.0),
            (0.95, 2.0),
            (-1.5, 2.0),
            (float("nan"), 1.95),
            (float("inf"), 1.95),
        ],
    )
    def test_invalid_odds_return_none(self, o1, o2):
        assert devig_power_2way(o1, o2) is None


class TestShinDevig3Way:
    def test_symmetric_1x2_market(self):
        res = devig_shin_3way(2.80, 3.20, 2.80)
        assert res is not None
        assert res.method == "shin"
        assert math.isclose(res.prob_h + res.prob_d + res.prob_a, 1.0, abs_tol=1e-6)
        assert math.isclose(res.prob_h, res.prob_a, abs_tol=1e-6)
        assert 0.0 < res.shin_z < 0.25

    def test_favorite_longshot_bias_correction(self):
        # Classic heavy favorite 1X2 (e.g., Man City at home)
        oh, od, oa = 1.30, 5.80, 10.50
        res = devig_shin_3way(oh, od, oa)
        assert res is not None
        assert res.method == "shin"
        assert math.isclose(res.prob_h + res.prob_d + res.prob_a, 1.0, abs_tol=1e-6)

        # Shin shrinks longshot away prob compared to naive proportional devig
        q_sum = (1 / oh) + (1 / od) + (1 / oa)
        naive_pa = (1 / oa) / q_sum
        naive_ph = (1 / oh) / q_sum
        assert res.prob_a < naive_pa
        assert res.prob_h > naive_ph

    def test_zero_vig_edge_case(self):
        # Exact zero-vig fair odds (sum of reciprocals == 1.0)
        res = devig_shin_3way(2.0, 4.0, 4.0)
        assert res is not None
        assert math.isclose(res.prob_h, 0.5, abs_tol=1e-6)
        assert math.isclose(res.prob_d, 0.25, abs_tol=1e-6)
        assert math.isclose(res.prob_a, 0.25, abs_tol=1e-6)
        assert math.isclose(res.prob_h + res.prob_d + res.prob_a, 1.0, abs_tol=1e-6)

    @pytest.mark.parametrize(
        "oh,od,oa",
        [
            (None, 3.2, 2.8),
            (1.0, 3.2, 2.8),
            (1.5, float("nan"), 4.0),
            (-2.0, 3.2, 2.8),
        ],
    )
    def test_invalid_3way_odds_return_none(self, oh, od, oa):
        assert devig_shin_3way(oh, od, oa) is None


class TestAsianHandicapSettlement:
    @pytest.mark.parametrize(
        "hg,ag,line,side,expected_outcome,expected_mult",
        [
            # DNB (0.0)
            (2, 1, 0.0, "home", "WIN", 1.0),
            (1, 1, 0.0, "home", "PUSH", 0.0),
            (0, 1, 0.0, "home", "LOSS", -1.0),
            (1, 1, 0.0, "away", "PUSH", 0.0),
            # Quarter line -0.25 (Home) & +0.25 (Away)
            (2, 1, -0.25, "home", "WIN", 1.0),
            (1, 1, -0.25, "home", "HALF_LOSS", -0.5),
            (0, 1, -0.25, "home", "LOSS", -1.0),
            (1, 1, +0.25, "away", "HALF_WIN", 0.5),
            (0, 1, +0.25, "away", "WIN", 1.0),
            (2, 1, +0.25, "away", "LOSS", -1.0),
            # Quarter line -0.75 (Home) & +0.75 (Away)
            (3, 1, -0.75, "home", "WIN", 1.0),
            (2, 1, -0.75, "home", "HALF_WIN", 0.5),
            (1, 1, -0.75, "home", "LOSS", -1.0),
            (2, 1, +0.75, "away", "HALF_LOSS", -0.5),
            (1, 1, +0.75, "away", "WIN", 1.0),
            (3, 1, +0.75, "away", "LOSS", -1.0),
            # Half line -0.5 & Whole line -1.0
            (1, 0, -0.5, "home", "WIN", 1.0),
            (1, 1, -0.5, "home", "LOSS", -1.0),
            (2, 1, -1.0, "home", "PUSH", 0.0),
            (3, 1, -1.0, "home", "WIN", 1.0),
            (1, 1, -1.0, "home", "LOSS", -1.0),
        ],
    )
    def test_settlement_matrix(self, hg, ag, line, side, expected_outcome, expected_mult):
        res = settle_asian_handicap(hg, ag, line, side)
        assert res.outcome == expected_outcome
        assert res.pnl_multiplier == expected_mult

    def test_exact_ah_profit(self):
        assert compute_ah_profit("WIN", 2.00) == 1.0
        assert compute_ah_profit("HALF_WIN", 2.00) == 0.5
        assert compute_ah_profit("PUSH", 2.00) == 0.0
        assert compute_ah_profit("HALF_LOSS", 2.00) == -0.5
        assert compute_ah_profit("LOSS", 2.00) == -1.0
        assert math.isclose(compute_ah_profit("HALF_WIN", 1.96), 0.48, abs_tol=1e-6)

    def test_invalid_line_increment_raises(self):
        with pytest.raises(ValueError):
            settle_asian_handicap(2, 1, -0.33, "home")
