# EPIC 69 — PHASE 1: LEDGER COMPLETENESS & ARCHITECTURAL INVENTORY AUDIT

**SALMO.DEV — Quantitative Research Governance & Forensic Audit**  
**Audit Executed:** 2026-11-18  
**Branch:** `epic68/underdog-edge-verification`  
**Classification:** FORENSIC AUDIT ONLY — PRODUCTION LOCKED  

---

## 1. Executive Summary & Architectural Disconnect

A forensic audit of all data storage structures across the SALMO repository reveals an **architectural dichotomy**:

1. **The Canonical PostgreSQL / Supabase Schema (`data/schema_canonical.sql`):**
   - Designed to host production and research tables: `public.matches`, `public.market_snapshots`, `public.decisions`, `public.prediction_ledger`, `public.daily_picks`, `public.settlement_results`.
   - **Current Operational Status:** **DISCONNECTED / UNPOPULATED**. Local execution environments do not maintain an active connection (`ECONNREFUSED 127.0.0.1:5432`), and zero research or historical fixtures have been loaded into this relational database.
2. **The Filesystem Research Data Warehouse:**
   - SALMO's quantitative research, walk-forward validation (EPIC 67B), holdout evaluation (EPIC 68B), and shadow tracking operate entirely via **filesystem-based tabular files** (Apache Parquet, JSON Lines, CSV, and SQLite).
   - While the Parquet research warehouse contains **17,352 historical fixtures** (2015–2026) and **500 holdout fixtures** (2026/2027), the JSON Lines prediction ledgers are fragmented, with multiple staging, pilot, and multi-league files exhibiting significant coverage gaps and unsettled records.

Consequently, while the **offline research datasets are complete and structurally intact for the Big 5 European leagues**, the **prediction and settlement ledgers are fragmented and incomplete**, and the **relational database ledger is completely unpopulated**.

---

## 2. Comprehensive Repository Ledger Inventory

Every data storage file across the repository was inspected, parsed, and enumerated. Below is the full forensic inventory:

| Storage Type | File Identifier / Path | Size (Bytes) | Total Records | Date Range | Leagues Covered | Operational Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Parquet** | `canonical_research_v1.parquet` | 727,502 | 17,352 | 2015-08-08 – 2026-05-24 | 5 (E0, SP1, D1, I1, F1) | **Complete / Frozen** |
| **Parquet** | `scratch/epic67b_evaluations.parquet` | 3,362,005 | 157,488 | Walk-Forward Folds 1–6 | 5 (E0, SP1, D1, I1, F1) | **Complete / Frozen** |
| **Parquet** | `data/research/holdout_2026_2027/dataset/holdout_2026_2027.parquet` | 66,763 | 500 | 2026-08-15 – 2026-11-08 | 5 (E0, SP1, D1, I1, F1) | **Complete / Frozen** |
| **Parquet** | `data/research/holdout_2026_2027/dataset/holdout_2026_2027_candidate_universe.parquet` | 153,807 | 2,000 | 2026-08-15 – 2026-11-08 | 5 (E0, SP1, D1, I1, F1) | **Complete / Frozen** |
| **CSV** | `docs/epic68/EPIC68B_HOLDOUT_EVIDENCE.csv` | 9,769 | 27 | 2026-08-16 – 2026-11-07 | 4 (E0, SP1, D1, I1) | **Complete / Frozen** |
| **JSONL** | `data/verification/live_prediction_ledger.jsonl` | 35,690 | 30 | 2026-10-06 | None (Legacy MW) | **Incomplete (18 Pending)** |
| **JSONL** | `data/verification/all_leagues_research_ledger.jsonl` | 450,918 | 336 | 2026-10-10 – 2026-10-16 | 15 Leagues | **Incomplete (324 Pending)** |
| **JSONL** | `data/verification/production_run_ledger.jsonl` | 38,275 | 60 | 2026-10-06 | None (Legacy MW) | **Pre-settlement Run Log** |
| **JSONL** | `data/verification/quarantined_mw5_pilot_ledger.jsonl` | 31,483 | 30 | 2026-09-18 | None (Legacy MW5) | **Quarantined / Deprecated** |
| **JSONL** | `data/verification/staging_research_only_ledger.jsonl` | 16,500 | 20 | 2026-10-10 – 2026-10-12 | 1 (Premier League) | **Staging Unsettled** |
| **JSONL** | `data/verification/staging_settled_research_ledger.jsonl` | 17,956 | 20 | 2026-10-10 – 2026-10-12 | 1 (Premier League) | **Staging (8 Settled)** |
| **JSONL** | `data/research/fivedollar_shadow/shadow_prediction_ledger.jsonl` | 743,367 | 633 | Undated (Live/Shadow) | Multiple (External) | **Active (39 Pending)** |
| **JSONL** | `data/sync/handicaplab_sync_ledger.jsonl` | 535,886 | 549 | 2026-09-25 – 2026-10-02 | 17 Leagues | **Halted Sync (549 Pending)** |
| **JSONL** | `data/quota/api_football_gateway_ledger.jsonl` | 31,332 | 112 | Undated (Gateway Logs) | N/A (Telemetry) | **Operational Log** |
| **SQLite** | `data/dribble360_archive/harvest_ledger.sqlite` | 20,480 | 0 | None | None | **Empty Schema Only** |
| **PostgreSQL**| Supabase / Local PostgreSQL (`data/schema_canonical.sql`) | 0 | 0 | None | None | **Disconnected / Unpopulated** |

---

## 3. Schema & Data Attribute Forensics

### 3.1 Research Parquet Warehouse (`canonical_research_v1.parquet`)
- **Row Count:** 17,352 fixtures.
- **Column Count:** 50 fields.
- **Date Range:** 2015-08-08 to 2026-05-24 (11 full seasons).
- **Competitions:**
  - `E0` (English Premier League): 4,180 matches
  - `SP1` (Spanish La Liga): 4,180 matches
  - `I1` (Italian Serie A): 4,179 matches
  - `D1` (German Bundesliga): 3,366 matches
  - `F1` (French Ligue 1): 1,447 matches
- **Attribute Completeness:**
  - Mandatory match identifiers (`match_id`, `season`, `league`, `date`, `home_team`, `away_team`): **0 nulls (100% complete)**.
  - Final scores (`home_score`, `away_score`): **0 nulls (100% complete)**.
  - Pinnacle Opening Odds (`pinnacle_home_opening`, `pinnacle_away_opening`, `pinnacle_draw_opening`): **0 nulls (100% complete)**.
  - Asian Handicap Lines & Odds (`ah_line`, `pinnacle_ah_home_opening`, `pinnacle_ah_away_opening`): **0 nulls (100% complete)**.
  - Over/Under 2.5 Odds (`pinnacle_over_opening`, `pinnacle_under_opening`): **0 nulls (100% complete)**.
  - Closing Odds & Lines (`pinnacle_ah_home_closing`, `pinnacle_ah_away_closing`, `pinnacle_over_closing`, `pinnacle_under_closing`): **0 nulls (100% complete)**.
  - Shot & xG proxies (`home_shots`, `away_shots`, `home_sot`, `away_sot`, `home_xg`, `away_xg`): populated across all 11 seasons.

### 3.2 Holdout 2026/2027 Normalized Dataset (`holdout_2026_2027.parquet`)
- **Row Count:** 500 completed fixtures.
- **Column Count:** 48 fields.
- **Date Range:** 2026-08-15 to 2026-11-08 (MW 1–11/12 of season 2026/2027).
- **Competitions:**
  - `E0`: 110 matches
  - `SP1`: 110 matches
  - `D1`: 80 matches
  - `I1`: 100 matches
  - `F1`: 100 matches
- **Data Integrity:** Fully audited against source football-data.co.uk CSV files in `48673dc`. Zero synthetic rows, zero future data leakage.

### 3.3 Prediction Ledgers (JSONL Files)
The JSONL files exhibit severe heterogeneity:
- **`live_prediction_ledger.jsonl` (30 rows):** Covers only 10 unique matches from October 6, 2026. Only 12 selections were settled; 18 remain `PENDING`.
- **`all_leagues_research_ledger.jsonl` (336 rows):** Covers 168 matches across 15 leagues for October 10–16, 2026. Of the 336 candidate selections, only 12 are settled, while **324 remain PENDING** because upstream data ingestion and settlement routines were halted.
- **`fivedollar_shadow/shadow_prediction_ledger.jsonl` (633 rows):** Contains 594 settled picks and 39 pending picks from shadow trading experiments, capturing both raw odds and de-vigged CLV metrics.
- **`harvest_ledger.sqlite`:** Initialized for EPIC 66 Dribble360 harvesting. The tables `request_ledger` and `daily_usage` contain **0 rows** due to the HTTP 401 API block documented in Stage A.

---

## 4. Coverage & Data Gap Analysis

1. **Temporal Horizon Gaps:**
   - The primary research warehouse (`canonical_research_v1`) spans 2015 to May 2026.
   - The holdout dataset (`holdout_2026_2027`) covers August 2026 to November 8, 2026.
   - **Gap:** There is no centralized, single-table pipeline merging the historical warehouse and the holdout dataset. They exist as distinct, disconnected Parquet files.
2. **Multi-League Representation Gaps:**
   - While `all_leagues_research_ledger.jsonl` demonstrates preliminary expansion into 15 leagues (including Championship, Eredivisie, J-League, Belgian Pro League), **zero historical training data exists for these leagues in `canonical_research_v1`**.
   - Model C and its baseline models were trained strictly on the Big 5 European leagues (`E0`, `SP1`, `D1`, `I1`, `F1`). Applying the model to additional leagues currently lacks historical backtest foundation.
3. **Database Population Gap:**
   - Production readiness requires a working transactional database. At present, `data/schema_canonical.sql` is an unapplied DDL artifact. All evaluation and decisioning have been conducted out-of-core using Python scripts.

---

## 5. Phase 1 Audit Conclusion

| Audit Dimension | Status | Key Forensic Finding |
| :--- | :--- | :--- |
| **Research Dataset Completeness** | **COMPLETE (Big 5)** | 17,352 historical rows + 500 holdout rows fully populated with zero missing odds. |
| **Relational Database Ledger** | **INCOMPLETE (Empty)** | PostgreSQL schema exists on disk but is unapplied; 0 records in SQL database. |
| **Prediction Ledger Completeness** | **INCOMPLETE** | JSONL files are fragmented; 324 of 336 rows in `all_leagues_research_ledger` are pending. |
| **Harvest Ledger** | **EMPTY** | SQLite harvest tables have 0 rows due to upstream API authentication block. |

Phase 1 establishes that **SALMO's research filesystem warehouse is complete for the Big 5 leagues**, but **operational and multi-league ledgers remain fragmented and unpopulated**.

---
*Proceed to Phase 2: `docs/epic69/EPIC69_LEDGER_RECONCILIATION.md` for reconciliation between predictions, candidate selections, and settlements.*
