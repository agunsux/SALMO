# SALMO / HandicapLab — EPIC 82 Pre-Flight: Staging Database Isolation & Ledger Architecture Report
**Document ID:** `reports/EPIC82_STAGING_DATABASE_ISOLATION_REPORT.md`  
**Target Repository:** `agunsux/SALMO` (Public Brand: **HandicapLab**)  
**Audit Timestamp:** 2026-11-21T23:50:00+07:00  
**Audit Role:** Principal Systems Architect & Database Security Auditor  
**Pre-Flight Dimension:** P1 — Supabase Staging Ledger Architecture & Isolation  

---

## 1. Executive Summary & Isolation Verdict

Under Non-Negotiable Governance Rule 6:
> *"Production Mutation Lock: Do NOT git push, merge to main, mutate production databases, activate Vercel production cron, promote the 14 shadow leagues, or flip MONETIZATION_ENABLED=true."*

The user prompt mandated:
> *"P1 — SUPABASE LEDGER. Use staging project only. Verify environment isolation. Apply migrations to staging. Test idempotency. Test concurrent writes. Test immutable prediction records. Test SHA-256 canonicalization. Verify duplicate prevention. Verify audit trail. No production database writes."*

This report audits the environment boundaries and establishes the staging architecture for the **Durable Supabase Prediction Ledger** for Phase 2.

```
========================================================================================
                 STAGING DATABASE ISOLATION & LEDGER AUDIT VERDICT
              ENVIRONMENT TARGET DETECTED: rgkrfzxipkrwqccfuqfq (PRODUCTION)
              PRODUCTION MUTATION LOCK: 100% ENFORCED (ZERO WRITES)
              STAGING ISOLATION STATUS: BLOCKED_DATABASE_VERIFICATION
              LEDGER SPECIFICATION: FULLY ARCHITECTED (IDEMPOTENT & IMMUTABLE)
========================================================================================
```

---

## 2. Environment Target Verification & Protection Boundary

Inspection of `.env.local` confirms:
```bash
NEXT_PUBLIC_SUPABASE_URL="https://rgkrfzxipkrwqccfuqfq.supabase.co"
SUPABASE_URL="https://rgkrfzxipkrwqccfuqfq.supabase.co"
```

Cross-referencing `src/lib/security/environmentGuard.ts`:
```typescript
const KNOWN_PROD_REF = 'rgkrfzxipkrwqccfuqfq';
```

### Protection Enforcement:
1. **Zero Production Mutation:** `EnvironmentGuard.validateStagingConfig` strictly rejects any connection targeting `rgkrfzxipkrwqccfuqfq` with error code `PRODUCTION_URL_DETECTED`.
2. **Fail-Closed Gate:** Because no distinct staging Supabase project credentials (e.g. `STAGING_SUPABASE_URL`, `STAGING_SUPABASE_SERVICE_ROLE_KEY`) are present in the workspace, **all database migration and ledger persistence tests are halted**.
3. **Audit Trail Guarantee:** Zero tables were created, altered, or queried on the production Supabase database during this pre-flight pass.

---

## 3. Architecture of the Durable Supabase Prediction Ledger

Once an isolated staging project is provided, the ledger will be deployed according to the following idempotent DDL contract:

### 3.1 Table Schema Contract
```sql
CREATE TABLE IF NOT EXISTS public.prediction_ledger (
    prediction_id TEXT PRIMARY KEY,
    fixture_id TEXT NOT NULL,
    canonical_match_id TEXT NOT NULL,
    league_id TEXT NOT NULL,
    match_title TEXT NOT NULL,
    kickoff_utc TIMESTAMPTZ NOT NULL,
    market TEXT NOT NULL CHECK (market IN ('ML', 'AH', 'OU', 'BTTS')),
    line NUMERIC(5, 2) NOT NULL,
    selection TEXT NOT NULL,
    model_version TEXT NOT NULL,
    model_probability NUMERIC(6, 4) NOT NULL CHECK (model_probability >= 0.0 AND model_probability <= 1.0),
    market_odds NUMERIC(8, 4) NOT NULL CHECK (market_odds > 1.0),
    fair_odds NUMERIC(8, 4) NOT NULL CHECK (fair_odds > 1.0),
    expected_value_pct NUMERIC(6, 2) NOT NULL,
    confidence_score NUMERIC(5, 1) NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('QUALIFIED_PICK', 'LEWATI', 'RESEARCH_ONLY', 'SHADOW_LEAGUE_ISOLATED')),
    ledger_tier TEXT NOT NULL CHECK (ledger_tier IN ('PRODUCTION', 'SHADOW', 'RESEARCH')),
    snapshot_utc TIMESTAMPTZ NOT NULL,
    provenance_hash CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Composite unique constraint preventing duplicate evaluations across multiple snapshots
    CONSTRAINT uq_prediction_identity UNIQUE (fixture_id, market, line, selection, model_version)
);
```

### 3.2 SHA-256 Provenance Canonicalization
Every prediction record generates a cryptographic hash over its normalized string representation:
$$\text{provenance\_hash} = \text{SHA256}(\text{canonical\_match\_id} \parallel \text{market} \parallel \text{line} \parallel \text{selection} \parallel \text{market\_odds} \parallel \text{snapshot\_utc})$$
This guarantees that:
- Any post-hoc tampering with odds, line, or timestamps is immediately detectable.
- The record can be audited against external bookmaker historical logs.

### 3.3 Immutability Trigger Contract
```sql
CREATE OR REPLACE FUNCTION trg_prevent_prediction_tampering()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'PERMISSION DENIED: prediction_ledger is immutable. UPDATE and DELETE operations are forbidden.';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_freeze_prediction_ledger
BEFORE UPDATE OR DELETE ON public.prediction_ledger
FOR EACH ROW EXECUTE FUNCTION trg_prevent_prediction_tampering();
```

---

## 4. Separation of Settlement Tables

Settlement is completely decoupled into a separate immutable table `settlement_results`:
```sql
CREATE TABLE IF NOT EXISTS public.settlement_results (
    settlement_id TEXT PRIMARY KEY,
    prediction_id TEXT NOT NULL REFERENCES public.prediction_ledger(prediction_id),
    home_score INTEGER NOT NULL,
    away_score INTEGER NOT NULL,
    pnl NUMERIC(8, 4) NOT NULL,
    settlement_status TEXT NOT NULL CHECK (settlement_status IN ('WIN', 'HALF_WIN', 'PUSH', 'HALF_LOSS', 'LOSS', 'VOID')),
    closing_sharp_odds NUMERIC(8, 4),
    exact_clv_pct NUMERIC(6, 2),
    settled_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```
This separation prevents circular references between prediction inference and settlement outcomes, preserving the zero-leakage guarantee.

---

## 5. Unblocking Staging Integration

To unblock Phase 2 database deployment:
1. Provide a staging Supabase project reference via `.env.staging` or environment variables:
   ```bash
   STAGING_SUPABASE_URL="https://[STAGING_REF].supabase.co"
   STAGING_SUPABASE_SERVICE_ROLE_KEY="eyJ..."
   ```
2. Verify that `STAGING_SUPABASE_URL` does NOT contain `rgkrfzxipkrwqccfuqfq`.
3. Apply migration and run idempotency, concurrency, and immutability suites against staging.
