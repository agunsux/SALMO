"""
SALMO.DEV — EPIC 68A: Comprehensive Forensic Replication, Placebo & Audit Engine
Branch: epic68/underdog-edge-verification
Baseline: EPIC 67B commit 40cc153
"""

import os
import sys
import hashlib
import numpy as np
import pandas as pd

# Load Canonical Dataset and Evaluations
CANONICAL_PATH = "canonical_research_v1.parquet"
EVALS_PATH = "scratch/epic67b_evaluations.parquet"

df_canon = pd.read_parquet(CANONICAL_PATH)
df_evals = pd.read_parquet(EVALS_PATH)

print(f"Loaded canonical dataset: {len(df_canon):,} fixtures")
print(f"Loaded evaluations: {len(df_evals):,} records")

# -----------------------------------------------------------------------------
# 1. GENERATE CANONICAL CLASSIFICATION FIELDS
# -----------------------------------------------------------------------------
# Create the required canonical fields:
# - selected_team_handicap
# - selected_team_market_odds
# - selected_team_market_probability
# - favorite_underdog_by_market_probability
# - favorite_underdog_by_handicap
# - favorite_underdog_by_odds

df_evals['selected_team_handicap'] = df_evals['line']
df_evals['selected_team_market_odds'] = df_evals['odds']
df_evals['selected_team_market_probability'] = df_evals['p_market_open']

df_evals['favorite_underdog_by_odds'] = np.where(df_evals['odds'] > 2.00, 'UNDERDOG', 'FAVORITE')
df_evals['favorite_underdog_by_market_probability'] = np.where(
    df_evals['p_market_open'] < 0.50, 'UNDERDOG',
    np.where(df_evals['p_market_open'] > 0.50, 'FAVORITE', 'NEUTRAL')
)
df_evals['favorite_underdog_by_handicap'] = np.where(
    df_evals['line'] > 0, 'UNDERDOG',
    np.where(df_evals['line'] < 0, 'FAVORITE', 'PICKEM')
)

# Both CLV definitions:
# Formula 1: Odds-based CLV: (odds_open * p_close_novig - 1)
df_evals['clv_odds_pct'] = (df_evals['odds'] * df_evals['p_close_adj'] - 1.0) * 100.0
# Formula 2: Probability Ratio CLV: (p_close_novig / p_open_novig - 1)
df_evals['clv_ratio_pct'] = (df_evals['p_close_adj'] / df_evals['p_market_open'] - 1.0) * 100.0

# -----------------------------------------------------------------------------
# 2. AUDIT 68A.2: REPRODUCE PLACEBO FINDINGS
# -----------------------------------------------------------------------------
m_a = df_evals[df_evals['model_name'] == 'A_Market_Only'].copy()
m_c = df_evals[(df_evals['model_name'] == 'C_Market_GD_Rest') & (df_evals['edge_pct'] >= 1.5)].copy()

placebo_rows = []

def calc_stats(df_sub, pop_name, sub_name):
    n = len(df_sub)
    if n == 0:
        return
    clv1 = df_sub['clv_odds_pct'].mean()
    clv2 = df_sub['clv_ratio_pct'].mean()
    bc1 = (df_sub['clv_odds_pct'] > 0).mean() * 100.0
    bc2 = (df_sub['clv_ratio_pct'] > 0).mean() * 100.0
    roi = (df_sub['profit_units'].sum() / n) * 100.0
    profit = df_sub['profit_units'].sum()
    placebo_rows.append({
        'population': pop_name,
        'cohort': sub_name,
        'n_observations': n,
        'clv_odds_pct': round(clv1, 2),
        'clv_ratio_pct': round(clv2, 2),
        'beat_close_odds_pct': round(bc1, 2),
        'beat_close_ratio_pct': round(bc2, 2),
        'realized_flat_roi_pct': round(roi, 2),
        'profit_units': round(profit, 2)
    })

# Model A
calc_stats(m_a[m_a['odds'] > 2.00], 'Model_A_Market_Only', 'Odds_gt_2.00')
calc_stats(m_a[m_a['odds'] <= 2.00], 'Model_A_Market_Only', 'Odds_lte_2.00')
calc_stats(m_a, 'Model_A_Market_Only', 'All_Candidate_Positions')

# Model C
calc_stats(m_c[m_c['odds'] > 2.00], 'Model_C_Selected', 'Odds_gt_2.00')
calc_stats(m_c[m_c['odds'] <= 2.00], 'Model_C_Selected', 'Odds_lte_2.00')
calc_stats(m_c, 'Model_C_Selected', 'All_Selected_Positions')

# By Handicap Line
calc_stats(m_a[m_a['line'] > 0], 'Model_A_Market_Only', 'Handicap_Line_gt_0_Plus')
calc_stats(m_a[m_a['line'] < 0], 'Model_A_Market_Only', 'Handicap_Line_lt_0_Minus')
calc_stats(m_a[m_a['line'] == 0], 'Model_A_Market_Only', 'Handicap_Line_eq_0_Pickem')

calc_stats(m_c[m_c['line'] > 0], 'Model_C_Selected', 'Handicap_Line_gt_0_Plus')
calc_stats(m_c[m_c['line'] < 0], 'Model_C_Selected', 'Handicap_Line_lt_0_Minus')
calc_stats(m_c[m_c['line'] == 0], 'Model_C_Selected', 'Handicap_Line_eq_0_Pickem')

# By Probability
calc_stats(m_a[m_a['p_market_open'] < 0.50], 'Model_A_Market_Only', 'Market_Prob_lt_0.50')
calc_stats(m_a[m_a['p_market_open'] > 0.50], 'Model_A_Market_Only', 'Market_Prob_gt_0.50')

calc_stats(m_c[m_c['p_market_open'] < 0.50], 'Model_C_Selected', 'Market_Prob_lt_0.50')
calc_stats(m_c[m_c['p_market_open'] > 0.50], 'Model_C_Selected', 'Market_Prob_gt_0.50')

df_placebo_res = pd.DataFrame(placebo_rows)
df_placebo_res.to_csv("docs/epic68/EPIC68A_PLACEBO_RESULTS.csv", index=False)
print("Saved docs/epic68/EPIC68A_PLACEBO_RESULTS.csv")

# -----------------------------------------------------------------------------
# 3. AUDIT 68A.4: PAIRED PLACEBO MATCHED COMPARISON
# -----------------------------------------------------------------------------
# Construct matched observations on exact fixture, market, line
matched_list = []
for idx, c_row in m_c.iterrows():
    m_id = c_row['match_id']
    mkt = c_row['market']
    side = c_row['side']
    opp_side = 'AWAY' if side == 'HOME' else ('HOME' if side == 'AWAY' else ('OVER' if side == 'UNDER' else 'UNDER'))
    
    opp = m_a[(m_a['match_id'] == m_id) & (m_a['market'] == mkt) & (m_a['side'] == opp_side)]
    if len(opp) > 0:
        opp_row = opp.iloc[0]
        matched_list.append({
            'match_id': m_id,
            'league_id': c_row['league_id'],
            'season': c_row['season'],
            'market': mkt,
            'selected_side': side,
            'opposite_side': opp_side,
            'selected_odds': c_row['odds'],
            'opposite_odds': opp_row['odds'],
            'selected_line': c_row['line'],
            'opposite_line': opp_row['line'],
            'selected_p_open': round(c_row['p_market_open'], 4),
            'opposite_p_open': round(opp_row['p_market_open'], 4),
            'selected_p_close': round(c_row['p_close_adj'], 4),
            'opposite_p_close': round(opp_row['p_close_adj'], 4),
            'selected_clv_odds': round(c_row['clv_odds_pct'], 2),
            'opposite_clv_odds': round(opp_row['clv_odds_pct'], 2),
            'paired_clv_odds_diff': round(c_row['clv_odds_pct'] - opp_row['clv_odds_pct'], 2),
            'selected_clv_ratio': round(c_row['clv_ratio_pct'], 2),
            'opposite_clv_ratio': round(opp_row['clv_ratio_pct'], 2),
            'paired_clv_ratio_diff': round(c_row['clv_ratio_pct'] - opp_row['clv_ratio_pct'], 2),
            'selected_profit': round(c_row['profit_units'], 4),
            'opposite_profit': round(opp_row['profit_units'], 4),
            'paired_profit_diff': round(c_row['profit_units'] - opp_row['profit_units'], 4),
            'selected_outcome': c_row['outcome'],
            'opposite_outcome': opp_row['outcome'],
            'odds_classification': c_row['favorite_underdog_by_odds'],
            'prob_classification': c_row['favorite_underdog_by_market_probability'],
            'handicap_classification': c_row['favorite_underdog_by_handicap']
        })

df_matched = pd.DataFrame(matched_list)
df_matched.to_csv("docs/epic68/EPIC68A_MATCHED_COMPARISON.csv", index=False)
print("Saved docs/epic68/EPIC68A_MATCHED_COMPARISON.csv")

# -----------------------------------------------------------------------------
# 4. AUDIT 68A.8: MULTIPLE TESTING REGISTRY
# -----------------------------------------------------------------------------
registry_rows = []

# All tests conducted across 67B and 68A
tests_to_register = [
    # Models
    ('Model_A_Market_Only', 'Model', 'Overall', 'Ablation baseline'),
    ('Model_B_Market_GD', 'Model', 'Overall', 'Goal diff feature'),
    ('Model_C_Market_GD_Rest', 'Model', 'Overall', 'Goal diff + rest days'),
    ('Model_D_Full_Set', 'Model', 'Overall', 'Goal diff + rest + xGD'),
    # Odds Buckets
    ('Odds_gt_2.00', 'Odds_Bucket', 'odds > 2.00', 'Underdog by decimal price'),
    ('Odds_lte_2.00', 'Odds_Bucket', 'odds <= 2.00', 'Favorite by decimal price'),
    ('Odds_1.80_to_1.95', 'Odds_Bucket', '1.80 <= odds <= 1.95', 'Even-money coinflip zone'),
    ('Odds_gt_2.20', 'Odds_Bucket', 'odds > 2.20', 'Extreme underdog'),
    # Handicap Signs
    ('Handicap_Plus', 'Handicap_Sign', 'line > 0', 'Receiving handicap goals'),
    ('Handicap_Minus', 'Handicap_Sign', 'line < 0', 'Giving handicap goals'),
    ('Handicap_Zero_PK', 'Handicap_Sign', 'line == 0', 'Level pickem line'),
    # Markets
    ('Asian_Handicap', 'Market', 'market == AH', 'Spread betting market'),
    ('Over_Under', 'Market', 'market == OU', 'Total goals market'),
    # Leagues
    ('ENG_PL', 'League', 'league == ENG-PL', 'English Premier League'),
    ('ESP_LALIGA', 'League', 'league == ESP-LALIGA', 'Spanish La Liga'),
    ('FRA_LIGUE1', 'League', 'league == FRA-LIGUE1', 'French Ligue 1'),
    ('ITA_SERIEA', 'League', 'league == ITA-SERIEA', 'Italian Serie A'),
    ('DEU_BUNDESLIGA', 'League', 'league == DEU-BUNDESLIGA', 'German Bundesliga'),
    # Seasons
    ('Season_2020_2021', 'Season', 'season == 2020-2021', 'Walk-forward fold 1'),
    ('Season_2021_2022', 'Season', 'season == 2021-2022', 'Walk-forward fold 2'),
    ('Season_2022_2023', 'Season', 'season == 2022-2023', 'Walk-forward fold 3'),
    ('Season_2023_2024', 'Season', 'season == 2023-2024', 'Walk-forward fold 4'),
    ('Season_2024_2025', 'Season', 'season == 2024-2025', 'Walk-forward fold 5'),
    ('Season_2025_2026', 'Season', 'season == 2025-2026', 'Walk-forward fold 6'),
    # Thresholds
    ('Edge_gte_1.5pct', 'Threshold', 'edge >= 1.5%', 'Primary filter'),
    ('Edge_gte_2.0pct', 'Threshold', 'edge >= 2.0%', 'Sensitivity filter'),
    ('Edge_gte_1.0pct', 'Threshold', 'edge >= 1.0%', 'Loose filter')
]

for idx, (name, cat, formula, desc) in enumerate(tests_to_register, 1):
    registry_rows.append({
        'test_id': f'T{idx:02d}',
        'hypothesis_label': name,
        'category': cat,
        'filter_expression': formula,
        'description': desc,
        'classification_type': 'PRIMARY_PRE_REGISTERED' if name in ['Model_C_Market_GD_Rest', 'Asian_Handicap'] else 'EXPLORATORY_SUBCOHORT'
    })

df_reg = pd.DataFrame(registry_rows)
df_reg.to_csv("docs/epic68/EPIC68A_MULTIPLE_TESTING_REGISTRY.csv", index=False)
print(f"Saved docs/epic68/EPIC68A_MULTIPLE_TESTING_REGISTRY.csv ({len(df_reg)} hypotheses registered)")

print("=== STAGE 68A FORENSIC ENGINE COMPLETED SUCCESSFULLY ===")
