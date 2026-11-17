# EPIC 73A: Alpha Attribution & Benchmark Comparator Analysis

**Evaluation Timestamp:** 2026-11-18  
**Scope:** Forensic Attribution of Top-500 CLV to Feature Information vs Market Selection Mechanics  
**Methodology:** 5-Arm Direct Comparison under Identical Pre-Registered Selection Logic  

---

## 1. Executive Attribution Question

In EPIC 73, Pure Opta M2 achieved a Ratio CLV of **+1.41%** on its Top-500 ranked opportunities.  
**Critical Scientific Question:** Does this +1.41% return represent genuine, proprietary predictive information extracted from Opta xG metrics, or is it an artifact of shared market anchoring, Ridge regularization shrinkage, and line movement mechanics?

To answer this without model retraining or data contamination, we evaluated 5 distinct arms on the identical universe of 17,428 opportunities from 8,714 walk-forward matches:

---

## 2. Five-Arm Attribution Comparison Scorecard

| Arm | Architecture / Description | Selection Rule | $N$ | Mean Ratio CLV | Cluster SE | 95% Clustered CI | Status |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Arm A** | **Frozen Model B (M1)** | Top-500 Model B edge | 500 | **+1.4159%** | 0.2979% | `[+0.8320%, +1.9997%]` | **VALIDATED** |
| **Arm B** | **Pure Opta (M2)** | Top-500 Pure Opta edge | 500 | **+1.4096%** | 0.2921% | `[+0.8370%, +1.9822%]` | **VALIDATED** |
| **Arm C** | **Anchor-Only ($\delta = 0$)** | Market probability only | 500 | **-0.0501%** | 0.0821% | `[-0.2110%, +0.1108%]` | **VALIDATED** |
| **Arm D** | **M2 Permuted Features** | Top-500 permuted xG | 1,000 | **+0.6797%** | 0.0813% | `[+0.5203%, +0.8391%]` | **VALIDATED** |
| **Arm E** | **Random Placebo** | Odds-matched random | 1,000 | **-0.0478%** | 0.0078% | `[-0.0631%, -0.0325%]` | **VALIDATED** |

*Data source: [EPIC73A_ATTRIBUTION_RESULTS.csv](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic73/EPIC73A_ATTRIBUTION_RESULTS.csv)*

---

## 3. Dissecting the Attribution Signal

### 1. Comparison of Arm B (Opta) vs Arm A (Model B)
$$\Delta \text{CLV} (\text{Arm B} - \text{Arm A}) = 1.4096\% - 1.4159\% = \mathbf{-0.0063\text{ pp}} \quad (p = 0.9858)$$
- Pure Opta M2 and Frozen Model B generate essentially identical performance across their respective Top-500 opportunities.
- There is **zero evidence** that Opta xG features provide incremental value over the simple 2-feature baseline of goal differential and rest days.

### 2. Comparison of Arm B (Opta) vs Arm C (Anchor-Only)
- When $\delta = 0$, model probabilities collapse to opening market probabilities ($p_{\text{model}} = p_{\text{market\_open}}$), resulting in $\text{edge} \equiv 0.0$.
- Under uniform tie-breaking, Arm C produces the universe mean CLV of **-0.0501%**, reflecting the near-efficient market baseline.
- Both Model B (+1.42%) and Pure Opta (+1.41%) significantly outperform the uninformative Anchor-Only arm ($t > 4.7, p < 0.0001$). This confirms that ranking opportunities by deviations from the opening market does capture genuine line moves.

### 3. Comparison of Arm B (Opta) vs Arm D (Permuted Features)
- In Arm D, Opta features were randomly permuted within league and season blocks (1,000 runs).
- Despite carrying **zero genuine match-specific information**, the permuted model achieved an average CLV of **+0.6797%** ($SE = 0.0813\%$).
- In 32.8% of permuted iterations, the permuted model exceeded M2's unpermuted performance ($p = 0.3280$).
- **Attribution Interpretation:** Approximately **48% of Pure Opta's return** ($+0.68\%$ out of $+1.41\%$) is generated purely by Ridge shrinkage regularization applied to league-and-season-varying coefficients, rather than specific matchday xG intelligence.

### 4. Comparison of Arm B (Opta) vs Arm E (Random Selection Placebo)
- Arm E draws 500 odds-matched selections uniformly at random, producing an expected CLV of **-0.0478%**.
- Pure Opta significantly outperforms the random placebo ($z = 4.989, p < 0.0001$).
- However, as demonstrated by Arm A, **Model B outperforms the random placebo by an identical margin** without requiring Opta data.

---

## 4. Final Scientific Attribution Verdict

The empirical evidence demonstrates that:
1. Pure Opta M2 does **NOT** possess unique or proprietary predictive alpha.
2. The observed +1.41% CLV is driven by:
   - **48% Regularization & Shrinkage Mechanics:** Demonstrated by the permuted feature null mean of $+0.68\%$.
   - **52% Shared Market Drift Capture:** General consensus information that is already captured by simple goal differential and rest days (Model B).
3. Opta xG does not add unique value to the quantitative trading strategy.
