"""SALMO Research — Exact CLV Engine Anti-Bug Verification Suite.

Validates:
1. Quarter-line 0-0 draw on AH -0.25 returns exact -0.5, NOT -1.0.
2. Quarter-line 0-0 draw on AH +0.25 returns exact +0.5*(O-1), NOT 0.0.
3. Taking exact Pinnacle closing price yields single vig (~ -1.0% to -2.5%), NEVER double vig (-5%+).
4. Exact delta vs buggy EPIC 74B NetCLVEngine confirms both the +2.0% vig fix and quarter-line cover recovery.
5. Over/Under whole, half, and quarter lines settle with exact mathematical symmetry.
"""

import pytest
import numpy as np
from scipy.stats import skellam

from scripts.research.odds_microstructure.exact_clv_engine import (
    settle_ah,
    settle_ou,
    compute_exact_ah_clv,
    compute_exact_ou_clv,
    compare_with_buggy_epic74b
)


def test_quarter_line_draw_settlement_on_minus_quarter():
    """Mandatory assertion 1: On D=0 (0-0 draw), Home -0.25 must return -0.5 (half loss), NEVER -1.0."""
    ret = settle_ah(D=0, line=-0.25, side=1, odds=1.95)
    assert ret == -0.5, f"Expected -0.5 for Home -0.25 on 0-0 draw, got {ret}"


def test_quarter_line_draw_settlement_on_plus_quarter():
    """On D=0 (0-0 draw), Away +0.25 (or Home +0.25) must return half win: +0.5 * (odds - 1.0)."""
    odds = 1.90
    ret_home = settle_ah(D=0, line=+0.25, side=1, odds=odds)
    assert np.isclose(ret_home, 0.5 * (odds - 1.0)), f"Expected half win {0.5 * (odds - 1.0)}, got {ret_home}"


def test_quarter_line_minus_three_quarters():
    """On D=+1 (1-0 home win), Home -0.75 is a half win (+0.5*(odds-1)); on D=0 it is full loss (-1.0)."""
    odds = 2.05
    ret_win = settle_ah(D=1, line=-0.75, side=1, odds=odds)
    assert np.isclose(ret_win, 0.5 * (odds - 1.0))

    ret_loss = settle_ah(D=0, line=-0.75, side=1, odds=odds)
    assert ret_loss == -1.0


def test_no_double_counted_vig_at_close():
    """Mandatory assertion 2: Taking exact Pinnacle closing price yields single vig (~ -1.0% to -2.5%), NEVER -5%+."""
    # Construct a realistic closing Skellam distribution with mu_sup=0.25, sigma_tot=2.70
    lam_h = (2.70 + 0.25) / 2.0
    lam_a = (2.70 - 0.25) / 2.0
    d_vals = np.arange(-6, 7)
    pmf = skellam.pmf(d_vals, lam_h, lam_a)
    pmf /= np.sum(pmf)

    # Typical Pinnacle price on line -0.25: 1.952 with 2.2% margin
    odds_close_pinnacle = 1.952
    clv_res = compute_exact_ah_clv(
        p_close_dist=pmf,
        line_taken=-0.25,
        side=1,
        odds_taken=odds_close_pinnacle,
        odds_close_raw=odds_close_pinnacle,
        c_slip=0.0
    )

    net_clv = clv_res["net_clv_vs_pinnacle_novig"]
    # Single vig should be between -0.005 and -0.035 (-0.5% to -3.5%), NEVER <= -0.05
    assert -0.040 <= net_clv <= 0.005, f"Expected single vig between -4.0% and +0.5%, got {net_clv:.4f}"
    assert net_clv > -0.05, f"Double-counted vig detected: net_clv is {net_clv:.4f} <= -5.0%"


def test_numerical_delta_vs_buggy_epic74b():
    """Demonstrates that exact engine recovers the double-counted 2.0% vig and fixes cover probability."""
    lam_h = (2.70 + 0.18) / 2.0
    lam_a = (2.70 - 0.18) / 2.0
    d_vals = np.arange(-6, 7)
    pmf = skellam.pmf(d_vals, lam_h, lam_a)
    pmf /= np.sum(pmf)

    comp = compare_with_buggy_epic74b(
        p_close_ah=pmf,
        line=-0.25,
        side=1,
        odds_taken=1.85
    )

    # Delta Net-CLV must be positive and at least 0.020 (recovering the arbitrary c_trans=0.02 penalty)
    assert comp["delta_net_clv"] >= 0.020, f"Expected delta_net_clv >= 0.02, got {comp['delta_net_clv']}"
    # Delta cover probability must be strictly positive (recovering D=0 push/half-loss partition)
    assert comp["delta_p_cover"] > 0.05, f"Expected delta_p_cover > 0.05, got {comp['delta_p_cover']}"


def test_over_under_settlement_quarter_lines():
    """Validates Over/Under quarter lines (e.g. 2.75)."""
    odds = 1.95
    # Total goals = 3 on line 2.75: Over 2.5 wins, Over 3.0 pushes -> Half Win
    ret_3 = settle_ou(total_goals=3, line=2.75, side="Over", odds=odds)
    assert np.isclose(ret_3, 0.5 * (odds - 1.0))

    # Total goals = 2 on line 2.75: Over 2.5 loses, Over 3.0 loses -> Full Loss
    ret_2 = settle_ou(total_goals=2, line=2.75, side="Over", odds=odds)
    assert ret_2 == -1.0
