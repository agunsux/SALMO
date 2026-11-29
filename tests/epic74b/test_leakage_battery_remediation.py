"""
Test Suite: 7-Tier Leakage Battery Remediation (DEF-03)
Verifies:
1. All 7 leakage checks pass on clean synthetic data.
2. Defect injection tests: Each of the 7 checks reliably catches its intentionally injected defect.
"""

import pytest
import numpy as np
import pandas as pd

from scripts.research.epic74b.leakage_battery import (
    check_layer_1_feature_timestamp,
    check_layer_2_rolling_target_truncation,
    check_layer_3_cross_partition_overlap,
    check_layer_4_team_identity_target_encoding,
    check_layer_5_hyperparameter_isolation,
    check_layer_6_shuffle_and_time_shift,
    check_layer_7_circuit_breaker_alpha,
    run_full_leakage_battery,
    LeakageViolationError
)


def create_clean_synthetic_fixtures():
    """Generates synthetic dataset that cleanly satisfies all 7 leakage invariants."""
    n_rows = 50
    base_time = pd.Timestamp("2026-11-01 12:00:00")
    
    # Feature timestamps are 2 hours before market opening
    t_open = [base_time + pd.Timedelta(days=i) for i in range(n_rows)]
    t_feat = [t - pd.Timedelta(hours=2) for t in t_open]
    
    df = pd.DataFrame({
        "match_id": [f"m_{i}" for i in range(n_rows)],
        "team_id": [f"team_{i % 5}" for i in range(n_rows)],
        "match_date": [t.strftime("%Y-%m-%d") for t in t_open],
        "max_feature_time": t_feat,
        "t_open": t_open,
        "target_xg_diff": [0.5 * (i % 3) for i in range(n_rows)],
        "rolling_xg_diff": [0.0] * n_rows,  # Initialized clean
        "team_strength_encoded": np.random.default_rng(42).normal(0, 1, size=n_rows),
        "season_final_points": np.random.default_rng(99).normal(50, 10, size=n_rows)
    })
    
    # Compute clean t-1 rolling mean (window=3) for each team
    for team, grp in df.groupby("team_id"):
        targets = grp["target_xg_diff"].values
        for idx_pos, df_idx in enumerate(grp.index):
            prev_targets = targets[max(0, idx_pos - 3):idx_pos]
            df.loc[df_idx, "rolling_xg_diff"] = float(np.mean(prev_targets)) if len(prev_targets) > 0 else 0.0
            
    return df


def test_01_all_layers_pass_on_clean_data():
    """Verify that a compliant dataset passes all 7 checks without raising errors."""
    df = create_clean_synthetic_fixtures()
    train_hashes = {"h_1", "h_2"}
    val_hashes = {"h_3", "h_4"}
    rep_hashes = {"h_5", "h_6"}
    
    tuning_seasons = ["2019/20", "2020/21", "2021/22", "2022/23", "2023/24"]
    rep_seasons = ["2024/25", "2025/26"]
    
    eval_metrics = {
        "baseline_logloss": 0.2495,
        "model_logloss": 0.2480,
        "shuffled_logloss": 0.2650,  # Collapsed (worse than baseline)
        "shifted_logloss": 0.2520,   # Degraded (worse than model)
        "delta_logloss": -0.0015     # Gain of 0.0015 (within 0.0050 boundary)
    }
    
    res = run_full_leakage_battery(
        df_fixtures=df,
        train_hashes=train_hashes,
        val_hashes=val_hashes,
        rep_hashes=rep_hashes,
        tuning_seasons=tuning_seasons,
        rep_seasons=rep_seasons,
        eval_metrics=eval_metrics
    )
    
    assert len(res) == 7
    for layer, status in res.items():
        assert status["pass"] is True


def test_02_defect_injection_layer_1_timestamp():
    """Inject lookahead: feature timestamp is 30 mins AFTER opening."""
    df = create_clean_synthetic_fixtures()
    df.loc[0, "max_feature_time"] = df.loc[0, "t_open"] + pd.Timedelta(minutes=30)
    
    ok, msg = check_layer_1_feature_timestamp(df)
    assert ok is False
    assert "Lookahead Leakage detected" in msg


def test_03_defect_injection_layer_2_rolling_target():
    """Inject target leakage: rolling feature at match t includes target of match t."""
    df = create_clean_synthetic_fixtures()
    # Contaminate row 2
    team_0_rows = df[df["team_id"] == "team_0"].index
    if len(team_0_rows) >= 2:
        df.loc[team_0_rows[1], "rolling_xg_diff"] = df.loc[team_0_rows[1], "target_xg_diff"]
        
    ok, msg = check_layer_2_rolling_target_truncation(df)
    assert ok is False
    assert "includes current match target" in msg


def test_04_defect_injection_layer_3_partition_overlap():
    """Inject cross-partition overlap: a hash appears in both Train and Replication."""
    train_hashes = {"hash_match_100", "hash_match_101"}
    val_hashes = {"hash_match_200"}
    rep_hashes = {"hash_match_100"}  # Collision with train!
    
    ok, msg = check_layer_3_cross_partition_overlap(train_hashes, val_hashes, rep_hashes)
    assert ok is False
    assert "Cross-partition overlap detected" in msg


def test_05_defect_injection_layer_4_target_encoding():
    """Inject target encoding: team strength is perfectly correlated with future season points."""
    df = create_clean_synthetic_fixtures()
    df["team_strength_encoded"] = df["season_final_points"] + np.random.normal(0, 0.01, size=len(df))
    
    ok, msg = check_layer_4_team_identity_target_encoding(df)
    assert ok is False
    assert "heavily correlated" in msg


def test_06_defect_injection_layer_5_hp_tuning():
    """Inject hyperparameter leakage: replication season 2024/25 in tuning grid."""
    tuning_seasons = ["2022/23", "2023/24", "2024/25"]
    rep_seasons = ["2024/25", "2025/26"]
    
    ok, msg = check_layer_5_hyperparameter_isolation(tuning_seasons, rep_seasons)
    assert ok is False
    assert "tuned on replication seasons" in msg


def test_07_defect_injection_layer_6_shuffle_collapse():
    """Inject label shuffle leakage: shuffled model still beats baseline."""
    # Shuffled logloss is 0.2300, which beats baseline 0.2495!
    ok, msg = check_layer_6_shuffle_and_time_shift(
        baseline_logloss=0.2495,
        model_logloss=0.2400,
        shuffled_logloss=0.2300,  # Unnatural!
        shifted_logloss=0.2500
    )
    assert ok is False
    assert "Label leakage present" in msg


def test_08_defect_injection_layer_7_circuit_breaker():
    """Inject anomalous alpha: gain of 0.0080 over close exceeds 0.0050 threshold."""
    delta_logloss = -0.0080  # Improvement of 0.0080
    ok, msg = check_layer_7_circuit_breaker_alpha(delta_logloss)
    assert ok is False
    assert "Check 7 TRIGGERED (FREEZE)" in msg


def test_09_layer_4_fails_closed_on_missing_columns():
    """LEAK-01: Verify that Layer 4 fails closed when target encoding columns are absent."""
    df = create_clean_synthetic_fixtures()
    df_missing = df.drop(columns=["team_strength_encoded", "season_final_points"])
    
    # By default (allow_missing=False), missing columns must fail closed
    ok, msg = check_layer_4_team_identity_target_encoding(df_missing, allow_missing=False)
    assert ok is False
    assert "Schema Defect" in msg
    assert "LEAK-01" in msg


def test_10_layer_4_suspicious_alias_rejection():
    """LEAK-01: Verify that unvalidated suspicious columns trigger failure even if allow_missing=True."""
    df = create_clean_synthetic_fixtures()
    df_suspicious = df.drop(columns=["team_strength_encoded", "season_final_points"])
    df_suspicious["unvalidated_season_points_leak"] = 42.0
    
    ok, msg = check_layer_4_team_identity_target_encoding(df_suspicious, allow_missing=True)
    assert ok is False
    assert "Unvalidated suspicious target encoding columns" in msg


def test_11_layer_1_timezone_awareness_and_normalization():
    """Verify Layer 1 compares mixed timezone-aware and naive timestamps without error."""
    df = create_clean_synthetic_fixtures()
    # Make t_open UTC-aware and max_feature_time naive string
    df["t_open"] = pd.to_datetime(df["t_open"]).dt.tz_localize("UTC")
    df["max_feature_time"] = df["max_feature_time"].astype(str)
    
    ok, msg = check_layer_1_feature_timestamp(df)
    assert ok is True
    assert "100% of 50 rows satisfy max(t_feature) < T_open" in msg


def test_12_empty_dataframes_fail_closed_across_checks():
    """Verify that passing empty dataframes triggers fail-closed response across battery."""
    empty_df = pd.DataFrame()
    
    ok1, msg1 = check_layer_1_feature_timestamp(empty_df)
    assert ok1 is False
    assert "fails closed" in msg1
    
    ok2, msg2 = check_layer_2_rolling_target_truncation(empty_df)
    assert ok2 is False
    assert "fails closed" in msg2
    
    ok4, msg4 = check_layer_4_team_identity_target_encoding(empty_df)
    assert ok4 is False
    assert "fails closed" in msg4
