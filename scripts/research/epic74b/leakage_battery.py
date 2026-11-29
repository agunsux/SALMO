"""
SALMO.DEV — EPIC 74B: 7-Tier Leakage Defense Battery
Remediates DEF-03: Fully executable leakage validation checks with synthetic defect injection.

Covers all 7 pre-registered layers from PREREG v1.1.1 Section 5:
1. Feature Timestamp Invariant: max(t_feature) < T_open for 100% of rows.
2. Rolling-Window Target Truncation: All rolling form/xG features strictly truncate at match t-1.
3. Cross-Partition Overlap Isolation: Zero match ID or date+teams hash collision across partitions.
4. Team Identity Leakage Invariant: Categorical team features do not encode future season totals.
5. Hyperparameter Isolation: Tuning grids strictly executed on Train/Val; never on Replication.
6. Shuffle-Label & Time-Shift Placebos: Performance collapses under label permutation and degraded by t+1 shift.
7. Circuit Breaker on Anomalous Alpha: Freezes execution if delta_LogScore exceeds 0.0050.
"""

from typing import List, Dict, Any, Tuple
import numpy as np
import pandas as pd


class LeakageViolationError(Exception):
    """Raised when an automated leakage check fails."""
    pass


def check_layer_1_feature_timestamp(
    df: pd.DataFrame,
    feat_time_col: str = "max_feature_time",
    open_time_col: str = "t_open"
) -> Tuple[bool, str]:
    """
    Check 1: Ensures feature timestamps strictly precede market opening timestamps.
    Invariant: max(t_feature) < T_open for 100% of rows.
    Fails closed on missing columns, empty dataframes, or invalid timestamps.
    """
    if len(df) == 0:
        return False, "Check 1 FAILED: Empty dataframe provided. Battery fails closed."
        
    if feat_time_col not in df.columns or open_time_col not in df.columns:
        return False, f"Check 1 FAILED (Schema Defect): Missing required timestamp columns: {feat_time_col}, {open_time_col}."
        
    try:
        t_feat = pd.to_datetime(df[feat_time_col], utc=True)
        t_open = pd.to_datetime(df[open_time_col], utc=True)
    except Exception as e:
        return False, f"Check 1 FAILED (Parse Error): Timestamp parsing error: {e}."
        
    if t_feat.isna().any() or t_open.isna().any():
        return False, "Check 1 FAILED: NaN values detected in timestamp columns."
    
    violations = (t_feat >= t_open)
    n_viol = int(violations.sum())
    
    if n_viol > 0:
        return False, f"Check 1 FAILED: {n_viol}/{len(df)} rows have t_feature >= T_open (Lookahead Leakage detected)."
    return True, f"Check 1 PASSED: 100% of {len(df)} rows satisfy max(t_feature) < T_open."


def check_layer_2_rolling_target_truncation(
    df_matches: pd.DataFrame,
    rolling_col: str = "rolling_xg_diff",
    target_col: str = "target_xg_diff",
    team_col: str = "team_id",
    date_col: str = "match_date",
    window_size: int = 3
) -> Tuple[bool, str]:
    """
    Check 2: Verifies rolling stats at match t strictly exclude the target outcome of match t.
    Fails closed on missing columns, empty data, or window boundary discrepancies.
    """
    if len(df_matches) == 0:
        return False, "Check 2 FAILED: Empty dataframe provided. Battery fails closed."
        
    for col in [rolling_col, target_col, team_col, date_col]:
        if col not in df_matches.columns:
            return False, f"Check 2 FAILED (Schema Defect): Required column '{col}' missing. Battery fails closed."
            
    df_sorted = df_matches.sort_values([team_col, date_col]).copy()
    
    for team, grp in df_sorted.groupby(team_col):
        targets = grp[target_col].values
        rollings = grp[rolling_col].values
        
        for i in range(len(grp)):
            prev_window = targets[max(0, i - window_size):i]
            expected_clean = float(np.mean(prev_window)) if len(prev_window) > 0 else 0.0
            
            # Check if rolling feature deviates from clean t-1 expectation
            if abs(rollings[i] - expected_clean) > 1e-4:
                curr_window = targets[max(0, i - window_size + 1):i + 1]
                leaked_val = float(np.mean(curr_window))
                if abs(rollings[i] - leaked_val) < 1e-4 or abs(rollings[i] - targets[i]) < 1e-4:
                    return False, f"Check 2 FAILED: Team {team} row {i} includes current match target in rolling feature."
                else:
                    return False, f"Check 2 FAILED: Team {team} row {i} rolling feature deviates from clean t-1 mean."
                
    return True, "Check 2 PASSED: Strict t-1 rolling target truncation confirmed across all teams."


def check_layer_3_cross_partition_overlap(
    train_hashes: set,
    val_hashes: set,
    rep_hashes: set
) -> Tuple[bool, str]:
    """
    Check 3: Verifies zero fixture hash overlap between partitions.
    Fails closed if hash sets are empty or overlap.
    """
    if not train_hashes or not val_hashes or not rep_hashes:
        return False, "Check 3 FAILED: One or more partition hash sets are empty. Battery fails closed."
        
    train_val = train_hashes.intersection(val_hashes)
    train_rep = train_hashes.intersection(rep_hashes)
    val_rep = val_hashes.intersection(rep_hashes)
    
    if train_val or train_rep or val_rep:
        total_overlap = len(train_val) + len(train_rep) + len(val_rep)
        return False, f"Check 3 FAILED: Cross-partition overlap detected ({total_overlap} colliding hashes)."
    return True, "Check 3 PASSED: Zero cross-partition fixture hash overlap."


def check_layer_4_team_identity_target_encoding(
    df: pd.DataFrame,
    encoded_col: str = "team_strength_encoded",
    season_pts_col: str = "season_final_points",
    allow_missing: bool = False
) -> Tuple[bool, str]:
    """
    Check 4: Verifies categorical team features do not encode end-of-season outcomes.
    Fails closed if expected columns are missing (LEAK-01) unless explicitly permitted
    and zero suspicious target encoding aliases are detected.
    """
    if len(df) == 0:
        return False, "Check 4 FAILED: Empty dataframe provided. Battery fails closed."

    has_encoded = encoded_col in df.columns
    has_season_pts = season_pts_col in df.columns

    if not has_encoded or not has_season_pts:
        if not allow_missing:
            missing = []
            if not has_encoded: missing.append(encoded_col)
            if not has_season_pts: missing.append(season_pts_col)
            return False, f"Check 4 FAILED (Schema Defect): Required target encoding verification columns missing: {missing}. Battery fails closed (LEAK-01)."
        
        # When allow_missing is True, scan for unvalidated suspicious target encoding aliases
        suspicious_aliases = [
            col for col in df.columns
            if any(k in col.lower() for k in ["target_enc", "target_mean", "season_points", "final_points", "future_pts", "leak"])
        ]
        if suspicious_aliases:
            return False, f"Check 4 FAILED: Unvalidated suspicious target encoding columns detected in dataset: {suspicious_aliases}. Battery fails closed."
            
        return True, "Check 4 PASSED: No categorical target encoding columns present and zero unvalidated aliases found."

    if len(df) < 5:
        return False, "Check 4 FAILED: Insufficient rows for correlation estimation."

    corr = float(np.corrcoef(df[encoded_col], df[season_pts_col])[0, 1])
    if abs(corr) > 0.95:
        return False, f"Check 4 FAILED: team_strength_encoded is heavily correlated ({corr:.4f}) with future season points."
    return True, f"Check 4 PASSED: No target-encoding leakage detected (correlation {corr:.4f} <= 0.95)."


def check_layer_5_hyperparameter_isolation(
    tuning_partition_seasons: List[str],
    rep_partition_seasons: List[str]
) -> Tuple[bool, str]:
    """
    Check 5: Asserts that hyperparameter optimization grids strictly exclude replication seasons.
    Fails closed on empty lists or seasonal overlaps.
    """
    if not tuning_partition_seasons or not rep_partition_seasons:
        return False, "Check 5 FAILED: Partition season lists cannot be empty. Battery fails closed."
        
    forbidden_overlap = set(tuning_partition_seasons).intersection(set(rep_partition_seasons))
    if forbidden_overlap:
        return False, f"Check 5 FAILED: Hyperparameters were tuned on replication seasons: {forbidden_overlap}"
    return True, "Check 5 PASSED: Hyperparameter optimization completely isolated to historical/validation partitions."


def check_layer_6_shuffle_and_time_shift(
    baseline_logloss: float,
    model_logloss: float,
    shuffled_logloss: float,
    shifted_logloss: float
) -> Tuple[bool, str]:
    """
    Check 6:
    - Shuffled labels MUST collapse model performance to baseline or worse.
    - Shifting features forward by +1 day MUST degrade performance.
    Fails closed on NaN metrics.
    """
    if any(np.isnan([baseline_logloss, model_logloss, shuffled_logloss, shifted_logloss])):
        return False, "Check 6 FAILED: Evaluation metrics contain NaN values."
        
    # 1. Shuffled performance must be worse than or equal to baseline market loss
    if shuffled_logloss < baseline_logloss - 1e-4:
        return False, f"Check 6 FAILED: Shuffled-label model beats market baseline ({shuffled_logloss:.6f} < {baseline_logloss:.6f}). Label leakage present!"
        
    # 2. Time-shifted feature (+1 match) must perform worse than unshifted model
    if shifted_logloss < model_logloss - 1e-4:
        return False, f"Check 6 FAILED: Features shifted +1 day improved performance ({shifted_logloss:.6f} < {model_logloss:.6f}). Lookahead artifact present!"
        
    return True, "Check 6 PASSED: Model collapses on shuffled labels and degrades under time-shift."


def check_layer_7_circuit_breaker_alpha(
    delta_logloss: float,
    max_tolerated_alpha: float = 0.0050
) -> Tuple[bool, str]:
    """
    Check 7: Circuit breaker on anomalous alpha.
    Any LogScore improvement over closing Pinnacle exceeding 0.0050 triggers an immediate freeze.
    Fails closed on NaN or anomalous values.
    """
    if np.isnan(delta_logloss):
        return False, "Check 7 FAILED: delta_logloss is NaN."
        
    # Remember: delta_logloss = model_loss - market_loss. Lower is better.
    # An improvement of 0.0050 corresponds to delta_logloss < -0.0050.
    if delta_logloss < -max_tolerated_alpha:
        return False, f"Check 7 TRIGGERED (FREEZE): Reported alpha delta={delta_logloss:.6f} exceeds safety threshold -{max_tolerated_alpha:.6f}. Forensic audit required!"
    return True, f"Check 7 PASSED: Reported alpha delta={delta_logloss:.6f} within credible bound (-{max_tolerated_alpha:.6f})."


def run_full_leakage_battery(
    df_fixtures: pd.DataFrame,
    train_hashes: set,
    val_hashes: set,
    rep_hashes: set,
    tuning_seasons: List[str],
    rep_seasons: List[str],
    eval_metrics: Dict[str, float],
    allow_missing_target_encoding: bool = False
) -> Dict[str, Any]:
    """
    Runs all 7 checks in sequence. Raises LeakageViolationError on any failure.
    Fails closed across all layers.
    """
    results = {}
    
    # 1. Timestamp check
    ok, msg = check_layer_1_feature_timestamp(df_fixtures)
    results["layer_1_timestamp"] = {"pass": ok, "message": msg}
    if not ok: raise LeakageViolationError(msg)
    
    # 2. Rolling target truncation
    ok, msg = check_layer_2_rolling_target_truncation(df_fixtures)
    results["layer_2_rolling_target"] = {"pass": ok, "message": msg}
    if not ok: raise LeakageViolationError(msg)
    
    # 3. Partition overlap
    ok, msg = check_layer_3_cross_partition_overlap(train_hashes, val_hashes, rep_hashes)
    results["layer_3_partition_overlap"] = {"pass": ok, "message": msg}
    if not ok: raise LeakageViolationError(msg)
    
    # 4. Target encoding (Fails closed on missing columns unless explicitly permitted)
    ok, msg = check_layer_4_team_identity_target_encoding(df_fixtures, allow_missing=allow_missing_target_encoding)
    results["layer_4_target_encoding"] = {"pass": ok, "message": msg}
    if not ok: raise LeakageViolationError(msg)
    
    # 5. Hyperparameter isolation
    ok, msg = check_layer_5_hyperparameter_isolation(tuning_seasons, rep_seasons)
    results["layer_5_hp_isolation"] = {"pass": ok, "message": msg}
    if not ok: raise LeakageViolationError(msg)
    
    # 6. Shuffle & time-shift
    ok, msg = check_layer_6_shuffle_and_time_shift(
        baseline_logloss=eval_metrics["baseline_logloss"],
        model_logloss=eval_metrics["model_logloss"],
        shuffled_logloss=eval_metrics["shuffled_logloss"],
        shifted_logloss=eval_metrics["shifted_logloss"]
    )
    results["layer_6_shuffle_placebo"] = {"pass": ok, "message": msg}
    if not ok: raise LeakageViolationError(msg)
    
    # 7. Circuit breaker
    ok, msg = check_layer_7_circuit_breaker_alpha(eval_metrics["delta_logloss"])
    results["layer_7_circuit_breaker"] = {"pass": ok, "message": msg}
    if not ok: raise LeakageViolationError(msg)
    
    return results
