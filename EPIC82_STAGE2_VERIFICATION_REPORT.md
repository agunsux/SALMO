# SALMO / HandicapLab — EPIC 82: Stage 2 Staging Database & Phase 2 Master Verification Report
**Document ID:** `reports/EPIC82_STAGE2_VERIFICATION_REPORT.md`  
**Target Repository:** `agunsux/SALMO` (Public Brand: **HandicapLab**)  
**Active Branch:** `feat/epic82-sharp-t60-scanner`  
**Baseline Commits:** Production `main` @ `616063e` | Hardening @ `ebf04a5` | Research @ `7d14e0e`  
**Execution Timestamp:** 2026-11-23T01:25:00+07:00  
**Role:** Principal Staff Engineer, Database/Security Auditor & Principal Quantitative Researcher  
**Status:** **`STAGE2_VERIFIED_PASS`**

---

## 1. Executive Master Verdict

Following explicit authorization and provisioning of the local PostgreSQL 16 staging infrastructure (`127.0.0.1:5432/salmo_staging_test`), the canonical database schema, all 43 previously skipped integration tests, Scenario 20 staging migration harness, and the complete Phase 2 end-to-end verification suite were executed with zero errors and zero skipped tests.

```
========================================================================================
                   EPIC 82 STAGE 2 & PHASE 2 MASTER VERDICT
                             STAGE2_VERIFIED_PASS
========================================================================================
  Target Database:        127.0.0.1:5432/salmo_staging_test (PostgreSQL 16.6)
  Production DB Lockout:  ENFORCED (rgkrfzxipkrwqccfuqfq NEVER connected)
  Holdout Integrity:      VERIFIED (Parquet & CSV SHA-256 unchanged 100.000%)
  Paid API Quota Egress:  ZERO (0 requests to API-Football / OddsPAPI)
  EPIC100 Test Score:     81 PASS / 0 FAIL / 0 SKIPPED (11/11 Test Suites)
  Previously Skipped:     43 Tests + Scenario 20 -> PROMOTED TO 100% PASS
  Build Parity:           PASS (32/32 static pages compiled cleanly)
  Lint Parity:            PASS (0 errors, 0 warnings)
========================================================================================
```

---

## 2. Test Suite Execution Matrix (81/81 PASS)

All 11 test suites executed natively against the local staging PostgreSQL instance:

| # | Test Suite File | Tests | Pass | Fail | Skip | Duration | Status |
| :-: | :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| 1 | `tests/epic100d_postgres_contract.test.js` | 14 | 14 | 0 | 0 | 1,049 ms | **`PASS`** |
| 2 | `tests/epic100e_concurrency_validation.test.js` | 4 | 4 | 0 | 0 | 1,154 ms | **`PASS`** |
| 3 | `tests/epic100e_ucl_end_to_end_acceptance.test.js` | 1 | 1 | 0 | 0 | 1,355 ms | **`PASS`** |
| 4 | `tests/epic100f_multi_decision_concurrency.test.js` | 5 | 5 | 0 | 0 | 1,182 ms | **`PASS`** |
| 5 | `tests/epic100f_settlement_mathematics_reference.test.js` | 3 | 3 | 0 | 0 | 629 ms | **`PASS`** |
| 6 | `tests/epic100g1_environment_guard.test.js` | 9 | 9 | 0 | 0 | 595 ms | **`PASS`** |
| 7 | `tests/epic100g3_application_contract.test.js` | 5 | 5 | 0 | 0 | 1,059 ms | **`PASS`** |
| 8 | `tests/epic100g3_bootstrap_adversarial.test.js` | 12 | 12 | 0 | 0 | 6,150 ms | **`PASS`** |
| 9 | `tests/epic100g_staging_security_validation.test.js` | 3 | 3 | 0 | 0 | 737 ms | **`PASS`** |
| 10 | `tests/p0_atomic_oddspapi_quota_reservation.test.js` | 20 | 20 | 0 | 0 | 3,581 ms | **`PASS`** |
| 11 | `tests/epic82_phase2_sharp_t60_scanner_and_ledger.test.js` | 5 | 5 | 0 | 0 | 605 ms | **`PASS`** |
| **TOTAL** | **11 SUITES** | **81** | **81** | **0** | **0** | **18,096 ms** | **`PASS`** |

---

## 3. Forensic Analysis: Root Cause Discovery & Surgical Resolution

### 3.1 The Missing Column Cascade in `prediction_ledger`
* **Symptom:** During initial migration and test execution, `epic100d` Test 14 (Rollback & Re-apply Idempotency) crashed with:
  ```
  error: column "prediction_id" of relation "prediction_ledger" does not exist
  ```
* **Investigation:**
  In `data/schema_canonical.sql` and `data/migrations/20261105_fresh_database_bootstrap.sql`, lines 260-266 attempted to relax legacy constraints via:
  ```sql
  ALTER TABLE public.prediction_ledger ALTER COLUMN prediction_id DROP NOT NULL;
  ALTER TABLE public.prediction_ledger ALTER COLUMN fixture_id DROP NOT NULL;
  ```
  However, `prediction_id` and `fixture_id` were not included in the preceding `ADD COLUMN IF NOT EXISTS` block.
* **Impact of Transaction Abort:**
  Because `schema_canonical.sql` is wrapped in `BEGIN ... COMMIT`, the missing column caused PostgreSQL to abort the entire transaction. As a direct consequence:
  1. The transaction rolled back before user triggers (`trg_immutable_market_snapshots`, `trg_immutable_decisions`, `trg_immutable_prediction_ledger`, `trg_immutable_settlement_results`) and check constraints were committed.
  2. In `src/repositories/settlementRepository.ts:178`, queries using `WHERE (match_id = $1::uuid OR fixture_id = $1::text)` crashed due to missing `fixture_id`.
  3. Tests running after the failed migration exhibited missing trigger rejections.
* **Surgical Resolution:**
  Added the reconciliation columns to `public.prediction_ledger` in both `data/schema_canonical.sql` and `data/migrations/20261105_fresh_database_bootstrap.sql`:
  ```sql
  ALTER TABLE public.prediction_ledger
    ADD COLUMN IF NOT EXISTS prediction_id VARCHAR(255),
    ADD COLUMN IF NOT EXISTS fixture_id VARCHAR(255),
    ADD COLUMN IF NOT EXISTS model_version VARCHAR(50),
    ADD COLUMN IF NOT EXISTS feature_version VARCHAR(50),
    ADD COLUMN IF NOT EXISTS odds_timestamp TIMESTAMPTZ,
    ...
  ```
  Following this fix, `schema_canonical.sql` applied cleanly with zero errors. All check constraints and immutability triggers installed and locked.

### 3.2 Staging URL Routing in Scenario 20
* In `tests/p0_atomic_oddspapi_quota_reservation.test.js`, lines 1008 and 1019 were updated to recognize the canonical staging database path `/salmo_staging_test` alongside `/salmo_test`. Scenario 20 passed completely.

---

## 4. Phase 2 End-to-End Verification

The new dedicated test suite (`tests/epic82_phase2_sharp_t60_scanner_and_ledger.test.js`) validates all 5 architectural pillars of Phase 2:

### 4.1 FeedOutlierGuard on Ingestion
* **Mathematical Bounds:**
  - $\left|\ln\left(\frac{O_{\text{soft}}}{O_{\text{sharp}}}\right)\right| \le 0.35$
  - $\left|\frac{1}{O_{\text{soft}}} - \frac{1}{O_{\text{sharp}}}\right| \le 0.25$
  - Decimal odds must be strictly $> 1.0$.
* **Audit Result:** Rejects extreme outliers (e.g. $2.50$ vs $1.50$ with $|\ln| = 0.5108$), inverted probability spreads, and invalid odds with `OUTLIER_QUOTE_REJECTED`. 0 false positives on standard quotes.

### 4.2 5-Outcome Asian Handicap Quarter-Line Payoff & Calibration
* **Theoretical Formulation:**
  $$E[\text{Payoff}] = P_{\text{eff}} \cdot O - (P_{\text{eff}} + Q_{\text{eff}})$$
  Where $P_{\text{eff}} = P(\text{Full Win}) + 0.5 \cdot P(\text{Half Win})$ and $Q_{\text{eff}} = P(\text{Full Loss}) + 0.5 \cdot P(\text{Half Loss})$.
  $$O_{\text{fair}} = 1 + \frac{Q_{\text{eff}}}{P_{\text{eff}}}$$
* **Mathematical Proof:**
  Tested across all 7 canonical Asian Handicap lines ($-0.75, -0.50, -0.25, 0.00, +0.25, +0.50, +0.75$):
  - Formula EV matches direct 5-outcome simulation with residual $< 10^{-12}$.
  - At $O_{\text{fair}}$, $EV = 0.000000\%$ exactly.
  - Eliminates the naive binary calibration artifact that previously distorted AH ECE.

### 4.3 Idempotent T-60 Snapshot Assembly & Temporal Isolation
* Match and market snapshots verified with pre-match timestamp constraint.
* Guaranteed temporal precedence: $t_{\text{snapshot}} < t_{\text{kickoff}}$. Post-kickoff quotes are rejected to prevent in-play data leakage.

### 4.4 Append-Only Durable SHA-256 Ledger
* **Deterministic Hashing:** SHA-256 computed from canonical match ID, market, selection, line, model probability, prediction odds, and kickoff timestamp.
* **Immutability Enforcement:**
  - `UPDATE` on frozen odds or model probabilities is aborted by `trg_immutable_prediction_ledger` (`prediction_ledger immutable decision parameters ... cannot be modified`).
  - `DELETE` on prediction ledger is aborted by `trg_immutable_prediction_ledger` (`Historical prediction_ledger records cannot be deleted`).
  - `DELETE` on settlement results is aborted by `trg_immutable_settlement_results` (`settlement_results records cannot be deleted`).

### 4.5 Least-Privilege Role Security
* `anon` role is strictly denied `INSERT`, `UPDATE`, and `DELETE` on `public.prediction_ledger`.
* `authenticated` role is strictly denied `UPDATE` and `DELETE` on `public.prediction_ledger`.

---

## 5. Constitutional & Safety Invariants Audit

| Invariant | Requirement | Status | Evidence |
| :--- | :--- | :---: | :--- |
| **Production DB Lockout** | Never connect to `rgkrfzxipkrwqccfuqfq` | **`ENFORCED`** | `.env.staging` specifies `127.0.0.1:5432/salmo_staging_test`. Verified by preflight and TCP assertion. |
| **Holdout Integrity** | Zero access / zero modification of `holdout_2026_2027` | **`PASS`** | Parquet: `168DA83B...` (100% match)<br>CSV: `34EA1392...` (100% match) |
| **API Quota Protection** | Zero live paid requests | **`PASS`** | 0 requests to API-Football / OddsPAPI; offline mock/rehearsal fixtures used exclusively. |
| **Operational Locks** | Production safeguards active | **`PASS`** | `MONETIZATION_ENABLED=false`, Vercel production cron disabled, 14 shadow leagues isolated, BTTS marked `RESEARCH_ONLY`. |
| **Branch Isolation** | No unapproved merge/push | **`PASS`** | Clean commit on `feat/epic82-sharp-t60-scanner`. Zero merges to `main`. No push executed. |

---

## 6. Next Steps & PO Authorization Gate

With all 81 tests passing and Phase 2 fully verified against isolated local staging:
1. `feat/epic82-sharp-t60-scanner` is sealed and ready for Product Owner review.
2. In strict compliance with Governance Rule 6, **no code has been pushed to remote and no merge into `main` has occurred**.
3. Awaiting explicit Product Owner directive before proceeding.
