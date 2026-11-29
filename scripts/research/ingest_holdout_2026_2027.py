"""
SALMO.DEV — EPIC 68B: Holdout Ingestion & Manifest Generation (2026/2027 Season)
Branch: epic68/underdog-edge-verification
"""

import os
import csv
import json
import hashlib
import urllib.request
from datetime import datetime, timezone
import pandas as pd

HOLDOUT_DIR = os.path.abspath(os.path.join(".", "data", "research", "holdout_2026_2027"))
RAW_DIR = os.path.join(HOLDOUT_DIR, "raw")
DATASET_DIR = os.path.join(HOLDOUT_DIR, "dataset")

os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(DATASET_DIR, exist_ok=True)

DIV_CONFIG = [
    ('E0', 'ENG-PL', 'Premier League', 'England'),
    ('SP1', 'ESP-LALIGA', 'La Liga', 'Spain'),
    ('D1', 'DEU-BUNDESLIGA', 'Bundesliga', 'Germany'),
    ('I1', 'ITA-SERIEA', 'Serie A', 'Italy'),
    ('F1', 'FRA-LIGUE1', 'Ligue 1', 'France'),
]

headers_web = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) SALMO-Research/1.0'}

manifest_entries = []

print("=== DOWNLOADING 2026/2027 HOLDOUT DATA FROM FOOTBALL-DATA.CO.UK ===")
import time

for div, lg_id, lg_name, country in DIV_CONFIG:
    url = f"https://www.football-data.co.uk/mmz4281/2627/{div}.csv"
    dest = os.path.join(RAW_DIR, f"2026-2027_{div}.csv")
    
    print(f"Fetching {url} -> {os.path.basename(dest)}...")
    req = urllib.request.Request(url, headers=headers_web)
    
    content = None
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read()
                break
        except Exception as e:
            print(f"  Attempt {attempt} failed: {e}. Retrying...")
            time.sleep(2)
            
    if content is None:
        raise RuntimeError(f"Failed to fetch {url} after 3 attempts.")
        
    with open(dest, "wb") as f_out:
        f_out.write(content)
            
    sha = hashlib.sha256(content).hexdigest().upper()
    size = len(content)
    lines = content.decode('utf-8', errors='ignore').splitlines()
    rows = len(lines) - 1 # header excluded
    
    print(f"  ✓ Saved {rows} fixtures ({size:,} bytes, SHA-256: {sha})")
    manifest_entries.append({
        'div': div,
        'league_id': lg_id,
        'league_name': lg_name,
        'country': country,
        'season': '2026-2027',
        'raw_filename': os.path.basename(dest),
        'file_size_bytes': size,
        'sha256': sha,
        'fixture_rows': rows,
        'source_url': url,
        'downloaded_at_utc': datetime.now(timezone.utc).isoformat()
    })

manifest_path = os.path.join(HOLDOUT_DIR, "holdout_2026_2027_raw_manifest.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump({'season': '2026-2027', 'files': manifest_entries}, f, indent=2)

print(f"\nManifest successfully written to {manifest_path}")
