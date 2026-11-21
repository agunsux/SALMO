"""Inspect cached oddspapi_markets_raw.json from HandicapLab.
"""

import json
import os
import shutil

src = r"c:\Users\RYZEN\.antigravity-ide\HandicapLab\data\cache\oddspapi_markets_raw.json"
dest_dir = os.path.join("data", "research", "oddspapi_cache")
os.makedirs(dest_dir, exist_ok=True)
dest = os.path.join(dest_dir, "oddspapi_markets_dictionary.json")

if os.path.exists(src):
    shutil.copyfile(src, dest)
    print(f"Copied {src} to {dest}")

with open(dest, "r", encoding="utf-8") as f:
    markets = json.load(f)

print(f"Total markets in dictionary: {len(markets)}")

# Target market IDs to inspect
target_ids = [101, 1010, 1012, 1066, 1068, 1070, 1072, 101551, 101611, 101613]
print("\nTarget Markets:")
for m in markets:
    mid = m.get("marketId")
    if mid in target_ids:
        mname = m.get("marketName")
        mtype = m.get("marketType")
        handicap = m.get("handicap")
        outcomes = [f"{o.get('outcomeId')}:{o.get('outcomeName')}" for o in m.get("outcomes", [])]
        print(f"Market {mid}: Name='{mname}' | Type='{mtype}' | Handicap={handicap} | Outcomes={outcomes}")

# Also count by marketType
by_type = {}
for m in markets:
    mt = m.get("marketType", "UNKNOWN")
    by_type[mt] = by_type.get(mt, 0) + 1
print("\nMarkets by Type count:", by_type)
