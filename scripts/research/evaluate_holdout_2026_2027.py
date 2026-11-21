"""
SALMO.DEV — EPIC 68B: Holdout Evaluation Engine (2026/2027 Season)
Branch: epic68/underdog-edge-verification
Evaluates frozen Model C on 2026/2027 out-of-sample holdout.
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
from scripts.research.epic74b.ah_settlement_engine import get_ah_return
from tests.epic67.reference_settlement import (
    reference_settle_ou,
    reference_profit
)

print("=== EPIC 68B: HOLDOUT EVALUATION (SEASON 2026/2027) ===")

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -25.0, 25.0)))

def logit(p):
    p = np.clip(p, 0.001, 0.999)
    return np.log(p / (1.0 - p))

# -----------------------------------------------------------------------------
# 1. LOAD HISTORICAL CANONICAL DATASET & FIT FROZEN MODEL C
# -----------------------------------------------------------------------------
print("Loading historical canonical dataset for baseline training...")
df_canon = pd.read_parquet("canonical_research_v1.parquet")
df_canon['match_date'] = pd.to_datetime(df_canon['match_date'])
df_canon = df_canon.sort_values(['match_date', 'match_id']).reset_index(drop=True)

# Build historical rolling stats up to May 2026
team_history = {} # team -> list of {date, gf, ga, xgf, xga}
canon_market_records = []

print("Rebuilding historical market records and team histories...")
for idx, row in df_canon.iterrows():
    m_id = row['match_id']
    m_date = row['match_date']
    h_team = row['home_team']
    a_team = row['away_team']
    hg = row['home_goals']
    ag = row['away_goals']
    h_xg = row['official_home_xg'] if pd.notna(row['official_home_xg']) else hg
    a_xg = row['official_away_xg'] if pd.notna(row['official_away_xg']) else ag
    
    h_hist = team_history.get(h_team, [])
    a_hist = team_history.get(a_team, [])
    
    h_gd_10 = np.mean([m['gf'] - m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 0.0
    a_gd_10 = np.mean([m['gf'] - m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 0.0
    gd_diff_10 = h_gd_10 - a_gd_10
    
    h_tot_10 = np.mean([m['gf'] + m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 2.7
    a_tot_10 = np.mean([m['gf'] + m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 2.7
    tot_avg_10 = (h_tot_10 + a_tot_10) / 2.0
    
    h_rest = (m_date - h_hist[-1]['date']).days if len(h_hist) > 0 else 7
    a_rest = (m_date - a_hist[-1]['date']).days if len(a_hist) > 0 else 7
    rest_diff = np.clip(h_rest - a_rest, -14, 14)
    
    # Process historical closing odds for model training (2019-2026)
    s = row['season']
    if s >= '2019-2020':
        # AH
        oh = row['ah_opening_home_odds']
        oa = row['ah_opening_away_odds']
        ol = row['ah_opening_line']
        ch = row['pinnacle_ah_closing_home']
        ca = row['pinnacle_ah_closing_away']
        cl = row['ah_closing_line']
        
        if pd.notna(oh) and pd.notna(oa) and oh > 1.0 and oa > 1.0 and pd.notna(ol) and abs(ol) <= 3.00:
            p_open_h, p_open_a, _ = MarketProbabilityEngine.devig_shin_2way(oh, oa)
            if pd.notna(ch) and pd.notna(ca) and ch > 1.0 and ca > 1.0:
                p_close_raw_h, p_close_raw_a, _ = MarketProbabilityEngine.devig_shin_2way(ch, ca)
                line_diff = cl - ol if pd.notna(cl) else 0.0
                p_close_h = np.clip(p_close_raw_h + line_diff * 0.26, 0.01, 0.99)
                p_close_a = 1.0 - p_close_h
                
                delta_h = logit(p_close_h) - logit(p_open_h)
                delta_a = logit(p_close_a) - logit(p_open_a)
                
                canon_market_records.append({
                    'season': s, 'market': 'AH', 'delta_target': delta_h,
                    'feat_gd': gd_diff_10, 'feat_tot': 0.0, 'feat_rest': rest_diff
                })
                canon_market_records.append({
                    'season': s, 'market': 'AH', 'delta_target': delta_a,
                    'feat_gd': -gd_diff_10, 'feat_tot': 0.0, 'feat_rest': -rest_diff
                })
                
        # OU
        oo = row['ou_opening_over_odds']
        ou = row['ou_opening_under_odds']
        ol_ou = row['ou_opening_line']
        co = row['pinnacle_ou_closing_over']
        cu = row['pinnacle_ou_closing_under']
        cl_ou = row['ou_closing_line']
        
        if pd.notna(oo) and pd.notna(ou) and oo > 1.0 and ou > 1.0 and pd.notna(ol_ou):
            p_open_o, p_open_u, _ = MarketProbabilityEngine.devig_shin_2way(oo, ou)
            if pd.notna(co) and pd.notna(cu) and co > 1.0 and cu > 1.0:
                p_close_raw_o, p_close_raw_u, _ = MarketProbabilityEngine.devig_shin_2way(co, cu)
                line_diff_ou = cl_ou - ol_ou if pd.notna(cl_ou) else 0.0
                p_close_o = np.clip(p_close_raw_o - line_diff_ou * 0.26, 0.01, 0.99)
                p_close_u = 1.0 - p_close_o
                
                delta_o = logit(p_close_o) - logit(p_open_o)
                delta_u = logit(p_close_u) - logit(p_open_u)
                
                tot_feat = tot_avg_10 - ol_ou
                canon_market_records.append({
                    'season': s, 'market': 'OU', 'delta_target': delta_o,
                    'feat_gd': 0.0, 'feat_tot': tot_feat, 'feat_rest': 0.0
                })
                canon_market_records.append({
                    'season': s, 'market': 'OU', 'delta_target': delta_u,
                    'feat_gd': 0.0, 'feat_tot': -tot_feat, 'feat_rest': 0.0
                })
                
    # Update team history
    if pd.notna(hg) and pd.notna(ag):
        if h_team not in team_history: team_history[h_team] = []
        if a_team not in team_history: team_history[a_team] = []
        team_history[h_team].append({'date': m_date, 'gf': hg, 'ga': ag, 'xgf': h_xg, 'xga': a_xg})
        team_history[a_team].append({'date': m_date, 'gf': ag, 'ga': hg, 'xgf': a_xg, 'xga': h_xg})

df_train_all = pd.DataFrame(canon_market_records)
print(f"Historical training observations with closing: {len(df_train_all):,}")

# Fit Frozen Model C (Fold 7: Trained on all historical seasons 2019-2026)
feat_cols = ['feat_gd', 'feat_tot', 'feat_rest']
X_train = df_train_all[feat_cols].values
y_train = df_train_all['delta_target'].values

means = np.mean(X_train, axis=0)
stds = np.std(X_train, axis=0) + 1e-8
X_train_z = (X_train - means) / stds

frozen_ridge = RidgeCV(alphas=[10.0, 50.0, 100.0, 500.0, 1000.0, 5000.0], cv=5)
frozen_ridge.fit(X_train_z, y_train)

print(f"Frozen Model C trained: Alpha={frozen_ridge.alpha_}, Coefs={frozen_ridge.coef_}, Intercept={frozen_ridge.intercept_:.6f}")

# Also fit Frozen Fold 6 model (trained on 2019-2025) as sensitivity check
df_train_f6 = df_train_all[df_train_all['season'] < '2025-2026']
X_train_f6 = df_train_f6[feat_cols].values
y_train_f6 = df_train_f6['delta_target'].values
m_f6, s_f6 = np.mean(X_train_f6, axis=0), np.std(X_train_f6, axis=0) + 1e-8
ridge_f6 = RidgeCV(alphas=[10.0, 50.0, 100.0, 500.0, 1000.0, 5000.0], cv=5)
ridge_f6.fit((X_train_f6 - m_f6) / s_f6, y_train_f6)
print(f"Fold 6 Sensitivity Model trained: Alpha={ridge_f6.alpha_}, Coefs={ridge_f6.coef_}")

# -----------------------------------------------------------------------------
# 2. PROCESS 2026/2027 HOLDOUT DATASET (CHRONOLOGICALLY)
# -----------------------------------------------------------------------------
print("\nProcessing 2026/2027 Holdout Dataset...")
df_holdout = pd.read_parquet("data/research/holdout_2026_2027/dataset/holdout_2026_2027.parquet")
df_holdout['match_date'] = pd.to_datetime(df_holdout['match_date'])
df_holdout = df_holdout.sort_values(['match_date', 'match_id']).reset_index(drop=True)

holdout_candidates = []

for idx, row in df_holdout.iterrows():
    m_id = row['match_id']
    m_date = row['match_date']
    lg = row['league_id']
    h_team = row['home_team']
    a_team = row['away_team']
    hg = row['home_goals']
    ag = row['away_goals']
    h_xg = row['official_home_xg'] if pd.notna(row['official_home_xg']) else hg
    a_xg = row['official_away_xg'] if pd.notna(row['official_away_xg']) else ag
    
    # Pre-match features from prior history (strictly t_hist < t_match)
    h_hist = team_history.get(h_team, [])
    a_hist = team_history.get(a_team, [])
    
    h_gd_10 = np.mean([m['gf'] - m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 0.0
    a_gd_10 = np.mean([m['gf'] - m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 0.0
    gd_diff_10 = h_gd_10 - a_gd_10
    
    h_tot_10 = np.mean([m['gf'] + m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 2.7
    a_tot_10 = np.mean([m['gf'] + m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 2.7
    tot_avg_10 = (h_tot_10 + a_tot_10) / 2.0
    
    h_rest = (m_date - h_hist[-1]['date']).days if len(h_hist) > 0 else 7
    a_rest = (m_date - a_hist[-1]['date']).days if len(a_hist) > 0 else 7
    rest_diff = np.clip(h_rest - a_rest, -14, 14)
    
    # ------------------
    # A. Asian Handicap
    # ------------------
    ol = row['ah_opening_line']
    cl = row['ah_closing_line']
    oh = row['ah_opening_home_odds']
    oa = row['ah_opening_away_odds']
    ch = row['ah_closing_home_odds']
    ca = row['ah_closing_away_odds']
    
    if pd.notna(oh) and pd.notna(oa) and oh > 1.0 and oa > 1.0 and pd.notna(ol) and abs(ol) <= 3.00:
        p_open_h, p_open_a, z_open = MarketProbabilityEngine.devig_shin_2way(oh, oa)
        has_close = pd.notna(ch) and pd.notna(ca) and ch > 1.0 and ca > 1.0
        
        if has_close:
            p_close_raw_h, p_close_raw_a, _ = MarketProbabilityEngine.devig_shin_2way(ch, ca)
            line_diff = cl - ol if pd.notna(cl) else 0.0
            same_line = abs(line_diff) < 1e-4
            
            p_close_h = np.clip(p_close_raw_h + line_diff * 0.26, 0.01, 0.99)
            p_close_a = 1.0 - p_close_h
            
            delta_target_h = logit(p_close_h) - logit(p_open_h)
            delta_target_a = logit(p_close_a) - logit(p_open_a)
            
            # Predict Home AH
            feat_h = np.array([gd_diff_10, 0.0, rest_diff])
            feat_h_z = (feat_h - means) / stds
            pred_delta_h = float(frozen_ridge.predict(feat_h_z.reshape(1, -1))[0])
            p_uncapped_h = sigmoid(logit(p_open_h) + pred_delta_h)
            p_model_h = float(np.clip(p_uncapped_h, p_open_h - 0.05, p_open_h + 0.05))
            edge_h = (p_model_h / p_open_h - 1.0) * 100.0
            
            # Predict Away AH
            feat_a = np.array([-gd_diff_10, 0.0, -rest_diff])
            feat_a_z = (feat_a - means) / stds
            pred_delta_a = float(frozen_ridge.predict(feat_a_z.reshape(1, -1))[0])
            p_uncapped_a = sigmoid(logit(p_open_a) + pred_delta_a)
            p_model_a = float(np.clip(p_uncapped_a, p_open_a - 0.05, p_open_a + 0.05))
            edge_a = (p_model_a / p_open_a - 1.0) * 100.0
            
            # Settle Home AH
            prof_h = get_ah_return(int(hg - ag), ol, 'HOME', oh, enforce_bounds=True) if (pd.notna(hg) and pd.notna(ag)) else 0.0
            out_h = 'WIN' if abs(prof_h - (oh - 1.0)) < 1e-4 else ('HALF_WIN' if abs(prof_h - 0.5 * (oh - 1.0)) < 1e-4 else ('PUSH' if abs(prof_h) < 1e-4 else ('HALF_LOSS' if abs(prof_h - (-0.5)) < 1e-4 else 'LOSS'))) if (pd.notna(hg) and pd.notna(ag)) else 'VOID'
            
            # Settle Away AH
            prof_a = get_ah_return(int(hg - ag), -ol, 'AWAY', oa, enforce_bounds=True) if (pd.notna(hg) and pd.notna(ag)) else 0.0
            out_a = 'WIN' if abs(prof_a - (oa - 1.0)) < 1e-4 else ('HALF_WIN' if abs(prof_a - 0.5 * (oa - 1.0)) < 1e-4 else ('PUSH' if abs(prof_a) < 1e-4 else ('HALF_LOSS' if abs(prof_a - (-0.5)) < 1e-4 else 'LOSS'))) if (pd.notna(hg) and pd.notna(ag)) else 'VOID'
            
            # Home Record
            holdout_candidates.append({
                'match_id': m_id, 'league_id': lg, 'season': '2026-2027', 'match_date': m_date,
                'home_team': h_team, 'away_team': a_team,
                'market': 'AH', 'side': 'HOME', 'line': ol, 'closing_line': cl,
                'odds': oh, 'closing_odds': ch,
                'p_market_open': p_open_h, 'p_close_adj': p_close_h,
                'pred_delta': pred_delta_h, 'p_model': p_model_h, 'edge_pct': edge_h,
                'outcome': out_h, 'profit_units': prof_h, 'same_line': same_line,
                'feat_gd': gd_diff_10, 'feat_tot': 0.0, 'feat_rest': rest_diff
            })
            
            # Away Record
            holdout_candidates.append({
                'match_id': m_id, 'league_id': lg, 'season': '2026-2027', 'match_date': m_date,
                'home_team': h_team, 'away_team': a_team,
                'market': 'AH', 'side': 'AWAY', 'line': -ol, 'closing_line': -cl if pd.notna(cl) else -ol,
                'odds': oa, 'closing_odds': ca,
                'p_market_open': p_open_a, 'p_close_adj': p_close_a,
                'pred_delta': pred_delta_a, 'p_model': p_model_a, 'edge_pct': edge_a,
                'outcome': out_a, 'profit_units': prof_a, 'same_line': same_line,
                'feat_gd': -gd_diff_10, 'feat_tot': 0.0, 'feat_rest': -rest_diff
            })
            
    # ------------------
    # B. Over / Under
    # ------------------
    ol_ou = row['ou_opening_line']
    cl_ou = row['ou_closing_line']
    oo = row['ou_opening_over_odds']
    ou = row['ou_opening_under_odds']
    co = row['ou_closing_over_odds']
    cu = row['ou_closing_under_odds']
    
    if pd.notna(oo) and pd.notna(ou) and oo > 1.0 and ou > 1.0 and pd.notna(ol_ou):
        p_open_o, p_open_u, _ = MarketProbabilityEngine.devig_shin_2way(oo, ou)
        has_close_ou = pd.notna(co) and pd.notna(cu) and co > 1.0 and cu > 1.0
        
        if has_close_ou:
            p_close_raw_o, p_close_raw_u, _ = MarketProbabilityEngine.devig_shin_2way(co, cu)
            line_diff_ou = cl_ou - ol_ou if pd.notna(cl_ou) else 0.0
            same_line_ou = abs(line_diff_ou) < 1e-4
            
            p_close_o = np.clip(p_close_raw_o - line_diff_ou * 0.26, 0.01, 0.99)
            p_close_u = 1.0 - p_close_o
            
            tot_feat_o = tot_avg_10 - ol_ou
            
            # Predict Over
            feat_o = np.array([0.0, tot_feat_o, 0.0])
            feat_o_z = (feat_o - means) / stds
            pred_delta_o = float(frozen_ridge.predict(feat_o_z.reshape(1, -1))[0])
            p_uncapped_o = sigmoid(logit(p_open_o) + pred_delta_o)
            p_model_o = float(np.clip(p_uncapped_o, p_open_o - 0.05, p_open_o + 0.05))
            edge_o = (p_model_o / p_open_o - 1.0) * 100.0
            
            # Predict Under
            feat_u = np.array([0.0, -tot_feat_o, 0.0])
            feat_u_z = (feat_u - means) / stds
            pred_delta_u = float(frozen_ridge.predict(feat_u_z.reshape(1, -1))[0])
            p_uncapped_u = sigmoid(logit(p_open_u) + pred_delta_u)
            p_model_u = float(np.clip(p_uncapped_u, p_open_u - 0.05, p_open_u + 0.05))
            edge_u = (p_model_u / p_open_u - 1.0) * 100.0
            
            # Settle Over/Under
            out_o = reference_settle_ou('OVER', ol_ou, hg, ag) if (pd.notna(hg) and pd.notna(ag)) else 'VOID'
            prof_o = reference_profit(out_o, oo, 1.0)
            
            out_u = reference_settle_ou('UNDER', ol_ou, hg, ag) if (pd.notna(hg) and pd.notna(ag)) else 'VOID'
            prof_u = reference_profit(out_u, ou, 1.0)
            
            # Over Record
            holdout_candidates.append({
                'match_id': m_id, 'league_id': lg, 'season': '2026-2027', 'match_date': m_date,
                'home_team': h_team, 'away_team': a_team,
                'market': 'OU', 'side': 'OVER', 'line': ol_ou, 'closing_line': cl_ou,
                'odds': oo, 'closing_odds': co,
                'p_market_open': p_open_o, 'p_close_adj': p_close_o,
                'pred_delta': pred_delta_o, 'p_model': p_model_o, 'edge_pct': edge_o,
                'outcome': out_o, 'profit_units': prof_o, 'same_line': same_line_ou,
                'feat_gd': 0.0, 'feat_tot': tot_feat_o, 'feat_rest': 0.0
            })
            
            # Under Record
            holdout_candidates.append({
                'match_id': m_id, 'league_id': lg, 'season': '2026-2027', 'match_date': m_date,
                'home_team': h_team, 'away_team': a_team,
                'market': 'OU', 'side': 'UNDER', 'line': ol_ou, 'closing_line': cl_ou,
                'odds': ou, 'closing_odds': cu,
                'p_market_open': p_open_u, 'p_close_adj': p_close_u,
                'pred_delta': pred_delta_u, 'p_model': p_model_u, 'edge_pct': edge_u,
                'outcome': out_u, 'profit_units': prof_u, 'same_line': same_line_ou,
                'feat_gd': 0.0, 'feat_tot': -tot_feat_o, 'feat_rest': 0.0
            })
            
    # Update team history AFTER match features computed (strict chronological order)
    if pd.notna(hg) and pd.notna(ag):
        if h_team not in team_history: team_history[h_team] = []
        if a_team not in team_history: team_history[a_team] = []
        team_history[h_team].append({'date': m_date, 'gf': hg, 'ga': ag, 'xgf': h_xg, 'xga': a_xg})
        team_history[a_team].append({'date': m_date, 'gf': ag, 'ga': hg, 'xgf': a_xg, 'xga': h_xg})

df_h_eval = pd.DataFrame(holdout_candidates)
print(f"Generated {len(df_h_eval):,} candidate records across 500 holdout matches.")

# Classifications
df_h_eval['selected_team_handicap'] = df_h_eval['line']
df_h_eval['selected_team_market_odds'] = df_h_eval['odds']
df_h_eval['selected_team_market_probability'] = df_h_eval['p_market_open']

df_h_eval['favorite_underdog_by_odds'] = np.where(df_h_eval['odds'] > 2.00, 'UNDERDOG', 'FAVORITE')
df_h_eval['favorite_underdog_by_market_probability'] = np.where(
    df_h_eval['p_market_open'] < 0.50, 'UNDERDOG',
    np.where(df_h_eval['p_market_open'] > 0.50, 'FAVORITE', 'NEUTRAL')
)
df_h_eval['favorite_underdog_by_handicap'] = np.where(
    df_h_eval['line'] > 0, 'UNDERDOG',
    np.where(df_h_eval['line'] < 0, 'FAVORITE', 'PICKEM')
)

# CLV Definitions
# Formula 1: Odds-based CLV: (odds_open * p_close_adj - 1)
df_h_eval['clv_odds_pct'] = (df_h_eval['odds'] * df_h_eval['p_close_adj'] - 1.0) * 100.0
# Formula 2: Probability Ratio CLV: (p_close_adj / p_open_novig - 1)
df_h_eval['clv_ratio_pct'] = (df_h_eval['p_close_adj'] / df_h_eval['p_market_open'] - 1.0) * 100.0

# -----------------------------------------------------------------------------
# 3. EVALUATE MODEL C SELECTIONS (EDGE >= 1.50%)
# -----------------------------------------------------------------------------
EDGE_THRESHOLD = 1.50
selected_c = df_h_eval[df_h_eval['edge_pct'] >= EDGE_THRESHOLD].copy()
print(f"\nModel C selections triggered on 2026/2027 holdout (Edge >= {EDGE_THRESHOLD}%): {len(selected_c)}")

# Let's inspect distribution of edge_pct
print("\nEdge summary stats across all 2,000 candidate sides:")
print(df_h_eval['edge_pct'].describe())

# Check how many selections by edge threshold
for th in [0.0, 0.5, 1.0, 1.2, 1.5, 2.0]:
    print(f"  Edge >= {th:4.1f}%: {len(df_h_eval[df_h_eval['edge_pct'] >= th]):4d} positions")
