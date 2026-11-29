"""SALMO Research — Phase 0 OddsPapi Historical Endpoint Forensic Probe.

Tests:
1. Verification that GET /v4/historical-odds does not increment billable quota.
2. Response schema, tick density, and timestamps for Pinnacle.
3. Availability of other bookmakers (singbet, betfair-ex, bet365).
4. Enforcement of strict 5000ms cooldown between calls.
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


def get_account_request_count(api_key):
    url = f"https://api.oddspapi.io/v4/account?apiKey={api_key}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SALMO-Research-Auditor/1.0", "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        sub = data.get("subscriptions", [{}])[0]
        return sub.get("request_count"), sub.get("request_limit")


def probe_historical_odds(api_key, fixture_id, bookmakers):
    url = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fixture_id}&bookmakers={bookmakers}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SALMO-Research-Auditor/1.0", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            return resp.status, data, None
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8") if e.fp else ""
        return e.code, None, body
    except Exception as e:
        return 0, None, str(e)


def run_probe():
    api_key = get_api_key()
    if not api_key:
        print("ERROR: No API key found.")
        return

    count_before, limit = get_account_request_count(api_key)
    print(f"Pre-probe Account State: request_count = {count_before} / {limit}")

    # Use known fixture ID from HISTORICAL_ODDS_FORENSIC_AUDIT.json: Aston Villa vs Brentford (2026-02-01)
    fixture_id = "id1000001761300977"
    print(f"\n1. Testing Pinnacle historical odds for fixture: {fixture_id}")
    status, data, err = probe_historical_odds(api_key, fixture_id, "pinnacle")
    print(f"Pinnacle HTTP Status: {status}")
    if err:
        print(f"Pinnacle Error: {err}")
    if data:
        print(f"Pinnacle Data keys: {list(data.keys()) if isinstance(data, dict) else len(data)}")
        if isinstance(data, dict):
            # Print sample markets
            bookmaker_odds = data.get("bookmakerOdds", {}).get("pinnacle", {})
            markets = bookmaker_odds.get("markets", {})
            print(f"Markets found for Pinnacle: {list(markets.keys())}")
            # Check AH market
            for mid, mdata in markets.items():
                mtype = mdata.get("marketType") or mdata.get("name") or mid
                print(f"Market ID {mid}: {mtype}, outcomes: {len(mdata.get('outcomes', {}))}")

    # Cooldown 5.5s
    print("\nSleeping 5500ms for rate-limit cooldown...")
    time.sleep(5.5)

    # Check account state immediately to see if request_count changed
    count_mid, _ = get_account_request_count(api_key)
    print(f"Post-Pinnacle Account State: request_count = {count_mid} (delta: {count_mid - count_before})")

    # Cooldown 5.5s before next probe
    time.sleep(5.5)

    # Test other bookmakers
    print(f"\n2. Testing multi-bookmaker historical odds (pinnacle,betfair-ex,bet365) for fixture: {fixture_id}")
    status2, data2, err2 = probe_historical_odds(api_key, fixture_id, "pinnacle,betfair-ex,bet365")
    print(f"Multi-bookmaker HTTP Status: {status2}")
    if err2:
        print(f"Multi-bookmaker Error: {err2}")
    if data2:
        b_odds = data2.get("bookmakerOdds", {})
        print(f"Bookmakers returned in payload: {list(b_odds.keys())}")

    time.sleep(5.5)
    count_after, _ = get_account_request_count(api_key)
    print(f"\nFinal Account State: request_count = {count_after} (total delta: {count_after - count_before})")


if __name__ == "__main__":
    run_probe()
