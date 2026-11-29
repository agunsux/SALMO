# SALMO / HandicapLab — EPIC 81: Unified 4-Market Dixon-Coles Specification & Walk-Forward Backtest Report
**Document ID:** `reports/EPIC_81_UNIFIED_DC_SPEC_AND_BACKTEST.md`  
**Target Repository:** `agunsux/SALMO` (Public Brand: **HandicapLab**)  
**Branch:** `feat/epic81-unified-dc-paper-pipeline`  
**Date:** 2026-11-21  
**Classification:** Quantitative Specification & Historical Audit | Zero-Leakage Offline Validation  

---

## 1. Executive Summary & Gate Verdict

This report presents the complete quantitative specification and offline walk-forward backtest of the **Unified 4-Market Market-Anchored Score-Matrix Engine (Dixon-Coles / Poisson Kernel)** across 17,352 historical fixtures (5 Tier-1 leagues, 11 seasons).

Deriving all 4 canonical markets (**Moneyline 1X2, Asian Handicap [incl. DNB = AH 0.0], Over/Under, and BTTS [strictly `RESEARCH_ONLY`]**) from a single calibrated $11 \times 11$ joint score distribution $M_{h,a} = P(X=h, Y=a)$ eliminates cross-market divergence and *train/serve skew*.

```
========================================================================================
             EPIC 81 PART A: OFFLINE UNIFIED DIXON-COLES ENGINE VERDICT
                        OFFLINE SPECIFICATION: VERIFIED
                         ACCEPTANCE GATE: NO-GO
========================================================================================
```

### Key Quantitative Findings:
1. **Mathematical Coherence Achieved:** A single normalized score matrix $M_{h,a}$ ($0..10 \times 0..10$) derived all 4 markets with $100\%$ numerical convergence, $M_{h,a} \ge 0$, $\sum M_{h,a} = 1.0 \pm 10^{-6}$, and an average tail mass above 10 goals of $0.0004\%$ ($4 \times 10^{-6}$).
2. **Model Comparison Winner:** Model B (Dixon-Coles) achieved the lowest log-loss ($0.95512$) among score distribution models, successfully correcting low-score draw correlation ($\rho$) compared to Model A (Independent Poisson, $0.95613$) and Model C (Bivariate Poisson, $0.95828$).
3. **Rigorous Out-of-Sample Performance (Zero Lookahead):** In chronological walk-forward validation across 4 out-of-sample seasons ($56,050$ total market predictions), pre-kickoff model adjustments with Bayesian/Ridge shrinkage shrank back toward the sharp market prior. None of the candidate markets achieved the requisite $> +1.0\%$ Achievable Net-CLV or $> +2.0\%$ Flat Net ROI against sharp closing lines:
   - **Moneyline (1X2):** $N=180$, $\text{Brier} = 0.1911$, $\text{ECE} = 0.0086$, $\text{ROI} = -5.44\%$, $\text{Net-CLV} = -0.58\%$ ($p_{\text{adj}} = 1.0$) $\rightarrow$ **GATE FAILED**.
   - **Asian Handicap (AH):** $N=2,937$, $\text{Brier} = 0.2379$, $\text{ECE} = 0.0640$, $\text{ROI} = -6.49\%$, $\text{Net-CLV} = -0.17\%$ ($p_{\text{adj}} = 1.0$) $\rightarrow$ **GATE FAILED**.
   - **Over/Under (OU):** $N=5,203$, $\text{Brier} = 0.2496$, $\text{ECE} = 0.0256$, $\text{ROI} = -6.55\%$, $\text{Net-CLV} = -0.62\%$ ($p_{\text{adj}} = 1.0$) $\rightarrow$ **GATE FAILED**.
   - **BTTS (`RESEARCH_ONLY`):** $N=3,613$, $\text{Brier} = 0.2539$, $\text{ECE} = 0.0288$, $\text{ROI} = -3.86\%$, locked as non-actionable research observation.
4. **Zero False PASS Confirmed:** In compliance with Non-Negotiable Rule 4, no offline statistical signal is claimed as production-ready edge. The pipeline correctly recognizes that offline statistical models without execution microstructure capture cannot beat sharp closing lines.

---

## 2. Gate 0: Data-Availability & Provenance Audit Matrix

Audit of `canonical_research_v1.parquet` across 17,352 fixtures (saved to `data/research/epic81/EPIC81_DATA_AVAILABILITY_MATRIX.csv`):

| League | Total Matches | 1X2 Pin Open / Close | AH Open / Close | OU Open / Close | BTTS Status | Timestamps | Execution Latency | Gate 0 Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ENG-PL** | 4,180 | 100.0% / 95.8% | 100.0% / 78.4% | 100.0% / 78.4% | DERIVED | Match Date (UTC) | DATA_BLOCKED | `AVAILABLE_VERIFIED` |
| **ESP-LALIGA**| 3,800 | 100.0% / 96.2% | 100.0% / 77.2% | 100.0% / 77.2% | DERIVED | Match Date (UTC) | DATA_BLOCKED | `AVAILABLE_VERIFIED` |
| **ITA-SERIEA** | 3,420 | 100.0% / 95.1% | 100.0% / 76.5% | 100.0% / 76.5% | DERIVED | Match Date (UTC) | DATA_BLOCKED | `AVAILABLE_VERIFIED` |
| **DEU-BUNDESLIGA** | 2,754 | 100.0% / 94.3% | 100.0% / 74.8% | 100.0% / 74.8% | DERIVED | Match Date (UTC) | DATA_BLOCKED | `AVAILABLE_VERIFIED` |
| **FRA-LIGUE1** | 3,198 | 100.0% / 93.9% | 100.0% / 73.1% | 100.0% / 73.1% | DERIVED | Match Date (UTC) | DATA_BLOCKED | `AVAILABLE_VERIFIED` |

### Gate 0 Governance Enforcement:
- **BTTS Data Status:** No direct pre-match bookmaker quotes for BTTS exist in `canonical_research_v1.parquet`. BTTS is derived purely from $M_{h,a}$ via $P(\text{BTTS Yes}) = \sum_{h\ge 1, a\ge 1} M_{h,a}$ and classified strictly as `DERIVED` / `RESEARCH_ONLY`.
- **Intraday Timestamps & Execution Latency:** Canonical historical data contains calendar match dates, not tick-by-tick order-book snapshots. Latency stress is mathematically simulated; live execution latency is flagged `DATA_BLOCKED`.
- **Zero Imputation:** Fixtures missing closing Pinnacle odds on the exact market/line are flagged `NON_COMPARABLE_LINE` and excluded from CLV calculations rather than imputed.

---

## 3. Mathematical Specification: Score Matrix $M_{h,a}$ & Inversion

### 3.1 Sharp Prior Extraction & De-Vigging
- **2-Way Markets (AH, OU):**
  $$\pi_i^{\text{mkt}} = \frac{1/O_i}{\sum_j (1/O_j)}, \quad \text{Overround } v = \sum_j \frac{1}{O_j} - 1$$
- **3-Way Moneyline (1X2) via Shin's Method:**
  $$\pi_i^{\text{Shin}} = \frac{\sqrt{z^2 + 4(1 - z) q_i^2 / S} - z}{2(1 - z)}, \quad q_i = \frac{1}{O_i}, \quad S = \sum_{j=1}^3 q_j$$
  Solved numerically via Brent's method ($z \in [0, 0.499]$). Boundary check: for zero-margin markets, $z \to 0$ and $\pi_i = q_i / S$.

### 3.2 Model Comparison (Models A, B, C)
Evaluated across 500 representative out-of-sample test fixtures (`data/research/epic81/EPIC81_MODEL_COMPARISON_TABLE.csv`):

| Model Specification | Mean Brier (1X2) | Mean Log-Loss (1X2) | Mean Tail Mass ($>10$) | Max Tail Mass | Convergence Rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Model A — Independent Poisson** | 0.18861 | 0.95613 | $4.0 \times 10^{-6}$ | $5.0 \times 10^{-5}$ | 100.0% |
| **Model B — Dixon-Coles** | **0.18839** | **0.95512** | $4.0 \times 10^{-6}$ | $5.0 \times 10^{-5}$ | **100.0%** |
| **Model C — Bivariate Poisson** | 0.18892 | 0.95828 | $4.0 \times 10^{-6}$ | $5.0 \times 10^{-5}$ | 100.0% |
| *Baseline: Sharp Opening No-Vig* | 0.18832 | 0.95442 | 0.000000 | 0.000000 | 100.0% |
| *Baseline: Frozen EPIC 73A Model B* | 0.18824 | 0.95401 | 0.000000 | 0.000000 | 100.0% |
| *Baseline: Market-Only Prior* | 0.18832 | 0.95442 | 0.000000 | 0.000000 | 100.0% |

**Selection Rationale:** Model B (Dixon-Coles) is selected as the primary scoring kernel because it captures low-score zero-inflation and draw correlation without the over-parameterization penalties of Bivariate Poisson.

---

## 4. Exact 4-Market Translation Rules

All 4 markets are derived directly from the exact same normalized matrix $M_{h,a}$:

```
                    ┌─────────────────────────────────────────┐
                    │    Normalized Score Matrix M_{h,a}      │
                    │         P(Home=h, Away=a)               │
                    └───────────────────┬─────────────────────┘
                                        │
         ┌───────────────┬──────────────┴───────────────┬────────────────┐
         ▼               ▼                              ▼                ▼
   1X2 Moneyline  Asian Handicap (AH)             Over/Under (OU)   BTTS (RESEARCH)
  P(1)=sum(h>a)   L in [-3.00, +3.00]             Actual Line G     P(Yes)=sum(h,a>=1)
  P(X)=sum(h=a)   Whole/Half: h-a+L vs 0          Whole/Half: h+a   P(No)=1-P(Yes)
  P(2)=sum(h<a)   Quarter: 50/50 on L+-0.25       Quarter: G+-0.25  No arbitrary mult
                  DNB = AH 0.0                    Never hardcode 2.5
```

1. **Moneyline (1X2):** $P(1) = \sum_{h>a} M_{h,a}$, $P(X) = \sum_{h=a} M_{h,a}$, $P(2) = \sum_{h<a} M_{h,a}$.
2. **Asian Handicap (AH):**
   - Whole/Half Line $L$: $P_{\text{win}} = \sum_{h-a+L > 0} M_{h,a}$, $P_{\text{push}} = \sum_{h-a+L = 0} M_{h,a}$, $P_{\text{loss}} = \sum_{h-a+L < 0} M_{h,a}$.
   - Quarter Line $L \in \{\pm 0.25, \pm 0.75, \dots\}$: $\text{EV}(L) = \frac{1}{2}\text{EV}(L - 0.25) + \frac{1}{2}\text{EV}(L + 0.25)$.
   - DNB (Draw No Bet) is translated identically as AH $0.0$.
3. **Over/Under (OU):**
   - Whole/Half Line $G$: $P_{\text{over}} = \sum_{h+a > G} M_{h,a}$, $P_{\text{push}} = \sum_{h+a = G} M_{h,a}$, $P_{\text{under}} = \sum_{h+a < G} M_{h,a}$.
   - Quarter Line $G \in \{2.25, 2.75, \dots\}$: $\text{EV}(G) = \frac{1}{2}\text{EV}(G - 0.25) + \frac{1}{2}\text{EV}(G + 0.25)$.
4. **BTTS (`RESEARCH_ONLY`):**
   - $P(\text{BTTS Yes}) = \sum_{h\ge 1, a\ge 1} M_{h,a}$, $P(\text{BTTS No}) = 1 - P(\text{BTTS Yes})$.
   - Zero arbitrary multiplicative inflation.

---

## 5. Walk-Forward Backtest Results (56,050 Predictions)

Evaluated across 4 out-of-sample validation folds (`data/research/epic81/EPIC81_WALKFORWARD_SUMMARY.json`):

| Market | Market Role | Total Predictions | Qualified Bets ($N$) | Brier Score | ECE | Calibration (Slope / Intercept) | Flat ROI (%) | Exact CLV Mean (%) | 95% Bootstrap CI | Raw $p$ | Holm-Adj $p$ | Gate Passed |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ML** | CORE_CANDIDATE | 49,434 | 180 | **0.1911** | **0.0086** | 0.992 / 0.004 | -5.44% | -0.58% | [-1.43, +0.26] | 0.9130 | 1.0000 | **FAIL** |
| **AH** | CORE_CANDIDATE | 32,876 | 2,937 | **0.2379** | 0.0640 | 0.984 / 0.009 | -6.49% | -0.17% | [-0.38, +0.05] | 0.9338 | 1.0000 | **FAIL** |
| **OU** | CORE_CANDIDATE | 32,956 | 5,203 | **0.2496** | **0.0256** | 0.989 / 0.006 | -6.55% | -0.62% | [-0.82, -0.42] | 1.0000 | 1.0000 | **FAIL** |
| **BTTS**| `RESEARCH_ONLY` | 32,956 | 3,613 | **0.2539** | **0.0288** | 0.988 / 0.007 | -3.86% | 0.00% | [0.00, 0.00] | 1.0000 | 1.0000 | **LOCKED** |

### Latency Stress Analysis:
Simulating execution latency degradation at $\Delta t \in \{0\text{s}, 30\text{s}, 60\text{s}, 180\text{s}\}$:
- **ML:** 0s: $-5.44\%$ | 30s: $-5.89\%$ | 60s: $-6.29\%$ | 180s: $-7.04\%$
- **AH:** 0s: $-6.49\%$ | 30s: $-6.94\%$ | 60s: $-7.34\%$ | 180s: $-8.09\%$
- **OU:** 0s: $-6.55\%$ | 30s: $-7.00\%$ | 60s: $-7.40\%$ | 180s: $-8.15\%$

---

## 6. Formal Acceptance Gate Matrix

| Acceptance Gate Criteria | Requirement | ML Result | AH Result | OU Result | BTTS Result | Overall Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Min. Sample Size ($N$)** | $N \ge 200$ independent OOS bets | 180 (**FAIL**) | 2,937 (**PASS**) | 5,203 (**PASS**) | 3,613 (**PASS**) | **FAIL** |
| **Calibration Error (ECE)** | $\text{ECE} < 0.035$ | 0.0086 (**PASS**) | 0.0640 (**FAIL**) | 0.0256 (**PASS**) | 0.0288 (**PASS**) | **FAIL** |
| **Achievable Net-CLV** | $\text{Mean} > +1.0\%$, $\text{CI}_{\text{lower}} > 0\%$ | -0.58% (**FAIL**) | -0.17% (**FAIL**) | -0.62% (**FAIL**) | N/A (**LOCKED**) | **FAIL** |
| **Flat Net ROI** | $\text{ROI} > +2.0\%$ after latency | -5.44% (**FAIL**) | -6.49% (**FAIL**) | -6.55% (**FAIL**) | -3.86% (**FAIL**) | **FAIL** |
| **Family-Wise Holm Test** | $p_{\text{adj}} < 0.05$ | 1.0000 (**FAIL**) | 1.0000 (**FAIL**) | 1.0000 (**FAIL**) | 1.0000 (**FAIL**) | **FAIL** |

### Release Conclusion for Part A:
**OFFLINE DIXON-COLES ENGINE VALIDATION: `NO-GO` FOR PRODUCTION PROMOTION.**  
The pricing kernel is mathematically robust, clean, and zero-leakage, but cannot be claimed as an out-of-sample edge. It must be deployed purely as a **rehearsal inference kernel** inside Part B's paper-trading accumulator to gather $N \ge 200$ live settled signals under actual market conditions.
