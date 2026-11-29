"""Analyze market lines in Pinnacle historical payload to map AH lines and OU lines.
"""

import json

with open("data/research/oddspapi_cache/id1000001761300977_pinnacle.json", "r") as f:
    d = json.load(f)

markets = d.get("bookmakers", {}).get("pinnacle", {}).get("markets", {})
print(f"Total Pinnacle markets: {len(markets)}")

# Look at markets with 2 outcomes
two_way = []
for mid, m in markets.items():
    outcomes = m.get("outcomes", {})
    if len(outcomes) == 2:
        oids = list(outcomes.keys())
        p0_samples = {}
        for oid in oids:
            ticks = outcomes[oid].get("players", {}).get("0", [])
            if ticks:
                p0_samples[oid] = {
                    "price": ticks[0].get("price"),
                    "limit": ticks[0].get("limit"),
                    "ticks_count": len(ticks)
                }
        two_way.append({"marketId": mid, "outcomes": oids, "samples": p0_samples})

print(f"Total 2-way markets: {len(two_way)}")
print("\nSample 2-way markets:")
for m in two_way[:20]:
    s = m["samples"]
    print(f"Market {m['marketId']}: outcomes={m['outcomes']} | sample prices={[s[k]['price'] for k in s if 'price' in s[k]]} | ticks={[s[k]['ticks_count'] for k in s if 'ticks_count' in s[k]]}")
