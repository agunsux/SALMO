# SALMO — EPIC 66 CHECKPOINT 0 RECONCILIATION
## THREE-LAYER LEDGER GOVERNANCE, RULE VERSIONING & PREDICTION INTELLIGENCE

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-16  
**Document Status:** Formal Architecture & Design Addendum  
**Prepared For:** Juragan (Product Owner) → Claude (Independent Review) → Antigravity (Execution)  
**Milestone:** Checkpoint 0 Conditional Approval Fulfillment  

---

## 1. EXECUTIVE SUMMARY & CHECKPOINT 0 STATUS

On 2026-11-16, the Independent Review by Claude and Juragan issued a **CONDITIONAL APPROVAL** for STAGE 0 (Forensic Audit) with **STAGE A (Execution) NOT YET AUTHORIZED** pending the resolution of six mandatory design corrections:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        STAGE 0: FORENSIC AUDIT                         │
│                                APPROVED                                │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    v
┌────────────────────────────────────────────────────────────────────────┐
│                  CHECKPOINT 0: CONDITIONAL APPROVAL                    │
│      6 Mandatory Design Corrections Documented & Reconciled Below     │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    v
┌────────────────────────────────────────────────────────────────────────┐
│                   STAGE A: RULE VERSIONING EXECUTION                   │
│                          NOT YET AUTHORIZED                            │
│          Awaiting Final Juragan + Claude Sign-off on Addendum          │
└────────────────────────────────────────────────────────────────────────┘
```

This reconciliation document, together with its three companion contractual specifications ([`EPIC66_CANONICAL_SCHEMA_MAPPING.md`](./EPIC66_CANONICAL_SCHEMA_MAPPING.md), [`EPIC66_STATISTICAL_GATE_CONTRACT.md`](./EPIC66_STATISTICAL_GATE_CONTRACT.md), and [`EPIC66_T60_AND_CLOSING_LINE_CONTRACT.md`](./EPIC66_T60_AND_CLOSING_LINE_CONTRACT.md)), formally incorporates all six mandatory corrections into the constitutional core of EPIC 66.

---

## 2. RECONCILIATION OF THE SIX MANDATORY DESIGN CORRECTIONS

### Correction 1 — Canonical Schema Reconciliation & Non-Destructive Migration
- **Audit Finding:** The database contains canonical tables defined in `data/migrations/20261105_fresh_database_bootstrap.sql` (`matches`, `market_snapshots`, `decisions`, `prediction_ledger`, `daily_picks`, `settlement_results`, `performance_ledger`). Prior audit summaries occasionally used colloquial terms (e.g. `market_odds_snapshots`), but the exact DDL table is `public.market_snapshots`.
- **Reconciliation Invariant:** No destructive operations (`DROP TABLE`, `ALTER TABLE ... RENAME`, or column deletion) will be performed. Existing tables, historical rows, and immutability triggers remain 100% intact.
- **Three-Layer Ledger Implementation:** Layer 1 (`prediction_log`), Layer 2 (`official_picks`), Layer 3 (`ledger_settlement`), and Rule Versioning (`rule_version`, `rule_version_activations`) are introduced as additive, cleanly decoupled tables with explicit foreign keys to `matches(id)` and `market_snapshots(id)`. Backward-compatible views map existing consumer queries.

### Correction 2 — Strict Temporal Separation: T-60 Snapshot vs. Closing Line
- **Audit Finding:** Pre-match decision evaluation must never be contaminated by prices or line movements that occurred after the decision was made.
- **Reconciliation Invariant:**
  1. **T-60 Pre-Match Decision Snapshot:** Captured at $T-60$ minutes before kickoff from Pinnacle via OddsPapi (or verified offline benchmark). This snapshot provides `fair_prob_pinnacle` and `market_odds` for gate evaluation.
  2. **Closing Line Snapshot:** Captured at or immediately before kickoff ($T-0$). It is used **exclusively** for post-match Closing Line Value (`clv_vs_pinnacle_close`) calculation.
  3. **Zero Look-Ahead Bias:** Closing line data is strictly inaccessible to the Official Picks Gate during pre-match evaluation.

### Correction 3 — Statistical Cell Anti-Leakage ($N \ge 100$ Independent Finished Matches)
- **Audit Finding:** A simple count of raw prediction rows can be artificially inflated by correlated multiple bets on the same match (e.g. AH -0.25 and AH -0.5 on Manchester City vs Arsenal).
- **Reconciliation Invariant:**
  1. The minimum sample size ($N \ge 100$) per cell `(market, line_bucket, odds_bucket)` is calculated based on **unique, independently settled finished matches** (`COUNT(DISTINCT match_id)`), not row counts.
  2. Strict temporal cutoff: Every historical match in the sample must have its final score settled **strictly prior** to the candidate prediction's decision timestamp (`match.settled_at < prediction.decision_time`). Future or concurrently active matches are completely excluded.
  3. Asian Handicap line orientation is standardized (home/away normalized to favorite/underdog spread), and quarter-lines are evaluated on identical decomposed half-stake legs.
  4. Odds buckets are assigned based strictly on **decision-time T-60 odds**, never closing odds.

### Correction 4 — Phase 2B Executable Contract & Calibration Tiers
- **Audit Finding:** The Phase 2B methodology from `src/engine/performance/gates.ts` and `docs/governance/promotion_gates.md` must be translated into deterministic, machine-executable status transitions.
- **Reconciliation Invariant:** Three discrete, non-negotiable calibration tiers are established:
  - `INSUFFICIENT`: $N < 100$ independent settled matches or uncalibrated. Output: Research-only, no official picks, explicit warning displayed.
  - `BUILDING`: $100 \le N < 300$ independent settled matches. Evaluated for preliminary stability, but 95% confidence intervals are too wide for official promotion.
  - `VALIDATED`: $N \ge 300$ paired binary legs against devigged Pinnacle closing lines, with $10,000$ bootstrap resamples proving $\text{CI}_{95, \text{upper}}(\Delta_{\text{Brier}}) < 0$ and surviving Holm step-down multiple-testing correction at $\alpha = 0.05$.
- **Cell Isolation:** A pass in one cell (e.g. EPL AH -0.25 in odds range 1.80–2.05) does **not** validate any other cell. Every statistical cell must qualify independently.

### Correction 5 — Official Picks Fail-Closed Governance
- **Audit Finding:** API-Sports is administratively suspended, OddsPapi telemetry indicates quota exhaustion (260/250), and purchasing new API subscriptions is strictly out of scope.
- **Reconciliation Invariant:**
  1. **Markets:** Only Asian Handicap (`AH`) and Over/Under (`OU`) are eligible for Official Picks. Both-Teams-To-Score (`BTTS`) is strictly `RESEARCH_ONLY`. Moneyline (`1X2` / `ML`) is completely excluded.
  2. **Pinnacle Exclusivity:** Pinnacle is the sole authorized fair price reference (`REFERENCE_BENCHMARK_BOOKMAKER = 'pinnacle'`). Soft bookmakers (Bet365, 1xBet) are strictly segregated as `execution_reference_price` for retail line shopping and can never be used to calculate edge, fair probability, or CLV.
  3. **Fail-Closed on Missing Pinnacle:** If genuine Pinnacle pre-match odds are unavailable for a fixture, `fair_prob_pinnacle = NULL` and the Official Picks Gate **fails closed** (0 Official Picks emitted). High model confidence alone cannot substitute for market verification.

### Correction 6 — Three-Layer Ledger Append-Only Correction Governance
- **Audit Finding:** When real-world match outcomes are contested, abandoned, or officially amended by tournament authorities, settlement records must not be quietly updated or deleted in place.
- **Reconciliation Invariant:**
  1. `public.ledger_settlement` is strictly append-only. Database triggers prevent any `UPDATE` or `DELETE`.
  2. Corrections are handled through an explicit, immutable event log: `public.ledger_settlement_corrections`.
  3. Every correction event records:
     - `correction_id` (UUID)
     - `official_pick_id` (UUID reference)
     - `original_settlement_id` (UUID reference)
     - `previous_outcome` & `previous_pnl_units`
     - `corrected_outcome` & `corrected_pnl_units`
     - `reason` (e.g. "Official UEFA post-match score correction")
     - `source_authority` (e.g. "UEFA Official Match Report")
     - `corrected_at` (TIMESTAMPTZ)
     - `operator_id` (Authenticated operator identity)
  4. Consumer performance queries read from an authoritative, deterministic SQL view (`view_effective_settlement`) that applies the latest valid correction event without modifying historical records.

---

## 3. WORKING TREE STATUS & PRESERVATION OF PRIOR WORK

The working tree contains the verified CI and administrative security hardening from the previous pre-push milestone:
- **Modified files (6):**
  - `.github/workflows/ci.yml`: Pinned PostgreSQL 16.4 service container with health checks.
  - `package.json`: Added `"db:test:setup"` task.
  - `src/app/admin/shadow-operations/page.tsx`: Operator auth gate with session memory storage (zero `sessionStorage` XSS risk).
  - `src/app/api/admin/shadow-operations/route.ts`: Server-side authorization gate enforced on GET and POST.
  - `tests/epic100g3_application_contract.test.js`: PGPASSWORD dynamic support.
  - `tests/epic100g3_bootstrap_adversarial.test.js`: PGPASSWORD dynamic support.
- **Untracked files (4):**
  - `data/research/fivedollar_shadow/`: Private research storage (preserved in `.gitignore`).
  - `scripts/db/setup_ci_test_db.js`: Fail-closed test database provisioner (guards against production hosts/names).
  - `src/lib/auth/adminAuth.ts`: Server-side admin authorization module (rejects CRON_SECRET/AUTH_SECRET, verifies app_metadata).
  - `tests/admin_shadow_operations_security.test.js`: 10/10 automated admin security tests.

**Preservation Guarantee:** All modified and untracked hardening files are completely preserved and will not be overwritten, discarded, or staged during EPIC 66 documentation and Stage A preparation.

---

## 4. CHECKPOINT 0 GATE STATUS

| Verification Gate | Result | Justification |
| :--- | :---: | :--- |
| **Stage 0 Forensic Audit** | **APPROVED** | Fully completed; repository baseline, dependencies, and conflicts documented. |
| **Checkpoint 0 Sign-Off** | **APPROVED WITH CONDITIONS** | All 6 mandatory design corrections resolved, specified, and cross-referenced. |
| **Stage A Execution** | **NOT YET AUTHORIZED** | Awaiting formal Juragan + Claude review and authorization of this reconciliation addendum. |
