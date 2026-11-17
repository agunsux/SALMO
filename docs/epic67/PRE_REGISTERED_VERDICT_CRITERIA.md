# SALMO — EPIC 67: PRE-REGISTERED QUANTITATIVE VERDICT CRITERIA

**Document ID:** `SALMO-SPEC-EPIC67-VERDICT-CRITERIA-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67/measurement-correction`  
**Governance Hierarchy:** Juragan (Product Owner) → Claude (Review) → Antigravity (Execution)  
**Status:** **IMMUTABLE PRE-REGISTRATION SPECIFICATION (FROZEN BEFORE RERUN 67B)**

---

## 1. PURPOSE & SCIENTIFIC PRINCIPLES

Per Claude's governance review, all quantitative decision boundaries must be **pre-registered numerically** before executing the backtest rerun (EPIC 67B). This prevents post-hoc threshold adjustment, p-hacking, and confirmation bias.

Once frozen and committed in Git, these thresholds cannot be modified based on backtest outcomes.

---

## 2. METRIC FORMULATIONS & PROTOCOLS

### 2.1 Out-of-Sample Cohorts
1. **Primary Benchmark Cohort (`var_era: True`):** Fixtures played under active VAR governance across the Big 5 leagues (ENG: 2019/20+, ESP: 2018/19+, FRA: 2018/19+, ITA: 2017/18+, DEU: 2017/18+).
2. **Secondary Comprehensive Cohort (`all_seasons`):** All 17,352 fixtures spanning 11 seasons (2015/16 through 2025/26).

### 2.2 Bootstrap Confidence Intervals
All ROI and CLV metrics must report 95% two-tailed confidence intervals calculated via **non-parametric block bootstrapping ($B = 10,000$ resamples)** at match-day cluster level:
$$\text{CI}_{95\%} = [\text{Percentile}_{2.5\%}, \text{Percentile}_{97.5\%}]$$

### 2.3 Line-Aware Closing Line Value (CLV)
When the Pinnacle closing line differs from the opening line (e.g. AH -0.5 moved to AH -0.75):
1. Convert closing line and closing decimal odds to no-vig closing implied probability $P_{\text{novig,close}}$.
2. Adjust for goal-line displacement using empirical European football sensitivity:
   $$\Delta P_{\text{line}} = (L_{\text{close}} - L_{\text{open}}) \times 0.26$$
   $$P_{\text{novig,close,adjusted}} = \text{clamp}(P_{\text{novig,close}} + \Delta P_{\text{line}}, 0.01, 0.99)$$
3. Unified Line-Aware CLV is defined as:
   $$\text{CLV}_{\text{unified}} = \left(\frac{P_{\text{model}}}{P_{\text{novig,close,adjusted}}} - 1\right) \times 100\% \quad \text{or} \quad \left(O_{\text{open}} \cdot P_{\text{novig,close,adjusted}} - 1\right) \times 100\%$$
4. Denominator: strictly fixtures where Pinnacle closing line and odds exist ($N_{\text{closing}} \approx 5,563$).

### 2.4 Multi-Outcome Brier & Ranked Probability Score (RPS) for Asian Handicap
Because Asian Handicap includes pushes and quarter-line half-wins/half-losses, binary Brier is ill-defined on whole/quarter lines.
We define the **5-Outcome Ranked Probability Score (RPS)** across ordered outcome states:
$$\Omega = \{\text{LOSS}, \text{HALF\_LOSS}, \text{PUSH}, \text{HALF\_WIN}, \text{WIN}\}$$
$$\text{RPS} = \frac{1}{K - 1} \sum_{i=1}^{K-1} \left( \sum_{j=1}^i p_j - \sum_{j=1}^i e_j \right)^2$$
Where $K = 5$, $p_j$ is model predicted probability for outcome $j$, and $e_j \in \{0, 1\}$ is empirical indicator for outcome $j$.
- Lower RPS represents superior probability calibration.
- Must be benchmarked against the Market Devigged Opening RPS.

---

## 3. IMMUTABLE DECISION THRESHOLDS (PRE-REGISTERED)

To eliminate ambiguity, the verdict of EPIC 67B/67C is deterministically mapped to the four categories below, evaluated strictly on the **Primary Benchmark Cohort (`var_era: True`)**:

```
+---------------------------------------------------------------------------------------------------------+
|                                    PRE-REGISTERED VERDICT MATRIX                                        |
+------------------------------+--------------------+---------------------+--------------------+----------+
| VERDICT CATEGORY             | QUALIFIED SAMPLE   | LINE-AWARE CLV      | FLAT ROI (1.0u)    | BRIER/RPS|
+------------------------------+--------------------+---------------------+--------------------+----------+
| VALIDATED FOR PAPER TRADING  | N >= 200 bets      | Mean CLV > +1.50%   | Flat ROI > +2.0%   | RPS_model|
|                              |                    | 95% CI Lower > 0.0% | 95% CI Lower > 0.0%| < RPS_mkt|
+------------------------------+--------------------+---------------------+--------------------+----------+
| PROMISING                    | N >= 150 bets      | Mean CLV > 0.00%    | Flat ROI >= -1.0%  | RPS_model|
|                              |                    | (p < 0.10)          | (Within vig spread)| <= RPS_mkt
+------------------------------+--------------------+---------------------+--------------------+----------+
| INCONCLUSIVE                 | N < 150 bets OR confidence intervals span both +2% and -2%              |
|                              | with insufficient statistical power to distinguish from noise.           |
+------------------------------+--------------------+---------------------+--------------------+----------+
| REJECTED                     | Any of the following conditions met:                                    |
|                              | 1. Mean Line-Aware CLV <= 0.00% with p < 0.05                           |
|                              | 2. Flat ROI <= -2.50% (fails to beat standard bookmaker vig)            |
|                              | 3. RPS_model > RPS_market (worse than market consensus)                 |
+------------------------------+--------------------+---------------------+--------------------+----------+
```

---

## 4. HONEST SCIENTIFIC EXPECTATION

Prior to running 67B, we establish the honest probabilistic expectation:
1. **Over/Under 2.5 Dominance:** OU 2.5 bets comprise **69.3% (6,490 out of 9,365)** of all candidate wagers, incurring **-384.15 units**. OU 2.5 lines have zero push probability ($P_{\text{push}} = 0$) and zero quarter-line splitting. They are **100% mathematically unaffected** by the AH EV and settlement bugs.
2. **Mathematical Upper Bound on AH Correction:** Even if the corrected AH engine were to elevate Asian Handicap from -133.52 units to exactly $0.00$ units (breakeven), the net portfolio ROI would remain negative:
   $$\text{ROI}_{\text{upper\_bound}} = \frac{-384.15}{9,365} \approx -4.10\%$$
3. **Invariance of CLV and Probability Metrics:** Brier scores, RPS, and Closing Line Value measure forecast probabilities against closing prices; they are mathematically invariant to wager settlement formulas.
4. **Primary Value of EPIC 67:** The core value of EPIC 67 is not an expectation of rescuing SALMO v1.2, but **guaranteeing that the measurement tools, settlement logic, and EV equations are 100% bug-free** before designing the next-generation market-prior residual model.
