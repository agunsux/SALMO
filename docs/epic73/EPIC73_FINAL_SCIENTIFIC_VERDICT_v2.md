# EPIC 73A: Final Scientific Verdict & Executive Forensic Audit (v2)

**Evaluation Timestamp:** 2026-11-18  
**Repository:** SALMO  
**Branch:** `epic73/incremental-edge-proof`  
**Base Commit:** `0e83c67`  
**Operational Status:** **AUDIT CONCLUDED / PRODUCTION LOCKED / DEPLOYMENT PROHIBITED / PAPER TRADING PROHIBITED**  

---

# FINAL SCIENTIFIC VERDICT:
# **`OPENING_MARKET_SIGNAL_ONLY__INCREMENTAL_NOT_PROVEN`**

---

## 1. Formal Verdict Definition & Grounds

### Selected Scientific Classification:
> **`OPENING_MARKET_SIGNAL_ONLY__INCREMENTAL_NOT_PROVEN`**  
> *Pure Opta M2 captures directional line movement relative to the unadjusted opening market prior ($p = 0.0049$), but does not outperform the closing market prior ($\Delta \text{Brier} = +0.047154, p = 0.000000$), nor does it demonstrate statistically defensible incremental superiority over frozen Model B (M1). The observed Top-500 CLV (+1.41% vs +1.42%) is attributable to shared market anchoring, Ridge shrinkage mechanics, and general line-drift capture, not unique Opta xG alpha.*

### Core Empirical Pillars:
1. **Fails the Closing-Market Efficiency Test:**  
   Pure Opta M2 slightly improves upon the raw Pinnacle opening market prior ($\Delta \text{Brier} = -0.000266, t = -2.823, p = 0.0049$). However, when evaluated against the closing no-vig market prior, M2 is massively and unequivocally inferior ($\Delta \text{Brier} = +0.047154, t = +105.037, p = 0.000000$). Pure Opta M2 merely anticipates a tiny fraction of the information the market incorporates later; it possesses zero edge over closing market efficiency.
2. **Zero Incremental Calibration Over Model B:**  
   On identical 8,714 out-of-sample fixtures, the paired difference between M2 (Pure Opta) and M1 (Model B) is statistically indistinguishable from zero:
   - $\Delta \text{Brier} (M2 - M1) = -0.000113 \quad (SE = 0.000073, \; t = -1.556, \; p = 0.1202, \; 95\% \text{ CI: } [-0.000256, +0.000029])$
   - $\Delta \text{LogLoss} (M2 - M1) = -0.000223 \quad (SE = 0.000146, \; t = -1.525, \; p = 0.1277, \; 95\% \text{ CI: } [-0.000509, +0.000064])$
   Neither calibration metric survives multiple testing correction or reaches standard significance.
3. **Disjoint Decision Equality:**  
   In the pre-registered/exploratory Top-500 opportunity comparison ($K=500$, Jaccard similarity = 0.1614, overlap = 27.8%):
   - **Cohort A (Intersection, $N=139$):** Both models select the bet; mean CLV reaches **+2.1484%** ($SE = 0.5648\%$).
   - **Cohort B (Model B Only, $N=361$):** Mean CLV is **+1.1338%** ($SE = 0.3554\%$).
   - **Cohort C (Pure Opta Only, $N=361$):** Mean CLV is **+1.1251%** ($SE = 0.3388\%$).
   The difference between non-overlapping selections is $\Delta = -0.0087\text{ pp}$ ($p = 0.9858$). Model B and Pure Opta produce identical performance on their unique bets.
4. **Fails Constrained Feature Permutation Test:**  
   When Opta features are permuted within league and season constraints, the null distribution achieves a mean CLV of **+0.6797%** ($SE = 0.0813\%$). The empirical permutation test against unpermuted M2 yields $p = 0.3280$. The null hypothesis that Opta features contain zero unique predictive information beyond league/season-level noise cannot be rejected.
5. **Power Audit Correction:**  
   The prior claim of ">99% power to detect an effect of +0.75 pp" in EPIC 73 v1 is **formally retracted as a methodological error**. Under the empirical clustered standard error ($SE = 0.3599\text{ pp}$), the actual statistical power for a +0.75 pp effect is **54.93%**. The empirical 95% confidence interval of $[-0.7200\text{ pp}, +0.6848\text{ pp}]$ spans economically meaningful differences of $\pm 0.70\text{ pp}$. The absence of evidence is not evidence of absence, but no incremental advantage has been demonstrated.

---

## 2. Reconciled Calibration Matrix (8,714 Common Matches)

| Model Pair | Raw Brier Baseline | Raw Brier Challenger | $\Delta \text{Brier}$ | Cluster SE | $t$-statistic | $p$-value | 95% Clustered CI | Classification |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **M2 vs M0 (Opening)** | 0.263129 | 0.262863 | **-0.000266** | 0.000094 | -2.823 | **0.0049** | `[-0.000451, -0.000081]` | **Beats Opening Market** |
| **M1 vs M0 (Opening)** | 0.263129 | 0.262976 | **-0.000153** | 0.000055 | -2.785 | **0.0055** | `[-0.000261, -0.000045]` | **Beats Opening Market** |
| **M2 vs M1 (Model B)** | 0.262976 | 0.262863 | **-0.000113** | 0.000073 | -1.556 | **0.1202** | `[-0.000256, +0.000029]` | **NOT Significant** |
| **M3 vs M1 (Model B)** | 0.262976 | 0.262864 | **-0.000112** | 0.000069 | -1.621 | **0.1053** | `[-0.000247, +0.000023]` | **NOT Significant** |
| **M2 vs Closing** | 0.215709 | 0.262863 | **+0.047154** | 0.000449 | +105.037 | **0.0000** | `[+0.046274, +0.048034]` | **Inferior to Closing** |
| **M0 vs Closing** | 0.215709 | 0.263129 | **+0.047420** | 0.000444 | +106.813 | **0.0000** | `[+0.046550, +0.048290]` | **Inferior to Closing** |

*Data source: [EPIC73A_RECONCILED_CALIBRATION.csv](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic73/EPIC73A_RECONCILED_CALIBRATION.csv)*

---

## 3. Disjoint Opportunity Cohort Scorecard (Top-500 Ranking)

| Cohort Name | Description | $N$ | Date Clusters | Mean Ratio CLV | Clustered SE | $t$ vs Zero ($p$-val) | $t$ vs Placebo ($p$-val) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Cohort A** | Both M1 & M2 Select (Intersection) | 139 | 111 | **+2.1484%** | 0.5648% | +3.804 ($p = 0.0002$) | +3.888 ($p = 0.0002$) |
| **Cohort B** | M1 Selects, M2 Rejects (M1 Unique) | 361 | 247 | **+1.1338%** | 0.3554% | +3.190 ($p = 0.0016$) | +3.324 ($p = 0.0010$) |
| **Cohort C** | M2 Selects, M1 Rejects (M2 Unique) | 361 | 253 | **+1.1251%** | 0.3388% | +3.321 ($p = 0.0010$) | +3.462 ($p = 0.0006$) |
| **Full M1** | Top-500 Model B Selections | 500 | 291 | **+1.4159%** | 0.2979% | +4.753 ($p < 0.0001$) | +4.914 ($p < 0.0001$) |
| **Full M2** | Top-500 Pure Opta Selections | 500 | 297 | **+1.4096%** | 0.2921% | +4.825 ($p < 0.0001$) | +4.989 ($p < 0.0001$) |

*Data source: [EPIC73A_COHORT_BREAKDOWN.csv](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic73/EPIC73A_COHORT_BREAKDOWN.csv)*

---

## 4. Operational & Governance Directive

1. **Production Status:** **LOCKED**. Zero production components, endpoints, or pipelines modified.
2. **Deployment:** **STRICTLY PROHIBITED**.
3. **Paper Trading:** **STRICTLY PROHIBITED**. Activation of paper trading requires proven incremental alpha over the baseline. Pure Opta M2 fails this standard.
4. **Merge to Main:** **STRICTLY PROHIBITED**. All research artifacts remain on `epic73/incremental-edge-proof`.
5. **2026/27 Holdout Dataset:** Remains **100% UNTOUCHED** and isolated.
6. **Dribble360 Decision:** **`SKIP_RENEWAL`** (see [EPIC73A_DRIBBLE360_DECISION.md](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic73/EPIC73A_DRIBBLE360_DECISION.md)).
