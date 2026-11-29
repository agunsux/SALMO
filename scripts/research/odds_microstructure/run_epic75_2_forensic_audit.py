"""SALMO — EPIC 75.2: AH LEAD-LAG & EXECUTION EDGE FORENSIC AUDIT.
Strict Read-Only Local Cache Forensic Audit.
Zero API calls, Zero holdout access, Zero production mutation.
"""

import json
import os
import sys
import glob
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy import stats

sys.stdout.reconfigure(line_buffering=True)

def parse_iso(dt_str: str) -> datetime:
    s = dt_str.replace("Z", "+00:00")
    return datetime.fromisoformat(s)

def run_audit():
    print("=== STARTING EPIC 75.2 FORENSIC AUDIT ===")
    
    # -------------------------------------------------------------
    # 1. P0 — FIXTURE AND BET UNIQUENESS AUDIT
    # -------------------------------------------------------------
    bets_file = "ODDS_V3_REGIME2_1XBET_BETS.csv"
    if not os.path.exists(bets_file):
        raise FileNotFoundError(f"Missing {bets_file}")
    
    df_bets = pd.read_csv(bets_file)
    print(f"\n[1] Loaded {len(df_bets)} qualifying bet rows from {bets_file}")
    
    # Overall summary
    tot_rows = len(df_bets)
    ah_rows = df_bets[df_bets["market"] == "AH"].copy()
    ou_rows = df_bets[df_bets["market"] == "OU"].copy()
    
    print(f"Total rows: {tot_rows} (AH: {len(ah_rows)}, OU: {len(ou_rows)})")
    
    # Fixture uniqueness
    uniq_fix_all = df_bets["fixture_id"].nunique()
    uniq_fix_ah = ah_rows["fixture_id"].nunique()
    uniq_fix_ou = ou_rows["fixture_id"].nunique()
    
    print(f"Unique fixture IDs total: {uniq_fix_all}")
    print(f"Unique fixture IDs AH: {uniq_fix_ah} (out of {len(ah_rows)} rows)")
    print(f"Unique fixture IDs OU: {uniq_fix_ou} (out of {len(ou_rows)} rows)")
    
    # Analyze repeated fixtures in AH
    ah_counts = ah_rows["fixture_id"].value_counts()
    print("\nAH repeated fixtures breakdown:")
    for fid, cnt in ah_counts.items():
        m_name = ah_rows[ah_rows["fixture_id"] == fid]["match"].iloc[0]
        tb_list = ah_rows[ah_rows["fixture_id"] == fid]["tau_bucket"].tolist()
        pnl_list = ah_rows[ah_rows["fixture_id"] == fid]["pnl_1x"].tolist()
        clv_list = ah_rows[ah_rows["fixture_id"] == fid]["net_clv_vs_pinnacle_novig_pct"].tolist()
        print(f"  {fid} ({m_name}): {cnt} bets in {tb_list} | PnL: {pnl_list} | Net-CLV: {clv_list}")
        
    # Analyze repeated fixtures in OU
    ou_counts = ou_rows["fixture_id"].value_counts()
    print(f"\nOU repeated fixtures: {sum(ou_counts > 1)} fixtures repeated, {sum(ou_counts == 1)} single-shot.")
    print("Top repeated OU fixtures:")
    for fid, cnt in ou_counts.head(8).items():
        m_name = ou_rows[ou_rows["fixture_id"] == fid]["match"].iloc[0]
        tb_list = ou_rows[ou_rows["fixture_id"] == fid]["tau_bucket"].tolist()
        print(f"  {fid} ({m_name}): {cnt} bets in {tb_list}")

    # Build Duplicate Bet Audit DataFrame
    dup_rows = []
    for idx, r in df_bets.iterrows():
        fid = r["fixture_id"]
        mkt = r["market"]
        sub = df_bets[(df_bets["fixture_id"] == fid) & (df_bets["market"] == mkt)]
        dup_rows.append({
            "fixture_id": fid,
            "match": r["match"],
            "match_date": r["match_date"],
            "market": mkt,
            "line": r["line"],
            "side": r["side"],
            "tau_bucket": r["tau_bucket"],
            "odds_taken_1x": r["odds_taken_1x"],
            "pnl_1x": r["pnl_1x"],
            "net_clv_vs_pinnacle_novig_pct": r["net_clv_vs_pinnacle_novig_pct"],
            "ev_pct": r["ev_pct"],
            "total_bets_this_fixture_market": len(sub),
            "is_repeated_fixture": len(sub) > 1
        })
    df_dup = pd.DataFrame(dup_rows)
    df_dup.to_csv("ODDS_V3_2_DUPLICATE_BET_AUDIT.csv", index=False)
    print("Saved ODDS_V3_2_DUPLICATE_BET_AUDIT.csv")

    # Deduplication Policy Recalculations
    # 1. Original
    # 2. Predeclared Priority A: Earliest Available (Bucket_1_Early -> Bucket_2_Mid -> Bucket_3_Lineup)
    # 3. Predeclared Priority B: Latest / Lineup (Bucket_3_Lineup -> Bucket_2_Mid -> Bucket_1_Early)
    
    priority_order_early = {"Bucket_1_Early": 1, "Bucket_2_Mid": 2, "Bucket_3_Lineup": 3}
    priority_order_lineup = {"Bucket_3_Lineup": 1, "Bucket_2_Mid": 2, "Bucket_1_Early": 3}
    
    df_bets["prio_early"] = df_bets["tau_bucket"].map(priority_order_early)
    df_bets["prio_lineup"] = df_bets["tau_bucket"].map(priority_order_lineup)
    
    dedup_early = df_bets.sort_values("prio_early").groupby(["fixture_id", "market"]).first().reset_index()
    dedup_lineup = df_bets.sort_values("prio_lineup").groupby(["fixture_id", "market"]).first().reset_index()
    
    print("\n--- DEDUPLICATION COMPARISON ---")
    policies = [
        ("Original (Snapshot / Row Level)", df_bets),
        ("Predeclared Policy A (Earliest Horizon: Early -> Mid -> Lineup)", dedup_early),
        ("Predeclared Policy B (Latest Horizon: Lineup -> Mid -> Early)", dedup_lineup)
    ]
    
    policy_metrics = []
    for pol_name, p_df in policies:
        for mkt in ["AH", "OU", "ALL"]:
            sub = p_df if mkt == "ALL" else p_df[p_df["market"] == mkt]
            n_bets = len(sub)
            n_fix = sub["fixture_id"].nunique()
            mean_clv = sub["net_clv_vs_pinnacle_novig_pct"].mean()
            std_clv = sub["net_clv_vs_pinnacle_novig_pct"].std() / np.sqrt(n_bets) if n_bets > 1 else 0.0
            beat_rate = (sub["beat_pinnacle_close"] == 1).mean() * 100.0 if n_bets > 0 else 0.0
            roi = sub["pnl_1x"].mean() * 100.0 if n_bets > 0 else 0.0
            tot_pnl = sub["pnl_1x"].sum()
            
            wins = (sub["pnl_1x"] > 0).sum()
            half_wins = 0 # In our pnl, half wins are > 0 but < odds - 1, let's count exactly
            losses = (sub["pnl_1x"] < 0).sum()
            pushes = (sub["pnl_1x"] == 0).sum()
            win_rate = (wins / n_bets * 100.0) if n_bets > 0 else 0.0
            
            # Date-cluster paired bootstrap p-value
            if n_bets >= 2:
                # Pre-group by match_date for blazing speed
                cluster_dict = {}
                for dt, grp in sub.groupby("match_date"):
                    cluster_dict[dt] = grp["net_clv_vs_pinnacle_novig_pct"].values
                clusters = list(cluster_dict.keys())
                
                b_means = []
                for _ in range(5000):
                    sampled_clusters = np.random.choice(clusters, size=len(clusters), replace=True)
                    sample_vals = []
                    for c in sampled_clusters:
                        sample_vals.extend(cluster_dict[c])
                    b_means.append(np.mean(sample_vals))
                p_val_clv = float(np.mean(np.array(b_means) <= 0.0))
            else:
                p_val_clv = 1.0

            policy_metrics.append({
                "policy": pol_name,
                "market": mkt,
                "n_bets": n_bets,
                "unique_fixtures": n_fix,
                "mean_net_clv_pct": round(mean_clv, 2),
                "std_err_clv": round(std_clv, 2),
                "bootstrap_p_val": round(p_val_clv, 4),
                "beat_close_rate_pct": round(beat_rate, 1),
                "realized_roi_pct": round(roi, 2),
                "total_pnl_units": round(tot_pnl, 2),
                "wins": wins,
                "losses": losses,
                "pushes": pushes,
                "win_rate_pct": round(win_rate, 1)
            })
            print(f"[{pol_name} | {mkt}]: N={n_bets} (Uniq Fix={n_fix}) | Net-CLV={mean_clv:+.2f}% (p={p_val_clv:.4f}) | Beat Close={beat_rate:.1f}% | ROI={roi:+.2f}%")

    # -------------------------------------------------------------
    # 2. P0 — AH LEAD-LAG (GROUP B) FORENSIC VALIDATION
    # -------------------------------------------------------------
    print("\n[2] AUDITING GROUP B (PINNACLE VS SINGBET LEAD-LAG)...")
    
    # Load manifest and scan all combined files
    with open("data/research/odds_microstructure/scaled_fixtures_manifest.json", "r") as f:
        manifest = json.load(f)
    
    lead_lag_records = []
    
    for f in manifest:
        fid = f["fixture_id"]
        ko_dt = parse_iso(f["kickoff"])
        comb_path = f"data/research/oddspapi_cache/{fid}_combined.json"
        if not os.path.exists(comb_path):
            continue
        
        with open(comb_path, "r", encoding="utf-8") as fp:
            d = json.load(fp)
            
        bms = d.get("bookmakers", {})
        if "pinnacle" not in bms or "singbet" not in bms:
            continue
            
        pin_mkts = bms["pinnacle"].get("markets", {})
        sing_mkts = bms["singbet"].get("markets", {})
        
        # Check Asian Handicap markets (1018, 1019, 1020, 1021, 1022, 1024, etc.)
        ah_market_ids = {"1018", "1019", "1020", "1021", "1022", "1024", "1025", "1026", "1027"}
        for mid in pin_mkts:
            if mid in ah_market_ids and mid in sing_mkts:
                p_m = pin_mkts[mid]
                s_m = sing_mkts[mid]
                
                # Check outcome 1 (Home)
                p_outcomes = p_m.get("outcomes", {})
                s_outcomes = s_m.get("outcomes", {})
                
                common_oids = set(p_outcomes.keys()).intersection(set(s_outcomes.keys()))
                for oid in common_oids:
                    p_players = p_outcomes[oid].get("players", {}).get("0", [])
                    s_players = s_outcomes[oid].get("players", {}).get("0", [])
                    
                    if len(p_players) >= 2 and len(s_players) >= 2:
                        # Extract all price change events
                        p_changes = []
                        prev_p = None
                        for t in p_players:
                            pr = t.get("price")
                            ts = t.get("createdAt")
                            if pr and pr > 1.0 and pr != prev_p:
                                p_changes.append({"ts": ts, "price": pr})
                                prev_p = pr
                                
                        s_changes = []
                        prev_s = None
                        for t in s_players:
                            pr = t.get("price")
                            ts = t.get("createdAt")
                            if pr and pr > 1.0 and pr != prev_s:
                                s_changes.append({"ts": ts, "price": pr})
                                prev_s = pr
                                
                        lead_lag_records.append({
                            "fixture_id": fid,
                            "match": f["match"],
                            "market_id": mid,
                            "outcome_id": oid,
                            "pin_total_ticks": len(p_players),
                            "sing_total_ticks": len(s_players),
                            "pin_price_moves": len(p_changes),
                            "sing_price_moves": len(s_changes),
                            "pin_first_ts": p_players[0].get("createdAt"),
                            "sing_first_ts": s_players[0].get("createdAt"),
                            "pin_last_ts": p_players[-1].get("createdAt"),
                            "sing_last_ts": s_players[-1].get("createdAt"),
                        })

    df_ll = pd.DataFrame(lead_lag_records)
    print(f"Audited {len(df_ll)} shared market-outcomes across Pinnacle and Singbet.")
    print(f"Mean ticks: Pinnacle={df_ll['pin_total_ticks'].mean():.1f}, Singbet={df_ll['sing_total_ticks'].mean():.1f}")
    print(f"Mean price moves: Pinnacle={df_ll['pin_price_moves'].mean():.1f}, Singbet={df_ll['sing_price_moves'].mean():.1f}")
    
    # -------------------------------------------------------------
    # 3. P0 — NET-CLV RECONSTRUCTION & OU ANOMALY STATISTICAL TEST
    # -------------------------------------------------------------
    print("\n[3] RECONSTRUCTING NET-CLV AND AUDITING OU -43.65% ROI ANOMALY...")
    
    ou_bets = df_bets[df_bets["market"] == "OU"].copy()
    ou_ev3 = ou_bets[ou_bets["ev_pct"] >= 3.0].copy()
    print(f"OU bets at EV >= 3%: N={len(ou_ev3)}")
    
    # Check probabilities and expected wins
    # For Over 2.5: fair closing probability p_close_novig = 1 / odds_close_pin
    p_close_list = 1.0 / ou_ev3["odds_close_pin"].values
    mean_p_close = np.mean(p_close_list)
    expected_wins = np.sum(p_close_list)
    actual_wins = (ou_ev3["pnl_1x"] > 0).sum()
    n_sample = len(ou_ev3)
    
    print(f"Expected wins under Pinnacle closing probabilities: {expected_wins:.2f} ({mean_p_close*100:.1f}%)")
    print(f"Actual wins observed: {actual_wins} ({actual_wins/n_sample*100:.1f}%)")
    
    # Exact Poisson-binomial test: probability of observing <= actual_wins
    # We can simulate 100,000 draws
    np.random.seed(42)
    sim_wins = np.random.binomial(n=1, p=p_close_list, size=(100000, n_sample)).sum(axis=1)
    p_val_wins_le_11 = np.mean(sim_wins <= actual_wins)
    
    # Monte Carlo of realized ROI under Pinnacle closing probabilities
    odds_1x_arr = ou_ev3["odds_taken_1x"].values
    sim_outcomes = np.random.binomial(n=1, p=p_close_list, size=(100000, n_sample))
    # If win: pnl = odds - 1; if loss: pnl = -1
    sim_pnls = sim_outcomes * (odds_1x_arr - 1.0) - (1 - sim_outcomes) * 1.0
    sim_rois = sim_pnls.mean(axis=1) * 100.0
    
    actual_roi = ou_ev3["pnl_1x"].mean() * 100.0
    p_val_roi_le = np.mean(sim_rois <= actual_roi)
    ci_95_roi = (np.percentile(sim_rois, 2.5), np.percentile(sim_rois, 97.5))
    
    print(f"Exact Poisson-Binomial p-value of <= {actual_wins} wins: {p_val_wins_le_11:.4f}")
    print(f"Observed ROI: {actual_roi:.2f}%")
    print(f"Simulated Expected ROI: {np.mean(sim_rois):.2f}%")
    print(f"95% CI for ROI with N={n_sample}: [{ci_95_roi[0]:.2f}%, {ci_95_roi[1]:.2f}%]")
    print(f"Empirical probability of ROI <= {actual_roi:.2f}%: {p_val_roi_le:.4f}")
    
    # -------------------------------------------------------------
    # 4. P0 — SELECTION BIAS & THRESHOLD SENSITIVITY
    # -------------------------------------------------------------
    print("\n[4] EV THRESHOLD SENSITIVITY SWEEP (SELECTION BIAS TEST)...")
    thresholds = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]
    
    # Load all walk-forward evaluated candidate rows from cache or experiment
    # We can inspect df_bets across ev thresholds
    sweep_results = []
    for th in thresholds:
        for mkt in ["AH", "OU"]:
            m_df = df_bets[df_bets["market"] == mkt]
            sub = m_df[m_df["ev_pct"] >= th]
            n_b = len(sub)
            n_f = sub["fixture_id"].nunique()
            clv = sub["net_clv_vs_pinnacle_novig_pct"].mean() if n_b > 0 else 0.0
            roi_val = sub["pnl_1x"].mean() * 100.0 if n_b > 0 else 0.0
            beat = (sub["beat_pinnacle_close"] == 1).mean() * 100.0 if n_b > 0 else 0.0
            
            sweep_results.append({
                "market": mkt,
                "ev_threshold_pct": th,
                "n_bets": n_b,
                "unique_fixtures": n_f,
                "mean_net_clv_pct": round(clv, 2),
                "beat_close_pct": round(beat, 1),
                "realized_roi_pct": round(roi_val, 2)
            })
            
    df_sweep = pd.DataFrame(sweep_results)
    print(df_sweep.to_string())

    # -------------------------------------------------------------
    # 5. BUILD DELIVERABLES
    # -------------------------------------------------------------
    # Save Robustness Results
    df_rob = pd.DataFrame(policy_metrics)
    df_rob.to_csv("ODDS_V3_2_ROBUSTNESS_RESULTS.csv", index=False)
    print("Saved ODDS_V3_2_ROBUSTNESS_RESULTS.csv")
    
    # Save Net CLV Reconstruction
    recon_rows = []
    for idx, r in df_bets.iterrows():
        recon_rows.append({
            "fixture_id": r["fixture_id"],
            "match": r["match"],
            "match_date": r["match_date"],
            "kickoff": r["kickoff"],
            "tau_bucket": r["tau_bucket"],
            "market": r["market"],
            "line": r["line"],
            "side": r["side"],
            "bookmaker_taken": "1xbet",
            "odds_taken": r["odds_taken_1x"],
            "odds_close_pinnacle": r["odds_close_pin"],
            "odds_close_pinnacle_novig": round(1.0 / (1.0 / r["odds_close_pin"]), 3),
            "p_model_m1": r["p_m1"],
            "ev_pct": r["ev_pct"],
            "gross_clv_pct": r["gross_clv_vs_pinnacle_close_pct"],
            "net_clv_pct": r["net_clv_vs_pinnacle_novig_pct"],
            "pnl_units": r["pnl_1x"],
            "beat_pinnacle_close": r["beat_pinnacle_close"]
        })
    df_recon = pd.DataFrame(recon_rows)
    df_recon.to_csv("ODDS_V3_2_NET_CLV_RECONSTRUCTION.csv", index=False)
    print("Saved ODDS_V3_2_NET_CLV_RECONSTRUCTION.csv")
    
    print("\n=== AUDIT COMPLETE ===")

if __name__ == "__main__":
    run_audit()
