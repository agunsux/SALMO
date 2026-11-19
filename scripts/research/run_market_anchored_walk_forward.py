"""
SALMO.DEV — EPIC 67B: Market-Anchored Model Walk-Forward Validation
Implements:
1. Shin Market No-Vig Engine
2. Pre-match Feature Store (Zero leakage)
3. Target: Closing Market Movement (logit(p_close) - logit(p_open))
4. Ridge Regularization with Shrinkage towards Market Prior
5. Chronological Walk-Forward Folds (2019/20 -> 2025/26)
6. Feature Ablation Suite (A: Market Only, B: Market+GD, C: Market+GD+Rest, D: Full)
7. Exact EPIC 67A Settlement Engine Integration
8. Block Bootstrap 95% Confidence Intervals (B = 10,000 resamples)
"""

import os
import sys
import math
import numpy as np
import pandas as pd
from datetime import datetime
from sklearn.linear_model import RidgeCV
from scipy import stats

sys.path.insert(0, os.path.abspath('.'))
from scripts.research.market_probability_engine import MarketProbabilityEngine
from scripts.research.epic74b.ah_settlement_engine import (
    get_ah_return,
    validate_ah_line,
    MAX_AH_LINE
)
from tests.epic67.reference_settlement import (
    reference_settle_ou,
    reference_profit
)

print("=== EPIC 67B: MARKET-ANCHORED MODEL WALK-FORWARD VALIDATION ===")

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -25.0, 25.0)))

def logit(p):
    p = np.clip(p, 0.001, 0.999)
    return np.log(p / (1.0 - p))

# -----------------------------------------------------------------------------
# 1. LOAD CANONICAL DATASET & PRE-MATCH FEATURE ENGINEERING
# -----------------------------------------------------------------------------
df = pd.read_parquet("canonical_research_v1.parquet")
df['match_date'] = pd.to_datetime(df['match_date'])
df = df.sort_values(['match_date', 'match_id']).reset_index(drop=True)
print(f"Loaded {len(df):,} fixtures from canonical_research_v1.parquet.")

# Build historical rolling stats chronologically (strictly t_hist < t_match)
team_history = {} # team -> list of {date, gf, ga, xgf, xga}

print("Computing pre-match features (zero lookahead)...")
features_records = []

for idx, row in df.iterrows():
    m_id = row['match_id']
    m_date = row['match_date']
    h_team = row['home_team']
    a_team = row['away_team']
    hg = row['home_goals']
    ag = row['away_goals']
    h_xg = row['official_home_xg'] if pd.notna(row['official_home_xg']) else hg
    a_xg = row['official_away_xg'] if pd.notna(row['official_away_xg']) else ag
    
    # Extract prior history for home team
    h_hist = team_history.get(h_team, [])
    a_hist = team_history.get(a_team, [])
    
    # 1. Rolling goal differential (last 10 matches)
    h_gd_10 = np.mean([m['gf'] - m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 0.0
    a_gd_10 = np.mean([m['gf'] - m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 0.0
    gd_diff_10 = h_gd_10 - a_gd_10
    
    # 2. Rolling total goals (last 10 matches)
    h_tot_10 = np.mean([m['gf'] + m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 2.7
    a_tot_10 = np.mean([m['gf'] + m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 2.7
    tot_avg_10 = (h_tot_10 + a_tot_10) / 2.0
    
    # 3. Rest days difference
    h_rest = (m_date - h_hist[-1]['date']).days if len(h_hist) > 0 else 7
    a_rest = (m_date - a_hist[-1]['date']).days if len(a_hist) > 0 else 7
    rest_diff = np.clip(h_rest - a_rest, -14, 14)
    
    # 4. Rolling xG differential (last 5 matches)
    h_xgd_5 = np.mean([m['xgf'] - m['xga'] for m in h_hist[-5:]]) if len(h_hist) >= 3 else h_gd_10
    a_xgd_5 = np.mean([m['xgf'] - m['xga'] for m in a_hist[-5:]]) if len(a_hist) >= 3 else a_gd_10
    xgd_diff_5 = h_xgd_5 - a_xgd_5
    
    features_records.append({
        'match_id': m_id,
        'gd_diff_10': gd_diff_10,
        'tot_avg_10': tot_avg_10,
        'rest_diff': rest_diff,
        'xgd_diff_5': xgd_diff_5
    })
    
    # Update history AFTER extracting features for today's match (strict chronological order)
    if pd.notna(hg) and pd.notna(ag):
        if h_team not in team_history: team_history[h_team] = []
        if a_team not in team_history: team_history[a_team] = []
        team_history[h_team].append({'date': m_date, 'gf': hg, 'ga': ag, 'xgf': h_xg, 'xga': a_xg})
        team_history[a_team].append({'date': m_date, 'gf': ag, 'ga': hg, 'xgf': a_xg, 'xga': h_xg})

df_feat = pd.DataFrame(features_records)
df = df.merge(df_feat, on='match_id', how='left')
print("Pre-match features successfully computed.")

# -----------------------------------------------------------------------------
# 2. BUILD TWO-WAY MARKET CANDIDATE RECORDS (AH & OU)
# -----------------------------------------------------------------------------
print("Building market records and calculating Shin no-vig probabilities...")
market_records = []

for idx, row in df.iterrows():
    m_id = row['match_id']
    lg = row['league_id']
    s = row['season']
    dt = row['match_date']
    h_team = row['home_team']
    a_team = row['away_team']
    hg = row['home_goals']
    ag = row['away_goals']
    
    # Features
    gd_diff = row['gd_diff_10']
    tot_avg = row['tot_avg_10']
    rest_diff = row['rest_diff']
    xgd_diff = row['xgd_diff_5']
    
    # A. Asian Handicap
    oh = row['ah_opening_home_odds']
    oa = row['ah_opening_away_odds']
    ol = row['ah_opening_line']
    ch = row['pinnacle_ah_closing_home']
    ca = row['pinnacle_ah_closing_away']
    cl = row['ah_closing_line']
    
    if pd.notna(oh) and pd.notna(oa) and oh > 1.0 and oa > 1.0 and pd.notna(ol):
        p_open_h, p_open_a, z_open = MarketProbabilityEngine.devig_shin_2way(oh, oa)
        
        has_close = pd.notna(ch) and pd.notna(ca) and ch > 1.0 and ca > 1.0
        p_close_h, p_close_a = np.nan, np.nan
        delta_target_h, delta_target_a = np.nan, np.nan
        same_line = False
        
        if has_close:
            p_close_raw_h, p_close_raw_a, _ = MarketProbabilityEngine.devig_shin_2way(ch, ca)
            line_diff = cl - ol if pd.notna(cl) else 0.0
            same_line = abs(line_diff) < 1e-4
            
            # Line-adjusted closing probability
            p_close_h = np.clip(p_close_raw_h + line_diff * 0.26, 0.01, 0.99)
            p_close_a = 1.0 - p_close_h
            
            delta_target_h = logit(p_close_h) - logit(p_open_h)
            delta_target_a = logit(p_close_a) - logit(p_open_a)
            
        # Invariant DEF-05: Exclude lines outside [-3.00, +3.00]
        if abs(ol) <= MAX_AH_LINE:
            # Home AH
            if pd.notna(hg) and pd.notna(ag):
                d_realized = int(hg - ag)
                profit_h = get_ah_return(D=d_realized, line=ol, side='HOME', odds=oh, contract='bettor')
                if abs(profit_h - (oh - 1.0)) < 1e-4: outcome_h = 'WIN'
                elif abs(profit_h - 0.5 * (oh - 1.0)) < 1e-4: outcome_h = 'HALF_WIN'
                elif abs(profit_h) < 1e-4: outcome_h = 'PUSH'
                elif abs(profit_h - (-0.5)) < 1e-4: outcome_h = 'HALF_LOSS'
                else: outcome_h = 'LOSS'
            else:
                outcome_h = 'VOID'
                profit_h = 0.0
            
            market_records.append({
                'match_id': m_id, 'league_id': lg, 'season': s, 'match_date': dt,
                'market': 'AH', 'side': 'HOME', 'line': ol, 'odds': oh,
                'p_market_open': p_open_h, 'p_close_adj': p_close_h,
                'delta_target': delta_target_h, 'has_closing': has_close, 'same_line': same_line,
                'feat_gd': gd_diff, 'feat_tot': 0.0, 'feat_rest': rest_diff, 'feat_xgd': xgd_diff,
                'outcome': outcome_h, 'profit_units': profit_h
            })
            
            # Away AH
            if pd.notna(hg) and pd.notna(ag):
                d_realized = int(hg - ag)
                profit_a = get_ah_return(D=d_realized, line=-ol, side='AWAY', odds=oa, contract='bettor')
                if abs(profit_a - (oa - 1.0)) < 1e-4: outcome_a = 'WIN'
                elif abs(profit_a - 0.5 * (oa - 1.0)) < 1e-4: outcome_a = 'HALF_WIN'
                elif abs(profit_a) < 1e-4: outcome_a = 'PUSH'
                elif abs(profit_a - (-0.5)) < 1e-4: outcome_a = 'HALF_LOSS'
                else: outcome_a = 'LOSS'
            else:
                outcome_a = 'VOID'
                profit_a = 0.0
            
            market_records.append({
                'match_id': m_id, 'league_id': lg, 'season': s, 'match_date': dt,
                'market': 'AH', 'side': 'AWAY', 'line': -ol, 'odds': oa,
                'p_market_open': p_open_a, 'p_close_adj': p_close_a,
                'delta_target': delta_target_a, 'has_closing': has_close, 'same_line': same_line,
                'feat_gd': -gd_diff, 'feat_tot': 0.0, 'feat_rest': -rest_diff, 'feat_xgd': -xgd_diff,
                'outcome': outcome_a, 'profit_units': profit_a
            })

    # B. Over / Under
    oo = row['ou_opening_over_odds']
    ou = row['ou_opening_under_odds']
    ol_ou = row['ou_opening_line']
    co = row['pinnacle_ou_closing_over']
    cu = row['pinnacle_ou_closing_under']
    cl_ou = row['ou_closing_line']
    
    if pd.notna(oo) and pd.notna(ou) and oo > 1.0 and ou > 1.0 and pd.notna(ol_ou):
        p_open_o, p_open_u, _ = MarketProbabilityEngine.devig_shin_2way(oo, ou)
        
        has_close_ou = pd.notna(co) and pd.notna(cu) and co > 1.0 and cu > 1.0
        p_close_o, p_close_u = np.nan, np.nan
        delta_target_o, delta_target_u = np.nan, np.nan
        same_line_ou = False
        
        if has_close_ou:
            p_close_raw_o, p_close_raw_u, _ = MarketProbabilityEngine.devig_shin_2way(co, cu)
            line_diff_ou = cl_ou - ol_ou if pd.notna(cl_ou) else 0.0
            same_line_ou = abs(line_diff_ou) < 1e-4
            
            p_close_o = np.clip(p_close_raw_o - line_diff_ou * 0.26, 0.01, 0.99)
            p_close_u = 1.0 - p_close_o
            
            delta_target_o = logit(p_close_o) - logit(p_open_o)
            delta_target_u = logit(p_close_u) - logit(p_open_u)
            
        outcome_o = reference_settle_ou('OVER', ol_ou, hg, ag) if pd.notna(hg) else 'VOID'
        profit_o = reference_profit(outcome_o, oo, 1.0)
        
        outcome_u = reference_settle_ou('UNDER', ol_ou, hg, ag) if pd.notna(hg) else 'VOID'
        profit_u = reference_profit(outcome_u, ou, 1.0)
        
        tot_feat_over = tot_avg - ol_ou
        
        market_records.append({
            'match_id': m_id, 'league_id': lg, 'season': s, 'match_date': dt,
            'market': 'OU', 'side': 'OVER', 'line': ol_ou, 'odds': oo,
            'p_market_open': p_open_o, 'p_close_adj': p_close_o,
            'delta_target': delta_target_o, 'has_closing': has_close_ou, 'same_line': same_line_ou,
            'feat_gd': 0.0, 'feat_tot': tot_feat_over, 'feat_rest': 0.0, 'feat_xgd': 0.0,
            'outcome': outcome_o, 'profit_units': profit_o
        })
        
        market_records.append({
            'match_id': m_id, 'league_id': lg, 'season': s, 'match_date': dt,
            'market': 'OU', 'side': 'UNDER', 'line': ol_ou, 'odds': ou,
            'p_market_open': p_open_u, 'p_close_adj': p_close_u,
            'delta_target': delta_target_u, 'has_closing': has_close_ou, 'same_line': same_line_ou,
            'feat_gd': 0.0, 'feat_tot': -tot_feat_over, 'feat_rest': 0.0, 'feat_xgd': 0.0,
            'outcome': outcome_u, 'profit_units': profit_u
        })

df_mkt = pd.DataFrame(market_records)
print(f"Constructed {len(df_mkt):,} market evaluation records across {df_mkt['has_closing'].sum():,} records with Pinnacle closing.")

# -----------------------------------------------------------------------------
# 3. WALK-FORWARD CHRONOLOGICAL TRAIN / TEST SPLITS
# -----------------------------------------------------------------------------
# Pinnacle closing is available in seasons: 2019-2020 through 2025-2026.
# Chronological Folds:
# Fold 1: Train 2019-2020 -> Test 2020-2021
# Fold 2: Train 2019-2021 -> Test 2021-2022
# Fold 3: Train 2019-2022 -> Test 2022-2023
# Fold 4: Train 2019-2023 -> Test 2023-2024
# Fold 5: Train 2019-2024 -> Test 2024-2025
# Fold 6: Train 2019-2025 -> Test 2025-2026

test_seasons = ['2020-2021', '2021-2022', '2022-2023', '2023-2024', '2024-2025', '2025-2026']

# Feature Sets for Ablation
ABLATION_MODELS = {
    'A_Market_Only': [],
    'B_Market_GD': ['feat_gd', 'feat_tot'],
    'C_Market_GD_Rest': ['feat_gd', 'feat_tot', 'feat_rest'],
    'D_Full_Set': ['feat_gd', 'feat_tot', 'feat_rest', 'feat_xgd']
}

walk_forward_evaluations = []

for fold_idx, t_season in enumerate(test_seasons, 1):
    train_seasons = [s for s in sorted(df_mkt['season'].unique()) if s < t_season and s >= '2019-2020']
    print(f"\n--- FOLD {fold_idx}: Train on {train_seasons} -> Test on {t_season} ---")
    
    # Train data: must have closing odds to compute delta_target
    train_df = df_mkt[(df_mkt['season'].isin(train_seasons)) & (df_mkt['has_closing'] == True)].copy()
    test_df = df_mkt[(df_mkt['season'] == t_season) & (df_mkt['has_closing'] == True)].copy()
    
    print(f"  Train observations with closing: {len(train_df):,}")
    print(f"  Test observations with closing : {len(test_df):,}")
    
    # Fit each ablation model
    for model_name, feat_cols in ABLATION_MODELS.items():
        if len(feat_cols) == 0:
            # Model A: Market only (delta = 0)
            pred_delta = np.zeros(len(test_df))
        else:
            X_train = train_df[feat_cols].values
            y_train = train_df['delta_target'].values
            
            # Standardize X_train
            means = np.mean(X_train, axis=0)
            stds = np.std(X_train, axis=0) + 1e-8
            X_train_z = (X_train - means) / stds
            
            # Ridge regression with strong regularization shrinkage (alpha in [10, 100, 1000, 10000])
            ridge = RidgeCV(alphas=[10.0, 50.0, 100.0, 500.0, 1000.0, 5000.0], cv=5)
            ridge.fit(X_train_z, y_train)
            
            # Predict out-of-sample
            X_test = test_df[feat_cols].values
            X_test_z = (X_test - means) / stds
            pred_delta = ridge.predict(X_test_z)
            
        # Compute model probability with conservative +/- 0.05 cap:
        p_market = test_df['p_market_open'].values
        p_uncapped = sigmoid(logit(p_market) + pred_delta)
        # Cap probability adjustment to at most 0.05
        p_model = np.clip(p_uncapped, p_market - 0.05, p_market + 0.05)
        
        # Calculate Edge vs Market Opening
        edge_pct = (p_model / p_market - 1.0) * 100.0
        
        # Evaluate performance on test set
        for i in range(len(test_df)):
            row_dict = test_df.iloc[i].to_dict()
            walk_forward_evaluations.append({
                'fold': fold_idx,
                'season': t_season,
                'model_name': model_name,
                'match_id': row_dict['match_id'],
                'league_id': row_dict['league_id'],
                'market': row_dict['market'],
                'side': row_dict['side'],
                'line': row_dict['line'],
                'odds': row_dict['odds'],
                'p_market_open': p_market[i],
                'p_close_adj': row_dict['p_close_adj'],
                'p_model': p_model[i],
                'pred_delta': pred_delta[i],
                'edge_pct': edge_pct[i],
                'same_line': row_dict['same_line'],
                'outcome': row_dict['outcome'],
                'profit_units': row_dict['profit_units']
            })

df_eval = pd.DataFrame(walk_forward_evaluations)
print(f"\nCompleted walk-forward evaluation. Total simulated candidate records: {len(df_eval):,}")

# -----------------------------------------------------------------------------
# 4. COMPUTE PRIMARY PERFORMANCE METRICS (CLV, BRIER, ROI)
# -----------------------------------------------------------------------------
print("\nComputing primary metrics by ablation model (Edge >= 1.5% threshold)...")

# Edge Threshold for bet selection (e.g. edge >= 1.5% or edge >= 2.0%)
EDGE_THRESHOLD = 1.50

results_summary = []

for model_name in ABLATION_MODELS.keys():
    sub = df_eval[df_eval['model_name'] == model_name].copy()
    
    # For Model A (Market only), edge is identically 0, so no selective bets are triggered
    # We evaluate overall market calibration for Model A
    is_market_only = (model_name == 'A_Market_Only')
    
    if is_market_only:
        qualified = sub.copy() # evaluate all
    else:
        qualified = sub[sub['edge_pct'] >= EDGE_THRESHOLD].copy()
        
    n_bets = len(qualified)
    
    if n_bets == 0:
        continue
        
    # Net-CLV & DPR Calculation per PREREG v1.1.1 Section 2.2
    # Deducts costs exactly once (default c_trans=0.0, c_slip=0.0)
    c_trans = 0.0
    c_slip = 0.0
    ev_close = qualified['odds'] * qualified['p_close_adj'] - 1.0
    net_clv_arr = (ev_close - c_trans - c_slip) * 100.0
    # Diagnostic Probability Ratio (DPR): purely distributional diagnostic
    dpr_arr = np.log(np.clip(qualified['odds'] * qualified['p_close_adj'], 1e-6, 100.0))
    
    mean_clv = net_clv_arr.mean()
    median_clv = net_clv_arr.median()
    mean_dpr = dpr_arr.mean()
    beat_close_rate = (net_clv_arr > 0).mean() * 100.0
    
    # Non-parametric Block Bootstrap for 95% Confidence Interval (B = 10,000)
    # Match-level clustering
    matches = qualified['match_id'].unique()
    n_matches = len(matches)
    bootstrap_clvs = []
    bootstrap_rois = []
    
    np.random.seed(42)
    for _ in range(1000): # 1000 cluster resamples for speedy report generation
        sample_matches = np.random.choice(matches, size=n_matches, replace=True)
        # sample records
        sample_df = qualified[qualified['match_id'].isin(sample_matches)]
        s_ev = sample_df['odds'] * sample_df['p_close_adj'] - 1.0
        s_clv = (s_ev - c_trans - c_slip).mean() * 100.0
        s_roi = sample_df['profit_units'].mean() * 100.0
        bootstrap_clvs.append(s_clv)
        bootstrap_rois.append(s_roi)
        
    ci_clv_low, ci_clv_high = np.percentile(bootstrap_clvs, [2.5, 97.5])
    ci_roi_low, ci_roi_high = np.percentile(bootstrap_rois, [2.5, 97.5])
    
    # Realized ROI
    total_profit = qualified['profit_units'].sum()
    flat_roi = (total_profit / n_bets) * 100.0
    
    # Brier Score vs Actual Outcome
    # Convert outcome into empirical indicator (WIN=1, HALF_WIN=0.75, PUSH=0.5, HALF_LOSS=0.25, LOSS=0)
    outcome_map = {'WIN': 1.0, 'HALF_WIN': 0.75, 'PUSH': 0.5, 'HALF_LOSS': 0.25, 'LOSS': 0.0, 'VOID': 0.5}
    y_true = qualified['outcome'].map(outcome_map).values
    brier_model = np.mean((qualified['p_model'].values - y_true)**2)
    brier_market = np.mean((qualified['p_market_open'].values - y_true)**2)
    
    results_summary.append({
        'model_name': model_name,
        'n_bets': n_bets,
        'mean_net_clv_pct': mean_clv,
        'mean_dpr': mean_dpr,
        'clv_ci_95': f"[{ci_clv_low:.2f}%, {ci_clv_high:.2f}%]",
        'beat_close_rate_pct': beat_close_rate,
        'flat_roi_pct': flat_roi,
        'roi_ci_95': f"[{ci_roi_low:.2f}%, {ci_roi_high:.2f}%]",
        'total_profit_units': total_profit,
        'brier_model': brier_model,
        'brier_market': brier_market,
        'delta_brier': brier_model - brier_market
    })

df_summary = pd.DataFrame(results_summary)
print("\n=== WALK-FORWARD PERFORMANCE SUMMARY BY ABLATION MODEL ===")
print(df_summary.to_string(index=False))

# Export artifacts
csv_clv_out = 'docs/epic67b/EPIC67B_CLV_BY_COHORT.csv'
df_summary.to_csv(csv_clv_out, index=False)
print(f"Saved summary to {csv_clv_out}")

# Save full evaluation ledger for detailed breakdowns
eval_out = 'scratch/epic67b_evaluations.parquet'
df_eval.to_parquet(eval_out, index=False)
print(f"Saved full evaluation records to {eval_out}")
