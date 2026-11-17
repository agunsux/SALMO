# EPIC 73A: Phase B — Common Fixture Comparison & Paired Calibration Report (v2)

**Evaluation Timestamp:** 2026-11-18  
**Scope:** Reconciled Brier Score, Log Loss, and Closing Market Calibration on Common Fixture Universe  
**Dataset:** 8,714 Out-of-Sample Walk-Forward Matches across 5 Seasons (916 Match Date Clusters)  
**Primary Finding:** M2 significantly outperforms the Opening Market prior ($p = 0.0049$), but does NOT outperform the Closing Market prior ($p = 0.0000$), and fails to achieve statistically significant calibration superiority over Frozen Model B ($p = 0.1202$).

---

## 1. Discrepancy Investigation & Forensic Audit

In the initial textual presentation of EPIC 73, an apparent numerical inconsistency was identified:
- Reported M0: `0.220006`
- Reported M1: `0.220006` vs `0.219966`
- Reported M2: `0.219853`
- Reported M2 − M0: `-0.000266`
- Reported M2 − M1: `-0.000113`

### Forensic Root Cause:
Direct extraction from [EPIC73_COMMON_FIXTURE_UNIVERSE.parquet](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic73/EPIC73_COMMON_FIXTURE_UNIVERSE.parquet) confirms the exact ground-truth values:

| Model Indicator | True Mean Brier Score | True Mean Log Loss |
| :--- | :---: | :---: |
| **M0 (Opening Market Prior)** | **0.26312918** | **0.71946940** |
| **M1 (Frozen Model B)** | **0.26297619** | **0.71916554** |
| **M2 (Pure Opta)** | **0.26286294** | **0.71894295** |
| **M3 (Ensemble)** | **0.26286431** | **0.71894658** |
| **M_close (Closing Market Prior)** | **0.21570922** | **0.62387547** |

The underlying pipeline code (`run_epic73_pipeline.py`) always calculated the exact deltas:
$$\Delta \text{Brier} (M2 - M0) = 0.26286294 - 0.26312918 = \mathbf{-0.00026624}$$
$$\Delta \text{Brier} (M2 - M1) = 0.26286294 - 0.26297619 = \mathbf{-0.00011325}$$
$$\Delta \text{Brier} (M1 - M0) = 0.26297619 - 0.26312918 = \mathbf{-0.00015299}$$

The numbers around `0.220006` in previous text summaries were an accidental artifact of copying baseline levels from earlier EPIC 67B/68 reports (where AH Brier was ~0.222), while superimposing the genuine deltas. The code and Parquet datasets were 100% correct and internally consistent.

---

## 2. Reconciled Paired Calibration Scorecard

Evaluated across all 8,714 walk-forward fixtures using cluster-robust standard errors aggregated by match date ($N_{\text{clusters}} = 916$):

### Brier Score Analysis ($y = y_{\text{home\_move}}$)

| Comparison Pair | Paired Mean Diff ($\Delta$) | Cluster SE | $t$-statistic | $p$-value | 95% Clustered CI | Classification |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **M2 vs M0 (Opening Market)** | **-0.000266** | 0.000094 | -2.823 | **0.0049** | `[-0.000451, -0.000081]` | **Statistically Significant** |
| **M1 vs M0 (Opening Market)** | **-0.000153** | 0.000055 | -2.785 | **0.0055** | `[-0.000261, -0.000045]` | **Statistically Significant** |
| **M2 vs M1 (Frozen Model B)** | **-0.000113** | 0.000073 | -1.556 | **0.1202** | `[-0.000256, +0.000029]` | **NOT SIGNIFICANT** |
| **M3 vs M1 (Frozen Model B)** | **-0.000112** | 0.000069 | -1.621 | **0.1053** | `[-0.000247, +0.000023]` | **NOT SIGNIFICANT** |
| **M2 vs Closing Market** | **+0.047154** | 0.000449 | +105.037 | **0.0000** | `[+0.046274, +0.048034]` | **Massively Inferior to Close** |
| **M0 vs Closing Market** | **+0.047420** | 0.000444 | +106.813 | **0.0000** | `[+0.046550, +0.048290]` | **Massively Inferior to Close** |

### Log Loss Analysis

| Comparison Pair | Paired Mean Diff ($\Delta$) | Cluster SE | $t$-statistic | $p$-value | 95% Clustered CI | Classification |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **M2 vs M0 (Opening Market)** | **-0.000526** | 0.000189 | -2.783 | **0.0055** | `[-0.000897, -0.000156]` | **Statistically Significant** |
| **M1 vs M0 (Opening Market)** | **-0.000304** | 0.000110 | -2.758 | **0.0059** | `[-0.000520, -0.000088]` | **Statistically Significant** |
| **M2 vs M1 (Frozen Model B)** | **-0.000223** | 0.000146 | -1.525 | **0.1277** | `[-0.000509, +0.000064]` | **NOT SIGNIFICANT** |
| **M3 vs M1 (Frozen Model B)** | **-0.000219** | 0.000138 | -1.582 | **0.1140** | `[-0.000490, +0.000052]` | **NOT SIGNIFICANT** |
| **M2 vs Closing Market** | **+0.095067** | 0.000917 | +103.652 | **0.0000** | `[+0.093270, +0.096865]` | **Massively Inferior to Close** |
| **M0 vs Closing Market** | **+0.095594** | 0.000907 | +105.355 | **0.0000** | `[+0.093816, +0.097372]` | **Massively Inferior to Close** |

---

## 3. The Dual Benchmark Principle: Opening vs Closing Market

A foundational principle of quantitative betting research is:
$$\text{Beating Opening Prior} \ne \text{Demonstrated Predictive Alpha}$$

1. **Information Incorporated Later:**  
   Pure Opta M2 improves Brier score over M0 by $0.000266$. However, the total market movement from open to close represents a Brier improvement of $0.047420$ (178 times larger than M2's delta!).
2. **Failure Against the Closing Market:**  
   Compared to the closing no-vig market ($p_{\text{close\_adj}}$), M2 has a Brier deficit of $+0.047154$ ($t = +105.037, p = 0.000000$).
3. **Scientific Classification:**  
   Because M2 beats the opening market but is massively inferior to the closing market, its signal represents **slowly diffusing public information that the market incorporates prior to kickoff**, NOT persistent proprietary alpha.
