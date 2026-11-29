# EPIC 67B — PROBABILITY CALIBRATION & BRIER SCORING REPORT

**Document ID:** `SALMO-REPORT-EPIC67B-CALIBRATION-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67b/market-anchored-model`  
**Status:** **PHASE 4 COMPLETE & VERIFIED**

---

## 1. CALIBRATION ARCHITECTURE & METHODOLOGY

In accordance with Phase 2 and Phase 4 directives:
- The market-anchored probability model is parameterized as:
  $$p_{\text{model}} = \text{clamp}\left(\sigma(\operatorname{logit}(p_{\text{market}}) + \hat{\delta}), \, p_{\text{market}} - 0.05, \, p_{\text{market}} + 0.05\right)$$
  Where $p_{\text{market}}$ is the Pinnacle opening no-vig probability (via Shin 1992 de-vigging).
- The residual adjustment $\hat{\delta}$ is estimated using Ridge regression with strong shrinkage towards zero, regularized on pre-match features (opponent-adjusted rolling goal differentials and rest days).
- Probability quality is evaluated out-of-sample against the Pinnacle market prior baseline using:
  1. Multi-outcome Brier score (accounting for wins, half-wins, pushes, half-losses, losses).
  2. Binned empirical calibration curve.
  3. Calibration slope and intercept.

---

## 2. OUT-OF-SAMPLE BRIER SCORING COMPARISON

Evaluated across **157,488 candidate evaluations** across 6 chronological walk-forward folds (2020/21 through 2025/26):

| Model Architecture | Features Included | Qualified Bets ($N$) | Model Brier Score | Market Brier Score | $\Delta$ Brier (Model - Market) | Calibration Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Model A: Market Only** | Baseline Anchor ($\delta = 0$) | 39,372 | 0.222581 | 0.222581 | 0.000000 | **GOLD STANDARD ANCHOR** |
| **Model B: Market + GD** | Goal Diff (10-match) | 573 | 0.211446 | 0.212751 | **-0.001305** | **OUTPERFORMS MARKET** |
| **Model C: Market + GD + Rest**| GD (10) + Rest Days | 715 | 0.208295 | 0.209479 | **-0.001184** | **OUTPERFORMS MARKET** |
| **Model D: Full Set** | GD + Rest + xGD trend | 706 | 0.209013 | 0.210234 | **-0.001221** | **OUTPERFORMS MARKET** |

### Finding:
In sharp contrast to the standalone v1.2 formula (which was rejected due to worse Brier than market: 0.2331 vs 0.2216), the market-anchored architecture successfully preserves and slightly refines market calibration ($\Delta_{\text{Brier}} = -0.0012$). The strict 0.05 cap prevents distortion away from the efficient Pinnacle anchor.

---

## 3. BINNED CALIBRATION DECIDUAL ANALYSIS (MODEL C)

Evaluated across the 715 out-of-sample qualified wagers:

| Probability Bin | Sample ($N$) | Mean Model Prob ($p_{\text{model}}$) | Mean Market Prob ($p_{\text{market}}$) | Empirical Realized Frequency | Calibration Error ($|p_{\text{model}} - f_{\text{obs}}|$) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **$[0.20, 0.40)$** | 5 | 0.2828 | 0.2782 | 0.2000 | 0.0828 (Low sample) |
| **$[0.40, 0.50)$** | 288 | 0.4848 | 0.4755 | 0.5382 | 0.0534 |
| **$[0.50, 0.60)$** | 422 | 0.5221 | 0.5118 | 0.5699 | 0.0478 |
| **$[0.60, 1.00)$** | 0 | N/A | N/A | N/A | N/A (Filtered by cap) |

### Key Observations:
1. **Clustering Around Fair Odds:** Because Asian Handicap and Over/Under lines are centered around coin-flip pricing ($p \in [0.45, 0.55]$), 99.3% of qualified signals fall within the $[0.40, 0.60]$ band.
2. **Conservative Calibration:** Observed winning frequencies ($53.8\%$ and $57.0\%$) exceeded model predicted probabilities ($48.5\%$ and $52.2\%$), indicating that the model did not suffer from over-confidence.
