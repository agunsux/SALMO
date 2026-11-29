"""
Automated unit tests for EPIC 74A: Forensic Audit & Mathematical Specification.
Verifies mathematical formulations, de-vigging algorithms, settlement mechanics,
inversion residuals, and data governance invariants.
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy.optimize import root_scalar
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR_74 = ROOT / "data" / "research" / "epic74a"
DOCS_DIR_74 = ROOT / "docs" / "epic74a"

def test_01_shin_devig_normalization_and_stability():
    """Verify that canonical Shin method converges and guarantees exact normalization."""
    def shin_devig(odds):
        odds = np.array(odds, dtype=float)
        q = 1.0 / odds
        S = np.sum(q)
        def obj(z):
            p = (np.sqrt(z**2 + 4.0 * (1.0 - z) * (q**2) / S) - z) / (2.0 * (1.0 - z))
            return np.sum(p) - 1.0
        sol = root_scalar(obj, bracket=[0.0, 0.5], method='brentq')
        z = sol.root
        p = (np.sqrt(z**2 + 4.0 * (1.0 - z) * (q**2) / S) - z) / (2.0 * (1.0 - z))
        return p / np.sum(p), z

    # Test cases: balanced, heavy favorite, moderate favorite, longshot
    cases = [
        [2.85, 3.25, 2.85],
        [1.25, 6.50, 13.00],
        [1.80, 3.60, 4.80],
        [8.50, 5.00, 1.40]
    ]
    for c in cases:
        p, z = shin_devig(c)
        assert pytest.approx(np.sum(p), abs=1e-7) == 1.0
        assert np.all(p > 0.0)
        assert 0.0 <= z <= 0.20

def test_02_dixon_coles_marginal_conservation():
    """Verify that tau(1,0)=1+lam_a*rho and tau(0,1)=1+lam_h*rho preserve marginal Poisson sums."""
    lam_h, lam_a, rho = 1.6, 1.1, -0.08
    max_g = 15

    # Correct specification
    P_correct = np.zeros((max_g + 1, max_g + 1))
    for h in range(max_g + 1):
        for a in range(max_g + 1):
            tau = 1.0
            if h == 0 and a == 0: tau = 1.0 - lam_h * lam_a * rho
            elif h == 1 and a == 0: tau = 1.0 + lam_a * rho
            elif h == 0 and a == 1: tau = 1.0 + lam_h * rho
            elif h == 1 and a == 1: tau = 1.0 - rho
            P_correct[h, a] = max(0.0, tau * poisson.pmf(h, lam_h) * poisson.pmf(a, lam_a))

    # Marginal sums over away goals for Home
    marg_h = np.sum(P_correct, axis=1)
    for h in range(5):
        assert pytest.approx(marg_h[h], rel=1e-4) == poisson.pmf(h, lam_h)

    # Swapped erroneous specification: verify it breaks marginal conservation
    P_swapped = np.zeros((max_g + 1, max_g + 1))
    for h in range(max_g + 1):
        for a in range(max_g + 1):
            tau = 1.0
            if h == 0 and a == 0: tau = 1.0 - lam_h * lam_a * rho
            elif h == 1 and a == 0: tau = 1.0 + lam_h * rho  # SWAPPED!
            elif h == 0 and a == 1: tau = 1.0 + lam_a * rho  # SWAPPED!
            elif h == 1 and a == 1: tau = 1.0 - rho
            P_swapped[h, a] = max(0.0, tau * poisson.pmf(h, lam_h) * poisson.pmf(a, lam_a))

    marg_h_swapped = np.sum(P_swapped, axis=1)
    # The swapped specification deviates from true marginal Poisson
    assert abs(marg_h_swapped[0] - poisson.pmf(0, lam_h)) > 1e-4

def test_03_score_matrix_tail_mass_and_normalization():
    """Verify that 11x11 grid captures >99.999% mass and normalizes to 1.0."""
    json_path = DATA_DIR_74 / "EPIC74A_SCORE_DISTRIBUTION_BENCHMARK.json"
    assert json_path.exists(), "Missing score benchmark json"
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    for m in ["independent_poisson", "dixon_coles", "bivariate_poisson"]:
        info = data[m]
        assert info["tail_mass_above_10"] < 1e-5
        # Verify 1X2 sums to 1.0
        p_1x2_sum = info["p_home_win"] + info["p_draw"] + info["p_away_win"]
        assert pytest.approx(p_1x2_sum, abs=1e-5) == 1.0

def test_04_market_inversion_pricing_residuals():
    """Verify market inversion reveals pricing residuals across markets (User Critique #3)."""
    csv_path = DATA_DIR_74 / "EPIC74A_MARKET_INVERSION_RESIDUALS.csv"
    assert csv_path.exists(), "Missing inversion residuals csv"
    df = pd.read_csv(csv_path)

    # Inversion converged for 1X2 + OU (residuals < 1e-6)
    assert np.all(df["fit_1x2_ou_residual_sq"] < 1e-6)

    # AH pricing residual is non-zero, confirming cross-market pricing tension
    assert df["ah_pricing_residual"].mean() > 0.001
    # Check that inconsistent fixtures (>2% residual) are flagged
    assert df["is_inconsistent"].sum() > 0

def test_05_closing_brier_forensic_audit():
    """Verify target variable disambiguation resolves the 0.215 vs 0.263 anomaly (User Critique #5)."""
    audit_json = DATA_DIR_74 / "EPIC74A_CLOSING_BRIER_FORENSIC_AUDIT.json"
    assert audit_json.exists(), "Missing closing brier audit json"
    with open(audit_json, "r", encoding="utf-8") as f:
        audit = json.load(f)

    assert audit["finding"] == "TARGET_VARIABLE_CONFUSION_IDENTIFIED"
    assert audit["line_move_target_evaluation"]["brier_closing_market"] == 0.215709
    assert audit["line_move_target_evaluation"]["brier_opening_market"] == 0.263129
    assert audit["line_move_target_evaluation"]["brier_m2_pure_opta"] == 0.262863

    # On true match outcome, closing Brier is ~0.248 - 0.255, NOT 0.215
    assert 0.24 <= audit["true_match_outcome_evaluation"]["brier_closing_market"] <= 0.26

def test_06_data_availability_and_blockers():
    """Verify Gate 0 blockers: BTTS and intraday latency are DATA_BLOCKED."""
    matrix_csv = DATA_DIR_74 / "EPIC74A_DATA_AVAILABILITY_MATRIX.csv"
    assert matrix_csv.exists(), "Missing data availability matrix csv"
    df = pd.read_csv(matrix_csv)

    # BTTS is 0 count across all rows
    assert np.all(df["btts_count"] == 0)
    assert np.all(df["btts_status"] == "DATA_BLOCKED")
    assert np.all(df["intraday_timestamps"] == "UNAVAILABLE")

def test_07_all_required_documents_exist():
    """Verify all 8 specification documents exist and contain required verdicts."""
    expected_docs = [
        "EPIC_74A_BACKEND_DATA_INVENTORY.md",
        "EPIC_74A_MATHEMATICAL_SPECIFICATION.md",
        "EPIC_74A_MARKET_MAPPING_AND_SETTLEMENT.md",
        "EPIC_74A_EXECUTION_AND_CLV_SPECIFICATION.md",
        "EPIC_74A_VALIDATION_PROTOCOL.md",
        "EPIC_74A_RISK_AND_REGIME_SPECIFICATION.md",
        "EPIC_74A_DATA_GAPS_AND_BLOCKERS.md",
        "EPIC_74A_FINAL_VERDICT.md"
    ]
    for doc in expected_docs:
        p = DOCS_DIR_74 / doc
        assert p.exists(), f"Missing required deliverable: {doc}"

    verdict_text = (DOCS_DIR_74 / "EPIC_74A_FINAL_VERDICT.md").read_text(encoding="utf-8")
    assert "DATA_BLOCKED" in verdict_text
    assert "PRODUCTION LOCKED" in verdict_text
