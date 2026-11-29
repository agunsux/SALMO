"""
Test Suite: Net-CLV Engine Remediation (DEF-04 & DEF-05)
Verifies:
1. Closing probability distribution normalization and validation.
2. Full discrete settlement expectation across D in [-6..+6].
3. Single deduction of transaction fees (c_trans) and execution slippage (c_slip).
4. Side-by-side Diagnostic Probability Ratio (DPR) calculation.
5. Strict rejection of handicap lines exceeding |line| <= 3.00 (neutralizing Dixon-Coles tail bias).
"""

import pytest
import numpy as np

from scripts.research.epic74b.net_clv_engine import (
    validate_closing_distribution,
    compute_expected_return_at_close,
    compute_net_clv_single,
    compute_net_clv_batch
)


def test_01_closing_distribution_validation():
    """Verify validation enforces 13 bins and sum to 1.0 within tolerance."""
    # Invalid length (10 bins instead of 13)
    with pytest.raises(ValueError, match="must have 13 elements"):
        validate_closing_distribution(np.ones(10) / 10.0)
        
    # Invalid sum (sums to 0.8)
    with pytest.raises(ValueError, match="does not sum to 1.0"):
        validate_closing_distribution(np.ones(13) * 0.8 / 13.0)
        
    # Valid distribution normalizes cleanly
    p_raw = np.array([0.01, 0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.10, 0.05, 0.03, 0.02, 0.01, 0.01])
    p_norm = validate_closing_distribution(p_raw)
    assert pytest.approx(float(np.sum(p_norm)), abs=1e-12) == 1.0


def test_02_discrete_settlement_expectation_accuracy():
    """Verify discrete expectation matches exact hand calculation for discrete outcomes."""
    # Discrete distribution with known probabilities:
    # Let D = 0 have 40% prob, D = +1 have 30% prob, D = -1 have 30% prob, all other bins 0.
    p = np.zeros(13)
    p[5] = 0.30   # D = -1
    p[6] = 0.40   # D = 0
    p[7] = 0.30   # D = +1
    
    odds = 2.0
    
    # Case A: Home line 0.0 (D=0 pushes, D=+1 wins, D=-1 loses)
    # Expected return = 0.30*(2-1) + 0.40*(0) + 0.30*(-1) = +0.30 - 0.30 = 0.0
    ev_a = compute_expected_return_at_close(p, line_taken=0.0, side=+1, odds_taken=odds)
    assert pytest.approx(ev_a, abs=1e-9) == 0.0
    
    # Case B: Away line +0.5 (D=0 wins, D=+1 loses, D=-1 wins)
    # Expected return = 0.30*(+1) [D=-1] + 0.40*(+1) [D=0] + 0.30*(-1) [D=+1] = 0.70 - 0.30 = +0.40
    ev_b = compute_expected_return_at_close(p, line_taken=+0.5, side=-1, odds_taken=odds)
    assert pytest.approx(ev_b, abs=1e-9) == 0.40


def test_03_cost_deduction_and_net_clv():
    """Verify transaction costs and slippage are deducted exactly once."""
    p = np.zeros(13)
    p[6] = 1.0  # Match guaranteed to end in 0-0 draw (D=0)
    
    # Bet Away +0.5 at odds 2.0 -> wins +1.0 gross profit
    c_trans = 0.02  # 2.0% transaction fee
    c_slip = 0.01   # 1.0% execution slippage
    
    res = compute_net_clv_single(
        p_close=p,
        line_taken=+0.5,
        side=-1,
        odds_taken=2.0,
        c_trans=c_trans,
        c_slip=c_slip
    )
    
    assert res["expected_return_close"] == pytest.approx(1.0, abs=1e-7)
    assert res["c_trans"] == pytest.approx(0.02, abs=1e-7)
    assert res["c_slip"] == pytest.approx(0.01, abs=1e-7)
    # Net CLV = 1.0 - 0.02 - 0.01 = 0.97
    assert res["net_clv"] == pytest.approx(0.97, abs=1e-7)
    assert "dpr" in res
    assert res["p_cover_close"] == pytest.approx(1.0, abs=1e-7)


def test_04_universe_boundary_rejection_def05():
    """DEF-05: Verify lines beyond 3.00 are rejected to protect against Dixon-Coles tail bias."""
    p = np.zeros(13)
    p[6] = 1.0
    
    with pytest.raises(ValueError, match="exceeds pre-registered bounds"):
        compute_net_clv_single(p_close=p, line_taken=+3.25, side=+1, odds_taken=1.95)
        
    with pytest.raises(ValueError, match="exceeds pre-registered bounds"):
        compute_net_clv_single(p_close=p, line_taken=-5.50, side=+1, odds_taken=1.95)


def test_05_batch_processing():
    """Verify batch calculation produces consistent output records."""
    p = np.ones(13) / 13.0
    records = [
        {"p_close": p, "line_taken": -0.5, "side": +1, "odds_taken": 1.95},
        {"p_close": p, "line_taken": +0.5, "side": -1, "odds_taken": 1.95}
    ]
    batch_res = compute_net_clv_batch(records, c_trans=0.01, c_slip=0.005)
    assert len(batch_res) == 2
    for r in batch_res:
        assert "net_clv" in r
        assert "dpr" in r
        assert r["c_trans"] == 0.01
        assert r["c_slip"] == 0.005
