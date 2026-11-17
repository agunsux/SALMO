"""
SALMO.DEV — EPIC 69: Comprehensive Ledger Inventory & Completeness Audit
Branch: epic68/underdog-edge-verification
"""

import os
import glob
import json
import sqlite3
import pandas as pd
from datetime import datetime

print("================================================================================")
print("PHASE 1: LEDGER INVENTORY & RECORD ENUMERATION")
print("================================================================================")

# 1. JSONL LEDGER FILES
jsonl_files = [
    ('Live Production Ledger', 'data/verification/live_prediction_ledger.jsonl'),
    ('All Leagues Research Ledger', 'data/verification/all_leagues_research_ledger.jsonl'),
    ('Production Run Ledger', 'data/verification/production_run_ledger.jsonl'),
    ('Quarantined MW5 Pilot Ledger', 'data/verification/quarantined_mw5_pilot_ledger.jsonl'),
    ('Staging Research Only Ledger', 'data/verification/staging_research_only_ledger.jsonl'),
    ('Staging Settled Research Ledger', 'data/verification/staging_settled_research_ledger.jsonl'),
    ('FiveDollar Shadow Prediction Ledger', 'data/research/fivedollar_shadow/shadow_prediction_ledger.jsonl'),
    ('HandicapLab Sync Ledger', 'data/sync/handicaplab_sync_ledger.jsonl'),
    ('API-Football Gateway Ledger', 'data/quota/api_football_gateway_ledger.jsonl'),
]

jsonl_summary = []

for label, fpath in jsonl_files:
    if os.path.exists(fpath):
        size = os.path.getsize(fpath)
        with open(fpath, 'r', encoding='utf-8', errors='ignore') as f:
            lines = [l for l in f if l.strip()]
        
        # Parse records
        records = []
        parse_errors = 0
        for l in lines:
            try:
                records.append(json.loads(l))
            except Exception:
                parse_errors += 1
                
        # Inspect columns, leagues, date ranges
        keys = set()
        leagues = set()
        statuses = set()
        outcomes = set()
        min_date, max_date = None, None
        
        for r in records:
            keys.update(r.keys())
            lg = r.get('league') or r.get('competitionName') or r.get('leaguePrefix') or r.get('competitionId')
            if lg: leagues.add(str(lg))
            st = r.get('status') or r.get('settlementStatus') or r.get('result_status') or r.get('settlement')
            if st: statuses.add(str(st))
            out = r.get('outcome') or r.get('result')
            if out: outcomes.add(str(out))
            dt = r.get('kickoffUtc') or r.get('kickoff_utc') or r.get('matchDate') or r.get('predictionTimestamp') or r.get('createdAt')
            if dt:
                dt_str = str(dt)[:10]
                if min_date is None or dt_str < min_date: min_date = dt_str
                if max_date is None or dt_str > max_date: max_date = dt_str

        print(f"\n--- {label} ---")
        print(f"  File Path    : {fpath} ({size:,} bytes)")
        print(f"  Total Records: {len(records):,} (parse errors: {parse_errors})")
        print(f"  Date Range   : {min_date} to {max_date}")
        print(f"  Leagues ({len(leagues)}): {sorted(list(leagues))[:5]}")
        print(f"  Statuses     : {sorted(list(statuses))}")
        print(f"  Outcomes     : {sorted(list(outcomes))}")
        print(f"  Key Fields   : {sorted(list(keys))[:8]}... (total {len(keys)} fields)")
        
        jsonl_summary.append({
            'label': label, 'path': fpath, 'size': size, 'count': len(records),
            'min_date': min_date, 'max_date': max_date, 'leagues': list(leagues),
            'statuses': list(statuses), 'outcomes': list(outcomes), 'fields': len(keys)
        })
    else:
        print(f"\n--- {label} ---: FILE NOT FOUND ({fpath})")

# 2. SQLITE HARVEST LEDGER
print("\n--- SQLite Harvest Ledger ---")
sqlite_path = 'data/dribble360_archive/harvest_ledger.sqlite'
if os.path.exists(sqlite_path):
    conn = sqlite3.connect(sqlite_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [t[0] for t in cur.fetchall()]
    print(f"  Path: {sqlite_path} ({os.path.getsize(sqlite_path):,} bytes)")
    print(f"  Tables: {tables}")
    for t in tables:
        cur.execute(f"SELECT count(*) FROM {t}")
        cnt = cur.fetchone()[0]
        cur.execute(f"PRAGMA table_info({t});")
        cols = [c[1] for c in cur.fetchall()]
        print(f"    Table '{t}': {cnt:,} rows | Columns: {cols}")
    conn.close()
else:
    print("  SQLite harvest ledger missing.")

# 3. RESEARCH PARQUET & CSV LEDGERS
print("\n--- Research Parquet & CSV Datasets ---")
dataset_files = [
    ('Canonical Research v1', 'canonical_research_v1.parquet'),
    ('EPIC 67B Walk-Forward Evaluations', 'scratch/epic67b_evaluations.parquet'),
    ('Holdout 2026/2027 Normalized Dataset', 'data/research/holdout_2026_2027/dataset/holdout_2026_2027.parquet'),
    ('Holdout 2026/2027 Candidate Universe', 'scratch/epic68b_holdout_all_candidates.parquet'),
    ('EPIC 68B Holdout Evidence Ledger', 'docs/epic68/EPIC68B_HOLDOUT_EVIDENCE.csv'),
]

for label, ppath in dataset_files:
    if os.path.exists(ppath):
        if ppath.endswith('.parquet'):
            df = pd.read_parquet(ppath)
        else:
            df = pd.read_csv(ppath)
        size = os.path.getsize(ppath)
        min_date, max_date = None, None
        for c in ['match_date', 'matchDate', 'kickoff_utc', 'date']:
            if c in df.columns:
                dates = pd.to_datetime(df[c], errors='coerce').dropna()
                if len(dates) > 0:
                    min_date = dates.min().strftime('%Y-%m-%d')
                    max_date = dates.max().strftime('%Y-%m-%d')
                break
        leagues = []
        for c in ['league_id', 'league', 'competition_id', 'competitionName']:
            if c in df.columns:
                leagues = df[c].dropna().unique().tolist()
                break
        print(f"  {label:38s}: {len(df):7,d} rows | {len(df.columns):2d} cols | {size:10,d} bytes | Dates: {min_date} to {max_date} | Leagues: {len(leagues)}")
    else:
        print(f"  {label:38s}: FILE NOT FOUND ({ppath})")
