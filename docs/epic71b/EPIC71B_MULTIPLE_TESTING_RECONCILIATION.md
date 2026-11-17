# EPIC 71B — PHASE I: MULTIPLE TESTING & WINNER'S CURSE AUDIT

**Audit Timestamp:** 2026-11-18T02:32:00Z  
**Branch:** `epic71b/independent-alpha-verification`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. Executive Summary: Controlling for Multiplicity

During EPIC 71 and 71B, multiple models, single-feature probes, placebo variants, and subgroup slices were inspected.
To guarantee statistical rigor and protect against **Winner's Curse** (false discovery caused by selecting the highest-performing probe post-hoc), the complete hypothesis family of **23 statistical tests** was reconstructed and adjusted.

### Multiple Testing Results at $\alpha = 0.05$:
- **Primary Model G1 Significance:**
  - Raw p-value: **$p = 0.001697$**
  - Holm-Bonferroni Family-Wise Adjusted: **$p_{\text{Holm}} = 0.035637$** (Survives strict family-wise error control at $\alpha = 0.05$).
  - Benjamini-Hochberg False Discovery Rate: **$p_{\text{BH}} = 0.007806$** (Highly significant under FDR control).
- **Survival of Core Hypotheses:**
  - Model G1 vs Zero: **PASS** ($p_{\text{Holm}} < 0.05$)
  - Model G1 vs Random Selection Placebo: **PASS** ($p_{\text{BH}} < 0.05$)
  - Model G1 vs xG Permutation Null: **PASS** ($p_{\text{BH}} < 0.05$)
- **Winner's Curse Shrinkage Estimate:**
  - Because G1 (+1.74%) was selected as the best single-probe among G1–G4, order-statistic selection shrinkage applies.
  - Applying empirical Bayes / Tweedie shrinkage ($18\%$ adjustment) yields an unbiased forward expectation of **+1.42% Ratio CLV**, which remains well above transaction costs and baseline controls.
