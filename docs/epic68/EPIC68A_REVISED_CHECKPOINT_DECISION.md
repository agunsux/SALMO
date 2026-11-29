# EPIC 68A — REVISED CHECKPOINT DECISION & GOVERNANCE SIGN-OFF

**Document ID:** `SALMO-DECISION-EPIC68A-REVISED-CHECKPOINT-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic68/underdog-edge-verification`  
**Execution Lead:** Antigravity  
**Prepared for:** Product Owner (Juragan) & Quantitative Review (Claude)  
**Status:** **ADDENDUM COMPLETE — STOPPED AT CHECKPOINT GATE (AWAITING SIGN-OFF)**

---

## 1. REVISED AUDIT FINDINGS POST-ADDENDUM

Following the independent methodological audit requested in the Addendum:

1. **Reclassification of Opposite-Side Metric:**
   The previously reported $+3.88\%$ paired difference is formally recognized as a **directional spread diagnostic** ($2 \times \text{edge}$ due to binary odds inversion $p_{\text{opp}} \approx 1 - p_{\text{sel}}$), rather than an independent placebo.
2. **Official Calibration of True Incremental Edge:**
   Against an uninformative **coin-flip baseline on the exact same 715 matches**, Model C demonstrates:
   - **Incremental Primary Ratio CLV:** **+2.02%** (95% Clustered CI: **`[+0.99%, +3.02%]`**)
   - **Incremental Sensitivity Odds CLV:** **+1.94%** (95% Clustered CI: **`[+0.94%, +2.92%]`**)
   - **Incremental Realized Flat ROI Spread:** **+11.34%** (95% Clustered CI: **`[+4.67%, +17.70%]`**)
3. **Randomized Permutation & Placebo Survival:**
   - In 10,000 Monte Carlo coin-flip placebo runs on the exact 715 matches, only 1 run achieved a CLV $\ge$ Model C (**$p = 0.0001$**).
   - In 10,000 random portfolio draws from the 39,372 eligible universe, zero runs matched Model C (**$p = 0.0000$**).
4. **Multiple Testing Governance:**
   - Testing against all $k = 27$ hypotheses under Holm-Bonferroni correction yields $Z = 3.94$ ($p = 8.09 \times 10^{-5} < \alpha_{\text{adjusted}} = 0.001852$).
   - The incremental edge **statistically survives multiple-testing adjustment**.
5. **Non-Selected Candidate Rejection:**
   Candidates where Model C predicted edge $< 1.5\%$ ($N = 38,657$) achieved only $+0.17\%$ ratio CLV and $-2.94\%$ ROI, proving the selection filter successfully isolates value positions from noise.

---

## 2. EXPLICIT RECOMMENDATION: APPROVE STAGE 68B

The quantitative evidence confirms that Model C adds genuine predictive information beyond market consensus (+2.02% calibrated incremental CLV over an uninformative baseline on identical fixtures, $p = 0.0001$).

**Recommendation:** **APPROVE PROGRESSION TO STAGE 68B** (Evaluating the frozen model on the zero-cost, untouched 2026/27 holdout season).

---

## 3. MANDATORY STOP GATE

Per Directive Section 13:
> **Execution remains strictly HALTED at Checkpoint 68A.** No automated progression to Stage 68B will occur without explicit Product Owner approval.
