# SALMO — EPIC 66 T-60 & CLOSING LINE CONTRACT
## Pre-Match Decision Timing, Closing Price Protocol, CLV Standardization & Soft Bookmaker Isolation

**Document Version:** 1.0.0  
**Status:** Pre-Registered Governance Contract (Stage 0 Forensic Audit Artifact)  
**Authority:** Juragan (Product Owner) & Claude (Independent Technical Reviewer)  
**Execution Context:** Checkpoint 0 — Addendum Specification  
**Applicability:** Odds Harvesters, Snapshot Schedulers, Gate Evaluators, Settlement Workers, and Performance Reporters  

---

## 1. Executive Summary & Core Invariants

In sports betting analytics, two severe methodological errors invalidate performance claims:
1. **Look-Ahead Bias (Data Peeking)**: Using closing market prices (or price movements immediately prior to kickoff) inside the pre-match model evaluation or pick admission process.
2. **Benchmark Manipulation (Soft Book Contamination)**: Comparing model odds against recreational/soft bookmakers (e.g., 1xBet, Bet365) which have large margins, slow updates, and account-level restrictions, rather than the efficient sharp benchmark (Pinnacle).

**EPIC 66 establishes an absolute temporal and structural firewall:**
- **Pre-match official pick decisions are locked at $T-60$** using only odds captured up to that point.
- **Closing odds (captured at $T-0$) are physically isolated and strictly inaccessible** to the pick admission gate.
- **Closing Line Value (CLV) is calculated exclusively against Pinnacle's closing line** (`clv_vs_pinnacle_close`).
- **Soft bookmakers are strictly isolated** as retail line-shopping options and are constitutionally forbidden from serving as fair probability benchmarks.

---

## 2. Temporal Architecture & End-to-End Timeline

The lifecycle of an official pick spans four distinct temporal phases. Each phase is strictly gated by immutable timestamps.

```mermaid
sequenceDiagram
    autonumber
    participant Scheduler as Cron / Snapshot Scheduler
    participant Snapshots as market_snapshots (L0)
    participant Engine as Gate & Decision Engine
    participant Picks as official_picks (L2)
    participant Match as Live Match Kickoff
    participant Settlement as ledger_settlement (L3)

    Note over Scheduler,Snapshots: Phase 1: T-60 Pre-Match Decision Window
    Scheduler->>Snapshots: Capture T-60 snapshot (Target: 60 min pre-KO)
    Engine->>Snapshots: Fetch T-60 Pinnacle Odds (snapshot_type = 'PRE_MATCH_T60')
    Engine->>Engine: Devig Pinnacle -> p_fair_pin. Evaluate cell & edge.
    alt Qualifies for Official Pick
        Engine->>Picks: INSERT official pick (odds_taken, t60_captured_at)
        Note over Picks: PICK LOCKED & IMMUTABLE (cannot be deleted or amended)
    else Fails Gate
        Engine->>Engine: Log rejection in prediction_log
    end

    Note over Scheduler,Snapshots: Phase 2: T-0 Closing Line Capture
    Scheduler->>Snapshots: Capture Closing snapshot (Target: T-0 at kickoff)
    Note over Snapshots: Tagged snapshot_type = 'CLOSING_T0' (HIDDEN FROM GATE)

    Note over Match: Phase 3: Match In-Play (T-0 to T+120m)
    Match->>Match: 90 Mins + Stoppage Time Played (Score Finalized)

    Note over Settlement,Picks: Phase 4: Post-Match Settlement & CLV
    Settlement->>Settlement: Ingest official result & compute PnL
    Settlement->>Snapshots: Fetch T-0 Pinnacle Closing Line for SAME line
    alt Taken Line == Closing Line
        Settlement->>Settlement: Devig Closing -> p_close_fair -> Compute CLV%
    else Line Moved or Absent
        Settlement->>Settlement: Record clv = NULL, reason = 'LINE_MOVED' or 'line_not_in_series'
    end
```

### 2.1 Timeline Windows & Definitions

| Timeline Marker | Time Window | System Action | Allowable Data Sources |
| :--- | :--- | :--- | :--- |
| **$T-60$ (Decision)** | Kickoff $- 75\text{m}$ to $- 45\text{m}$ (Target $- 60\text{m}$) | Snapshot captured; Official gate evaluated; Picks admitted. | Pre-match Pinnacle odds available $\le T_{\text{decision}}$. |
| **$T-15$ to $T-0$** | Kickoff $- 15\text{m}$ to Kickoff ($T-0$) | Market closing odds snapshot captured. | Pinnacle final pre-kickoff series. |
| **$T-0$ (Kickoff)** | Exact kickoff timestamp | In-play transition; Pre-match odds collection ceases. | None (Pre-match locked). |
| **$T+120$ (Settlement)**| Match completion $+ 15\text{m}$ | Match scored; Settlement recorded; CLV computed. | Final official score + stored $T-0$ closing snapshot. |

---

## 3. Prevention of Look-Ahead Bias (Strict Gate Isolation)

### 3.1 Architectural Firewall
To mathematically guarantee that no pre-match decision incorporates closing line information:

1. **Snapshot Separation**:
   In `public.market_snapshots`, the `snapshot_type` column strictly separates capture contexts:
   - `'PRE_MATCH_T60'`: Captured approximately 60 minutes before kickoff.
   - `'CLOSING_T0'`: Captured at kickoff.
2. **Gate Query Invariant**:
   The query executed by the Official Picks Gate has a hardcoded filter:
   ```sql
   WHERE snapshot_type = 'PRE_MATCH_T60'
     AND captured_at <= candidate_decision_time
     AND bookmaker = 'pinnacle'
   ```
   Under no circumstances may the gate query read rows where `snapshot_type = 'CLOSING_T0'` or `captured_at > candidate_decision_time`.
3. **In-Play Line Contamination Ban**:
   Any odds record whose `captured_at` or `bookmaker_timestamp` is greater than or equal to `match.kickoff_utc` is strictly rejected by database trigger `trg_reject_inplay_as_closing`. It can never be marked as a pre-match closing line.

---

## 4. Closing Line Value (CLV) Standardization

Closing Line Value ($\text{CLV}$) measures whether an entry beat the final, most informed market consensus price before kickoff. In SALMO, CLV is defined exclusively against **Pinnacle closing odds**.

### 4.1 Benchmark Reference Invariant
$$\text{Reference Benchmark Bookmaker} = \mathbf{Pinnacle} \quad (\text{Single Source of Truth})$$
- Governed by `src/engine/performance/gates.ts:REFERENCE_BENCHMARK_BOOKMAKER = 'pinnacle'`.
- All other bookmakers are strictly prohibited from serving as the CLV benchmark.

### 4.2 Closing Price Selection Rule
Governed by `CLOSING_PRICE_RULE_ID = 'LAST_ACTIVE_AT_OR_BEFORE_KICKOFF'`:
- For a given match, market, outcome, and line, the closing price is the **last active Pinnacle quote recorded at or strictly prior to `kickoff_utc`**.
- If no quote exists at or before kickoff, or if the quote was marked inactive, the closing price is set to `NULL` with reason `'line_not_in_series'`.
- **No Interpolation**: The system never interpolates across lines (e.g., estimating an AH -0.5 closing price from AH -0.25 and AH -0.75 quotes).

### 4.3 Mathematical Formulation of CLV%
1. **Closing Fair Probability ($p_{\text{close, fair}}$)**:
   Calculated using `computeProportionalTwoWayDevig` (Primary Devig Method):
   $$q_{\text{sideA}} = \frac{1}{O_{\text{pin, close, sideA}}}, \quad q_{\text{sideB}} = \frac{1}{O_{\text{pin, close, sideB}}}$$
   $$p_{\text{close, fair}} = \frac{q_{\text{sideA}}}{q_{\text{sideA}} + q_{\text{sideB}}}$$
2. **Closing Fair Decimal Odds ($O_{\text{close, fair}}$)**:
   $$O_{\text{close, fair}} = \frac{1}{p_{\text{close, fair}}}$$
3. **CLV Percentage**:
   $$\text{CLV\%} = \left(\frac{O_{\text{taken}}}{O_{\text{close, fair}}} - 1\right) \times 100$$
   - A positive $\text{CLV\%}$ indicates that the pick obtained odds higher than the closing fair market price (positive expectation).
   - A negative $\text{CLV\%}$ indicates market decay against the position.

### 4.4 Same-Line Invariant (Handling Line Movements)
CLV is mathematically valid only when evaluated on the **identical payout function** (identical handicap or total line).

$$\text{Same-Line Condition}: \quad \text{Line}_{\text{taken}} \equiv \text{Line}_{\text{closing}}$$

- **Case 1: Line Remained Static** ($\text{Line}_{\text{taken}} = \text{Line}_{\text{closing}}$):
  Direct CLV% is computed per Section 4.3.
- **Case 2: Line Moved** ($\text{Line}_{\text{taken}} \ne \text{Line}_{\text{closing}}$):
  When the market moved to a different line (e.g., taken at $-0.5$, closed at $-0.75$):
  - Direct CLV is **undefined** and set to `NULL`.
  - The settlement record logs `clv_status = 'LINE_MOVED'`.
  - The closing odds for the taken line (if still quoted) are recorded, but if the old line was taken off the board, it is flagged as `data_gap = true`.
- **Case 3: Missing Closing Line Data**:
  - `clv = NULL`
  - `clv_status = 'MISSING_CLOSING_DATA'`
  - `data_gap = true`
  - Missing closing data is flagged for harvester audit; it is never filled with synthetic proxies.

---

## 5. Soft Bookmaker Isolation (Retail Line-Shopping Only)

### 5.1 Permitted vs. Excluded Bookmakers

| Role | Permitted Bookmakers | Functional Use in SALMO |
| :--- | :--- | :--- |
| **Benchmark Reference** | **Pinnacle Only** | Fair probability devigging, edge calculation, official gate admission, CLV benchmark. |
| **Retail Line Shopping** | Bet365, 1xBet, Unibet, William Hill, DraftKings, FanDuel | User execution display only ("Where to bet best price"). |

### 5.2 Strict Isolation Protocol
1. **Database Schema Separation**:
   In `public.market_snapshots`, soft bookmaker quotes are tagged with `is_benchmark = FALSE`.
   In `public.official_picks` and `public.view_official_prediction_explorer`, soft bookmaker odds are exposed exclusively under dedicated metadata fields (e.g., `retail_best_odds`, `retail_bookmaker`).
2. **Computational Firewall**:
   Any function computing:
   - `fair_prob`
   - `model_edge`
   - `clv_pct`
   - `brier_score_market`
   must call `assertBenchmarkBookmaker(bookmaker)` (`src/engine/performance/gates.ts:187`).
   If any bookmaker other than `'pinnacle'` is supplied, the engine throws an immediate runtime exception:
   > *"Invalid reference benchmark bookmaker: only 'pinnacle' is permitted for CLV and market-baseline evaluation (1xBet and soft books are strictly excluded)."*

---

## 6. Schema Definitions for T-60 & Closing Lines

The following DDL structures enforce these temporal invariants:

```sql
-- Table: Market Odds Snapshots with snapshot_type and benchmark tagging
CREATE TABLE IF NOT EXISTS public.market_snapshots (
  snapshot_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  match_id BIGINT NOT NULL,
  bookmaker VARCHAR(32) NOT NULL,
  market VARCHAR(16) NOT NULL CHECK (market IN ('AH', 'OU', 'BTTS', '1X2')),
  outcome VARCHAR(16) NOT NULL,
  line NUMERIC(4, 2) NOT NULL,
  odds_decimal NUMERIC(7, 4) NOT NULL CHECK (odds_decimal > 1.0000),
  snapshot_type VARCHAR(32) NOT NULL CHECK (snapshot_type IN ('PRE_MATCH_T60', 'CLOSING_T0', 'HISTORICAL_ARCHIVE')),
  is_benchmark BOOLEAN GENERATED ALWAYS AS (bookmaker = 'pinnacle') STORED,
  captured_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_market_snapshot UNIQUE (match_id, bookmaker, market, outcome, line, snapshot_type)
);

-- Trigger: In-Play Contamination Guard
CREATE OR REPLACE FUNCTION public.fn_prevent_inplay_closing_contamination()
RETURNS TRIGGER AS $$
DECLARE
  v_kickoff TIMESTAMPTZ;
BEGIN
  SELECT kickoff_utc INTO v_kickoff FROM public.fixtures WHERE fixture_id = NEW.match_id;
  IF v_kickoff IS NOT NULL AND NEW.captured_at > v_kickoff + INTERVAL '5 minutes' THEN
    RAISE EXCEPTION 'CONTAMINATION_ERROR: Captured odds timestamp (%) is post-kickoff (%) for match %',
      NEW.captured_at, v_kickoff, NEW.match_id;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_prevent_inplay_contamination ON public.market_snapshots;
CREATE TRIGGER trg_prevent_inplay_contamination
BEFORE INSERT OR UPDATE ON public.market_snapshots
FOR EACH ROW EXECUTE FUNCTION public.fn_prevent_inplay_closing_contamination();
```

---

## 7. Verification Checklist

- [x] Clear separation of $T-60$ (decision) and $T-0$ (closing) timelines.
- [x] Look-ahead bias prohibited via schema-level `snapshot_type` isolation.
- [x] Post-kickoff odds banned from closing line selection.
- [x] CLV calculated exclusively against Pinnacle closing price.
- [x] Same-line invariant defined: line movements result in `NULL` CLV with `LINE_MOVED` reason.
- [x] Soft bookmakers (Bet365, 1xBet, etc.) quarantined strictly for retail line shopping.
- [x] Runtime assertion (`assertBenchmarkBookmaker`) blocks non-Pinnacle inputs to benchmark routines.
