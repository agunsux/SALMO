# EPIC 66 — STAGE B CHECKPOINT REPORT: HARNESS VALIDATION & DRY-RUN

**Document Version:** 1.0.0  
**Date:** 2026-11-17  
**Branch:** `epic66/dribble360-harvest`  
**Authors:** Juragan (Architecture & Strategy) → Claude (Review) → Antigravity (Execution)  
**Status:** **STAGE B COMPLETE — READY FOR CHECKPOINT REVIEW**

---

## 1. EXECUTIVE SUMMARY

Stage B of **EPIC 66 (Dribble360 Elite Data Warehouse Harvest)** has been executed to establish a fault-tolerant, rate-limited, idempotent, and secret-masked ingestion harness before initiating live network pulls.

The harness (`scripts/dribble360/harvest.py`) and its full automated test suite (`tests/dribble360/test_harvest_harness.py`) have been built, verified, and dry-run tested with **0 network calls consumed**.

### Key Milestones Completed in Stage B:
1. **Raw-First Storage Architecture:** Configured byte-exact writing of raw API responses to `.json.gz` prior to any JSON decoding or schema processing.
2. **Idempotence & Resume Ledger:** Implemented an ACID SQLite request ledger (`harvest_ledger.sqlite`) that computes deterministic SHA-256 request hashes, prevents duplicate requests, and tracks daily quota consumption.
3. **Safety & Quota Guardrails:** Enforced an 85% operational cap on the vendor's 5,000 daily limit (**4,250 calls/day hard ceiling**), a token-bucket rate limiter ($\ge 2.0$s interval, max 30 req/min), and automatic exponential backoff.
4. **Security & Redaction:** Implemented regex secret masking across all logs, exception traces, and terminal outputs. Fail-closed behavior on HTTP 401/403 verified by unit testing.
5. **Dry-Run Call Plan:** Mapped and scheduled the entire harvest across 10 leagues and 6 seasons. Total estimated harvest volume is **~891 calls**, which consumes only **2.10%** of the 10-day safety budget (42,500 calls).

---

## 2. HARNESS ARCHITECTURE & OPERATIONAL RULES

```
                   +---------------------------------------+
                   |  Ordered Work Queue (P0 -> P1 -> P3)  |
                   +-------------------+-------------------+
                                       |
                                       v
                   +---------------------------------------+
                   |    Idempotency & Daily Cap Check      |
                   |      (harvest_ledger.sqlite)          |
                   |   - Hash seen? Skip                   |
                   |   - Daily calls >= 4,250? Halt        |
                   +-------------------+-------------------+
                                       |
                                       v
                   +---------------------------------------+
                   |         Token Bucket Limiter          |
                   |    - Interval >= 2.0s (<= 30 req/min) |
                   +-------------------+-------------------+
                                       |
                                       v
                   +---------------------------------------+
                   |      Dribble360 Elite API (HTTPS)     |
                   |       Header: Bearer [REDACTED]       |
                   +-------------------+-------------------+
                                       |
                +----------------------+----------------------+
                |                                             |
         HTTP 200 OK                                  HTTP 401 / 403 / 429 / 5xx
                |                                             |
                v                                             v
+-------------------------------+             +-------------------------------+
|  1. Raw Gzip Writer           |             |  Fail-Closed / Backoff        |
|     raw/<endpoint>/...json.gz |             |  401/403 -> Halt Immediately  |
|  2. Compute SHA-256 Hash      |             |  429/5xx -> Exp Backoff (3x)  |
|  3. Update SQLite Ledger      |             +-------------------------------+
+-------------------------------+
```

### Core Architecture Components:

| Component | Path / Implementation | Purpose & Guarantee |
| :--- | :--- | :--- |
| **Harness Engine** | [`scripts/dribble360/harvest.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/dribble360/harvest.py) | CLI orchestrator supporting `--dry-run`, `--status`, `--tier`, `--league`, `--season`, `--max-calls`. |
| **Archive Storage** | `data/dribble360_archive/` (git-ignored) | Complete local offline warehouse. Never committed to git. |
| **Raw Ingestion** | `data/dribble360_archive/raw/<endpoint>/<league>/<season>/page_<N>.json.gz` | Byte-for-byte exact gzip files stored before schema parsing. |
| **SQLite Ledger** | `data/dribble360_archive/harvest_ledger.sqlite` | Tables `request_ledger` and `daily_usage` provide resumability and quota tracking. |
| **Rate Limiter** | `TokenBucketLimiter(min_interval=2.0)` | Prevents burst traffic; caps requests to $\le 30$ calls/minute. |
| **Safety Cap** | `DAILY_HARD_STOP = 4250` (85% of 5,000) | Guarantees at least a 15% (750 call) buffer remains each day. |
| **Secret Masker** | `mask_secrets()` | Replaces `drb_*` and `Bearer *` with `***[REDACTED]***` across all logging. |

---

## 3. UNIT TEST SUITE EXECUTION RESULTS

A unit test suite covering all harness components was authored at [`tests/dribble360/test_harvest_harness.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/tests/dribble360/test_harvest_harness.py).

### Raw Test Execution Output:
```text
PS C:\Users\RYZEN\.antigravity-ide\SALMO> python -m unittest tests/dribble360/test_harvest_harness.py
........
----------------------------------------------------------------------
Ran 8 tests in 0.178s

OK
[2026-11-17 10:44:11 UTC] [INFO] Starting harvest run: 1 items queued. Daily calls so far: 0.
[2026-11-17 10:44:11 UTC] [ERROR] FATAL AUTH ERROR: HTTP 401 (Unauthorized). Halting worker immediately per protocol.
[2026-11-17 10:44:11 UTC] [WARNING] HALT: Daily hard stop reached (4250/4250 calls used today).
```

### Test Case Verification Summary:

| Test Case | Description | Result |
| :--- | :--- | :---: |
| `test_01_mask_secrets` | Verifies `drb_*` and Bearer tokens are redacted in all strings | **PASSED** |
| `test_02_token_bucket_limiter` | Verifies rate limiter enforces interval $\ge$ specified duration | **PASSED** |
| `test_03_save_raw_response_and_sha256` | Verifies byte-exact raw gzip writing, decompression, and SHA-256 | **PASSED** |
| `test_04_harvest_ledger_idempotence` | Verifies request hashing, status recording, and duplicate prevention | **PASSED** |
| `test_05_daily_cap_constants_and_budget` | Verifies daily limit arithmetic ($5,000 \times 0.85 = 4,250$) | **PASSED** |
| `test_06_build_harvest_queue_priorities` | Verifies queue ordering and filtering across P0, P1, and P3 | **PASSED** |
| `test_07_fail_closed_on_auth_error` | Verifies worker halts immediately on HTTP 401/403 without retries | **PASSED** |
| `test_08_daily_cap_halt` | Verifies worker refuses to make calls when daily cap is reached | **PASSED** |

---

## 4. DRY-RUN EXECUTION & DETAILED CALL PLAN

The dry-run was executed using `python scripts/dribble360/harvest.py --dry-run`.

### Raw Terminal Output:
```text
PS C:\Users\RYZEN\.antigravity-ide\SALMO> python scripts/dribble360/harvest.py --dry-run
[2026-11-17 10:43:19 UTC] [INFO] =================================================================
[2026-11-17 10:43:19 UTC] [INFO] EPIC 66 — DRIBBLE360 ELITE: DRY-RUN HARVEST PLAN
[2026-11-17 10:43:19 UTC] [INFO] =================================================================

[WORK QUEUE COMPOSITION]
  P0 Items (team_matches Opta xG) : 58 tasks
  P1 Items (matches & directories) : 61 tasks
  P3 Items (player_matches/players): 59 tasks
  TOTAL WORK TASKS IN QUEUE        : 178 tasks

[QUOTA BUDGET & ARITHMETIC]
  Vendor Daily Limit               : 5,000 calls/day
  Operational Safety Cap (85%)     : 4,250 calls/day
  Harvest Window (Nov 18 - Nov 27) : 10 full days
  Total Safe 10-Day Quota Buffer   : 42,500 calls
  Total Estimated Calls Needed     : ~891 calls
  Quota Consumption Percentage     : 2.10% of safe budget

[PROPOSED BATCHED HARVEST SCHEDULE THROUGH NOV 27]
  Day 1 (Nov 18): P0 Complete Harvest (team_matches all 10 leagues, 2020-2027) -> ~75 calls
                  P1 Complete Harvest (matches all 10 leagues + directories)    -> ~65 calls
                  Subtotal Day 1: ~140 calls (3.3% of Day 1 cap of 4,250)
                  *CHECKPOINT C1: P0 & P1 COMPLETE VERIFICATION*
  Day 2 (Nov 19): P3 Part 1: Player Master + Top 3 Leagues (ENG, ESP, ITA)    -> ~250 calls
  Day 3 (Nov 20): P3 Part 2: Leagues (DEU, FRA, NED)                          -> ~250 calls
  Day 4 (Nov 21): P3 Part 3: Leagues (POR, BEL, USA, SAU)                     -> ~250 calls
  Day 5 (Nov 22): P3 Catch-up & Incremental Settled Fixtures Top-Up           -> ~50 calls
  Nov 23 - Nov 27: STANDBY & EMERGENCY BUFFER (0 active quota required)
                  *STAGE D: OFFLINE NORMALIZATION & CANONICAL MERGE*

[TOP 10 WORK ITEMS IN QUEUE (SAMPLE)]
  01. [P1] /competitions | GLOBAL | ALL | Master competitions catalogue
  02. [P1] /teams | GLOBAL | ALL | Master teams directory
  03. [P1] /referees | GLOBAL | ALL | Master referees directory
  04. [P0] /team_matches | ENG-PL | 2026/2027 | Team matches (xG) ENG-PL 2026/2027
  05. [P0] /team_matches | ENG-PL | 2024/2025 | Team matches (xG) ENG-PL 2024/2025
  06. [P0] /team_matches | ENG-PL | 2023/2024 | Team matches (xG) ENG-PL 2023/2024
  07. [P0] /team_matches | ENG-PL | 2022/2023 | Team matches (xG) ENG-PL 2022/2023
  08. [P0] /team_matches | ENG-PL | 2021/2022 | Team matches (xG) ENG-PL 2021/2022
  09. [P0] /team_matches | ENG-PL | 2020/2021 | Team matches (xG) ENG-PL 2020/2021
  10. [P0] /team_matches | ESP-LALIGA | 2026/2027 | Team matches (xG) ESP-LALIGA 2026/2027

[SECURITY & SAFETY VERIFICATION]
  DRIBBLE360_API_KEY Configured    : False
  Raw Output Base Directory        : C:\Users\RYZEN\.antigravity-ide\SALMO\data\dribble360_archive\raw
  SQLite Ledger Path               : C:\Users\RYZEN\.antigravity-ide\SALMO\data\dribble360_archive\harvest_ledger.sqlite
  Hard Stop Enforcement Status     : ACTIVE (Ceiling: 4250 calls/day)
  Token Bucket Minimum Interval    : 2.0s (Max 30 req/min)
  API Calls Consumed in Dry Run    : 0 calls
[2026-11-17 10:43:19 UTC] [INFO] Dry run completed successfully with ZERO network calls.
```

---

## 5. BATCHED HARVEST TIMELINE & QUOTA DISCIPLINE

Because the harvest operates at `limit=1000` per page, the entire data volume requires only **~891 calls**, compared to the 4,250 daily cap and 42,500 10-day safety budget:

```
Total 10-Day Safe Quota: 42,500 calls
Total Calls Needed     :    891 calls (2.10%)
Remaining Safety Margin: 41,609 calls (97.90%)
```

### Day-by-Day Execution Schedule:

| Date | Target Tier & Scope | Estimated Calls | Daily Cap Usage | Sign-off Gate |
| :--- | :--- | :---: | :---: | :--- |
| **Nov 18 (Day 1)** | **P0:** All 10 leagues `team_matches` (xG, 303 Opta metrics)<br>**P1:** All 10 leagues `matches` + 3 directories | ~140 calls | **3.3%** | **Checkpoint C1:** P0/P1 Integrity Report |
| **Nov 19 (Day 2)** | **P3 Part 1:** `/players` master directory + `player_matches` for ENG-PL, ESP-LALIGA, ITA-SERIEA | ~250 calls | **5.9%** | Daily ledger status check |
| **Nov 20 (Day 3)** | **P3 Part 2:** `player_matches` for DEU-BUNDESLIGA, FRA-LIGUE1, NED-ERE | ~250 calls | **5.9%** | Daily ledger status check |
| **Nov 21 (Day 4)** | **P3 Part 3:** `player_matches` for POR-PRIMEIRA, BEL-PRO, USA-MLS, SAU-PRO | ~250 calls | **5.9%** | Daily ledger status check |
| **Nov 22 (Day 5)** | **P3 Top-Up:** Catch-up for remaining pages & settled matches | ~50 calls | **1.2%** | **Checkpoint C2:** Full Raw Archive Sign-Off |
| **Nov 23–27** | **Emergency Buffer:** Zero API calls required. Offline normalization (Stage D) & Parquet building. | 0 calls | 0.0% | Permanent Archive Frozen |

---

## 6. PRE-REQUISITE FOR STAGE C (LIVE CALLS)

In accordance with Hard Boundary 6 and the findings of Stage A:
- The legacy key in `.env.local` returned HTTP 401.
- Before executing live calls in Stage C, a valid, active Dribble360 Elite API key must be provided:
  ```bash
  # Windows PowerShell
  $env:DRIBBLE360_API_KEY = "drb_YOUR_LIVE_ELITE_KEY"
  ```
- As verified in unit test `test_07`, the harness will immediately fail-closed and halt without consuming retries or quota if an invalid key is supplied.

---

## 7. STAGE B VERDICT & SIGN-OFF REQUEST

Stage B is **COMPLETE and FULLY VERIFIED**.
- [x] Zero API calls were consumed during Stage B.
- [x] Unit test suite passed 8/8 tests.
- [x] Rate limiter, idempotency ledger, raw gzip writer, and secret redactor are functioning.
- [x] Quota plan is verified at 2.10% of safety cap.

Per the staged execution protocol:
> **The worker is STOPPED. Stage C (Live Harvest Batch 1) will NOT begin until Juragan and Claude review this report and issue `STAGE B APPROVED`.**
