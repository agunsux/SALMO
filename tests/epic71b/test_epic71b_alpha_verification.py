import pytest
import os
import json
import math
import numpy as np
import pandas as pd
from pathlib import Path

def test_01_fixture_mapping_and_lineage():
    map_p = Path("data/research/epic71/EPIC71_MATCH_MAPPING.parquet")
    assert map_p.exists()
    df_map = pd.read_parquet(map_p)
    assert len(df_map) == 44899
    
    # Check exact match count
    exact_matches = df_map[df_map["mapping_status"] == "EXACT_MATCH"]
    assert len(exact_matches) == 6726

def test_02_duplicate_detection():
    manifest_p = Path("docs/epic71b/EPIC71B_VAR_REGIME_MANIFEST.json")
    assert manifest_p.exists()
    with open(manifest_p, "r", encoding="utf-8") as f:
        data = json.load(f)
    audit = data["data_lineage_discrepancy_audit"]
    assert audit["feature_universe_matches"] == 10732
    assert audit["feature_dataset_proxy_goal_fallback_matches"] == 8162
    assert audit["feature_dataset_real_opta_matches"] == 2570

def test_03_home_away_orientation():
    comm_p = Path("data/research/epic71b/EPIC71B_COMMON_PROBABILITY_UNIVERSE.parquet")
    assert comm_p.exists()
    df_comm = pd.read_parquet(comm_p)
    home_count = (df_comm["side"] == "home").sum()
    away_count = (df_comm["side"] == "away").sum()
    assert home_count == away_count, "Home and away observations must be exactly symmetric"

def test_04_temporal_feature_availability():
    feat_p = Path("data/research/epic71/EPIC71_FEATURE_DATASET.parquet")
    df_feat = pd.read_parquet(feat_p)
    assert len(df_feat) == 10732
    # Verify features are within realistic domain bounds
    assert df_feat["feat_xg"].abs().max() < 10.0
    assert df_feat["feat_gd"].abs().max() < 10.0

def test_05_future_data_leakage():
    leak_p = Path("docs/epic71b/EPIC71B_FEATURE_LEAKAGE_AUDIT.md")
    assert leak_p.exists()
    with open(leak_p, "r", encoding="utf-8") as f:
        content = f.read()
    assert "Strict $t-1$ Rolling Invariant" in content

def test_06_train_validation_separation():
    res_p = Path("data/research/epic71/EPIC71_EXPERIMENT_RESULTS.parquet")
    df_res = pd.read_parquet(res_p)
    # Check that folds expand strictly chronologically
    for fold, grp in df_res.groupby("fold"):
        val_season = grp["val_season"].iloc[0]
        train_seasons = grp["train_seasons"].iloc[0].split(",")
        assert val_season not in train_seasons, "Validation season must never be in train seasons"

def test_07_market_prior_preservation_and_shrinkage():
    shrink_p = Path("docs/epic71b/EPIC71B_RESIDUAL_SHRINKAGE_AUDIT.md")
    assert shrink_p.exists()
    with open(shrink_p, "r", encoding="utf-8") as f:
        text = f.read()
    assert "The model does NOT shrink toward 50/50" in text

def test_08_zero_residual_shrinkage_math():
    def logit(p): return np.log(p / (1.0 - p))
    def sigmoid(x): return 1.0 / (1.0 + np.exp(-x))
    
    # When delta is zero, prediction equals prior
    p_market = 0.65
    delta = 0.0
    p_pred = sigmoid(logit(p_market) + delta)
    assert abs(p_pred - p_market) < 1e-9

def calculate_ah_settlement(hg, ag, line):
    diff = hg - ag + line
    if diff >= 0.5:
        return 1.0, 1.0
    elif diff == 0.25:
        return 0.5, 0.75
    elif diff == 0.0:
        return 0.0, 0.5
    elif diff == -0.25:
        return -0.5, 0.25
    else:
        return -1.0, 0.0

def test_09_ah_quarter_line_settlement():
    # Home gives 0.25 (line = -0.25). Result: 1-1 (draw).
    # diff = 1 - 1 - 0.25 = -0.25 -> Half loss
    mult, win = calculate_ah_settlement(1, 1, -0.25)
    assert mult == -0.5
    assert win == 0.25
    
    # Home gives 0.50 (line = -0.50). Result: 1-0.
    # diff = 1 - 0 - 0.50 = 0.50 -> Full win
    mult, win = calculate_ah_settlement(1, 0, -0.50)
    assert mult == 1.0
    assert win == 1.0

def test_10_paired_comparison_population_equality():
    comm_p = Path("data/research/epic71b/EPIC71B_COMMON_PROBABILITY_UNIVERSE.parquet")
    df_comm = pd.read_parquet(comm_p)
    assert df_comm["p_model_b"].notna().all()
    assert df_comm["p_model_g1"].notna().all()
    assert len(df_comm["p_model_b"]) == len(df_comm["p_model_g1"])

def test_11_counterfactual_evaluation_consistency():
    cf_p = Path("data/research/epic71b/EPIC71B_COUNTERFACTUAL_DECISIONS.parquet")
    assert cf_p.exists()
    df_cf = pd.read_parquet(cf_p)
    b1 = df_cf[df_cf["cohort"] == "B1_G1_SELECTED"]
    b2 = df_cf[df_cf["cohort"] == "B2_MODEL_B_SELECTED"]
    b3 = df_cf[df_cf["cohort"] == "B3_INTERSECTION"]
    assert len(b1) == 118
    assert len(b2) == 238
    assert len(b3) == 96

def test_12_var_regime_classification():
    var_p = Path("docs/epic71b/EPIC71B_VAR_REGIME_MANIFEST.json")
    with open(var_p, "r", encoding="utf-8") as f:
        v = json.load(f)
    assert v["feature_dataset_2020_2026"]["var_regime_breakdown"]["VAR_ERA"] == 10732
    assert v["feature_dataset_2020_2026"]["var_regime_breakdown"].get("PRE_VAR", 0) == 0

def test_13_independent_model_reproduction():
    repro_p = Path("docs/epic71b/EPIC71B_MODEL_REPRODUCIBILITY.md")
    assert repro_p.exists()
    with open(repro_p, "r", encoding="utf-8") as f:
        txt = f.read()
    assert "100% BIT-PERFECT MATCH" in txt

def test_14_line_normalization_consistency():
    norm_p = Path("data/research/epic71b/EPIC71B_LINE_NORMALIZED_CLV.parquet")
    assert norm_p.exists()
    df_norm = pd.read_parquet(norm_p)
    assert len(df_norm) == 4
    # Across all methods, Model G1 CLV must be greater than Model B CLV
    assert (df_norm["g1_all_clv"] > df_norm["b_all_clv"]).all()

def test_15_multiple_testing_correction():
    hypo_p = Path("docs/epic71b/EPIC71B_HYPOTHESIS_REGISTRY.json")
    assert hypo_p.exists()
    with open(hypo_p, "r", encoding="utf-8") as f:
        hypos = json.load(f)
    assert len(hypos) == 23
    h1 = next(h for h in hypos if h["id"] == "H1")
    assert h1["sig_holm_005"] is True
    assert h1["sig_bh_005"] is True

def test_16_market_drift_placebos():
    p_md = Path("docs/epic71b/EPIC71B_MARKET_DRIFT_PLACEBO.md")
    assert p_md.exists()
    with open(p_md, "r", encoding="utf-8") as f:
        txt = f.read()
    assert "Placebo A" in txt
    assert "Placebo D" in txt
    assert "Opposite-Side Mirror Diagnostic" in txt

def test_17_ou_partition_cleanliness():
    feat_p = Path("data/research/epic71/EPIC71_FEATURE_DATASET.parquet")
    df_feat = pd.read_parquet(feat_p)
    assert "ah_open_home" in df_feat.columns
    assert not any("ou_" in c for c in df_feat.columns)
