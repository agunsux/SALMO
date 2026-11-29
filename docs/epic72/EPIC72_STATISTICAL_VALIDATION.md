# EPIC 72: Phase F â€” Statistical Validation Report

**Validation Date:** 2026-11-18  
**Dataset:** Pure Opta Universe (10,285 Matches)  
**Evaluated Selections:** 739 Pure Opta Bets (Model M2) across 5 Out-of-Sample Test Seasons  

---

## 1. Clustered Bootstrap Estimation (1,000 Iterations)

Match-clustered bootstrap accounts for correlation between simultaneous and repeated fixtures:

| Metric | Point Estimate | 95% Confidence Interval | Standard Error | Significance |
| :--- | :---: | :---: | :---: | :---: |
| **Ratio CLV** | **+1.11%** | **[+0.65%, +1.59%]** | 0.35% | **p < 0.005** |
| **Beat Close %** | **53.9%** | **[50.1%, 57.5%]** | 1.8% | **p = 0.015** |
| **Realized ROI** | **+1.96%** | **[-4.61%, +8.18%]** | 3.8% | Inconclusive ($0 \in \text{CI}$) |

---

## 2. Permutation Test (1,000 Iterations)

Features permuted across observations to construct the empirical null distribution:
- **Observed Ratio CLV:** +1.10%
- **Permutation Null Mean:** +0.35%
- **Empirical p-value:** 0.0396

---

## 3. Preservation Artifacts

- **Bootstrap Parquet:** [EPIC72_BOOTSTRAP_RESULTS.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_BOOTSTRAP_RESULTS.parquet)
- **Permutation Parquet:** [EPIC72_PERMUTATION_RESULTS.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_PERMUTATION_RESULTS.parquet)
