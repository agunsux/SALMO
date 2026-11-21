"""
SALMO.DEV — EPIC 69: Formula Reproducibility Audit
Independent reproduction of reported 2026/2027 holdout metrics directly from raw files.
"""

import os
import sys
import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV

sys.path.insert(0, os.path.abspath('.'))
from scripts.research.market_probability_engine import MarketProbabilityEngine
from scripts.research.epic74b.ah_settlement_engine import get_ah_return
from tests.epic67.reference_settlement import (
    reference_settle_ou,
    reference_profit
)

print("=== REPRODUCING HOLDOUT METRICS FROM RAW IMMUTABLE RECORDS ===")

# 1. Load canonical training data
df_canon = pd.read_parquet("canonical_research_v1.parquet")
df_canon['match_date'] = pd.to_datetime(df_canon['match_date'])
df_canon = df_canon.sort_values(['match_date', 'match_id']).reset_index(drop=True)

# 2. Extract features and train Model C
team_history = {}
canon_market_records = []

def logit(p):
    p = np.clip(p, 0.001, 0.999)
    return np.log(p / (1.0 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -25.0, 25.0)))

for idx, row in df_canon.iterrows():
    m_date = row['match_date']
    h_team, a_team = row['home_team'], row['away_team']
    hg, ag = row['home_goals'], row['away_goals']
    h_xg = row['official_home_xg'] if pd.notna(row['official_home_xg']) else hg
    a_xg = row['official_away_xg'] if pd.notna(row['official_away_xg']) else ag
    
    h_hist = team_history.get(h_team, [])
    a_hist = team_history.get(a_team, [])
    
    h_gd = np.mean([m['gf'] - m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 0.0
    a_gd = np.mean([m['gf'] - m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 0.0
    gd_diff = h_gd - a_gd
    
    h_tot = np.mean([m['gf'] + m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 2.7
    a_tot = np.mean([m['gf'] + m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 2.7
    tot_avg = (h_tot + a_tot) / 2.0
    
    h_rest = (m_date - h_hist[-1]['date']).days if len(h_hist) > 0 else 7
    a_rest = (m_date - a_hist[-1]['date']).days if len(a_hist) > 0 else 7
    rest_diff = np.clip(h_rest - a_rest, -14, 14)
    
    s = row['season']
    if s >= '2019-2020':
        # AH
        oh, oa, ol = row['ah_opening_home_odds'], row['ah_opening_away_odds'], row['ah_opening_line']
        ch, ca, cl = row['pinnacle_ah_closing_home'], row['pinnacle_ah_closing_away'], row['ah_closing_line']
        if pd.notna(oh) and pd.notna(oa) and oh > 1.0 and oa > 1.0 and pd.notna(ol):
            p_open_h, p_open_a, _ = MarketProbabilityEngine.devig_shin_2way(oh, oa)
            if pd.notna(ch) and pd.notna(ca) and ch > 1.0 and ca > 1.0:
                p_close_raw_h, p_close_raw_a, _ = MarketProbabilityEngine.devig_shin_2way(ch, ca)
                line_diff = cl - ol if pd.notna(cl) else 0.0
                p_close_h = np.clip(p_close_raw_h + line_diff * 0.26, 0.01, 0.99)
                p_close_a = 1.0 - p_close_h
                canon_market_records.append({'season': s, 'market': 'AH', 'delta_target': logit(p_close_h) - logit(p_open_h), 'feat_gd': gd_diff, 'feat_tot': 0.0, 'feat_rest': rest_diff})
                canon_market_records.append({'season': s, 'market': 'AH', 'delta_target': logit(p_close_a) - logit(p_open_a), 'feat_gd': -gd_diff, 'feat_tot': 0.0, 'feat_rest': -rest_diff})
                
        # OU
        oo, ou, ol_ou = row['ou_opening_over_odds'], row['ou_opening_under_odds'], row['ou_opening_line']
        co, cu, cl_ou = row['pinnacle_ou_closing_over'], row['pinnacle_ou_closing_under'], row['ou_closing_line']
        if pd.notna(oo) and pd.notna(ou) and oo > 1.0 and ou > 1.0 and pd.notna(ol_ou):
            p_open_o, p_open_u, _ = MarketProbabilityEngine.devig_shin_2way(oo, ou)
            if pd.notna(co) and pd.notna(cu) and co > 1.0 and cu > 1.0:
                p_close_raw_o, p_close_raw_u, _ = MarketProbabilityEngine.devig_shin_2way(co, cu)
                line_diff_ou = cl_ou - ol_ou if pd.notna(cl_ou) else 0.0
                p_close_o = np.clip(p_close_raw_o - line_diff_ou * 0.26, 0.01, 0.99)
                p_close_u = 1.0 - p_close_o
                tot_feat = tot_avg - ol_ou
                canon_market_records.append({'season': s, 'market': 'OU', 'delta_target': logit(p_close_o) - logit(p_open_o), 'feat_gd': 0.0, 'feat_tot': tot_feat, 'feat_rest': 0.0})
                canon_market_records.append({'season': s, 'market': 'OU', 'delta_target': logit(p_close_u) - logit(p_open_u), 'feat_gd': 0.0, 'feat_tot': -tot_feat, 'feat_rest': 0.0})

    if pd.notna(hg) and pd.notna(ag):
        if h_team not in team_history: team_history[h_team] = []
        if a_team not in team_history: team_history[a_team] = []
        team_history[h_team].append({'date': m_date, 'gf': hg, 'ga': ag, 'xgf': h_xg, 'xga': a_xg})
        team_history[a_team].append({'date': m_date, 'gf': ag, 'ga': hg, 'xgf': a_xg, 'xga': h_xg})

df_train = pd.DataFrame(canon_market_records)
feat_cols = ['feat_gd', 'feat_tot', 'feat_rest']
X_tr = df_train[feat_cols].values
y_tr = df_train['delta_target'].values
m_tr, s_tr = np.mean(X_tr, axis=0), np.std(X_tr, axis=0) + 1e-8
ridge = RidgeCV(alphas=[10.0, 50.0, 100.0, 500.0, 1000.0, 5000.0], cv=5)
ridge.fit((X_tr - m_tr) / s_tr, y_tr)

# 3. Evaluate on 2026/2027 holdout
df_h = pd.read_parquet('data/research/holdout_2026_2027/dataset/holdout_2026_2027.parquet')
df_h['match_date'] = pd.to_datetime(df_h['match_date'])
df_h = df_h.sort_values(['match_date', 'match_id']).reset_index(drop=True)

selections = []

for idx, r in df_h.iterrows():
    m_id = r['match_id']
    m_date = r['match_date']
    h_team, a_team = r['home_team'], r['away_team']
    hg, ag = r['home_goals'], r['away_goals']
    
    h_hist = team_history.get(h_team, [])
    a_hist = team_history.get(a_team, [])
    h_gd = np.mean([m['gf'] - m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 0.0
    a_gd = np.mean([m['gf'] - m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 0.0
    gd_diff = h_gd - a_gd
    h_tot = np.mean([m['gf'] + m['ga'] for m in h_hist[-10:]]) if len(h_hist) >= 3 else 2.7
    a_tot = np.mean([m['gf'] + m['ga'] for m in a_hist[-10:]]) if len(a_hist) >= 3 else 2.7
    tot_avg = (h_tot + a_tot) / 2.0
    h_rest = (m_date - h_hist[-1]['date']).days if len(h_hist) > 0 else 7
    a_rest = (m_date - a_hist[-1]['date']).days if len(a_hist) > 0 else 7
    rest_diff = np.clip(h_rest - a_rest, -14, 14)
    
    # AH Home
    ol, cl = r['ah_opening_line'], r['ah_closing_line']
    oh, oa = r['ah_opening_home_odds'], r['ah_opening_away_odds']
    ch, ca = r['ah_closing_home_odds'], r['ah_closing_away_odds']
    
    p_oh, p_oa, _ = MarketProbabilityEngine.devig_shin_2way(oh, oa)
    p_ch_raw, p_ca_raw, _ = MarketProbabilityEngine.devig_shin_2way(ch, ca)
    p_ch_adj = np.clip(p_ch_raw + (cl - ol) * 0.26, 0.01, 0.99)
    p_ca_adj = 1.0 - p_ch_adj
    
    if abs(ol) <= 3.00:
        f_h = np.array([gd_diff, 0.0, rest_diff])
        delta_h = float(ridge.predict(((f_h - m_tr)/s_tr).reshape(1, -1))[0])
        p_mod_h = float(np.clip(sigmoid(logit(p_oh) + delta_h), p_oh - 0.05, p_oh + 0.05))
        edge_h = (p_mod_h / p_oh - 1.0) * 100.0
        if edge_h >= 1.50:
            prof = get_ah_return(int(hg - ag), ol, 'HOME', oh, enforce_bounds=True)
            out = 'WIN' if abs(prof - (oh - 1.0)) < 1e-4 else ('HALF_WIN' if abs(prof - 0.5 * (oh - 1.0)) < 1e-4 else ('PUSH' if abs(prof) < 1e-4 else ('HALF_LOSS' if abs(prof - (-0.5)) < 1e-4 else 'LOSS')))
            selections.append({'match_id': m_id, 'market': 'AH', 'side': 'HOME', 'edge': edge_h, 'p_open': p_oh, 'p_close': p_ch_adj, 'odds': oh, 'outcome': out, 'profit': prof})
            
        f_a = np.array([-gd_diff, 0.0, -rest_diff])
        delta_a = float(ridge.predict(((f_a - m_tr)/s_tr).reshape(1, -1))[0])
        p_mod_a = float(np.clip(sigmoid(logit(p_oa) + delta_a), p_oa - 0.05, p_oa + 0.05))
        edge_a = (p_mod_a / p_oa - 1.0) * 100.0
        if edge_a >= 1.50:
            prof = get_ah_return(int(hg - ag), -ol, 'AWAY', oa, enforce_bounds=True)
            out = 'WIN' if abs(prof - (oa - 1.0)) < 1e-4 else ('HALF_WIN' if abs(prof - 0.5 * (oa - 1.0)) < 1e-4 else ('PUSH' if abs(prof) < 1e-4 else ('HALF_LOSS' if abs(prof - (-0.5)) < 1e-4 else 'LOSS')))
            selections.append({'match_id': m_id, 'market': 'AH', 'side': 'AWAY', 'edge': edge_a, 'p_open': p_oa, 'p_close': p_ca_adj, 'odds': oa, 'outcome': out, 'profit': prof})
        
    # OU
    oo, ou = r['ou_opening_over_odds'], r['ou_opening_under_odds']
    co, cu = r['ou_closing_over_odds'], r['ou_closing_under_odds']
    p_oo, p_ou, _ = MarketProbabilityEngine.devig_shin_2way(oo, ou)
    p_co_raw, p_cu_raw, _ = MarketProbabilityEngine.devig_shin_2way(co, cu)
    tot_feat = tot_avg - 2.5
    
    f_o = np.array([0.0, tot_feat, 0.0])
    delta_o = float(ridge.predict(((f_o - m_tr)/s_tr).reshape(1, -1))[0])
    p_mod_o = float(np.clip(sigmoid(logit(p_oo) + delta_o), p_oo - 0.05, p_oo + 0.05))
    edge_o = (p_mod_o / p_oo - 1.0) * 100.0
    if edge_o >= 1.50:
        out = reference_settle_ou('OVER', 2.5, hg, ag)
        prof = reference_profit(out, oo, 1.0)
        selections.append({'match_id': m_id, 'market': 'OU', 'side': 'OVER', 'edge': edge_o, 'p_open': p_oo, 'p_close': p_co_raw, 'odds': oo, 'outcome': out, 'profit': prof})

    f_u = np.array([0.0, -tot_feat, 0.0])
    delta_u = float(ridge.predict(((f_u - m_tr)/s_tr).reshape(1, -1))[0])
    p_mod_u = float(np.clip(sigmoid(logit(p_ou) + delta_u), p_ou - 0.05, p_ou + 0.05))
    edge_u = (p_mod_u / p_ou - 1.0) * 100.0
    if edge_u >= 1.50:
        out = reference_settle_ou('UNDER', 2.5, hg, ag)
        prof = reference_profit(out, ou, 1.0)
        selections.append({'match_id': m_id, 'market': 'OU', 'side': 'UNDER', 'edge': edge_u, 'p_open': p_ou, 'p_close': p_cu_raw, 'odds': ou, 'outcome': out, 'profit': prof})

    if pd.notna(hg) and pd.notna(ag):
        if h_team not in team_history: team_history[h_team] = []
        if a_team not in team_history: team_history[a_team] = []
        team_history[h_team].append({'date': m_date, 'gf': hg, 'ga': ag, 'xgf': h_xg, 'xga': a_xg})
        team_history[a_team].append({'date': m_date, 'gf': ag, 'ga': hg, 'xgf': a_xg, 'xga': h_xg})

df_repro = pd.DataFrame(selections)
print(f"Reproduced selections count: {len(df_repro)}")
clv_r = (df_repro['p_close'] / df_repro['p_open'] - 1.0).mean() * 100
clv_o = (df_repro['odds'] * df_repro['p_close'] - 1.0).mean() * 100
roi = df_repro['profit'].mean() * 100
print(f"Reproduced Ratio CLV : {clv_r:.2f}% (Reported: -0.14%)")
print(f"Reproduced Odds CLV  : {clv_o:.2f}% (Reported: -9.63%)")
print(f"Reproduced Flat ROI  : {roi:.2f}% (Reported: +13.94%)")
print(f"Reproduced Profit    : {df_repro['profit'].sum():.2f}u (Reported: +3.77u)")
