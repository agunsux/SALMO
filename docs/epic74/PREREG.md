# EPIC 74 — PRE-REGISTRATION PROTOCOL (PREREG)
## Market-Anchored Edge Discovery & Microstructure Execution Audit

**Protocol Version:** 1.1.1 (Final Pre-Execution Statistical Protocol)  
**Registered Date:** 2026-11-19  
**Repository:** SALMO  
**Base Commit:** `8d88466`  
**Execution Branch:** `epic74b/market-anchored-edge-discovery`  
**Target Milestone:** EPIC 74B / 74C / 74D  
**Author / Role:** Principal Statistician, Football Market Microstructure  
**Governance State:** **PRE-REGISTRATION LOCKED / PRODUCTION LOCKED / STAGE 0 ON HOLD / MONETIZATION DISABLED**

---

## 0. Hard Constraints & Governance Invariants

This pre-registration document establishes a legally binding statistical contract for EPIC 74B, 74C, and 74D. Any deviation or violation constitutes an immediate stop condition and documented failure.

1. **Frozen Empirical Baselines:**
   - Opening Asian Handicap Brier: **`0.249141`**
   - Closing Asian Handicap Brier: **`0.249540`**
   - Shifted Proxy Closing Brier on Opening Line: **`0.255874`**
   - *Invariant:* These baselines are permanently frozen and will never be recalculated, filtered, or altered to look more favorable.
2. **2026/27 Holdout Dataset:**
   - Path: `data/research/holdout_2026_2027/`
   - *Invariant:* Strictly **UNTOUCHED**. Zero reads, zero peeks, zero sanity checks.
3. **Production & Monetization Gates:**
   - Production Status: **LOCKED**.
   - Deployment: **STRICTLY PROHIBITED**.
   - Merge to `main`: **STRICTLY PROHIBITED**.
   - Paper Trading: **DISABLED / PROHIBITED**.
   - Configuration Invariant: `MONETIZATION_ENABLED = false`.
4. **Staged Execution Mandate:**
   - Execution is strictly partitioned into sequential stages:
     - **Stage 0:** Data & Capability Audit (Dribble360 Hard Stop: 27 Nov 2026) — *Currently on HOLD pending PREREG sign-off*
     - **Stage 1:** EPIC 74B — Predictive Edge vs Market
     - **Stage 2:** EPIC 74C — Execution Economics
     - **Stage 3:** EPIC 74D — Data Readiness & Final Kill/Go Decision
   - *Rule:* Complete exactly one stage, deliver the checkpoint report, **STOP**, and wait for explicit sign-off from Juragan + Claude before proceeding. Executing a subsequent stage without explicit prior sign-off is a fatal governance breach.
5. **No Data Snooping or Closing Feature Leakage:**
   - Closing odds and closing lines are **NEVER** permitted as model input features. Closing odds serve exclusively as an evaluation benchmark and settlement label for Closing Line Value (CLV).
   - Expected Value (EV), Return on Investment (ROI), and Yield are strictly **OUTPUT** evaluation metrics, never objective functions or loss parameters for optimization.
   - Splits must be strictly chronological walk-forward partitions. Random K-fold cross-validation or random train/test splits are prohibited across all time-series data.
6. **Reporting Impartiality:**
   - Null results, failed hypotheses, and "no edge" conclusions are reported with equal visual prominence, rigorous error bars, and mathematical precision as positive findings. Narrative adjectives such as "promising" or "encouraging" are banned unless a pre-registered hypothesis passes multiple-testing correction.

---

## 1. Event Definition & Mathematical Mechanics

### 1.1 Full Goal-Difference Distribution $D$ & Tail Mass Handling
Binary coverage ($H + L > A$) is discarded as the modeling target due to severe loss of information and structural inability to handle fractional Asian Handicap payouts.

The modeling target is the discrete integer Goal-Difference variable:
$$D = \text{Home Goals} - \text{Away Goals} \in \mathbb{Z}$$

The model produces a discrete probability distribution over the bounded support $k \in \{-6, -5, \dots, -1, 0, 1, \dots, 5, 6\}$.

#### Tail Conservation & Normalization Invariant
To prevent probability mass loss from arbitrary tail truncation, boundary bins represent exact cumulative tail masses:
$$P(D = -6) = P(D \le -6) = \sum_{d=-\infty}^{-6} P(D = d)$$
$$P(D = k) = P(D = k), \quad \text{for } -5 \le k \le 5$$
$$P(D = 6) = P(D \ge 6) = \sum_{d=6}^{\infty} P(D = d)$$

- **Grid Resolution:** The underlying bivariate Dixon-Coles / Poisson joint distribution is evaluated on a full $16 \times 16$ score grid ($g_H \in [0, 15], g_A \in [0, 15]$). For realistic football parameters ($\lambda_H, \lambda_A \le 3.5$), the uncaptured mass above 15 goals is $< 10^{-7}$.
- **Normalization Invariant:** Across all $13$ bins, the probability distribution strictly sums to $1.0$:
  $$\left| 1.0 - \sum_{k=-6}^6 P(D = k) \right| < 10^{-12}$$
- **Tail Mass Telemetry:** The total probability mass residing in the extreme tails ($P(|D| \ge 6)$) must be monitored and reported across all models (empirically $< 0.15\%$ of total probability mass).

#### Bivariate Dixon-Coles Specification
The joint probability of score $(x, y)$ is given by:
$$P(X=x, Y=y) = \tau(x, y) \cdot \frac{\lambda_H^x e^{-\lambda_H}}{x!} \cdot \frac{\lambda_A^y e^{-\lambda_A}}{y!}$$
with correlation adjustment factor $\tau(x, y)$:
$$\tau(x, y) = \begin{cases}
1 - \lambda_H \lambda_A \rho, & x = 0, y = 0 \\
1 + \lambda_A \rho, & x = 1, y = 0 \\
1 + \lambda_H \rho, & x = 0, y = 1 \\
1 - \rho, & x = 1, y = 1 \\
1, & \text{otherwise}
\end{cases}$$
subject to $\tau(x, y) \ge 0$ for all $(x, y)$.

Every Asian Handicap line probability is derived from this single underlying distribution $P(D)$:
$$P(\text{Home Win } | \text{ line } L) = \sum_{k: k + L > 0} P(D = k)$$
$$P(\text{Push } | \text{ line } L) = \sum_{k: k + L = 0} P(D = k)$$
$$P(\text{Away Win } | \text{ line } L) = \sum_{k: k + L < 0} P(D = k)$$

### 1.2 Unified Asian Handicap Settlement Function
All realized payoffs and empirical evaluations are governed by the canonical settlement function:
$$\text{getAHReturn}(D, \text{line}, \text{side}, \text{odds}) \to \text{Net Profit per 1.0 Unit Staked}$$

Let $S = +1$ for Home, $-1$ for Away. When $\text{line}$ represents the bettor's assigned handicap ($L_{\text{taken}}$, e.g. $+0.5$ for Away), the net effective score margin is:
$$\Delta_{\text{net}} = S \cdot D + L_{\text{taken}}$$
*(Corrigendum DEF-01: When bettor-specific lines are passed, $\Delta_{\text{net}} = S \cdot D + L_{\text{taken}}$ guarantees complementary settlement on draws; on a 0-0 draw, Home $-0.5$ loses and Away $+0.5$ wins. If $\text{line}$ represents the fixture-level Home handicap $L_H$, the formulation evaluates as $\Delta_{\text{net}} = S \cdot (D + L_H)$ where Away takes $S = -1$ on the same Home line $L_H$. Both contracts are supported and validated).*

Settlement rules:
- **Whole-ball lines ($L \in \{0.0, \pm 1.0, \pm 2.0, \dots\}$):**
  $$\text{Return} = \begin{cases}
  \text{odds} - 1.0, & \Delta_{\text{net}} > 0 \quad (\text{Win}) \\
  0.0, & \Delta_{\text{net}} = 0 \quad (\text{Push}) \\
  -1.0, & \Delta_{\text{net}} < 0 \quad (\text{Loss})
  \end{cases}$$
- **Half-ball lines ($L \in \{\pm 0.5, \pm 1.5, \dots\}$):**
  $$\text{Return} = \begin{cases}
  \text{odds} - 1.0, & \Delta_{\text{net}} > 0 \quad (\text{Win}) \\
  -1.0, & \Delta_{\text{net}} < 0 \quad (\text{Loss})
  \end{cases}$$
- **Quarter-ball lines ($L \in \{\pm 0.25, \pm 0.75, \dots\}$):**
  Treated as an exact 50/50 split of the adjacent half-ball line ($L_1 = L - 0.25$) and whole-ball/half-ball line ($L_2 = L + 0.25$):
  $$\text{Return} = 0.5 \cdot \text{getAHReturn}(D, L_1, S, \text{odds}) + 0.5 \cdot \text{getAHReturn}(D, L_2, S, \text{odds})$$
  yielding:
  - Half-Win: $+0.5 \cdot (\text{odds} - 1.0)$
  - Half-Loss: $-0.5$

#### Settlement Unit Test Protocol
`test_ah_settlement_grid` verifies `getAHReturn` across all integer goal differences $D \in [-6, +6]$ for all standard lines from $-3.0$ to $+3.0$ in steps of $0.25$ (25 lines $\times$ 13 goal differences $\times$ 2 sides = 650 cases).

#### Universe Bounding Invariant (DEF-05 Corrigendum)
Handicaps are strictly bounded to $|\text{line}| \le 3.00$. Any line beyond $\pm 3.00$ is rejected at ingestion and execution. This invariant mathematically neutralizes Dixon-Coles boundary accumulation bias, guaranteeing $< 0.0001\text{ pp}$ bias across all settlement scenarios.

### 1.3 Effective Sample Size ($n_{\text{effective}}$)
Pushes and half-ball settlements carry reduced information content. Every evaluation table must report both nominal $n$ and effective sample size $n_{\text{effective}}$:
$$n_{\text{effective}} = \sum_{i=1}^n w_i, \quad w_i = \begin{cases}
1.0, & \text{Full Win or Full Loss} \\
0.5, & \text{Half Win or Half Loss} \\
0.0, & \text{Full Push}
\end{cases}$$

### 1.4 Evaluation Cohort Synchronization & Invariants
1. **Identical Fixture Cohort:** For all paired tests ($H_3, H_4, H_5$), the model and the benchmark market must be evaluated on the **exact same set of match IDs** with identical observed outcomes $D_i$.
2. **Snapshot Timestamp Synchronization:** Model inputs are frozen at the exact market snapshot timestamp $T_{\text{open}}$.
3. **Handling of Missing Odds:**
   - A fixture is admitted to an evaluation cohort if and only if valid opening and closing quotes exist for the relevant bookmaker.
   - Any fixture with missing quotes is excluded.
   - All exclusions are logged in `reports/epic74/EXCLUDED_FIXTURES.csv` with match ID, date, teams, and explicit reason (`MISSING_PINNACLE_OPEN`, `MISSING_PINNACLE_CLOSE`). No synthetic imputation or proxy interpolation is permitted.
4. **Handling of Non-Identical Lines ($\Delta L = L_{\text{close}} - L_{\text{open}} \neq 0$):**
   - For primary scoring on $D$: The goal difference $D = H - A$ is an intrinsic match property independent of any betting line. Both model and market are evaluated on their predicted distribution $P(D)$.
   - For execution analysis: Line movement statistics (e.g. preliminary estimates of ~63% identical and ~37% moved) must be empirically measured and verified in Stage 0. Same-line execution and line-adjusted execution are evaluated strictly via the expected return settlement framework defined in Section 2.2.
5. **Zero Lookahead Guarantee:**
   - Invariant: $\max(t_{\text{feature}, i}) < T_{\text{open}, i}$ for $100\%$ of observations.
   - Closing lines, closing odds, and line movement direction indicators are strictly barred from feature sets.

---

## 2. Evaluation Metrics & Statistical Scoring

### 2.1 Primary Scoring Rules on Goal-Difference Distribution $D$
1. **Discrete Logarithmic Score (Loss / Penalty Function):**
   $$\text{LogScore}(P, D_{\text{obs}}) = -\log_2 P(D = D_{\text{obs}})$$
2. **Ranked Probability Score (RPS):**
   $$\text{RPS}(P, D_{\text{obs}}) = \frac{1}{K - 1} \sum_{k=-6}^{5} \left( \sum_{j=-6}^k P(D = j) - \sum_{j=-6}^k \mathbf{1}_{\{D_{\text{obs}} = j\}} \right)^2$$
   where $K = 13$ discrete bins.
3. **Market-Implied Benchmark Distribution:**
   Reconstructed by numerical inversion of de-vigged Pinnacle market quotes across 1X2, Over/Under 2.5, and the primary Asian Handicap line.
   Sensitivity analysis must compare:
   - (i) Multiplicative (proportional) normalization
   - (ii) Shin (1993) bookmaker-informed insider trading model
   - (iii) Power / logarithmic margin distribution
4. **Primary Estimand & Sign Convention:**
   Because LogScore and RPS are strictly proper loss/penalty functions, **LOWER IS BETTER**.
   The per-match paired differential is defined as:
   $$\Delta \text{LogScore}_i = \text{LogScore}_{\text{model}, i} - \text{LogScore}_{\text{market}, i}$$
   $$\Delta \text{RPS}_i = \text{RPS}_{\text{model}, i} - \text{RPS}_{\text{market}, i}$$
   - **$\Delta \text{Score} < 0 \iff$ Model has lower loss than Market (Model Outperforms Market).**
   - **$\Delta \text{Score} > 0 \iff$ Market has lower loss than Model (Market Outperforms Model).**
   - The alternative hypotheses $\mathbb{E}[\Delta \text{Score}] < 0$ in $H_3, H_4, H_5$ are therefore mathematically consistent with model outperformance.

### 2.2 Execution Metrics: Distinguishing Diagnostic Ratio from Net Economic CLV

In Asian Handicap markets where lines move ($\Delta L \neq 0$), a simple log-ratio of probabilities does not equal financial expected value because it ignores push mass, half-win/half-loss payoffs, and transaction frictions. We formally define and separate these two concepts:

#### 1. Diagnostic Probability Ratio (DPR — Distributional Metric Only)
$$\text{DPR}_i = \ln\left( \frac{P_{\text{fair\_close}}( \text{cover } L_{\text{taken}} )}{P_{\text{implied\_taken}}( \text{cover } L_{\text{taken}} )} \right)$$
*Specification:* $\text{DPR}$ is explicitly designated as a **secondary diagnostic metric**. It measures probability drift on the taken line, but is **NOT** a financial return metric and cannot be labeled as Net CLV.

#### 2. Expected Return at Close ($\mathbb{E}_{\text{close}}[\text{Return}_i]$) via Full Settlement Expectation
For any bet taken at line $L_{\text{taken}}$, side $S_{\text{taken}} \in \{+1, -1\}$, and odds $\text{odds}_{\text{taken}}$, its true expected return evaluated under the closing market-implied goal difference distribution $P_{\text{close}}(D)$ is:
$$\mathbb{E}_{\text{close}}[\text{Return}_i] = \sum_{k=-6}^6 P_{\text{close}}(D = k) \cdot \text{getAHReturn}(k, L_{\text{taken}, i}, S_{\text{taken}, i}, \text{odds}_{\text{taken}, i})$$
where `getAHReturn` evaluates the exact payoff:
- Pushes ($k + L = 0$): $\text{Return} = 0.0$ (stake refunded).
- Half-wins / Half-losses: $+0.5 \cdot (\text{odds} - 1.0)$ and $-0.50$.
- Full-wins / Full-losses: $+(\text{odds} - 1.0)$ and $-1.0$.

#### 3. Net Economic CLV ($\text{Net-CLV}_i$)
$$\text{Net-CLV}_i = \mathbb{E}_{\text{close}}[\text{Return}_i] - c_{\text{trans}, i} - c_{\text{slip}, i}$$
where:
- $c_{\text{trans}, i}$ represents bookmaker transaction friction (margin, commission, exchange fees).
- $c_{\text{slip}, i}$ represents execution slippage and stake-limit penalties.
- On identical lines ($L_{\text{open}} = L_{\text{close}}$), for half-ball lines without pushes, $\text{Net-CLV}$ converges to $\ln(\text{odds}_{\text{taken}} / \text{odds}_{\text{fair\_close}}) - c_{\text{trans}}$.
- On moved lines ($\Delta L \neq 0$) or lines with push mass, **$\text{Net-CLV}_i$ derived from the discrete settlement expectation is the sole legally recognized execution metric**.

---

## 3. Inference Standards & Simulation-Based Power Analysis

### 3.1 Unit of Statistical Independence
Matches occurring on the same calendar date / game round within the same league share common environmental, scheduling, and market liquidity conditions.
- **Primary Clustering Unit:** Match-Day (`match_date`).
- **Standard Errors:** Cluster-robust standard errors clustered on `match_date` (and league-season as sensitivity).
- **Confidence Intervals:** 95% block-bootstrap confidence intervals ($N = 1.000$ resamples; block = weekly cohort).
- **Hypothesis Testing:** Diebold-Mariano test on paired differentials with Heteroskedasticity and Autocorrelation Consistent (HAC) covariance estimator.

### 3.2 Pre-Registered Hypothesis Family ($K = 8$) & Tail Directionality
To control Family-Wise Error Rate (FWER), the family of confirmatory hypotheses is strictly bounded. The denominator for Holm step-down adjustment is fixed at **$K = 8$**.

| ID | Domain | Test Type | Null Hypothesis $H_0$ | Alternative Hypothesis $H_1$ | Test Statistic & Significance Boundary |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **$H_1$** | Market Calibration | Two-Tailed | Closing market logit calibration slope is perfectly efficient: $\beta = 1.0$ | Systematic closing over/under-confidence: $\beta \neq 1.0$ | Wald $z$-test with date-clustered SE; critical $|z| > z_{1 - \alpha_j/2}$ |
| **$H_2$** | Market Inefficiency | Two-Tailed | Opening market has zero favorite-longshot bias across AH spread buckets: $\Delta \beta = 0$ | Systematic bias in specific line tiers: $\Delta \beta \neq 0$ | Wald $z$-test with date-clustered SE; critical $|z| > z_{1 - \alpha_j/2}$ |
| **$H_3$** | Model Predictive Alpha | One-Tailed | Fundamental Opta residual model does not beat opening market LogScore on $D$: $\mathbb{E}[\Delta \text{LogScore}] \ge 0$ | Fundamental model has higher predictive information on $D$: $\mathbb{E}[\Delta \text{LogScore}] < 0$ | Paired DM test with HAC SE; critical $z < -z_{1 - \alpha_j}$ |
| **$H_4$** | Model Predictive Alpha | One-Tailed | Fundamental Opta residual model does not beat opening market RPS on $D$: $\mathbb{E}[\Delta \text{RPS}] \ge 0$ | Fundamental model has lower ordinal error on $D$: $\mathbb{E}[\Delta \text{RPS}] < 0$ | Paired DM test with HAC SE; critical $z < -z_{1 - \alpha_j}$ |
| **$H_5$** | Model vs Close Alpha | One-Tailed | Fundamental Opta residual model does not beat closing market LogScore on $D$: $\mathbb{E}[\Delta \text{LogScore}_{\text{close}}] \ge 0$ | Fundamental model outperforms closing Pinnacle information: $\mathbb{E}[\Delta \text{LogScore}_{\text{close}}] < 0$ | Paired DM test with HAC SE; critical $z < -z_{1 - \alpha_j}$ |
| **$H_6$** | Execution Alpha (S2) | One-Tailed | Taking Best Available Open Price (Max) yields zero net CLV vs Pinnacle Close: $\mathbb{E}[\text{Net-CLV}_{S2}] \le 0$ | Line-shopping at opening captures positive net CLV: $\mathbb{E}[\text{Net-CLV}_{S2}] > 0$ | Clustered $t$-test / Block-Bootstrap; critical $t > t_{1 - \alpha_j}$ |
| **$H_7$** | Execution Alpha (S3) | One-Tailed | Taking Soft-Book (Bet365) Open Price yields zero net CLV vs Pinnacle Close: $\mathbb{E}[\text{Net-CLV}_{S3}] \le 0$ | Soft-book pricing latency provides positive net CLV: $\mathbb{E}[\text{Net-CLV}_{S3}] > 0$ | Clustered $t$-test / Block-Bootstrap; critical $t > t_{1 - \alpha_j}$ |
| **$H_8$** | Directional Alpha | One-Tailed | Information at $T_{\text{open}}$ cannot predict closing line direction: $\mathbb{E}[\text{Net-CLV}_{\text{move}}] \le 0$ | Early information predicts market movement direction yielding positive Net-CLV: $\mathbb{E}[\text{Net-CLV}_{\text{move}}] > 0$ | Clustered $t$-test / Block-Bootstrap; critical $t > t_{1 - \alpha_j}$ |

#### Multiple Testing Control Protocol:
1. Sort raw $p$-values in ascending order: $p_{(1)} \le p_{(2)} \le \dots \le p_{(8)}$.
2. At step $j \in \{1, \dots, 8\}$, evaluate hypothesis $H_{(j)}$:
   - If $H_{(j)}$ is Two-Tailed ($H_1, H_2$): adjusted threshold is $\alpha_j = \frac{\alpha}{K - j + 1}$. Reject if $p_{(j)} \le \alpha_j$.
   - If $H_{(j)}$ is One-Tailed ($H_3 - H_8$): evaluate one-sided $p_{(j)}$ against directional threshold $\alpha_j = \frac{\alpha}{K - j + 1}$. Reject if $p_{(j)} \le \alpha_j$ and effect direction matches $H_1$.
3. Proceed sequentially; halt at the first non-rejected hypothesis (Holm step-down).

### 3.3 Simulation-Based Statistical Power Protocol

#### Limitations of Analytical Approximations
Simple analytical design-effect formulas ($\text{VIF} = 1 + (\bar{m}-1)\hat{\rho}$) assume equal cluster sizes and homogeneous intra-cluster correlations, which do not hold across irregular football fixture schedules. Therefore, **analytical MDE formulas are treated strictly as initial heuristics and cannot be used to declare guaranteed 80% power**.

#### Mandatory Date-Clustered Simulation Protocol
Before confirmatory testing, statistical power must be empirically verified via block-simulation:
1. **Cluster Resampling:** Weekly match-date blocks are resampled with replacement, preserving exact scheduling density and cross-match correlation.
2. **Synthetic Effect Injection:** The pre-registered minimum economically meaningful effect size ($\delta_{\text{econ}}$) is added to the simulated distribution.
3. **Multi-Testing Execution:** For each simulation run ($M \ge 1.000$ iterations), all $K = 8$ hypotheses are tested simultaneously with the full Holm step-down procedure applied.
4. **Empirical Power Metric:** Power for hypothesis $H_k$ is the empirical fraction of simulation runs where $H_k$ is rejected at the Holm-adjusted threshold:
   $$\widehat{\text{Power}}(H_k) = \frac{1}{M} \sum_{m=1}^M \mathbf{1}_{\{p_{k, m} \le \alpha_{\text{Holm}, m}\}}$$

#### Pre-Registered Minimum Economically Meaningful Effect ($\delta_{\text{econ}}$)
- **Net CLV (Hypotheses $H_6, H_7, H_8$):** $\delta_{\text{econ}} = +0.0050 \quad (+0.50\% \text{ net CLV})$.
- **Ranked Probability Score (Hypothesis $H_4$):** $\delta_{\text{econ}} = 0.0020 \quad (\Delta \text{RPS} = -0.0020)$.
- **Discrete LogScore (Hypotheses $H_3, H_5$):** $\delta_{\text{econ}} = 0.0030 \quad (\Delta \text{LogScore} = -0.0030)$.

#### Power Classification Rule
- If $\widehat{\text{Power}}(H_k) \ge 80\%$, the test is classified as **`ADEQUATELY_POWERED`**.
- If $\widehat{\text{Power}}(H_k) < 80\%$, the test is classified as **`UNDERPOWERED`**.
- An `UNDERPOWERED` test cannot support a claim of edge, nor can a non-rejection be interpreted as definitive proof of zero edge.

---

## 4. Chronological Partitions & Auditable Historical Access Records

### 4.1 Truthful Partition Classification (No False "Virgin" Labels)
Seasons 2021/22 through 2025/26 were included in the exploratory walk-forward cohort of EPIC 72/73 (8,714 matches). Therefore, **labeling 2025/26 as "never-touched" or "virgin out-of-sample" is factually invalid and scientifically misleading**.

The dataset partitions are classified based on their **actual historical access records**:

```
2019/20               2022/23     2023/24       2024/25     2025/26        2026/27
[==== TRAIN WINDOW ============] [== EMBARGO ==] [== VAL ==] [== REPLICATION ==] [== PRISTINE HOLDOUT ==]
     4 seasons (~6,668 matches)     (14 days)    1 season       2 seasons           Strictly Locked
   Historical Model Development                 (~1,727 m)     (~3,489 matches)      0 bytes read/peeked
                                                Validation   Quasi-OOS Replication   SOLE PRISTINE HOLDOUT
```

1. **Historical Training Partition:** Seasons 2019/20 through 2022/23 ($n \approx 6.668$ matches). Used for base parameter estimation.
2. **Embargo Buffer:** 14 calendar days between training and validation.
3. **Validation Partition:** Season 2023/24 ($n \approx 1.727$ matches). Used for hyperparameter tuning, shrinkage weight selection, and bet selection threshold calibration.
4. **Quasi-Out-of-Sample Replication Partition:** Seasons 2024/25 and 2025/26 ($n \approx 3.489$ matches).
   - *Classification:* **`RETROSPECTIVE_REPLICATION_BLOCK`**.
   - *Rule:* This partition was observed in previous aggregate studies. It serves as a rigorous walk-forward replication block, but results on this block must be reported with the explicit caveat that it is not virgin out-of-sample data.
5. **Sole Pristine Out-of-Sample Holdout:** Season 2026/27 (`data/research/holdout_2026_2027/`).
   - *Classification:* **`PRISTINE_VIRGIN_HOLDOUT`**.
   - *Invariant:* Strictly **UNTOUCHED** (0 bytes read). Only unlocked if paper trading is formally authorized by Juragan and Claude.

### 4.2 Cross-Partition Deduplication
Deterministic match hashes ($\text{date} + \text{home\_team\_id} + \text{away\_team\_id}$) will be cross-checked across partitions. Any fixture appearing in multiple partitions due to rescheduled fixtures is isolated to its actual kickoff date.

---

## 5. Comprehensive 7-Tier Leakage Defense Battery

Before any model or execution finding is admitted to confirmatory testing, it must clear all seven automated safety barriers:

1. **Feature Timestamp Audit:** For 100% of rows, the maximum feature timestamp must precede the market snapshot timestamp:
   $$\max(t_{\text{feature}, i}) < T_{\text{open}, i}$$
2. **Rolling-Window Target Leakage:** All rolling form, xG, and defensive metrics must truncate strictly at match $t-1$. No in-progress match statistics or same-day concurrent match results may enter the feature calculation.
3. **Cross-Partition Duplicate Isolation:** Deterministic fixture hashing guarantees zero record overlap between Training, Validation, and Replication partitions.
4. **Team Identity Leakage Invariant:** Categorical team variables must not be target-encoded with seasonal point totals, final standings, or end-of-season outcomes.
5. **Hyperparameter Selection Isolation:** Shrinkage weights, ridge penalties, and EV thresholds are calibrated strictly on Training + Validation. The Replication partition is evaluated in a single forward pass without parameter adjustments.
6. **Shuffle-Label & Time-Shift Tests:**
   - Shuffling $D$ labels must collapse model performance to market baseline or worse.
   - Shifting feature vectors forward by $+1$ match-day ($t+1$) must substantially degrade predictive performance.
7. **Circuit Breaker on Anomalous Alpha:** Any LogScore improvement over the closing market exceeding **$0.0050$** triggers an automatic freeze and mandatory forensic audit for hidden lookahead before reporting.

---

## 6. Pre-Registered Decision Framework & Kill Criteria

To avoid premature termination from single-metric anomalies while strictly preventing post-hoc hypothesis expansion, we define a coherent, multi-dimensional decision matrix:

### 6.1 Classification of Outcomes
Every research milestone will be classified into one of four mutually exclusive states:
1. **Predictive Superiority Confirmed:** At least one of $\{H_3, H_4\}$ rejects $H_0$ under Holm step-down correction, with no contradictory degradation on the alternate scoring rule, AND simulated power $\ge 80\%$.
2. **Execution Alpha Confirmed:** At least one of $\{H_6, H_7, H_8\}$ yields $\text{Net-CLV} > 0$ with 95% date-clustered CI strictly excluding zero after transaction frictions, AND simulated power $\ge 80\%$.
3. **Inconclusive / Underpowered:** Empirical simulated power $< 80\%$ for $\delta_{\text{econ}}$. The test cannot support a Go decision, nor does it prove that no edge exists.
4. **Definitive Failure / No Edge:** The hypothesis is adequately powered ($\ge 80\%$), but the point estimate is non-positive or the CI crosses zero.

### 6.2 Terminal Kill Criteria (`NO_EDGE_FOUND`)
Predictive modeling research permanently concludes and pivots if **BOTH** of the following conditions are met:
1. **Predictive Alpha Failure:** Neither $H_3$ nor $H_4$ rejects the null after Holm step-down correction on the Replication partition; **AND**
2. **Execution Alpha Failure:** None of $\{H_6, H_7, H_8\}$ achieves $\text{Net-CLV} > 0$ with 95% date-clustered CI excluding zero.

*Mandated Action on Kill:* Deliver final forensic report, formally document `NO_EDGE_FOUND`, and pivot resources toward:
- (a) Automated line-shopping and latency execution tooling;
- (b) Data infrastructure and public verification ledger;
- (c) Immediate cessation of exploratory predictive model fitting.

### 6.3 Conditional Go Criteria (Prerequisite for Paper Trading Proposal)
A transition to paper trading design may **ONLY** be proposed if **ALL** of the following conditions are simultaneously satisfied:
1. **Statistically Significant Net CLV:** $\text{Net-CLV} > 0$ with 95% date-clustered CI strictly excluding zero on the Replication partition after exact settlement expectation and transaction friction.
2. **Multi-League Robustness:** Edge is confirmed with positive point estimates in at least two independent league cohorts.
3. **Leakage Battery Clearance:** 100% pass across all 7 automated leakage checks.
4. **De-Vigging Invariance:** Edge survives with positive point estimates across all three de-vigging models (Proportional, Shin, Power).
5. **Simulation-Based Power Adequacy:** Empirical simulated power $\widehat{\text{Power}} \ge 80\%$ under $\delta_{\text{econ}}$ on the effective sample size $n_{\text{effective}}$.
