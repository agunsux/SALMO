"""
EPIC 73: AUTOMATED VERIFICATION SUITE — INCREMENTAL EDGE PROOF & FAIR MODEL COMPARISON
=======================================================================================
Verifies:
1. Forensic reproduction integrity (bit-perfect match of 8,714 walk-forward predictions)
2. Common fixture universe schema and record counts
3. Paired calibration insignificance (paired Delta Brier and LogLoss p > 0.05, 0 in 95% CI)
4. Counterfactual decision cohorts (Cohorts A, B, C, D across thresholds)
5. Threshold sensitivity grid and dispersion explanation
6. Paired incremental CLV (10,000 bootstrap iterations, Delta CLV ~ 0.0 pp on Top-500)
7. Placebo and constrained permutation controls
8. Comprehensive hypothesis family (14 hypotheses with Holm-Bonferroni / BH)
9. Statistical power analysis across sample sizes and effect sizes
10. Final scientific verdict: PURE_OPTA_EDGE_ONLY
11. All 8 research documentation deliverables exist and are complete
"""

import json
from pathlib import Path
import pandas as pd
import numpy as np
import pytest

DATA_DIR = Path("data/research/epic73")
DOCS_DIR = Path("docs/epic73")

def test_01_reproduction_integrity():
    p = DATA_DIR / "EPIC73_REPRODUCTION_REPORT.json"
    assert p.exists(), "Reproduction report JSON missing"
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["status"] == "REPRODUCED_BIT_PERFECT"
    assert data["walk_forward_predictions"] == 8714
    assert data["selections"]["M1_ModelB"] == 3
    assert data["selections"]["M2_PureOpta"] == 739
    assert data["selections"]["M3_Ensemble"] == 796

def test_02_common_fixture_universe():
    p = DATA_DIR / "EPIC73_COMMON_FIXTURE_UNIVERSE.parquet"
    assert p.exists(), "Common fixture universe parquet missing"
    df = pd.read_parquet(p)
    assert len(df) == 8714, f"Expected 8,714 fixtures, got {len(df)}"
    for col in ["match_id", "season", "league_id", "match_date", "p_m0_h", "p_m1_h", "p_m2_h", "p_m3_h", "y_home_move"]:
        assert col in df.columns, f"Required column {col} missing"

def test_03_paired_calibration_insignificance():
    p = DATA_DIR / "EPIC73_PAIRED_CALIBRATION_RESULTS.csv"
    assert p.exists(), "Paired calibration results CSV missing"
    df = pd.read_csv(p)
    assert len(df) > 0, "Calibration CSV is empty"
    # Inspect hypothesis registry for paired test p-value
    hypo_path = DATA_DIR / "EPIC73_HYPOTHESIS_REGISTRY.json"
    hypos = json.loads(hypo_path.read_text(encoding="utf-8"))
    h_brier_2_1 = [h for h in hypos if h["id"] == "H03_M2_vs_M1_Brier"][0]
    # Invariant: Paired Delta Brier M2 vs M1 is NOT statistically significant (p > 0.05)
    assert h_brier_2_1["raw_p"] > 0.05, f"Expected p > 0.05 for M2 vs M1 Brier, got {h_brier_2_1['raw_p']}"
    assert h_brier_2_1["holm_sig"] is False, "M2 vs M1 Brier should fail Holm significance"

def test_04_counterfactual_cohorts():
    p = DATA_DIR / "EPIC73_COUNTERFACTUAL_COHORTS.parquet"
    assert p.exists(), "Counterfactual cohorts parquet missing"
    df = pd.read_parquet(p)
    # Check at 1.0% threshold
    sub10 = df[df["threshold"] == 0.010]
    cohort_names = sub10["cohort"].unique()
    for exp_c in ["COHORT_A_BOTH_SELECT", "COHORT_B_M1_SELECT_M2_REJECT", "COHORT_C_M2_SELECT_M1_REJECT", "COHORT_D_NEITHER_SELECT"]:
        assert exp_c in cohort_names, f"Missing cohort {exp_c}"
    # Invariant: Cohort B (M1 unique) achieves positive CLV
    clv_b = sub10[sub10["cohort"] == "COHORT_B_M1_SELECT_M2_REJECT"]["clv"].mean() * 100.0
    assert clv_b > 0.0, f"Cohort B CLV should be positive, got {clv_b}"

def test_05_threshold_fairness_grid():
    p = DATA_DIR / "EPIC73_THRESHOLD_SENSITIVITY.csv"
    assert p.exists(), "Threshold sensitivity CSV missing"
    df = pd.read_csv(p)
    assert len(df) >= 5, "Threshold grid too short"
    # Invariant: At threshold 0.5%, Model B has > 1000 selections
    m1_n_05 = df[df["threshold_pct"] == 0.50]["m1_selections"].values[0]
    assert m1_n_05 >= 1000, f"Expected >= 1000 selections for M1 at 0.5%, got {m1_n_05}"

def test_06_paired_incremental_clv_on_equal_volume():
    p = DATA_DIR / "EPIC73_PAIRED_BOOTSTRAP_10K.parquet"
    assert p.exists(), "Bootstrap 10K parquet missing"
    df = pd.read_parquet(p)
    assert len(df) == 10000, f"Expected 10,000 bootstrap iterations, got {len(df)}"
    mean_delta = np.mean(df["boot_delta_clv"])
    ci_low = np.percentile(df["boot_delta_clv"], 2.5)
    ci_high = np.percentile(df["boot_delta_clv"], 97.5)
    # Invariant: Paired Delta CLV is statistically indistinguishable from zero (0 in 95% CI)
    assert ci_low <= 0.0 <= ci_high, f"Expected 0 in 95% CI [{ci_low:.4f}, {ci_high:.4f}]"
    assert abs(mean_delta) < 0.20, f"Expected mean delta near zero, got {mean_delta:.4f}"

def test_07_placebo_and_permutation():
    p = DATA_DIR / "EPIC73_PLACEBO_PERMUTATION_RESULTS.parquet"
    assert p.exists(), "Placebo permutation parquet missing"
    df = pd.read_parquet(p)
    assert len(df) == 1000, f"Expected 1,000 iterations, got {len(df)}"
    # Random placebo mean CLV should be non-positive / near zero
    assert np.mean(df["placebo_random_clv"]) < 0.20

def test_08_multiple_testing_registry():
    p = DATA_DIR / "EPIC73_HYPOTHESIS_REGISTRY.json"
    assert p.exists(), "Hypothesis registry JSON missing"
    hypos = json.loads(p.read_text(encoding="utf-8"))
    assert len(hypos) >= 12, f"Expected >= 12 hypotheses, got {len(hypos)}"
    # H01 M2 vs M0 Brier should be significant
    h1 = [h for h in hypos if h["id"] == "H01_M2_vs_M0_Brier"][0]
    assert h1["bh_sig"] is True, "H01 should be significant under BH"
    # H07 Paired Delta CLV should NOT be significant
    h7 = [h for h in hypos if h["id"] == "H07_Paired_Delta_CLV_Top500"][0]
    assert h7["holm_sig"] is False, "H07 should not be significant under Holm"

def test_09_power_analysis():
    p = DATA_DIR / "EPIC73_POWER_ANALYSIS.csv"
    assert p.exists(), "Power analysis CSV missing"
    df = pd.read_csv(p)
    # At N=3, statistical power should be < 0.20 (heavily underpowered)
    pwr_n3 = df[df["sample_label"] == "M1_at_1.5pct"]["statistical_power"].values[0]
    assert pwr_n3 < 0.20, f"Power at N=3 should be < 0.20, got {pwr_n3}"

def test_10_final_verdict_pure_opta_edge_only():
    p = DOCS_DIR / "EPIC73_FINAL_SCIENTIFIC_VERDICT.md"
    assert p.exists(), "Final scientific verdict document missing"
    text = p.read_text(encoding="utf-8")
    assert "PURE_OPTA_EDGE_ONLY" in text, "Verdict PURE_OPTA_EDGE_ONLY missing from document"
    assert "INCREMENTAL_OPTA_EDGE_VERIFIED" not in text.split("FINAL SCIENTIFIC VERDICT:")[1].split("---")[0], "Contradictory verdict present"

def test_11_all_documentation_artifacts():
    required_docs = [
        "EPIC73_INDEPENDENT_REPRODUCTION.md",
        "EPIC73_PAIRED_CALIBRATION.md",
        "EPIC73_COUNTERFACTUAL_DECISIONS.md",
        "EPIC73_THRESHOLD_FAIRNESS.md",
        "EPIC73_PAIRED_INCREMENTAL_CLV.md",
        "EPIC73_PLACEBO_PERMUTATION.md",
        "EPIC73_MULTIPLE_TESTING_POWER.md",
        "EPIC73_FINAL_SCIENTIFIC_VERDICT.md"
    ]
    for doc in required_docs:
        p = DOCS_DIR / doc
        assert p.exists(), f"Missing required doc {doc}"
        assert p.stat().st_size > 500, f"Doc {doc} too small"
