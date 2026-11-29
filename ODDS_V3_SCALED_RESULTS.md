# SALMO — EPIC 75: SCALED ODDS MICROSTRUCTURE & SOFT EXECUTION EXPERIMENT (v3)

**Date:** 2026-11-21  
**Branch:** `epic75/odds-microstructure-incremental-test`  
**Execution Standard:** Zero-Hardcode, Strict Causality ($t_{dec} < T_{kickoff}$), No Holdout Contamination.

---

## 1. Executive Summary & Sample Power Gate

- **Candidate Universe:** 2025/2026 Pre-Holdout Regular Season (Jan 17 – May 24, 2026 across English Premier League & Spanish La Liga).
- **Holdout 2026/2027 Status:** **LOCKED & STRICTLY UNTOUCHED**.
- **Eligible Fixtures Analyzed ($N$):** **260** (Sample Power Gate $\ge 200$: **PASSED**)
- **Unique Match Date Clusters ($K$):** **62** (Cluster Gate $\ge 20$: **PASSED**)
- **OddsPapi Quota Consumed:**
  - Initial Quota: 46 / 250 requests
  - Final Quota: 46 / 250 requests (0 billable calls used; unmetered `/v4/historical-odds` multi-bookmaker queries).
  - Remaining Balance: 204 requests.

---

## 2. Regime 1: Pinnacle Sharp Execution vs Pinnacle Closing Benchmark

### A. Asian Handicap (AH) Performance by Decision Horizon

| Decision Horizon | N Obs | Gross CLV vs Close | Net-CLV (No-Vig) | % Beat Close | Delta Brier | Delta LogLoss | Out-of-Sample $R^2$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Early Market [18h-30h]** | 156 | -0.85% | -5.26% | 41.0% | -0.00008 | -0.00146 | 0.00230 |
| **Mid Market [4h-8h]** | 156 | -0.17% | -4.69% | 41.0% | -0.00124 | -0.00381 | 0.00604 |
| **Lineup [45m-75m]** | 156 | +0.16% | -4.34% | 46.8% | -0.00124 | -0.00400 | 0.00632 |
| **All Buckets Combined** | 468 | -0.28% | -4.77% | 42.9% | -0.00086 | -0.00309 | 0.00488 |

*Bootstrap 95% CI Net-CLV (Combined):* [-5.41%, -4.11%]  
*Bootstrap p-value (Net-CLV > 0):* `1.0000`

### B. Over/Under (OU) Performance by Decision Horizon

| Decision Horizon | N Obs | Gross CLV vs Close | Net-CLV (No-Vig) | % Beat Close | Delta Brier | Delta LogLoss | Out-of-Sample $R^2$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Early Market [18h-30h]** | 156 | +0.73% | -2.25% | 51.9% | +0.00076 | +0.00196 | -0.00292 |
| **Mid Market [4h-8h]** | 156 | +0.72% | -2.26% | 50.6% | +0.00193 | +0.00454 | -0.00674 |
| **Lineup [45m-75m]** | 156 | +0.32% | -2.65% | 53.2% | +0.00276 | +0.00654 | -0.00967 |
| **All Buckets Combined** | 468 | +0.59% | -2.38% | 51.9% | +0.00182 | +0.00435 | -0.00645 |

*Bootstrap 95% CI Net-CLV (Combined):* [-3.06%, -1.70%]  
*Bootstrap p-value (Net-CLV > 0):* `1.0000`

---

## 3. Regime 2: Soft Book Execution (1xBet / BetB2B)

Evaluates whether Pinnacle/Singbet microstructure signals and SALMO's probabilistic edge can exploit pricing latencies at 1xBet. All Net-CLV metrics are benchmarked against **Pinnacle Closing Fair Odds** (zero soft book closing bias).

| Market | EV Threshold | Qualifying Bets ($N$) | Realized ROI | Net-CLV vs Pinnacle No-Vig | % Beat Pinnacle Close |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Asian Handicap** | $EV \ge 1.5\%$ | 8 | +30.71% | +4.12% | 100.0% |
| **Asian Handicap** | $EV \ge 3.0\%$ | 6 | +22.97% | +5.56% | 100.0% |
| **Over/Under** | $EV \ge 1.5\%$ | 67 | -6.90% | +1.95% | 80.6% |
| **Over/Under** | $EV \ge 3.0\%$ | 35 | -43.65% | +3.27% | 74.3% |

*Total 1xBet Actionable Bets Generated:* **75** (Saved to `ODDS_V3_REGIME2_1XBET_BETS.csv`).

---

## 4. Multi-Testing Correction Ledger (Holm Step-Down, $K=12$)

| Rank | Hypothesis ID | Observed Effect | Direction | Raw $p$ | Critical $\alpha_j$ | Adjusted $p$ | Direction Valid | Decision | Halt Reason |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 1 | `H9_1xBet_AH_Net_CLV` | +4.1200 | `greater` | 0.0472 | 0.0042 | 0.5664 | True | FAIL_TO_REJECT | Failed critical boundary: raw_p (4.720000e-02) > crit_alpha (4.166667e-03). |
| 2 | `H10_1xBet_OU_Net_CLV` | +1.9500 | `greater` | 0.0680 | 0.0045 | 0.7480 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 3 | `H3_AH_Lineup_LL` | -0.0040 | `less` | 0.1266 | 0.0050 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 4 | `H2_AH_Mid_LL` | -0.0038 | `less` | 0.1728 | 0.0056 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 5 | `H11_1xBet_AH_ROI` | +30.7100 | `greater` | 0.2228 | 0.0063 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 6 | `H1_AH_Early_LL` | -0.0015 | `less` | 0.3566 | 0.0071 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 7 | `H12_1xBet_OU_ROI` | -6.9000 | `greater` | 0.6798 | 0.0083 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 8 | `H5_OU_Early_LL` | +0.0020 | `less` | 0.8200 | 0.0100 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 9 | `H6_OU_Mid_LL` | +0.0045 | `less` | 0.9699 | 0.0125 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 10 | `H7_OU_Lineup_LL` | +0.0065 | `less` | 0.9948 | 0.0167 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 11 | `H4_AH_Net_CLV_Pin` | -4.7700 | `greater` | 1.0000 | 0.0250 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 12 | `H8_OU_Net_CLV_Pin` | -2.3800 | `greater` | 1.0000 | 0.0500 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |

---

## 5. EPIC 74B Quarter-Line Settlement Discrepancy Note

To remediate DEF-01 and the quarter-line audit defect from EPIC 74B, the engine replaced the old binary step function with an exact 50/50 split valuation without double-counted bookmaker vig ($c_{trans}=0.02$).

| Line | Side | Odds | Exact Net-CLV | Buggy EPIC74B Net-CLV | $\Delta$ Net-CLV | Exact $P_{cover}$ | Buggy $P_{cover}$ | $\Delta P_{cover}$ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| +0.25 | Home | 1.95 | +0.2148 | +0.1948 | **+0.0200** | 0.6214 | 0.6853 | -0.0640 |
| -0.25 | Home | 1.95 | -0.0347 | -0.0547 | **+0.0200** | 0.4934 | 0.4294 | +0.0640 |
| +0.50 | Home | 2.05 | +0.4049 | +0.3849 | **+0.0200** | 0.6853 | 0.6853 | +0.0000 |
| +0.75 | Home | 1.90 | +0.3936 | +0.3736 | **+0.0200** | 0.7311 | 0.6853 | +0.0457 |
| -0.75 | Home | 1.98 | -0.2577 | -0.2777 | **+0.0200** | 0.3744 | 0.4294 | -0.0550 |
| +0.00 | Home | 1.92 | +0.0804 | +0.0604 | **+0.0200** | 0.5574 | 0.5574 | -0.0000 |

*Key Numerical Finding:* On quarter lines, the buggy EPIC 74B formula distorted effective cover probability by treating partial wins as total wins or total pushes, and penalizing 200 bps of imaginary slippage on top of actual market prices. The remediated `exact_clv_engine` restores 100% mathematical precision.

---

## 6. Deliverable Artifacts

- `ODDS_V3_SCALED_RESULTS.md` & `reports/ODDS_V3_SCALED_RESULTS.md`
- `ODDS_V3_AH_RESULTS.csv` & `reports/ODDS_V3_AH_RESULTS.csv`
- `ODDS_V3_OU_RESULTS.csv` & `reports/ODDS_V3_OU_RESULTS.csv`
- `ODDS_V3_REGIME2_1XBET_BETS.csv` & `reports/ODDS_V3_REGIME2_1XBET_BETS.csv`
- `ODDS_V3_ABLATION.csv` & `reports/ODDS_V3_ABLATION.csv`
- `ODDS_V3_FINAL_VERDICT.md` & `reports/ODDS_V3_FINAL_VERDICT.md`
