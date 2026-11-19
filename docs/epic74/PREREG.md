# EPIC 74 — PRE-REGISTRATION PROTOCOL (PREREG)
## Market-Anchored Edge Discovery & Microstructure Execution Audit

**Protocol Version:** 1.1.0 (Statistically Revised Pre-Registration)  
**Registered Date:** 2026-11-19  
**Repository:** SALMO  
**Base Commit:** `6d776c5`  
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

Let $S = +1$ for Home, $-1$ for Away. The net effective score margin relative to the handicap is:
$$\Delta_{\text{net}} = S \cdot (D + \text{line})$$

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
Before Stage 1 runs, `test_ah_settlement_grid` must verify `getAHReturn` across all integer goal differences $D \in [-6, +6]$ for all standard lines from $-3.0$ to $+3.0$ in steps of $0.25$ (25 lines $\times$ 13 goal differences $\times$ 2 sides = 650 cases).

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
   - For CLV execution analysis (EPIC 74C):
     - **Same-Line Cohort:** Restricted to fixtures where $L_{\text{open}} = L_{\text{close}}$ ($62.83\%$ of matches).
     - **Line-Adjusted CLV:** On fixtures where $L_{\text{open}} \neq L_{\text{close}}$ ($37.17\%$ of matches), the opening line is re-priced against closing probabilities derived from the closing market-implied $D$-distribution. Both same-line and line-adjusted CLV must be reported side by side.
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

### 2.2 Secondary Metric: Closing Line Value (CLV)
For execution scenarios on identical handicap lines:
$$\text{CLV}_i = \ln\left( \frac{\text{odds}_{\text{taken}, i}}{\text{odds}_{\text{fair\_close}, i}} \right)$$
where $\text{odds}_{\text{fair\_close}}$ is de-vigged using the primary Shin method.

When lines move ($\Delta L \neq 0$):
$$\text{CLV}_{\text{adj}, i} = \ln\left( \frac{P_{\text{fair\_close}}( \text{cover } L_{\text{taken}} )}{P_{\text{implied\_taken}}( \text{cover } L_{\text{taken}} )} \right)$$
derived strictly from the market-implied $D$-distribution at closing.

---

## 3. Inference Standards, Clustering & Dimensional Power Analysis

### 3.1 Unit of Statistical Independence
Matches occurring on the same calendar date / game round within the same league share common environmental, scheduling, and market liquidity conditions.
- **Primary Clustering Unit:** Match-Day (`match_date`).
- **Standard Errors:** Cluster-robust standard errors clustered on `match_date` (and league-season as sensitivity).
- **Confidence Intervals:** 95% block-bootstrap confidence intervals ($N = 1.000$ resamples; block = weekly cohort).
- **Hypothesis Testing:** Diebold-Mariano test on paired differentials with Heteroskedasticity and Autocorrelation Consistent (HAC) covariance estimator.

### 3.2 Pre-Registered Hypothesis Family ($K = 8$)
To control Family-Wise Error Rate (FWER), the family of confirmatory hypotheses is strictly bounded. The denominator for Holm step-down adjustment is fixed at **$K = 8$**.

| ID | Domain | Null Hypothesis $H_0$ | Alternative Hypothesis $H_1$ | Test Statistic |
| :--- | :--- | :--- | :--- | :--- |
| **$H_1$** | Market Calibration | Closing market logit calibration slope is perfectly efficient: $\beta = 1.0$ | Systematic closing over/under-confidence: $\beta \neq 1.0$ | Wald $z$-test with date-clustered SE |
| **$H_2$** | Market Inefficiency | Opening market has zero favorite-longshot bias across AH spread buckets: $\Delta \beta = 0$ | Systematic bias in specific line tiers ($|L| \le 0.25$ vs $|L| \ge 1.25$): $\Delta \beta \neq 0$ | Wald $z$-test with date-clustered SE |
| **$H_3$** | Model Predictive Alpha | Fundamental Opta residual model does not beat opening market LogScore on $D$: $\mathbb{E}[\Delta \text{LogScore}] \ge 0$ | Fundamental model has higher predictive information on $D$: $\mathbb{E}[\Delta \text{LogScore}] < 0$ | Paired DM test with HAC SE (one-tailed) |
| **$H_4$** | Model Predictive Alpha | Fundamental Opta residual model does not beat opening market RPS on $D$: $\mathbb{E}[\Delta \text{RPS}] \ge 0$ | Fundamental model has lower ordinal error on $D$: $\mathbb{E}[\Delta \text{RPS}] < 0$ | Paired DM test with HAC SE (one-tailed) |
| **$H_5$** | Model vs Close Alpha | Fundamental Opta residual model does not beat closing market LogScore on $D$: $\mathbb{E}[\Delta \text{LogScore}_{\text{close}}] \ge 0$ | Fundamental model outperforms closing Pinnacle information: $\mathbb{E}[\Delta \text{LogScore}_{\text{close}}] < 0$ | Paired DM test with HAC SE (one-tailed) |
| **$H_6$** | Execution Alpha (S2) | Taking Best Available Open Price (Max) yields zero net CLV vs Pinnacle Close: $\mathbb{E}[\text{CLV}_{S2}] \le 0$ | Line-shopping at opening captures positive net CLV: $\mathbb{E}[\text{CLV}_{S2}] > 0$ | Clustered $t$-test / Block-Bootstrap (one-tailed) |
| **$H_7$** | Execution Alpha (S3) | Taking Soft-Book (Bet365) Open Price yields zero net CLV vs Pinnacle Close: $\mathbb{E}[\text{CLV}_{S3}] \le 0$ | Soft-book pricing latency provides positive net CLV: $\mathbb{E}[\text{CLV}_{S3}] > 0$ | Clustered $t$-test / Block-Bootstrap (one-tailed) |
| **$H_8$** | Directional Alpha | Information at $T_{\text{open}}$ cannot predict closing line direction: $\mathbb{E}[\text{CLV}_{\text{move}}] \le 0$ | Early information predicts market movement direction yielding positive CLV: $\mathbb{E}[\text{CLV}_{\text{move}}] > 0$ | Clustered $t$-test / Block-Bootstrap (one-tailed) |

*Multiple Testing Control:* Both raw $p$-values and adjusted $p$-values via the **Holm step-down procedure** will be reported. Any hypothesis not listed above is exploratory and cannot be used to justify a transition to live or paper operations.

### 3.3 Power Analysis & Minimum Detectable Effect (MDE) Specification

#### Dimensional Formulation
$\text{MDE}_{80\%}$ is an **effect size**, not a sample count. It represents the smallest true effect size that can be detected with $80\%$ statistical power ($\beta = 0.20$) at the two-tailed (or adjusted one-tailed) significance level $\alpha / K$:
$$\text{MDE}_{80\%} = (z_{1 - \alpha / (2K)} + z_{0.80}) \cdot \hat{\sigma}_{\Delta} \cdot \sqrt{\frac{1 + (\bar{m}_{\text{effective}} - 1)\hat{\rho}_{\text{date}}}{n_{\text{effective}}}}$$
where:
- $n_{\text{effective}}$ is the effective sample size accounting for pushes and half-ball settlements.
- $\hat{\sigma}_{\Delta} = \sqrt{\widehat{\text{Var}}(\Delta_i)}$ is the sample standard deviation of the paired differential.
- $\bar{m}_{\text{effective}}$ is the average effective observations per cluster (`match_date`).
- $\hat{\rho}_{\text{date}}$ is the intra-cluster correlation across match dates.
- For $\alpha = 0.05$ and $K = 8$: $z_{1 - \alpha/(2K)} \approx 2.734$, $z_{0.80} \approx 0.842$.

#### Pre-Registered Minimum Economically Meaningful Effect ($\delta_{\text{econ}}$)
Before observing results, the threshold for what constitutes an economically meaningful effect is formally locked:
1. **For Net CLV (Hypotheses $H_6, H_7, H_8$):**
   $$\delta_{\text{econ}} = +0.0050 \quad (+0.50\% \text{ net CLV})$$
   (An edge smaller than $0.50\%$ is consumed by execution slippage, latency, and bookmaker stake restrictions).
2. **For Ranked Probability Score (Hypothesis $H_4$):**
   $$\delta_{\text{econ}} = 0.0020 \quad (\Delta \text{RPS} = -0.0020)$$
3. **For Discrete LogScore (Hypotheses $H_3, H_5$):**
   $$\delta_{\text{econ}} = 0.0030 \quad (\Delta \text{LogScore} = -0.0030)$$

#### Mandatory Power Decision Rule
- If $\text{MDE}_{80\%} > \delta_{\text{econ}}$, the test is formally designated as **`UNDERPOWERED`**.
- An `UNDERPOWERED` test cannot be claimed as proof that no edge exists, nor can it support a claim of edge.
- If a test is underpowered, the report must state: *"The test had insufficient power to detect an economically meaningful effect of size $\delta_{\text{econ}}$ given the available $n_{\text{effective}}$ and clustering structure."*

---

## 4. Chronological Splits & Data Embargo

To eliminate all possibility of lookahead bias, temporal overlap, and data leakage, splits are strictly chronological:

```
2019/20               2022/23     2023/24       2024/25     2025/26        2026/27
[==== TRAIN WINDOW ============] [== EMBARGO ==] [== VAL ==] [== TEST ==] [== HOLDOUT ==]
     4 seasons (~6,668 matches)     (14 days)    2 seasons    1 season      Strictly Locked
                                                (~3,476 m)   (~1,740 m)     (0 bytes read)
```

1. **Train Window:** Seasons 2019/20 through 2022/23 ($n \approx 6.668$ matches).
2. **Embargo Gap:** 14-day chronological buffer between training and validation to prevent rolling feature / schedule overlap leakage.
3. **Validation Window:** Seasons 2023/24 through 2024/25 ($n \approx 3.476$ matches). Used exclusively for hyperparameter tuning, shrinkage weight selection, and bet-selection threshold freezing.
4. **Never-Touched Test Window:** Season 2025/26 ($n \approx 1.740$ matches). Sealed until hyperparameters and thresholds are committed.
5. **Holdout Window:** Season 2026/27. Completely excluded and preserved in cold storage.

---

## 5. Mandatory Leakage Defense Battery

Before any model or execution finding is presented in Stage 1 or Stage 2, it must pass all four automated safety barriers:

1. **Shuffle-Label Test:** Target labels $D$ are randomly permuted. The model's score must completely collapse to market-level or worse. Any residual predictive power indicates feature or target leakage.
2. **Time-Shift Test:** All feature vectors are shifted forward by $+1$ match-day ($t + 1$). The model's performance must substantially degrade.
3. **Feature Timestamp Audit:** For 100% of rows, the maximum feature timestamp must be strictly prior to the market snapshot timestamp:
   $$\max(t_{\text{feature}}) < t_{\text{snapshot}}$$
4. **Circuit Breaker on Anomalous Edge:** Any LogScore improvement over the closing market exceeding **$0.0050$** triggers an automatic freeze and mandatory forensic audit for hidden lookahead before reporting.

---

## 6. Pre-Registered Kill & Go Criteria

The final decision gates for the research initiative are fixed ex-ante:

### 6.1 Terminal Kill / No-Go Criteria
The project permanently terminates research on predictive modeling and enters formal pivot if **EITHER** of the following conditions is met:
1. **Predictive Alpha Failure (EPIC 74B):**
   The 95% date-clustered confidence interval of paired score differences ($\Delta \text{LogScore}$ or $\Delta \text{RPS}$) between the fundamental model and the opening market includes zero after Holm step-down correction.
2. **Execution Alpha Failure (EPIC 74C):**
   The 95% date-clustered confidence interval for net CLV in the most realistic execution scenario (Scenario S3: Soft-book open vs Pinnacle close) includes zero or is negative after accounting for transaction costs and line movement.

*Mandated Action on Kill:* Deliver final forensic report, formally document `NO_EDGE_FOUND`, and pivot resources toward:
- (a) Automated line-shopping and latency execution tooling;
- (b) Data infrastructure and public verification ledger;
- (c) Immediate cessation of exploratory predictive model fitting.

### 6.2 Conditional Go Criteria (Prerequisite for Paper Trading Proposal)
A transition to paper trading design may **ONLY** be proposed if **ALL** of the following conditions are simultaneously satisfied:
1. **Statistically Significant Net CLV:** Net CLV $> 0$ with 95% date-clustered CI strictly excluding zero on both the Validation window and the never-touched Test window.
2. **Multi-League Robustness:** Edge is confirmed with positive point estimates in at least two independent league cohorts (e.g., Premier League and La Liga).
3. **Leakage Battery Clearance:** 100% pass across all 4 automated leakage checks.
4. **De-Vigging Invariance:** Edge survives with positive point estimates across all three de-vigging models (Proportional, Shin, Power).
5. **Statistical Power Adequacy:** $\text{MDE}_{80\%} \le \delta_{\text{econ}}$ on the effective sample size $n_{\text{effective}}$, guaranteeing $\ge 80\%$ statistical power to detect the pre-registered minimum economically meaningful effect.
