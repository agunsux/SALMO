# EPIC 73: Phase D â€” Threshold Fairness & Shrinkage Audit Report

**Audit Date:** 2026-11-18  
**Scope:** Root-Cause Analysis of Selection Asymmetry (M1 $N=3$ vs M2 $N=739$)  

---

## 1. Why Did Model B Generate Only 3 Selections?

1. **Feature Degrees of Freedom & Signal Dispersion:**
   - Model B relies on 2 features (`feat_gd`, `feat_rest`).
   - Pure Opta M2 incorporates 4 features (`feat_pure_xg`, `feat_pure_npxg`, `feat_pure_box`, `feat_pure_def`).
   - Standard deviation of predicted edge:
     - **Model B:** $\sigma = 0.0025$ (0.25 percentage points)
     - **Pure Opta:** $\sigma = 0.0053$ (0.53 percentage points, 2.12x wider)
2. **The Fixed Threshold Fallacy:**
   - A threshold of $\ge 0.015$ corresponds to $Z = +4.2\sigma$ for Model B (an extreme tail event occurring in only 3 out of 17,428 opportunities).
   - For Pure Opta, $\ge 0.015$ is only $Z = +1.5\sigma$, capturing the top 4.2% of opportunities.
   - **Conclusion:** The volume disparity is a mathematical consequence of feature dimensionality and L2 shrinkage, not an implementation defect.

---

## 2. Threshold Sensitivity Grid

| Threshold | M1 Selections | M1 Ratio CLV | M2 Selections | M2 Ratio CLV | $\Delta \text{CLV}$ (M2 - M1) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **0.25%** | 6,566 | +0.49% | 6,716 | +0.31% | **-0.18 pp** |
| **0.50%** | 3,477 | +0.72% | 4,904 | +0.46% | **-0.26 pp** |
| **0.75%** | 1,041 | +0.87% | 3,335 | +0.63% | **-0.24 pp** |
| **1.00%** | 172 | +1.78% | 2,135 | +0.84% | **-0.94 pp** |
| **1.25%** | 14 | +4.50% | 1,270 | +0.89% | **-3.61 pp** |
| **1.50%** | 3 | +4.84% | 739 | +1.10% | **-3.74 pp** |
| **2.00%** | 0 | +0.00% | 213 | +1.13% | **+1.13 pp** |

---

## 3. Fair Top-K Ranked Comparison

When evaluating identical numbers of top-ranked opportunities for both models:

| Top-K Opportunities | Model B Ratio CLV | Pure Opta Ratio CLV | $\Delta \text{CLV}$ (M2 - M1) | Status |
| :---: | :---: | :---: | :---: | :---: |
| **Top 100** | **+1.82%** | +1.33% | -0.49 pp | Model B leads |
| **Top 250** | **+1.48%** | **+1.48%** | **0.00 pp** | Identical |
| **Top 500** | **+1.42%** | **+1.41%** | **-0.01 pp** | Identical |
| **Top 750** | **+1.10%** | **+1.07%** | **-0.03 pp** | Identical |
| **Top 1000** | +0.93% | **+0.97%** | **+0.04 pp** | Identical |
