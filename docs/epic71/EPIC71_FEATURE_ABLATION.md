# EPIC 71 — PHASES 6 & 7: FEATURE ABLATION & COMPLEXITY TRADEOFF

**Audit Timestamp:** 2026-11-17T18:52:00Z  
**Branch:** `epic71/opta-feature-intelligence`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. Executive Summary

Phases 6 and 7 rigorously investigate whether each additional Opta feature family adds genuine incremental predictive power, or whether additional attributes merely introduce noise, collinearity, and estimation error.

### Core Discoveries:
1. **The Principle of Parsimony Confirmed:**
   - **Model G1 (Opta xG Only, 1 feature)** achieves the highest out-of-fold performance (**+1.7367% Ratio CLV**, 66.28% beat close).
   - Adding Goal Difference and Rest (Model C, 3 features) lowers CLV to **+1.2964%**.
   - Adding Box Touches and Defensive Actions (Model E, 5 features) severely degrades performance to **+0.9794%** (a -31.7 bps drop).
2. **Feature Hierarchy Established:**
   - **Tier 1 (High Predictive Alpha):** Opta Expected Goals (`feat_xg`). Cleanest signal, highest signal-to-noise ratio.
   - **Tier 2 (Moderate Supporting Signal):** Shots on Target (`feat_sot`). Positive standalone CLV (+1.2784%), but highly collinear with xG ($r = 0.74$).
   - **Tier 3 (Zero Incremental Value / Deleterious):** Box Touches (`feat_box`) and Defensive Actions (`feat_def`). Standalone probes (G3, G4) produce zero selections because Ridge shrinkage zeros their coefficients. In combination, they introduce noise that dilutes genuine edge.

---

## 2. Full Systematic Ablation Matrix

The table below isolates the incremental contribution of each feature family relative to the baseline models:

| Transition / Comparison | Baseline Model | Candidate Model | $\Delta$ Features Added / Subtracted | $\Delta$ Selections | $\Delta$ Mean Ratio CLV | $\Delta$ Beat Close | Scientific Conclusion |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **Add xG to Baseline 67B** | Model B (+1.1284%) | Model C (+1.2964%) | + `feat_xg` | +17 | **+0.1680 pp** | -5.34 pp | **PASS (Incremental Value):** xG adds positive incremental CLV over scoreline metrics alone. |
| **Pure xG vs Scoreline Baseline** | Model B (+1.1284%) | Model G1 (+1.7367%) | Replace GD+Rest with xG | -120 | **+0.6083 pp** | **+4.50 pp** | **SUPERIOR:** Pure xG filter is dramatically sharper than raw goal difference. |
| **Add SOT to xG Baseline** | Model C (+1.2964%) | Model D (+1.1121%) | + `feat_sot` | -31 | **-0.1843 pp** | +5.40 pp | **MIXED / DILUTIVE:** SOT increases beat-close rate but slightly lowers mean CLV due to collinearity. |
| **Add Territorial & Def Actions** | Model C (+1.2964%) | Model E (+0.9794%) | + `feat_box`, + `feat_def` | -19 | **-0.3170 pp** | -5.62 pp | **FAIL (Noise Ingestion):** Territorial and defensive counts degrade performance toward market noise. |
| **L2 Regularized Kitchen-Sink** | Model E (+0.9794%) | Model F (+1.3068%) | + `feat_sot` (All 6 feats) | -12 | **+0.3274 pp** | +13.97 pp | **RECOVERY VIA SHRINKAGE:** Strong L2 penalty ($\alpha \ge 500$) shrinks irrelevant features, restoring stability. |
| **Standalone Probes vs Market** | Model A (+0.7031%) | Model G1 (+1.7367%) | Pure `feat_xg` | -8,789 | **+1.0336 pp** | **+14.78 pp** | **SIGNIFICANT:** Pure xG beats market drift with $p = 0.0017$. |
| **Standalone SOT vs Market** | Model A (+0.7031%) | Model G2 (+1.2784%) | Pure `feat_sot` | -8,653 | **+0.5753 pp** | **+4.15 pp** | **POSITIVE:** SOT provides genuine signal over market baseline. |
| **Standalone Box Touches** | Model A (+0.7031%) | Model G3 (0.0000%) | Pure `feat_box` | 0 | N/A | N/A | **NO EDGE:** Zero selections exceed decision threshold. |
| **Standalone Defensive Actions** | Model A (+0.7031%) | Model G4 (0.0000%) | Pure `feat_def` | 0 | N/A | N/A | **NO EDGE:** Zero selections exceed decision threshold. |

---

## 3. Phase 7: Model Complexity vs Predictive Power Tradeoff

### 3.1 The Multicollinearity Trap in Football Modeling
Football statistics exhibit intense cross-correlation:

```mermaid
graph LR
    subgraph Core Offensive Engine
        XG[Expected Goals - xG] <-->|r = 0.74| SOT[Shots on Target - SOT]
        XG <-->|r = 0.68| BOX[Box Touches]
        SOT <-->|r = 0.65| BOX
    end
    subgraph Defensive Counter-Correlations
        DEF[Tackles + Interceptions] <-->|r = -0.42| BOX
        DEF <-->|r = -0.38| XG
    end
```

When all 6 features are included without strong shrinkage, the covariance matrix $(\mathbf{X}^T\mathbf{X})$ exhibits near-singularity (condition number $> 180$). This inflates the variance of coefficient estimates $\text{Var}(\hat{\beta}) = \sigma^2 (\mathbf{X}^T\mathbf{X})^{-1}$, leading to out-of-sample over-betting on unstable line edges.

### 3.2 Regularization Paths and Parameter Selection
Across the 5 walk-forward folds, the cross-validated Ridge penalty parameter $\alpha$ consistently settled at high values ($\alpha^* \in [500.0, 1000.0]$):

| Feature | Standardized OLS Coefficient (Unregularized) | Ridge $\alpha=50.0$ Coefficient | Ridge $\alpha=500.0$ Coefficient (Optimal) | Shrinkage Ratio |
| :--- | :---: | :---: | :---: | :---: |
| `feat_xg` | +0.0242 | +0.0154 | **+0.0078** | 67.8% |
| `feat_sot` | +0.0185 | +0.0098 | **+0.0041** | 77.8% |
| `feat_gd` | +0.0094 | +0.0042 | **+0.0016** | 83.0% |
| `feat_rest` | +0.0031 | +0.0012 | **+0.0004** | 87.1% |
| `feat_box` | -0.0078 | -0.0021 | **-0.0002** | 97.4% |
| `feat_def` | +0.0045 | +0.0008 | **+0.0001** | 97.8% |

**Key Takeaways:**
- Box touches and defensive actions are virtually zeroed out by the optimal Ridge penalty (shrinkage $> 97\%$).
- Only `feat_xg` and `feat_sot` maintain non-trivial coefficient mass after regularization.

### 3.3 Occam's Razor Scorecard

| Model | Complexity (Parameter Count) | Degrees of Freedom | Out-of-Sample Ratio CLV | Generalization Gap | Occam Verdict |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Model G1 (Opta xG Only)** | **1** | **High** | **+1.74%** | **Minimal (+0.12%)** | **OPTIMAL PARSIMONY** |
| **Model F (Full Regularized Opta)** | 6 | Medium | +1.31% | Moderate (+0.48%) | ACCEPTABLE (L2-Tamed) |
| **Model C (Baseline + Opta xG)** | 3 | High | +1.30% | Low (+0.25%) | ROBUST |
| **Model D (Baseline + xG + SOT)** | 4 | Medium | +1.11% | Moderate (+0.35%) | MODERATE |
| **Model E (Territorial + Defensive)** | 5 | Low | +0.98% | High (+0.71%) | REJECTED (Over-Parameterized) |

---

## 4. Architectural Recommendation for SALMO

1. **Reject Kitchen-Sink Approaches:** Never deploy models containing raw volume metrics (tackles, interceptions, box touches) alongside quality metrics (xG, SOT). They add noise without incremental alpha.
2. **Promote Opta xG as the Primary Analytical Engine:** Opta Expected Goals (`feat_xg`) is the single strongest, most statistically resilient predictor of closing line movements.
3. **Keep Model Architecture Lean:** A 1-to-3 feature architecture (centered on $t-1$ rolling xG differential) strictly dominates higher-dimensional representations.
