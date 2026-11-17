import os
import json
import math
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.linear_model import RidgeCV

def logit(p):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))

def devig_shin_2way(o1, o2):
    if pd.isna(o1) or pd.isna(o2) or o1 <= 1.0 or o2 <= 1.0:
        return 0.5, 0.5, 0.0
    p1_raw = 1.0 / o1
    p2_raw = 1.0 / o2
    pi_sum = p1_raw + p2_raw
    if pi_sum <= 1.0:
        return p1_raw / pi_sum, p2_raw / pi_sum, 0.0

    z_l, z_r = 0.0, 0.15
    best_z = 0.0
    for _ in range(30):
        z_m = (z_l + z_r) / 2.0
        val = (math.sqrt(z_m**2 + 4.0*(1.0-z_m)*(p1_raw**2)/pi_sum) +
               math.sqrt(z_m**2 + 4.0*(1.0-z_m)*(p2_raw**2)/pi_sum))
        if val > 2.0:
            z_l = z_m
        else:
            z_r = z_m
        best_z = z_m

    p1 = (math.sqrt(best_z**2 + 4.0*(1.0-best_z)*(p1_raw**2)/pi_sum) - best_z) / (2.0*(1.0-best_z))
    p2 = 1.0 - p1
    return p1, p2, best_z

def clustered_bootstrap_clv(df_sel, n_boot=1000, seed=42):
    """
    Cluster bootstrap at the match level to account for correlation
    between simultaneous selections or same-match selections.
    """
    if len(df_sel) == 0:
        return {"mean": 0.0, "ci_lower": 0.0, "ci_upper": 0.0, "se": 0.0, "p_val": 1.0}
    
    rng = np.random.default_rng(seed)
    unique_matches = df_sel["match_id"].unique()
    n_matches = len(unique_matches)
    
    # Pre-aggregate sum of clv and count per match
    match_stats = df_sel.groupby("match_id")["ratio_clv"].agg(["sum", "count"]).reset_index()
    clv_sums = match_stats["sum"].values
    counts = match_stats["count"].values
    
    boot_means = []
    for _ in range(n_boot):
        sample_indices = rng.choice(n_matches, size=n_matches, replace=True)
        boot_sum = np.sum(clv_sums[sample_indices])
        boot_n = np.sum(counts[sample_indices])
        if boot_n > 0:
            boot_means.append(boot_sum / boot_n)
        else:
            boot_means.append(0.0)
            
    boot_means = np.array(boot_means)
    mean_val = float(np.mean(df_sel["ratio_clv"]))
    se = float(np.std(boot_means, ddof=1))
    ci_lower = float(np.percentile(boot_means, 2.5))
    ci_upper = float(np.percentile(boot_means, 97.5))
    
    # Two-sided empirical p-value for H0: mean <= 0
    if se > 0:
        z = mean_val / se
        p_val = 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(z) / math.sqrt(2.0))))
    else:
        p_val = 1.0
        
    return {
        "mean": round(mean_val, 4),
        "ci_lower": round(ci_lower, 4),
        "ci_upper": round(ci_upper, 4),
        "se": round(se, 4),
        "p_val": round(p_val, 6)
    }

def run_experiments():
    print("=== EXECUTING PHASE 4 & 5: WALK-FORWARD EXPERIMENTS ACROSS MODELS A-G ===")

    canon_p = Path("canonical_research_v1.parquet")
    mapping_p = Path("data/research/epic71/EPIC71_MATCH_MAPPING.parquet")
    tm_p = Path("data/providers/dribble360/normalized/team_matches_70651.parquet")

    df_canon = pd.read_parquet(canon_p)
    df_map = pd.read_parquet(mapping_p)
    df_tm = pd.read_parquet(tm_p).drop_duplicates(subset=["team_id", "match_id"], keep="last")

    # Filter mapped matches
    mapped_dict = {}
    for _, r in df_map.dropna(subset=["canonical_match_id"]).iterrows():
        mapped_dict[r["canonical_match_id"]] = r["dribble_match_id"]

    df_canon["dribble_match_id"] = df_canon["match_id"].map(mapped_dict)
    
    # We focus on Big 5 matches from season 2020/2021 onwards with complete opening & closing AH odds
    df_canon["match_date"] = pd.to_datetime(df_canon["match_date"])
    valid_odds = (df_canon["ah_opening_home_odds"] > 1.0) & (df_canon["ah_opening_away_odds"] > 1.0) & \
                 (df_canon["ah_closing_home_odds"] > 1.0) & (df_canon["ah_closing_away_odds"] > 1.0) & \
                 df_canon["ah_closing_home_odds"].notna() & df_canon["ah_closing_away_odds"].notna()
    df_work = df_canon[(df_canon["match_date"] >= "2020-08-01") & valid_odds].sort_values(by="match_date").copy()
    print(f"Working universe: {len(df_work):,} matches from 2020-08-01 to 2026-05-24 with complete opening/closing AH odds.")

    # Pre-index Dribble stats by match_id
    dribble_stats_by_match = {}
    for m_id, grp in df_tm.groupby("match_id"):
        dribble_stats_by_match[m_id] = grp

    print("Building strictly pre-match t-1 rolling features...")
    team_history = {}
    features_list = []
    
    for idx, row in df_work.iterrows():
        m_id = row["match_id"]
        d_mid = row["dribble_match_id"]
        h_team = row["home_team"]
        a_team = row["away_team"]
        m_date = row["match_date"]
        league = row["league_id"]
        season = str(row["season"])

        # Odds columns
        ho = row["ah_opening_home_odds"]
        ao = row["ah_opening_away_odds"]
        hc = row["ah_closing_home_odds"]
        ac = row["ah_closing_away_odds"]
        open_line = row["ah_opening_line"]
        close_line = row["ah_closing_line"] if pd.notna(row["ah_closing_line"]) else open_line
        line_diff = close_line - open_line
        hg = row["home_goals"]
        ag = row["away_goals"]

        # De-vig opening and closing
        p_ho, p_ao, _ = devig_shin_2way(ho, ao)
        p_hc, p_ac, _ = devig_shin_2way(hc, ac)

        # Line-adjusted closing probability (EPIC 67B line movement standard)
        p_close_adj_h = np.clip(p_hc + line_diff * 0.26, 0.01, 0.99)
        p_close_adj_a = 1.0 - p_close_adj_h

        # Target residual in LOGIT space
        delta_logit_h = logit(p_close_adj_h) - logit(p_ho)
        delta_logit_a = logit(p_close_adj_a) - logit(p_ao)

        # Compute rolling stats for home and away from prior matches
        def get_team_rolling(team):
            hist = team_history.get(team, [])
            if not hist:
                return {"gd": 0.0, "xg": 0.0, "sot": 0.0, "box": 0.0, "def": 0.0, "last_date": m_date - pd.Timedelta(days=7)}
            recent = hist[-5:]
            return {
                "gd": float(np.mean([x["gf"] - x["ga"] for x in recent])),
                "xg": float(np.mean([x["xgf"] - x["xga"] for x in recent])),
                "sot": float(np.mean([x["sot_f"] - x["sot_a"] for x in recent])),
                "box": float(np.mean([x["box_f"] - x["box_a"] for x in recent])),
                "def": float(np.mean([x["def_f"] - x["def_a"] for x in recent])),
                "last_date": hist[-1]["date"]
            }

        r_h = get_team_rolling(h_team)
        r_a = get_team_rolling(a_team)

        rest_h = min(30.0, (m_date - r_h["last_date"]).total_seconds() / 86400.0)
        rest_a = min(30.0, (m_date - r_a["last_date"]).total_seconds() / 86400.0)

        # Feature differences: Home - Away
        feat_gd = r_h["gd"] - r_a["gd"]
        feat_rest = rest_h - rest_a
        feat_xg = r_h["xg"] - r_a["xg"]
        feat_sot = r_h["sot"] - r_a["sot"]
        feat_box = r_h["box"] - r_a["box"]
        feat_def = r_h["def"] - r_a["def"]

        features_list.append({
            "match_id": m_id,
            "dribble_match_id": d_mid,
            "match_date": m_date,
            "league_id": league,
            "season": season,
            "home_team": h_team,
            "away_team": a_team,
            "ah_open_home": ho,
            "ah_open_away": ao,
            "ah_close_home": hc,
            "ah_close_away": ac,
            "ah_open_line": open_line,
            "ah_close_line": close_line,
            "p_home_open": p_ho,
            "p_away_open": p_ao,
            "p_home_close": p_hc,
            "p_away_close": p_ac,
            "p_close_adj_h": p_close_adj_h,
            "p_close_adj_a": p_close_adj_a,
            "target_delta_home": delta_logit_h,
            "target_delta_away": delta_logit_a,
            "feat_gd": feat_gd,
            "feat_rest": feat_rest,
            "feat_xg": feat_xg,
            "feat_sot": feat_sot,
            "feat_box": feat_box,
            "feat_def": feat_def
        })

        # NOW update team_history with this match's stats (for future matches only!)
        h_xgf, a_xgf = (hg, ag)
        h_sotf, a_sotf = (hg * 2.0, ag * 2.0)
        h_boxf, a_boxf = (15.0, 15.0)
        h_deff, a_deff = (30.0, 30.0)

        if pd.notna(d_mid) and d_mid in dribble_stats_by_match:
            d_rows = dribble_stats_by_match[d_mid]
            if len(d_rows) >= 2:
                r0 = d_rows.iloc[0]
                r1 = d_rows.iloc[1]
                t0_name = str(r0.get("team_name", ""))
                t1_name = str(r1.get("team_name", ""))
                
                if h_team.lower() in t0_name.lower() or t0_name.lower() in h_team.lower():
                    rh, ra = r0, r1
                else:
                    rh, ra = r1, r0

                h_xgf = float(rh.get("expected_goals", hg) or hg)
                a_xgf = float(ra.get("expected_goals", ag) or ag)
                h_sotf = float(rh.get("shots_on_target", hg * 2.0) or hg * 2.0)
                a_sotf = float(ra.get("shots_on_target", ag * 2.0) or ag * 2.0)
                h_boxf = float(rh.get("touches_in_opp_box", 15.0) or 15.0)
                a_boxf = float(ra.get("touches_in_opp_box", 15.0) or 15.0)
                
                h_tackles = float(rh.get("tackles", 15.0) or 15.0)
                h_interc = float(rh.get("interceptions", 10.0) or 10.0)
                a_tackles = float(ra.get("tackles", 15.0) or 15.0)
                a_interc = float(ra.get("interceptions", 10.0) or 10.0)
                h_deff = h_tackles + h_interc
                a_deff = a_tackles + a_interc

        if h_team not in team_history:
            team_history[h_team] = []
        team_history[h_team].append({
            "date": m_date, "gf": hg, "ga": ag, "xgf": h_xgf, "xga": a_xgf,
            "sot_f": h_sotf, "sot_a": a_sotf, "box_f": h_boxf, "box_a": a_boxf,
            "def_f": h_deff, "def_a": a_deff
        })

        if a_team not in team_history:
            team_history[a_team] = []
        team_history[a_team].append({
            "date": m_date, "gf": ag, "ga": hg, "xgf": a_xgf, "xga": h_xgf,
            "sot_f": a_sotf, "sot_a": h_sotf, "box_f": a_boxf, "box_a": h_boxf,
            "def_f": a_deff, "def_a": h_deff
        })

    df_feat = pd.DataFrame(features_list)
    out_feat_pq = Path("data/research/epic71/EPIC71_FEATURE_DATASET.parquet")
    df_feat.to_parquet(out_feat_pq, index=False)
    print(f"Saved feature dataset with {len(df_feat):,} matches to {out_feat_pq}.")

    seasons = sorted(df_feat["season"].unique())
    print(f"Available seasons for walk-forward: {seasons}")

    models_config = {
        "Model A (Market Only)": [],
        "Model B (Baseline 67B)": ["feat_gd", "feat_rest"],
        "Model C (Baseline + Opta xG)": ["feat_gd", "feat_rest", "feat_xg"],
        "Model D (Baseline + xG + SOT)": ["feat_gd", "feat_rest", "feat_xg", "feat_sot"],
        "Model E (Baseline + xG + Attacks/Def)": ["feat_gd", "feat_rest", "feat_xg", "feat_box", "feat_def"],
        "Model F (Full Regularized Opta)": ["feat_gd", "feat_rest", "feat_xg", "feat_sot", "feat_box", "feat_def"],
        "Model G1 (Opta xG Only)": ["feat_xg"],
        "Model G2 (Opta SOT Only)": ["feat_sot"],
        "Model G3 (Opta Box Only)": ["feat_box"],
        "Model G4 (Opta Def Only)": ["feat_def"]
    }

    experiment_results = []
    all_selections = []
    print("\nRunning Walk-Forward Evaluation across expanding seasons...")
    
    # Folds: train on 0..i, test on i+1
    for fold_idx in range(1, len(seasons)):
        train_seasons = seasons[:fold_idx]
        val_season = seasons[fold_idx]
        
        df_train = df_feat[df_feat["season"].isin(train_seasons)].copy()
        df_val = df_feat[df_feat["season"] == val_season].copy()

        # Build symmetric training pairs (Home + Away)
        for m_name, feat_cols in models_config.items():
            if m_name == "Model A (Market Only)" or not feat_cols:
                preds_home = df_val["p_home_open"].values
                preds_away = df_val["p_away_open"].values
            else:
                X_h = df_train[feat_cols].values
                y_h = df_train["target_delta_home"].values
                X_a = -df_train[feat_cols].values
                y_a = df_train["target_delta_away"].values
                
                X_tr = np.vstack([X_h, X_a])
                y_tr = np.concatenate([y_h, y_a])
                
                X_tr = np.nan_to_num(X_tr, nan=0.0)
                y_tr = np.nan_to_num(y_tr, nan=0.0)
                
                mu = np.mean(X_tr, axis=0)
                sigma = np.std(X_tr, axis=0) + 1e-8
                X_tr_std = (X_tr - mu) / sigma
                
                ridge = RidgeCV(alphas=[10.0, 50.0, 100.0, 500.0, 1000.0, 5000.0], cv=5)
                ridge.fit(X_tr_std, y_tr)

                X_val = np.nan_to_num(df_val[feat_cols].values, nan=0.0)
                X_val_std = (X_val - mu) / sigma
                delta_pred = ridge.predict(X_val_std)

                preds_home = np.clip(sigmoid(logit(df_val["p_home_open"].values) + delta_pred),
                                     df_val["p_home_open"].values - 0.05,
                                     df_val["p_home_open"].values + 0.05)
                preds_away = np.clip(sigmoid(logit(df_val["p_away_open"].values) - delta_pred),
                                     df_val["p_away_open"].values - 0.05,
                                     df_val["p_away_open"].values + 0.05)

            edge_home = (preds_home / df_val["p_home_open"].values - 1.0) * 100.0
            edge_away = (preds_away / df_val["p_away_open"].values - 1.0) * 100.0

            val_rows = []
            val_records = df_val.to_dict(orient="records")
            for i, r in enumerate(val_records):
                e_h = edge_home[i]
                e_a = edge_away[i]
                
                if m_name == "Model A (Market Only)":
                    rclv_h = (r["p_home_close"] / r["p_home_open"] - 1.0) * 100.0
                    odds_clv_h = (r["ah_open_home"] / r["ah_close_home"] - 1.0) * 100.0
                    rec = {
                        "fold": fold_idx, "val_season": val_season, "model_name": m_name,
                        "match_id": r["match_id"], "match_date": r["match_date"], "league_id": r["league_id"],
                        "side": "home", "team": r["home_team"], "opp_team": r["away_team"],
                        "open_odds": r["ah_open_home"], "close_odds": r["ah_close_home"],
                        "p_open": r["p_home_open"], "p_close": r["p_home_close"],
                        "p_pred": preds_home[i], "edge_pct": 0.0,
                        "ratio_clv": rclv_h, "odds_clv": odds_clv_h,
                        "beat_close": 1 if rclv_h > 0 else 0,
                        "is_underdog": 1 if r["ah_open_home"] >= 2.00 else 0
                    }
                    val_rows.append(rec)
                    all_selections.append(rec)
                else:
                    if e_h >= 1.50:
                        rclv_h = (r["p_home_close"] / r["p_home_open"] - 1.0) * 100.0
                        odds_clv_h = (r["ah_open_home"] / r["ah_close_home"] - 1.0) * 100.0
                        rec = {
                            "fold": fold_idx, "val_season": val_season, "model_name": m_name,
                            "match_id": r["match_id"], "match_date": r["match_date"], "league_id": r["league_id"],
                            "side": "home", "team": r["home_team"], "opp_team": r["away_team"],
                            "open_odds": r["ah_open_home"], "close_odds": r["ah_close_home"],
                            "p_open": r["p_home_open"], "p_close": r["p_home_close"],
                            "p_pred": preds_home[i], "edge_pct": e_h,
                            "ratio_clv": rclv_h, "odds_clv": odds_clv_h,
                            "beat_close": 1 if rclv_h > 0 else 0,
                            "is_underdog": 1 if r["ah_open_home"] >= 2.00 else 0
                        }
                        val_rows.append(rec)
                        all_selections.append(rec)
                    if e_a >= 1.50:
                        rclv_a = (r["p_away_close"] / r["p_away_open"] - 1.0) * 100.0
                        odds_clv_a = (r["ah_open_away"] / r["ah_close_away"] - 1.0) * 100.0
                        rec = {
                            "fold": fold_idx, "val_season": val_season, "model_name": m_name,
                            "match_id": r["match_id"], "match_date": r["match_date"], "league_id": r["league_id"],
                            "side": "away", "team": r["away_team"], "opp_team": r["home_team"],
                            "open_odds": r["ah_open_away"], "close_odds": r["ah_close_away"],
                            "p_open": r["p_away_open"], "p_close": r["p_away_close"],
                            "p_pred": preds_away[i], "edge_pct": e_a,
                            "ratio_clv": rclv_a, "odds_clv": odds_clv_a,
                            "beat_close": 1 if rclv_a > 0 else 0,
                            "is_underdog": 1 if r["ah_open_away"] >= 2.00 else 0
                        }
                        val_rows.append(rec)
                        all_selections.append(rec)

            n_sel = len(val_rows)
            clv_vals = [x["ratio_clv"] for x in val_rows if pd.notna(x["ratio_clv"])]
            mean_clv = float(np.mean(clv_vals)) if clv_vals else 0.0
            median_clv = float(np.median(clv_vals)) if clv_vals else 0.0
            beat_close = float(np.mean([1.0 if x > 0 else 0.0 for x in clv_vals])) * 100.0 if clv_vals else 50.0

            experiment_results.append({
                "fold": fold_idx,
                "train_seasons": ",".join(train_seasons),
                "val_season": val_season,
                "model_name": m_name,
                "feature_count": len(feat_cols),
                "selections_count": n_sel,
                "mean_ratio_clv_pct": round(mean_clv, 4),
                "median_ratio_clv_pct": round(median_clv, 4),
                "beat_close_pct": round(beat_close, 2)
            })

    df_res = pd.DataFrame(experiment_results)
    out_res_pq = Path("data/research/epic71/EPIC71_EXPERIMENT_RESULTS.parquet")
    df_res.to_parquet(out_res_pq, index=False)
    print(f"\nSaved fold results to {out_res_pq}.")

    df_all_sel = pd.DataFrame(all_selections)
    out_sel_pq = Path("data/research/epic71/EPIC71_SELECTIONS_DETAIL.parquet")
    df_all_sel.to_parquet(out_sel_pq, index=False)
    print(f"Saved {len(df_all_sel):,} individual selections to {out_sel_pq}.")

    # Aggregate performance by model across all out-of-fold validation seasons
    print("\n--- OUT-OF-FOLD WALK-FORWARD PERFORMANCE BY MODEL ---")
    summary = df_res.groupby("model_name").agg(
        total_selections=("selections_count", "sum"),
        avg_ratio_clv=("mean_ratio_clv_pct", "mean"),
        avg_beat_close=("beat_close_pct", "mean")
    ).reset_index().sort_values(by="avg_ratio_clv", ascending=False)
    print(summary.to_string(index=False))

    # Perform bootstrap & subpopulation analyses for each model
    stat_summary = {}
    for m_name in models_config.keys():
        m_sel = df_all_sel[df_all_sel["model_name"] == m_name]
        boot_res = clustered_bootstrap_clv(m_sel)
        
        # Underdogs vs Favorites
        und_sel = m_sel[m_sel["is_underdog"] == 1]
        fav_sel = m_sel[m_sel["is_underdog"] == 0]
        
        und_clv = float(np.mean(und_sel["ratio_clv"])) if len(und_sel) > 0 else 0.0
        fav_clv = float(np.mean(fav_sel["ratio_clv"])) if len(fav_sel) > 0 else 0.0
        und_bc = float(np.mean(und_sel["beat_close"])) * 100.0 if len(und_sel) > 0 else 50.0
        fav_bc = float(np.mean(fav_sel["beat_close"])) * 100.0 if len(fav_sel) > 0 else 50.0

        # Odds CLV
        odds_clv_mean = float(np.mean(m_sel["odds_clv"])) if len(m_sel) > 0 else 0.0

        # League breakdown
        lg_breakdown = {}
        for lg, grp in m_sel.groupby("league_id"):
            lg_breakdown[lg] = {
                "count": len(grp),
                "mean_ratio_clv": round(float(np.mean(grp["ratio_clv"])), 4),
                "beat_close_pct": round(float(np.mean(grp["beat_close"])) * 100.0, 2)
            }

        stat_summary[m_name] = {
            "total_selections": len(m_sel),
            "ratio_clv_mean": boot_res["mean"],
            "ratio_clv_ci_lower": boot_res["ci_lower"],
            "ratio_clv_ci_upper": boot_res["ci_upper"],
            "ratio_clv_se": boot_res["se"],
            "ratio_clv_pval": boot_res["p_val"],
            "odds_clv_mean": round(odds_clv_mean, 4),
            "underdogs": {
                "count": len(und_sel),
                "ratio_clv_mean": round(und_clv, 4),
                "beat_close_pct": round(und_bc, 2)
            },
            "favorites": {
                "count": len(fav_sel),
                "ratio_clv_mean": round(fav_clv, 4),
                "beat_close_pct": round(fav_bc, 2)
            },
            "league_breakdown": lg_breakdown
        }

    out_stat_json = Path("docs/epic71/EPIC71_STATISTICAL_SUMMARY.json")
    with open(out_stat_json, "w", encoding="utf-8") as f:
        json.dump(stat_summary, f, indent=2)
    print(f"Saved statistical summary to {out_stat_json}.")

    registry = {
        "timestamp_utc": pd.Timestamp.now("UTC").isoformat(),
        "models_evaluated": list(models_config.keys()),
        "folds_evaluated": len(seasons) - 1,
        "summary": summary.to_dict(orient="records"),
        "statistical_validation": stat_summary
    }

    out_reg = Path("docs/epic71/EPIC71_MODEL_REGISTRY.json")
    with open(out_reg, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)
    print(f"Updated model registry at {out_reg}.")

if __name__ == "__main__":
    run_experiments()
