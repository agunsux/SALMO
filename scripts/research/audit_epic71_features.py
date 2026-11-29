import json
import pandas as pd
import numpy as np
from pathlib import Path

def audit_features():
    print("=== EXECUTING PHASE 2 & 3: FEATURE AVAILABILITY & INTELLIGENCE AUDIT ===")
    
    tm_path = Path("data/providers/dribble360/normalized/team_matches_70651.parquet")
    df_tm = pd.read_parquet(tm_path)
    print(f"Loaded {len(df_tm):,} team-match records across {len(df_tm.columns)} columns.")

    # Deduplicate by (team_id, match_id)
    df_tm = df_tm.drop_duplicates(subset=["team_id", "match_id"], keep="last")
    print(f"Deduplicated to {len(df_tm):,} unique observations.")

    # Exclude metadata columns
    metadata_cols = {"match_id", "team_id", "side", "formation", "last_updated", "id"}
    feature_cols = [c for c in df_tm.columns if c not in metadata_cols]
    print(f"Total candidate statistical attributes: {len(feature_cols)}")

    # Family mapping keywords
    families = {
        "xG & Chance Quality": ["xg", "expected", "big_chance", "chance_created", "open_play_pass"],
        "Shot Volume & Accuracy": ["scoring_att", "ontarget", "shot", "attempt", "blocked_scoring", "post"],
        "Box Entries & Dangerous Attacks": ["box", "touches_in_opp", "penalty_area", "deep_completion", "cross"],
        "Possession & Territory": ["possession", "touches", "pass_percentage", "final_third", "half"],
        "Passing & Progression": ["pass", "through_ball", "long_pass", "backward", "forward"],
        "Defensive Actions": ["tackle", "interception", "clearance", "blocked_pass", "clean_sheet", "goals_conceded", "foul"],
        "Pressing & Recoveries": ["recovery", "ball_recovery", "duel", "ground_duel", "aerial"],
        "Set Pieces": ["corner", "free_kick", "fk_", "penalty_conceded", "penalty_won", "throw_in"],
        "Goalkeeper Performance": ["save", "keeper", "diving", "smother", "claims"],
        "Discipline & Other": ["card", "red", "yellow", "offside", "error"]
    }

    def assign_family(col):
        c_low = col.lower()
        for fam, kw_list in families.items():
            for kw in kw_list:
                if kw in c_low:
                    return fam
        return "Other / Secondary"

    catalog = []
    availability_records = []
    
    for c in feature_cols:
        s = df_tm[c]
        non_null_cnt = s.notna().sum()
        miss_rate = 1.0 - (non_null_cnt / len(df_tm))
        fam = assign_family(c)
        
        # Numeric stats if numeric
        is_num = pd.api.types.is_numeric_dtype(s)
        var = float(s.var()) if is_num and non_null_cnt > 1 else 0.0
        is_const = (var == 0.0) if is_num else False
        outlier_rate = 0.0
        if is_num and non_null_cnt > 10:
            mean = s.mean()
            std = s.std()
            if std > 0:
                outlier_rate = float(((s - mean).abs() > 3 * std).mean())

        # Leakage risk classification:
        # ALL raw stats in team_matches are POST-MATCH match outcome stats!
        # If used directly for the same match: CRITICAL LEAKAGE.
        # If aggregated strictly as prior rolling average (t-1): VALID PRE-MATCH.
        catalog.append({
            "feature_name": c,
            "family": fam,
            "data_type": str(s.dtype),
            "non_null_count": int(non_null_cnt),
            "missing_rate_pct": round(miss_rate * 100, 2),
            "variance": round(var, 4),
            "is_constant": bool(is_const),
            "outlier_rate_pct": round(outlier_rate * 100, 2),
            "raw_leakage_risk": "CRITICAL_SAME_MATCH_OUTCOME (Must strictly use t-1 rolling lags)",
            "temporal_availability": "POST_MATCH_OBSERVATION",
            "rolling_usability": "APPROVED" if (miss_rate < 0.60 and not is_const) else "REJECTED_SPARSE_OR_CONST"
        })

        availability_records.append({
            "feature_name": c,
            "family": fam,
            "source_missing_rate": round(miss_rate, 4),
            "approved_for_rolling": bool(miss_rate < 0.60 and not is_const),
            "earliest_valid_timestamp": "T_kickoff (available only for matches strictly > T_match)"
        })

    # Save feature catalog and availability parquet
    df_cat = pd.DataFrame(catalog)
    df_avail = pd.DataFrame(availability_records)
    
    out_avail = Path("data/research/epic71/EPIC71_FEATURE_AVAILABILITY.parquet")
    df_avail.to_parquet(out_avail, index=False)
    print(f"Saved feature availability table to {out_avail} ({len(df_avail)} features).")

    # Family summary
    fam_summary = df_cat["family"].value_counts().to_dict()
    print("\nFeature Family Breakdown:")
    for fam, cnt in fam_summary.items():
        approved_cnt = len(df_cat[(df_cat["family"] == fam) & (df_cat["rolling_usability"] == "APPROVED")])
        print(f"  {fam}: {cnt} total attributes | {approved_cnt} approved for rolling lag features")

    # Summary json
    with open("docs/epic71/EPIC71_FEATURE_QUALITY_REPORT.json", "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2)
    print("Saved feature quality report json.")

if __name__ == "__main__":
    audit_features()
