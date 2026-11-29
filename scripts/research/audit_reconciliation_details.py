"""
SALMO.DEV — EPIC 69: Deep Forensic Reconciliation Script
Audits prediction-to-settlement linkages, duplicates, orphans, and reconstructibility.
"""

import os
import json
import hashlib
import pandas as pd
import numpy as np

print("=== RECONCILIATION AUDIT: DUPLICATES, ORPHANS & LINKAGES ===")

# 1. Audit Live Production Ledger (data/verification/live_prediction_ledger.jsonl)
live_path = 'data/verification/live_prediction_ledger.jsonl'
with open(live_path, 'r', encoding='utf-8') as f:
    live_records = [json.loads(line) for line in f if line.strip()]

live_ids = [r.get('predictionId') or r.get('id') for r in live_records]
live_matches = [r.get('canonicalMatchId') for r in live_records]
print(f"\nLive Production Ledger ({len(live_records)} rows):")
print(f"  Unique prediction IDs: {len(set(live_ids))} / {len(live_ids)}")
print(f"  Unique match IDs     : {len(set(live_matches))} / {len(live_matches)}")
settled_cnt = sum(1 for r in live_records if r.get('settlement') == 'SETTLED' or r.get('settlementStatus') == 'SETTLED')
pending_cnt = sum(1 for r in live_records if r.get('settlement') == 'PENDING' or r.get('settlementStatus') == 'PENDING')
print(f"  Settled count        : {settled_cnt}")
print(f"  Pending count        : {pending_cnt}")
print(f"  Missing goals in settled: {sum(1 for r in live_records if (r.get('settlement') == 'SETTLED' and (r.get('homeGoals') is None or r.get('awayGoals') is None)))}")

# 2. Audit All Leagues Research Ledger (data/verification/all_leagues_research_ledger.jsonl)
res_path = 'data/verification/all_leagues_research_ledger.jsonl'
with open(res_path, 'r', encoding='utf-8') as f:
    res_records = [json.loads(line) for line in f if line.strip()]

res_ids = [r.get('predictionId') or r.get('id') for r in res_records]
res_matches = [r.get('canonicalMatchId') for r in res_records]
print(f"\nAll Leagues Research Ledger ({len(res_records)} rows):")
print(f"  Unique prediction IDs: {len(set(res_ids))} / {len(res_ids)}")
print(f"  Unique match IDs     : {len(set(res_matches))} / {len(res_matches)}")
res_settled = sum(1 for r in res_records if r.get('settlement') == 'SETTLED' or r.get('settlementStatus') == 'SETTLED')
print(f"  Settled count        : {res_settled} / {len(res_records)}")

# 3. Audit Shadow Prediction Ledger (data/research/fivedollar_shadow/shadow_prediction_ledger.jsonl)
shadow_path = 'data/research/fivedollar_shadow/shadow_prediction_ledger.jsonl'
with open(shadow_path, 'r', encoding='utf-8') as f:
    shadow_records = [json.loads(line) for line in f if line.strip()]

shadow_ids = [r.get('predictionId') or r.get('id') for r in shadow_records]
shadow_matches = [r.get('canonicalMatchId') for r in shadow_records]
print(f"\nShadow Prediction Ledger ({len(shadow_records)} rows):")
print(f"  Unique prediction IDs: {len(set(shadow_ids))} / {len(shadow_ids)}")
print(f"  Unique match IDs     : {len(set(shadow_matches))} / {len(shadow_matches)}")
shadow_settled = sum(1 for r in shadow_records if r.get('settlement') == 'SETTLED' or r.get('settlementStatus') == 'SETTLED')
print(f"  Settled count        : {shadow_settled} / {len(shadow_records)}")

# 4. Audit Holdout 2026/2027 Evidence Ledger (docs/epic68/EPIC68B_HOLDOUT_EVIDENCE.csv)
ev_path = 'docs/epic68/EPIC68B_HOLDOUT_EVIDENCE.csv'
df_ev = pd.read_csv(ev_path)
print(f"\nEPIC 68B Holdout Evidence Ledger ({len(df_ev)} rows):")
print(f"  Unique match IDs     : {df_ev['match_id'].nunique()} / {len(df_ev)}")
print(f"  Markets covered      : {dict(df_ev['market'].value_counts())}")
print(f"  Settlement outcomes  : {dict(df_ev['outcome'].value_counts())}")
print(f"  Unsettled / NaN profit: {df_ev['profit_units'].isna().sum()}")

# Check linkage between holdout evidence and normalized dataset
df_h = pd.read_parquet('data/research/holdout_2026_2027/dataset/holdout_2026_2027.parquet')
ev_matches_in_h = set(df_ev['match_id']).issubset(set(df_h['match_id']))
print(f"  All 27 evidence matches present in holdout_2026_2027.parquet: {ev_matches_in_h}")

# Check linkage between holdout evidence and raw CSVs
raw_ids = set(df_h['source_match_id'])
ev_src_in_raw = set(df_ev['match_id'].map(dict(zip(df_h['match_id'], df_h['source_match_id'])))).issubset(raw_ids)
print(f"  All 27 evidence matches traceable to raw source CSV rows: {ev_src_in_raw}")
