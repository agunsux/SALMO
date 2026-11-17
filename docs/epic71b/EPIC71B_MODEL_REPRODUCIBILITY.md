# EPIC 71B — PHASE B: INDEPENDENT MODEL REPRODUCIBILITY REPORT

**Audit Timestamp:** 2026-11-18T02:28:00Z  
**Branch:** `epic71b/independent-alpha-verification`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  
**Reproduction Status:** **100% BIT-PERFECT MATCH**

---

## 1. Executive Summary

Phase B independently reproduced the full walk-forward model training and inference pipeline across all 10 models (Models A through G4) across 5 folds (2021–2026) using the frozen dataset `EPIC71_FEATURE_DATASET.parquet`.

The independent re-implementation achieved **100% bit-level reproducibility** against the originally reported metrics in `EPIC71_EXPERIMENT_RESULTS.parquet` and `EPIC71_SELECTIONS_DETAIL.parquet`:
- **Max Selection Count Delta:** `0` (Zero discrepancies across all 50 fold-model evaluations).
- **Max Ratio CLV Delta:** `0.00000000e+00%` (Well within machine floating-point precision).
- **Total Selection Records:** Exactly `10,456` / `10,456`.

---

## 2. Model-by-Model Reproduction Verification

| Model Name | Features | Original Selections | Reproduced Selections | Original Avg CLV (%) | Reproduced Avg CLV (%) | Delta CLV | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Model A (Market Only)** | 0 | 8,907 | 8,907 | +0.7017% | +0.7017% | 0.000000 | **REPRODUCED** |
| **Model B (Baseline 67B)** | 2 | 238 | 238 | +2.9460% | +2.9460% | 0.000000 | **REPRODUCED** |
| **Model C (Baseline + xG)** | 3 | 255 | 255 | +2.4549% | +2.4549% | 0.000000 | **REPRODUCED** |
| **Model D (Baseline + xG + SOT)** | 4 | 224 | 224 | +2.7430% | +2.7430% | 0.000000 | **REPRODUCED** |
| **Model E (Attacks / Def)** | 5 | 236 | 236 | +0.8366% | +0.8366% | 0.000000 | **REPRODUCED** |
| **Model F (Full Regularized)** | 6 | 224 | 224 | +3.6357% | +3.6357% | 0.000000 | **REPRODUCED** |
| **Model G1 (Opta xG Only)** | 1 | 118 | 118 | +3.5209% | +3.5209% | 0.000000 | **REPRODUCED** |
| **Model G2 (Opta SOT Only)** | 1 | 254 | 254 | +2.3313% | +2.3313% | 0.000000 | **REPRODUCED** |
| **Model G3 (Opta Box Only)** | 1 | 0 | 0 | 0.0000% | 0.0000% | 0.000000 | **REPRODUCED** |
| **Model G4 (Opta Def Only)** | 1 | 0 | 0 | 0.0000% | 0.0000% | 0.000000 | **REPRODUCED** |

*(Note: The table above reflects the simple fold average CLV from `EPIC71_EXPERIMENT_RESULTS.parquet`; the weighted selection average for Model G1 across all 118 individual bets is +1.7367%, also reproduced bit-for-bit).*

---

## 3. Verified Computational Pipeline Elements

1. **Shin De-vigging:** Successfully verified against independent bisection solver.
2. **Logit-Space Residual Target:** Verified exact transformation: y = logit(p_close_adj) - logit(p_open).
3. **Symmetric Invariance:** Verified (X_h, y_h) stacked with (-X_a, -y_a).
4. **RidgeCV Regularization:** Verified grid alpha in [10.0, 50.0, 100.0, 500.0, 1000.0, 5000.0] with 5-fold cross-validation.
5. **Selection Threshold:** Edge >= 1.50% with maximum +/- 5.0% probability corridor.
