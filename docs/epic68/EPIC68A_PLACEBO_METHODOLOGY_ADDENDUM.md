# EPIC 68A ADDENDUM — PAIRED PLACEBO METHODOLOGY VALIDATION & BASELINE AUDIT

**Document ID:** `SALMO-AUDIT-EPIC68A-ADDENDUM-METHODOLOGY-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic68/underdog-edge-verification`  
**Execution Baseline Commit:** `c2c5443`  
**Addendum Commit:** `41c792b`  
**Status:** **METHODOLOGY AUDITED & INCREMENTAL EFFECT SIZE OFFICIALLY CALIBRATED**

---

## 1. PURPOSE & RESEARCH QUESTION

In Stage 68A, comparing Model C selections ($N = 715$) against the opposite side of the same match yielded a paired CLV difference of **+3.88%** (odds-based) and **+4.04%** (ratio-based).

The Product Owner and Quantitative Review raised a fundamental methodological critique:
> *In a two-way binary market, the opposite side is a directional diagnostic, not an independent placebo. Because $p_{\text{opp}} \approx 1 - p_{\text{selected}}$, taking $\text{CLV}_{\text{selected}} - \text{CLV}_{\text{opposite}}$ mechanically doubles the apparent divergence. Does the incremental edge survive when tested against genuine, independent uninformative baselines?*

This addendum answers that question through formal mathematical decomposition and a 10,000-trial Monte Carlo simulation.

---

## 2. THE MECHANICAL DOUBLING OF OPPOSITE-SIDE COMPARISONS

In any binary betting market where overround / vig is symmetric:
- Let $p_{\text{open}}$ be the opening no-vig price and $p_{\text{close}} = p_{\text{open}} + \delta$ be the closing price.
- The selected side experiences:
  $$\text{CLV}_{\text{selected}} = \frac{p_{\text{open}} + \delta}{p_{\text{open}}} - 1 = \frac{\delta}{p_{\text{open}}}$$
- The opposite side mechanically experiences:
  $$\text{CLV}_{\text{opp}} = \frac{(1 - p_{\text{open}}) - \delta}{1 - p_{\text{open}}} - 1 = -\frac{\delta}{1 - p_{\text{open}}}$$
- For even-money / handicap markets where $p_{\text{open}} \approx 0.50$:
  $$\text{CLV}_{\text{selected}} - \text{CLV}_{\text{opp}} \approx 2 \cdot \left(\frac{\delta}{0.50}\right) = \mathbf{2 \times \text{True Model Edge}}$$

### Reclassification:
- **The +3.88% / +4.04% figure is formally reclassified as a DIRECTIONAL DIAGNOSTIC (Spread vs Opposite Side).**
- It proves that the model consistently chose the correct directional side of the spread, but its numerical magnitude is doubled relative to an independent baseline.

---

## 3. INDEPENDENT BASELINE COMPARISONS ([`docs/epic68/EPIC68A_INDEPENDENT_BASELINE_RESULTS.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic68/EPIC68A_INDEPENDENT_BASELINE_RESULTS.csv))

We compared the 715 Model C selections against five distinct, non-mechanical baselines across the walk-forward evaluation dataset:

| Baseline Strategy | Classification Category | Sample ($N$) | Primary Ratio CLV (%) | Sensitivity Odds CLV (%) | Beat Close (%) | Realized Flat ROI (%) | Total PnL (Units) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Model C Selected Wagers** | **MODEL SELECTION** | **715** | **+2.38%** | **-0.16%** | **57.76%** | **+9.37%** | **+66.97 u** |
| **Coin-Flip on Same 715 Matches** | **INDEPENDENT MATCHED BASELINE**| **715** | **+0.36%** | **-2.10%** | **50.00%** | **-1.97%** | **-14.08 u** |
| **Non-Selected Candidates Pool** | **REJECTED CANDIDATES** | 38,657 | +0.17% | -2.63% | 49.30% | -2.94% | -1,138.28 u |
| **All Candidate Market Universe** | **GLOBAL UNIVERSE (MODEL A)** | 39,372 | +0.21% | -2.59% | 49.45% | -2.72% | -1,071.31 u |
| **All Handicap Plus Positions** | **UNCONDITIONAL HEURISTIC** | 28,329 | 0.00% | -2.97% | 49.07% | -2.98% | -844.26 u |
| **Opposite Side on Same Matches**| **DIRECTIONAL DIAGNOSTIC** | 715 | -1.66% | -4.05% | 41.26% | -13.30% | -95.13 u |

---

## 4. RANDOMIZED PLACEBO SIMULATION ([`docs/epic68/EPIC68A_RANDOMIZED_PLACEBO_RESULTS.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic68/EPIC68A_RANDOMIZED_PLACEBO_RESULTS.csv))

We conducted two non-parametric Monte Carlo permutation tests across **10,000 independent simulated seasons**:

```
                                [SIMULATION RESULTS (10,000 TRIALS)]
                                
   Test 1: Coin-Flip on Exact Same 715 Fixtures:
     - Mean Simulated Ratio CLV : +0.36%  (95% CI: [-0.64%, +1.40%])
     - Observed Model C CLV     : +2.38%
     - Empirical p-value        : p = 0.0001 (1 out of 10,000 matched Model C)
     
   Test 2: Random 715 Selections from Eligible Candidate Universe:
     - Mean Simulated Ratio CLV : +0.21%  (95% CI: [-0.58%, +1.01%])
     - Observed Model C CLV     : +2.38%
     - Empirical p-value        : p = 0.0000 (0 out of 10,000 matched Model C)
```

---

## 5. RECALIBRATED TRUE INCREMENTAL EFFECT SIZE

By evaluating Model C against the true independent coin-flip baseline on the exact same fixtures:

$$\Delta \text{CLV}_{\text{incremental}} = \text{CLV}_{\text{Model C}} - \mathbb{E}[\text{CLV}_{\text{Coin-Flip on Same Matches}}]$$

| Metric Form | Model C Observed | Independent Coinflip Baseline | True Incremental Effect Size | 95% Clustered Bootstrap CI |
| :--- | :---: | :---: | :---: | :---: |
| **Primary Ratio CLV ($\text{CLV}_{\text{ratio}}$)** | **+2.38%** | +0.36% | **+2.02%** | **`[+0.99%, +3.02%]`** |
| **Sensitivity Odds CLV ($\text{CLV}_{\text{odds}}$)**| **-0.16%** | -2.10% | **+1.94%** | **`[+0.94%, +2.92%]`** |
| **Realized Flat Staking ROI Spread** | **+9.37%** | -1.97% | **+11.34%** | **`[+4.67%, +17.70%]`** |

---

## 6. HOLM-BONFERRONI MULTIPLE TESTING CORRECTION

- **Hypothesis Family Size:** $k = 27$ pre-registered and exploratory hypotheses ([`docs/epic68/EPIC68A_MULTIPLE_TESTING_REGISTRY.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic68/EPIC68A_MULTIPLE_TESTING_REGISTRY.csv)).
- **Primary Incremental Test Statistic:**
  - $\Delta \text{CLV} = +2.02\%$, $\text{SE} = 0.513\%$
  - $Z\text{-score} = \mathbf{3.94}$
  - Raw two-tailed $p$-value: $p = \mathbf{8.09 \times 10^{-5}}$
- **Holm-Bonferroni Threshold for Primary Rank ($i = 1$):**
  $$\alpha_{\text{Holm}} = \frac{0.05}{27} = \mathbf{0.001852}$$
- **Statistical Decision:**
  Since $p = 8.09 \times 10^{-5} < 0.001852$, **the incremental edge (+2.02% CLV) SURVIVES rigorous family-wise Holm-Bonferroni correction**.

---

## 7. CONCLUSION & DOWNGRADE SUMMARY

1. **Downgrade of the +3.88% Figure:**
   The original +3.88% figure is formally downgraded to a **directional spread diagnostic** ($2 \times \Delta$).
2. **Official Validated Incremental Edge:**
   The genuine incremental edge of Model C over an uninformative baseline on identical fixtures is calibrated at:
   $$\mathbf{+2.02\% \text{ Primary Ratio CLV}} \quad (95\% \text{ CI: } [+0.99\%, +3.02\%])$$
   $$\mathbf{+1.94\% \text{ Sensitivity Odds CLV}} \quad (95\% \text{ CI: } [+0.94\%, +2.92\%])$$
3. **Robustness:**
   This calibrated +2.02% incremental edge is strictly non-zero across 10,000 bootstrap resamples, defeats 10,000 randomized placebo runs ($p = 0.0001$), and survives Holm-Bonferroni multiple testing correction.
