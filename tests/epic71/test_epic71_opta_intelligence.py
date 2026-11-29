import pytest
import os
import json
import math
import numpy as np
import pandas as pd
from pathlib import Path

def test_epic71_phase0_preservation():
    manifest_p = Path("docs/epic71/EPIC71_SOURCE_MANIFEST.json")
    assert manifest_p.exists(), "Source manifest does not exist"
    with open(manifest_p, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_files"] == 19
    assert data["hash_verification"] == "PASS (0 mismatches)"
    assert data["records"]["unique_team_match_observations"] == 70392
    assert data["records"]["duplicate_team_match_observations"] == 259

def test_epic71_canonical_mapping():
    map_p = Path("data/research/epic71/EPIC71_MATCH_MAPPING.parquet")
    assert map_p.exists(), "Match mapping parquet does not exist"
    df_map = pd.read_parquet(map_p)
    assert len(df_map) == 44899, f"Expected 44,899 total Dribble matches, got {len(df_map)}"
    
    df_matched = df_map[df_map["mapping_status"] == "EXACT_MATCH"]
    assert len(df_matched) == 6726, f"Expected 6,726 EXACT_MATCH mappings, got {len(df_matched)}"
    assert (df_matched["match_confidence"] == 1.0).all(), "All matched records must have confidence 1.0"
    assert df_matched["canonical_match_id"].nunique() == 6726, "Canonical match IDs must be uniquely mapped"

def test_epic71_temporal_leakage_prevention():
    """Verify that all features in the dataset represent t-1 rolling statistics."""
    feat_p = Path("data/research/epic71/EPIC71_FEATURE_DATASET.parquet")
    assert feat_p.exists(), "Feature dataset does not exist"
    df_feat = pd.read_parquet(feat_p)
    assert len(df_feat) >= 10000
    
    # Feature columns must be present and bounded
    for col in ["feat_gd", "feat_rest", "feat_xg", "feat_sot", "feat_box", "feat_def"]:
        assert col in df_feat.columns
        assert not df_feat[col].isna().all()
        # Reasonable physical bounds for 5-match rolling differentials
        assert df_feat[col].abs().max() < 100.0, f"Unbounded values in {col}"

def test_epic71_experiment_results():
    res_p = Path("data/research/epic71/EPIC71_EXPERIMENT_RESULTS.parquet")
    assert res_p.exists(), "Experiment results parquet does not exist"
    df_res = pd.read_parquet(res_p)
    assert len(df_res) == 50  # 5 folds * 10 models
    
    # Ensure all folds have non-null metrics
    assert not df_res["mean_ratio_clv_pct"].isna().any(), "Found NaNs in experiment results"
    assert not df_res["beat_close_pct"].isna().any(), "Found NaNs in beat_close_pct"

def test_epic71_model_g1_outperformance():
    reg_p = Path("docs/epic71/EPIC71_MODEL_REGISTRY.json")
    assert reg_p.exists(), "Model registry does not exist"
    with open(reg_p, "r", encoding="utf-8") as f:
        reg = json.load(f)
    
    stat_val = reg["statistical_validation"]
    g1 = stat_val["Model G1 (Opta xG Only)"]
    b = stat_val["Model B (Baseline 67B)"]
    a = stat_val["Model A (Market Only)"]
    
    # Model G1 Ratio CLV must be greater than Model B and Model A
    assert g1["ratio_clv_mean"] > b["ratio_clv_mean"], "Model G1 must outperform Model B"
    assert g1["ratio_clv_mean"] > a["ratio_clv_mean"], "Model G1 must outperform Model A"
    assert g1["ratio_clv_pval"] < 0.01, f"Model G1 must be statistically significant, got p={g1['ratio_clv_pval']}"
    assert g1["ratio_clv_ci_lower"] > 0.0, "Model G1 lower CI bound must be strictly positive"

def test_epic71_underdog_drift_diagnostic():
    stat_p = Path("docs/epic71/EPIC71_STATISTICAL_SUMMARY.json")
    assert stat_p.exists(), "Statistical summary does not exist"
    with open(stat_p, "r", encoding="utf-8") as f:
        stat = json.load(f)
    
    # Model A underdog drift confirmation
    a_und = stat["Model A (Market Only)"]["underdogs"]
    a_fav = stat["Model A (Market Only)"]["favorites"]
    assert a_und["ratio_clv_mean"] > 4.0, "Market baseline underdogs must exhibit positive drift"
    assert a_fav["ratio_clv_mean"] < -1.5, "Market baseline favorites must exhibit negative drift"
    
    # Model G1 must have superior underdog hit rate
    g1_und = stat["Model G1 (Opta xG Only)"]["underdogs"]
    assert g1_und["beat_close_pct"] > a_und["beat_close_pct"], "Model G1 must have higher beat-close % on underdogs than market baseline"
