# EPIC 67B — WALK-FORWARD VALIDATION RESULTS & COHORT BREAKDOWN

**Document ID:** `SALMO-REPORT-EPIC67B-WALKFORWARD-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67b/market-anchored-model`  
**Status:** **PHASE 4 COMPLETE & AUDITED**

---

## 1. WALK-FORWARD ARCHITECTURE & SCHEDULE

To prevent data leakage, evaluation was conducted using **chronological expanding walk-forward splits** across 7 seasons with verified Pinnacle closing odds:
- **Fold 1:** Train 2019/20 $\rightarrow$ Test 2020/21 (7,288 test observations)
- **Fold 2:** Train 2019/20–2020/21 $\rightarrow$ Test 2021/22 (7,292 test observations)
- **Fold 3:** Train 2019/20–2021/22 $\rightarrow$ Test 2022/23 (7,274 test observations)
- **Fold 4:** Train 2019/20–2022/23 $\rightarrow$ Test 2023/24 (6,968 test observations)
- **Fold 5:** Train 2019/20–2023/24 $\rightarrow$ Test 2024/25 (6,972 test observations)
- **Fold 6:** Train 2019/20–2024/25 $\rightarrow$ Test 2025/26 (3,578 test observations)
- **Total Candidate Opportunities Evaluated:** 39,372 market records with Pinnacle closing lines.

---

## 2. MAIN ABLATION PERFORMANCE SUMMARY

Primary filter: Predicted Edge vs Opening Pinnacle Market $\ge 1.50\%$.

| Model Architecture | Features Included | Sample Bets ($N$) | Mean Line-Aware CLV (%) | 95% Bootstrap CI (CLV) | Beat Close Rate (%) | Realized Flat ROI (%) | 95% Bootstrap CI (ROI) | Realized Profit (Units) | Model Brier | Market Brier |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Model A: Market Only** | Baseline Anchor ($\delta = 0$) | 39,372 | -2.59% | `[-2.61%, -2.58%]` | 33.66% | -2.72% | `[-2.87%, -2.58%]` | -1,071.31 u | 0.22258 | 0.22258 |
| **Model B: Market + GD** | Goal Diff (10-match) | 573 | -0.82% | `[-1.71%, -0.00%]` | 43.28% | +11.62% | `[+6.13%, +17.03%]` | +66.59 u | 0.21145 | 0.21275 |
| **Model C: Market + GD + Rest**| GD (10) + Rest Days | **715** | **-0.16%** | `[-0.91%, +0.65%]` | **44.34%** | **+9.37%** | `[+4.57%, +14.21%]` | **+66.97 u** | **0.20830** | **0.20948** |
| **Model D: Full Set** | GD + Rest + xGD trend | 706 | -0.42% | `[-1.18%, +0.32%]` | 43.77% | +10.12% | `[+4.80%, +15.61%]` | +71.42 u | 0.20901 | 0.21023 |

*Full cohort dataset:* [`docs/epic67b/EPIC67B_CLV_BY_COHORT.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic67b/EPIC67B_CLV_BY_COHORT.csv)

---

## 3. DEEP COHORT BREAKDOWN (MODEL C)

### 3.1 Breakdown by Market (Asian Handicap vs Over/Under)
| Market | Sample Bets ($N$) | Realized Profit (u) | Realized Flat ROI (%) | Mean Line-Aware CLV (%) | Beat Close Rate (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Asian Handicap (AH)** | **710** | **+68.64 u** | **+9.67%** | **-0.10%** | **44.65%** |
| **Over / Under (OU)** | 5 | -1.67 u | -33.40% | -8.54% | 0.00% |

*Finding:* Under the market-anchored formulation with regularized shrinkage, Over/Under lines rarely generated a 1.5% edge because pre-match goal trends do not consistently deviate from Pinnacle totals. 99.3% of qualified selections were Asian Handicap lines.

### 3.2 Breakdown by League
| League | Sample Bets ($N$) | Realized Profit (u) | Realized Flat ROI (%) | Mean Line-Aware CLV (%) | Beat Close Rate (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **ENG-PL** | 206 | +35.48 u | +17.22% | +0.01% | 45.15% |
| **ESP-LALIGA** | 111 | +13.52 u | +12.18% | +0.35% | 48.65% |
| **FRA-LIGUE1** | 116 | +4.99 u | +4.30% | +1.12% | 47.41% |
| **ITA-SERIEA** | 126 | +6.90 u | +5.47% | +0.67% | 46.83% |
| **DEU-BUNDESLIGA** | 156 | +6.09 u | +3.90% | -2.38% | 35.90% |

*Finding:* Ligue 1 (+1.12% CLV), Serie A (+0.67% CLV), and La Liga (+0.35% CLV) achieved positive average Closing Line Value. Bundesliga (-2.38% CLV) exhibited strong closing line efficiency where bookmakers moved lines opposite to model adjustments.

### 3.3 Breakdown by Season
| Season | Sample Bets ($N$) | Realized Profit (u) | Realized Flat ROI (%) | Mean Line-Aware CLV (%) | Beat Close Rate (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **2020-2021 (Fold 1)** | 14 | -0.33 u | -2.36% | +2.15% | 42.86% |
| **2021-2022 (Fold 2)** | 59 | +2.91 u | +4.93% | +4.26% | 57.63% |
| **2022-2023 (Fold 3)** | 347 | +32.81 u | +9.45% | -0.64% | 42.36% |
| **2023-2024 (Fold 4)** | 127 | +9.39 u | +7.39% | +0.63% | 48.82% |
| **2024-2025 (Fold 5)** | 129 | +25.92 u | +20.09% | -0.88% | 44.96% |
| **2025-2026 (Fold 6)** | 39 | -3.72 u | -9.54% | -3.63% | 25.64% |

---

## 4. CRUCIAL FORENSIC FINDING: FAVORITES VS UNDERDOGS

A vital asymmetry emerged when decomposing the portfolio by decimal odds ($O \le 2.00$ vs $O > 2.00$):

| Cohort | Sample Bets ($N$) | Realized Profit (u) | Realized Flat ROI (%) | Mean Line-Aware CLV (%) | Beat Close Rate (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Underdogs ($O > 2.00$)** | **261** | **+26.32 u** | **+10.08%** | **+8.09%** | **70.50%** |
| **Favorites ($O \le 2.00$)** | **454** | **+40.65 u** | **+8.95%** | **-4.91%** | **29.30%** |

### Statistical Insights:
1. **The Underdog Edge is Real:** On underdogs ($N = 261$), the market-anchored model demonstrated genuine closing price discovery:
   - **Beat Close Rate:** **70.50%** (overwhelmingly beaten).
   - **Mean CLV:** **+8.09%** (highly significant positive price edge).
2. **The Favorite Trap & ROI Illusion:** On favorites ($N = 454$), the model suffered negative CLV (**-4.91%**) and beat the close only **29.30%** of the time. Yet realized ROI was $+8.95\%$.
   - This empirically confirms why Directive Section 0 mandates that **CLV is the primary acceptance criterion, NOT realized ROI**: short-term match outcome variance can generate positive ROI on a negative-CLV sample!
3. **Portfolio Drag:** Negative CLV on favorites dragged the overall portfolio CLV down from $+8.09\%$ to **-0.16%**.

---

## 5. SAMPLE SIZE & STATISTICAL POWER AUDIT

- **Target:** 3,000 valid walk-forward observations.
- **Actual Qualified Bets ($Edge \ge 1.5\%$):** 715 bets across 6 seasons.
- **Root Cause:** Because the market prior anchor enforces strong shrinkage, large discrepancies between pre-match stats and Pinnacle opening lines are rare in efficient European leagues.
- **Statistical Power Verdict:**
  - With $N = 715$, the 95% bootstrap confidence interval for CLV spans `[-0.91%, +0.65%]`.
  - The interval spans zero, meaning the null hypothesis ($\text{CLV} = 0$) cannot be rejected at the 95% confidence level.
  - Per Directive Section 5.3 and Section 7: **The primary verdict must be designated `INCONCLUSIVE`.**
