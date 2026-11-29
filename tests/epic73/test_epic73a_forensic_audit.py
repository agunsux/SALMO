"""
Automated regression tests for EPIC 73A: Final Forensic Audit, Power & Alpha Attribution.
Verifies numerical integrity, power recalculation, cohort decomposition, and governance invariants.
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR_73 = ROOT / "data" / "research" / "epic73"
DOCS_DIR_73 = ROOT / "docs" / "epic73"

def test_01_reconciled_calibration_scores():
    raw_scores_path = DATA_DIR_73 / "EPIC73A_RAW_MODEL_SCORES.json"
    assert raw_scores_path.exists(), "Missing EPIC73A_RAW_MODEL_SCORES.json"
    with open(raw_scores_path, "r", encoding="utf-8") as f:
        scores = json.load(f)

    # Check that scores match ground truth on 8,714 matches
    assert pytest.approx(scores["M0_Opening"]["brier"], rel=1e-4) == 0.263129
    assert pytest.approx(scores["M1_ModelB"]["brier"], rel=1e-4) == 0.262976
    assert pytest.approx(scores["M2_PureOpta"]["brier"], rel=1e-4) == 0.262863
    assert pytest.approx(scores["M3_Ensemble"]["brier"], rel=1e-4) == 0.262864
    assert pytest.approx(scores["M_Closing"]["brier"], rel=1e-4) == 0.215709

    # Reconciled deltas
    delta_brier_2_0 = scores["M2_PureOpta"]["brier"] - scores["M0_Opening"]["brier"]
    delta_brier_2_1 = scores["M2_PureOpta"]["brier"] - scores["M1_ModelB"]["brier"]
    assert pytest.approx(delta_brier_2_0, abs=1e-5) == -0.000266
    assert pytest.approx(delta_brier_2_1, abs=1e-5) == -0.000113

def test_02_calibration_statistical_significance():
    calib_csv = DATA_DIR_73 / "EPIC73A_RECONCILED_CALIBRATION.csv"
    assert calib_csv.exists(), "Missing EPIC73A_RECONCILED_CALIBRATION.csv"
    df = pd.read_csv(calib_csv)

    row_2_0 = df[df["comparison"] == "M2_vs_M0_Opening"].iloc[0]
    row_2_1 = df[df["comparison"] == "M2_vs_M1_ModelB"].iloc[0]
    row_2_close = df[df["comparison"] == "M2_vs_Closing"].iloc[0]

    # M2 beats M0 opening market significantly (p < 0.01)
    assert row_2_0["p_brier"] < 0.01
    assert row_2_0["delta_brier"] < 0

    # M2 does NOT beat M1 Model B significantly (p > 0.10)
    assert row_2_1["p_brier"] > 0.10
    # 95% CI contains zero
    assert row_2_1["ci95_low_brier"] < 0 < row_2_1["ci95_high_brier"]

    # M2 is massively inferior to closing market prior (t > 50, delta > 0.04)
    assert row_2_close["delta_brier"] > 0.04
    assert row_2_close["t_brier"] > 50.0

def test_03_empirical_power_audit():
    pwr_csv = DATA_DIR_73 / "EPIC73A_POWER_CURVE_AUDIT.csv"
    assert pwr_csv.exists(), "Missing EPIC73A_POWER_CURVE_AUDIT.csv"
    df = pd.read_csv(pwr_csv)

    # Check power at +0.75 pp
    row_75 = df[df["true_effect_pp"] == 0.75].iloc[0]
    assert 50.0 <= row_75["two_sided_power_pct"] <= 60.0, f"Expected ~55% power, got {row_75['two_sided_power_pct']}"

    # Check standard error matches empirical cluster bootstrap (~0.3599 pp)
    assert pytest.approx(row_75["empirical_se_pp"], rel=1e-3) == 0.3599

    # Verify MDE values
    se = row_75["empirical_se_pp"]
    mde_80 = (1.9600 + 0.8416) * se
    mde_90 = (1.9600 + 1.2816) * se
    assert pytest.approx(mde_80, rel=1e-2) == 1.01
    assert pytest.approx(mde_90, rel=1e-2) == 1.17

def test_04_cohort_breakdown_disjoint_inference():
    cohort_csv = DATA_DIR_73 / "EPIC73A_COHORT_BREAKDOWN.csv"
    assert cohort_csv.exists(), "Missing EPIC73A_COHORT_BREAKDOWN.csv"
    df = pd.read_csv(cohort_csv)

    row_a = df[df["cohort"] == "Cohort_A_Intersection"].iloc[0]
    row_b = df[df["cohort"] == "Cohort_B_M1_Only"].iloc[0]
    row_c = df[df["cohort"] == "Cohort_C_M2_Only"].iloc[0]
    row_m1 = df[df["cohort"] == "Full_M1_Top500"].iloc[0]
    row_m2 = df[df["cohort"] == "Full_M2_Top500"].iloc[0]

    # Sample sizes
    assert row_a["n_observations"] == 139
    assert row_b["n_observations"] == 361
    assert row_c["n_observations"] == 361
    assert row_m1["n_observations"] == 500
    assert row_m2["n_observations"] == 500

    # Jaccard overlap = 139 / (500 + 500 - 139) = 139 / 861 = 0.1614
    jaccard = 139 / 861
    assert pytest.approx(jaccard, abs=1e-3) == 0.1614

    # Performance symmetry: M1-only vs M2-only differ by less than 0.02 pp
    diff_bc = abs(row_b["mean_clv_pct"] - row_c["mean_clv_pct"])
    assert diff_bc < 0.02, f"Expected symmetric disjoint performance, got diff {diff_bc:.4f} pp"

    # Consensus synergy: Cohort A achieves higher CLV than both disjoint cohorts
    assert row_a["mean_clv_pct"] > row_b["mean_clv_pct"]
    assert row_a["mean_clv_pct"] > row_c["mean_clv_pct"]
    assert row_a["mean_clv_pct"] > 2.0  # > +2.0%

def test_05_alpha_attribution_mechanics():
    attr_csv = DATA_DIR_73 / "EPIC73A_ATTRIBUTION_RESULTS.csv"
    assert attr_csv.exists(), "Missing EPIC73A_ATTRIBUTION_RESULTS.csv"
    df = pd.read_csv(attr_csv)

    clv_m1 = df[df["arm"] == "Arm_A_ModelB_Frozen"]["mean_clv_pct"].values[0]
    clv_m2 = df[df["arm"] == "Arm_B_PureOpta_M2"]["mean_clv_pct"].values[0]
    clv_anchor = df[df["arm"] == "Arm_C_Anchor_Only"]["mean_clv_pct"].values[0]
    clv_perm = df[df["arm"] == "Arm_D_M2_Permuted_Features"]["mean_clv_pct"].values[0]
    clv_plac = df[df["arm"] == "Arm_E_Random_Placebo"]["mean_clv_pct"].values[0]

    # Model B and Pure Opta achieve identical Top-500 CLV (+1.41% ~ +1.42%)
    assert pytest.approx(clv_m1, abs=0.02) == 1.4159
    assert pytest.approx(clv_m2, abs=0.02) == 1.4096
    assert abs(clv_m1 - clv_m2) < 0.02

    # Anchor-only and Random Placebo are around -0.05%
    assert pytest.approx(clv_anchor, abs=0.02) == -0.05
    assert pytest.approx(clv_plac, abs=0.02) == -0.05

    # Permuted features achieve substantial positive return (~+0.68%) purely from shrinkage
    assert 0.60 <= clv_perm <= 0.75

def test_06_dribble360_decision_document():
    doc_path = DOCS_DIR_73 / "EPIC73A_DRIBBLE360_DECISION.md"
    assert doc_path.exists(), "Missing EPIC73A_DRIBBLE360_DECISION.md"
    content = doc_path.read_text(encoding="utf-8")
    assert "SKIP_RENEWAL" in content
    assert "2026-11-27" in content
    assert "44,899" in content or "70,651" in content

def test_07_final_scientific_verdict_v2():
    doc_path = DOCS_DIR_73 / "EPIC73_FINAL_SCIENTIFIC_VERDICT_v2.md"
    assert doc_path.exists(), "Missing EPIC73_FINAL_SCIENTIFIC_VERDICT_v2.md"
    content = doc_path.read_text(encoding="utf-8")
    assert "OPENING_MARKET_SIGNAL_ONLY__INCREMENTAL_NOT_PROVEN" in content
    assert "PRODUCTION LOCKED" in content
    assert "DEPLOYMENT PROHIBITED" in content
    assert "PAPER TRADING PROHIBITED" in content

def test_08_all_v2_and_73a_docs_exist():
    expected_docs = [
        "EPIC73_FINAL_SCIENTIFIC_VERDICT_v2.md",
        "EPIC73_PAIRED_CALIBRATION_v2.md",
        "EPIC73_THRESHOLD_FAIRNESS_v2.md",
        "EPIC73_PAIRED_INCREMENTAL_CLV_v2.md",
        "EPIC73_MULTIPLE_TESTING_POWER_v2.md",
        "EPIC73A_ATTRIBUTION_AND_COMPARATOR.md",
        "EPIC73A_DRIBBLE360_DECISION.md",
        "EPIC73A_PROSPECTIVE_FEASIBILITY.md",
        "EPIC73A_CHANGELOG.md"
    ]
    for d in expected_docs:
        p = DOCS_DIR_73 / d
        assert p.exists(), f"Missing required document: {d}"
