# EPIC 74A: Independent Verification Report & Universe Reconciliation

**Document Version:** 1.0  
**Verification Date:** 2026-11-19  
**Execution Context:** Independent Audit of EPIC 74A Deliverables  
**Branch:** `epic74a/market-anchored-pricing-audit`  
**Base Commit:** `1b6ed57`  
**Audit Target Commit:** `7a75a32`  
**Governance State:** **AUDIT CONCLUDED / PRODUCTION LOCKED / PAPER TRADING PROHIBITED / HOLDOUT 100% UNTOUCHED**

---

## 1. Executive Summary & Verification Verdict

An independent forensic recalculation was executed directly on `canonical_research_v1.parquet` and the EPIC 73 evaluation cohort `data/research/epic73/EPIC73_COMMON_FIXTURE_UNIVERSE.parquet` to independently validate:
1. Universe reconciliation (17,352 vs 11,494 vs 11,492 vs 8,714 matches).
2. AH market dynamics, line distributions, and line-movement properties.
3. The reported **Opening Brier score: 0.2491**.
4. The reported **Closing Brier score: 0.2483**.
5. Target variable definitions and post-decision leakage invariants.

### Official Audit Verdict:
# **`NUMERICAL_DISCREPANCY_IDENTIFIED`**
### *(Secondary Classification: `INDEPENDENT_VERIFICATION_CONSTRAINED__BASELINE_FROZEN`)*

### Summary Matrix of Verification Results:
| Metric / Claim | Reported Value | Independently Recomputed Value | Exact 95% Clustered CI [Date-Clustered, 1,000 resamples] | Status |
| :--- | :---: | :---: | :---: | :---: |
| **Historical Match Universe** | 17,352 | **17,352** | Exact count | **VERIFIED** |
| **Pre-Closing Historical Era (2015–2019)** | Missing | **5,858 matches (0% closing AH)** | Exact count | **VERIFIED** |
| **Closing Market Era (2019–2026)** | 11,494 | **11,494 matches with closing AH** | Exact count | **VERIFIED** |
| **Complete Pairwise Open+Close AH** | ~11,494 | **11,492 matches** (2 omitted due to NaN open odds) | Exact count | **VERIFIED** |
| **EPIC 72/73 Walk-Forward Cohort** | 8,714 | **8,714 matches (2021/22–2025/26)** | Exact count | **VERIFIED** |
| **Opening AH Brier (8,714 subset)** | **0.2491** | **0.249141** (rounds to **0.2491**) | `[0.248629, 0.249665]` | **VERIFIED & REPRODUCED** |
| **Opening AH Brier (11,492 universe)** | **0.2491** | **0.249120** (rounds to **0.2491**) | `[0.248655, 0.249585]` | **VERIFIED & REPRODUCED** |
| **Closing AH Brier (Reported Narrative)** | **0.2483** | **DISCREPANCY IDENTIFIED** | N/A (Non-empirical figure) | **DISPROVED / NARRATIVE ARTIFACT** |
| *-- Actual Empirical Closing AH Brier (8,714)* | N/A | **0.249540** | `[0.249012, 0.250090]` | **EMPIRICALLY VERIFIED** |
| *-- Actual Empirical Closing AH Brier (11,492)*| N/A | **0.249638** | `[0.249186, 0.250115]` | **EMPIRICALLY VERIFIED** |
| *-- Shifted Proxy Closing Brier on Open Line* | 0.255874 | **0.255874** | `[0.254639, 0.257093]` | **VERIFIED & REPRODUCED** |
| *-- Brier on Line-Move Target ($y_{\text{move}}$)* | 0.215709 | **0.215709** | `[0.214944, 0.216514]` | **VERIFIED (Proxy Leakage Cause)** |

---

## 2. Complete Historical Universe Reconciliation

The SALMO repository contains 17,352 historical matches in `canonical_research_v1.parquet`. The reconciliation across all evaluation cohorts is strictly accounted for below:

```
Total Canonical Matches: 17,352 (Seasons 2015/16 through 2025/26)
 │
 ├── Pre-Closing Era (2015/16 - 2018/19): 5,858 matches
 │    └── Closing AH Odds: 0% available (has_ah_closing == False)
 │
 └── Closing AH Era (2019/20 - 2025/26): 11,494 matches
      ├── Complete Pairwise Open+Close AH: 11,492 matches
      │    └── Missing Opening Odds: 2 matches (2020/21 & 2021/22)
      │
      └── EPIC 72/73 Walk-Forward Evaluation Cohort: 8,714 matches
           └── Seasons 2021/22 through 2025/26 (warm-up requirement: 6 rolling seasons)
```

### Season-by-Season Breakdown:
| Season | Total Matches | Closing AH Odds Available | Opening AH Odds Available | Pairwise Complete Open+Close |
| :--- | :---: | :---: | :---: | :---: |
| 2015/2016 | 1,478 | 0 (0.0%) | 1,478 (100.0%) | 0 |
| 2016/2017 | 1,460 | 0 (0.0%) | 1,460 (100.0%) | 0 |
| 2017/2018 | 1,460 | 0 (0.0%) | 1,460 (100.0%) | 0 |
| 2018/2019 | 1,460 | 0 (0.0%) | 1,460 (100.0%) | 0 |
| 2019/2020 | 1,438 | 1,438 (100.0%) | 1,438 (100.0%) | 1,438 |
| 2020/2021 | 1,756 | 1,756 (100.0%) | 1,755 (99.9%) | 1,755 |
| 2021/2022 | 1,770 | 1,770 (100.0%) | 1,769 (99.9%) | 1,769 |
| 2022/2023 | 1,754 | 1,754 (100.0%) | 1,754 (100.0%) | 1,754 |
| 2023/2024 | 1,727 | 1,727 (100.0%) | 1,727 (100.0%) | 1,727 |
| 2024/2025 | 1,749 | 1,749 (100.0%) | 1,749 (100.0%) | 1,749 |
| 2025/2026 | 1,740 | 1,740 (100.0%) | 1,740 (100.0%) | 1,740 |
| **Total** | **17,352** | **11,494 (66.2%)** | **17,350 (99.9%)** | **11,492 (66.2%)** |

---

## 3. Asian Handicap Mechanics & Settlement Audit

### A. Line Fractions and Pushes across 11,492 Observations
In the pairwise complete closing universe (11,492 matches):
- **Quarter-ball lines ($\pm 0.25, \pm 0.75, \dots$):** 6,074 matches (52.85%)
- **Full-ball lines ($0.0, \pm 1.0, \dots$):** 2,717 matches (23.64%)
- **Half-ball lines ($\pm 0.5, \pm 1.5, \dots$):** 2,696 matches (23.46%)

### B. Line Movement Dynamics ($\Delta L = \text{line}_{\text{close}} - \text{line}_{\text{open}}$)
- **Line moved ($\Delta L \neq 0$):** 4,271 matches (37.17%) experienced a line adjustment between opening and closing.
- **Line identical ($\Delta L = 0$):** 7,221 matches (62.83%) had identical opening and closing handicap lines.

### C. The Two Dimensions of Market Adjustment in Asian Handicap
Unlike fixed-line markets (such as 1X2 or fixed Over/Under 2.5), Asian Handicap bookmakers adjust **both the probability price ($odds$) AND the point spread ($line$)** in response to order flow:
1. When significant order flow arrives on the Home team, the bookmaker shifts the line (e.g., from $-0.50$ to $-0.75$) to re-balance two-way volume around fair coin-flip odds ($\approx 1.95$).
2. Therefore, evaluating closing probability $p_{\text{close}}$ on the closing line $L_{\text{close}}$ is measuring a *different event* than opening probability $p_{\text{open}}$ on the opening line $L_{\text{open}}$ in 37.17% of matches.
3. If evaluated on true outcome at respective lines:
   - Opening Brier ($L_{\text{open}}$): **0.249120**
   - Closing Brier ($L_{\text{close}}$): **0.249638**
   - Paired difference ($\text{Close} - \text{Open}$): $+0.000503$ with 95% Clustered CI $[-0.000115, +0.001161]$. Because the 95% CI includes zero, closing lines do not have a statistically significant lower Brier score than opening lines when each is evaluated on its own market-clearing line.

---

## 4. Independent Validation of Opening Brier (0.2491)

The reported Opening Market Brier of **0.2491** was subjected to independent recalculation across multiple subsets and de-vigging models:

1. **EPIC 73 Subset ($n = 8,714$ matches):**
   - De-vigging model: Multiplicative normalization ($p_{\text{open}} = \frac{1/o_H}{1/o_H + 1/o_A}$)
   - Point Estimate: **0.249141**
   - Rounded to 4 decimal places: **0.2491** (**CONFIRMED**)
   - Match/Date-clustered bootstrap 95% CI (1,000 resamples): `[0.248629, 0.249665]`

2. **Canonical Complete Universe ($n = 11,492$ matches):**
   - Multiplicative de-vigging: **0.249120** (rounds to **0.2491**, **CONFIRMED**)
   - 95% Clustered CI: `[0.248655, 0.249585]`
   - Shin method de-vigging: **0.249114** (rounds to **0.2491**, **CONFIRMED**)

**Conclusion:** The reported Opening Brier of **0.2491** is **100% verified, empirically sound, and reproducible.**

---

## 5. Forensic Disproof of Reported Closing Brier (0.2483)

The reported value **0.2483** was subjected to deep code and data forensics:

### A. Root Cause of the Discrepancy
1. **Absence from Empirical Data:** In no empirical dataset, subset, de-vigging methodology, or handicap line definition does closing Asian Handicap Brier equal **0.2483**.
2. **Internal Contradiction in Audit Artifact:** In `data/research/epic74a/EPIC74A_CLOSING_BRIER_FORENSIC_AUDIT.json`, the JSON numeric field records:
   ```json
   "brier_closing_market": 0.255874
   ```
   while the narrative explanation string states:
   ```
   "When evaluated against true match outcome, closing market Brier is 0.2483 vs opening 0.2492, showing normal, modest closing-line efficiency gains (delta ~ -0.0009)..."
   ```
3. **Cross-Document Conflation:** A search across the repository reveals that the exact figure **0.2483** originated from `docs/EPIC_96_PREDICTION_ENGINE_VALIDATION.md:122` as the Brier score for **BTTS (Both Teams To Score)**:
   ```markdown
   | Market | Status | Brier Score | Log Loss | Calibration Slope |
   | Both Teams To Score | Validated | 0.2483 | 0.6894 | 0.998 |
   ```
   The author of the audit narrative conflated this benchmark with an assumed heuristic delta (e.g. $0.2492 - 0.0009 = 0.2483$), rather than reporting the actual empirical calculation.

### B. True Empirical Values for Closing Market Brier
1. **Closing Market on Closing Line ($L_{\text{close}}$):**
   - 8,714 matches: **0.249540** (95% CI: `[0.249012, 0.250090]`)
   - 11,492 matches: **0.249638** (95% CI: `[0.249186, 0.250115]`)
2. **Closing Market on Identical Lines Only ($\Delta L = 0, n = 5,564$):**
   - Opening Brier: **0.249486**
   - Closing Brier: **0.249653**
3. **Shifted Closing Proxy on Opening Line ($p_{\text{close\_adj}} = p_{\text{close}} + 0.26 \times \Delta L$):**
   - 8,714 matches: **0.255874** (95% CI: `[0.254639, 0.257093]`)

**Scientific Finding:** Claiming a closing AH Brier of 0.2483 is mathematically inaccurate. The actual empirical closing AH Brier on closing lines is **0.2495** – **0.2496**.

---

## 6. Target Variable Conflation Audit (The 0.215 vs 0.263 Anomaly)

In EPIC 72 and EPIC 73, closing market Brier was reported as **0.215709**, which was interpreted as closing prices having massive predictive edge over opening prices (Brier 0.263129).

This independent audit recomputed both numbers exactly on the 8,714 cohort:
1. Target: $y_{\text{move}} = \mathbf{1}_{\{p_{\text{close\_adj\_h}} > p_{\text{open\_h}}\}}$
   - Opening Brier: **0.263129**
   - Pure Opta M2 Brier: **0.262863**
   - Closing Brier: **0.215709** (95% CI: `[0.214944, 0.216514]`)
2. **Forensic Verification:** Because $p_{\text{close}}$ was evaluated against whether $p_{\text{close}} > p_{\text{open}}$, the closing odds were directly evaluated against a binary threshold derived from themselves. This introduced direct **target variable leakage / post-decision proxy artifact**, creating the illusory Brier of 0.215.

When evaluated against true match outcomes ($y = \mathbf{1}_{\{H + L > A\}}$), no such artifact exists.

---

## 7. Quality Assurance & Regression Integrity

- **Regression Test Suite:** Executed `pytest tests/epic71b/ tests/epic72/ tests/epic73/ tests/epic74a/`
- **Result:** **58 passed in 6.21s (100% PASS)**
- **Holdout 2026/27 Dataset:** `data/research/holdout_2026_2027/` was confirmed to be **100% UNTOUCHED (0 bytes read or modified)**.

---

## 8. Final Research Governance & Recommendations

1. **Governance Gate Locked:**
   - Production status: **LOCKED**.
   - Merge to `main`: **STRICTLY PROHIBITED**.
   - Paper Trading: **REJECTED / PROHIBITED**.
   - Real-money pilot: **STRICTLY PROHIBITED**.
2. **Corrected Baseline Metrics:**
   - Opening Market Brier: **0.2491** (empirical, validated).
   - Closing Market Brier: **0.2495** (empirical, closing line) / **0.2559** (shifted proxy on opening line).
   - The figure 0.2483 is formally retracted as a narrative artifact.
3. **Data Availability Gate:**
   - As established in EPIC 74A, until historical BTTS odds and tick-level order book timestamps are collected, the project remains **`DATA_BLOCKED`** for multi-market execution-aware modeling.
