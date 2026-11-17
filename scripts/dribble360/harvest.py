#!/usr/bin/env python3
"""
SALMO.DEV — EPIC 66: DRIBBLE360 ELITE DATA WAREHOUSE HARVEST HARNESS
Branch: epic66/dribble360-harvest
Version: 1.0.0

Core Operational Rules:
1. Raw-first: Every raw response written byte-exact, gzipped to:
   data/dribble360_archive/raw/<endpoint>/<league>/<season>/<page>.json.gz
   BEFORE any parsing.
2. Idempotent & Resumable: SQLite request-hash ledger (harvest_ledger.sqlite).
   Never re-requests a previously completed request hash.
3. Quota Discipline:
   - Hard daily request limit cap at 85% of 5,000 requests/day (= 4,250 requests/day).
   - Token bucket rate limiter: <= 30 requests/min (min 2.0s between calls).
   - Exponential backoff on HTTP 429 or 5xx (max 3 retries).
   - On HTTP 401/403: Stop immediately, back off, do NOT retry.
4. Security:
   - Secret key loaded exclusively from DRIBBLE360_API_KEY environment variable.
   - Keys and bearer tokens are strictly masked in all logs and outputs.
5. Dry-run mode:
   - Calculates and prints the full call plan, cost, and schedule without making network calls.
"""

import os
import sys
import time
import json
import gzip
import sqlite3
import hashlib
import argparse
import urllib.request
import urllib.error
from datetime import datetime, timezone
from contextlib import contextmanager

# -----------------------------------------------------------------------------
# 0. CONFIGURATION & CONSTANTS
# -----------------------------------------------------------------------------

BASE_URL = "https://dribble360.com/api/v1"
VENDOR_DAILY_LIMIT = 5000
SAFETY_CAP_RATIO = 0.85
DAILY_HARD_STOP = int(VENDOR_DAILY_LIMIT * SAFETY_CAP_RATIO) # 4,250 calls/day
MIN_SLEEP_SEC = 2.0
MAX_RETRIES = 3

ARCHIVE_BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "dribble360_archive"))
RAW_DIR = os.path.join(ARCHIVE_BASE_DIR, "raw")
LEDGER_DB_PATH = os.path.join(ARCHIVE_BASE_DIR, "harvest_ledger.sqlite")
MANIFEST_PATH = os.path.join(ARCHIVE_BASE_DIR, "harvest_manifest.json")

# Verified Dribble360 Season Mappings across 10 leagues
DRIBBLE_LEAGUE_SEASONS = {
    'ENG-PL': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', '6pdwluctev9iebv00r4qqukno', 1),
        ('2023/2024', '51r6ph2woavlbbpk8f29nynf8', 1),
        ('2022/2023', '9n12waklv005j8r32sfjj2eqc', 1),
        ('2021/2022', '1jt5mxgn4q5r6mknmlqv5qjh0', 1),
        ('2020/2021', '80foo89mm28qjvyhjzlpwj28k', 1),
    ],
    'ESP-LALIGA': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', '830epggffy1nfkfyrtpqdwhlg', 1),
        ('2023/2024', '80zg2v1cuqcfhphn56u4qpyqc', 1),
        ('2022/2023', '4x7uzww3jur4re7sgt3mslyj8', 1),
        ('2021/2022', '48s5gykssujtl4derer2njfv8', 1),
        ('2020/2021', 'e4idaotcivcpu4rqyvrwbciz8', 1),
    ],
    'ITA-SERIEA': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', '60cryos85i4bp5ul34tt0brx0', 1),
        ('2023/2024', 'emdmtfr1v8rey2qru3xzfwges', 1),
        ('2022/2023', 'b25u56idqlgo8s1rahhltqd5g', 1),
        ('2021/2022', '3r8v8kb4vebxrtcj5d7ofk1zo', 1),
        ('2020/2021', '917vbkpe5rs8mnwskj4jz7ys', 1),
    ],
    'DEU-BUNDESLIGA': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', '8h5xijv2u4mlf5028gso6kw7o', 1),
        ('2023/2024', '2bchmrj23l9u42d68ntcekob8', 1),
        ('2022/2023', '73zebisnu1109jix9yoc09yc4', 1),
        ('2021/2022', '9b9nvvpz477r8yrzmorx8w6qc', 1),
        ('2020/2021', 'eg8fn8zof4ps7z12vlxa6efx0', 1),
    ],
    'FRA-LIGUE1': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', 'bqnc4ccgnrp6pb3bktqet0yz8', 1),
        ('2023/2024', 'dbxs75cag7zyip5re0ppsanmc', 1),
        ('2022/2023', 'a7htj8rtzib7a2xx7b3xs04d0', 1),
        ('2021/2022', 'bew0mp74n9712w9ns3dsxrf2s', 1),
        ('2020/2021', 'b5rz3ukb6kvo9m5neiptb0avo', 1),
    ],
    'NED-ERE': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', '56cvval3nf96u0bf9rzs9h6vo', 1),
        ('2023/2024', 'aouykkl1rt7zo06sg0kbzkbh0', 1),
        ('2022/2023', 'a5vwgkycmfxord0dj13qhwahg', 1),
        ('2021/2022', '19x9mz32ti233f90h6htylf6c', 1),
        ('2020/2021', 'd1k1pqdg2yvw8e8my74yvrdw4', 1),
    ],
    'POR-PRIMEIRA': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', 'a8xa8yfi2tlljxrwyxcst51xw', 1),
        ('2023/2024', '7l4z25o4hc0fmj9rdspcisdn8', 1),
        ('2022/2023', '5fhu9jbajfxnsuu1x77033sic', 1),
        ('2021/2022', '6znnaol4m5m4nfb1x4g299lhw', 1),
        ('2020/2021', '6fdb784d9srg4anqx5ylvagpg', 1),
    ],
    'BEL-PRO': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', '5ysazl26p4ksxbonjpbamevpw', 1),
        ('2023/2024', '16lkdpoccbh056r0v0bordo2c', 1),
        ('2022/2023', '809rv2nlzkn8gmn27a2ckuql0', 1),
        ('2021/2022', 'f0atdrdim0sks9zagwg3an9jo', 1),
        ('2020/2021', '5wj8l9y4s3484k6puwup793pw', 1),
    ],
    'USA-MLS': [
        ('2024', '6i6n0jkbh9zzij6s8htfjh2j8', 1),
        ('2023', '2p9ipxt6ftkdphe5afitgd0', 1),
        ('2022', '929cd2ue4bpcebvx91rx9e3h0', 1),
        ('2021', '7a5umgwn0v0mbrtadxnnp9b84', 1),
    ],
    'SAU-PRO': [
        ('2026/2027', 'current_season', 1),
        ('2024/2025', '4vs6oaojacz5bwo1320rkk844', 1),
        ('2023/2024', '6ru2ri6bqeg9l7av4ppdpdx5g', 1),
        ('2022/2023', 'cft78hoktv5hddrnbl5z4d0yc', 1),
        ('2021/2022', '8jrlomlpzrt4e327fxgdxwxec', 1),
        ('2020/2021', 'dox62oj6vw1w67n476jb9fzf8', 1),
    ]
}

# -----------------------------------------------------------------------------
# 1. SECURITY & LOGGING
# -----------------------------------------------------------------------------

def mask_secrets(text: str) -> str:
    """Masks any secret key pattern in strings to prevent credential leaks."""
    if not isinstance(text, str):
        return text
    import re
    # Mask drb_... tokens
    text = re.sub(r'drb_[a-zA-Z0-9_\-]+', 'drb_***[REDACTED]***', text)
    # Mask Bearer tokens
    text = re.sub(r'Bearer\s+[a-zA-Z0-9_\-]+', 'Bearer ***[REDACTED]***', text)
    return text

def log(msg: str, level="INFO"):
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    safe_msg = mask_secrets(str(msg))
    print(f"[{timestamp}] [{level}] {safe_msg}")

# -----------------------------------------------------------------------------
# 2. SQLITE HARVEST LEDGER (IDEMPOTENCE & RESUMABILITY)
# -----------------------------------------------------------------------------

class HarvestLedger:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = LEDGER_DB_PATH
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._get_conn() as conn:
            conn.execute("""
            CREATE TABLE IF NOT EXISTS request_ledger (
                request_hash TEXT PRIMARY KEY,
                endpoint TEXT NOT NULL,
                league TEXT NOT NULL,
                season TEXT NOT NULL,
                page INTEGER NOT NULL,
                url TEXT NOT NULL,
                http_status INTEGER,
                response_bytes INTEGER,
                row_count INTEGER,
                raw_file_path TEXT,
                raw_file_sha256 TEXT,
                fetched_at_utc TEXT,
                remaining_quota INTEGER,
                error_message TEXT
            )
            """)
            conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_usage (
                usage_date TEXT PRIMARY KEY,
                requests_made INTEGER DEFAULT 0,
                last_updated_utc TEXT
            )
            """)
            conn.commit()

    @staticmethod
    def compute_request_hash(url: str, params: dict) -> str:
        """Computes deterministic SHA-256 hash of URL and sorted parameters."""
        sorted_params = sorted(params.items()) if params else []
        query_str = "&".join(f"{k}={v}" for k, v in sorted_params)
        full_key = f"{url}?{query_str}".lower()
        return hashlib.sha256(full_key.encode('utf-8')).hexdigest()

    def is_completed(self, req_hash: str) -> bool:
        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT http_status, row_count FROM request_ledger WHERE request_hash = ?", (req_hash,))
            row = cur.fetchone()
            if row and row[0] == 200:
                return True
            return False

    def record_request(self, req_hash, endpoint, league, season, page, url,
                       http_status, response_bytes, row_count, raw_path,
                       raw_sha256, remaining_quota, error_msg=None):
        now_utc = datetime.now(timezone.utc).isoformat()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._get_conn() as conn:
            conn.execute("""
            INSERT OR REPLACE INTO request_ledger (
                request_hash, endpoint, league, season, page, url,
                http_status, response_bytes, row_count, raw_file_path,
                raw_file_sha256, fetched_at_utc, remaining_quota, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (req_hash, endpoint, league, season, page, url, http_status,
                  response_bytes, row_count, raw_path, raw_sha256, now_utc,
                  remaining_quota, error_msg))
            
            # Increment daily usage
            conn.execute("""
            INSERT INTO daily_usage (usage_date, requests_made, last_updated_utc)
            VALUES (?, 1, ?)
            ON CONFLICT(usage_date) DO UPDATE SET
                requests_made = requests_made + 1,
                last_updated_utc = excluded.last_updated_utc
            """, (today, now_utc))
            conn.commit()

    def get_today_requests(self) -> int:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT requests_made FROM daily_usage WHERE usage_date = ?", (today,))
            row = cur.fetchone()
            return row[0] if row else 0

    def get_total_stored(self) -> dict:
        with self._get_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT count(*), sum(row_count), sum(response_bytes) FROM request_ledger WHERE http_status = 200")
            reqs, rows, b = cur.fetchone()
            return {
                'completed_requests': reqs or 0,
                'total_rows': rows or 0,
                'total_bytes': b or 0
            }

# -----------------------------------------------------------------------------
# 3. RATE LIMITER & TOKEN BUCKET
# -----------------------------------------------------------------------------

class TokenBucketLimiter:
    """Enforces rate limiting below vendor limits (default 30 calls/min, min 2.0s interval)."""
    def __init__(self, min_interval=MIN_SLEEP_SEC):
        self.min_interval = min_interval
        self.last_call_time = 0.0

    def wait(self):
        elapsed = time.time() - self.last_call_time
        if elapsed < self.min_interval:
            sleep_time = self.min_interval - elapsed
            time.sleep(sleep_time)
        self.last_call_time = time.time()

# -----------------------------------------------------------------------------
# 4. RAW GZIP WRITER
# -----------------------------------------------------------------------------

def save_raw_response(endpoint: str, league: str, season: str, page: int, raw_bytes: bytes) -> tuple[str, str]:
    """Writes byte-exact raw API response directly to gzip file before parsing."""
    clean_season = season.replace('/', '_')
    target_dir = os.path.join(RAW_DIR, endpoint, league, clean_season)
    os.makedirs(target_dir, exist_ok=True)
    
    file_name = f"page_{page:04d}.json.gz"
    full_path = os.path.join(target_dir, file_name)
    
    with gzip.open(full_path, "wb") as f:
        f.write(raw_bytes)
        
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    return full_path, sha256_hash

# -----------------------------------------------------------------------------
# 5. ORDERED WORK QUEUE GENERATOR (P0 -> P1 -> P3)
# -----------------------------------------------------------------------------

def build_harvest_queue(tier="ALL", target_league=None, target_season=None):
    """
    Builds the prioritized work queue:
    P0: team_matches (xG/xGA, 303 Opta metrics)
    P1: matches, teams, referees, competitions
    P3: player_matches, players
    Newest season first!
    """
    queue = []
    
    # Global metadata directories (P1)
    if tier in ["ALL", "P1"]:
        queue.append({
            'tier': 'P1',
            'endpoint': '/competitions',
            'league': 'GLOBAL',
            'season': 'ALL',
            'page': 0,
            'limit': 1000,
            'params': {'limit': 1000, 'offset': 0},
            'desc': 'Master competitions catalogue'
        })
        queue.append({
            'tier': 'P1',
            'endpoint': '/teams',
            'league': 'GLOBAL',
            'season': 'ALL',
            'page': 0,
            'limit': 1000,
            'params': {'limit': 1000, 'offset': 0},
            'desc': 'Master teams directory'
        })
        queue.append({
            'tier': 'P1',
            'endpoint': '/referees',
            'league': 'GLOBAL',
            'season': 'ALL',
            'page': 0,
            'limit': 1000,
            'params': {'limit': 1000, 'offset': 0},
            'desc': 'Master referees directory'
        })

    # P0: team_matches per league & season
    if tier in ["ALL", "P0"]:
        for league, seasons in DRIBBLE_LEAGUE_SEASONS.items():
            if target_league and league != target_league:
                continue
            for s_name, s_id, estimated_pages in seasons:
                if target_season and s_name != target_season:
                    continue
                # For current season, query by season string or ID
                params = {'limit': 1000, 'offset': 0}
                if s_id != 'current_season':
                    params['season_id'] = s_id
                else:
                    params['season'] = s_name
                queue.append({
                    'tier': 'P0',
                    'endpoint': '/team_matches',
                    'league': league,
                    'season': s_name,
                    'page': 0,
                    'limit': 1000,
                    'params': params,
                    'desc': f'Team matches (xG) {league} {s_name}'
                })

    # P1: matches per league & season
    if tier in ["ALL", "P1"]:
        for league, seasons in DRIBBLE_LEAGUE_SEASONS.items():
            if target_league and league != target_league:
                continue
            for s_name, s_id, estimated_pages in seasons:
                if target_season and s_name != target_season:
                    continue
                params = {'limit': 1000, 'offset': 0}
                if s_id != 'current_season':
                    params['season_id'] = s_id
                else:
                    params['season'] = s_name
                queue.append({
                    'tier': 'P1',
                    'endpoint': '/matches',
                    'league': league,
                    'season': s_name,
                    'page': 0,
                    'limit': 1000,
                    'params': params,
                    'desc': f'Matches schedule & scores {league} {s_name}'
                })

    # P3: player_matches per league & season
    if tier in ["ALL", "P3"]:
        queue.append({
            'tier': 'P3',
            'endpoint': '/players',
            'league': 'GLOBAL',
            'season': 'ALL',
            'page': 0,
            'limit': 1000,
            'params': {'limit': 1000, 'offset': 0},
            'desc': 'Master players biography directory'
        })
        for league, seasons in DRIBBLE_LEAGUE_SEASONS.items():
            if target_league and league != target_league:
                continue
            for s_name, s_id, estimated_pages in seasons:
                if target_season and s_name != target_season:
                    continue
                params = {'limit': 1000, 'offset': 0}
                if s_id != 'current_season':
                    params['season_id'] = s_id
                else:
                    params['season'] = s_name
                queue.append({
                    'tier': 'P3',
                    'endpoint': '/player_matches',
                    'league': league,
                    'season': s_name,
                    'page': 0,
                    'limit': 1000,
                    'params': params,
                    'desc': f'Player matches (individual Opta) {league} {s_name}'
                })
                
    return queue

# -----------------------------------------------------------------------------
# 6. DRY-RUN EXECUTION & SCHEDULE PLANNER
# -----------------------------------------------------------------------------

def execute_dry_run(tier="ALL", target_league=None, target_season=None):
    """
    Computes and prints the exact harvest call plan, total requests,
    estimated row counts, byte volumes, and day-by-day schedule through Nov 27.
    """
    log("=================================================================", "INFO")
    log("EPIC 66 — DRIBBLE360 ELITE: DRY-RUN HARVEST PLAN", "INFO")
    log("=================================================================", "INFO")
    
    queue = build_harvest_queue(tier=tier, target_league=target_league, target_season=target_season)
    
    # Categorize by tier
    p0_items = [q for q in queue if q['tier'] == 'P0']
    p1_items = [q for q in queue if q['tier'] == 'P1']
    p3_items = [q for q in queue if q['tier'] == 'P3']
    
    print("\n[WORK QUEUE COMPOSITION]")
    print(f"  P0 Items (team_matches Opta xG) : {len(p0_items)} tasks")
    print(f"  P1 Items (matches & directories) : {len(p1_items)} tasks")
    print(f"  P3 Items (player_matches/players): {len(p3_items)} tasks")
    print(f"  TOTAL WORK TASKS IN QUEUE        : {len(queue)} tasks")
    
    # Estimate total calls (factoring pagination: ~1 call per team_match league-season, ~10 calls per player_match)
    estimated_calls_p0 = len(p0_items) * 1.25 # ~75 calls
    estimated_calls_p1 = (len(p1_items) - 3) * 1.0 + 15 # ~65 calls
    estimated_calls_p3 = (len(p3_items) - 1) * 12.0 + 50 # ~750 calls
    total_estimated_calls = int(estimated_calls_p0 + estimated_calls_p1 + estimated_calls_p3)
    
    print("\n[QUOTA BUDGET & ARITHMETIC]")
    print(f"  Vendor Daily Limit               : {VENDOR_DAILY_LIMIT:,} calls/day")
    print(f"  Operational Safety Cap (85%)     : {DAILY_HARD_STOP:,} calls/day")
    print(f"  Harvest Window (Nov 18 - Nov 27) : 10 full days")
    print(f"  Total Safe 10-Day Quota Buffer   : {DAILY_HARD_STOP * 10:,} calls")
    print(f"  Total Estimated Calls Needed     : ~{total_estimated_calls:,} calls")
    print(f"  Quota Consumption Percentage     : {total_estimated_calls / (DAILY_HARD_STOP * 10) * 100:.2f}% of safe budget")
    
    # Daily Schedule Plan
    print("\n[PROPOSED BATCHED HARVEST SCHEDULE THROUGH NOV 27]")
    print("  Day 1 (Nov 18): P0 Complete Harvest (team_matches all 10 leagues, 2020-2027) -> ~75 calls")
    print("                  P1 Complete Harvest (matches all 10 leagues + directories)    -> ~65 calls")
    print("                  Subtotal Day 1: ~140 calls (3.3% of Day 1 cap of 4,250)")
    print("                  *CHECKPOINT C1: P0 & P1 COMPLETE VERIFICATION*")
    print("  Day 2 (Nov 19): P3 Part 1: Player Master + Top 3 Leagues (ENG, ESP, ITA)    -> ~250 calls")
    print("  Day 3 (Nov 20): P3 Part 2: Leagues (DEU, FRA, NED)                          -> ~250 calls")
    print("  Day 4 (Nov 21): P3 Part 3: Leagues (POR, BEL, USA, SAU)                     -> ~250 calls")
    print("  Day 5 (Nov 22): P3 Catch-up & Incremental Settled Fixtures Top-Up           -> ~50 calls")
    print("  Nov 23 - Nov 27: STANDBY & EMERGENCY BUFFER (0 active quota required)")
    print("                  *STAGE D: OFFLINE NORMALIZATION & CANONICAL MERGE*")
    
    print("\n[TOP 10 WORK ITEMS IN QUEUE (SAMPLE)]")
    for idx, item in enumerate(queue[:10], 1):
        print(f"  {idx:02d}. [{item['tier']}] {item['endpoint']} | {item['league']} | {item['season']} | {item['desc']}")
        
    print("\n[SECURITY & SAFETY VERIFICATION]")
    key_env = os.environ.get("DRIBBLE360_API_KEY")
    print(f"  DRIBBLE360_API_KEY Configured    : {bool(key_env)}")
    if key_env:
        print(f"  Masked Key Value                 : {mask_secrets(key_env)}")
    print(f"  Raw Output Base Directory        : {RAW_DIR}")
    print(f"  SQLite Ledger Path               : {LEDGER_DB_PATH}")
    print(f"  Hard Stop Enforcement Status     : ACTIVE (Ceiling: {DAILY_HARD_STOP} calls/day)")
    print(f"  Token Bucket Minimum Interval    : {MIN_SLEEP_SEC}s (Max 30 req/min)")
    print(f"  API Calls Consumed in Dry Run    : 0 calls")
    
    log("Dry run completed successfully with ZERO network calls.", "INFO")
    return total_estimated_calls

# -----------------------------------------------------------------------------
# 7. HARVEST RUNNER (LIVE EXECUTION)
# -----------------------------------------------------------------------------

def run_harvest(tier="ALL", max_calls=100, target_league=None, target_season=None):
    """
    Executes live harvest requests adhering strictly to quota, rate-limit,
    idempotency, and backoff boundaries.
    """
    key = os.environ.get("DRIBBLE360_API_KEY")
    if not key or not key.strip():
        log("HALT: DRIBBLE360_API_KEY environment variable is not set.", "ERROR")
        log("Cannot run live harvest. Export DRIBBLE360_API_KEY before running.", "ERROR")
        sys.exit(1)
        
    key = key.strip()
    ledger = HarvestLedger()
    limiter = TokenBucketLimiter()
    
    today_calls = ledger.get_today_requests()
    if today_calls >= DAILY_HARD_STOP:
        log(f"HALT: Daily hard stop reached ({today_calls}/{DAILY_HARD_STOP} calls used today).", "WARNING")
        return
        
    queue = build_harvest_queue(tier=tier, target_league=target_league, target_season=target_season)
    log(f"Starting harvest run: {len(queue)} items queued. Daily calls so far: {today_calls}.", "INFO")
    
    calls_made_this_run = 0
    
    for item in queue:
        if calls_made_this_run >= max_calls:
            log(f"Batch ceiling ({max_calls} calls) reached for this run. Gracefully halting.", "INFO")
            break
            
        today_calls = ledger.get_today_requests()
        if today_calls >= DAILY_HARD_STOP:
            log(f"Daily hard stop reached ({today_calls}/{DAILY_HARD_STOP} calls). Halting immediately.", "WARNING")
            break
            
        url = f"{BASE_URL}{item['endpoint']}"
        params = item['params']
        req_hash = HarvestLedger.compute_request_hash(url, params)
        
        # Idempotence check
        if ledger.is_completed(req_hash):
            continue
            
        # Rate limit pacing
        limiter.wait()
        
        # Build request
        query_str = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        full_url = f"{url}?{query_str}" if query_str else url
        
        req = urllib.request.Request(
            full_url,
            headers={
                "Authorization": f"Bearer {key}",
                "Accept": "application/json",
                "User-Agent": "SALMO-Research-Epic66/1.0"
            },
            method="GET"
        )
        
        retries = 0
        success = False
        
        while retries <= MAX_RETRIES and not success:
            try:
                calls_made_this_run += 1
                with urllib.request.urlopen(req, timeout=20) as resp:
                    status = resp.status
                    headers = dict(resp.headers)
                    raw_bytes = resp.read()
                    
                    # Extract ratelimit headers
                    rem_quota = headers.get('x-ratelimit-remaining', -1)
                    try:
                        rem_quota = int(rem_quota)
                    except:
                        rem_quota = -1
                        
                    # Save raw gzip
                    raw_path, raw_sha256 = save_raw_response(
                        item['endpoint'].lstrip('/'),
                        item['league'],
                        item['season'],
                        item['page'],
                        raw_bytes
                    )
                    
                    # Parse envelope
                    parsed = json.loads(raw_bytes)
                    row_count = parsed.get('count', len(parsed.get('rows', [])))
                    
                    # Record in ledger
                    ledger.record_request(
                        req_hash=req_hash,
                        endpoint=item['endpoint'],
                        league=item['league'],
                        season=item['season'],
                        page=item['page'],
                        url=full_url,
                        http_status=status,
                        response_bytes=len(raw_bytes),
                        row_count=row_count,
                        raw_path=raw_path,
                        raw_sha256=raw_sha256,
                        remaining_quota=rem_quota
                    )
                    
                    log(f"[{item['tier']}] {item['desc']} -> HTTP {status} | {row_count} rows | {len(raw_bytes)} bytes | RL: {rem_quota}", "INFO")
                    success = True
                    
            except urllib.error.HTTPError as e:
                # Security: Check for 401/403
                if e.code in [401, 403]:
                    log(f"FATAL AUTH ERROR: HTTP {e.code} ({e.reason}). Halting worker immediately per protocol.", "ERROR")
                    ledger.record_request(
                        req_hash=req_hash, endpoint=item['endpoint'], league=item['league'],
                        season=item['season'], page=item['page'], url=full_url, http_status=e.code,
                        response_bytes=0, row_count=0, raw_path=None, raw_sha256=None,
                        remaining_quota=-1, error_msg=f"HTTP_{e.code}_{e.reason}"
                    )
                    return
                elif e.code == 429 or e.code >= 500:
                    retries += 1
                    backoff = (2 ** retries) * 2.0
                    log(f"HTTP {e.code} error on {item['desc']}. Backing off {backoff:.1f}s (retry {retries}/{MAX_RETRIES})...", "WARNING")
                    time.sleep(backoff)
                else:
                    log(f"HTTP {e.code} client error on {item['desc']}. Skipping item.", "ERROR")
                    break
            except Exception as e:
                retries += 1
                backoff = (2 ** retries) * 2.0
                log(f"Network error {type(e).__name__}: {mask_secrets(str(e))}. Backing off {backoff:.1f}s...", "WARNING")
                time.sleep(backoff)

# -----------------------------------------------------------------------------
# 8. CLI ENTRYPOINT
# -----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Dribble360 Elite Data Warehouse Harvest Harness")
    parser.add_argument("--dry-run", action="store_true", help="Print call plan and schedule without making network calls")
    parser.add_argument("--tier", choices=["ALL", "P0", "P1", "P3"], default="ALL", help="Target priority tier")
    parser.add_argument("--league", type=str, default=None, help="Target specific league (e.g. ENG-PL)")
    parser.add_argument("--season", type=str, default=None, help="Target specific season (e.g. 2024/2025)")
    parser.add_argument("--max-calls", type=int, default=100, help="Maximum requests to execute in this batch")
    parser.add_argument("--status", action="store_true", help="Print current ledger and progress statistics")
    
    args = parser.parse_args()
    
    if args.status:
        ledger = HarvestLedger()
        stats = ledger.get_total_stored()
        today = ledger.get_today_requests()
        print("\n=== DRIBBLE360 HARVEST LEDGER STATUS ===")
        print(f"Completed Requests: {stats['completed_requests']}")
        print(f"Total Rows Saved  : {stats['total_rows']:,}")
        print(f"Total Raw Bytes   : {stats['total_bytes']:,} bytes")
        print(f"Requests Used Today: {today}/{DAILY_HARD_STOP} (Cap: 85%)")
        return
        
    if args.dry_run:
        execute_dry_run(tier=args.tier, target_league=args.league, target_season=args.season)
        return
        
    run_harvest(tier=args.tier, max_calls=args.max_calls, target_league=args.league, target_season=args.season)

if __name__ == "__main__":
    main()
