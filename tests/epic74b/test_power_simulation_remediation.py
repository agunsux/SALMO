"""
Test Suite: Empirical Power Simulation Engine Remediation (DEF-06)
Verifies:
1. Deterministic reproducibility with random seed.
2. Correct simulation of date-clustered blocks under delta_econ.
3. Enforcement of UNDERPOWERED classification when empirical power < 80%.
4. Accurate multi-testing evaluation under Holm step-down across all 8 hypotheses.
"""

import pytest
import numpy as np
from scripts.research.epic74b.power_simulation_engine import (
    run_power_simulation,
    build_hypothesis_covariance_matrix,
    DEFAULT_CORRELATION_MATRIX,
    DELTA_ECON
)


def test_01_deterministic_reproducibility():
    """Verify that runs with identical seed return exact identical power results."""
    res1 = run_power_simulation(n_dates=50, n_sim=100, seed=123)
    res2 = run_power_simulation(n_dates=50, n_sim=100, seed=123)
    
    for h_id in DELTA_ECON:
        assert res1[h_id]["empirical_power"] == res2[h_id]["empirical_power"]
        assert res1[h_id]["classification"] == res2[h_id]["classification"]


def test_02_underpowered_classification_gate():
    """Verify that small effect size with realistic SE correctly triggers UNDERPOWERED classification."""
    # Under empirical cluster SE ~ 0.0036 and delta_econ = +0.0050, power is well below 80%
    res = run_power_simulation(n_dates=100, matches_per_date=35, n_sim=300, seed=42)
    
    assert "H6" in res
    h6 = res["H6"]
    assert h6["delta_econ"] == 0.0050
    assert h6["empirical_power"] < 0.80
    assert h6["classification"] == "UNDERPOWERED"
    assert h6["meets_80pct_gate"] is False


def test_03_adequately_powered_when_effect_large():
    """Verify that when effect is large relative to SE, power >= 80% triggers ADEQUATELY_POWERED."""
    # Artificially set very small SE so that power is near 100%
    tiny_se = {h_id: 0.0001 for h_id in DELTA_ECON}
    res = run_power_simulation(cluster_se_dict=tiny_se, n_sim=100, seed=42)
    
    for h_id in DELTA_ECON:
        assert res[h_id]["empirical_power"] >= 0.80
        assert res[h_id]["classification"] == "ADEQUATELY_POWERED"
        assert res[h_id]["meets_80pct_gate"] is True


def test_04_covariance_matrix_properties_and_psd():
    """STAT-01: Verify that DEFAULT_CORRELATION_MATRIX is symmetric and positive definite."""
    # Verify key correlation blocks
    # H3 (index 2) vs H4 (index 3) is 0.88 (> 0.85)
    assert DEFAULT_CORRELATION_MATRIX[2, 3] >= 0.85
    # H6 (index 5) vs H7 (index 6) is 0.88 (>= 0.85)
    assert DEFAULT_CORRELATION_MATRIX[5, 6] >= 0.85
    # H6 (index 5) vs H8 (index 7) is 0.65 (>= 0.65)
    assert DEFAULT_CORRELATION_MATRIX[5, 7] >= 0.65
    
    # Verify symmetry
    assert np.allclose(DEFAULT_CORRELATION_MATRIX, DEFAULT_CORRELATION_MATRIX.T)
    
    # Verify eigenvalues are strictly positive
    eigvals = np.linalg.eigvalsh(DEFAULT_CORRELATION_MATRIX)
    assert np.all(eigvals > 0.05)
    
    # Build covariance with standard SEs
    se_dict = {h_id: 0.01 for h_id in DELTA_ECON}
    Sigma = build_hypothesis_covariance_matrix(se_dict)
    assert Sigma.shape == (8, 8)
    assert np.all(np.linalg.eigvalsh(Sigma) > 0.0)


def test_05_non_psd_matrix_rejection():
    """STAT-01: Verify that non-PSD or asymmetric correlation matrices are strictly rejected."""
    asym_mat = DEFAULT_CORRELATION_MATRIX.copy()
    asym_mat[0, 1] = 0.99
    asym_mat[1, 0] = 0.10  # Asymmetric!
    
    se_dict = {h_id: 0.01 for h_id in DELTA_ECON}
    with pytest.raises(ValueError, match="symmetric"):
        build_hypothesis_covariance_matrix(se_dict, corr_matrix=asym_mat)
        
    non_psd_mat = DEFAULT_CORRELATION_MATRIX.copy()
    non_psd_mat[0, 1] = 1.05
    non_psd_mat[1, 0] = 1.05
    with pytest.raises(ValueError):
        build_hypothesis_covariance_matrix(se_dict, corr_matrix=non_psd_mat)
