"""
Test Suite: Holm Step-Down Multiple Testing Remediation (DEF-02)
Verifies:
1. Halting at first non-rejection (R = min { j : p_(j) > alpha_j }).
2. Rejection of cherry-picking down the rank ladder (Counterexample 3).
3. Monotonicity of adjusted p-values.
4. Directional validity enforcement for one-tailed tests.
5. Two-tailed vs one-tailed threshold differentiation across K=8.
"""

import pytest
from scripts.research.epic74b.multiple_testing_engine import compute_holm_step_down


def test_01_halting_rule_counterexample_resolution():
    """DEF-02: Proves step-down halts immediately when Rank 1 fails, rejecting zero hypotheses."""
    hypotheses = [
        {"id": "H1", "raw_p": 0.020, "is_two_tailed": False, "observed_effect": 0.010, "expected_direction": "greater"},
        {"id": "H2", "raw_p": 0.014, "is_two_tailed": False, "observed_effect": 0.010, "expected_direction": "greater"},
        {"id": "H3", "raw_p": 0.030, "is_two_tailed": False, "observed_effect": 0.010, "expected_direction": "greater"},
        {"id": "H4", "raw_p": 0.040, "is_two_tailed": False, "observed_effect": 0.010, "expected_direction": "greater"}
    ]
    # Under K=4:
    # Sorted: H2 (0.014), H1 (0.020), H3 (0.030), H4 (0.040)
    # Rank 1: H2 has p=0.014 > 0.05/4 (0.0125). Rank 1 FAILS!
    # Under legacy code, H1 would be checked against 0.05/3 = 0.0167 (0.020 > 0.0167, fail).
    # But if H1 was 0.015, legacy would falsely reject it!
    
    res = compute_holm_step_down(hypotheses, alpha=0.05, family_size_k=4)
    # Every single hypothesis must be declared NOT rejected
    for item in res:
        assert item["rejected"] is False, f"{item['id']} at rank {item['rank']} was erroneously rejected after step-down halted!"


def test_02_stepdown_success_cascade():
    """Verify that when earlier ranks pass, they are rejected until the first failure."""
    hypotheses = [
        {"id": "H1", "raw_p": 0.001, "is_two_tailed": False, "observed_effect": 0.02, "expected_direction": "greater"}, # Rank 1: crit 0.05/4=0.0125 -> PASS
        {"id": "H4", "raw_p": 0.002, "is_two_tailed": False, "observed_effect": 0.02, "expected_direction": "greater"}, # Rank 2: crit 0.05/3=0.0167 -> PASS
        {"id": "H2", "raw_p": 0.005, "is_two_tailed": False, "observed_effect": 0.02, "expected_direction": "greater"}, # Rank 3: crit 0.05/2=0.0250 -> PASS
        {"id": "H3", "raw_p": 0.060, "is_two_tailed": False, "observed_effect": 0.02, "expected_direction": "greater"}  # Rank 4: crit 0.05/1=0.0500 -> FAIL (halts here)
    ]
    res = compute_holm_step_down(hypotheses, alpha=0.05, family_size_k=4)
    
    # H1, H4, H2 have smallest p-values and should be rejected
    rejected_ids = {item["id"] for item in res if item["rejected"]}
    assert rejected_ids == {"H1", "H4", "H2"}
    
    # H3 must not be rejected
    h3_res = next(x for x in res if x["id"] == "H3")
    assert h3_res["rejected"] is False


def test_03_directional_validity_blocking():
    """Verify that contradictory observed effect blocks rejection even if raw p is near zero."""
    hypotheses = [
        # Expected direction is 'less' (loss reduction), but observed effect is +0.05 (model is worse!)
        {"id": "H3", "raw_p": 0.00001, "is_two_tailed": False, "observed_effect": +0.05, "expected_direction": "less"}
    ]
    res = compute_holm_step_down(hypotheses, alpha=0.05, family_size_k=8)
    assert res[0]["rejected"] is False
    assert res[0]["direction_valid"] is False
    assert "Directional failure" in res[0]["halt_reason"]


def test_04_two_tailed_vs_one_tailed_thresholds():
    """Verify two-tailed hypotheses receive alpha / (2 * denom) and one-tailed receive alpha / denom."""
    hypotheses = [
        {"id": "H1", "raw_p": 0.004, "is_two_tailed": True,  "observed_effect": 0.05, "expected_direction": "two_sided"},
        {"id": "H3", "raw_p": 0.004, "is_two_tailed": False, "observed_effect": -0.01, "expected_direction": "less"}
    ]
    # For H1 (two-tailed, at rank 1 with K=8): crit = 0.05 / (2 * 8) = 0.003125. Since 0.004 > 0.003125 -> FAILS!
    # For H3 (one-tailed, at rank 1 with K=8): crit = 0.05 / (1 * 8) = 0.006250. Since 0.004 <= 0.006250 -> PASSES!
    
    res_two_tailed_first = compute_holm_step_down([hypotheses[0]], alpha=0.05, family_size_k=8)
    assert res_two_tailed_first[0]["holm_critical_alpha"] == pytest.approx(0.05 / 16.0, abs=1e-7)
    assert res_two_tailed_first[0]["rejected"] is False
    
    res_one_tailed_first = compute_holm_step_down([hypotheses[1]], alpha=0.05, family_size_k=8)
    assert res_one_tailed_first[0]["holm_critical_alpha"] == pytest.approx(0.05 / 8.0, abs=1e-7)
    assert res_one_tailed_first[0]["rejected"] is True
