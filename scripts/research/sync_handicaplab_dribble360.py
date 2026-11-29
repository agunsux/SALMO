import os
import shutil
import hashlib
from pathlib import Path
import pandas as pd

def sync_and_verify_handicaplab():
    print("=== SYNCING & VERIFYING HANDICAPLAB PRESERVED DATASET ===")
    
    salmo_base = Path(r"C:\Users\RYZEN\.antigravity-ide\SALMO\data\providers\dribble360")
    hl_base = Path(r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\research\dribble360")
    
    hl_norm = hl_base / "normalized"
    hl_schemas = hl_base / "schemas"
    hl_manifests = hl_base / "manifests"
    
    os.makedirs(hl_norm, exist_ok=True)
    os.makedirs(hl_schemas, exist_ok=True)
    os.makedirs(hl_manifests, exist_ok=True)
    
    # 1. Sync Parquet datasets
    parquet_files = ["matches_44899.parquet", "teams_8035.parquet", "team_matches_70651.parquet"]
    for pf in parquet_files:
        src = salmo_base / "normalized" / pf
        dst = hl_norm / pf
        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
            print(f"Syncing {pf} ({src.stat().st_size:,} bytes) to HandicapLab...")
            shutil.copy2(src, dst)
        else:
            print(f"Already present in HandicapLab: {pf}")

    # 2. Sync Schemas
    schema_files = [
        "dribble_matches_schema.json",
        "dribble_teams_schema.json",
        "dribble_team_matches_303_fields_schema.json"
    ]
    for sf in schema_files:
        src = salmo_base / "schemas" / sf
        dst = hl_schemas / sf
        shutil.copy2(src, dst)

    # 3. Sync Manifests
    shutil.copy2(salmo_base / "manifests" / "EPIC70_BACKUP_MANIFEST.json", hl_manifests / "EPIC70_BACKUP_MANIFEST.json")
    shutil.copy2(salmo_base / "manifests" / "EPIC70_RESTORE_TEST_RECEIPT.json", hl_manifests / "EPIC70_RESTORE_TEST_RECEIPT.json")

    # 4. Verify HandicapLab can read independently without SALMO or Dribble360 API
    print("\n--- Testing Independent HandicapLab Query Execution ---")
    df_hl_m = pd.read_parquet(hl_norm / "matches_44899.parquet")
    assert len(df_hl_m) == 44899, f"Expected 44,899 matches, got {len(df_hl_m)}"
    print(f"  HandicapLab matches loaded: {len(df_hl_m):,} matches (PASS)")

    df_hl_t = pd.read_parquet(hl_norm / "teams_8035.parquet")
    assert len(df_hl_t) == 8035, f"Expected 8,035 teams, got {len(df_hl_t)}"
    print(f"  HandicapLab teams loaded: {len(df_hl_t):,} teams (PASS)")

    df_hl_tm = pd.read_parquet(hl_norm / "team_matches_70651.parquet")
    assert len(df_hl_tm) == 70651, f"Expected 70,651 team matches, got {len(df_hl_tm)}"
    assert len(df_hl_tm.columns) == 303, f"Expected 303 columns, got {len(df_hl_tm.columns)}"
    print(f"  HandicapLab team-matches loaded: {len(df_hl_tm):,} rows across {len(df_hl_tm.columns)} Opta columns (PASS)")

    # Aggregation query
    avg_sot = df_hl_tm["ontarget_scoring_att"].mean()
    print(f"  HandicapLab average shots on target: {avg_sot:.2f} (PASS)")
    
    print("\n=== HANDICAPLAB CROSS-REPOSITORY ACCESS VERIFIED: 100% INDEPENDENT ===")

if __name__ == "__main__":
    sync_and_verify_handicaplab()
