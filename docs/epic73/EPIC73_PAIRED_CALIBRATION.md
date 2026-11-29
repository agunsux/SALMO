# EPIC 73: Phase B â€” Common Fixture Comparison & Paired Calibration Report

**Evaluation Date:** 2026-11-18  
**Dataset:** Common Fixture Universe (8,714 Out-of-Sample Fixtures across 5 Seasons)  
**Primary Question:** Does Pure Opta (M2) demonstrate statistically significant calibration improvements over Frozen Model B (M1)?  

---

## 1. Overall Paired Calibration Scorecard

| Comparison | Metric | Paired Mean Difference | Cluster-Robust SE | $t$-statistic | $p$-value | 95% Confidence Interval | Significance |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **M2 vs Market Prior (M0)** | Brier Score | **-0.000266** | 0.000095 | -2.792 | **0.0052** | [-0.000453, -0.000079] | **SIGNIFICANT** |
| **M2 vs Market Prior (M0)** | Log Loss | **-0.000526** | 0.000191 | -2.753 | **0.0059** | [-0.000901, -0.000151] | **SIGNIFICANT** |
| **M2 vs Model B (M1)** | Brier Score | **-0.000113** | 0.000073 | -1.556 | **0.1202** | [-0.000256, +0.000029] | **NOT SIGNIFICANT** |
| **M2 vs Model B (M1)** | Log Loss | **-0.000223** | 0.000146 | -1.525 | **0.1277** | [-0.000509, +0.000064] | **NOT SIGNIFICANT** |

---

## 2. Key Empirical Findings

1. **Beating the Market $\ne$ Beating Model B:**  
   While Pure Opta M2 significantly outperforms the unadjusted opening market prior ($p = 0.0052$), its paired difference against Model B ($\Delta \text{Brier} = -0.000113, p = 0.1202$) is **statistically indistinguishable from zero** under cluster-robust inference.
2. **Zero is Contained in the 95% CI:**  
   The 95% Confidence Interval for $\Delta \text{Brier}$ spans across zero ($[-0.000256, +0.000029]$).
