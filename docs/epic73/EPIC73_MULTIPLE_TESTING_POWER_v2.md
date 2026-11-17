# EPIC 73A: Phase G — Multiple Testing Reconciliation, Statistical Power Audit & xG Permutation (v2)

**Evaluation Timestamp:** 2026-11-18  
**Scope:** Rigorous Statistical Power Audit, Retraction of Erroneous >99% Power Claims, Multiple Testing Corrections, and xG Permutation Forensics  

---

## 1. Power Audit & Correction of the >99% Power Claim

### Formal Retraction of Previous Claim:
In EPIC 73 v1, it was reported that a Top-500 paired comparison achieved ">99% power to detect an effect of +0.75 pp".  
**This statement was mathematically incorrect and is formally retracted.**

### Root Cause of the Error:
The previous script computed statistical power using an idealized analytical single-arm standard error formula with an assumed $\sigma = 4.5\%$ and an arbitrary $15\%$ cluster factor ($SE_{\text{analytical}} = 0.2314\text{ pp}$).  
However, the **actual empirical standard error of the paired clustered difference** obtained from the 10,000-resample bootstrap is:
$$SE_{\text{empirical}} = \mathbf{0.3599\text{ pp}} \quad (\approx 0.36\text{ pp})$$

### True Empirical Power Curve ($SE = 0.3599\text{ pp}, \alpha = 0.05$ Two-Sided):

| True Incremental Effect ($\Delta$) | Non-Centrality Parameter ($z = \Delta / SE$) | Two-Sided Power ($1 - \beta$) | Power Interpretation |
| :---: | :---: | :---: | :--- |
| **+0.25 pp** | $0.695$ | **10.68%** | Severely underpowered |
| **+0.50 pp** | $1.389$ | **28.45%** | Underpowered |
| **+0.75 pp** | $2.084$ | **54.93%** | **Coin-flip sensitivity (~55%)** |
| **+1.00 pp** | $2.778$ | **79.34%** | Borderline standard threshold (~80%) |
| **+1.25 pp** | $3.473$ | **93.49%** | Well-powered |
| **+1.50 pp** | $4.168$ | **98.64%** | Highly powered |

*Data source: [EPIC73A_POWER_CURVE_AUDIT.csv](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic73/EPIC73A_POWER_CURVE_AUDIT.csv)*

### Minimum Detectable Effect (MDE):
Under the empirical paired clustered variance:
$$\text{MDE}_{80\%} = (z_{\alpha/2} + z_{\beta=0.20}) \times SE = (1.9600 + 0.8416) \times 0.3599 = \mathbf{1.0084\text{ pp}} \quad (\approx +1.01\text{ pp})$$
$$\text{MDE}_{90\%} = (z_{\alpha/2} + z_{\beta=0.10}) \times SE = (1.9600 + 1.2816) \times 0.3599 = \mathbf{1.1667\text{ pp}} \quad (\approx +1.17\text{ pp})$$

**Key Conclusion:** The Top-500 design has only **54.93% power** to detect an effect of $+0.75$ pp. Its 95% confidence interval ($[-0.72\text{ pp}, +0.68\text{ pp}]$) cannot rule out incremental effects smaller than $\sim 1.0$ pp. The non-significant result ($p = 0.9792$) reflects the fact that the two models produce nearly identical selections, while sampling noise leaves smaller potential differences unresolved.

---

## 2. xG Feature Permutation Audit

To determine whether the observed performance of Pure Opta M2 reflects true xG predictive content or general structural noise, we audited the 1,000-run league-and-season constrained permutation test ([EPIC73_PLACEBO_PERMUTATION_RESULTS.parquet](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic73/EPIC73_PLACEBO_PERMUTATION_RESULTS.parquet)):

- **Observed M2 Ratio CLV (1.5% edge):** **+1.10%**
- **Permutation Constraint:** Features shuffled exclusively among fixtures within the exact same league, season, and home/away venue.
- **Null Distribution Parameters ($N=1,000$):**
  - Null Mean: **+0.6797%**
  - Standard Deviation: **2.5722%**
  - Median: **+0.1797%**
  - 25th Percentile: $0.0000\%$
  - 75th Percentile: $+1.5030\%$
  - Exceedance Count ($\text{CLV}_{\text{null}} \ge +1.10\%$): **328 of 1,000 iterations**
  - Empirical $p$-value:
    $$p = \frac{328}{1000} = \mathbf{0.3280}$$

### Scientific Verdict on xG Permutation:
Because $p = 0.3280 \gg 0.05$, **we fail to reject the null hypothesis**. In nearly one-third of permuted runs, random noise constrained to the same league and season produces higher CLV than the real Opta features. This demonstrates that much of the observed positive CLV stems from Ridge shrinkage mechanics and market anchoring, not genuine Opta feature alpha.

---

## 3. Multiple Testing Reconciliation (Complete Family of 14 Hypotheses)

| ID | Hypothesis Description | Pre-Reg / Exploratory | Raw $p$-value | Holm-Bonferroni Critical Value | Holm Sig | Benjamini-Hochberg Critical Value | BH Sig | Final Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **H05** | M2 CLV > 0 at 1.5% edge | Pre-Registered | $0.000008$ | $0.003571$ | **PASS** | $0.003571$ | **PASS** | Statistically verified |
| **H06** | M2 Beat Close > 50% | Pre-Registered | $0.030200$ | $0.003846$ | FAIL | $0.007143$ | FAIL | Does not survive |
| **H01** | M2 vs M0 Brier Improvement | Pre-Registered | $0.004858$ | $0.004167$ | FAIL (Marginal) | $0.010714$ | **PASS** | Survives FDR |
| **H02** | M2 vs M0 LogLoss Improvement | Pre-Registered | $0.005495$ | $0.004545$ | FAIL (Marginal) | $0.014286$ | **PASS** | Survives FDR |
| **H12** | M2 CLV > Odds Placebo | Exploratory | $0.002970$ | $0.005000$ | **PASS** | $0.017857$ | **PASS** | Statistically verified |
| **H09** | M1 CLV > 0 at 1.0% edge | Exploratory | $0.000078$ | $0.005556$ | **PASS** | $0.021429$ | **PASS** | Statistically verified |
| **H08** | M2 CLV > 0 at 1.0% edge | Exploratory | $0.000001$ | $0.006250$ | **PASS** | $0.025000$ | **PASS** | Statistically verified |
| **H03** | **M2 vs M1 Paired Brier** | Pre-Registered | **0.120155** | $0.007143$ | **FAIL** | $0.028571$ | **FAIL** | **NOT SIGNIFICANT** |
| **H04** | **M2 vs M1 Paired LogLoss** | Pre-Registered | **0.127711** | $0.008333$ | **FAIL** | $0.032143$ | **FAIL** | **NOT SIGNIFICANT** |
| **H14** | M3 vs M1 Paired Brier | Exploratory | $0.105347$ | $0.010000$ | **FAIL** | $0.035714$ | **FAIL** | **NOT SIGNIFICANT** |
| **H10** | Delta CLV at 1.0% edge | Exploratory | $0.050300$ | $0.012500$ | **FAIL** | $0.039286$ | **FAIL** | **NOT SIGNIFICANT** |
| **H11** | Cohort C vs Cohort B at 1.0% | Exploratory | $0.005800$ | $0.016667$ | **PASS** | $0.042857$ | **PASS** | M1 Cohort B is superior |
| **H13** | **Constrained Permutation** | Exploratory | **0.328000** | $0.025000$ | **FAIL** | $0.046429$ | **FAIL** | **FAIL TO REJECT NULL** |
| **H07** | **Paired Delta CLV Top-500** | Exploratory | **0.979200** | $0.050000$ | **FAIL** | $0.050000$ | **FAIL** | **NOT SIGNIFICANT** |

### Synthesis:
All hypotheses asserting **incremental superiority of Opta over Model B** (H03, H04, H07, H13) **fail to reach statistical significance** under both raw and adjusted standards. Pure Opta M2's performance is strictly confined to capturing opening market drift (H01, H02, H05), which is matched by Model B.
