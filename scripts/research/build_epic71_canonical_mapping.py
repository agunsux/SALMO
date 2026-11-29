import re
import pandas as pd
import numpy as np
from pathlib import Path
import json

def normalize_name(name):
    if not isinstance(name, str):
        return ""
    s = name.lower()
    s = re.sub(r"\b(fc|cf|afc|ac|sc|cd|ud|rcd|as|ss|bsc|vfb|tsv|sv|fsv|de|la|el|le)\b", "", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return s.strip()

def run_canonical_mapping():
    print("=== EXECUTING PHASE 1: CANONICAL MATCH MAPPING ===")
    
    canonical_path = Path("canonical_research_v1.parquet")
    dribble_matches_path = Path("data/providers/dribble360/normalized/matches_44899.parquet")
    team_mapping_path = Path("research/mappings/team_mapping.parquet")
    existing_match_mapping = Path("research/mappings/match_mapping.parquet")

    df_canon = pd.read_parquet(canonical_path)
    df_dribble = pd.read_parquet(dribble_matches_path)
    
    # Filter canonical matches >= 2020-08-01 (when Opta data starts)
    df_canon["match_date_str"] = pd.to_datetime(df_canon["match_date"]).dt.strftime("%Y-%m-%d")
    df_canon["norm_home"] = df_canon["home_team"].apply(normalize_name)
    df_canon["norm_away"] = df_canon["away_team"].apply(normalize_name)

    # Dribble matches preparation
    df_dribble["dribble_date_str"] = pd.to_datetime(df_dribble["date"]).dt.strftime("%Y-%m-%d")
    
    # Parse description: e.g. "Arsenal vs Chelsea"
    def parse_desc(desc):
        if isinstance(desc, str) and " vs " in desc:
            parts = desc.split(" vs ")
            return normalize_name(parts[0]), normalize_name(parts[1])
        return "", ""

    parsed = df_dribble["description"].apply(parse_desc)
    df_dribble["dribble_home"] = [p[0] for p in parsed]
    df_dribble["dribble_away"] = [p[1] for p in parsed]

    print(f"Loaded {len(df_canon):,} canonical matches and {len(df_dribble):,} Dribble360 matches.")
    
    # Build fast lookup on canonical matches
    canon_lookup = {}
    for idx, row in df_canon.iterrows():
        key = (row["match_date_str"], row["norm_home"], row["norm_away"])
        canon_lookup[key] = row["match_id"]

    # Also build existing mapping lookup if available
    existing_map = {}
    if existing_match_mapping.exists():
        df_ex = pd.read_parquet(existing_match_mapping)
        for _, r in df_ex.dropna(subset=["canonical_match_id"]).iterrows():
            existing_map[r["dribble_match_id"]] = (r["canonical_match_id"], r["match_method"], r["confidence_score"])

    # Perform mapping
    mapping_records = []
    mapped_canon_ids = set()
    exact_matches = 0
    alias_matches = 0
    unmatched_dribble = 0

    for idx, row in df_dribble.iterrows():
        d_id = row["id"]
        d_date = row["dribble_date_str"]
        h_norm = row["dribble_home"]
        a_norm = row["dribble_away"]
        d_h_score = row["home_score"]
        d_a_score = row["away_score"]
        d_slug = row.get("slug", "")

        c_id = None
        method = "UNMATCHED"
        confidence = 0.0
        status = "UNMATCHED"

        # Check existing verified golden bridge first
        if d_id in existing_map:
            c_id, orig_method, orig_conf = existing_map[d_id]
            method = orig_method
            confidence = float(orig_conf)
            status = "VERIFIED_ALIAS_MATCH" if "ALIAS" in orig_method else "EXACT_MATCH"
            alias_matches += 1
            mapped_canon_ids.add(c_id)
        else:
            # Try exact date + normalized team names
            key = (d_date, h_norm, a_norm)
            if key in canon_lookup:
                c_id = canon_lookup[key]
                method = "DATE_NORM_TEAMS_EXACT"
                confidence = 1.0
                status = "EXACT_MATCH"
                exact_matches += 1
                mapped_canon_ids.add(c_id)
            else:
                unmatched_dribble += 1

        mapping_records.append({
            "dribble_match_id": d_id,
            "canonical_match_id": c_id,
            "match_date": d_date,
            "match_slug": d_slug,
            "dribble_home": h_norm,
            "dribble_away": a_norm,
            "home_score": d_h_score,
            "away_score": d_a_score,
            "mapping_method": method,
            "match_confidence": confidence,
            "mapping_status": status
        })

    df_mapping = pd.DataFrame(mapping_records)
    out_pq = Path("data/research/epic71/EPIC71_MATCH_MAPPING.parquet")
    df_mapping.to_parquet(out_pq, index=False)
    print(f"\nMapping complete. Saved to {out_pq}.")
    print(f"Total Dribble360 matches evaluated: {len(df_mapping):,}")
    print(f"  EXACT_MATCH / VERIFIED_ALIAS_MATCH: {len(df_mapping[df_mapping['mapping_status'].isin(['EXACT_MATCH', 'VERIFIED_ALIAS_MATCH'])]):,}")
    print(f"  UNMATCHED (Cups, foreign leagues, non-Big 5): {len(df_mapping[df_mapping['mapping_status'] == 'UNMATCHED']):,}")
    print(f"Unique canonical matches covered: {len(mapped_canon_ids):,}")

    # Coverage across canonical matches >= 2020-08-01
    canon_2020 = df_canon[df_canon["match_date_str"] >= "2020-08-01"]
    covered_in_canon = canon_2020["match_id"].isin(mapped_canon_ids).sum()
    pct_canon_cov = (covered_in_canon / len(canon_2020)) * 100.0
    print(f"Canonical Big 5 matches (2020-2026) covered: {covered_in_canon:,} / {len(canon_2020):,} ({pct_canon_cov:.2f}%)")

if __name__ == "__main__":
    run_canonical_mapping()
