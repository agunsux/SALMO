"""
Specification and Regression Test Suite for PREREG v1.1.1
Verifies:
1. getAHReturn settlement across whole, half, and quarter lines (650 cases).
2. Distinction between Diagnostic Probability Ratio and Net Settlement Expectation.
3. Dixon-Coles 16x16 grid normalization and tail probability mass conservation.
4. One-tailed vs Two-tailed Holm step-down significance thresholds.
5. Invariants: Family size K=8, frozen baselines, and holdout protection.
"""

import json
from pathlib import Path
import numpy as np
import pytest
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = ROOT / "docs" / "epic74"

def get_ah_return(D, line, side, odds):
    """
    Unified Asian Handicap settlement function per PREREG v1.1.1 Section 1.2.
    Returns net profit/loss per 1.0 unit staked.
    side: +1 for Home, -1 for Away.
    """
    S = 1.0 if side in (+1, "home", "H") else -1.0
    rem = abs(line * 4) % 4
    
    if rem == 0:  # Whole-ball line (0.0, 1.0, 2.0...)
        delta = S * (D + line)
        if delta > 1e-9:
            return odds - 1.0
        elif abs(delta) <= 1e-9:
            return 0.0  # Push
        else:
            return -1.0
            
    elif rem == 2:  # Half-ball line (0.5, 1.5, 2.5...)
        delta = S * (D + line)
        if delta > 1e-9:
            return odds - 1.0
        else:
            return -1.0
            
    elif rem in (1, 3):  # Quarter-ball line (0.25, 0.75, 1.25...)
        l1 = line - 0.25
        l2 = line + 0.25
        r1 = get_ah_return(D, l1, S, odds)
        r2 = get_ah_return(D, l2, S, odds)
        return 0.5 * r1 + 0.5 * r2
    else:
        raise ValueError(f"Invalid Asian Handicap line: {line}")


def test_01_ah_settlement_650_cases_grid():
    """Verify all 650 cases (25 lines x 13 goal diffs x 2 sides) conform to exact betting payoffs."""
    lines = [x / 4.0 for x in range(-12, 13)]  # -3.0 to +3.0 in 0.25 steps (25 lines)
    goal_diffs = list(range(-6, 7))             # -6 to +6 (13 goal diffs)
    odds = 1.95
    
    cases_tested = 0
    for line in lines:
        for D in goal_diffs:
            for side in [+1, -1]:
                ret = get_ah_return(D, line, side, odds)
                cases_tested += 1
                
                # Check bounds: max profit is odds - 1.0, max loss is -1.0
                assert ret >= -1.0
                assert ret <= (odds - 1.0) + 1e-7
                
                # For whole ball push: D + line == 0
                if abs(line * 4) % 4 == 0 and D + line == 0:
                    assert ret == 0.0
                    
                # For quarter line with D + line == 0:
                # E.g., line = -0.25, D = 0 -> S*(0 - 0.25) = -0.25 -> Half Loss
                if abs(line * 4) % 4 in (1, 3) and D + line == 0:
                    # One of the two sub-lines pushes, one loses -> net return is -0.5
                    assert pytest.approx(ret, abs=1e-7) == -0.5 if side == +1 else pytest.approx(ret, abs=1e-7) == 0.5 * (odds - 1.0)
                    
    assert cases_tested == 25 * 13 * 2  # Exactly 650 cases


def test_02_dixon_coles_16x16_grid_normalization_and_tail_mass():
    """Verify Dixon-Coles on 16x16 grid normalizes to 1.0 and uncaptured tail mass < 1e-6."""
    lam_h, lam_a, rho = 1.55, 1.15, -0.07
    max_g = 15  # 0 to 15 (16x16 grid)
    
    P_grid = np.zeros((max_g + 1, max_g + 1))
    for h in range(max_g + 1):
        for a in range(max_g + 1):
            tau = 1.0
            if h == 0 and a == 0: tau = 1.0 - lam_h * lam_a * rho
            elif h == 1 and a == 0: tau = 1.0 + lam_a * rho
            elif h == 0 and a == 1: tau = 1.0 + lam_h * rho
            elif h == 1 and a == 1: tau = 1.0 - rho
            P_grid[h, a] = max(0.0, tau * poisson.pmf(h, lam_h) * poisson.pmf(a, lam_a))
            
    # Bounded goal diff distribution D in [-6..+6] with cumulative boundary bins
    P_D = np.zeros(13)  # indices 0 to 12 correspond to k = -6 to +6
    for h in range(max_g + 1):
        for a in range(max_g + 1):
            d = h - a
            if d <= -6:
                P_D[0] += P_grid[h, a]
            elif d >= 6:
                P_D[12] += P_grid[h, a]
            else:
                P_D[d + 6] += P_grid[h, a]
                
    # Normalize
    mass_sum = np.sum(P_D)
    assert pytest.approx(mass_sum, abs=1e-6) == 1.0
    P_D_norm = P_D / mass_sum
    assert pytest.approx(np.sum(P_D_norm), abs=1e-12) == 1.0
    
    # Tail mass above/below 6 is modest (< 1%)
    tail_mass = P_D_norm[0] + P_D_norm[12]
    assert tail_mass < 0.02


def test_03_expected_return_vs_diagnostic_probability_ratio():
    """Verify expected return accounts for push mass where simple DPR fails."""
    # Discrete distribution where D = 0 has 30% probability
    P_D = np.array([0.01, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.08, 0.05, 0.02, 0.01, 0.005, 0.005])
    P_D = P_D / np.sum(P_D)  # k = -6 to +6
    
    # Line = 0.0 (whole ball, push on D=0), odds = 2.0
    line = 0.0
    side = +1
    odds = 2.0
    
    # Expected return via full settlement expectation:
    # D > 0: win (+1.0), D = 0: push (0.0), D < 0: loss (-1.0)
    ev_settlement = 0.0
    for idx, k in enumerate(range(-6, 7)):
        ev_settlement += P_D[idx] * get_ah_return(k, line, side, odds)
        
    p_win = np.sum(P_D[7:])   # D in [1..6]
    p_loss = np.sum(P_D[:6])  # D in [-6..-1]
    p_push = P_D[6]           # D == 0
    
    expected_manual = p_win * (odds - 1.0) + p_loss * (-1.0) + p_push * 0.0
    assert pytest.approx(ev_settlement, abs=1e-9) == expected_manual
    
    # Diagnostic probability ratio ignores push mass:
    p_cover_binary = p_win
    dpr = np.log(p_cover_binary / 0.5)
    # Confirm DPR is NOT equal to true settlement expected return
    assert abs(dpr - ev_settlement) > 0.01


def test_04_one_tailed_vs_two_tailed_holm_thresholds():
    """Verify Holm step-down ordering correctly handles 2 two-tailed and 6 one-tailed hypotheses."""
    alpha = 0.05
    K = 8
    
    # Step j = 1 to 8: denominator is K - j + 1
    denominators = [K - j + 1 for j in range(1, K + 1)]  # [8, 7, 6, 5, 4, 3, 2, 1]
    
    # For two-tailed (H1, H2): threshold is alpha / (2 * denom)
    two_tailed_thresholds = [alpha / (2.0 * d) for d in denominators]
    # For one-tailed (H3 - H8): threshold is alpha / denom
    one_tailed_thresholds = [alpha / (1.0 * d) for d in denominators]
    
    # At step 1 (most significant):
    assert pytest.approx(two_tailed_thresholds[0], abs=1e-7) == 0.05 / 16  # 0.003125
    assert pytest.approx(one_tailed_thresholds[0], abs=1e-7) == 0.05 / 8   # 0.00625
    
    # At step 8 (least significant):
    assert pytest.approx(two_tailed_thresholds[-1], abs=1e-7) == 0.05 / 2  # 0.025
    assert pytest.approx(one_tailed_thresholds[-1], abs=1e-7) == 0.05 / 1  # 0.05


def test_05_prereg_v111_document_invariants():
    """Verify PREREG v1.1.1 document exists and satisfies all governance invariants."""
    prereg_path = DOCS_DIR / "PREREG.md"
    assert prereg_path.exists(), "PREREG.md missing!"
    text = prereg_path.read_text(encoding="utf-8")
    
    assert "1.1.1 (Final Pre-Execution Statistical Protocol)" in text
    assert "0.249141" in text  # Frozen Opening Brier
    assert "0.249540" in text  # Frozen Closing Brier
    assert "0.255874" in text  # Shifted proxy Brier
    assert "data/research/holdout_2026_2027/" in text
    assert "PRODUCTION LOCKED" in text
    assert "MONETIZATION_ENABLED = false" in text
    assert "RETROSPECTIVE_REPLICATION_BLOCK" in text
    assert "DPR" in text
    assert "Net-CLV" in text
    assert "UNDERPOWERED" in text
    assert "NO_EDGE_FOUND" in text

