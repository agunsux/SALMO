# SALMO Commercial-Safe League Expansion Blueprint (15–20 Leagues), Live Forward Shadow Architecture & Supabase Storage Audit (Phase 9H)

**Phase:** 9H (Research & Architecture Specification — Zero Live Production Changes)
**Base Commit:** `e33868a041accbc494030ba417c354235dd82f7a` (`origin/main`, Phase 9G)
**Audit Timestamp (UTC):** `2026-12-16T16:40:00Z`
**Structured Companion Artifact:** [`docs/research/artifacts/salmo_expansion_blueprint_15_20.json`](../research/artifacts/salmo_expansion_blueprint_15_20.json)
**Execution Posture:** Read-only DB audit, 0 paid API calls, 0 `football-data.co.uk` downloads, 0 Supabase writes, 0 live scanner/AWS/Cloudflare modifications.

---

## Executive Summary & Post-Phase-8G Mandate

Following the Phase 8G audit, SALMO enforces a permanent commercial-compliance rule:

1. **No New `football-data.co.uk` Ingestion or Closing-Only CLV Backtests:** Free `/new/*.csv` files contain **0% opening odds** (closing odds only), making `M4_TopDown_SharpOpen` Closing Line Value (CLV) invalid; moreover, `football-data.co.uk` terms strictly prohibit commercial redistribution, automated scraping bots, and AI/commercial dataset compilation without written license.
2. **Commercial-Legal Validation via *Live Forward Shadow*:** Every new expansion league beyond the active 10 (`I1, T1, E1, I2, E0, D1, E2, E3, SC0, G1`) MUST be validated exclusively on licensed prematch sharp opening odds and true pre-kickoff Pinnacle closing odds via OddsPapi (`GET /v4/odds-by-tournaments` + unmetered `GET /v4/historical-odds`) and The Odds API (`GET /v4/sports/{sport_key}/scores`), sealed into `public.salmo_picks_ledger` as private `SHADOW` rows (`is_published = false`) behind `EXPANSION_SHADOW_ENABLED=true`.
3. **Capital-Efficient Scaling Path:**
   - **Today ($0/mo Free Tier):** Stay strictly at **10 leagues** (2 OddsPapi batches). Expanding to 15–20 leagues breaks Free Tier caps even at 2x/week once daily settlement and SALMO Tennis Beta are included.
   - **Paid Stage #1 ($19/mo — OddsPapi Pro 10,000 req + TOA Free 500 cr):** Unlocks **both 15-league (Wave 1) and 20-league (Wave 1+2) expansion at 6x/week full multi-market scanning + Forward Shadow + Tennis Beta** using only **7.1%–9.7%** of OddsPapi Pro quota (break-even: **2 retail subscribers at $15 blended** or **1 Tier-1 retail subscriber at $24.99**).
   - **Paid Stage #2 ($68–$94/mo — OddsPapi Pro $19–$45 + TOA 20K $30 + API-Football Pro $19):** Achieves **100% commercial B2B severance from `football-data.co.uk`** with unconstrained Tennis Beta and licensed fixtures/scores/standings (break-even: **5–7 retail subscribers at $15** or **1 B2B Entry Feed client at $150/mo**, which covers **1.6x–2.2x** the full commercial API stack).
4. **Supabase Free-Tier Headroom:** Current DB size is **233.41 MiB (244.75 MB decimal) / 500 MB (46.68% binary / 48.95% decimal)**. Over **123.34 MiB** is tied up in just two non-live tables (`public.historical_odds` = 95.80 MiB orphaned with 0 codebase callers; `archive.raw_football_data` = 27.54 MiB raw CSV staging). A safe offline-backed diet reduces Supabase to **~110 MiB (Tier 1)** or **~82 MiB (Tier 1 + Tier 2)**, whereas 20-league Forward Shadow adds only **~6–12 MiB/year**.

---

## 1. Read-Only Supabase Storage Audit & Diet Recommendations

*Executed strictly inside `SET TRANSACTION READ ONLY` (`conn.read_only = True`). Zero writes, zero DDL, zero `VACUUM`/`TRUNCATE`/`DELETE` executed.*

### 1.1 Database Size & Schema Breakdown

| Metric | Value | Notes |
| :--- | ---: | :--- |
| **`pg_database_size` (Bytes)** | `244,747,411` B | Exact live snapshot (`2026-12-16`) |
| **Binary Size (MiB / 500 MiB)** | **233.41 MiB** (46.68%) | PostgreSQL `1024^2` units |
| **Decimal Size (MB / 500 MB)** | **244.75 MB** (48.95%) | Matches Phase 8G ~244 MB reading |
| **`public` Schema (220 tables)** | 137.68 MiB (144.37 MB) | Dominated by legacy pre-Phase-7 tables |
| **`archive` Schema (9 tables)** | 78.03 MiB (81.82 MB) | `matches_canonical` + `raw_football_data` |
| **System Schemas (`pg_catalog`, `auth`, `storage`, etc.)** | 17.99 MiB | Standard Supabase overhead |
| **Active Phase 7–9G Production Ledger (all `salmo_*` + `pick_bookmaker_offers` + `api_quota_ledger`)** | **1.38 MiB** | **< 0.3%** of 500 MB limit |

### 1.2 Top 10 Largest Tables (`archive` + `public`)

The top 10 tables account for **200.44 MiB (92.9%)** of all `archive` + `public` table footprint:

| Rank | Schema.Table | Exact Rows | Dead Tuples | Total (MiB) | Heap (MiB) | Index (MiB) | Last Autovacuum | Live Prod Callers | Recommended Action (Future) |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | :--- | :---: | :--- |
| 1 | `public.historical_odds` | 110,394 | 0 | **95.80** | 55.06 | 40.70 | `2026-09-04` | **0** | Export local backup, then `DROP TABLE` (**-95.80 MiB**) |
| 2 | `archive.matches_canonical` | 37,363 | 2,960 | **49.78** | 37.82 | 11.91 | `2026-12-05` | 2 (soft) | Retain until commercial results store replaces archive |
| 3 | `archive.raw_football_data` | 37,364 | 1,651 | **27.54** | 21.42 | 6.08 | `2026-12-05` | **0** | Pause sync cron, export Parquet, then `TRUNCATE` (**-27.54 MiB**) |
| 4 | `public.historical_matches` | 11,642 | 0 | **9.62** | 6.15 | 3.43 | `2026-09-04` | 1 (legacy) | Audit/migrate `gold_historical_matches` callers before drop |
| 5 | `public.quota_reservations` | 19,945 | 1,535 | **6.81** | 2.95 | 3.81 | `2026-10-12` | 1 (TS guard) | Prune rows > 30 days + vacuum; **keep schema** (**~-6.47 MiB**) |
| 6 | `public.predictions` | 510 | 86 | **3.48** | 1.83 | 1.62 | `2026-08-12` | **0** | Archive & prune; includes unused 0.96 MiB GIN index (`idx_scan=0`) |
| 7 | `public.odds_snapshots` | 1,041 | 0 | **2.12** | 0.27 | 1.81 | `2026-08-04` | **0** | Archive & prune (superseded by `pick_bookmaker_offers`) |
| 8 | `public.prediction_snapshot_features` | 7,296 | 0 | **2.02** | 1.38 | 0.60 | `2026-08-13` | **0** | Archive & prune (legacy pre-Phase-7 feature store) |
| 9 | `public.team_form_features` | 4,564 | 0 | **2.02** | 1.36 | 0.62 | `2026-07-05` | **0** | Archive & prune (legacy pre-Phase-7 feature store) |
| 10 | `public.match_edge_features` | 2,280 | 0 | **1.27** | 1.02 | 0.20 | `2026-07-05` | **0** | Archive & prune (legacy pre-Phase-7 feature store) |

### 1.3 Safe Storage Diet Roadmap (Recommended Only — Do Not Run in 9H)

- **Tier 1 Immediate Safe Reclaim (`-123.34 MiB` / `-129.33 MB` decimal):**
  1. Dump & drop orphaned `public.historical_odds` (`-95.80 MiB`, 0 references anywhere in `src/`, `pipelines/`, `db/`, `scripts/`).
  2. Disable `.github/workflows/sync-historical-archive.yml` cron, archive `archive.raw_football_data` to local Parquet, then `TRUNCATE archive.raw_football_data` (`-27.54 MiB`, 0 live production callers).
  - **Projected DB after Tier 1:** **~110.07 MiB (22.0% of 500 MiB)**.
- **Tier 2 Secondary Cleanup (`-28.22 MiB` additional):**
  3. Prune `public.quota_reservations` rows older than 30 days (keep table/schema for `src/lib/quota/oddsPapiQuotaGuard.ts`, `-6.47 MiB`).
  4. Archive & clean legacy pre-Phase-7 tables (`predictions`, `odds_snapshots`, `prediction_snapshot_features`, `team_form_features`, `match_edge_features`, `match_features`, `raw_matches`, `-12.14 MiB`).
  5. Migrate `src/engine/archive/canonicalMatchArchiveService.ts` away from `gold_historical_matches` before retiring `public.historical_matches` (`-9.62 MiB`).
  - **Projected DB after Tier 1 + Tier 2:** **~81.85 MiB (16.4% of 500 MiB)** — > 415 MiB headroom on Free Tier, postponing Supabase Pro ($25/mo) by 2+ years.
- **Projected Forward Shadow Growth (20 Leagues):** At current `public.salmo_picks_ledger` density (~3.2 KiB/row incl. indexes) + `public.pick_bookmaker_offers` (~2.8 KiB/pick across 6 books), recording **1,000–2,000 shadow picks/year** consumes only **~6–12 MiB/year**.

---

## 2. Codebase Audit: `football-data.co.uk` Dependencies & Commercial Severance

### 2.1 Inventory of Files & Workflows Referencing `football-data.co.uk`

| Layer | File / Workflow | Role | Action Before Commercial B2B |
| :--- | :--- | :--- | :--- |
| **Scheduled CI** | `.github/workflows/sync-historical-archive.yml` | Runs `cron: '0 3 * * 1,4'` (Mon/Thu 03:00 UTC) downloading `mmz4281/2627/{league}.csv` into `archive.raw_football_data` & `archive.matches_canonical` | **MUST DISABLE SCHEDULED CRON** before B2B launch |
| **Archive ETL** | `pipelines/archive/config.py`, `sources/football_data.py`, `cli.py`, `db.py`, `transform/canonicalize.py`, `transform/team_matcher.py` | CSV downloader, parser, canonicalizer, team alias seeder | Freeze as offline research-only tools; never invoke in production |
| **Offline Quant Research** | `pipelines/quant/data_loader.py`, `scripts/research/run_summer_and_e3_expansion_backtest.py`, `run_tier2_expansion_backtest.py`, `ingest_holdout_2026_2027.py`, `build_holdout_2026_2027_dataset.py`, `scripts/probe_football_data_coverage.js`, `run_paired_pinnacle_benchmark_readonly.js` | Historical walk-forward backtest & offline analysis | Keep strictly offline/non-commercial |
| **Web Legacy Routes** | `src/engine/archive/canonicalMatchArchiveService.ts`, `src/lib/archive/supabaseArchiveClient.ts`, `src/services/shadow/historicalBackfillService.ts` | Legacy `/api/matches`, `/api/v1/matches`, `/api/v1/research` archive lookups | Deprecate/disconnect `football-data.co.uk` provenance label; note core `/ledger`, `/picks`, `/api/v1/signals` read strictly from `public.salmo_picks_ledger` (100% live licensed quotes) |

### 2.2 Live Production Coupling Assessment (`run_7day_scan.py` & `settle_picks.py`)

1. **`pipelines/scanner/run_7day_scan.py` — Soft Dependency Only (Architecturally ~95% Decoupled Already):**
   - Currently reads `archive.matches_canonical` (lines 584–595) and `archive.team_aliases` (lines 597–601) to compute `fit_live_league_params()` `(rho, lam_3)`, `archive_anchor()` (Elo + Dixon-Coles matrix + matchday regime), and cross-provider team-name deduplication.
   - **Crucial Fact:** For **100% of published `ACTIVE` and `PILOT` picks**, `prices_for_fixture()` requires a live licensed sharp book (`pinnacle`, `pinnacle+30`, `singbet`, or `sbobet`) and computes `fair_prob` strictly via **`devig_market(market, books[sharp])` (`M4_TOPDOWN_SHARP`)** — archive Elo is **never** blended into published fair probabilities.
   - **Built-In Zero-Archive Fallback Already Exists:** When a league has `< 60` rows in `archive.matches_canonical` (true for all 12 new expansion candidates), `fit_live_league_params()` returns prior `(-0.05, 0.0)`, `archive_anchor()` returns `(None, _calendar_regime_fallback(kickoff))`, and `prices_for_fixture()` automatically calls `_sharp_grid_fallback()` → `score_matrix_from_sharp_odds()` (`pipelines/scanner/pricing.py:200-236`), analytically inverting an 11x11 Dixon-Coles score matrix directly from live licensed prematch sharp ML + OU 2.5 odds.
   - **Two Items Required for Full Commercial Severance:**
     1. Replace `archive.matches_canonical` matchday counting & `archive.team_aliases` with a licensed results/fixtures store (`API-Football Pro` in Paid Stage #2 or self-accumulated licensed scores from TOA/OddsPapi `/scores`).
     2. Upgrade `_calendar_regime_fallback()` (currently hard-coded for European winter months: Jul–Sep = `EARLY_SEASON`, Apr–Jun = `LATE_SEASON`) to use each league's `active_months` so Summer leagues (`Mar–Nov`) do not misclassify April–June as `LATE_SEASON` (which forces picks to `SHADOW`).
2. **`pipelines/scanner/settle_picks.py` — Tier-2 Fallback & TOA ML Closing CLV Dependency:**
   - **Tier 1 (Primary):** Licensed The Odds API `GET /v4/sports/{sport_key}/scores/?daysFrom=3` (0 `football-data.co.uk` usage).
   - **Tier 2 (Fallback):** `archive_result()` queries `archive.matches_canonical` for matches > 3 days old (0 API cost, currently sourced from `football-data.co.uk`).
   - **Tier 3 (Final Fallback):** Licensed OddsPapi `GET /v4/scores?fixtureId=...`.
   - **Closing CLV Split:** OddsPapi picks fetch closing Pinnacle odds via **licensed unmetered OddsPapi `GET /v4/historical-odds` (0 quota)**; however, The Odds API `ml-booster` picks currently call `archive_closing_ml_prob()` (`settle_picks.py:270-285`) reading `pin_close_h/d/a` from `archive.matches_canonical` (`football-data.co.uk`).
   - **Commercial B2B Fix:** In Paid Stage #1/#2, run primary scanning on OddsPapi Pro (so 100% of picks resolve CLV via licensed OddsPapi `/v4/historical-odds`), and replace Tier-2 score fallback with API-Football Pro (or daily persisted licensed `/scores`). Once done, `football-data.co.uk` can be severed **100%** with zero impact on live signals, settlement, or CLV.

---

## 3. Zero-Credit Provider Mapping for 12 Expansion Candidates (+ `MEX`)

### 3.1 Verification Methodology & Provenance Honesty

- **OddsPapi `tournament_id`:** Verified directly against local repo cache `data/external/oddspapi_tournaments_cache.json` (`2,020` cached soccer tournaments, snapshot `2026-11-29T12:09:20Z`). **0 API calls.**
- **The Odds API `sport_key`:** `THE_ODDS_API_KEY` is **not** set in local environment or `.env*` files. Per Hard Rule 1 & Blok 2 honesty rules, **no IDs were guessed**:
  - Keys explicitly present in `src/services/providers/theOddsApiProvider.ts` (`BRA`, `USA`, `JPN`, `MEX`) are listed with status `UNVERIFIED_LOCAL`.
  - All other candidates absent from local repo registries are marked `UNKNOWN` (`UNVERIFIED_LOCAL`) and must be verified via a single 0-credit `GET /v4/sports?all=true` call in CI/production before Phase 10 activation.
- **`archive.matches_canonical` Status:** Verified read-only against live Supabase (`37,363` rows across 18 European leagues: 10 active + 4 retired `SP1, F1, B1, P1` + 4 evaluated `SP2, F2, N1, D2`). **All 12 expansion candidates + `MEX` have `0` rows in `archive.matches_canonical`.**

### 3.2 Complete Candidate Matrix

| Code | League | Group / Calendar | Active Months (~Laga/Wk) | OddsPapi ID (Cache Verified) | TOA `sport_key` (Status) | `archive.matches_canonical` & Prior Test | Commercial Liquidity & Risk Note | Recommended Wave |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| **BRA** | Brazil Serie A | B / Summer | Apr–Dec (~10/wk, 380/yr) | **`325`** (`brasileiro-serie-a`) | `soccer_brazil_campeonato` (`UNVERIFIED_LOCAL`) | `0` rows (closing-only `/new/BRA.csv` invalid for CLV) | **HIGH:** Deep Pinnacle limits, midweek volume, native `pt-br` + Pix fit | **Wave 1 (10→15)** |
| **USA** | USA MLS | B / Summer | Feb–Nov (~15/wk, 510/yr) | **`242`** (`mls`) | `soccer_usa_mls` (`UNVERIFIED_LOCAL`) | `0` rows (closing-only `/new/USA.csv` invalid for CLV) | **HIGH:** Highest summer fixture volume (30 teams), strong US Tier-1 PPP | **Wave 1 (10→15)** |
| **SWE** | Sweden Allsvenskan | B / Summer | Apr–Nov (~8/wk, 240/yr) | **`40`** (`allsvenskan`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (closing-only `/new/SWE.csv` invalid for CLV) | **MED-HIGH:** Core Nordic summer league; strong soft-vs-Pinnacle lag | **Wave 1 (10→15)** |
| **POL** | Poland Ekstraklasa | A / Winter (Jul start) | Jul–May w/ Dec–Jan break (~9/wk, 306/yr) | **`202`** (`ekstraklasa`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **MED-HIGH:** High EU mid-tier volume (18 teams), rich soft-book dispersion, Tier-2 PPP | **Wave 1 (10→15)** |
| **DNK** | Denmark Superliga | A / Winter (Jul start) | Jul–May w/ Dec–Feb break (~6/wk, 192/yr) | **`39`** (`superliga`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (closing-only `/new/DNK.csv` invalid for CLV) | **MED-HIGH:** Reliable Nordic Pinnacle limits, early mid-July kickoff | **Wave 1 (10→15)** |
| **AUT** | Austria Bundesliga | A / Winter (Jul start) | Jul–May w/ Dec–Feb break (~6/wk, 192/yr) | **`45`** (`bundesliga`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **MED-HIGH:** Solid Pinnacle limits + Tier-1 DACH commercial synergy | **Wave 2 (15→20)** |
| **SWZ** | Switzerland Super League | A / Winter (Jul start) | Jul–May w/ Dec–Jan break (~6/wk, 228/yr) | **`215`** (`super-league`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **MED-HIGH:** Clean EU top-flight Pinnacle liquidity + Tier-1 CH synergy | **Wave 2 (15→20)** |
| **JPN** | Japan J1 League | B / **Autumn–Spring (2026–27 shift)** | **Aug–Jun** w/ Dec–Feb break (~10/wk, 380/yr) | **`196`** (`jleague`, `futureFixtures=230` in Nov 2026) | `soccer_japan_j_league` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **HIGH:** Deep Asian sharp liquidity (Pinnacle/Singbet/SBOBET); **no longer fills Jun–Jul gap** after 2026–27 calendar transition | **Wave 2 (15→20)** |
| **NOR** | Norway Eliteserien | B / Summer | Mar–Nov (~8/wk, 240/yr) | **`20`** (`eliteserien`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (closing-only `/new/NOR.csv` noisy `-17.4%` yield; 0% open) | **MED-HIGH:** Valuable Mar–Nov summer slate; enforce strict `n>=40` auto-prune guard | **Wave 2 (15→20)** |
| **SC1** | Scotland Championship | A / Winter | Aug–May (~5/wk, 180/yr) | **`206`** (`championship`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **MED-LOW:** UK lower-tier soft-book disparity (like E2/E3), smaller 10-team volume & limits | **Wave 2 (15→20)** |
| **EC** | England National League | A / Winter | Aug–Apr (~12/wk, 552/yr) | **`173`** (`national-league`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **LOW-MED:** Huge volume & UK soft lag, but Tier-5 limits are thin for B2B syndicates | **Defer / Reserve** |
| **FIN** | Finland Veikkausliiga | B / Summer | Apr–Oct (~6/wk, 168/yr) | **`41`** (`veikkausliiga`) | `UNKNOWN` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **LOW:** Thinnest Pinnacle limits and lowest B2B liquidity of all 12 candidates | **Defer / Reserve** |
| **MEX** *(Bonus)* | Mexico Liga MX | Bonus / Split | Jul–May: Apertura + Clausura (~9/wk, 306/yr) | **`27464`** (Apertura) / **`27466`** (Clausura) *(legacy `352`)* | `soccer_mexico_ligamx` (`UNVERIFIED_LOCAL`) | `0` rows (never tested) | **HIGH (Blocked by Split ID):** Strong Pinnacle liquidity & MX PPP, but requires Apertura/Clausura dual-ID router | **Wave 3 Backlog** |

### 3.3 Key Calendar Discovery: J1 League (`JPN`) 2026–27 Shift

Local cache evidence (`oddspapi_tournaments_cache.json`, captured `2026-11-29`) shows `JPN` (`tournamentId=196`) holding **`futureFixtures: 230`**, contrasting sharply with true spring–autumn summer leagues winding down in late November (`SWE=11`, `NOR=25`, `FIN=0`, `BRA=21`, `USA=16`). Starting in the **2026–27 season**, J1 League officially moved to a European-aligned **August–early June** calendar (with a mid-December to mid-February winter break). Consequently, **`BRA`, `USA`, and `SWE`** (not `JPN`) are assigned to **Wave 1** to eliminate SALMO's June–July European football drought immediately.

---

## 4. Quota Simulation, API Cost Model & Break-Even Economics

### 4.1 Metering Mechanics (Verified Against Production Code)

- **OddsPapi (`pipelines/scanner/run_7day_scan.py`, `probe_oddspapi.py`):**
  - Batch packing: `ceil(N / 5)` batches → **10 leagues = 2 batches**, **15 leagues = 3 batches**, **20 leagues = 4 batches**.
  - Bookmaker roster: **6 bookmakers/batch** (`pinnacle` + `22bet`, `unibet`, `bet365`, `betano`, `betway`) → **12 req/scan (10L)**, **18 req/scan (15L)**, **24 req/scan (20L)**.
  - Unmetered (0-quota): `/v4/account` and `/v4/historical-odds` (Pinnacle closing CLV).
  - Billable fallback: `/v4/scores?fixtureId=...` = `1 req/fixture`.
- **The Odds API (`pipelines/scanner/providers.py`, `settle_picks.py`, `pipelines/tennis/run_daily_tennis.py`):**
  - Unmetered (0-credit): `/v4/sports` and `/v4/sports/{sport_key}/events` (Pre-Flight Fixture Radar).
  - ML Booster `/odds` (`regions=eu`, `markets=h2h`): **1 credit / active league / scan**.
  - Daily Settlement `/scores/?daysFrom=3`: **2 credits / league-day** with overdue `PENDING` picks (~6 calls = 12 cr/league/mo on Core-10; ~7 calls = 14 cr/league/mo with Forward Shadow across 15–20L; drops to **0 cr** when API-Football Pro settles in Stage #2).
  - **SALMO Tennis Beta (Jan–Nov):** **0 OddsPapi requests**; capped at **85 TOA credits/mo** on Free Tier (residual after 125-credit football reserve) and estimated **150–180 TOA credits/mo** unconstrained on Paid Tier.
- **Monthly Multipliers:** Average month = `4.33 weeks`; Peak 31-day month = **9 scans (2x/wk)**, **14 scans (3x/wk)**, **27 scans (6x/wk)**.

### 4.2 Quota Simulation Matrix (10 vs 15 vs 20 Leagues + Daily Settle + Tennis Beta)

| Scenario | Leagues (Batches) | Scan Schedule | OddsPapi Req/Mo (Avg / 31d Peak) | TOA Credits/Mo (Avg / 31d Peak) | Fits Free Tier? (OP ≤212 / TOA ≤425) | Minimum API Tier Required |
| :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| **10L Current Live Baseline** | 10 (2) | 3x OP + 3x TOA + Settle + Tennis (85) | 135 / **178** *(80% radar)* | 309 / **345** *(80% radar)* | **YES / YES** | Free Tier ($0/mo) |
| **10L Conservative 2x/wk** | 10 (2) | 2x OP + 2x TOA + Settle + Tennis (85) | 114 / **118** | 292 / **295** | **YES / YES** | Free Tier ($0/mo) |
| **10L 6x/wk Full OP** | 10 (2) | 6x OP (0 TOA scan) + Settle + Tennis (85) | 322 / **334** | 205 / **205** | NO / YES | Paid Stage #1 ($19/mo) |
| **15L Stress Test (2x/wk)** | 15 (3) | 2x OP + 2x TOA + Settle (210) + Tennis (85) | 171 / **177** | 425 / **430** | YES / **NO** | **Paid Stage #1 ($19/mo)** |
| **15L Wave 1 Optimal (6x/wk)** | 15 (3) | 6x OP (486) + OP Settle (220) + TOA Core/Tennis | 688 / **706** *(7.1% of 10k)* | 205 / **205** *(41% of 500)* | Paid OP / Free TOA | **Paid Stage #1 ($19/mo)** |
| **15L Full Commercial B2B** | 15 (3) | 6x OP + 6x TOA + API-Football Settle + Tennis (160) | 518 / **536** *(5.4% of 10k)* | 550 / **565** *(2.8% of 20k)* | Paid Stack | **Paid Stage #2A ($68/mo)** |
| **20L Stress Test (2x/wk)** | 20 (4) | 2x OP + 2x TOA + Settle (280) + Tennis (85) | 228 / **236** | 538 / **545** | **NO / NO** | **Paid Stage #1 ($19/mo)** |
| **20L Wave 1+2 Optimal (6x/wk)** | 20 (4) | 6x OP (648) + OP Settle (320) + TOA Core/Tennis | 944 / **968** *(9.7% of 10k)* | 205 / **205** *(41% of 500)* | Paid OP / Free TOA | **Paid Stage #1 ($19/mo)** |
| **20L Full Commercial B2B** | 20 (4) | 6x OP + 6x TOA + API-Football Settle + Tennis (180) | 674 / **698** *(7.0% of 10k)* | 700 / **720** *(3.6% of 20k)* | Paid Stack | **Paid Stage #2A/B ($68–$94/mo)** |

> **Key Engineering Insight (Paid Stage #1 = $19/mo Unlocks Up to 20 Leagues):** Moving prematch scanning and Shadow settlement onto **OddsPapi Pro ($19/mo · 10,000 req)** consumes under **10%** of quota even at 20 leagues x 6x/week, while freeing **The Odds API Free (500 cr)** to focus cleanly on 0-credit `/sports` & `/events` radar, SALMO Tennis Beta (85 cr/mo), and Core-10 backup scores (~205/500 cr total). Seasonal non-overlap (Winter vs Summer leagues) reduces actual annual average consumption by an additional ~20%–25% via the 0-credit Pre-Flight Fixture Radar.

### 4.3 Cost Stages & Break-Even Subscriber Table

Anchored to SALMO's production pricing (`src/lib/pricing/pppEngine.ts` and `src/app/[locale]/b2b/page.tsx`): Retail blended target **$15/mo** (Tier-1 US/EU `$24.99`, Tier-3 ID/BR/TR `$10.99`), B2B Entry **$150/mo**, B2B Pro **$225–$250/mo**, B2B Syndicate **$300/mo**.

| Stage | Monthly API Cost (USD / ~IDR) | Stack Composition | Leagues Supported | Break-Even Retail ($15 Blended) | Break-Even Retail (Tier-1 $24.99) | Break-Even B2B Entry ($150/mo) | B2B Entry Coverage Ratio |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **Stage 0 (Current Free)** | **$0** / Rp0 | OddsPapi Free (250) + TOA Free (500) | 10 | 0 subs | 0 subs | 0 clients | N/A |
| **Paid Stage #1 (Expansion Unlock)** | **$19** / ~Rp300.200 | OddsPapi Pro ($19 · 10k) + TOA Free ($0 · 500) | **15–20 + Tennis** | **2 subs** | **1 sub** | **1 client** | **7.89x** (87.3% GM) |
| **Paid Stage #2A (Full B2B Std)** | **$68** / ~Rp1.074.400 | OddsPapi Pro ($19) + TOA 20K ($30) + API-Football ($19) | **20 + Full Tennis + 0% FD.uk** | **5 subs** | **3 subs** | **1 client** | **2.21x** (54.7% GM) |
| **Paid Stage #2B (Full B2B High OP)** | **$94** / ~Rp1.485.200 | OddsPapi Pro High ($45) + TOA 20K ($30) + API-Football ($19) | **20 + Full Tennis + 0% FD.uk** | **7 subs** | **4 subs** | **1 client** | **1.60x** (37.3% GM) |

---

## 5. Live Forward Shadow Recorder — Technical Architecture

### 5.1 End-to-End Commercial-Legal Pipeline

Instead of running invalid closing-only backtests on non-commercial `football-data.co.uk` CSVs, new expansion candidates undergo **live, real-time, timestamped forward validation**:

```text
[EXPANSION_SHADOW_ENABLED=true & ODDSPAPI_MONTHLY_BUDGET >= 1000]
        │
        ▼
1. Pre-Flight Radar (0 credits: is_league_in_season + TOA /v4/sports & /events)
        │  packs active candidate leagues into 5-league OddsPapi batches
        ▼
2. Prematch Odds Fetch (OddsPapi Pro /v4/odds-by-tournaments · 6 books: pinnacle + 5 soft)
        │  Pricing: M4_TOPDOWN_SHARP (Shin 3-way ML / Power 2-way AH,OU)
        │  Score Matrix: _sharp_grid_fallback() (0 archive / 0 football-data.co.uk)
        ▼
3. Cryptographic Seal -> public.salmo_picks_ledger (ZERO SQL MIGRATION)
        │  status='SHADOW', confidence_tier='SHADOW', is_published=false
        │  model_metadata += {"expansion_cohort":"FORWARD_SHADOW_9H","policy_tier":"FORWARD_SHADOW"}
        │  RLS salmo_public_picks USING (is_published) -> 100% invisible to public/B2B/Telegram
        ▼
4. Daily H+1 Settlement (settle_picks.py)
        │  FT Score: Tier-1 TOA /scores -> Tier-3 OddsPapi /scores (or API-Football Pro Stage #2)
        │  Closing Sharp Anchor: OddsPapi GET /v4/historical-odds (0 quota, last active Pinnacle tick < kickoff_utc)
        │  Realized CLV: clv_pct = (closing_sharp_prob * best_odds - 1.0) * 100.0
        ▼
5. Weekly Automated Gate Audit -> Graduation / Hold / Auto-Prune Decision
```

### 5.2 Zero-Migration Storage & Public Isolation Contract

Inspection of `db/migrations/ledger/20261129000010_create_public_ledger_and_quota.sql` and `20261130000012_versioned_seals_and_ops.sql` confirms that `public.salmo_picks_ledger`:
- Imposes **no** hard-coded `league_code` allowlist for `confidence_tier = 'SHADOW'` rows.
- Automatically enforces the cryptographic SHA-256 pre-kickoff seal (`salmo_guard_sealed_pick`), single-write settlement immutability, and strict `>= 15 min` pre-kickoff lead time.
- Enforces `is_published = false` isolation via RLS (`salmo_public_picks`), keeping `v_salmo_ledger_kpis`, `v_salmo_equity_curve`, `/ledger`, `/picks`, Telegram public alerts, and `/api/v1/signals` **100% uncontaminated**.

### 5.3 Strict Numeric Graduation & Auto-Prune Gates

Every candidate `(league_code, market)` pocket is evaluated independently on settled non-VOID forward shadow picks (using 1,000x weekly block-bootstrap confidence intervals matching SALMO's quant governance):

| Lifecycle Transition | Sample & Horizon Requirement | CLV Gate (True Open → Pinnacle Close) | Profitability & Calibration Gate | Operational Hygiene | Governance Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`FORWARD_SHADOW` → `PILOT_WATCHLIST`** | `n >= 60` settled picks (target `80`) across `>= 8` distinct matchweeks; CLV resolved on `>= 85%` of picks | **Mean CLV `> +1.50%`**, 95% CI lower bound `> 0.0%`, one-sided `p < 0.05` | **Flat 1U ROI `> 0.0%`**, `ECE <= 0.05`, sealed probability Brier better than uncalibrated baseline and competitive vs closing market (BSS `>= 0` if blended) | Pinnacle coverage `>= 80%` of fixtures; 48h settlement rate `>= 98%`; outlier rate `< 5%` | Manual PR promotion to `PILOT_WATCHLIST` (public with Pilot badge) |
| **`PILOT_WATCHLIST` → `CORE_GO`** | `n >= 150` cumulative settled picks across `>= 16` matchweeks | **Mean CLV `>= +2.00%`**, 95% CI lower bound `>= +0.50%`, `p < 0.01` | **Flat 1U ROI `> +2.0%`**, Flat 1U MaxDD `<= 20.0u`, `ECE <= 0.04` | Stable liquidity & zero settlement anomalies | Manual PR promotion to `GO` in `edgePolicyConfig.ts` & `league_registry.py` |
| **Auto-Prune (Early Kill Switch)** | `n >= 40` settled picks | **Mean CLV `< -0.50%`** OR 95% CI upper bound `< 0.0%` | Any ROI | N/A | Flag `AUTO_PRUNE_RECOMMENDED`; pause candidate scan to save quota |
| **Auto-Prune (Full Window)** | `n >= 80` settled picks | **Mean CLV `< +0.50%`** OR (`Mean CLV < +1.00%` AND `Flat ROI < -5.0%`) | Underperforms minimum edge floor | N/A | Demote to `DISABLED`; rotate batch slot to Reserve (`EC`, `FIN`, or `MEX`) |
| **Auto-Prune (Liquidity / Feed)** | 4 consecutive active matchweeks | N/A | N/A | Pinnacle coverage `< 50%` OR unresolved settlement rate `> 10%` | Immediate `LIQUIDITY_PRUNED` auto-pause |

### 5.4 Feature Flag Safety Interlock & Phase 10 Code Prerequisites (Not Modified in 9H)

To guarantee **zero impact on Free Tier** until Paid Stage #1 is active:
- **Feature Flags:** `EXPANSION_SHADOW_ENABLED=false` (default) and `EXPANSION_SHADOW_WAVE=none` (`wave1` | `wave2`).
- **Hard Paid-Plan Interlock:** Even if `EXPANSION_SHADOW_ENABLED=true` is misconfigured on Free Tier, the scanner MUST refuse to activate expansion batches unless `ODDSPAPI_MONTHLY_BUDGET >= 1000` **and** the live `/v4/account` probe confirms `request_limit >= 1000`.
- **Exact Code Changes Deferred to Phase 10 (Zero Edits in 9H):**
  1. `pipelines/scanner/providers.py:493`: Replace hard-coded `min(cap, 12)` per-run OddsPapi cap with dynamic `batches * len(scan_books)` when paid tier is verified (supporting 18 calls/run for 15L and 24 calls/run for 20L).
  2. `pipelines/scanner/run_7day_scan.py:1217`: Expand `--max-calls` upper bound from `15` to `30`+ and make `_calendar_regime_fallback(kickoff, active_months)` league-calendar-aware for Summer leagues (`Feb–Nov` / `Apr–Dec`).
  3. `pipelines/scanner/league_registry.py`: Add `SHADOW_EXPANSION_LEAGUES` registry isolated from `LEAGUES`, activated solely under the feature flag + paid-budget interlock.
  4. `pipelines/scanner/settle_picks.py`: Include `SHADOW_EXPANSION_LEAGUES` in `SETTLEMENT_LEAGUES` so shadow picks settle automatically.
  5. **One-Time 0-Credit Pre-Phase-10 Step (in CI/Prod):** Execute a single 0-credit `GET /v4/sports?all=true` using production `THE_ODDS_API_KEY` to resolve the 9 `UNKNOWN` TOA `sport_key` entries and confirm live active status for `BRA`, `USA`, `JPN`, and `MEX`.

---

## 6. Guardrails Compliance Verification (Phase 9H)

- **0 Paid API Calls:** Zero calls to `/odds` or `/scores` on OddsPapi or The Odds API; OddsPapi IDs read strictly from local cache `data/external/oddspapi_tournaments_cache.json`.
- **0 MB Added to Supabase & 0 `football-data.co.uk` Scraping:** Strictly `SET TRANSACTION READ ONLY` audit queries; zero CSV downloads or DB mutations.
- **Zero Production / AWS / Cloudflare Changes:** No edits to `league_registry.py`, `edgePolicyConfig.ts`, `.github/workflows/`, `infra/cron-dispatcher/`, `src/`, AWS Sydney, or Biznet.
- **Zero Secret Exposure:** No API keys, tokens, or `SUPABASE_DB_URL` strings logged or persisted.
- **Stop Rule:** Only these two documentation/research artifacts exist in the clean LF worktree `.worktrees/phase9h`, uncommitted and unpushed awaiting Checkpoint 9H review.
