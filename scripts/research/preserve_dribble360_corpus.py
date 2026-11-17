import os
import shutil
import hashlib
import json
import time
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

def sha256_file(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def ensure_dir(path):
    os.makedirs(path, exist_ok=True)

def preserve_all():
    print("=== EXECUTING PHASE 3 & 4: PERMANENT DATA PRESERVATION & CROSS-REPO BACKUP ===")
    
    salmo_base = Path(r"C:\Users\RYZEN\.antigravity-ide\SALMO\data\providers\dribble360")
    raw_dir = salmo_base / "raw"
    norm_dir = salmo_base / "normalized"
    schemas_dir = salmo_base / "schemas"
    manifests_dir = salmo_base / "manifests"

    ensure_dir(raw_dir / "matches")
    ensure_dir(raw_dir / "teams")
    ensure_dir(raw_dir / "team_matches")
    ensure_dir(raw_dir / "captures")
    ensure_dir(norm_dir)
    ensure_dir(schemas_dir)
    ensure_dir(manifests_dir)

    handicap_harvest = Path(r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\harvest\dribble360")
    handicap_research_harvest = Path(r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\research\dribble360\harvest")
    handicap_research = Path(r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\research\dribble360")

    # 1. RAW MATCHES
    # 44,899 unique matches (Nov 1 snapshot)
    src_m44899 = handicap_harvest / "matches_2019_2020.jsonl"
    dst_m44899 = raw_dir / "matches" / "matches_master_44899.jsonl"
    if src_m44899.exists() and not dst_m44899.exists():
        print(f"Copying master matches (44,899 records) to {dst_m44899}...")
        shutil.copy2(src_m44899, dst_m44899)

    # 44,302 unique matches (Sep 30 snapshot)
    src_m44302 = handicap_research_harvest / "matches_2025_2026.jsonl"
    dst_m44302 = raw_dir / "matches" / "matches_catalog_44302.jsonl"
    if src_m44302.exists() and not dst_m44302.exists():
        print(f"Copying catalog matches (44,302 records) to {dst_m44302}...")
        shutil.copy2(src_m44302, dst_m44302)

    # 2. RAW TEAMS
    src_teams = handicap_harvest / "teams.jsonl"
    dst_teams = raw_dir / "teams" / "teams_8035.jsonl"
    if src_teams.exists() and not dst_teams.exists():
        print(f"Copying teams catalog (8,035 records) to {dst_teams}...")
        shutil.copy2(src_teams, dst_teams)

    # 3. RAW TEAM-MATCHES (70,651 distinct historical records across 6 seasons)
    tm_seasons = [
        "team_matches_2020_2021.jsonl",
        "team_matches_2021_2022.jsonl",
        "team_matches_2022_2023.jsonl",
        "team_matches_2023_2024.jsonl",
        "team_matches_2024_2025.jsonl",
        "team_matches_2025_2026.jsonl",
    ]
    for tms in tm_seasons:
        s_file = handicap_research_harvest / tms
        d_file = raw_dir / "team_matches" / tms
        if s_file.exists() and not d_file.exists():
            print(f"Copying {tms} ({s_file.stat().st_size:,} bytes) to {d_file}...")
            shutil.copy2(s_file, d_file)

    # 4. CAPTURES & CANONICAL MAPPINGS
    bridge_src = handicap_research / "canonical" / "DRIBBLE_MATCH_BRIDGE.json"
    if bridge_src.exists():
        shutil.copy2(bridge_src, raw_dir / "captures" / "DRIBBLE_MATCH_BRIDGE.json")
    team_map_src = handicap_research / "canonical" / "DRIBBLE_TEAM_MAPPING.json"
    if team_map_src.exists():
        shutil.copy2(team_map_src, raw_dir / "captures" / "DRIBBLE_TEAM_MAPPING.json")

    # Ingestion usage & quota ledgers
    usage_src = handicap_research / "dribble360_usage_ledger.jsonl"
    if usage_src.exists():
        shutil.copy2(usage_src, manifests_dir / "dribble360_usage_ledger.jsonl")
    quota_src = handicap_research / "dribble_lite_quota_ledger.jsonl"
    if quota_src.exists():
        shutil.copy2(quota_src, manifests_dir / "dribble_lite_quota_ledger.jsonl")

    # 5. NORMALIZED PARQUET DATASETS
    # Matches parquet
    pq_matches_src = handicap_harvest / "parquet" / "matches_2019_2020.parquet"
    pq_matches_dst = norm_dir / "matches_44899.parquet"
    if pq_matches_src.exists() and not pq_matches_dst.exists():
        print(f"Copying normalized matches parquet to {pq_matches_dst}...")
        shutil.copy2(pq_matches_src, pq_matches_dst)

    # Teams parquet
    pq_teams_src = handicap_harvest / "parquet" / "teams.parquet"
    pq_teams_dst = norm_dir / "teams_8035.parquet"
    if pq_teams_src.exists() and not pq_teams_dst.exists():
        print(f"Copying normalized teams parquet to {pq_teams_dst}...")
        shutil.copy2(pq_teams_src, pq_teams_dst)

    # Build unified normalized team_matches_70651.parquet from the 6 raw jsonl files
    pq_tm_dst = norm_dir / "team_matches_70651.parquet"
    if not pq_tm_dst.exists():
        print("Building unified team_matches_70651.parquet from the 6 historical seasons...")
        all_tm_rows = []
        for tms in tm_seasons:
            f_path = raw_dir / "team_matches" / tms
            print(f"  Reading {tms}...")
            with open(f_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        all_tm_rows.append(json.loads(line))
        print(f"Total rows collected: {len(all_tm_rows):,}. Converting to DataFrame...")
        df_tm = pd.DataFrame(all_tm_rows)
        print(f"DataFrame shape: {df_tm.shape}. Writing compressed Parquet...")
        df_tm.to_parquet(pq_tm_dst, index=False, compression="zstd")
        print(f"Saved {pq_tm_dst} ({pq_tm_dst.stat().st_size:,} bytes).")

    # 6. SCHEMAS & FIELD DICTIONARIES
    print("Generating schema dictionaries...")
    # Schema for matches
    with open(dst_m44899, "r", encoding="utf-8") as f:
        sample_match = json.loads(f.readline())
    matches_schema = {
        "dataset": "dribble360_matches",
        "total_records": 44899,
        "fields_count": len(sample_match),
        "fields": {k: type(v).__name__ for k, v in sample_match.items()},
        "description": "Historical matches catalog with scores, dates, status, and venue/season IDs."
    }
    with open(schemas_dir / "dribble_matches_schema.json", "w", encoding="utf-8") as f:
        json.dump(matches_schema, f, indent=2)

    # Schema for teams
    with open(dst_teams, "r", encoding="utf-8") as f:
        sample_team = json.loads(f.readline())
    teams_schema = {
        "dataset": "dribble360_teams",
        "total_records": 8035,
        "fields_count": len(sample_team),
        "fields": {k: type(v).__name__ for k, v in sample_team.items()},
        "description": "Global teams catalog with team names, codes, countries, and IDs."
    }
    with open(schemas_dir / "dribble_teams_schema.json", "w", encoding="utf-8") as f:
        json.dump(teams_schema, f, indent=2)

    # Schema for team_matches (303 fields)
    sample_tm_file = raw_dir / "team_matches" / "team_matches_2025_2026.jsonl"
    with open(sample_tm_file, "r", encoding="utf-8") as f:
        sample_tm = json.loads(f.readline())
    tm_schema = {
        "dataset": "dribble360_team_matches",
        "total_records": 70651,
        "fields_count": len(sample_tm),
        "fields": {k: type(v).__name__ for k, v in sample_tm.items()},
        "opta_feature_highlights": [
            "expected_goals", "total_scoring_att", "ontarget_scoring_att", "blocked_scoring_att",
            "goals_conceded", "clean_sheet", "touches_in_opp_box", "possession_percentage",
            "accurate_pass", "total_pass", "won_tackle", "total_tackle", "interception"
        ],
        "description": "Comprehensive Opta-grade match statistics for both teams across 6 seasons."
    }
    with open(schemas_dir / "dribble_team_matches_303_fields_schema.json", "w", encoding="utf-8") as f:
        json.dump(tm_schema, f, indent=2)

    # 7. INDEPENDENT PHYSICAL BACKUP ON DRIVE D:
    vault_d = Path(r"D:\SALMO_Backups\dribble360_vault_20261118")
    ensure_dir(vault_d)
    print(f"\nMirroring preserved corpus to independent physical drive D: ({vault_d})...")
    
    # Copy directory tree
    for sub in ["raw", "normalized", "schemas", "manifests"]:
        src_sub = salmo_base / sub
        dst_sub = vault_d / sub
        ensure_dir(dst_sub)
        for item in src_sub.rglob("*"):
            if item.is_file():
                rel = item.relative_to(src_sub)
                target = dst_sub / rel
                ensure_dir(target.parent)
                if not target.exists() or target.stat().st_size != item.stat().st_size:
                    shutil.copy2(item, target)

    print("Independent backup on D: completed successfully.")

    # 8. MASTER MANIFEST GENERATION
    print("\nGenerating master cryptographic manifest...")
    manifest_records = []
    total_preserved_bytes = 0

    for item in salmo_base.rglob("*"):
        if item.is_file():
            sz = item.stat().st_size
            total_preserved_bytes += sz
            rel_p = str(item.relative_to(salmo_base)).replace("\\", "/")
            h = sha256_file(item)
            manifest_records.append({
                "relative_path": rel_p,
                "size_bytes": sz,
                "sha256": h,
                "category": rel_p.split("/")[0],
                "last_modified_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(item.stat().st_mtime))
            })

    master_manifest = {
        "manifest_version": "2.0.0",
        "epic": "EPIC 70",
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "salmo_location": str(salmo_base),
        "drive_d_backup_location": str(vault_d),
        "total_files": len(manifest_records),
        "total_bytes": total_preserved_bytes,
        "ground_truth_entities": {
            "unique_matches": 44899,
            "unique_teams": 8035,
            "team_matches_records": 70651,
            "unique_matches_with_opta_stats": 35197,
            "seasons_covered": ["2020/2021", "2021/2022", "2022/2023", "2023/2024", "2024/2025", "2025/2026", "2026/2027"],
            "opta_feature_fields_per_team_match": 303
        },
        "artifacts": manifest_records
    }

    manifest_path = manifests_dir / "EPIC70_BACKUP_MANIFEST.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(master_manifest, f, indent=2)

    # Also mirror manifest to D:
    shutil.copy2(manifest_path, vault_d / "manifests" / "EPIC70_BACKUP_MANIFEST.json")
    print(f"Master manifest written to {manifest_path} and mirrored to Drive D: ({len(manifest_records)} files, {total_preserved_bytes:,} bytes).")

if __name__ == "__main__":
    preserve_all()
