"""Inspect soft bookmaker (bet365, singbet) and betfair-ex payload structure.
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


def probe_soft_and_ex():
    api_key = get_api_key()
    fid = "id1000001761300977"

    # 1. Bet365 markets
    print(f"Checking Bet365 for {fid}...")
    url_b365 = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fid}&bookmakers=bet365"
    req1 = urllib.request.Request(url_b365, headers={"User-Agent": "SALMO-Research/1.0"})
    try:
        with urllib.request.urlopen(req1, timeout=20) as resp:
            data_b365 = json.loads(resp.read().decode("utf-8"))
            b365_bm = data_b365.get("bookmakers", {}).get("bet365", {})
            markets = b365_bm.get("markets", {})
            print(f"Bet365 markets count: {len(markets)}")
            print(f"Bet365 sample market keys: {list(markets.keys())[:10]}")
            if "101" in markets:
                print(f"Bet365 Market 101 (1X2) outcomes: {list(markets['101'].get('outcomes', {}).keys())}")
            if "1070" in markets:
                print(f"Bet365 Market 1070 (AH) outcomes: {list(markets['1070'].get('outcomes', {}).keys())}")
            if "1010" in markets:
                print(f"Bet365 Market 1010 (OU) outcomes: {list(markets['1010'].get('outcomes', {}).keys())}")
    except Exception as e:
        print(f"Bet365 error: {e}")

    time.sleep(5.5)

    # 2. Singbet markets
    print(f"\nChecking Singbet for {fid}...")
    url_sing = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fid}&bookmakers=singbet"
    req2 = urllib.request.Request(url_sing, headers={"User-Agent": "SALMO-Research/1.0"})
    try:
        with urllib.request.urlopen(req2, timeout=20) as resp:
            data_sing = json.loads(resp.read().decode("utf-8"))
            sing_bm = data_sing.get("bookmakers", {}).get("singbet", {})
            markets_sing = sing_bm.get("markets", {})
            print(f"Singbet markets count: {len(markets_sing)}")
            print(f"Singbet sample market keys: {list(markets_sing.keys())[:10]}")
    except Exception as e:
        print(f"Singbet error: {e}")

    time.sleep(5.5)

    # 3. Betfair Exchange with outcomeId=101
    print(f"\nChecking Betfair-ex for {fid} with outcomeId=101...")
    url_bf = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fid}&bookmakers=betfair-ex&outcomeId=101"
    req3 = urllib.request.Request(url_bf, headers={"User-Agent": "SALMO-Research/1.0"})
    try:
        with urllib.request.urlopen(req3, timeout=20) as resp:
            data_bf = json.loads(resp.read().decode("utf-8"))
            bf_bm = data_bf.get("bookmakers", {}).get("betfair-ex", {})
            print(f"Betfair-ex keys: {list(bf_bm.keys())}")
            if "markets" in bf_bm:
                print(f"Betfair-ex markets: {list(bf_bm['markets'].keys())}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8") if e.fp else ""
        print(f"Betfair-ex HTTP {e.code}: {body}")
    except Exception as e:
        print(f"Betfair-ex error: {e}")


if __name__ == "__main__":
    probe_soft_and_ex()
