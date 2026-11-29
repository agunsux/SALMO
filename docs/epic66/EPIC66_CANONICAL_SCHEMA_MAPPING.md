# SALMO — EPIC 66 CANONICAL SCHEMA MAPPING
## THREE-LAYER LEDGER & RULE VERSIONING DATA ARCHITECTURE

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-16  
**Document Status:** Pre-Migration Canonical Data Architecture Contract  
**Prepared For:** Juragan (Product Owner) → Claude (Independent Review) → Antigravity (Execution)  

---

## 1. CANONICAL REPOSITORY TABLE MAPPING

The following matrix reconciles all historical, staged, and target table definitions across the SALMO PostgreSQL data layer.

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                           SALMO DATABASE RECONCILIATION MATRIX                                         │
├─────────────────────────┬──────────────────────────┬─────────────────────────────┬─────────────────────────────────────┤
│ Target Layer / Concept  │ Staged PostgreSQL Table  │ Colloquial / Legacy Alias   │ EPIC 66 Canonical Role              │
├─────────────────────────┼──────────────────────────┼─────────────────────────────┼─────────────────────────────────────┤
│ Odds Captures           │ public.market_snapshots  │ market_odds_snapshots       │ Immutable point-in-time bookmaker   │
│                         │ (Active & Canonical)     │ (Colloquial term in docs)   │ quotes (T-60 and Closing)           │
├─────────────────────────┼──────────────────────────┼─────────────────────────────┼─────────────────────────────────────┤
│ Layer 1: Raw Ledger     │ public.prediction_ledger │ prediction_ledger_v3        │ Target: public.prediction_log       │
│                         │ (Current Staging Table)  │ (HandicapLab term)          │ Every raw model output prior to gate│
├─────────────────────────┼──────────────────────────┼─────────────────────────────┼─────────────────────────────────────┤
│ Layer 2: Official Picks │ public.daily_picks       │ qualified_public_picks      │ Target: public.official_picks       │
│                         │ (Current Consumer Table) │ (Filter expression)         │ Strict subset passing frozen policy │
├─────────────────────────┼──────────────────────────┼─────────────────────────────┼─────────────────────────────────────┤
│ Layer 3: Settlement     │ public.settlement_results│ settlement_ledger           │ Target: public.ledger_settlement    │
│                         │ (Current Append-Only)    │ (Generic term)              │ Official pick financial settlements │
├─────────────────────────┼──────────────────────────┼─────────────────────────────┼─────────────────────────────────────┤
│ Settlement Corrections  │ None (New Capability)    │ N/A                         │ Target: public.ledger_settlement_   │
│                         │                          │                             │ corrections (Immutable audit log)   │
├─────────────────────────┼──────────────────────────┼─────────────────────────────┼─────────────────────────────────────┤
│ Rule Versioning         │ None (Hardcoded Constants│ N/A                         │ Target: public.rule_version &       │
│                         │ in ValueEngine)          │                             │ public.rule_version_activations     │
├─────────────────────────┼──────────────────────────┼─────────────────────────────┼─────────────────────────────────────┤
│ Performance Tracking    │ public.performance_ledger│ performance_audits          │ Aggregated metrics, Brier scores,   │
│                         │ (Active Table)           │ (Legacy table, 0 rows)      │ and ROI rollups                     │
└─────────────────────────┴──────────────────────────┴─────────────────────────────┴─────────────────────────────────────┘
```

---

## 2. DETAILED TABLE SCHEMAS & RELATIONSHIPS

### 2.1 Pre-Existing Canonical Tables (Preserved 100% Intact)

#### Table: `public.market_snapshots`
Defined in `data/migrations/20261105_fresh_database_bootstrap.sql` (lines 132–181).
- **Primary Key:** `id UUID DEFAULT gen_random_uuid()`
- **Foreign Key:** `match_id UUID REFERENCES public.matches(id) ON DELETE RESTRICT`
- **Columns:**
  - `market_type VARCHAR(50)` (`AH`, `OU`, `BTTS`)
  - `line_label VARCHAR(50)` (e.g. `'-0.25'`, `'2.75'`)
  - `numeric_line NUMERIC(6, 4)`
  - `bookmaker VARCHAR(100)` (Defaults to `'pinnacle'`)
  - `home_odds NUMERIC(8, 4)` (Constraint: `> 1.0`)
  - `away_odds NUMERIC(8, 4)` (Constraint: `> 1.0`)
  - `overround NUMERIC(6, 4)`
  - `source_provider VARCHAR(50)` (e.g. `'PINNACLE'`, `'ODDSPAPI'`)
  - `captured_at TIMESTAMPTZ`
- **Trigger:** `trg_immutable_market_snapshots` strictly blocks all `UPDATE` and `DELETE` operations.
- **Clarification:** `market_odds_snapshots` does not exist as a physical table. Any code or documentation referencing `market_odds_snapshots` refers to this authoritative `public.market_snapshots` table.

---

### 2.2 EPIC 66 Target Schemas (Additive & Non-Destructive)

#### 1. Table: `public.rule_version` (Constitutional Selection Policy)
Stores immutable parameter snapshots defining per-cell statistical qualification gates.
```sql
CREATE TABLE public.rule_version (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    market VARCHAR(10) NOT NULL CHECK (market IN ('AH', 'OU', 'BTTS', 'ML')),
    parameters JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'ACTIVE', 'SUPERSEDED', 'RETIRED')),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    effective_from TIMESTAMPTZ NOT NULL,
    created_by TEXT NOT NULL DEFAULT CURRENT_USER
);

-- Database-Level Immutability: UPDATE and DELETE are strictly prohibited
CREATE OR REPLACE FUNCTION public.fn_prevent_rule_version_tampering()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'rule_version records are permanently immutable; UPDATE and DELETE are prohibited';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_immutable_rule_version
  BEFORE UPDATE OR DELETE ON public.rule_version
  FOR EACH ROW EXECUTE FUNCTION public.fn_prevent_rule_version_tampering();
```

#### 2. Table: `public.rule_version_activations` (Versioned Activation Audit Log)
Separates the immutable definition of a rule from its activation lifecycle. Activation is recorded strictly as an append-only event.
```sql
CREATE TABLE public.rule_version_activations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rule_version_id UUID NOT NULL REFERENCES public.rule_version(id) ON DELETE RESTRICT,
    market VARCHAR(10) NOT NULL CHECK (market IN ('AH', 'OU', 'BTTS', 'ML')),
    activated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    activated_by TEXT NOT NULL DEFAULT CURRENT_USER,
    reason TEXT NOT NULL
);

-- Immutability trigger: activation events cannot be deleted or updated
CREATE TRIGGER trg_immutable_rule_version_activations
  BEFORE UPDATE OR DELETE ON public.rule_version_activations
  FOR EACH ROW EXECUTE FUNCTION public.fn_prevent_rule_version_tampering();
```

#### 3. Table: `public.prediction_log` (Layer 1: Raw Prediction Ledger)
Records every single model-generated prediction emitted for an upcoming fixture prior to any gate filtering.
```sql
CREATE TABLE public.prediction_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fixture_id UUID NOT NULL REFERENCES public.matches(id) ON DELETE RESTRICT,
    canonical_match_id VARCHAR(255) NOT NULL,
    market VARCHAR(10) NOT NULL CHECK (market IN ('AH', 'OU', 'BTTS', 'ML')),
    line NUMERIC(6, 4) NOT NULL,
    side VARCHAR(10) NOT NULL,

    -- Model Quantitative Output
    model_prob NUMERIC(6, 4) NOT NULL CHECK (model_prob >= 0.0 AND model_prob <= 1.0),
    model_prob_lcb NUMERIC(6, 4) CHECK (model_prob_lcb >= 0.0 AND model_prob_lcb <= 1.0),
    model_prob_ucb NUMERIC(6, 4) CHECK (model_prob_ucb >= 0.0 AND model_prob_ucb <= 1.0),

    -- Decision-Time Pinnacle Snapshot (T-60)
    fair_prob_pinnacle NUMERIC(6, 4) CHECK (fair_prob_pinnacle IS NULL OR (fair_prob_pinnacle >= 0.0 AND fair_prob_pinnacle <= 1.0)),
    odds_snapshot_id UUID REFERENCES public.market_snapshots(id) ON DELETE RESTRICT,
    decision_odds NUMERIC(8, 4) CHECK (decision_odds IS NULL OR decision_odds > 1.0),

    -- Provenance & Versioning
    model_version VARCHAR(50) NOT NULL,
    feature_version VARCHAR(50) NOT NULL,
    dataset_version VARCHAR(50) NOT NULL,
    calibration_version VARCHAR(50) NOT NULL,
    rule_version_id UUID REFERENCES public.rule_version(id) ON DELETE RESTRICT,

    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    kickoff_utc TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_prediction_log_fixture ON public.prediction_log(fixture_id, market);
CREATE INDEX idx_prediction_log_generated_at ON public.prediction_log(generated_at);

-- Immutability: Raw predictions can never be deleted or modified
CREATE OR REPLACE FUNCTION public.fn_prevent_prediction_log_tampering()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'prediction_log records are permanently immutable; UPDATE and DELETE are prohibited';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_immutable_prediction_log
  BEFORE UPDATE OR DELETE ON public.prediction_log
  FOR EACH ROW EXECUTE FUNCTION public.fn_prevent_prediction_log_tampering();
```

#### 4. Table: `public.official_picks` (Layer 2: Official Picks Ledger)
Stores exclusively the strict subset of raw predictions that passed the frozen per-cell statistical gate.
```sql
CREATE TABLE public.official_picks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    prediction_log_id UUID UNIQUE NOT NULL REFERENCES public.prediction_log(id) ON DELETE RESTRICT,
    rule_version_id UUID NOT NULL REFERENCES public.rule_version(id) ON DELETE RESTRICT,

    -- Cell Qualification Evidence
    statistical_cell VARCHAR(100) NOT NULL, -- Format: {market}_{line_bucket}_{odds_bucket}
    edge_lcb NUMERIC(6, 4) NOT NULL,
    cell_sample_size INT NOT NULL CHECK (cell_sample_size >= 100),
    calibration_status VARCHAR(20) NOT NULL CHECK (calibration_status = 'VALIDATED'),

    passed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    content_hash VARCHAR(64) NOT NULL
);

CREATE INDEX idx_official_picks_passed_at ON public.official_picks(passed_at);

-- Immutability: Official selections can never be removed or altered
CREATE TRIGGER trg_immutable_official_picks
  BEFORE UPDATE OR DELETE ON public.official_picks
  FOR EACH ROW EXECUTE FUNCTION public.fn_prevent_prediction_log_tampering();
```

#### 5. Table: `public.ledger_settlement` (Layer 3: Settlement Ledger)
Records the final financial and outcome settlement for official picks.
```sql
CREATE TABLE public.ledger_settlement (
    official_pick_id UUID PRIMARY KEY REFERENCES public.official_picks(id) ON DELETE RESTRICT,
    result VARCHAR(15) NOT NULL CHECK (result IN ('WIN', 'HALF_WIN', 'PUSH', 'HALF_LOSS', 'LOSS', 'VOID')),
    profit_units NUMERIC(8, 4) NOT NULL,
    stake_units NUMERIC(6, 2) NOT NULL DEFAULT 1.0 CHECK (stake_units >= 0),
    home_goals INT NOT NULL,
    away_goals INT NOT NULL,

    -- Post-Match Benchmark (Closing Line)
    closing_snapshot_id UUID REFERENCES public.market_snapshots(id) ON DELETE RESTRICT,
    clv_vs_pinnacle_close NUMERIC(8, 4), -- NULL if line moved or closing missing

    settled_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Immutability: Settlements are append-only; silent updates/deletions are blocked
CREATE OR REPLACE FUNCTION public.fn_prevent_ledger_settlement_tampering()
RETURNS TRIGGER AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'ledger_settlement records cannot be deleted; corrections must be recorded in ledger_settlement_corrections';
  END IF;
  IF TG_OP = 'UPDATE' THEN
    RAISE EXCEPTION 'ledger_settlement records cannot be updated in-place; insert a correction event in ledger_settlement_corrections';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_immutable_ledger_settlement
  BEFORE UPDATE OR DELETE ON public.ledger_settlement
  FOR EACH ROW EXECUTE FUNCTION public.fn_prevent_ledger_settlement_tampering();
```

#### 6. Table: `public.ledger_settlement_corrections` (Audit Event Log)
Captures official match outcome corrections with complete accountability and provenance.
```sql
CREATE TABLE public.ledger_settlement_corrections (
    correction_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    official_pick_id UUID NOT NULL REFERENCES public.official_picks(id) ON DELETE RESTRICT,
    previous_result VARCHAR(15) NOT NULL,
    previous_profit_units NUMERIC(8, 4) NOT NULL,
    corrected_result VARCHAR(15) NOT NULL CHECK (corrected_result IN ('WIN', 'HALF_WIN', 'PUSH', 'HALF_LOSS', 'LOSS', 'VOID')),
    corrected_profit_units NUMERIC(8, 4) NOT NULL,
    reason TEXT NOT NULL,
    source_authority TEXT NOT NULL,
    operator_identity TEXT NOT NULL,
    corrected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_settlement_corrections_pick ON public.ledger_settlement_corrections(official_pick_id);

CREATE TRIGGER trg_immutable_settlement_corrections
  BEFORE UPDATE OR DELETE ON public.ledger_settlement_corrections
  FOR EACH ROW EXECUTE FUNCTION public.fn_prevent_prediction_log_tampering();
```

---

## 3. COMPATIBILITY & EXPLORER READ VIEWS

To ensure that the Prediction Explorer and existing consumer components can query the new three-layer ledger without executing write operations or modifying legacy code, two canonical views are defined:

### View 1: `public.view_official_prediction_explorer`
```sql
CREATE OR REPLACE VIEW public.view_official_prediction_explorer AS
SELECT 
    op.id AS official_pick_id,
    pl.id AS prediction_log_id,
    m.id AS match_id,
    m.canonical_match_id,
    m.league,
    m.home_team,
    m.away_team,
    pl.kickoff_utc,
    pl.market,
    pl.selection,
    pl.line,
    pl.side,
    pl.model_prob,
    pl.model_prob_lcb,
    pl.decision_odds,
    pl.fair_prob_pinnacle,
    op.statistical_cell,
    op.edge_lcb,
    op.cell_sample_size,
    op.calibration_status,
    op.passed_at,
    op.content_hash,
    rv.id AS rule_version_id,
    rv.status AS rule_status,
    ls.result AS settlement_result,
    ls.profit_units AS settlement_profit_units,
    ls.clv_vs_pinnacle_close,
    ls.settled_at
FROM public.official_picks op
JOIN public.prediction_log pl ON op.prediction_log_id = pl.id
JOIN public.matches m ON pl.fixture_id = m.id
JOIN public.rule_version rv ON op.rule_version_id = rv.id
LEFT JOIN public.ledger_settlement ls ON op.id = ls.official_pick_id;
```

### View 2: `public.view_effective_settlement`
Resolves the authoritative financial outcome by applying the latest verified correction event (if any):
```sql
CREATE OR REPLACE VIEW public.view_effective_settlement AS
SELECT 
    ls.official_pick_id,
    COALESCE(corr.corrected_result, ls.result) AS effective_result,
    COALESCE(corr.corrected_profit_units, ls.profit_units) AS effective_profit_units,
    ls.stake_units,
    ls.home_goals,
    ls.away_goals,
    ls.clv_vs_pinnacle_close,
    ls.settled_at,
    corr.correction_id,
    corr.reason AS correction_reason,
    corr.corrected_at
FROM public.ledger_settlement ls
LEFT JOIN LATERAL (
    SELECT * FROM public.ledger_settlement_corrections c
    WHERE c.official_pick_id = ls.official_pick_id
    ORDER BY c.corrected_at DESC
    LIMIT 1
) corr ON true;
```

---

## 4. NON-DESTRUCTIVE MIGRATION & ROLLBACK STRATEGY

1. **Zero Destructive Alterations:**  
   The introduction of `rule_version`, `prediction_log`, `official_picks`, and `ledger_settlement` does not alter or rename existing tables (`matches`, `market_snapshots`, `prediction_ledger`, `daily_picks`, `settlement_results`).
2. **Deterministic Rollback Parity:**  
   Every forward migration script (`data/migrations/20261116_epic66_*.sql`) is paired with an exact rollback script (`data/migrations/20261116_epic66_*_rollback.sql`) that drops the newly created triggers, views, and tables cleanly without touching legacy tables.
3. **Execution Guard:**  
   Migrations will run in isolated local testing against `salmo_test` using `scripts/db/setup_ci_test_db.js`. Production migrations remain **100% blocked**.
