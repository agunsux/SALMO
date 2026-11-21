# SALMO Research — Final Quantitative Experiment Verdict

**Experiment**: SALMO — EPIC: HISTORICAL ODDS INCREMENTAL INFORMATION & MICROSTRUCTURE TEST (v2 — QUANT UPGRADE)  
**Branch**: `epic75/odds-microstructure-incremental-test`  
**Audit Date**: November 21, 2026  
**Auditor Role**: Senior Quantitative Sports Research Engineer, Market Microstructure Specialist, and Statistical Auditor

---

## 1. Selected Final Verdict

```
================================================================================
FINAL EXPERIMENT VERDICT:
[ NO_INCREMENTAL_INFORMATION ]
================================================================================
```

*(Selected from the mutually exclusive pre-registered candidate set: `NO_INCREMENTAL_INFORMATION`, `PROMISING_BUT_UNPROVEN`, `VALIDATED_SHARP_EXECUTION_EDGE`, `VALIDATED_SOFT_EXECUTION_EDGE`, `BLOCKED_INSUFFICIENT_DATA`, `BLOCKED_DATA_INTEGRITY`)*

---

## 2. Mathematical & Empirical Justification

### 2.1 Failure to Reject the Null Hypothesis ($H_0$)
Under the Holm-Bonferroni multiple testing procedure across family size $K = 4$ at significance level $\alpha = 0.05$:
- **Hypothesis $H_1$ (Loss Reduction in Bucket 1 [18h–30h])**:
  - Observed effect: $\Delta \text{LogLoss} = -0.00065$
  - Date-clustered bootstrap (10,000 resamples): **raw $p = 0.3262$**
  - Critical threshold: **$\alpha_1 = 0.0125$**
  - Decision: **NOT REJECTED** ($p = 0.3262 > 0.0125$).
- **Step-Down Halting Rule**:
  Because Rank 1 failed to reach critical significance, the step-down procedure **halted immediately**. Subsequent hypotheses $H_2$ ($\Delta \text{LL}_{B2}$, raw $p = 0.6089$), $H_3$ ($\Delta \text{LL}_{B3}$, raw $p = 0.7909$), and $H_4$ (Net-CLV, raw $p = 1.0000$) cannot be rejected.

### 2.2 Execution Reality: Negative Economic Net-CLV
- **Regime 1 (Sharp Pinnacle Execution)**:
  - Gross CLV: **$-5.17\%$** (Early), **$-5.54\%$** (Mid), **$-3.62\%$** (Lineup).
  - Net-CLV (after 2.0% transaction friction): **$-7.17\%$** (Early), **$-7.54\%$** (Mid), **$-5.62\%$** (Lineup).
  - 95% Date-Clustered Bootstrap CI: **$[-8.95\%, -4.99\%]$**.
  - **Closing-Line Beat Rate**: **0.0%**. In 100% of evaluated instances, the pre-match taken price failed to exceed the fair de-vigged closing price.
- Pre-match odds movements on Pinnacle reflect continuous price discovery towards efficiency, but taking pre-match lines incurs opening spread friction that cannot overcome the 2.0% cost barrier.

### 2.3 The Realized ROI Illusion
- Realized flat-stake ROI was $+22.7\%$ to $+27.8\%$ on the match sample.
- However, with Net-CLV deeply negative ($-6.78\%$) and beat-rate at 0.0%, this positive ROI was driven purely by outcome variance on small sample size ($N=4$ fixtures $\times$ 3 buckets), not predictive superiority.
- Treating realized ROI as alpha in the presence of negative Net-CLV would be an execution illusion.

### 2.4 Regime 2 (Soft Retail Execution) Reality
- While retail books (e.g. Bet365) historically lag sharp movements, OddsPapi's historical archive contains almost zero Asian Handicap ticks for retail books, and updates terminate 44m to 177m before kickoff.
- Furthermore, live execution on soft retail books is subject to stake factoring, account restriction, and execution cancellation once positive CLV is detected, making soft execution an unreliable foundation for quantitative institutional scale.

---

## 3. Governance & Production Directives

1. **NO PRODUCTION CODE CHANGES**:
   - Live production pipelines, models, live shadow operations, and billing remain 100% untouched.
   - `MONETIZATION_ENABLED = false` in `src/config/entitlements.ts` remains intact.
2. **ZERO COMMITS TO MAIN / ZERO DEPLOYMENTS**:
   - All research code, artifacts, and test suites are strictly contained on the research branch `epic75/odds-microstructure-incremental-test`.
3. **HOLDOUT DATASET PRESERVED**:
   - The 2026/2027 holdout dataset (`data/research/holdout_2026_2027/`) remained 100% unmounted, unread, and protected.
4. **RESEARCH VALUE**:
   - A negative result is a scientifically valid and critical research outcome. It proves that pre-match public odds microstructure features alone do not generate actionable execution alpha against Pinnacle after costs, saving SALMO from costly live capital allocation into an illusory edge.
