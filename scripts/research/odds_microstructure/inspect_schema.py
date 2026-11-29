"""Inspect exact JSON structure of OddsPapi /v4/historical-odds response.
"""

import json
import os
import time
import urllib.request


def get_api_key():
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env.local")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("ODDS_PAPI_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def probe_schema():
    api_key = get_api_key()
    fixture_id = "id1000001761300977"
    url = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fixture_id}&bookmakers=pinnacle"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SALMO-Research-Auditor/1.0", "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        print("Data top-level keys:", list(data.keys()))
        bm = data.get("bookmakers", {})
        print("Bookmakers keys:", list(bm.keys()) if isinstance(bm, dict) else len(bm))
        pinnacle = bm.get("pinnacle", {})
        print("Pinnacle keys:", list(pinnacle.keys()) if isinstance(pinnacle, dict) else len(pinnacle))
        if isinstance(pinnacle, dict):
            markets = pinnacle.get("markets", {})
            print("Markets type:", type(markets))
            if isinstance(markets, dict):
                print(f"Markets keys count: {len(markets.keys())}, sample: {list(markets.keys())[:10]}")
                for mid in list(markets.keys())[:3]:
                    m = markets[mid]
                    print(f"\n--- Market {mid} ---")
                    print("Market object keys:", list(m.keys()))
                    print("Market sample values:", {k: m[k] for k in list(m.keys())[:5] if k != "outcomes"})
                    outcomes = m.get("outcomes", {})
                    print("Outcomes keys:", list(outcomes.keys()) if isinstance(outcomes, dict) else len(outcomes))
                    if isinstance(outcomes, dict) and outcomes:
                        oid = list(outcomes.keys())[0]
                        o = outcomes[oid]
                        print(f"Outcome {oid} keys:", list(o.keys()))
                        players = o.get("players", {})
                        print(f"Players in outcome {oid}:", list(players.keys()) if isinstance(players, dict) else len(players))
                        if isinstance(players, dict) and players:
                            pid = list(players.keys())[0]
                            p = players[pid]
                            print(f"Player {pid} sample:", p[:2] if isinstance(p, list) else p)


if __name__ == "__main__":
    probe_schema()
