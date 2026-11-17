"""
SALMO.DEV — EPIC 68B: Build Normalized Holdout Dataset (2026/2027 Season)
Branch: epic68/underdog-edge-verification
"""

import os
import glob
import json
import hashlib
import numpy as np
import pandas as pd
from datetime import datetime, timezone

HOLDOUT_DIR = os.path.abspath(os.path.join(".", "data", "research", "holdout_2026_2027"))
RAW_DIR = os.path.join(HOLDOUT_DIR, "raw")
DATASET_DIR = os.path.join(HOLDOUT_DIR, "dataset")
CANONICAL_PATH = "canonical_research_v1.parquet"

os.makedirs(DATASET_DIR, exist_ok=True)

# 1. Build Team Name Mapping
canon = pd.read_parquet(CANONICAL_PATH)
raw_to_canon = {}

for f in glob.glob('data/research/canonical_v1/raw/football-data/*/*.csv'):
    norm_f = f.replace('\\', '/')
    sub = canon[canon['source_file'] == norm_f]
    if len(sub) == 0:
        continue
    df_raw = pd.read_csv(f)
    for idx, r_canon in sub.iterrows():
        row_idx = r_canon['source_row'] - 2
        if 0 <= row_idx < len(df_raw):
            r_raw = df_raw.iloc[row_idx]
            raw_to_canon[(r_canon['league_id'], r_raw['HomeTeam'])] = r_canon['home_team']
            raw_to_canon[(r_canon['league_id'], r_raw['AwayTeam'])] = r_canon['away_team']

# New promoted teams in 2026/2027 from teamAliasRegistry
new_promoted_mapping = {
    ('DEU-BUNDESLIGA', 'Paderborn'): 'SC Paderborn 07',
    ('DEU-BUNDESLIGA', 'Elversberg'): 'SV Elversberg',
    ('ENG-PL', 'Coventry'): 'Coventry',
    ('FRA-LIGUE1', 'Le Mans'): 'Le Mans',
    ('ESP-LALIGA', 'Santander'): 'Racing Santander',
}
raw_to_canon.update(new_promoted_mapping)

DIV_CONFIG = {
    '2026-2027_E0.csv': ('ENG-PL', 'Premier League', 'England'),
    '2026-2027_SP1.csv': ('ESP-LALIGA', 'La Liga', 'Spain'),
    '2026-2027_D1.csv': ('DEU-BUNDESLIGA', 'Bundesliga', 'Germany'),
    '2026-2027_I1.csv': ('ITA-SERIEA', 'Serie A', 'Italy'),
    '2026-2027_F1.csv': ('FRA-LIGUE1', 'Ligue 1', 'France'),
}

print("=== NORMALIZING 2026/2027 HOLDOUT DATA ===")
normalized_rows = []

for raw_file, (lg_id, lg_name, country) in sorted(DIV_CONFIG.items()):
    file_path = os.path.join(RAW_DIR, raw_file)
    df_raw = pd.read_csv(file_path)
    print(f"Processing {raw_file} ({lg_id}): {len(df_raw)} fixtures...")
    
    for row_idx, r in df_raw.iterrows():
        h_raw = r['HomeTeam']
        a_raw = r['AwayTeam']
        h_team = raw_to_canon.get((lg_id, h_raw), h_raw)
        a_team = raw_to_canon.get((lg_id, a_raw), a_raw)
        
        # Date parsing
        d_str = r['Date']
        dt = pd.to_datetime(d_str, format='%d/%m/%Y').strftime('%Y-%m-%d')
        
        hg = float(r['FTHG']) if pd.notna(r['FTHG']) else np.nan
        ag = float(r['FTAG']) if pd.notna(r['FTAG']) else np.nan
        ftr = r['FTR'] if pd.notna(r['FTR']) else None
        tot_goals = (hg + ag) if (pd.notna(hg) and pd.notna(ag)) else np.nan
        
        # xG
        h_xg = float(r['HxG']) if pd.notna(r['HxG']) else np.nan
        a_xg = float(r['AxG']) if pd.notna(r['AxG']) else np.nan
        
        # Asian Handicap
        ol_ah = float(r['AHh']) if pd.notna(r['AHh']) else np.nan
        cl_ah = float(r['AHCh']) if pd.notna(r['AHCh']) else np.nan
        
        # Market Consensus AH (Avg)
        oh_avg = float(r['AvgAHH']) if pd.notna(r['AvgAHH']) else np.nan
        oa_avg = float(r['AvgAHA']) if pd.notna(r['AvgAHA']) else np.nan
        ch_avg = float(r['AvgCAHH']) if pd.notna(r['AvgCAHH']) else np.nan
        ca_avg = float(r['AvgCAHA']) if pd.notna(r['AvgCAHA']) else np.nan
        
        # Bet365 AH
        oh_b365 = float(r['B365AHH']) if pd.notna(r['B365AHH']) else np.nan
        oa_b365 = float(r['B365AHA']) if pd.notna(r['B365AHA']) else np.nan
        ch_b365 = float(r['B365CAHH']) if pd.notna(r['B365CAHH']) else np.nan
        ca_b365 = float(r['B365CAHA']) if pd.notna(r['B365CAHA']) else np.nan
        
        # Over/Under 2.5
        ol_ou = 2.5
        cl_ou = 2.5
        oo_avg = float(r['Avg>2.5']) if pd.notna(r['Avg>2.5']) else np.nan
        ou_avg = float(r['Avg<2.5']) if pd.notna(r['Avg<2.5']) else np.nan
        co_avg = float(r['AvgC>2.5']) if pd.notna(r['AvgC>2.5']) else np.nan
        cu_avg = float(r['AvgC<2.5']) if pd.notna(r['AvgC<2.5']) else np.nan
        
        oo_b365 = float(r['B365>2.5']) if pd.notna(r['B365>2.5']) else np.nan
        ou_b365 = float(r['B365<2.5']) if pd.notna(r['B365<2.5']) else np.nan
        co_b365 = float(r['B365C>2.5']) if pd.notna(r['B365C>2.5']) else np.nan
        cu_b365 = float(r['B365C<2.5']) if pd.notna(r['B365C<2.5']) else np.nan
        
        # Pinnacle 1X2
        pph = float(r['PPH']) if pd.notna(r['PPH']) else np.nan
        ppd = float(r['PPD']) if pd.notna(r['PPD']) else np.nan
        ppa = float(r['PPA']) if pd.notna(r['PPA']) else np.nan
        ppch = float(r['PPCH']) if pd.notna(r['PPCH']) else np.nan
        ppcd = float(r['PPCD']) if pd.notna(r['PPCD']) else np.nan
        ppca = float(r['PPCA']) if pd.notna(r['PPCA']) else np.nan
        
        m_id = f"HOLDOUT|2026-2027|{lg_id}|{row_idx+1:04d}"
        src_id = f"FD|2026-2027_{raw_file[:raw_file.find('.')]}|{row_idx+2}"
        
        normalized_rows.append({
            'match_id': m_id,
            'source_match_id': src_id,
            'league_id': lg_id,
            'season': '2026-2027',
            'match_date': dt,
            'home_team': h_team,
            'away_team': a_team,
            'home_goals': hg,
            'away_goals': ag,
            'match_result': ftr,
            'total_goals': tot_goals,
            
            # Primary Market Consensus Asian Handicap (Avg)
            'ah_opening_line': ol_ah,
            'ah_opening_home_odds': oh_avg,
            'ah_opening_away_odds': oa_avg,
            'ah_closing_line': cl_ah,
            'ah_closing_home_odds': ch_avg,
            'ah_closing_away_odds': ca_avg,
            'has_ah_closing': pd.notna(ch_avg) and pd.notna(ca_avg),
            
            # Primary Market Consensus Over/Under 2.5 (Avg)
            'ou_opening_line': ol_ou,
            'ou_opening_over_odds': oo_avg,
            'ou_opening_under_odds': ou_avg,
            'ou_closing_line': cl_ou,
            'ou_closing_over_odds': co_avg,
            'ou_closing_under_odds': cu_avg,
            'has_ou_closing': pd.notna(co_avg) and pd.notna(cu_avg),
            
            # Closing Pinnacle / Market Benchmark
            'pinnacle_ah_closing_home': ch_avg,
            'pinnacle_ah_closing_away': ca_avg,
            'pinnacle_ou_closing_over': co_avg,
            'pinnacle_ou_closing_under': cu_avg,
            'pinnacle_1x2_closing_home': ppch,
            'pinnacle_1x2_closing_draw': ppcd,
            'pinnacle_1x2_closing_away': ppca,
            'has_pinnacle_closing': pd.notna(ppch) and pd.notna(ppcd) and pd.notna(ppca),
            
            # Retail Sensitivity Benchmark (Bet365)
            'b365_ah_opening_home': oh_b365,
            'b365_ah_opening_away': oa_b365,
            'b365_ah_closing_home': ch_b365,
            'b365_ah_closing_away': ca_b365,
            'b365_ou_opening_over': oo_b365,
            'b365_ou_opening_under': ou_b365,
            'b365_ou_closing_over': co_b365,
            'b365_ou_closing_under': cu_b365,
            
            # Official xG
            'official_home_xg': h_xg,
            'official_away_xg': a_xg,
            'xg_source': 'football_data_official_opta',
            
            'source_file': f"data/research/holdout_2026_2027/raw/{raw_file}",
            'source_row': row_idx + 2,
            'source_provenance': 'football-data.co.uk/mmz4281/2627',
            'ingestion_timestamp': datetime.now(timezone.utc).isoformat()
        })

df_holdout = pd.DataFrame(normalized_rows)
df_holdout['match_date'] = pd.to_datetime(df_holdout['match_date'])
df_holdout = df_holdout.sort_values(['match_date', 'match_id']).reset_index(drop=True)

parquet_path = os.path.join(DATASET_DIR, "holdout_2026_2027.parquet")
csv_path = os.path.join(DATASET_DIR, "holdout_2026_2027.csv")

df_holdout.to_parquet(parquet_path, index=False)
df_holdout.to_csv(csv_path, index=False)

# Compute SHA-256
with open(parquet_path, "rb") as f:
    parquet_sha = hashlib.sha256(f.read()).hexdigest().upper()
with open(csv_path, "rb") as f:
    csv_sha = hashlib.sha256(f.read()).hexdigest().upper()

print(f"\nNormalized holdout dataset saved:")
print(f"  Parquet: {parquet_path} ({os.path.getsize(parquet_path):,} bytes, SHA-256: {parquet_sha})")
print(f"  CSV    : {csv_path} ({os.path.getsize(csv_path):,} bytes, SHA-256: {csv_sha})")
print(f"  Total Fixtures: {len(df_holdout)}")
print(f"  Date Range    : {df_holdout['match_date'].min().strftime('%Y-%m-%d')} to {df_holdout['match_date'].max().strftime('%Y-%m-%d')}")
print(f"  Leagues       : {dict(df_holdout['league_id'].value_counts())}")

# Write Manifest
manifest = {
    'dataset_version': 'holdout_2026_2027_v1',
    'season': '2026-2027',
    'state': 'FROZEN_HOLDOUT',
    'immutable': True,
    'total_fixtures': len(df_holdout),
    'date_range': {
        'min_date': df_holdout['match_date'].min().strftime('%Y-%m-%d'),
        'max_date': df_holdout['match_date'].max().strftime('%Y-%m-%d')
    },
    'parquet_file': os.path.basename(parquet_path),
    'parquet_sha256': parquet_sha,
    'csv_file': os.path.basename(csv_path),
    'csv_sha256': csv_sha,
    'leagues': {str(k): int(v) for k, v in df_holdout['league_id'].value_counts().items()},
    'ah_coverage_pct': float(round(df_holdout['has_ah_closing'].mean() * 100, 2)),
    'ou_coverage_pct': float(round(df_holdout['has_ou_closing'].mean() * 100, 2)),
    'xg_coverage_pct': float(round(df_holdout['official_home_xg'].notna().mean() * 100, 2)),
    'generated_at_utc': datetime.now(timezone.utc).isoformat()
}

manifest_path = os.path.join(HOLDOUT_DIR, "holdout_2026_2027_dataset_manifest.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

print(f"Dataset manifest successfully written to {manifest_path}")
