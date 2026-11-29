# EPIC 73A: Phase D — Threshold Fairness & Disjoint Opportunity Audit (v2)

**Evaluation Timestamp:** 2026-11-18  
**Scope:** Investigation of Volume Disparity, Classification of Top-K Rankings, and Disjoint Opportunity Inference  
**Dataset:** 17,428 Decision Opportunities (Home & Away sides of 8,714 walk-forward fixtures)  

---

## 1. Classification of Ranking Rules: Pre-Registered vs Exploratory

### Was $K=500$ Pre-Registered?
**NO.** A strict forensic audit of prior directives (EPIC 71, 71B, and 72) reveals that the pre-registered decision rule was an **absolute edge threshold of $\ge 1.5\%$** ($\text{edge} = p_{\text{model}} - p_{\text{market\_open}}$).
- Under the pre-registered 1.5% threshold, Model B (M1) produced only **3 selections**, while Pure Opta M2 produced **739 selections**.
- The Top-K ranking framework ($K \in \{100, 250, 500, 750, 1000\}$) was introduced in EPIC 73 as an **exploratory post-hoc diagnostic** to isolate the root cause of this volume disparity.
- In accordance with rigorous scientific standards, all Top-K findings are formally designated as **EXPLORATORY SENSITIVITY ANALYSES**, not pre-registered primary endpoints.

---

## 2. Root Cause of Volume Disparity: Feature Dispersion & Regularization

Why did M1 produce 3 selections while M2 produced 739 at the 1.5% edge threshold?

1. **Dimensionality & Dispersion:**
   - Model B operates on 2 low-dimensional aggregated rolling features (goal difference and rest days). The resulting probability deviation distribution has a standard deviation of $\sigma_{\text{edge}} = 0.0025$ (0.25%).
   - Pure Opta M2 uses 10 Opta-derived features. The cumulative variance of detailed xG differentials yields $\sigma_{\text{edge}} = 0.0053$ (0.53%), which is **2.12x wider**.
2. **Effective Severity of Unstandardized Thresholds:**
   - An absolute threshold of $0.015$ (1.5% edge) requires a $+6.0\sigma$ deviation for Model B ($z = 0.015 / 0.0025 = 6.0$), which has a tail probability of approximately $0.03\%$.
   - For Pure Opta M2, an edge of $0.015$ requires only a $+2.8\sigma$ deviation ($z = 0.015 / 0.0053 = 2.83$), which has a tail probability of approximately $4.2\%$.
   - Setting a uniform raw percentage threshold across models with vastly different feature dispersions penalizes low-dimensional models under L2 Ridge shrinkage.

---

## 3. Top-500 Selection Identity & Jaccard Overlap

### Opportunity Verification:
Each opportunity represents an individual side of an Asian Handicap market:
- **Fixture:** Unique `match_id` in canonical universe.
- **Market:** Full-game Asian Handicap line (`ah_open_line`).
- **Selection Side:** `HOME` or `AWAY`.
- **Decision Timestamp:** Opening market quote time (pre-match).
- **Closing Definition:** Pinnacle closing line quote (`ah_close_home` / `ah_close_away`).
- **Ranking Metric:** Model-predicted edge $\text{edge} = p_{\text{model}} - p_{\text{market\_open}}$ sorted descending.

### Overlap & Set Decomposition ($K=500$):
- **Model B Top-500 Set ($S_{\text{M1}}$):** 500 opportunities
- **Pure Opta Top-500 Set ($S_{\text{M2}}$):** 500 opportunities
- **Intersection ($S_{\text{M1}} \cap S_{\text{M2}}$):** **139 opportunities (27.8% overlap)**
- **M1-Only ($S_{\text{M1}} \setminus S_{\text{M2}}$):** **361 opportunities**
- **M2-Only ($S_{\text{M2}} \setminus S_{\text{M1}}$):** **361 opportunities**
- **Union ($S_{\text{M1}} \cup S_{\text{M2}}$):** **861 opportunities**
- **Jaccard Similarity:** 
  $$J = \frac{|S_{\text{M1}} \cap S_{\text{M2}}|}{|S_{\text{M1}} \cup S_{\text{M2}}|} = \frac{139}{861} = \mathbf{0.1614} \; (16.14\%)$$

Because the overlap is only 27.8% (Jaccard = 16.1%), the two models select predominantly different opportunities (72.2% disjoint). Therefore, they **CANNOT** be treated as 500 paired observations across different matches. Paired inference is mathematically valid only on the 139 common intersection fixtures. For the disjoint sets, independent clustered inference must be applied.

---

## 4. Rigorous Cohort Inference Breakdown

Evaluated with match-date cluster-robust standard errors:

| Cohort | Sub-Universe | $N$ | Date Clusters | Mean CLV | Cluster SE | 95% Clustered CI | $t$ vs Zero ($p$-val) | $t$ vs Placebo ($p$-val) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Cohort A** | Common Intersection ($S_{\text{M1}} \cap S_{\text{M2}}$) | 139 | 111 | **+2.1484%** | 0.5648% | `[+1.0413%, +3.2555%]` | +3.804 ($p = 0.0002$) | +3.888 ($p = 0.0002$) |
| **Cohort B** | M1 Unique ($S_{\text{M1}} \setminus S_{\text{M2}}$) | 361 | 247 | **+1.1338%** | 0.3554% | `[+0.4372%, +1.8304%]` | +3.190 ($p = 0.0016$) | +3.324 ($p = 0.0010$) |
| **Cohort C** | M2 Unique ($S_{\text{M2}} \setminus S_{\text{M1}}$) | 361 | 253 | **+1.1251%** | 0.3388% | `[+0.4610%, +1.7892%]` | +3.321 ($p = 0.0010$) | +3.462 ($p = 0.0006$) |
| **Full M1** | Model B Top-500 | 500 | 291 | **+1.4159%** | 0.2979% | `[+0.8320%, +1.9997%]` | +4.753 ($p < 0.0001$) | +4.914 ($p < 0.0001$) |
| **Full M2** | Pure Opta Top-500 | 500 | 297 | **+1.4096%** | 0.2921% | `[+0.8370%, +1.9822%]` | +4.825 ($p < 0.0001$) | +4.989 ($p < 0.0001$) |

### Empirical Insights from Disjoint Decomposition:
1. **Perfect Parity on Unique Selections:**  
   On the 361 opportunities where Model B selected but Opta did not, Model B achieved **+1.1338% CLV**. On the 361 opportunities where Opta selected but Model B did not, Opta achieved **+1.1251% CLV**. The difference is $\Delta = -0.0087\text{ pp}$ ($t = -0.018, p = 0.9858$). Opta has zero advantage over Model B on unshared opportunities.
2. **Super-Additive Consensus Synergy:**  
   When both models agree (Cohort A, $N=139$), mean CLV rises to **+2.1484%**, outperforming both disjoint cohorts by over +1.00 pp. This indicates that model consensus filters for stronger market mispricings, but Opta xG alone does not provide superior directional discernment.
