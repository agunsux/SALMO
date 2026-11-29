"""SALMO Research — Phase 0: Tick Granularity & Tau-Bucket Audit across Cached OddsPapi Payloads.

Analyzes exact tick availability for:
- Bucket 1 (Early Market): tau in [18h, 30h]
- Bucket 2 (Mid Market): tau in [4h, 8h]
- Bucket 3 (Lineup / Pre-Close Window): tau in [45m, 75m]
- Closing Line: strictly last tick before kickoff (tau in [0m, 15m])

Generates structured JSON and CSV telemetry for EPIC_ODDS_INCREMENTAL_PHASE0_AUDIT.md.
"""

import json
import os
from datetime import datetime, timezone


def parse_iso(ts_str):
    # Handles ISO timestamps like '2026-01-27T12:53:36.922Z'
    return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))


def audit_fixture_bookmaker(fixture_id, kickoff_iso, bookmaker, filepath):
    kickoff_dt = parse_iso(kickoff_iso)
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    bm_data = data.get("bookmakers", {}).get(bookmaker, {})
    markets = bm_data.get("markets", {})

    total_ticks = 0
    pre_match_ticks = 0
    in_play_ticks = 0
    inactive_ticks = 0

    # Bucket definitions in seconds
    # Bucket 1: 18h to 30h -> [18*3600, 30*3600]
    # Bucket 2: 4h to 8h -> [4*3600, 8*3600]
    # Bucket 3: 45m to 75m -> [45*60, 75*60]
    # Close window: 0 to 15m -> [0, 15*60]

    market_audits = {}

    for mid, m in markets.items():
        outcomes = m.get("outcomes", {})
        m_ticks = []
        for oid, o in outcomes.items():
            for pid, player_ticks in o.get("players", {}).items():
                for tick in player_ticks:
                    total_ticks += 1
                    created_at_str = tick.get("createdAt")
                    if not created_at_str:
                        continue
                    tick_dt = parse_iso(created_at_str)
                    is_active = tick.get("active", False)

                    if not is_active:
                        inactive_ticks += 1
                        continue

                    tau_seconds = (kickoff_dt - tick_dt).total_seconds()
                    if tau_seconds <= 0:
                        in_play_ticks += 1
                        continue

                    pre_match_ticks += 1
                    m_ticks.append({
                        "market_id": mid,
                        "outcome_id": oid,
                        "player_id": pid,
                        "timestamp": created_at_str,
                        "tau_seconds": tau_seconds,
                        "tau_hours": tau_seconds / 3600.0,
                        "price": tick.get("price"),
                        "limit": tick.get("limit")
                    })

        if m_ticks:
            # Count ticks by tau bucket for this market
            b1 = [t for t in m_ticks if 18 * 3600 <= t["tau_seconds"] <= 30 * 3600]
            b2 = [t for t in m_ticks if 4 * 3600 <= t["tau_seconds"] <= 8 * 3600]
            b3 = [t for t in m_ticks if 45 * 60 <= t["tau_seconds"] <= 75 * 60]
            b_close = [t for t in m_ticks if 0 <= t["tau_seconds"] <= 15 * 60]

            market_audits[mid] = {
                "total_pre_match_ticks": len(m_ticks),
                "earliest_tau_hours": max(t["tau_hours"] for t in m_ticks),
                "latest_tau_minutes": min(t["tau_seconds"] for t in m_ticks) / 60.0,
                "bucket1_count": len(b1),
                "bucket2_count": len(b2),
                "bucket3_count": len(b3),
                "close_window_count": len(b_close)
            }

    return {
        "fixture_id": fixture_id,
        "kickoff": kickoff_iso,
        "bookmaker": bookmaker,
        "total_ticks": total_ticks,
        "pre_match_ticks": pre_match_ticks,
        "in_play_ticks": in_play_ticks,
        "inactive_ticks": inactive_ticks,
        "markets_count": len(markets),
        "markets_with_pre_match": len(market_audits),
        "market_audits": market_audits
    }


def run_tau_audit():
    fixtures = [
        {"id": "id1000001761300977", "kickoff": "2026-02-01T14:00:00Z", "match": "Aston Villa vs Brentford FC"},
        {"id": "id1000001761301063", "kickoff": "2026-03-01T14:00:00Z", "match": "Brighton vs Nottingham Forest"},
        {"id": "id1000001761301159", "kickoff": "2026-04-10T19:00:00Z", "match": "West Ham vs Wolves"},
        {"id": "id1000001761301213", "kickoff": "2026-05-01T19:00:00Z", "match": "Leeds vs Burnley"}
    ]

    bookmakers = ["pinnacle", "bet365", "singbet"]
    cache_dir = os.path.join("data", "research", "oddspapi_cache")

    all_audits = []

    print("Auditing Tau Buckets across all cached files...")
    for f in fixtures:
        fid = f["id"]
        for bm in bookmakers:
            fpath = os.path.join(cache_dir, f"{fid}_{bm}.json")
            if not os.path.exists(fpath):
                print(f"Missing {fpath}")
                continue
            audit = audit_fixture_bookmaker(fid, f["kickoff"], bm, fpath)
            audit["match"] = f["match"]
            all_audits.append(audit)

            # Print summary for 1X2 (101), AH (1070), OU (1010)
            ma = audit["market_audits"]
            print(f"\n{f['match']} | {bm.upper()}")
            print(f"  Total: {audit['total_ticks']} | Pre-match: {audit['pre_match_ticks']} | In-play: {audit['in_play_ticks']}")
            for target_m in ["101", "1070", "1010"]:
                if target_m in ma:
                    t_info = ma[target_m]
                    print(f"  Market {target_m}: B1(18-30h)={t_info['bucket1_count']} | B2(4-8h)={t_info['bucket2_count']} | B3(45-75m)={t_info['bucket3_count']} | Close(0-15m)={t_info['close_window_count']} | Latest: {t_info['latest_tau_minutes']:.1f}m before kickoff")
                else:
                    print(f"  Market {target_m}: NOT FOUND in pre-match ticks")

    out_json = "reports/epic_odds_tau_bucket_audit.json"
    with open(out_json, "w", encoding="utf-8") as out_f:
        json.dump(all_audits, out_f, indent=2)
    print(f"\nSaved detailed audit to {out_json}")


if __name__ == "__main__":
    run_tau_audit()
