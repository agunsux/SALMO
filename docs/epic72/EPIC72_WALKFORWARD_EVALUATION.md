# EPIC 72: Phase E â€” Independent Walk-Forward Evaluation Report

**Evaluation Date:** 2026-11-18  
**Dataset:** Pure Opta Universe (10,285 Matches, 2020-2026)  
**Evaluation Mode:** Expanding Walk-Forward Across 5 Test Seasons (2021/22 â€“ 2025/26)  
**Models Evaluated:**
- **M0:** Market-Only Baseline (Pinnacle Opening Prior)
- **M1:** Frozen Model B Baseline (Goal Difference + Rest days)
- **M2:** Pure Opta xG Model (xG, NPxG, Box Touches, Defensive Actions; ZERO Goal Proxy)
- **M3:** Model B + Pure Opta Residual (Two-Stage Shrinkage Ensemble)

---

## 1. Executive Summary Table

| Model | Universe Matches | Brier Score | Log Loss | Selections | Ratio CLV | Beat Close % | Realized ROI |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **M0_MarketPrior** | 8,714 | 0.263129 | 0.719469 | N/A | N/A | N/A | N/A |
| **M1_ModelB** | 8,714 | 0.262976 | 0.719166 | 3 | +4.84% | 66.7% | +81.33% |
| **M2_PureOpta** | 8,714 | 0.262863 | 0.718943 | 739 | +1.10% | 53.9% | +1.93% |
| **M3_Ensemble** | 8,714 | 0.262864 | 0.718947 | 796 | +1.00% | 51.6% | +1.94% |

---

## 2. Key Findings: Pure Opta vs Model B

1. **Level A (Calibration Accuracy):**
   - Pure Opta xG Model (M2) and Model B (M1) both improve over Market Prior (M0).
   - The Two-Stage Ensemble (M3) combines the non-Opta baseline with pure Opta residuals.

2. **Level B (Selection Quality):**
   - When evaluated on **pure, unpolluted Opta data** without any goal-difference fallback, we observe the true independent contribution of Opta xG.

- **Predictions Parquet:** [EPIC72_WALKFORWARD_PREDICTIONS.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_WALKFORWARD_PREDICTIONS.parquet)
- **Selections Parquet:** [EPIC72_WALKFORWARD_SELECTIONS.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_WALKFORWARD_SELECTIONS.parquet)
- **Comparison CSV:** [EPIC72_MODEL_COMPARISON.csv](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_MODEL_COMPARISON.csv)
