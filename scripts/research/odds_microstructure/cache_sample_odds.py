"""SALMO Research — Ingest and Cache Raw OddsPapi JSONs for Sample Fixtures.

Caches raw snapshots into data/research/oddspapi_cache/<fixtureId>_<bookmaker>.json
Enforces 5500ms cooldown. Free endpoint (0 billable requests).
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


def fetch_and_cache():
    api_key = get_api_key()
    cache_dir = os.path.join("data", "research", "oddspapi_cache")
    os.makedirs(cache_dir, exist_ok=True)

    fixtures = [
        {"id": "id1000001761300977", "kickoff": "2026-02-01T14:00:00Z"},
        {"id": "id1000001761301063", "kickoff": "2026-03-01T14:00:00Z"},
        {"id": "id1000001761301159", "kickoff": "2026-04-10T19:00:00Z"},
        {"id": "id1000001761301213", "kickoff": "2026-05-01T19:00:00Z"}
    ]

    bookmakers = ["pinnacle", "bet365", "singbet"]

    for f in fixtures:
        fid = f["id"]
        for bm in bookmakers:
            cache_file = os.path.join(cache_dir, f"{fid}_{bm}.json")
            if os.path.exists(cache_file):
                print(f"Already cached: {cache_file}")
                continue

            url = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fid}&bookmakers={bm}"
            req = urllib.request.Request(url, headers={"User-Agent": "SALMO-Research/1.0"})
            print(f"Fetching {fid} ({bm})...")
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    with open(cache_file, "w", encoding="utf-8") as out_f:
                        json.dump(data, out_f)
                    print(f"Saved: {cache_file}")
            except Exception as e:
                print(f"Error fetching {fid} ({bm}): {e}")

            time.sleep(5.5)

    print("\nCaching complete.")


if __name__ == "__main__":
    fetch_and_cache()
