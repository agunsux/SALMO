# EPIC 73A: Phase E — Paired Incremental CLV Analysis & Clustered Bootstrap (v2)

**Evaluation Timestamp:** 2026-11-18  
**Scope:** Paired Clustered Inference, 10,000-Resample Match-Date Clustered Bootstrap, and Economic Interpretability  
**Dataset:** Top-500 Ranked Opportunities across 8,714 Fixtures (916 Match Date Clusters)  

---

## 1. Clustered Bootstrap Methodology

To account for contemporaneous correlations across matches occurring on the same date (e.g. cross-league market-wide liquidity shocks, common line moves), statistical inference was conducted using a **10,000-iteration vectorized match-date clustered bootstrap**:

1. **Clustering Unit:** Unique match dates ($N_{\text{clusters}} = 916$).
2. **Resampling:** On each bootstrap iteration $b \in \{1, \dots, 10,000\}$, $N_{\text{clusters}}$ date clusters were drawn with replacement.
3. **Aggregation:** Total CLV contributions and selection counts for Model B ($M_1$) and Pure Opta ($M_2$) were summed across sampled clusters.
4. **Metric Definition:**
   $$\Delta \text{CLV}_b = \overline{\text{CLV}}_{M2, b} - \overline{\text{CLV}}_{M1, b}$$

---

## 2. Quantitative Results & Distribution Summary

| Metric | Empirical Value | Interpretation |
| :--- | :---: | :--- |
| **Observed Mean Delta ($\Delta \text{CLV}$)** | **-0.0094 pp** (-0.01 pp) | Pure Opta achieves virtually identical CLV to Model B |
| **Empirical Clustered Standard Error ($SE$)** | **0.3599 pp** (~0.36 pp) | True sample standard deviation of paired difference across 10,000 cluster resamples |
| **Z-statistic** | **-0.026** | $\Delta / SE = -0.0094 / 0.3599$ |
| **Two-Sided Empirical $p$-value** | **0.9792** | Proportion of resamples where $|\Delta_b| \ge |\Delta_{\text{obs}}|$ |
| **95% Clustered Confidence Interval** | **`[-0.7200 pp, +0.6848 pp]`** | 2.5th and 97.5th percentiles of bootstrap distribution |

---

## 3. Critical Methodological Governance: Interpretation of Non-Significance

### A. Non-Significance Is NOT Proof of Zero Effect
A frequent fallacy in quantitative empirical research is asserting that a high $p$-value ($p = 0.9792$) "proves" that Model B and Pure Opta have identical performance ($H_0: \Delta = 0$).
- **Formal Statistical Reality:** The data fail to reject the null hypothesis of no difference.
- **Span of Uncertainty:** The empirical 95% Confidence Interval is **`[-0.7200 pp, +0.6848 pp]`**. This interval is consistent with Model B being superior by up to $+0.72$ pp, or Pure Opta being superior by up to $+0.68$ pp.
- **Economic Significance:** In sports wagering markets, an incremental edge of $\pm 0.50$ pp to $\pm 0.70$ pp represents substantial economic value. Because the confidence interval encompasses effects of this magnitude, the current sample **cannot rule out economically meaningful differences** between the two models.

### B. Summary of Incremental Alpha Proof
To claim that Pure Opta provides verified incremental alpha over Model B, the research standard requires:
1. A statistically significant positive paired difference ($\Delta \text{CLV} > 0, p < 0.05$).
2. A 95% confidence interval strictly above zero ($CI_{\text{low}} > 0$).
3. Survival under multiple testing adjustment.

Pure Opta M2 fails all three criteria. Its incremental superiority remains **UNPROVEN**.
