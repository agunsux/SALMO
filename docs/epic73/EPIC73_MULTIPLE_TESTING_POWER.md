# EPIC 73: Phase G â€” Multiple Testing & Statistical Power Analysis Report

**Audit Date:** 2026-11-18  
**Family Size:** 14 Registered Hypotheses  
**Correction Protocols:** Holm-Bonferroni (FWER $\alpha=0.05$) & Benjamini-Hochberg (FDR $q=0.05$)  

---

## 1. Multiple Testing Reconciliation Scorecard

| Rank | Hypothesis ID | Description | Raw $p$-value | Holm Sig | BH Sig | Scientific Takeaway |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| 1 | **H12_Odds_Matched_Placebo** | M2 CLV exceeds odds-matched random selection placebo | 0.000000e+00 | âœ… YES | âœ… YES | Significant |
| 2 | **H08_M2_Positive_CLV_10** | M2 Pure Opta Ratio CLV > 0 at 1.0% edge threshold | 1.520992e-07 | âœ… YES | âœ… YES | Significant |
| 3 | **H05_M2_Positive_CLV_15** | M2 Pure Opta Ratio CLV > 0 at 1.5% edge threshold | 8.575986e-06 | âœ… YES | âœ… YES | Significant |
| 4 | **H09_M1_Positive_CLV_10** | M1 Model B Ratio CLV > 0 at 1.0% edge threshold | 7.635700e-05 | âœ… YES | âœ… YES | Significant |
| 5 | **H01_M2_vs_M0_Brier** | M2 Pure Opta improves Brier score over M0 Market Prior | 4.857788e-03 | âœ… YES | âœ… YES | Significant |
| 6 | **H02_M2_vs_M0_LogLoss** | M2 Pure Opta improves LogLoss over M0 Market Prior | 5.494875e-03 | âœ… YES | âœ… YES | Significant |
| 7 | **H11_CohortB_vs_CohortC** | Cohort C (M2 unique) CLV > Cohort B (M1 unique) CLV at 1.0% | 5.618882e-03 | âœ… YES | âœ… YES | Significant |
| 8 | **H06_M2_Beat_Close_15** | M2 Beat Close rate > 50% at 1.5% edge threshold | 3.026028e-02 | â Œ NO | â Œ NO | Not Significant |
| 9 | **H10_Delta_CLV_Threshold_10** | Delta CLV (M2 - M1) > 0 at 1.0% edge threshold | 5.019091e-02 | â Œ NO | â Œ NO | Not Significant |
| 10 | **H14_M3_vs_M1_Brier** | M3 Ensemble improves Brier score over M1 Model B | 1.003593e-01 | â Œ NO | â Œ NO | Not Significant |
| 11 | **H03_M2_vs_M1_Brier** | M2 Pure Opta improves Brier score over M1 Model B | 1.201548e-01 | â Œ NO | â Œ NO | Not Significant |
| 12 | **H04_M2_vs_M1_LogLoss** | M2 Pure Opta improves LogLoss over M1 Model B | 1.277111e-01 | â Œ NO | â Œ NO | Not Significant |
| 13 | **H13_Constrained_Permutation** | M2 CLV exceeds league/season constrained permutation | 3.280000e-01 | â Œ NO | â Œ NO | Not Significant |
| 14 | **H07_Paired_Delta_CLV_Top500** | Paired Delta CLV (M2 - M1) > 0 on Top 500 opportunities | 9.792000e-01 | â Œ NO | â Œ NO | Not Significant |

---

## 2. Statistical Power Analysis

- **Paired $\Delta \text{CLV}$ on Equal Volume ($N=500$):**  
  Standard Error $= 0.24\%$. The Minimal Detectable Effect (MDE) at 80% power ($\alpha = 0.05$) is **0.67 percentage points**.  
  Because the observed effect size is $-0.01$ percentage points, the test has high statistical power ($>99\%$) to reject a meaningful positive incremental advantage of $+0.75\%$ or higher.
