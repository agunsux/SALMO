"""
EPIC 72: AUTOMATED VERIFICATION SUITE — PURE OPTA DATA INTEGRITY & REVALIDATION
================================================================================
Tests:
1. Team alias registry completeness (100% of 137 Big 5 clubs mapped)
2. Match identity mapping uniqueness (zero duplicate canonical matches)
3. Provider coverage (>= 99.9% match mapping rate)
4. Score verification rate (>= 99.9% score consistency)
5. Zero goal-proxy fallback invariant (missing Opta is strictly NaN)
6. Pure Opta universe size (>= 10,000 matches with >= 5 prior Opta games)
7. Strict temporal sequence and point-in-time lag (monotonic date ordering)
8. Walk-forward predictions Level A: M2 Pure Opta achieves lower Brier Score than M0 Market Prior
9. Walk-forward predictions Level A: M2 Pure Opta achieves lower Log Loss than M0 Market Prior
10. Walk-forward predictions Level A: M2 Pure Opta achieves lower Brier Score than M1 Model B
11. Walk-forward selections Level B: M2 Pure Opta achieves strictly positive Ratio CLV (> 0.5%)
12. Walk-forward selections Level B: M2 Pure Opta Beat Close rate > 50.0%
13. Clustered bootstrap Ratio CLV 95% CI lower bound > 0.0%
14. Hypothesis registry contains formal family with multiple testing corrections
15. Required research documentation artifacts exist and are non-empty
"""

import json
from pathlib import Path
import pandas as pd
import numpy as np
import pytest

DATA_DIR = Path("data/research/epic72")
DOCS_DIR = Path("docs/epic72")

def test_01_team_alias_registry_completeness():
    csv_path = DATA_DIR / "EPIC72_TEAM_ALIAS_REGISTRY.csv"
    assert csv_path.exists(), "Team alias registry CSV missing"
    df = pd.read_csv(csv_path)
    assert len(df) >= 137, f"Expected at least 137 canonical teams, got {len(df)}"
    assert (df["status"] == "RECONCILED_VERIFIED").sum() >= 137, "Not all 137 Big 5 teams are verified"
    assert df["dribble_team_id"].isna().sum() == 0, "Found unmapped Dribble team IDs"

    # Spot check distinctive European clubs
    names = df["canonical_team_name"].values
    for key_team in ["Bayer Leverkusen", "Manchester City", "Wolverhampton Wanderers", "Athletic Bilbao", "Real Betis", "Inter Milan", "Olympique Lyon", "Borussia Monchengladbach"]:
        assert key_team in names, f"Key team {key_team} missing from registry"

def test_02_match_mapping_uniqueness():
    pq_path = DATA_DIR / "EPIC72_MATCH_MAPPING.parquet"
    assert pq_path.exists(), "Match mapping parquet missing"
    df = pd.read_parquet(pq_path)
    assert df["canonical_match_id"].nunique() == len(df), "Duplicate canonical match IDs found in mapping"

def test_03_provider_mapping_coverage():
    df = pd.read_parquet(DATA_DIR / "EPIC72_MATCH_MAPPING.parquet")
    n_mapped = df["dribble_match_id"].notna().sum()
    pct_mapped = n_mapped / len(df) * 100.0
    assert pct_mapped >= 99.9, f"Mapping rate {pct_mapped:.2f}% below required 99.9%"

def test_04_score_verification_alignment():
    df = pd.read_parquet(DATA_DIR / "EPIC72_MATCH_MAPPING.parquet")
    n_score_ok = df["score_match"].sum()
    pct_score = n_score_ok / len(df) * 100.0
    assert pct_score >= 99.9, f"Score verification rate {pct_score:.2f}% below 99.9%"

def test_05_zero_goal_proxy_invariant():
    df_eval = pd.read_parquet(DATA_DIR / "EPIC72_COMMON_EVALUATION.parquet")
    unavail = df_eval[~df_eval["is_opta_available"]]
    assert len(unavail) > 0, "No unavailable rows found to test invariant"
    # Strict invariant: for all rows where is_opta_available is False, feat_pure_xg MUST be NaN
    polluted = unavail["feat_pure_xg"].notna().sum()
    assert polluted == 0, f"DETECTED {polluted} PROXY-POLLUTED ROWS! Invariant violated."

def test_06_pure_opta_universe_size():
    df_pure = pd.read_parquet(DATA_DIR / "EPIC72_PURE_OPTA_FEATURES.parquet")
    assert len(df_pure) >= 10000, f"Expected >= 10,000 pure Opta matches, got {len(df_pure):,}"
    assert df_pure["feat_pure_xg"].isna().sum() == 0, "Found NaNs in pure Opta feature set"

def test_07_strict_temporal_lag():
    df_eval = pd.read_parquet(DATA_DIR / "EPIC72_COMMON_EVALUATION.parquet")
    dates = pd.to_datetime(df_eval["match_date"])
    assert dates.is_monotonic_increasing, "Match dates are not strictly chronological"
    manifest = json.loads((DATA_DIR / "EPIC72_FEATURE_LINEAGE.json").read_text(encoding="utf-8"))
    assert manifest["zeroProxyInvariantEnforced"] is True
    assert manifest["goalDifferenceProxyCount"] == 0

def test_08_level_a_brier_improvement_over_market():
    df_comp = pd.read_csv(DATA_DIR / "EPIC72_MODEL_COMPARISON.csv")
    brier_m0 = df_comp[df_comp["model"] == "M0_MarketPrior"]["brier_score"].values[0]
    brier_m2 = df_comp[df_comp["model"] == "M2_PureOpta"]["brier_score"].values[0]
    assert brier_m2 < brier_m0, f"M2 Brier ({brier_m2:.6f}) not strictly lower than M0 ({brier_m0:.6f})"

def test_09_level_a_logloss_improvement_over_market():
    df_comp = pd.read_csv(DATA_DIR / "EPIC72_MODEL_COMPARISON.csv")
    ll_m0 = df_comp[df_comp["model"] == "M0_MarketPrior"]["log_loss"].values[0]
    ll_m2 = df_comp[df_comp["model"] == "M2_PureOpta"]["log_loss"].values[0]
    assert ll_m2 < ll_m0, f"M2 LogLoss ({ll_m2:.6f}) not strictly lower than M0 ({ll_m0:.6f})"

def test_10_level_a_brier_improvement_over_model_b():
    df_comp = pd.read_csv(DATA_DIR / "EPIC72_MODEL_COMPARISON.csv")
    brier_m1 = df_comp[df_comp["model"] == "M1_ModelB"]["brier_score"].values[0]
    brier_m2 = df_comp[df_comp["model"] == "M2_PureOpta"]["brier_score"].values[0]
    assert brier_m2 < brier_m1, f"M2 Brier ({brier_m2:.6f}) not lower than M1 Model B ({brier_m1:.6f})"

def test_11_level_b_strictly_positive_clv():
    df_sels = pd.read_parquet(DATA_DIR / "EPIC72_WALKFORWARD_SELECTIONS.parquet")
    m2_sels = df_sels[df_sels["model"] == "M2_PureOpta"]
    assert len(m2_sels) >= 500, f"Expected >= 500 M2 selections, got {len(m2_sels)}"
    mean_clv = m2_sels["ratio_clv"].mean() * 100.0
    assert mean_clv >= 0.5, f"M2 Ratio CLV ({mean_clv:+.2f}%) below 0.5% threshold"

def test_12_level_b_beat_close_rate():
    df_sels = pd.read_parquet(DATA_DIR / "EPIC72_WALKFORWARD_SELECTIONS.parquet")
    m2_sels = df_sels[df_sels["model"] == "M2_PureOpta"]
    beat_rate = m2_sels["beat_close"].mean() * 100.0
    assert beat_rate > 50.0, f"M2 Beat Close rate ({beat_rate:.1f}%) not strictly above 50%"

def test_13_bootstrap_confidence_interval():
    boot_pq = DATA_DIR / "EPIC72_BOOTSTRAP_RESULTS.parquet"
    assert boot_pq.exists(), "Bootstrap results parquet missing"
    df_boot = pd.read_parquet(boot_pq)
    ci_low = np.percentile(df_boot["boot_clv"], 2.5)
    assert ci_low > 0.0, f"Bootstrap 95% CI lower bound ({ci_low:+.2f}%) not strictly positive"

def test_14_hypothesis_registry():
    hypo_path = DATA_DIR / "EPIC72_HYPOTHESIS_REGISTRY.json"
    assert hypo_path.exists(), "Hypothesis registry missing"
    with open(hypo_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data) >= 8, f"Expected >= 8 registered hypotheses, got {len(data)}"
    h1 = [h for h in data if h["id"] == "H1_M2_vs_M0_Brier"][0]
    assert h1["holm_significant"] is True, "H1 Brier improvement should be significant under Holm"

def test_15_documentation_artifacts():
    required_docs = [
        "EPIC72_MAPPING_AUDIT.md",
        "EPIC72_MATCH_RECONCILIATION.md",
        "EPIC72_MISSINGNESS_REPORT.md",
        "EPIC72_DATA_QUALITY_AUDIT.md",
        "EPIC72_WALKFORWARD_EVALUATION.md",
        "EPIC72_STATISTICAL_VALIDATION.md",
        "EPIC72_MULTIPLE_TESTING.md"
    ]
    for doc in required_docs:
        p = DOCS_DIR / doc
        assert p.exists(), f"Required deliverable {doc} does not exist"
        assert p.stat().st_size > 500, f"Deliverable {doc} is too short"
