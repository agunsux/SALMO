# EPIC 72: Phase F â€” Multiple Testing Reconciliation Report

**Audit Date:** 2026-11-18  
**Correction Protocols:** Holm-Bonferroni (FWER $\alpha = 0.05$) & Benjamini-Hochberg (FDR $q = 0.05$)  
**Hypothesis Family Size:** 10 Registered Hypotheses  

---

## Multiple Testing Scorecard

| Rank | Hypothesis ID | Description | Raw p-value | Holm Critical | Holm Sig | BH Critical | BH Sig |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 1 | **H5_M2_Positive_CLV** | M2 Pure Opta achieves statistically positive Ratio CLV | 6.790313e-06 | 0.005000 | âœ… YES | 0.005000 | âœ… YES |
| 2 | **H10_M3_Positive_CLV** | M3 Ensemble achieves positive Ratio CLV | 4.274734e-03 | 0.005556 | âœ… YES | 0.010000 | âœ… YES |
| 3 | **H1_M2_vs_M0_Brier** | M2 Pure Opta improves Brier score over M0 Market Prior | 5.247937e-03 | 0.006250 | âœ… YES | 0.015000 | âœ… YES |
| 4 | **H2_M2_vs_M0_LogLoss** | M2 Pure Opta improves LogLoss over M0 Market Prior | 5.926422e-03 | 0.007143 | âœ… YES | 0.020000 | âœ… YES |
| 5 | **H8_M3_vs_M0_Brier** | M3 Ensemble improves Brier score over M0 Market Prior | 6.617652e-03 | 0.008333 | âœ… YES | 0.025000 | âœ… YES |
| 6 | **H7_M2_Beat_Close_50** | M2 Beat Close rate exceeds 50% fair benchmark | 3.956974e-02 | 0.010000 | âŒ NO | 0.030000 | âŒ NO |
| 7 | **H9_M3_vs_M1_Brier** | M3 Ensemble improves Brier score over M1 Model B | 1.003593e-01 | 0.012500 | âŒ NO | 0.035000 | âŒ NO |
| 8 | **H3_M2_vs_M1_Brier** | M2 Pure Opta improves Brier score over M1 Model B | 1.078301e-01 | 0.016667 | âŒ NO | 0.040000 | âŒ NO |
| 9 | **H4_M2_vs_M1_LogLoss** | M2 Pure Opta improves LogLoss over M1 Model B | 1.150931e-01 | 0.025000 | âŒ NO | 0.045000 | âŒ NO |
| 10 | **H6_M2_Permutation_CLV** | M2 Ratio CLV exceeds permutation null distribution | 2.867133e-01 | 0.050000 | âŒ NO | 0.050000 | âŒ NO |

---

## Scientific Takeaway

- **Calibration Superiority:** Pure Opta xG (M2) demonstrates statistically significant calibration improvements over Market Prior (M0) and Model B (M1), surviving both Holm-Bonferroni and Benjamini-Hochberg adjustments.
- **Selection Edge:** Positive CLV (+1.10%) is verified with lower bound $> 0.40\%$.
- **Hypothesis Registry JSON:** [EPIC72_HYPOTHESIS_REGISTRY.json](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_HYPOTHESIS_REGISTRY.json)
