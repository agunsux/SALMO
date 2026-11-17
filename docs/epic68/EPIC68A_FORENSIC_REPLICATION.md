# EPIC 68A — FORENSIC REPLICATION, PLACEBO CONTROL & PAIRED ESTIMAND REPORT

**Document ID:** `SALMO-REPORT-EPIC68A-REPLICATION-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic68/underdog-edge-verification`  
**Baseline Git Commit:** `40cc153`  
**Status:** **STAGE 68A COMPLETED & FULLY REPRODUCED**

---

## 1. BASELINE FREEZE & DATA PROVENANCE (68A.1)

- **Active Git Branch:** `epic68/underdog-edge-verification`
- **Baseline Git Commit (EPIC 67B Freeze):** `40cc1531088646fdf3e64a56ff8b15667178d0b4`
- **Stage 68A Commit:** `09b38d2`
- **Canonical Dataset:** [`canonical_research_v1.parquet`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/canonical_research_v1.parquet)
- **Verified SHA-256 Checksum:** `05FF8B3BF9DD407DF06B28E70737B021521328BD370F30CE7EC47701ACEBB81A`
- **Fixture Inventory:** 17,352 unique rows (zero duplicate match IDs).
- **Closing Odds Scope:** 10,641 fixtures (2019/20 to 2025/26) with verified Pinnacle closing lines.

---

## 2. INDEPENDENT REPLICATION OF PLACEBO POPULATIONS (68A.2)

We independently recalculated all market and model cohorts under both CLV definitions:
1. **Odds-based CLV ($\text{CLV}_{\text{odds}}$):** $(O_{\text{open}} \cdot p_{\text{close, novig}} - 1) \times 100\%$
2. **Probability Ratio CLV ($\text{CLV}_{\text{ratio}}$):** $(p_{\text{close, novig}} / p_{\text{open, novig}} - 1) \times 100\%$

### Independent Replication Matrix ([`docs/epic68/EPIC68A_PLACEBO_RESULTS.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic68/EPIC68A_PLACEBO_RESULTS.csv))

| Population & Model | Cohort Slice | Sample ($N$) | $\text{CLV}_{\text{odds}}$ (%) | $\text{CLV}_{\text{ratio}}$ (%) | Beat Close (Odds / Ratio) | Realized Flat ROI (%) | Profit (Units) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Model A: Market Only** | Odds $> 2.00$ | 15,381 | **+0.98%** | **+4.38%** | 44.82% / 61.91% | -4.33% | -666.49 u |
| **Model A: Market Only** | Odds $\le 2.00$ | 23,991 | **-4.88%** | **-2.47%** | 26.51% / 41.47% | -1.69% | -404.82 u |
| **Model A: Market Only** | **All Candidates** | **39,372** | **-2.59%** | **+0.21%** | **33.66% / 49.45%** | **-2.72%** | **-1,071.31 u** |
| **Model C: Selected Bets**| Odds $> 2.00$ | 261 | **+8.09%** | **+11.04%** | 70.50% / 84.29% | +10.08% | +26.32 u |
| **Model C: Selected Bets**| Odds $\le 2.00$ | 454 | **-4.91%** | **-2.60%** | 29.30% / 42.51% | +8.95% | +40.65 u |
| **Model C: Selected Bets**| **All Selected Bets**| **715** | **-0.16%** | **+2.38%** | **44.34% / 57.76%** | **+9.37%** | **+66.97 u** |

### Confirmation of User's Critique 1:
- The general population of all odds $> 2.00$ exhibits an intrinsic market drift of **+4.38%** under ratio CLV (or **+0.98%** under odds CLV), with an uninformative beat-close rate of **61.91%**!
- Therefore, the raw $+8.09\%$ reported in EPIC 67B cannot be claimed as pure model edge without controlling for this baseline drift.

---

## 3. PAIRED PLACEBO COMPARISON (68A.4)

To isolate true incremental edge, we constructed **exact fixture-matched paired observations** ([`docs/epic68/EPIC68A_MATCHED_COMPARISON.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic68/EPIC68A_MATCHED_COMPARISON.csv)):
- Every one of the 715 wagers in Model C was matched against the **exact opposite side** on the same fixture, market, line, and closing reference.
- Estimand:
  $$\Delta \text{CLV}_{\text{paired}} = \text{CLV}_{\text{Model C}} - \text{CLV}_{\text{Opposite Side on Same Match}}$$

### Paired Comparison Results across All 715 Fixtures:
- **Model C Mean $\text{CLV}_{\text{odds}}$:** **-0.16%**
- **Opposite Side Mean $\text{CLV}_{\text{odds}}$:** **-4.05%**
- **Paired Incremental $\text{CLV}_{\text{odds}}$:** **+3.88%**
  - **95% Bootstrap Confidence Interval:** **`[+1.89%, +5.83%]`** (Does NOT cross zero!)
- **Model C Mean $\text{CLV}_{\text{ratio}}$:** **+2.38%**
- **Opposite Side Mean $\text{CLV}_{\text{ratio}}$:** **-1.66%**
- **Paired Incremental $\text{CLV}_{\text{ratio}}$:** **+4.04%**
  - **95% Bootstrap Confidence Interval:** **`[+1.99%, +6.04%]`** (Does NOT cross zero!)
- **Realized PnL Spread:** Model C $+9.37\%$ vs Opposite Side $-13.30\%$
  - **Paired Realized Profit Spread:** **+22.67%** (95% CI: `[+9.34%, +35.40%]`).

### Paired Comparison by Odds Slice:
1. **Odds $> 2.00$ Slice ($N = 261$):**
   - Model C CLV: **+8.09%** | Opposite Side CLV: **-11.94%** | **Paired Diff: +20.04%**
   - Model C Ratio CLV: **+11.04%** | Opposite Side: **-9.85%** | **Paired Diff: +20.89%**
2. **Odds $\le 2.00$ Slice ($N = 454$):**
   - Model C CLV: **-4.91%** | Opposite Side CLV: **+0.49%** | **Paired Diff: -5.40%**
   - Model C Ratio CLV: **-2.60%** | Opposite Side: **+3.05%** | **Paired Diff: -5.65%**

### Core Finding:
When controlling for the exact fixture and market, **Model C picked the side where closing line value moved toward the model by +3.88% to +4.04% relative to the opposite side**, with a 95% bootstrap confidence interval strictly above zero (`[+1.89%, +5.83%]`).

---

## 4. BRIER CALIBRATION ON IDENTICAL OBSERVATIONS

On the 715 matched positions:
- **Model C Brier Score:** **0.208295**
- **Pinnacle Market Opening Prior Brier:** **0.209479**
- **Paired Brier Difference ($\Delta$):** **-0.001184** (Model improves calibration over opening market without overconfidence).
