import os
import json
import pytest
import pandas as pd
import numpy as np

def test_parquet_datasets_integrity():
    canonical_path = "canonical_research_v1.parquet"
    holdout_path = "data/research/holdout_2026_2027/dataset/holdout_2026_2027.parquet"
    
    assert os.path.exists(canonical_path), f"Missing {canonical_path}"
    assert os.path.exists(holdout_path), f"Missing {holdout_path}"
    
    df_canon = pd.read_parquet(canonical_path)
    assert len(df_canon) == 17352, f"Expected 17,352 rows in canonical, got {len(df_canon)}"
    assert len(df_canon.columns) == 50
    assert set(df_canon["league_id"].unique()) == {"ENG-PL", "ESP-LALIGA", "DEU-BUNDESLIGA", "ITA-SERIEA", "FRA-LIGUE1"}
    
    df_holdout = pd.read_parquet(holdout_path)
    assert len(df_holdout) == 500, f"Expected 500 rows in holdout, got {len(df_holdout)}"
    assert len(df_holdout.columns) == 48
    assert set(df_holdout["league_id"].unique()) == {"ENG-PL", "ESP-LALIGA", "DEU-BUNDESLIGA", "ITA-SERIEA", "FRA-LIGUE1"}

def test_holdout_evidence_ledger_reconciliation():
    evidence_path = "docs/epic68/EPIC68B_HOLDOUT_EVIDENCE.csv"
    holdout_path = "data/research/holdout_2026_2027/dataset/holdout_2026_2027.parquet"
    
    assert os.path.exists(evidence_path), f"Missing {evidence_path}"
    df_ev = pd.read_csv(evidence_path)
    df_holdout = pd.read_parquet(holdout_path)
    
    assert len(df_ev) == 27, f"Expected 27 evidence selections, got {len(df_ev)}"
    
    # Check linkage: all match_ids must be present in holdout
    holdout_match_ids = set(df_holdout["match_id"].unique())
    evidence_match_ids = set(df_ev["match_id"].unique())
    assert evidence_match_ids.issubset(holdout_match_ids), "Orphan match_ids found in evidence ledger!"
    
    # Check settlement completeness
    assert df_ev["profit_units"].notna().all(), "Unsettled profit found in evidence ledger"
    assert set(df_ev["outcome"].unique()).issubset({"WIN", "LOSS", "HALF_WIN", "HALF_LOSS", "PUSH"})
    
    total_profit = df_ev["profit_units"].sum()
    flat_roi = (total_profit / len(df_ev)) * 100.0
    assert round(total_profit, 2) == 3.77
    assert round(flat_roi, 2) == 13.94

def test_prediction_ledger_uniqueness_and_backlog():
    live_path = "data/verification/live_prediction_ledger.jsonl"
    all_leagues_path = "data/verification/all_leagues_research_ledger.jsonl"
    shadow_path = "data/research/fivedollar_shadow/shadow_prediction_ledger.jsonl"
    
    # Live ledger
    assert os.path.exists(live_path)
    with open(live_path, "r", encoding="utf-8") as f:
        live_rows = [json.loads(line) for line in f]
    assert len(live_rows) == 30
    live_ids = [r["predictionId"] for r in live_rows if "predictionId" in r]
    assert len(live_ids) == len(set(live_ids)), "Duplicate prediction IDs in live ledger"
    pending_live = sum(1 for r in live_rows if r.get("settlement") == "PENDING")
    assert pending_live == 18, f"Expected 18 pending in live ledger, got {pending_live}"
    
    # All leagues research ledger
    assert os.path.exists(all_leagues_path)
    with open(all_leagues_path, "r", encoding="utf-8") as f:
        all_leagues_rows = [json.loads(line) for line in f]
    assert len(all_leagues_rows) == 336
    all_ids = [r["predictionId"] for r in all_leagues_rows if "predictionId" in r]
    assert len(all_ids) == len(set(all_ids)), "Duplicate prediction IDs in all leagues ledger"
    pending_all = sum(1 for r in all_leagues_rows if r.get("settlement") == "PENDING")
    assert pending_all == 324, f"Expected 324 pending in all leagues ledger, got {pending_all}"
    
    # Shadow ledger
    assert os.path.exists(shadow_path)
    with open(shadow_path, "r", encoding="utf-8") as f:
        shadow_rows = [json.loads(line) for line in f]
    assert len(shadow_rows) == 633
    shadow_ids = [r["predictionId"] for r in shadow_rows if "predictionId" in r]
    assert len(shadow_ids) == len(set(shadow_ids)), "Duplicate prediction IDs in shadow ledger"
    settled_shadow = sum(1 for r in shadow_rows if r.get("settlementStatus") == "SETTLED")
    assert settled_shadow == 594, f"Expected 594 settled in shadow ledger, got {settled_shadow}"

def test_evidence_ledger_clv_metrics():
    evidence_path = "docs/epic68/EPIC68B_HOLDOUT_EVIDENCE.csv"
    df_ev = pd.read_csv(evidence_path)
    
    mean_ratio_clv = df_ev["clv_ratio_pct"].mean()
    mean_odds_clv = df_ev["clv_odds_pct"].mean()
    
    assert round(mean_ratio_clv, 2) == -0.14, f"Expected Ratio CLV -0.14%, got {mean_ratio_clv:.2f}%"
    assert round(mean_odds_clv, 2) == -9.63, f"Expected Odds CLV -9.63%, got {mean_odds_clv:.2f}%"
