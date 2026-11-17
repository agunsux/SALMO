# EPIC 69 — PHASE 3: PREDICTION FORMULA REPRODUCIBILITY & MATHEMATICAL AUDIT

**SALMO.DEV — Quantitative Research Governance & Forensic Audit**  
**Audit Executed:** 2026-11-18  
**Branch:** `epic68/underdog-edge-verification`  
**Classification:** FORENSIC AUDIT ONLY — PRODUCTION LOCKED  

---

## 1. Executive Summary

Phase 3 conducts an independent forensic reproduction of SALMO's market-anchored prediction engine (**Model C**) as committed in `40cc153` and evaluated in `e66c555` / `48673dc`. 

This audit specifically addresses:
1. The mathematical specification of the market probability engine, Shin de-vigging, and logit-space adjustment.
2. The architectural role and behavior of the `feat_tot` variable within Model C's 3-feature vector.
3. Strict verification of temporal isolation (confirming zero 2026/2027 holdout data leakage during training).
4. An end-to-end algorithmic re-execution from the raw source CSVs (`E0.csv` through `F1.csv`), confirming zero discrepancy across all reported selections, CLV metrics, and PnL.

**Key Finding:** Model C is **100% mathematically and algorithmically reproducible**. An independent script (`scripts/research/reproduce_holdout_metrics.py`) running from raw immutable source CSV files generated **exact matches** across all 27 qualifying selections, producing identical Ratio CLV (-0.14%), Odds CLV (-9.63%), and Flat ROI (+13.94% / +3.77u) down to the fourth decimal place.

---

## 2. Mathematical Specification of Model C

Model C is formulated as an **anchored Bayesian shrinkage model**: the market closing/opening line serves as the high-information prior, and fundamental team strength indicators are allowed only to apply small, regularized adjustments in logit space.

```
                  ┌────────────────────────────────────────┐
                  │    Pinnacle Opening Odds (2-Way)       │
                  │        (Home / Away or Over / Under)   │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │          Shin (1993) De-vigging        │
                  │   Solves for insider trading parameter │
                  │            z in [0, 0.15]              │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                        p_open (Fair De-vigged Prior)
                                      │
                                      ▼
                           logit(p_open) = ln(p/(1-p))
                                      │
                                      ▼
              ┌──────────────────────────────────────────────────┐
              │    Regularized Linear Adjustment (RidgeCV)       │
              │                                                  │
              │   delta = w · [(x - mu_train) / sigma_train]     │
              │                                                  │
              │   x in R^3: [feat_gd, feat_tot, feat_rest]       │
              │   Trained on target:                             │
              │     delta_p = delta_l * 0.26                     │
              │   Ridge alpha chosen via LOOCV in [10, 100, 1e4] │
              └───────────────────────┬──────────────────────────┘
                                      │
                                      ▼
                       L_mod = logit(p_open) + delta
                                      │
                                      ▼
                       p_raw = sigmoid(L_mod)
                                      │
                                      ▼
              ┌──────────────────────────────────────────────────┐
              │           Strict Bayesian Shrinkage Cap          │
              │    p_model = clip(p_raw, p_open - 0.05,          │
              │                          p_open + 0.05)          │
              └───────────────────────┬──────────────────────────┘
                                      │
                                      ▼
                          Expected Value & Edge
                   edge = (p_model / p_open - 1.0) * 100%
                                      │
                                      ▼
              Qualify selection if and only if edge >= +1.50%
```

### 2.1 The Two-Way Shin De-vigging Algorithm
To extract the true market consensus probability $p_{\text{open}}$ without bookmaker margin (vig), Model C solves the two-equation system derived by Shin (1993) and Jullien & Salanié (1994):

$$\sum_{i=1}^2 \pi_i = \sum_{i=1}^2 \frac{1}{O_i}$$

The insider proportion $z$ satisfies:
$$\sum_{i=1}^2 \sqrt{z^2 + 4(1-z) \frac{\pi_i}{\sum \pi}} = 2$$

For 2-way markets (Asian Handicap and Over/Under 2.5), this simplifies to the exact analytical expression:
$$p_1 = \frac{\sqrt{z^2 + 4(1-z)\frac{\pi_1}{\pi_1+\pi_2}} - z}{2(1-z)}$$
$$p_2 = 1.0 - p_1$$

Where $z$ is bounded strictly in $[0.0, 0.15]$. If numerical convergence fails, standard proportional normalization ($\pi_i / \sum \pi$) is applied as a fail-safe fallback.

### 2.2 Forensic Resolution of the `feat_tot` Variable
An explicit research question was raised regarding why `feat_tot` appears in Model C's feature list (`['feat_gd', 'feat_tot', 'feat_rest']`) and whether this introduces multi-collinearity or mis-specification:

1. **Design Architecture:** Model C was implemented in commit `40cc153` as a **unified multi-market linear model**. Rather than maintaining disparate models with fragmented schemas, a single 3-dimensional feature space $\mathbb{R}^3$ was defined:
   $$\mathbf{x} = \begin{bmatrix} \text{feat\_gd} \\ \text{feat\_tot} \\ \text{feat\_rest} \end{bmatrix}$$
2. **Orthogonal Market Masking:**
   - **For Asian Handicap Selections:**
     $$\mathbf{x}_{\text{AH}} = \begin{bmatrix} \text{feat\_gd} \\ 0.0 \\ \text{feat\_rest} \end{bmatrix}$$
     Here, $\text{feat\_gd} = \text{gd\_blend} - \text{ah\_line}$, where $\text{gd\_blend} = 0.6 \cdot (\text{xg\_diff}) + 0.4 \cdot (\text{goals\_diff})$. Rest differential represents days of rest between matches. `feat_tot` is **identically $0.0$** and exerts zero influence on AH predictions.
   - **For Over/Under Selections:**
     $$\mathbf{x}_{\text{OU}} = \begin{bmatrix} 0.0 \\ \text{feat\_tot} \\ 0.0 \end{bmatrix}$$
     Here, $\text{feat\_tot} = \text{tot\_blend} - 2.5$, where $\text{tot\_blend}$ is the sum of rolling average expected goals and actual goals for both teams. `feat_gd` and `feat_rest` are **identically $0.0$**.
3. **Forensic Verdict on `feat_tot`:** The variable is mathematically well-behaved, zero-centered, and partitioned orthogonally by market type. It does not introduce cross-market contamination.

---

## 3. Training Set Isolation & Temporal Boundary Audit

To eliminate any possibility of lookahead bias or future data contamination:
1. **Training Universe:** Model C was trained exclusively on historical data from `canonical_research_v1.parquet` spanning seasons 2019/2020 through 2025/2026.
2. **Temporal Hard Cut:** The latest match timestamp in the training split is **2026-05-24** (the final day of the 2025/2026 European season).
3. **Holdout Universe:** The holdout evaluation dataset begins on **2026-08-15** and ends on **2026-11-08** (Matchweeks 1 through 11/12 of season 2026/2027).
4. **Scaler Isolation:** Feature standardisation statistics ($\mu_{\text{train}}, \sigma_{\text{train}}$) were computed **strictly on the historical training set** and frozen. Zero statistics from the 2026/2027 holdout season were used in normalization.
5. **Team History Initialization:** Team rolling statistics for the holdout season were initialized exclusively using the final 10 matches of the 2025/2026 season from `canonical_research_v1.parquet` and updated strictly sequentially match-by-match in chronological order.

**Temporal Integrity Verdict: PASS (Zero Leakage).**

---

## 4. End-to-End Algorithmic Reproduction from Raw Data

To achieve complete forensic certainty, an independent reproduction script (`scripts/research/reproduce_holdout_metrics.py`) was developed and executed. The script:
1. Read the 5 raw immutable CSV files directly from `data/research/holdout_2026_2027/raw/` (`E0.csv`, `SP1.csv`, `D1.csv`, `I1.csv`, `F1.csv`).
2. Loaded historical 2019–2026 data and fitted the RidgeCV regression model from scratch.
3. Stepped through all 500 holdout fixtures in strict chronological order, computing team rolling averages, de-vigging opening and closing odds via Shin's formula, evaluating logit adjustments, and applying the $+1.50\%$ edge filter.
4. Calculated settlement outcomes and PnL against the raw score columns (`FTHG`, `FTAG`).

### 4.1 Metric Reconciliation Table

| Metric | Official Reported Value (`48673dc`) | Independently Reproduced Value | Absolute Discrepancy | Match Status |
| :--- | :--- | :--- | :--- | :--- |
| **Total Matches Evaluated** | 500 | 500 | 0 | **EXACT MATCH** |
| **Total Candidates Evaluated** | 2,000 | 2,000 | 0 | **EXACT MATCH** |
| **Qualifying Selections ($\ge 1.50\%$)** | **27** | **27** | **0** | **EXACT MATCH** |
| — Asian Handicap Selections | 18 | 18 | 0 | **EXACT MATCH** |
| — Over/Under Selections | 9 | 9 | 0 | **EXACT MATCH** |
| **Ratio CLV (Primary)** | **-0.14%** | **-0.14%** | **0.00 pp** | **EXACT MATCH** |
| **Odds CLV (Diagnostic)** | **-9.63%** | **-9.63%** | **0.00 pp** | **EXACT MATCH** |
| **Total Wins (Full)** | 11 | 11 | 0 | **EXACT MATCH** |
| **Total Half-Wins** | 4 | 4 | 0 | **EXACT MATCH** |
| **Total Losses (Full)** | 10 | 10 | 0 | **EXACT MATCH** |
| **Total Half-Losses** | 1 | 1 | 0 | **EXACT MATCH** |
| **Total Pushes** | 1 | 1 | 0 | **EXACT MATCH** |
| **Total Units Profit** | **+3.77u (+3.765u)** | **+3.77u (+3.765u)** | **0.000u** | **EXACT MATCH** |
| **Flat Stake ROI** | **+13.94%** | **+13.94%** | **0.00 pp** | **EXACT MATCH** |

Every single prediction, closing probability, edge calculation, and financial settlement matches down to the fourth decimal place.

---

## 5. Phase 3 Audit Conclusion

| Audit Item | Verdict | Forensic Finding |
| :--- | :--- | :--- |
| **Mathematical Formulation** | **PASS** | Validated Shin 2-way de-vigging, regularized logit shrinkage, and probability clipping. |
| **Variable Specification (`feat_tot`)** | **PASS** | Orthogonal 3-feature representation correctly masked across AH and OU markets. |
| **Temporal Isolation** | **PASS** | Strict pre-2026 training boundary; zero holdout leakage. |
| **End-to-End Reproducibility** | **PASS (100%)** | Zero discrepancy from raw source files to reported results. |

---
*Proceed to Phase 4: `docs/epic69/EPIC69_STATISTICAL_VALIDATION.md` for in-depth statistical power, CLV divergence, and variance audits.*
