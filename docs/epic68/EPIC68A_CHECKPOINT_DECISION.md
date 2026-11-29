# EPIC 68A — CHECKPOINT DECISION & GOVERNANCE SIGN-OFF

**Document ID:** `SALMO-DECISION-EPIC68A-CHECKPOINT-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic68/underdog-edge-verification`  
**Execution Lead:** Antigravity  
**Prepared for:** Product Owner (Juragan) & Quantitative Review (Claude)  
**Status:** **STAGE 68A COMPLETE — STOPPED AT CHECKPOINT GATE (AWAITING SIGN-OFF)**

---

## 1. SUMMARY OF STAGE 68A AUDIT FINDINGS

In accordance with the Stage 68A directive and governance rules:

### 1. Paired Placebo Test Confirms Statistically Significant Incremental CLV
When controlling for the exact fixture, market, line, and timestamp against the matched opposite side:
- **Model C Mean $\text{CLV}_{\text{odds}}$:** **-0.16%** vs **Opposite Side:** **-4.05%**
- **Paired Incremental $\text{CLV}_{\text{odds}}$:** **+3.88%** (95% Bootstrap CI: **`[+1.89%, +5.83%]`**)
- **Paired Incremental $\text{CLV}_{\text{ratio}}$:** **+4.04%** (95% Bootstrap CI: **`[+1.99%, +6.04%]`**)
- **Paired Realized Profit Spread:** **+22.67%** (95% Bootstrap CI: **`[+9.34%, +35.40%]`**)
- **Conclusion:** On identical matches, Model C consistently selects the side where sharp market movement is more favorable (+3.88% to +4.04% incremental CLV), with the confidence interval strictly excluding zero.

### 2. Resolution of the Asian Handicap Underdog Taxonomy
- In Asian Handicap, defining "underdogs" by decimal odds ($O > 2.00$ vs $O \le 2.00$) was a fundamental classification error.
- **420 out of 454 bets (92.5%) in the so-called "Favorite" cohort were ACTUALLY UNDERDOGS receiving positive goal handicaps (+0.75 to +2.50)**.
- Across the entire Model C portfolio (715 bets), **644 bets (90.1%) were plus-handicap underdog selections**. Model C is empirically an underdog-plus strategy.

### 3. Reconciliation of the Favorite ROI vs CLV Divergence ($3.39\sigma$)
- The 13.86 pp divergence (+8.95% ROI vs -4.91% CLV) was audited against ground-truth match scorelines and verified to contain **zero settlement bugs**.
- The divergence is explained by public/sharp steam shortening elite favorites (causing negative CLV on the underdogs taking $+1.5$ to $+2.5$), while the underdogs on the pitch covered the spread at a 54.0% positive rate (with shock outright victories by Palace, Lorient, Frankfurt).

### 4. Multiple Testing Governance & Registry
- All 27 models, odds buckets, line signs, leagues, and seasons tested across EPIC 67B and 68A have been cataloged in [`docs/epic68/EPIC68A_MULTIPLE_TESTING_REGISTRY.csv`](file:///c:/Users/RYZEN/.antigravity-ide\SALMO\docs\epic68\EPIC68A_MULTIPLE_TESTING_REGISTRY.csv).
- Primary pre-registered hypotheses are formally distinguished from exploratory sub-cohorts to prevent Winner's Curse.

### 5. Kill-Switch Status
- All 10 kill-switch integrity conditions evaluated in [`docs/epic68/EPIC68A_KILL_SWITCH_REPORT.md`](file:///c:/Users/RYZEN/.antigravity-ide\SALMO\docs\epic68\EPIC68A_KILL_SWITCH_REPORT.md) passed cleanly. Kill-switch is **INACTIVE**.

---

## 2. EXPLICIT RECOMMENDATION: APPROVE STAGE 68B

Because:
1. The paired placebo test demonstrates statistically robust incremental price discovery ($\Delta \text{CLV} = +3.88\%$, 95% CI: `[+1.89%, +5.83%]`) strictly excluding zero.
2. The taxonomy defect has been corrected and canonicalized.
3. The settlement engine is 100% verified.
4. Kill-switch conditions are fully satisfied.

**Recommendation:** **APPROVE PROGRESSION TO STAGE 68B** (Testing the frozen Model C on the untouched, zero-cost 2026/27 holdout season).

---

## 3. MANDATORY STOP GATE INSTRUCTION

Per Directive Section 13:
> **STOP after Stage 68A. Do not start Stage 68B without explicit approval.**

Execution is now **HALTED** at this checkpoint. No automated training, holdout evaluation, or shadow collection will occur until explicit sign-off is provided.
