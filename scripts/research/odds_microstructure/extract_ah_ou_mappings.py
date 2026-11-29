"""Extract all Asian Handicap and Over/Under full-time market IDs and their handicaps.
"""

import json

with open("data/research/oddspapi_cache/oddspapi_markets_dictionary.json", "r", encoding="utf-8") as f:
    markets = json.load(f)

ah_map = {}
ou_map = {}

for m in markets:
    mname = m.get("marketName", "")
    mtype = m.get("marketType", "")
    mid = m.get("marketId")
    h = m.get("handicap")

    if mname == "Asian Handicap" and mtype == "spreads":
        outcomes = {o.get("outcomeId"): o.get("outcomeName") for o in m.get("outcomes", [])}
        ah_map[mid] = {"handicap": h, "outcomes": outcomes}

    elif mname == "Over Under Full Time" and mtype == "totals":
        outcomes = {o.get("outcomeId"): o.get("outcomeName") for o in m.get("outcomes", [])}
        ou_map[mid] = {"handicap": h, "outcomes": outcomes}

print(f"Total AH markets found: {len(ah_map)}")
print("Sample AH markets (sorted by handicap):")
for mid, info in sorted(ah_map.items(), key=lambda x: x[1]["handicap"]):
    print(f"Market {mid}: Line {info['handicap']:+.2f} | Outcomes: {info['outcomes']}")

print(f"\nTotal OU markets found: {len(ou_map)}")
print("Sample OU markets (sorted by handicap):")
for mid, info in sorted(ou_map.items(), key=lambda x: x[1]["handicap"]):
    print(f"Market {mid}: Line {info['handicap']:.2f} | Outcomes: {info['outcomes']}")
