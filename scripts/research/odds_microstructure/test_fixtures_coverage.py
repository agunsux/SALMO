"""SALMO Research — Phase 0: Test Fixture Coverage and Bookmaker Availability in OddsPapi.

Tests the 4 verified 2025/2026 fixtures from HISTORICAL_ODDS_FORENSIC_AUDIT.json:
1. id1000001761300977: Aston Villa vs Brentford FC (2026-02-01)
2. id1000001761301063: Brighton vs Nottingham Forest (2026-03-01)
3. id1000001761301159: West Ham vs Wolves (2026-04-10)
4. id1000001761301213: Leeds vs Burnley (2026-05-01)

Also tests soft bookmakers (bet365, singbet, 1xbet) on these fixtures to check availability.
Enforces 5500ms cooldown between every request.
"""

import json
import os
import time
import urllib.request
import urllib.error


def get_api_key():
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env.local")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("ODDS_PAPI_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def query_historical_odds(api_key, fixture_id, bookmaker):
    url = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fixture_id}&bookmakers={bookmaker}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SALMO-Research-Auditor/1.0", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return resp.status, data, None
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8") if e.fp else ""
        return e.code, None, body
    except Exception as e:
        return 0, None, str(e)


def run_audit():
    api_key = get_api_key()
    fixtures = [
        {"id": "id1000001761300977", "match": "Aston Villa vs Brentford FC", "kickoff": "2026-02-01T14:00:00Z"},
        {"id": "id1000001761301063", "match": "Brighton vs Nottingham Forest", "kickoff": "2026-03-01T14:00:00Z"},
        {"id": "id1000001761301159", "match": "West Ham vs Wolves", "kickoff": "2026-04-10T19:00:00Z"},
        {"id": "id1000001761301213", "match": "Leeds vs Burnley", "kickoff": "2026-05-01T19:00:00Z"}
    ]

    results = []

    for f in fixtures:
        fid = f["id"]
        print(f"\n==========================================")
        print(f"Auditing Fixture {fid}: {f['match']} (Kickoff: {f['kickoff']})")
        print(f"==========================================")

        # 1. Pinnacle
        print(f"Testing Pinnacle for {fid}...")
        status, data, err = query_historical_odds(api_key, fid, "pinnacle")
        print(f"Pinnacle status: {status}")
        pinnacle_markets = {}
        if data:
            bm_markets = data.get("bookmakers", {}).get("pinnacle", {}).get("markets", {})
            print(f"Pinnacle markets count: {len(bm_markets)}")
            pinnacle_markets = bm_markets

        time.sleep(5.5)

        # 2. Bet365
        print(f"Testing Bet365 for {fid}...")
        status_b365, data_b365, err_b365 = query_historical_odds(api_key, fid, "bet365")
        print(f"Bet365 status: {status_b365}")
        if err_b365:
            print(f"Bet365 response: {err_b365[:120]}")

        time.sleep(5.5)

        # 3. Singbet
        print(f"Testing Singbet for {fid}...")
        status_sing, data_sing, err_sing = query_historical_odds(api_key, fid, "singbet")
        print(f"Singbet status: {status_sing}")
        if err_sing:
            print(f"Singbet response: {err_sing[:120]}")

        time.sleep(5.5)

        # 4. 1xBet
        print(f"Testing 1xBet for {fid}...")
        status_1x, data_1x, err_1x = query_historical_odds(api_key, fid, "1xbet")
        print(f"1xBet status: {status_1x}")
        if err_1x:
            print(f"1xBet response: {err_1x[:120]}")

        time.sleep(5.5)

        results.append({
            "fixture": f,
            "pinnacle": {
                "status": status,
                "markets_count": len(pinnacle_markets),
                "has_101_1x2": "101" in pinnacle_markets,
                "has_1070_ah": "1070" in pinnacle_markets,
                "has_1010_ou": "1010" in pinnacle_markets
            },
            "bet365": {"status": status_b365},
            "singbet": {"status": status_sing},
            "1xbet": {"status": status_1x}
        })

    out_path = "reports/epic_odds_phase0_probe_summary.json"
    os.makedirs("reports", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as out_f:
        json.dump(results, out_f, indent=2)
    print(f"\nAudit complete. Saved results to {out_path}")


if __name__ == "__main__":
    run_audit()
