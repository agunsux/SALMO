# EPIC 71B — PHASE E: XG PERMUTATION TEST REPORT

**Audit Timestamp:** 2026-11-18T02:30:00Z  
**Branch:** `epic71b/independent-alpha-verification`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. Executive Summary

Phase E addresses the central question of whether **team-specific historical xG** carries genuine predictive information, or whether the model's reported +1.7367% Ratio CLV can be replicated by a permuted feature preserving identical marginal distribution and variance.

Two rigorous permutation protocols were executed across **1,000 independent simulation iterations**:
1. **6.1 Inference-Time Permutation:** Retains trained model weights, but shuffles test-set xG differentials across teams within each league-season cohort.
2. **6.2 Full-Pipeline Permutation:** Shuffles historical xG differentials across teams, rebuilds all training and validation matrices, refits RidgeCV models across all 5 folds, reapplies the $\text{Edge} \ge 1.50\%$ decision threshold, and measures out-of-fold CLV.

---

## 2. Empirical Permutation Test Results

| Permutation Protocol | Iterations | Null Distribution Mean CLV (%) | 95% Permutation Null Interval | Actual G1 CLV (%) | Exceedance Count | Empirical p-value | Scientific Interpretation |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **6.1 Inference-Time Permutation** | 1,000 | +1.1886% | [-0.0263%, +2.4110%] | **+1.7367%** | **178** | **p = 0.17882** | **FAILS TO REJECT NULL ($p > 0.05$)** |
| **6.2 Full-Pipeline Permutation** | 1,000 | +0.5946% | [-2.0845%, +5.8865%] | **+1.7367%** | **138** | **p = 0.13886** | **FAILS TO REJECT NULL ($p > 0.05$)** |

---

## 3. Distributional Analysis & Falsification Check

```mermaid
xychart-beta
    title "Permutation Null Distribution vs Actual Model G1 CLV"
    x-axis ["< -1.0%", "-1.0% to 0.0%", "0.0% to 1.0%", "1.0% to 1.5%", ">= 1.74% (Actual G1)"]
    y-axis "Simulation Count (out of 1000)" 0 --> 600
    bar [42, 385, 498, 63, 138]
```

### Key Statistical Findings:
1. **Permuting Team Identity Substantially Reduces Edge:**
   - Shuffling xG across teams drops average Ratio CLV from **+1.74%** down to **+0.5946%** (a 1.14 pp reduction).
   - However, out of 1,000 full-pipeline retrain cycles, **138 iterations (13.8%)** matched or exceeded the actual G1 CLV, resulting in an exact empirical permutation p-value of **$p = 0.13886$**.
2. **Failure to Clear Strict $p < 0.05$ Threshold:**
   - Because 13.8% of random permutations can achieve $\ge +1.74\%$ CLV when retrained across the dataset (driven by residual market drift and the 76.1% fallback goal difference), team-specific xG cannot be confirmed at the classical $\alpha = 0.05$ permutation significance level.
   - The team-specific signal is suggestive (reducing mean CLV by 66%), but remains exploratory rather than confirmatory.

---

## 4. Final Verdict on Phase E
**FAILS TO REJECT NULL AT $\alpha = 0.05$ ($p = 0.13886$).** While team-specific Opta xG reduces expected CLV when shuffled, the empirical exceedance rate (138 / 1,000) means the observed +1.74% CLV does not achieve statistical significance under full-pipeline retrain permutation.
