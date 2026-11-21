"""SALMO Research — OddsPapi Account & Quota Audit (Unmetered Metadata Probe).

Queries GET https://api.oddspapi.io/v4/account (unmetered, zero billable quota)
to verify exact account quota, plan, rate limits, enabled sports, and bookmakers.
"""

import json
import os
import urllib.request


def audit_account():
    # Read API key from .env.local
    api_key = None
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env.local")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("ODDS_PAPI_KEY="):
                    api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break

    if not api_key:
        print("ERROR: ODDS_PAPI_KEY not found in .env.local")
        return None

    masked_key = f"{api_key[:4]}...{api_key[-4:]}"
    print(f"Auditing OddsPapi Account with key: {masked_key}")

    url = f"https://api.oddspapi.io/v4/account?apiKey={api_key}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "SALMO-Research-Auditor/1.0", "Accept": "application/json"}
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            subscriptions = data.get("subscriptions", [])
            sub = subscriptions[0] if subscriptions else {}

            report = {
                "email": data.get("email"),
                "email_verified": data.get("email_verified"),
                "created_at": data.get("created_at"),
                "plan": sub.get("plan"),
                "request_limit": sub.get("request_limit"),
                "request_count": sub.get("request_count"),
                "remaining_requests": (sub.get("request_limit", 0) - sub.get("request_count", 0)),
                "websocket_access": sub.get("websocket_access"),
                "rate_limit": sub.get("rate_limit"),
                "sports_count": len(sub.get("sport_ids", [])),
                "football_sport_10_present": 10 in sub.get("sport_ids", []),
                "bookmakers_count": len(sub.get("bookmakers", {})),
                "sharp_books": {
                    "pinnacle": "pinnacle" in sub.get("bookmakers", {}),
                    "betfair-ex": "betfair-ex" in sub.get("bookmakers", {}),
                    "singbet": "singbet" in sub.get("bookmakers", {}),
                    "sbobet": "sbobet" in sub.get("bookmakers", {}),
                    "ibc": "ibc" in sub.get("bookmakers", {}),
                    "fair999-ex": "fair999-ex" in sub.get("bookmakers", {})
                },
                "soft_books": {
                    "bet365": "bet365" in sub.get("bookmakers", {}),
                    "1xbet": "1xbet" in sub.get("bookmakers", {}),
                    "unibet": "unibet" in sub.get("bookmakers", {}),
                    "williamhill": "williamhill" in sub.get("bookmakers", {}),
                    "bwin": "bwin" in sub.get("bookmakers", {})
                }
            }

            print(json.dumps(report, indent=2))
            return report, data
    except Exception as e:
        print(f"Network error probing /v4/account: {e}")
        return None, None


if __name__ == "__main__":
    audit_account()
