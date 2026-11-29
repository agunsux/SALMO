# SALMO / HandicapLab — EPIC 81: Lean Pre-Match Paper-Trading Pipeline Architecture & Rehearsal Report
**Document ID:** `reports/EPIC_81_PAPER_PIPELINE_ARCHITECTURE.md`  
**Target Repository:** `agunsux/SALMO` (Public Brand: **HandicapLab**)  
**Branch:** `feat/epic81-unified-dc-paper-pipeline`  
**Date:** 2026-11-21  
**Classification:** System Architecture, Code-Enforced Quota Safety & Rehearsal Verification  

---

## 1. Executive Summary & Pipeline Verdict

This report documents the architectural design, code-enforced quota governance, immutable ledger implementation, and local/staging rehearsal of the **Pre-Match Paper-Trading Pipeline** for EPIC 81. 

Connecting Part A's verified **Unified 4-Market Dixon-Coles Inference Kernel** (`scripts/research/epic81/unified_pricing_kernel.py`) directly to this idempotent daily pre-match orchestrator guarantees **zero train/serve skew**: the exact mathematical routines used during offline backtesting are used to evaluate pre-match live quotes.

```
========================================================================================
             EPIC 81 PART B: PRE-MATCH PAPER-TRADING PIPELINE VERDICT
                 ARCHITECTURE & CODE GOVERNANCE: VERIFIED
                LOCAL / STAGING REHEARSAL: GO (REHEARSAL PASSED)
                  OVERALL PRODUCTION ACTIVATION: NO-GO (LOCK ENFORCED)
========================================================================================
```

### Core Architecture Highlights:
1. **Zero Continuous Live Polling:** Live scraping and continuous polling are eliminated. The pipeline enforces a bounded **2-touch per fixture** pattern: exactly one T-60 minute pre-kickoff snapshot and exactly one post-match closing settlement capture.
2. **Lean Provider Matrix ($0 to ~$50/mo Ceiling):** Operates deterministically within a monthly limit of 250 requests and daily limit of 50 requests, preventing unexpected API billing.
3. **Dual Circuit Breakers:** A persistent file-backed `QuotaCircuitBreaker` trips at 90% quota consumption (logging `PROVIDER_QUOTA_EXHAUSTED` and halting requests), and a `FeedOutlierSanityGuard` rejects any quote where $|\ln(O_{\text{soft}} / O_{\text{sharp}})| > 0.35$ or $|1/O_{\text{soft}} - 1/O_{\text{sharp}}| > 0.25$.
4. **Strict Isolation & View Separation:** BTTS is strictly quarantined as `RESEARCH_ONLY`, and the 14 unverified shadow leagues are quarantined as `SHADOW_LEAGUE_ISOLATED`. These signals are routed exclusively to `research_view.json`, keeping consumer `/picks` (`picks_view.json`) completely clean.
5. **Deterministic Deduplication:** The ledger enforces unique composite keys `(fixture_id, market, line, selection, model_version)` to eliminate cross-horizon or duplicate snapshot counting.

---

## 2. Lean Provider Matrix & Quota Budgeting Strategy

### 2.1 Provider Evaluation Matrix
To maintain an operating budget between free-tier and ~$50/month across the paper-trading validation phase:

| Provider | Data Coverage | Latency / Frequency | Quota Tier / Cost | Role in EPIC 81 Pipeline |
| :--- | :--- | :--- | :--- | :--- |
| **The Odds API (TOA)** | ML 1X2, Asian Handicap, Over/Under (Pinnacle + Soft books) | Pre-match snapshots (T-60 min) | Free Tier (500 req/mo) / $30/mo (10,000 req/mo) | **Primary Odds Ingestion Engine** (Batch pre-match odds) |
| **API-Football** | Fixtures, schedules, starting lineups, live match statuses, final scores | Daily cron / fixture settlement | Free Tier (100 req/day) / Dedicated Egress | **Primary Fixture & Settlement Engine** |
| **OddsPapi** | Asian Handicap & Over/Under closing microstructure | Post-match settlement reconciliation | Paid Tier ($50/mo) | **Fallback / Closing Line Audit** (Paused during paper rehearsal) |

### 2.2 Mathematical Quota Consumption Model
Continuous polling burns thousands of API credits per day without increasing signal quality. Under the EPIC 81 architecture:
- **Eligible Match Volume:** 5 Tier-1 leagues generate approximately 1,826 matches per season, averaging ~45 matches per weekend across Europe.
- **Request Optimization:** The Odds API supports batching multiple fixtures per sport/league request (`/v4/sports/soccer_epl/odds/?regions=eu&markets=h2h,spreads,totals`).
- **Pre-Match Ingestion:** 5 league calls per matchday $\times$ 8 matchdays per month = **40 API requests/month** for full Tier-1 pre-match odds.
- **Closing Settlement Ingestion:** Single post-match reconciliation call per league = **40 API requests/month**.
- **Total Quota Utilization:** ~80 to 120 calls per month, which represents only **32% to 48%** of the 250 monthly quota limit.

```
Monthly Quota Allocation (Limit = 250 calls):
[=========================>                             ] 32-48% Projected Usage
                                             ^ 90% Circuit Breaker Trip Point (225 calls)
```

---

## 3. 12-Stage Idempotent Daily Pre-Match Workflow

The pipeline executes a strictly sequential, fail-closed 12-stage cycle:

```
[Stage 1: Discover Fixtures]
            │
[Stage 2: Normalize & Calendar Deduplication]
            │
[Stage 3: Quota Circuit Breaker Check] ─────────── (Tripped? ──> Log PROVIDER_QUOTA_EXHAUSTED & Exit)
            │ (Allowed)
[Stage 4: Outlier Sanity Guard] ────────────────── (Outlier? ──> Log OUTLIER_QUOTE_REJECTED)
            │ (Clean)
[Stage 5: Snapshot Boundary (T-60 min)] ────────── (Started? ──> Log MATCH_STARTED)
            │ (Pre-kickoff)
[Stage 6: Sharp Prior Extraction & De-vigging]
            │
[Stage 7: Dixon-Coles Score Matrix Inversion M_{h,a}]
            │
[Stage 8: Unified 4-Market Translation (ML, AH, OU, BTTS)]
            │
[Stage 9: Policy & Eligibility Gates]
            │
[Stage 10: Routing & Separation] ───────────────── (BTTS / Shadow? ──> Route to /research)
            │ (Eligible Tier-1 ML/AH/OU)
[Stage 11: Immutable Ledger Persistence & Dedup]
            │
[Stage 12: 12-Metric Health Report Generation]
```

### Detailed Stage Specifications:
1. **Stage 1 (Discovery):** Queries fixture schedule for matches kicking off within the next 2 to 24 hours.
2. **Stage 2 (Normalization & Deduplication):** Normalizes team names, converts kickoffs to ISO 8601 UTC, and creates an atomic key `league_home_away_date` to prevent duplicate processing.
3. **Stage 3 (Quota Reservation):** Checks persistent state in `data/research/epic81/quota_tracker.json`. If planned calls exceed 90% of daily (45/50) or monthly (225/250) ceilings, the pipeline halts immediately with status `PROVIDER_QUOTA_EXHAUSTED`.
4. **Stage 4 (Outlier Sanity Guard):** Inspects soft book odds against sharp book (Pinnacle). Drops distorted quotes exceeding thresholds before running mathematical inference.
5. **Stage 5 (Leakage Check):** Validates that kickoff timestamp is strictly in the future (`kickoff_dt > now_ts`). Matches already started are rejected (`MATCH_STARTED`).
6. **Stage 6 (De-vigging):** Computes no-vig fair probabilities via Shin's method for Moneyline and proportional method for 2-way lines.
7. **Stage 7 (Score Matrix Inversion):** Solves for parameters $(\lambda_h, \lambda_a, \rho)$ matching the sharp market prior and computes the normalized $11 \times 11$ score matrix $M_{h,a}$.
8. **Stage 8 (Market Translation):** Translates $M_{h,a}$ into exact probabilities for ML, Asian Handicap (including quarter lines and DNB=0.0), Over/Under, and BTTS.
9. **Stage 9 (Candidate Eligibility):** Evaluates candidate value against policy criteria:
   - Asian Handicap: `model_prob >= 0.65`, `odds >= 1.60`, `EV > 0.0%`.
   - Over/Under: `model_prob >= 0.65`, `odds >= 1.60`, `EV > 0.0%`.
10. **Stage 10 (Routing & Separation):** 
    - Qualified Tier-1 picks pass to production view candidate buffer.
    - All BTTS predictions are tagged `RESEARCH_ONLY` and routed to research view.
    - All shadow league predictions are tagged `SHADOW_LEAGUE_ISOLATED` and routed to research view.
11. **Stage 11 (Immutable Ledger Persistence):** Appends candidates to `data/research/epic81/rehearsal_ledger.jsonl`. Re-running the cycle produces identical prediction IDs and prevents duplicate rows.
12. **Stage 12 (Reporting):** Compiles and persists `data/research/epic81/daily_pipeline_report.json` containing 12 key telemetry indicators.

---

## 4. Code-Enforced Circuit Breakers & Sanity Guards

### 4.1 Feed Outlier Sanity Guard
Implemented symmetrically in both TypeScript (`src/engine/pipeline/feedOutlierGuard.ts`) and Python (`scripts/research/epic81/paper_trading_pipeline.py`):

$$\left| \ln \left( \frac{O_{\text{soft}}}{O_{\text{sharp}}} \right) \right| \le 0.35 \quad \text{AND} \quad \left| \frac{1}{O_{\text{soft}}} - \frac{1}{O_{\text{sharp}}} \right| \le 0.25$$

If either condition is violated, the quote is rejected immediately with machine-readable reason code `OUTLIER_QUOTE_REJECTED`.

### 4.2 Persistent Quota Circuit Breaker
Maintains atomic state in `quota_tracker.json`:
- Hard stop triggered when usage $\ge 90\%$:
  - Daily limit: 50 requests $\rightarrow$ Hard stop at 45 requests.
  - Monthly limit: 250 requests $\rightarrow$ Hard stop at 225 requests.
- Fail-Closed: When tripped, the pipeline returns status `PROVIDER_QUOTA_EXHAUSTED` and makes **zero external network requests**.

---

## 5. Storage Schema & View Separation

### 5.1 Ledger Schema
Every candidate prediction is permanently written to `data/research/epic81/rehearsal_ledger.jsonl` with deterministic identity:
```json
{
  "prediction_id": "pred_ah_fix_epl_2026_01_-0.75",
  "fixture_id": "fix_epl_2026_01",
  "league": "Premier League",
  "match": "Arsenal vs Chelsea",
  "kickoff_utc": "2026-11-28T15:00:00Z",
  "market": "AH",
  "line": -0.75,
  "selection": "Arsenal -0.75",
  "model_prob": 0.5076,
  "market_odds": 2.02,
  "ev_pct": 3.83,
  "confidence_score": 50.8,
  "model_version": "salmo-unified-dixon-coles-v1.0",
  "snapshot_utc": "2026-11-28T13:00:00+00:00",
  "status": "LEWATI"
}
```

### 5.2 View Separation
- **`data/research/epic81/picks_view.json` (`/picks`):** Exposed only to end users. Contains exclusively Tier-1 league picks that meet all production policy gates (`QUALIFIED_PICK`). If no candidates meet criteria, it outputs an empty list `[]`.
- **`data/research/epic81/research_view.json` (`/research`):** Retains all candidate evaluations, shadow league evaluations, and all BTTS predictions (`RESEARCH_ONLY`). Consumers never see unvalidated experiments.

---

## 6. Local / Staging Rehearsal Execution Evidence

A full rehearsal was executed using `scripts/research/epic81/paper_trading_pipeline.py` with 4 test fixtures designed to stress all validation pathways:

### 6.1 Test Fixture Setup
1. **Fixture 1 (`fix_epl_2026_01`):** Arsenal vs Chelsea (Premier League) — Standard balanced Tier-1 fixture.
2. **Fixture 2 (`fix_epl_2026_02`):** Liverpool vs Manchester City (Premier League) — Tier-1 heavyweight clash.
3. **Fixture 3 (`fix_epl_2026_03`):** Tottenham vs Everton (Premier League) — **Malformed soft quote injected** ($O_{\text{soft}} = 1.80$, $O_{\text{sharp}} = 3.00$).
4. **Fixture 4 (`fix_shadow_turkey_01`):** Galatasaray vs Fenerbahce (Super Lig) — **Shadow League fixture**.

### 6.2 Rehearsal Results
```
=== RUNNING LOCAL PAPER-TRADING PIPELINE REHEARSAL ===
Cycle execution result: Status = NO_QUALIFIED_PICKS
Pipeline Telemetry Report (daily_pipeline_report.json):
{
  "timestamp_utc": "2026-11-28T13:00:00+00:00",
  "mode": "RESEARCH",
  "fixtures_discovered": 4,
  "fixtures_normalized": 4,
  "duplicates_prevented": 0,
  "authorized_odds_fetched": 3,
  "outliers_rejected": 1,
  "leakage_checks_passed": 3,
  "model_inferences": 3,
  "candidate_evaluations": 9,
  "rejections_by_reason": {
    "MISSING_ODDS": 0,
    "MATCH_STARTED": 0,
    "OUTLIER_QUOTE_REJECTED": 1,
    "NEGATIVE_EV": 0,
    "INSUFFICIENT_PROBABILITY": 3,
    "LOW_ODDS": 0,
    "SHADOW_LEAGUE_NOT_PROMOTED": 0,
    "PROVIDER_QUOTA_EXHAUSTED": 0,
    "NON_COMPARABLE_LINE": 0,
    "RESEARCH_ONLY_ISOLATED": 3
  },
  "qualified_picks_count": 0,
  "research_candidates_count": 9,
  "provider_requests_used": 3,
  "ledger_integrity": "PASS",
  "pipeline_health": "SUCCESS"
}
```

### 6.3 Rehearsal Verification Proofs:
1. **Outlier Rejection Proof:** Tottenham vs Everton was rejected by `FeedOutlierSanityGuard` ($|\ln(1.80/3.00)| = 0.5108 > 0.35$). Zero odds were processed and zero model inference was run on the corrupted fixture.
2. **Shadow League Isolation Proof:** Galatasaray vs Fenerbahce was evaluated across AH, OU, and BTTS. Predictions were routed to `research_view.json`; none entered `picks_view.json`.
3. **BTTS Isolation Proof:** All 3 evaluated BTTS predictions were assigned status `RESEARCH_ONLY` and quarantined to `research_view.json`.
4. **Consumer Protection Proof:** `picks_view.json` contains `[]` (empty array), demonstrating that no unqualified bets leak into the consumer feed.
5. **Quota Tracking Proof:** `quota_tracker.json` recorded 3 requests used out of 250 monthly limit; circuit breaker remained untripped.

---

## 7. QA Test Suite Execution Results

Automated regression test suites were created and executed across Python and Node.js environments:

```
[Python Test Suite] tests/epic81/test_epic81_unified_dc_pipeline.py
- TestDeVIgEngine: Proportional 2-way and Shin 3-way ........................... PASSED
- TestScoreDistributionEngine: Dixon-Coles tau factor & tail mass (< 1e-4) .... PASSED
- TestScoreDistributionEngine: Fast analytical market prior inversion ........ PASSED
- TestScoreDistributionEngine: Bivariate Poisson distribution ................. PASSED
- TestUnified4MarketTranslator: ML 1X2 derivation sum to 1.0 .................. PASSED
- TestUnified4MarketTranslator: AH whole, half, quarter lines & DNB (0.0) ..... PASSED
- TestUnified4MarketTranslator: Over/Under whole, half, quarter lines ......... PASSED
- TestUnified4MarketTranslator: BTTS derivation from M_{h,a} .................. PASSED
- TestFeedOutlierSanityGuard: Log-ratio and probability diff rejections ....... PASSED
- TestQuotaCircuitBreaker: Usage tracking and 90% ceiling trip ................ PASSED
- TestDeduplicationAndLedgerIntegrity: Duplicate fixture prevention .......... PASSED
Ran 18 tests in 0.138s: OK (18/18 PASSED)

[Node.js Test Suite] tests/epic81/epic81_feed_outlier_guard.test.js
✔ EPIC 81 FeedOutlierGuard: Normal aligned quotes pass
✔ EPIC 81 FeedOutlierGuard: Rejects when |ln(soft/sharp)| > 0.35
✔ EPIC 81 FeedOutlierGuard: Rejects when |1/soft - 1/sharp| > 0.25
✔ EPIC 81 FeedOutlierGuard: Rejects invalid or negative decimal odds
Ran 4 tests: OK (4/4 PASSED)
```

---

## 8. Explicit GO / NO-GO Release Gate Matrix

In accordance with Non-Negotiable Governance Rule 4, all 6 deployment gates are evaluated with zero false `PASS`:

| Gate Dimension | Status | Verification Detail & Pre-Condition |
| :--- | :---: | :--- |
| **1. Offline Unified DC Engine Validation** | **`NO-GO`** | **Offline specification verified**, but backtest failed statistical significance ($CLV < +1.0\%$, $p_{\text{adj}} = 1.0$). Cannot promote model directly to live wagering. |
| **2. Local / Staging Paper-Trading Rehearsal** | **`GO`** | Rehearsal executed cleanly. Outliers caught, quota circuit breaker operational, ledger deduplicated, 22/22 unit tests passing. |
| **3. PostgreSQL Staging Scenario 20** | **`NOT_VERIFIED`** | Live PostgreSQL staging instance not connected in offline test sandbox. Required by governance to remain `NOT_VERIFIED` rather than assuming pass. |
| **4. Shadow-League Promotion (14 Leagues)** | **`NO-GO`** | 14 shadow leagues have not reached $N \ge 200$ independent settled fixtures per market. Quarantined in `research_view.json`. |
| **5. Vercel Production Cron Activation** | **`NO-GO`** | Automated cron must remain disabled until paper-trading accumulates required sample size under human review. |
| **6. Monetization Activation** | **`NO-GO`** | `MONETIZATION_ENABLED` must remain `false`. Zero paywalls or billing activations. |

---

## 9. Accumulation Strategy for $N \ge 200$ Settled Fixtures

To resolve the statistical uncertainty identified in Part A ($N$ insufficient to prove positive CLV over sharp closing lines):
1. **Run Daily Pre-Match Cycle:** Execute `scripts/research/epic81/paper_trading_pipeline.py` once per matchday at T-60 min before kickoff.
2. **Deterministic Settlement Capture:** Execute closing settlement reconciliation once per matchday after full-time whistle, matching closing Pinnacle odds on identical lines.
3. **Accumulation Milestone:** Maintain paper-trading until $N \ge 200$ independent settled bets are recorded for each canonical market (Moneyline, Asian Handicap, Over/Under).
4. **Final Statistical Significance Check:** Upon reaching $N=200$, execute block bootstrap and Holm-Bonferroni correction. Promotion to live production will occur **only if** $p_{\text{adj}} < 0.05$ and Net-CLV $> +1.0\%$.
