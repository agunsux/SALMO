# EPIC 67B — DATA AVAILABILITY & HISTORICAL PROVENANCE AUDIT

**Document ID:** `SALMO-AUDIT-EPIC67B-DATA-AVAILABILITY-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67b/market-anchored-model`  
**Status:** **PHASE 0 CERTIFIED**

---

## 1. CANONICAL DATASET INTEGRITY & UNIQUENESS

The primary empirical dataset is [`canonical_research_v1.parquet`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/canonical_research_v1.parquet).

- **Total Fixtures:** 17,352
- **Unique `match_id`:** 17,352 (0 duplicates detected).
- **Leagues:** 5 European Top Flights:
  - English Premier League (`ENG-PL`): 4,180 fixtures (11 seasons: 2015/16–2025/26)
  - Spanish La Liga (`ESP-LALIGA`): 4,180 fixtures (11 seasons: 2015/16–2025/26)
  - Italian Serie A (`ITA-SERIEA`): 4,180 fixtures (11 seasons: 2015/16–2025/26)
  - French Ligue 1 (`FRA-LIGUE1`): 3,758 fixtures (11 seasons, includes COVID-truncated 2019/20)
  - German Bundesliga (`DEU-BUNDESLIGA`): 3,054 fixtures (10 seasons: 2016/17–2025/26)

---

## 2. ODDS SOURCES & PROVENANCE BREAKDOWN

### 2.1 Opening Market Odds (Decision Time)
- **Primary Source:** Football-Data.co.uk historical market archives (`data/external/football-data/`).
- **Opening Odds Coverage:**
  - Asian Handicap (AH) Opening Home/Away: **17,352 / 17,352 (100.00%)**
  - Over/Under (OU) Opening Over/Under: **17,352 / 17,352 (100.00%)**
- **Decision Timestamp Invariant:** All opening odds represent pre-match consensus bookmaker lines collected before match kickoff ($t_{\text{odds}} < t_{\text{kickoff}}$).

### 2.2 Closing Market Odds (Pinnacle Benchmark)
- **Primary Source:** Football-Data.co.uk Pinnacle closing columns (`PSCH`, `PSCA`, `PC>2.5`, `PC<2.5`).
- **Pinnacle Closing Coverage by Season:**
  - **2019/20 through 2025/26 (7 seasons):** 10,641 fixtures with valid Pinnacle AH closing; 10,569 fixtures with valid Pinnacle OU closing.
  - **2015/16 through 2018/19 (4 seasons):** **0 fixtures** have Pinnacle closing odds in historical archives.
- **Coverage Summary:**
  - Total with Pinnacle AH Closing: **10,641 / 17,352 (61.32%)**
  - Total with Pinnacle OU Closing: **10,569 / 17,352 (60.91%)**
  - Post-VAR Pinnacle Coverage: **91.2%** of Post-VAR fixtures have closing Pinnacle lines.

---

## 3. SOFT-BOOK DATA GAP AUDIT (PHASE 5 PREREQUISITE)

Per Directive Section 6.1:
> "For an executable value-scanner test, require: Soft-book odds, exact market and line, timestamp at which those odds were available, Pinnacle reference odds at the same decision timestamp..."

### Audit Findings:
1. **Historical Canonical Dataset:** Contains opening consensus odds and Pinnacle closing odds. It does **NOT** contain time-series tick logs of soft bookmakers (e.g. Bet365, SkyBet, Unibet minute-by-minute lines) prior to kickoff.
2. **Current OddsPapi & API-Football Ingestion:** Live feeds provide snapshot odds, but historical archives covering 2015–2026 do not possess verified pre-match soft-book timestamp logs alongside simultaneous Pinnacle ticks.
3. **Formal Governance Status:**
   - **Phase 5 (Value Scanner Feasibility)** is officially designated: **`DATA_BLOCKED`**.
   - No synthetic or simulated soft-book prices will be manufactured.
   - Empirical evaluation will strictly focus on **Phase 1 through Phase 4: Market Probability Engine & Closing Market Movement**.
