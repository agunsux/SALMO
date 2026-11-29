import json
import os
import hashlib
from collections import Counter
import pandas as pd

def check_jsonl_dataset(filepath, id_key="id"):
    total = 0
    unique_ids = set()
    dates = []
    seasons = set()
    competitions = set()
    sample_record = None

    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                data = json.loads(line)
                if sample_record is None:
                    sample_record = data
                if id_key in data:
                    unique_ids.add(data[id_key])
                if "date" in data and data["date"]:
                    dates.append(data["date"][:10])
                if "season_id" in data:
                    seasons.add(data["season_id"])
                if "season" in data:
                    seasons.add(data["season"])
                if "league_id" in data:
                    competitions.add(data["league_id"])
                if "competition" in data:
                    competitions.add(data["competition"])
            except Exception:
                pass

    min_date = min(dates) if dates else None
    max_date = max(dates) if dates else None
    return {
        "file": os.path.basename(filepath),
        "total_lines": total,
        "unique_ids": len(unique_ids),
        "min_date": min_date,
        "max_date": max_date,
        "unique_seasons": len(seasons),
        "unique_competitions": len(competitions),
        "field_count": len(sample_record.keys()) if sample_record else 0,
        "sample_fields": list(sample_record.keys())[:10] if sample_record else []
    }

def run_reconciliation():
    print("=== RECONCILING DRIBBLE360 CLAIMS ===")
    
    # 1. Inspect the 310,114 matches files in HandicapLab/data/research/dribble360/harvest/
    res_harvest = r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\research\dribble360\harvest"
    matches_files = [f"matches_{y}_{int(y)+1}.jsonl" for y in range(2019, 2026)]
    
    print("\n--- Auditing 7 seasonal matches files (Claim: 310,114 matches) ---")
    match_file_stats = []
    hashes = set()
    for mf in matches_files:
        fp = os.path.join(res_harvest, mf)
        if os.path.exists(fp):
            h = hashlib.sha256(open(fp, "rb").read()).hexdigest()
            hashes.add(h)
            st = check_jsonl_dataset(fp, "id")
            st["sha256"] = h
            match_file_stats.append(st)
            print(f"  {mf}: lines={st['total_lines']}, unique_ids={st['unique_ids']}, dates={st['min_date']} to {st['max_date']}, sha256={h[:12]}...")

    print(f"Total lines across 7 files: {sum(s['total_lines'] for s in match_file_stats)}")
    print(f"Distinct SHA-256 hashes across 7 files: {len(hashes)}")
    if len(hashes) == 1:
        print(">> CRITICAL FINDING: All 7 files are byte-for-byte identical duplicates!")
        print(f">> True unique match count in this catalog: {match_file_stats[0]['unique_ids']}")

    # 2. Inspect the 70,651 team-match records files
    print("\n--- Auditing 6 team_matches files (Claim: 70,651 records) ---")
    tm_files = [f"team_matches_{y}_{int(y)+1}.jsonl" for y in range(2019, 2026)]
    tm_stats = []
    all_tm_ids = set()
    all_match_ids = set()
    total_tm_lines = 0
    total_tm_bytes = 0

    for tmf in tm_files:
        fp = os.path.join(res_harvest, tmf)
        if os.path.exists(fp):
            sz = os.path.getsize(fp)
            total_tm_bytes += sz
            if sz == 0:
                print(f"  {tmf}: 0 bytes (empty stub)")
                continue
            h = hashlib.sha256(open(fp, "rb").read()).hexdigest()
            # check lines and IDs
            lines = 0
            file_tm_ids = set()
            file_match_ids = set()
            sample_rec = None
            with open(fp, "r", encoding="utf-8") as f:
                for line in f:
                    lines += 1
                    data = json.loads(line)
                    if sample_rec is None: sample_rec = data
                    # team match unique key: (team_id, match_id) or id
                    t_id = data.get("team_id")
                    m_id = data.get("match_id")
                    rec_id = data.get("id") or f"{t_id}_{m_id}"
                    file_tm_ids.add(rec_id)
                    all_tm_ids.add(rec_id)
                    if m_id:
                        file_match_ids.add(m_id)
                        all_match_ids.add(m_id)
            total_tm_lines += lines
            print(f"  {tmf}: sz={sz:,}B, lines={lines:,}, unique_tm={len(file_tm_ids):,}, unique_matches={len(file_match_ids):,}, fields={len(sample_rec.keys()) if sample_rec else 0}, sha256={h[:12]}...")

    print(f"Total lines across team_matches: {total_tm_lines:,}")
    print(f"Total bytes across team_matches: {total_tm_bytes:,} bytes (~{total_tm_bytes/(1024*1024):.1f} MB)")
    print(f"Total unique team-match records: {len(all_tm_ids):,}")
    print(f"Total unique parent matches referenced: {len(all_match_ids):,}")

    # 3. Inspect November 1 Harvest (EPIC 92)
    print("\n--- Auditing November 1 Harvest in HandicapLab/data/harvest/dribble360/ ---")
    nov_harvest = r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\harvest\dribble360"
    for item in ["matches_2019_2020.jsonl", "teams.jsonl", "team_matches.jsonl"]:
        fp = os.path.join(nov_harvest, item)
        if os.path.exists(fp):
            sz = os.path.getsize(fp)
            lines = 0
            unique_ids = set()
            with open(fp, "r", encoding="utf-8") as f:
                for line in f:
                    lines += 1
                    try:
                        d = json.loads(line)
                        if "id" in d: unique_ids.add(d["id"])
                    except: pass
            print(f"  {item}: sz={sz:,}B, lines={lines:,}, unique_ids={len(unique_ids):,}")

if __name__ == "__main__":
    run_reconciliation()
