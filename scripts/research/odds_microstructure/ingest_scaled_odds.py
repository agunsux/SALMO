"""SALMO Research — Scaled Historical Odds Ingestion (Phase 1).

Fetches historical odds for 260-280 pre-holdout matches (Jan 17 - May 24, 2026)
for Pinnacle, Singbet, and 1xBet in a single unmetered call per fixture:
GET /v4/historical-odds?apiKey={key}&fixtureId={fid}&bookmakers=pinnacle,singbet,1xbet

0 billable quota consumed. 5500ms rate-limit cooldown enforced.
Checkpointing and resume supported.
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error
import pandas as pd


TEAM_ALIASES = {
    "liverpool fc": "liverpool",
    "manchester united": "man united",
    "manchester city": "man city",
    "afc bournemouth": "bournemouth",
    "tottenham hotspur": "tottenham",
    "wolverhampton wanderers": "wolves",
    "brighton & hove albion": "brighton",
    "nottingham forest": "nott'm forest",
    "leeds united": "leeds",
    "west ham united": "west ham",
    "newcastle united": "newcastle",
    "leicester city": "leicester",
    "fulham fc": "fulham",
    "brentford fc": "brentford",
    "chelsea fc": "chelsea",
    "arsenal fc": "arsenal",
    "everton fc": "everton",
    "crystal palace": "crystal palace",
    "ipswich town": "ipswich",
    "southampton fc": "southampton",
    "sunderland afc": "sunderland",
    "burnley fc": "burnley",
    "athletic club": "ath bilbao",
    "athletic club bilbao": "ath bilbao",
    "atletico madrid": "ath madrid",
    "fc barcelona": "barcelona",
    "real madrid": "real madrid",
    "real betis": "betis",
    "real betis seville": "betis",
    "real sociedad": "sociedad",
    "real sociedad san sebastian": "sociedad",
    "celta vigo": "celta",
    "rc celta de vigo": "celta",
    "rayo vallecano": "vallecano",
    "rcd espanyol": "espanyol",
    "rcd espanyol barcelona": "espanyol",
    "rcd mallorca": "mallorca",
    "deportivo alaves": "alaves",
    "valencia cf": "valencia",
    "sevilla fc": "sevilla",
    "villarreal cf": "villarreal",
    "getafe cf": "getafe",
    "girona fc": "girona",
    "ud las palmas": "las palmas",
    "ca osasuna": "osasuna",
    "cd leganes": "leganes",
    "real valladolid": "valladolid",
    "real oviedo": "oviedo",
    "levante ud": "levante",
    "elche cf": "elche"
}


def normalize_team(name: str) -> str:
    clean = name.strip().lower()
    return TEAM_ALIASES.get(clean, clean)


def get_api_key() -> str:
    env_path = ".env.local"
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("ODDS_PAPI_KEY="):
                    val = line.split("=", 1)[1].strip()
                    if val.startswith('"') and val.endswith('"'):
                        val = val[1:-1]
                    elif val.startswith("'") and val.endswith("'"):
                        val = val[1:-1]
                    return val
    raise ValueError("ODDS_PAPI_KEY not found in .env.local")


def build_candidate_universe() -> list:
    candidates = []

    # 1. EPL
    with open("data/research/fixtures_cache/epl_2026_fixtures.json", "r", encoding="utf-8") as f:
        epl_op = json.load(f)

    df_epl_fd = pd.read_csv("data/research/canonical_v1/raw/football-data/ENG-PL/2025-2026_E0.csv")
    df_epl_fd["Date_dt"] = pd.to_datetime(df_epl_fd["Date"], format="%d/%m/%Y")
    fd_epl = {}
    for _, r in df_epl_fd.iterrows():
        d_str = r["Date_dt"].strftime("%Y-%m-%d")
        h_norm = normalize_team(str(r["HomeTeam"]))
        fd_epl[(d_str, h_norm)] = r

    for f in epl_op:
        st_date = f["startTime"][:10]
        if st_date < "2026-01-17":
            continue
        h_norm = normalize_team(f["participant1Name"])
        for offset in [0, -1, 1, -2, 2]:
            dt = (pd.to_datetime(st_date) + pd.Timedelta(days=offset)).strftime("%Y-%m-%d")
            if (dt, h_norm) in fd_epl:
                r_fd = fd_epl[(dt, h_norm)]
                candidates.append({
                    "fixture_id": f["fixtureId"],
                    "league": "ENG-PL",
                    "match": f"{f['participant1Name']} vs {f['participant2Name']}",
                    "match_date": st_date,
                    "kickoff": f["startTime"],
                    "home_goals": int(r_fd["FTHG"]),
                    "away_goals": int(r_fd["FTAG"]),
                    "actual_diff": int(r_fd["FTHG"]) - int(r_fd["FTAG"]),
                    "actual_total": int(r_fd["FTHG"]) + int(r_fd["FTAG"])
                })
                break

    # 2. La Liga
    with open("data/research/fixtures_cache/laliga_2026_fixtures.json", "r", encoding="utf-8") as f:
        laliga_op = json.load(f)

    df_sp1_fd = pd.read_csv("data/research/canonical_v1/raw/football-data/ESP-LALIGA/2025-2026_SP1.csv")
    df_sp1_fd["Date_dt"] = pd.to_datetime(df_sp1_fd["Date"], format="%d/%m/%Y")
    fd_sp1 = {}
    for _, r in df_sp1_fd.iterrows():
        d_str = r["Date_dt"].strftime("%Y-%m-%d")
        h_norm = normalize_team(str(r["HomeTeam"]))
        fd_sp1[(d_str, h_norm)] = r

    for f in laliga_op:
        st_date = f["startTime"][:10]
        if st_date < "2026-01-17":
            continue
        h_norm = normalize_team(f["participant1Name"])
        for offset in [0, -1, 1, -2, 2]:
            dt = (pd.to_datetime(st_date) + pd.Timedelta(days=offset)).strftime("%Y-%m-%d")
            if (dt, h_norm) in fd_sp1:
                r_fd = fd_sp1[(dt, h_norm)]
                candidates.append({
                    "fixture_id": f["fixtureId"],
                    "league": "ESP-LALIGA",
                    "match": f"{f['participant1Name']} vs {f['participant2Name']}",
                    "match_date": st_date,
                    "kickoff": f["startTime"],
                    "home_goals": int(r_fd["FTHG"]),
                    "away_goals": int(r_fd["FTAG"]),
                    "actual_diff": int(r_fd["FTHG"]) - int(r_fd["FTAG"]),
                    "actual_total": int(r_fd["FTHG"]) + int(r_fd["FTAG"])
                })
                break

    # Sort candidates chronologically
    candidates.sort(key=lambda x: x["kickoff"])
    return candidates


def run_ingestion(target_count: int = 265):
    api_key = get_api_key()
    cache_dir = "data/research/oddspapi_cache"
    os.makedirs(cache_dir, exist_ok=True)
    os.makedirs("data/research/odds_microstructure", exist_ok=True)

    candidates = build_candidate_universe()
    print(f"Total candidate pre-holdout matches available: {len(candidates)}")

    selected = candidates[:target_count]
    print(f"Targeting {len(selected)} fixtures for ingestion (N >= 250 gate).")

    # Save manifest
    manifest_path = "data/research/odds_microstructure/scaled_fixtures_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(selected, f, indent=2)
    print(f"Saved manifest to {manifest_path}")

    success_count = 0
    skipped_count = 0
    failed_count = 0

    for idx, f in enumerate(selected):
        fid = f["fixture_id"]
        combined_file = os.path.join(cache_dir, f"{fid}_combined.json")
        pin_file = os.path.join(cache_dir, f"{fid}_pinnacle.json")
        sing_file = os.path.join(cache_dir, f"{fid}_singbet.json")
        one_file = os.path.join(cache_dir, f"{fid}_1xbet.json")

        # Check if already cached
        if os.path.exists(pin_file) and os.path.exists(one_file):
            skipped_count += 1
            if (idx + 1) % 25 == 0 or idx == len(selected) - 1:
                print(f"[{idx+1}/{len(selected)}] Already cached: {fid} ({f['match']})")
            continue

        url = f"https://api.oddspapi.io/v4/historical-odds?apiKey={api_key}&fixtureId={fid}&bookmakers=pinnacle,singbet,1xbet"
        req = urllib.request.Request(url, headers={"User-Agent": "SALMO-Research/1.0"})

        retries = 3
        while retries > 0:
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    bms = data.get("bookmakers", {})

                    # Save combined
                    with open(combined_file, "w", encoding="utf-8") as out_f:
                        json.dump(data, out_f)

                    # Also split into individual bookmaker files for seamless backward compatibility
                    for bm in ["pinnacle", "singbet", "1xbet"]:
                        if bm in bms:
                            bm_data = {"fixtureId": fid, "bookmakers": {bm: bms[bm]}}
                            with open(os.path.join(cache_dir, f"{fid}_{bm}.json"), "w", encoding="utf-8") as out_bm:
                                json.dump(bm_data, out_bm)

                    success_count += 1
                    print(f"[{idx+1}/{len(selected)}] Fetched: {fid} ({f['match']}) -> bms: {list(bms.keys())}")
                    break

            except urllib.error.HTTPError as e:
                if e.code == 429:
                    print(f"[{idx+1}/{len(selected)}] Rate limit 429 on {fid}. Backing off 7s...")
                    time.sleep(7.0)
                    retries -= 1
                else:
                    print(f"[{idx+1}/{len(selected)}] HTTP {e.code} on {fid}: {e.reason}")
                    failed_count += 1
                    break
            except Exception as e:
                print(f"[{idx+1}/{len(selected)}] Error on {fid}: {e}")
                retries -= 1
                time.sleep(6.0)

        # Enforce rate-limit cooldown
        time.sleep(5.5)

    print("\nIngestion Completed!")
    print(f"  Total targeted: {len(selected)}")
    print(f"  Newly fetched: {success_count}")
    print(f"  Already cached: {skipped_count}")
    print(f"  Failed: {failed_count}")


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 265
    run_ingestion(count)
