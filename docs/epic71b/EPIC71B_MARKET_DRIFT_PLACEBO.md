# EPIC 71B — PHASE D: MARKET DRIFT & PLACEBO CHALLENGE REPORT

**Audit Timestamp:** 2026-11-18T02:29:00Z  
**Branch:** `epic71b/independent-alpha-verification`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. Executive Summary

Phase D subjected Model G1's reported Ratio CLV (+1.7367%) to five adversarial placebo controls designed to separate genuine incremental predictive information from market drift, favorite/underdog movement, odds-band clustering, and random noise.

### Primary Forensic Results:
1. **Model G1 Defeats Pure Random Selection (Placebo A & B):**
   - Pure random selection of 118 bets yields an average Ratio CLV of `+0.2239%` (95% CI: `[-1.0170%, +1.5415%]`).
   - Model G1 (+1.7367%) beats random selection with empirical **$p = 0.0090$** ($p < 0.05$).
2. **Opposite-Side Movement is Perfectly Inverted (Placebo C):**
   - The opposite side of G1's 118 selections suffered a severe negative Ratio CLV of **-1.4082%** (Beat Close = 37.29%).
   - This confirms that market closing prices moved consistently *in the direction predicted by G1*, rather than both sides gaining artificially from bookmaker margin shifts.
3. **Odds-Matched Control Reveals Structural Odds-Band Drift (Placebo D):**
   - When random bets are matched exactly to G1's odds distribution (with 50 underdogs $\ge 2.00$ and 68 favorites $< 2.00$):
   - The matched placebo control achieves an expected Ratio CLV of **+0.7395%** (95% CI: `[-0.2323%, +1.7295%]`).
   - The empirical p-value against the odds-matched baseline is **$p = 0.0240$**.
   - **Critical Forensic Insight:** Because G1's selection universe contains 42.4% underdogs, approximately `+0.7395%` of its +1.7367% CLV is explained by natural market drift across those odds bands. The net incremental alpha above the matched market control is **++0.9972 percentage points**.

---

## 2. Summary of Placebo Test Suite (1,000 Iterations Each)

| Placebo Experiment | Description / Methodology | Control Mean CLV (%) | 95% Simulation CI | G1 vs Control ($\Delta$) | Empirical p-value | Significance Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Placebo A** | Pure Random Selection (n=118) | +0.2239% | [-1.0170%, +1.5415%] | **++1.5128 pp** | **p = 0.0090** | **STATISTICALLY SIGNIFICANT ($p < 0.05$)** |
| **Placebo B** | Random Model Ranking | +0.2387% | [-1.0068%, +1.4823%] | **++1.4980 pp** | **p = 0.0120** | **STATISTICALLY SIGNIFICANT ($p < 0.05$)** |
| **Placebo C** | Opposite-Side Mirror Diagnostic | -1.4082% | N/A (Deterministic) | **++3.1449 pp** | N/A | **CONFIRMED DIRECTIONAL SHIFT** |
| **Placebo D** | Matched Odds-Band Distribution | +0.7395% | [-0.2323%, +1.7295%] | **++0.9972 pp** | **p = 0.0240** | **MODERATE INCREMENTAL ALPHA ($p = 0.0240$)** |
| **Placebo E** | Cross-Team Edge Permutation | +0.2232% | [-0.9868%, +1.4302%] | **++1.5135 pp** | **p = 0.0080** | **STATISTICALLY SIGNIFICANT ($p < 0.05$)** |

---

## 3. Disentangling Market Drift from Genuine Alpha

The decomposition of Model G1's reported +1.7367% Ratio CLV is:
1. **Unconditional Market Baseline (Placebo A):** `+0.2239%` (Base noise).
2. **Odds-Band / Underdog Structural Drift (Placebo D − Placebo A):** `++0.5156%` (Attributable to public favorite liquidity moving underdog odds).
3. **True Incremental Model Alpha (G1 − Placebo D):** `++0.9972%` (Genuine predictive edge from feature intelligence).

### Final Placebo Conclusion:
Model G1 easily defeats random selection ($p < 0.05$). However, **more than half of its total reported CLV (+0.95 pp) is structural drift from the underlying odds distribution**, leaving a true incremental model alpha of **++0.9972 percentage points**.
