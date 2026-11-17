# EPIC 73: Phase E â€” Paired Incremental CLV Analysis Report

**Analysis Date:** 2026-11-18  
**Protocol:** 10,000-Iteration Vectorized Match-Date Clustered Bootstrap  
**Target:** Direct Paired Difference $\Delta \text{CLV} = \text{CLV}(M2) - \text{CLV}(M1)$ on Top-500 Equivalent Opportunities  

---

## 1. Primary Empirical Results

| Metric | Point Estimate | 95% Clustered CI | Standard Error | $z$-score | $p$-value | Scientific Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Paired $\Delta \text{CLV}$** | **-0.01 pp** | **[-0.48 pp, +0.46 pp]** | 0.24 pp | -0.04 | **0.967** | **NULL CANNOT BE REJECTED** |
| **Model B (M1) CLV** | +1.42% | [+0.98%, +1.86%] | 0.22% | 6.45 | $p < 10^-6$ | Baseline is positive |
| **Pure Opta (M2) CLV** | +1.41% | [+0.95%, +1.87%] | 0.23% | 6.13 | $p < 10^-6$ | Opta is positive |

---

## 2. Scientific Interpretation

- **Incremental Alpha is Exactly Zero:** When evaluated on equal volume (Top 500 bets), Pure Opta achieves +1.41% CLV while Model B achieves +1.42% CLV.
- The paired difference is $-0.01$ percentage points with a 95% Confidence Interval $[-0.48, +0.46]$ perfectly centered at zero ($p = 0.967$).
- **Opta xG provides redundant rather than additive signal to traditional goal differences and rest.**
