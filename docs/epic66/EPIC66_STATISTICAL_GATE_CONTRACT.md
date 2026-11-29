# SALMO — EPIC 66 STATISTICAL GATE CONTRACT
## Per-Cell Statistical Gating, Anti-Leakage Invariants, and Phase 2B Executable Specification

**Document Version:** 1.0.0  
**Status:** Pre-Registered Governance Contract (Stage 0 Forensic Audit Artifact)  
**Authority:** Juragan (Product Owner) & Claude (Independent Technical Reviewer)  
**Execution Context:** Checkpoint 0 — Addendum Specification  
**Applicability:** All Prediction Engines, Official Picks Admission Gates, and Explorer Views  

---

## 1. Executive Summary & Constitutional Purpose

In legacy versions of SALMO, selection bias and post-hoc rationalization occurred when:
1. A global expected value ($\text{EV}$) or raw edge threshold was applied uniformly across all markets, bet types, and odds tiers.
2. Predictions from cells with small sample sizes ($N < 30$) were elevated to official picks, confusing variance with true model edge.
3. User UI sliders altered the historical pick record by dynamically shifting acceptance thresholds.
4. Evaluation sets contaminated pre-match decisions with look-ahead data or overlapping quarter-line pushes.

**EPIC 66 eliminates these vulnerabilities by establishing a Per-Cell Statistical Gate as an immutable contract.** No prediction row in `prediction_log` may transition to `official_picks` unless its specific tuple `(market, line_bucket, odds_bucket)` has achieved status `VALIDATED` under strict anti-leakage invariants and the Phase 2B paired bootstrap evaluation against Pinnacle.

---

## 2. Statistical Cell Partitioning Specification

Every candidate prediction evaluated for official status belongs to exactly one deterministic statistical cell defined by the 3-tuple:

$$\text{Cell} = (\text{market}, \text{line\_bucket}, \text{odds\_bucket})$$

### 2.1 Market Eligibility
Only two two-way markets with transparent closing liquidity are eligible for official pick admission:
- **`AH` (Asian Handicap)**: Eligible.
- **`OU` (Over / Under Total Goals)**: Eligible.
- **`BTTS` (Both Teams to Score)**: **STRICTLY RESEARCH-ONLY**. Hard-gated from `official_picks`.
- **`1X2` (Three-Way Moneyline)**: **STRICTLY EXCLUDED**. Hard-gated from `official_picks` due to draw bias and asymmetric margins.

### 2.2 Line Bucket Partitioning (Mutually Exclusive & Collectively Exhaustive)

#### A. Asian Handicap (`market = 'AH'`)
To prevent fragmentation while capturing structural line variance, AH lines are grouped by absolute magnitude $|L|$ after standardizing orientation:
- **`AH_ZERO`**: $|L| = 0.00$ (Pick'em / Draw No Bet equivalent).
- **`AH_SHORT`**: $0.00 < |L| \le 0.50$ (Quarter and half goal handicaps: $\pm 0.25, \pm 0.50$).
- **`AH_MEDIUM`**: $0.50 < |L| \le 1.00$ (Three-quarter and single goal handicaps: $\pm 0.75, \pm 1.00$).
- **`AH_DEEP`**: $|L| > 1.00$ (Handicaps $\pm 1.25, \pm 1.50, \dots$).

#### B. Over / Under (`market = 'OU'`)
Total goal lines $L$ are partitioned relative to modern European football scoring averages ($2.60 - 2.80$ goals/match):
- **`OU_LOW`**: $L < 2.25$ (Low-line environments: $1.5, 1.75, 2.0$).
- **`OU_BALANCED`**: $2.25 \le L \le 2.75$ (Liquid modal lines: $2.25, 2.5, 2.75$).
- **`OU_HIGH`**: $L > 2.75$ (High-line environments: $3.0, 3.25, 3.5, \dots$).

### 2.3 Odds Bucket Partitioning
Odds buckets are defined on the decimal odds $O_{\text{dec}}$ taken at decision time $T-60$:
- **`ODDS_SHORT`**: $1.50 \le O_{\text{dec}} < 1.80$ (Heavy favorites / low payoffs).
- **`ODDS_BALANCED`**: $1.80 \le O_{\text{dec}} \le 2.20$ (Primary liquidity band / even-money range).
- **`ODDS_LONG`**: $2.20 < O_{\text{dec}} \le 3.00$ (Underdogs / long payoffs).
- **`INELIGIBLE_EXTREME`**: $O_{\text{dec}} < 1.50$ OR $O_{\text{dec}} > 3.00$. Any candidate with odds in this range is automatically blocked from `official_picks` (fails with `ODDS_OUT_OF_BOUNDS`).

### 2.4 Complete Cell Matrix
With 2 eligible markets, 4 AH line buckets + 3 OU line buckets, and 3 odds buckets:
- Total AH cells: $4 \times 3 = 12\text{ cells}$.
- Total OU cells: $3 \times 3 = 9\text{ cells}$.
- Total official universe: **21 statistical cells**.

---

## 3. Strict Anti-Leakage & Temporal Invariants

To guarantee that past performance reflects true out-of-sample skill without look-ahead bias, every cell evaluation must comply with four mandatory invariants.

### 3.1 Strict Historical Settled-Before Invariant
When evaluating whether a candidate prediction at decision timestamp $T_{\text{decision}}$ qualifies for official pick status, the historical sample cohort $S_{\text{cell}}(T_{\text{decision}})$ must satisfy:

$$\forall m \in S_{\text{cell}}(T_{\text{decision}}), \quad m.\text{settled\_at} < T_{\text{decision}}$$

- A match that is in-play, delayed, or settled after $T_{\text{decision}}$ is strictly excluded from the sample.
- Match settlement timestamps are immutable once finalized in `ledger_settlement`.
- If an audit reveals any row where $m.\text{settled\_at} \ge T_{\text{decision}}$, the entire cell status is immediately revoked to `BLOCKED_DATA_INTEGRITY`.

### 3.2 Unique Match Deduplication Invariant
The sample count $N$ of a cell is defined strictly as the number of **unique completed matches**:

$$N_{\text{matches}} = \text{COUNT}(\text{DISTINCT } \text{match\_id}) \quad \text{for finished matches in cell } C$$

- An operator or algorithm cannot inflate $N$ by generating multiple prediction rows (e.g., Home +0.25 and Away -0.25, or alternative lines on the same match).
- Every unique match contributes at most 1 independent observation to $N_{\text{matches}}$.

### 3.3 Asian Handicap Orientation Standardization
Asian Handicap markets exhibit intrinsic mirror symmetry (Home $-0.25$ @ $2.00$ is equivalent to Away $+0.25$ @ $1.90$).
- All AH probabilities and lines are standardized to the **favorite perspective** (negative handicap line) during cell indexing.
- Symmetrical edges map to the exact same statistical cell, preventing artificial fragmentation into tiny, under-sampled sub-cells.

### 3.4 Quarter-Line Half-Stake Decomposition & Push Exclusion
Asian quarter lines ($\pm 0.25, \pm 0.75, 2.25, 2.75$) represent a split stake across two adjacent half/full lines. Under the Phase 2B evaluation contract (`src/engine/performance/gates.ts:H8LeagueBinaryNoPushMetrics`):
1. **Decomposition**: A quarter-line pick is decomposed into two distinct half-stake binary legs:
   $$\text{Leg}_1 = L - 0.25, \quad \text{Leg}_2 = L + 0.25$$
2. **Push Handling**:
   - Legs resulting in a full push ($\text{stake returned}$) are excluded from Brier and Log-Loss calculation:
     $$y \in \{0, 1\}, \quad \text{Push } (y = \text{void}) \implies \text{excluded from binary scoring}$$
   - Partial win/loss outcomes resolve deterministically: one leg wins ($y=1$), the other pushes ($\text{excluded}$); or one leg loses ($y=0$), the other pushes ($\text{excluded}$).
   - The effective Brier score is computed strictly on resolved binary legs:
     $$\text{Brier} = \frac{1}{N_{\text{resolved}}} \sum_{i=1}^{N_{\text{resolved}}} (p_i - y_i)^2$$

---

## 4. Phase 2B Calibration Tiers & State Machine

Every statistical cell transitions through an immutable state machine governing whether its predictions may be promoted to `official_picks`.

```mermaid
stateDiagram-v2
    [*] --> INSUFFICIENT : Initial State (N < 100)
    INSUFFICIENT --> BUILDING : N >= 100 Finished Matches
    BUILDING --> INSUFFICIENT : Data Rollback (N < 100)
    BUILDING --> VALIDATED : N >= 300, Bootstrap CI95 Pass & Holm Passed
    BUILDING --> BLOCKED_MODEL_VALIDATION : Slope < 0.50 OR Dispersion > 1.15
    VALIDATED --> BUILDING : Rolling 100 N Degradation (CLV CI95 Upper < 0)
    VALIDATED --> BLOCKED_MODEL_VALIDATION : Paired Brier Diff CI95 Lower > 0
    BLOCKED_MODEL_VALIDATION --> BUILDING : Model Retraining & New Frozen Hash
```

### 4.1 Calibration Tier Definitions

| Tier | Sample Size ($N_{\text{matches}}$) | Gate Status | Official Picks Permitted? | Explorer Visibility |
| :--- | :--- | :--- | :--- | :--- |
| **`INSUFFICIENT`** | $N < 100$ | `INSUFFICIENT_SAMPLE` | **NO (Hard Block)** | Display: "Insufficient Sample ($N/100$)" |
| **`BUILDING`** | $100 \le N < 300$ | `BUILDING_SAMPLE` | **NO (Shadow Only)** | Display: "Building Baseline ($N/300$)" |
| **`VALIDATED`** | $N \ge 300$ + Test Pass | `VALIDATED` | **YES (Eligible for Gate)** | Display: "Validated ($N$ matches, CI95 Passed)" |
| **`BLOCKED`** | Any $N$ failing integrity | `BLOCKED_*` | **NO (Hard Block)** | Display: "Blocked: Reason" |

### 4.2 Executable Phase 2B Bootstrap Contract ($N \ge 300$)
When a cell reaches $N \ge 300$ settled matches, it must undergo deterministic paired bootstrap validation against the Pinnacle closing line baseline:

1. **Bootstrap Procedure**:
   - Resample size: $B = 10,000$ paired iterations with replacement.
   - Resampling unit: Paired observation $(p_{\text{model}, i}, p_{\text{pinnacle}, i}, y_i)$ on identical binary resolved legs.
2. **Metrics Evaluated**:
   - **Paired Brier Difference**:
     $$\Delta_{\text{Brier}} = \text{Brier}_{\text{model}} - \text{Brier}_{\text{pinnacle}}$$
     $$\text{Criterion: } \text{CI}_{95, \text{upper}}(\Delta_{\text{Brier}}) < 0$$
   - **Paired Log-Loss Difference**:
     $$\Delta_{\text{LogLoss}} = \text{LogLoss}_{\text{model}} - \text{LogLoss}_{\text{pinnacle}}$$
     $$\text{Criterion: } \text{CI}_{95, \text{upper}}(\Delta_{\text{LogLoss}}) < 0$$
   - **Calibration Reliability**:
     $$\text{Calibration Slope } \beta_1 \ge 0.50 \quad (\text{from logistic/probit calibration regression})$$
     $$\text{Dispersion Ratio } \frac{\text{Var}(p)}{\text{Var}(y)} \le 1.15$$
3. **Multiple Testing Correction**:
   - P-values across all $m = 21$ evaluated cells are adjusted using **Holm Step-Down Procedure** at familywise error rate $\alpha = 0.05$:
     $$p_{(k)} \le \frac{\alpha}{m - k + 1}$$
   - Only cells where the null hypothesis ($\text{Model} \ge \text{Pinnacle}$) is rejected under the Holm threshold receive status `VALIDATED`.

### 4.3 Demotion & Degradation Rules
- **Rolling Performance Monitor**: A rolling cohort of the last $N = 100$ settled positions is continuously monitored.
- **Immediate Demotion**: If $\text{CI}_{95, \text{upper}}(\text{CLV}) < 0$ or paired Brier difference $\text{CI}_{95, \text{lower}}(\Delta_{\text{Brier}}) > 0$, the cell is immediately demoted from `VALIDATED` to `BUILDING`. No new official picks will be emitted from that cell until a full re-evaluation passes.

---

## 5. Gate Decision Formula & Official Pick Admission

For any prediction candidate $c \in \text{prediction\_log}$, the decision engine executes the following deterministic admission pipeline:

```mermaid
flowchart TD
    Start([Candidate Prediction c]) --> CheckMarket{Market in AH, OU?}
    CheckMarket -- No (BTTS / 1X2) --> RejectMarket[Reject: MARKET_INELIGIBLE]
    CheckMarket -- Yes --> CheckOdds{1.50 <= Odds <= 3.00?}
    CheckOdds -- No --> RejectOdds[Reject: ODDS_OUT_OF_BOUNDS]
    CheckOdds -- Yes --> IdentifyCell[Map to Cell C]
    IdentifyCell --> CheckCellStatus{Cell Status == VALIDATED?}
    CheckCellStatus -- No --> RejectCell[Reject: CELL_NOT_VALIDATED]
    CheckCellStatus -- Yes --> FetchPinnacle{Pinnacle T-60 Odds Available?}
    FetchPinnacle -- No --> FailClosed[Reject: MISSING_PINNACLE_BENCHMARK]
    FetchPinnacle -- Yes --> DevigPinnacle[Devig Pinnacle via PROPORTIONAL_TWO_WAY]
    DevigPinnacle --> ComputeLCB[Compute Model Prob LCB: p_model - 1.96 * SE]
    ComputeLCB --> ComputeEdge[Conservative Edge = LCB - Pinnacle Fair Prob]
    ComputeEdge --> CompareThreshold{Edge >= Threshold_C?}
    CompareThreshold -- No --> RejectEdge[Reject: INSUFFICIENT_CONSERVATIVE_EDGE]
    CompareThreshold -- Yes --> PromoteOfficial[ADMIT TO OFFICIAL_PICKS]
```

### 5.1 Mathematical Admission Criteria

A candidate $c$ is admitted to `official_picks` if and only if:

1. **Market Validity**: $c.\text{market} \in \{\text{'AH'}, \text{'OU'}\}$
2. **Cell Status**: $\text{Cell}(c).\text{status} = \text{'VALIDATED'}$
3. **Pinnacle Benchmark Availability**:
   - Pinnacle $T-60$ price exists for the exact line: $O_{\text{pin, sideA}}, O_{\text{pin, sideB}} > 1.00$.
   - Devigged Pinnacle Fair Probability:
     $$p_{\text{fair, pin}} = \frac{1 / O_{\text{pin, candidate}}}{1 / O_{\text{pin, sideA}} + 1 / O_{\text{pin, sideB}}}$$
4. **Conservative Model Estimate (Lower Confidence Bound)**:
   $$p_{\text{model, LCB}} = p_{\text{model}} - 1.96 \times \text{SE}_{\text{cell}}$$
   Where $\text{SE}_{\text{cell}} = \sqrt{\frac{p_{\text{model}}(1 - p_{\text{model}})}{N_{\text{cell}}}}$.
5. **Conservative Edge Threshold**:
   $$\text{Edge}_{\text{conservative}} = p_{\text{model, LCB}} - p_{\text{fair, pin}} \ge \Theta_{\text{cell}}$$
   Where $\Theta_{\text{cell}}$ is the cell-specific pre-registered threshold ($\Theta_{\text{cell}} \ge 0.020$ / 2.0%).

### 5.2 Fail-Closed Invariants
- **Missing Benchmark**: If Pinnacle odds are unavailable (due to quota exhaustion, coverage gap, or missing market), $p_{\text{fair, pin}} = \text{null}$. The gate **fails closed**. The pick is rejected with reason `MISSING_PINNACLE_BENCHMARK`.
- **Zero Substitution Rule**: Under no circumstances may Bet365, 1xBet, or any other soft bookmaker odds be substituted as $p_{\text{fair, pin}}$.
- **No Global Sliders**: Threshold $\Theta_{\text{cell}}$ is hardcoded in `rule_version.rule_payload` and cannot be modified by front-end query parameters or runtime slider inputs.

---

## 6. Machine-Readable Schema & Validation Triggers

To enforce this contract in the database, the following schema constructs are established:

```sql
-- Table defining statistical cells and their Phase 2B calibration state
CREATE TABLE IF NOT EXISTS public.statistical_cells (
  cell_id VARCHAR(64) PRIMARY KEY, -- e.g., 'AH_SHORT_ODDS_BALANCED'
  market VARCHAR(16) NOT NULL CHECK (market IN ('AH', 'OU')),
  line_bucket VARCHAR(32) NOT NULL,
  odds_bucket VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'INSUFFICIENT' 
    CHECK (status IN ('INSUFFICIENT', 'BUILDING', 'VALIDATED', 'BLOCKED_MODEL_VALIDATION', 'BLOCKED_DATA_INTEGRITY')),
  n_unique_matches INTEGER NOT NULL DEFAULT 0,
  n_resolved_legs INTEGER NOT NULL DEFAULT 0,
  paired_brier_diff_ci95_upper NUMERIC(7, 5),
  paired_log_loss_diff_ci95_upper NUMERIC(7, 5),
  calibration_slope NUMERIC(5, 3),
  dispersion_ratio NUMERIC(5, 3),
  holm_rejected_null BOOLEAN NOT NULL DEFAULT FALSE,
  edge_threshold NUMERIC(5, 4) NOT NULL DEFAULT 0.0250,
  last_evaluated_at TIMESTAMPTZ,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_statistical_cell_tuple UNIQUE (market, line_bucket, odds_bucket)
);

-- Immutable audit log of cell status transitions
CREATE TABLE IF NOT EXISTS public.statistical_cell_transitions (
  transition_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  cell_id VARCHAR(64) NOT NULL REFERENCES public.statistical_cells(cell_id),
  from_status VARCHAR(32) NOT NULL,
  to_status VARCHAR(32) NOT NULL,
  n_matches_at_transition INTEGER NOT NULL,
  evaluation_payload JSONB NOT NULL,
  transition_reason TEXT NOT NULL,
  transitioned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

---

## 7. Compliance Verification Checklist

- [x] Cell partitioning is mutually exclusive and covers all valid lines/odds.
- [x] Non-eligible markets (`BTTS`, `1X2`) are strictly quarantined.
- [x] Anti-leakage temporal condition ($m.\text{settled\_at} < T_{\text{decision}}$) is mathematically mandated.
- [x] Unique match deduplication invariant ($N = \text{COUNT}(\text{DISTINCT } \text{match\_id})$) is specified.
- [x] Phase 2B bootstrap contract ($10,000$ resamples, $N \ge 300$, Holm step-down $\alpha=0.05$) is specified.
- [x] Conservative lower-confidence bound admission formula ($p_{\text{model, LCB}} - p_{\text{fair, pin}} \ge \Theta$) is enforced.
- [x] Fail-closed behavior on missing Pinnacle odds is absolute.
