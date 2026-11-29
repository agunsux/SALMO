# EPIC 73: Phase C â€” Counterfactual Decision Evaluation Report

**Evaluation Date:** 2026-11-18  
**Scope:** Counterfactual Cohort Decomposition at 1.5% and 1.0% Edge Thresholds  

---

## 1. Counterfactual Cohorts at Primary Threshold (1.5%)

| Cohort | Definition | Volume ($N$) | Mean Ratio CLV | Beat Close % | Realized AH ROI |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Cohort A** | Both Models Select ($M1 \cap M2$) | 1 | +3.70% | 100.0% | +270.0% |
| **Cohort B** | Model B Selects, Opta Rejects ($M1 \setminus M2$) | 2 | +5.41% | 50.0% | -12.5% |
| **Cohort C** | Opta Selects, Model B Rejects ($M2 \setminus M1$) | 738 | +1.10% | 53.8% | +1.96% |
| **Cohort D** | Neither Model Selects | 16,687 | -0.10% | 45.6% | -1.54% |

---

## 2. Counterfactual Cohorts at Controlled Threshold (1.0%)

| Cohort | Definition | Volume ($N$) | Mean Ratio CLV | Beat Close % | Realized AH ROI |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Cohort A** | Both Models Select ($M1 \cap M2$) | 111 | +1.52% | 52.3% | +4.82% |
| **Cohort B** | Model B Selects, Opta Rejects ($M1 \setminus M2$) | 61 | **+2.25%** | **57.4%** | **+11.23%** |
| **Cohort C** | Opta Selects, Model B Rejects ($M2 \setminus M1$) | 2,024 | **+0.81%** | 50.8% | +1.45% |
| **Cohort D** | Neither Model Selects | 15,232 | -0.18% | 45.2% | -1.72% |

---

## 3. Scientific Implications

- **The Veto Test:** In Cohort B (fixtures selected by Model B but rejected by Pure Opta), Model B achieves **+2.25% CLV**, outperforming Cohort C (+0.81%). Opta does NOT veto inferior Model B bets; rather, Model B's high-conviction signals remain superior on their own narrow selection universe.
