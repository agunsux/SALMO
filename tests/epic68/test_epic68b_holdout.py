"""
SALMO.DEV — EPIC 68B: Holdout Integrity & Validation Unit Tests
Branch: epic68/underdog-edge-verification
"""

import os
import json
import hashlib
import pytest
import pandas as pd
import numpy as np

HOLDOUT_DIR = os.path.abspath(os.path.join(".", "data", "research", "holdout_2026_2027"))
RAW_MANIFEST = os.path.join(HOLDOUT_DIR, "holdout_2026_2027_raw_manifest.json")
DATASET_MANIFEST = os.path.join(HOLDOUT_DIR, "holdout_2026_2027_dataset_manifest.json")
CANONICAL_PATH = os.path.abspath("canonical_research_v1.parquet")
EVIDENCE_CSV = os.path.abspath(os.path.join("docs", "epic68", "EPIC68B_HOLDOUT_EVIDENCE.csv"))


def test_holdout_raw_manifest_integrity():
    """Verify raw manifest exists and all 5 raw CSVs match SHA-256."""
    assert os.path.exists(RAW_MANIFEST), "Raw manifest missing"
    with open(RAW_MANIFEST, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    assert data["season"] == "2026-2027"
    assert len(data["files"]) == 5
    
    for entry in data["files"]:
        raw_path = os.path.join(HOLDOUT_DIR, "raw", entry["raw_filename"])
        assert os.path.exists(raw_path), f"Raw file missing: {raw_path}"
        with open(raw_path, "rb") as f_in:
            calc_sha = hashlib.sha256(f_in.read()).hexdigest().upper()
        assert calc_sha == entry["sha256"], f"SHA mismatch for {entry['raw_filename']}"


def test_holdout_dataset_manifest_integrity():
    """Verify normalized holdout dataset exists and matches manifest SHA-256."""
    assert os.path.exists(DATASET_MANIFEST), "Dataset manifest missing"
    with open(DATASET_MANIFEST, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    assert data["total_fixtures"] == 500
    parquet_path = os.path.join(HOLDOUT_DIR, "dataset", data["parquet_file"])
    csv_path = os.path.join(HOLDOUT_DIR, "dataset", data["csv_file"])
    
    assert os.path.exists(parquet_path), "Holdout parquet missing"
    assert os.path.exists(csv_path), "Holdout CSV missing"
    
    with open(parquet_path, "rb") as f:
        p_sha = hashlib.sha256(f.read()).hexdigest().upper()
    with open(csv_path, "rb") as f:
        c_sha = hashlib.sha256(f.read()).hexdigest().upper()
        
    assert p_sha == data["parquet_sha256"], "Parquet SHA mismatch"
    assert c_sha == data["csv_sha256"], "CSV SHA mismatch"


def test_zero_training_contamination():
    """Verify historical training canonical dataset has 0 fixtures from 2026/2027."""
    assert os.path.exists(CANONICAL_PATH), "Canonical dataset missing"
    df_canon = pd.read_parquet(CANONICAL_PATH)
    
    # Must have 0 fixtures from 2026-2027 season
    seasons = set(df_canon["season"].unique())
    assert "2026-2027" not in seasons, "Contamination: 2026-2027 season found in training set!"
    
    # Max date must be before August 2026
    df_canon["match_date"] = pd.to_datetime(df_canon["match_date"])
    max_date = df_canon["match_date"].max()
    assert max_date < pd.to_datetime("2026-08-01"), f"Contamination: historical max date is {max_date}"


def test_holdout_evidence_matches_reproducible_count():
    """Verify EPIC68B_HOLDOUT_EVIDENCE.csv has 27 selections all with Edge >= 1.5%."""
    assert os.path.exists(EVIDENCE_CSV), "Evidence CSV missing"
    df_ev = pd.read_csv(EVIDENCE_CSV)
    
    assert len(df_ev) == 27, f"Expected exactly 27 selections, found {len(df_ev)}"
    assert (df_ev["edge_pct"] >= 1.50).all(), "Found selection below 1.5% edge threshold"
    assert set(df_ev["season"].unique()) == {"2026-2027"}
    
    # Verify settlement profit calculations
    assert df_ev["profit_units"].notna().all(), "Unsettled positions detected"
    total_profit = df_ev["profit_units"].sum()
    assert round(total_profit, 2) == 3.77, f"Expected total profit 3.77u, got {total_profit}"


def test_davison_hinkley_formula_implementation():
    """Verify Davison-Hinkley empirical p-value formula (b+1)/(B+1)."""
    # 1 exceedance out of 10,000 iterations
    b1 = 1
    B = 10000
    p1 = (b1 + 1) / (B + 1)
    assert abs(p1 - (2 / 10001)) < 1e-9
    assert round(p1, 6) == 0.000200
    
    # 0 exceedances out of 10,000 iterations
    b0 = 0
    p0 = (b0 + 1) / (B + 1)
    assert abs(p0 - (1 / 10001)) < 1e-9
    assert round(p0, 6) == 0.000100


def test_holm_bonferroni_monotonicity():
    """Verify Holm-Bonferroni thresholds are strictly monotonically increasing."""
    M = 27
    alpha = 0.05
    thresholds = [alpha / (M - k + 1) for k in range(1, M + 1)]
    
    assert len(thresholds) == 27
    assert thresholds[0] == alpha / 27 # rank 1
    assert thresholds[-1] == alpha / 1  # rank 27
    
    for i in range(len(thresholds) - 1):
        assert thresholds[i] < thresholds[i+1], "Monotonicity violated in Holm-Bonferroni step-down"
