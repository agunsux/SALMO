# EPIC 72: Phase C â€” Feature Missingness & Provenance Audit Report

**Audit Date:** 2026-11-18  
**Scope:** Rebuilt Opta Features vs Model B Baseline Universe  
**Status:** **INVARIANT VERIFIED: ZERO GOAL-DIFFERENCE PROXIES IN PURE OPTA DATASET**  

---

## 1. Executive Summary

In EPIC 71, `run_epic71_walkforward_experiments.py` contained a silent fallback:
```python
# Discredited EPIC 71 logic:
h_xgf, a_xgf = (hg, ag)
if pd.notna(d_mid) and d_mid in dribble_stats_by_match:
    ...
```
Because only 23.9% of matches mapped to Dribble360, **76.1% of feature records were silently substituted with real goal differences**.

In EPIC 72 Phase C, the feature pipeline has been completely rebuilt with an unbreakable invariant:
1. **Zero Goal Proxy Fallback:** Missing Opta stats remain strictly `NaN` or unpopulated. Real goals are NEVER substituted into `feat_pure_xg`.
2. **Pure Opta Universe:** Evaluated exclusively on matches where both clubs have $\ge 5$ genuine prior Opta matches.
3. **95.83% Usable Genuine Opta Coverage:** After initial 5-match rolling warmup at the start of 2020, **10,285 matches** possess complete, genuine Opta metrics.

---

## 2. Coverage Breakdown by Season

| Season | Total Matches | Pure Opta Matches | Coverage Pct | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **2020-2021** | 1,825 | 1,571 | 86.08% | Initial 5-match rolling warmup period |
| **2021-2022** | 1,825 | 1,763 | 96.60% | Established rolling history |
| **2022-2023** | 1,826 | 1,775 | 97.21% | Established rolling history |
| **2023-2024** | 1,752 | 1,722 | 98.29% | Established rolling history |
| **2024-2025** | 1,752 | 1,727 | 98.57% | Established rolling history |
| **2025-2026** | 1,752 | 1,727 | 98.57% | Established rolling history |

---

## 3. Coverage Breakdown by League

| League | Total Matches | Pure Opta Matches | Coverage Pct |
| :--- | :---: | :---: | :---: |
| **DEU-BUNDESLIGA** | 1,836 | 1,756 | 95.64% |
| **ENG-PL** | 2,280 | 2,187 | 95.92% |
| **ESP-LALIGA** | 2,280 | 2,187 | 95.92% |
| **FRA-LIGUE1** | 2,058 | 1,974 | 95.92% |
| **ITA-SERIEA** | 2,278 | 2,181 | 95.74% |

---

## 4. Feature Provenance & Data Invariants

| Feature | Source Field(s) | Fallback Policy | Strict Lag Verified |
| :--- | :--- | :--- | :---: |
| `feat_gd` | `goals` (Home vs Away) | Canonical official scores | Yes ($t-1$) |
| `feat_rest` | `match_date` interval | Prior scheduled match date | Yes ($t-1$) |
| `feat_pure_xg` | `expected_goals`, `expected_goals_conceded` | **NONE (Remains NaN)** | Yes ($t-1$) |
| `feat_pure_npxg` | `expected_goals_nonpenalty` | **NONE (Remains NaN)** | Yes ($t-1$) |
| `feat_pure_box` | `touches_in_opp_box` | **NONE (Remains NaN)** | Yes ($t-1$) |
| `feat_pure_def` | `total_tackle` + `interception` | **NONE (Remains NaN)** | Yes ($t-1$) |

- **Lineage JSON:** [EPIC72_FEATURE_LINEAGE.json](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_FEATURE_LINEAGE.json)
- **Pure Opta Dataset:** [EPIC72_PURE_OPTA_FEATURES.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_PURE_OPTA_FEATURES.parquet)
- **Common Evaluation Dataset:** [EPIC72_COMMON_EVALUATION.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_COMMON_EVALUATION.parquet)
