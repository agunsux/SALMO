import os
import json
import pytest
import pandas as pd
from pathlib import Path

def test_dribble360_manifest_presence_and_structure():
    doc_manifest = Path("docs/epic70/EPIC70_BACKUP_MANIFEST.json")
    data_manifest = Path("data/providers/dribble360/manifests/EPIC70_BACKUP_MANIFEST.json")
    
    assert doc_manifest.exists(), f"Missing {doc_manifest}"
    assert data_manifest.exists(), f"Missing {data_manifest}"
    
    with open(doc_manifest, "r", encoding="utf-8") as f:
        m = json.load(f)
        
    assert m["epic"] == "EPIC 70"
    assert m["total_files"] == 19
    assert m["ground_truth_entities"]["unique_matches"] == 44899
    assert m["ground_truth_entities"]["unique_teams"] == 8035
    assert m["ground_truth_entities"]["team_matches_records"] == 70651
    assert m["ground_truth_entities"]["opta_feature_fields_per_team_match"] == 303

def test_dribble360_normalized_parquet_integrity():
    base_dir = Path("data/providers/dribble360/normalized")
    
    # Matches
    m_path = base_dir / "matches_44899.parquet"
    assert m_path.exists()
    df_m = pd.read_parquet(m_path)
    assert len(df_m) == 44899
    assert "home_score" in df_m.columns
    assert "away_score" in df_m.columns
    
    # Teams
    t_path = base_dir / "teams_8035.parquet"
    assert t_path.exists()
    df_t = pd.read_parquet(t_path)
    assert len(df_t) == 8035
    assert "name" in df_t.columns
    
    # Team matches (303 fields)
    tm_path = base_dir / "team_matches_70651.parquet"
    assert tm_path.exists()
    df_tm = pd.read_parquet(tm_path)
    assert len(df_tm) == 70651
    assert len(df_tm.columns) == 303
    assert "total_scoring_att" in df_tm.columns
    assert "ontarget_scoring_att" in df_tm.columns

def test_dribble360_schemas_presence():
    schema_dir = Path("data/providers/dribble360/schemas")
    assert (schema_dir / "dribble_matches_schema.json").exists()
    assert (schema_dir / "dribble_teams_schema.json").exists()
    assert (schema_dir / "dribble_team_matches_303_fields_schema.json").exists()

def test_dribble360_independent_vault_mirror():
    vault_d = Path(r"D:\SALMO_Backups\dribble360_vault_20261118")
    assert vault_d.exists(), "Drive D: vault missing"
    assert (vault_d / "normalized" / "team_matches_70651.parquet").exists()
    assert (vault_d / "manifests" / "EPIC70_BACKUP_MANIFEST.json").exists()

def test_dribble360_offline_query_capability():
    tm_path = Path("data/providers/dribble360/normalized/team_matches_70651.parquet")
    df = pd.read_parquet(tm_path)
    
    # Check that Opta shots on target can be aggregated cleanly offline
    agg = df[df["ontarget_scoring_att"].notna()]["ontarget_scoring_att"].mean()
    assert agg > 0.0, "Expected positive average shots on target"

def test_handicaplab_independent_dataset_access():
    hl_norm = Path(r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\research\dribble360\normalized")
    assert hl_norm.exists(), "HandicapLab normalized directory missing"
    
    df_hl_tm = pd.read_parquet(hl_norm / "team_matches_70651.parquet")
    assert len(df_hl_tm) == 70651
    assert len(df_hl_tm.columns) == 303
    
    df_hl_m = pd.read_parquet(hl_norm / "matches_44899.parquet")
    assert len(df_hl_m) == 44899
    
    df_hl_t = pd.read_parquet(hl_norm / "teams_8035.parquet")
    assert len(df_hl_t) == 8035
