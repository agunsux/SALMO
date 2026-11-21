"""Analyze markets in the response to identify AH, OU, 1X2, lines, and tick density across horizons.
"""

import json
import os
import urllib.request
from datetime import datetime


def get_api_key():
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env.local")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("ODDS_PAPI_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def analyze_markets():
    api_key = get_api_key()
    fixture_id = "id1000001761300977"
    url = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fixture_id}&bookmakers=pinnacle"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SALMO-Research-Auditor/1.0", "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    markets = data.get("bookmakers", {}).get("pinnacle", {}).get("markets", {})
    print(f"Total market IDs: {len(markets)}")

    # We also have GET /v4/markets endpoint or market dictionary
    # Let's see some outcome IDs and sample tick counts
    summary = []
    for mid, m in markets.items():
        outcomes = m.get("outcomes", {})
        total_ticks = 0
        all_timestamps = []
        for oid, o in outcomes.items():
            for pid, ticks in o.get("players", {}).items():
                total_ticks += len(ticks)
                for t in ticks:
                    all_timestamps.append(t.get("createdAt"))
        
        all_timestamps = sorted([t for t in all_timestamps if t])
        earliest = all_timestamps[0] if all_timestamps else None
        latest = all_timestamps[-1] if all_timestamps else None
        summary.append({
            "marketId": mid,
            "outcomesCount": len(outcomes),
            "outcomeIds": list(outcomes.keys()),
            "totalTicks": total_ticks,
            "earliest": earliest,
            "latest": latest
        })

    # Sort by total ticks descending
    summary.sort(key=lambda x: x["totalTicks"], reverse=True)
    print("\nTop 15 markets by tick volume:")
    for s in summary[:15]:
        print(f"Market {s['marketId']}: outcomes={s['outcomeIds']}, ticks={s['totalTicks']}, span={s['earliest']} to {s['latest']}")


if __name__ == "__main__":
    analyze_markets()
