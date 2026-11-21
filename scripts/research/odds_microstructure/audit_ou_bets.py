import json
import os
import pandas as pd
import numpy as np

def audit_ou_bets():
    df = pd.read_csv("ODDS_V3_REGIME2_1XBET_BETS.csv")
    ou = df[df["market"] == "OU"].copy()
    
    # Load fixtures manifest to get score / actual goals
    with open("data/research/odds_microstructure/scaled_fixtures_manifest.json", "r") as f:
        manifest = json.load(f)
    fmap = {f["fixture_id"]: f for f in manifest}

    dict_path = "data/research/oddspapi_cache/oddspapi_markets_dictionary.json"
    with open(dict_path, "r", encoding="utf-8") as f:
        mdict = {str(m["marketId"]): m for m in json.load(f)}

    rows = []
    for idx, r in ou.iterrows():
        fid = r["fixture_id"]
        finfo = fmap.get(fid, {})
        hg = finfo.get("home_goals", 0)
        ag = finfo.get("away_goals", 0)
        act_tot = hg + ag
        
        # Load 1xbet data to check tick age and outcome mapping
        comb_path = f"data/research/oddspapi_cache/{fid}_combined.json"
        ts_1x = None
        ts_pin = None
        if os.path.exists(comb_path):
            with open(comb_path, "r", encoding="utf-8") as f:
                d = json.load(f)
            bms = d.get("bookmakers", {})
            m_1x = bms.get("1xbet", {}).get("markets", {})
            m_pin = bms.get("pinnacle", {}).get("markets", {})
            
            # Check market 1010 or others
            # Find which market ID corresponds to r["line"]
            # e.g. line 2.5 is 1010
            for mid, minfo in m_1x.items():
                meta = mdict.get(mid, {})
                if meta.get("marketName") == "Over Under Full Time" and abs(meta.get("handicap", -999) - r["line"]) < 1e-4:
                    outcomes = minfo.get("outcomes", {})
                    # Check outcome names
                    # In meta:
                    meta_outcomes = meta.get("outcomes", [])
                    # print outcome mapping
                    break
        
        # Settle
        line = r["line"]
        side = r["side"]
        odds_1x = r["odds_taken_1x"]
        pnl = r["pnl_1x"]
        
        # Check actual settlement
        # For Over line 2.5: if act_tot > 2.5 pnl = odds - 1 else -1
        diff = act_tot - line
        expected_pnl = (odds_1x - 1.0) if diff > 0 else -1.0
        
        rows.append({
            "fixture": finfo.get("match", fid),
            "line": line,
            "side": side,
            "1xbet_odds": odds_1x,
            "pinnacle_close": r["odds_close_pin"],
            "ev_pct": r["ev_pct"],
            "actual_total_goals": act_tot,
            "hg": hg,
            "ag": ag,
            "settled_pnl": pnl,
            "expected_pnl": round(expected_pnl, 3),
            "pnl_match": abs(pnl - expected_pnl) < 1e-3,
            "net_clv_pct": r["net_clv_vs_pinnacle_novig_pct"],
            "tau_bucket": r["tau_bucket"]
        })

    df_res = pd.DataFrame(rows)
    print(f"Total OU bets: {len(df_res)}")
    print(f"PnL settlement matches expected: {df_res['pnl_match'].all()}")
    
    ev3 = df_res[df_res["ev_pct"] >= 3.0]
    print(f"\nEV >= 3.0% (N={len(ev3)}):")
    print(f"Mean settled PnL: {ev3['settled_pnl'].mean() * 100:.2f}%")
    print(f"Wins: {(ev3['settled_pnl'] > 0).sum()} / {len(ev3)}")
    print(f"Losses: {(ev3['settled_pnl'] < 0).sum()} / {len(ev3)}")
    
    print("\nTop 15 OU bets by EV:")
    print(ev3.sort_values("ev_pct", ascending=False)[["fixture", "line", "side", "1xbet_odds", "pinnacle_close", "actual_total_goals", "settled_pnl", "ev_pct"]].head(15).to_string())

if __name__ == "__main__":
    audit_ou_bets()
