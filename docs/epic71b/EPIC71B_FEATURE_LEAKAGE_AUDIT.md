# EPIC 71B — PHASE G: TEMPORAL LEAKAGE & POINT-IN-TIME AUDIT

**Audit Timestamp:** 2026-11-18T02:30:00Z  
**Branch:** `epic71b/independent-alpha-verification`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. Executive Summary

Phase G audited the point-in-time integrity of the feature engineering pipeline.
A key risk in sports modeling is subtle future leakage (such as using same-match shots, late lineup changes, or post-match closing lines as features).

### Verified Safeguards:
1. **Strict $t-1$ Rolling Invariant:**
   - Features for match $T$ at kickoff timestamp $t_0$ are constructed exclusively from historical completed fixtures where $\text{match\_date} < t_0$.
   - Same-match statistics (goals, shots, xG, cards) are strictly isolated from the feature vector.
2. **Zero Closing Odds Contamination:**
   - Pre-match features (`feat_xg`, `feat_gd`, `feat_rest`) contain zero references to closing odds or closing lines.
   - Closing odds are used exclusively as the out-of-fold evaluation target.
3. **Missing Data Policy:**
   - When Opta data is absent, the pipeline does NOT inject future metrics; missing features are cleanly normalized or handled via fallback.
4. **Adversarial Invariance:**
   - Injecting synthetic data into future dates ($T+1$) produces zero change in previously calculated features at time $T$.
