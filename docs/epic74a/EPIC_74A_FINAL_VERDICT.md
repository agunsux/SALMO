# EPIC 74A: Final Forensic Audit Verdict & Implementation Gate

**Document Version:** 1.0  
**Audit Timestamp:** 2026-11-18  
**Project:** SALMO / HandicapLab  
**Branch:** `epic74a/market-anchored-pricing-audit`  
**Base Commit:** `1b6ed57`  
**Governance State:** **AUDIT CONCLUDED / PRODUCTION LOCKED / DEPLOYMENT & PAPER TRADING PROHIBITED**  

---

# FINAL SCIENTIFIC & OPERATIONAL VERDICT:
# **`DATA_BLOCKED`**
### *(Secondary Classification: `THEORETICAL_SPECIFICATION_VERIFIED__EXECUTION_DATA_ABSENT`)*

---

## 1. Definitive Grounds for the `DATA_BLOCKED` Verdict

The objective of EPIC 74A was to determine whether existing backend data supports a statistically valid, **execution-aware**, market-anchored football pricing framework.

The forensic audit conclusively proves that while theoretical joint score modeling is mathematically sound, **the backend data required for execution-aware testing is critically absent**:

1. **BTTS Historical Market Is Completely Missing (`DATA_BLOCKED`):**  
   Across all 17,352 fixtures in `canonical_research_v1.parquet`, zero historical BTTS odds exist. Any backtest claiming to prove executable alpha on BTTS is impossible.
2. **Sub-Minute Latency & Intraday Timestamps Are Absent (`DATA_BLOCKED`):**  
   The historical dataset contains calendar match dates and two discrete snapshots (opening line and closing line). No tick-level timestamps or order book feeds exist to simulate 30s, 60s, or 180s latency slippage.
3. **Soft-Book Execution Realism Is Unobserved (`HYPOTHETICAL_EXECUTION_ONLY`):**  
   Soft-book quotes (Bet365, Betway) exist as reference snapshots without recorded liquidity, maximum allowable stakes, or account restriction histories.
4. **Target Variable Conflation Resolved:**  
   The audit resolved the 0.215 vs 0.263 closing Brier anomaly from EPIC 73. The closing market Brier was artificially deflated because the target variable was line movement direction ($y = \mathbf{1}_{\{p_{\text{close}} > p_{\text{open}}\}}$). On true match outcome, closing line efficiency gains are normal and modest ($\Delta \text{Brier} \approx -0.0009$).
5. **Cross-Market Inconsistency Quantified:**  
   In 7.0% of matches, a 3-parameter score distribution ($\lambda_H, \lambda_A, \rho$) fails to simultaneously fit 1X2, OU 2.5, and AH lines within a 2.0 pp residual tolerance.

---

## 2. Research Feasibility Scorecard by Market

| Market Dimension | Data Availability in Backend | Mathematical Specification | Historical Empirical Backtest Feasibility | Operational Verdict |
| :--- | :---: | :---: | :---: | :---: |
| **Moneyline (1X2)** | 95.1% complete (Pinnacle/B365) | Validated Shin de-vigging & Poisson/DC | FEASIBLE on 11,494 matches (2019–2026) | **READY FOR RESEARCH** |
| **Asian Handicap (AH)** | 100.0% complete (2019–2026) | Validated split-stake settlement | FEASIBLE on 11,494 matches (2019–2026) | **READY FOR RESEARCH** |
| **Over/Under (OU)** | 100.0% complete (2019–2026) | Validated split-stake settlement | FEASIBLE on 11,494 matches (2019–2026) | **READY FOR RESEARCH** |
| **Both Teams To Score (BTTS)**| **0.0% (Zero historical odds)** | Derived from joint score matrix | **INFEASIBLE (Zero ground truth)** | **`DATA_BLOCKED`** |
| **Execution Latency (0s–180s)**| **0.0% (No tick timestamps)** | Requires empirical order-flow data | **INFEASIBLE (Synthetic only)** | **`DATA_BLOCKED`** |

---

## 3. Strict Directive for Subsequent Phases

1. **Do NOT Proceed to Production or Deployment:** Production remains **LOCKED**.
2. **Do NOT Initiate EPIC 74B Model Building Yet:** Until live prospective odds logging is established for BTTS and timestamped order book changes, no model can claim execution-aware alpha.
3. **Approved Research Scope:** Future research (if commissioned) must be restricted to **1X2, Asian Handicap, and Over/Under on the 11,494 verified modern fixtures**, with all execution testing explicitly qualified as `HYPOTHETICAL_EXECUTION_ONLY`.
