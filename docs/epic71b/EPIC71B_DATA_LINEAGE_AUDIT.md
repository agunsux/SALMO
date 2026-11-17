# EPIC 71B — PHASE A: IMMUTABLE BASELINE & DATA LINEAGE RECONCILIATION

**Audit Timestamp:** 2026-11-18T02:26:00Z  
**Branch:** `epic71b/independent-alpha-verification`  
**Base Commit:** `20d4b30`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. Executive Summary: Forensic Reconciliations & Major Discrepancy Found

Phase A executed an exhaustive, bit-for-bit reconciliation of all datasets, counts, and mapping pipelines reported in EPIC 71.

### 🚨 Critical Forensic Finding: The 76.1% Proxy-Goal Fallback
In EPIC 71, `EPIC71_FEATURE_DATASET.parquet` was constructed from 10,732 Big Five league matches (August 2020 through May 2026).
However, due to a team slug formatting discrepancy between the legacy golden bridge (`man-city`, `man-united`, `betis`, `wolves`) and `canonical_research_v1.parquet` (`manchester-city`, `manchester-united`, `real-betis`, `wolverhampton-wanderers`):
- **Only 2,570 matches (23.9%)** actually matched and ingested genuine Opta xG statistics from Dribble360!
- **8,162 matches (76.1%)** failed the match ID merge and silently fell back to historical match goal differences `(hg, ag)`!
- Consequently, for **Model G1 (Opta xG Only)**, out of 118 reported selections:
  - **Only 16 selections (13.6%)** were generated from genuine Opta xG data (Mean Ratio CLV = **+1.3184%**, Beat Close = 56.25%).
  - **102 selections (86.4%)** were generated from historical goal difference fallbacks (Mean Ratio CLV = **+1.8023%**, Beat Close = 63.73%).
- **Forensic Implication:** The reported outperformance of Model G1 (+1.7367%) was **NOT a pure Opta xG edge**. Over 86% of its selections were actually acting as a selective goal-differential filter!

---

## 2. Complete Data Lineage & Count Reconciliation

| Stage | Dataset Artifact | Reported Count | Independently Verified Count | Exact Unit Represented | Status / Discrepancy Note |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **0. Raw Provider Data** | `matches_44899.parquet` | 44,899 | 44,899 | Raw harvested Dribble360 match records | Verified bit-for-bit. Multi-league (Big 5 + secondary + cups). |
| **0. Provider Stats** | `team_matches_70651.parquet` | 70,651 | 70,651 | Raw team-match stat observations | 70,392 unique pairs + 259 deduplicated pagination overlaps. |
| **1. Canonical Baseline** | `canonical_research_v1.parquet` | 17,352 | 17,352 | Canonical Big 5 match fixtures (2015–2026) | Verified. 100% complete odds and results. |
| **2. Match Mapping** | `EPIC71_MATCH_MAPPING.parquet` | 6,726 exact | 44,899 rows (6,726 EXACT) | Mapping attempts from Dribble to Canonical | **DISCREPANCY:** 4,156 "exact" mappings mapped to legacy short slugs; only 2,570 intersected `canonical_v1`. |
| **3. Working Universe** | `EPIC71_FEATURE_DATASET.parquet` | 10,732 | 10,732 | Big 5 fixtures with complete AH odds (2020–2026) | Verified row count, but only 2,570 matches had real Opta stats; 8,162 had proxy goals. |
| **4. Selection Detail** | `EPIC71_SELECTIONS_DETAIL.parquet` | 10,456 | 10,456 | Model evaluation & qualifying selection records | 8,907 Model A rows + 1,549 model selections across 5 folds. |
| **5. Model G1 Selections** | `EPIC71_SELECTIONS_DETAIL.parquet` | 118 | 118 | Qualifying bet selections (Edge $\ge 1.50\%$) | **DISCREPANCY:** 16 Real Opta selections + 102 Proxy Goal selections. |
| **6. Model B Selections** | `EPIC71_SELECTIONS_DETAIL.parquet` | 238 | 238 | Qualifying bet selections (Edge $\ge 1.50\%$) | 72 on Opta-mapped fixtures + 166 on unmapped fixtures. |
| **7. Model F Selections** | `EPIC71_SELECTIONS_DETAIL.parquet` | 224 | 224 | Qualifying bet selections (Edge $\ge 1.50\%$) | 60 on Opta-mapped fixtures + 164 on unmapped fixtures. |
| **8. Model A Placebo** | `EPIC71_SELECTIONS_DETAIL.parquet` | 8,907 | 8,907 | All valid match evaluations in out-of-fold tests | Represents unconditional home-side evaluation of all test fixtures. |

---

## 3. Data Lineage Flow Architecture

```mermaid
flowchart TD
    D1[Dribble360 Raw matches_44899] --> M1[Match Mapping Bridge]
    C1[canonical_research_v1 - 17,352 fixtures] --> M1
    M1 -->|Legacy Slug Mismatch| SPLIT{Mapping Split}
    SPLIT -->|2,570 matches - 23.9%| REAL[Genuine Opta xG Ingested]
    SPLIT -->|8,162 matches - 76.1%| PROXY[Proxy Goals Fallback: hg, ag]
    REAL --> FEAT[EPIC71_FEATURE_DATASET - 10,732 rows]
    PROXY --> FEAT
    FEAT --> WF[Walk-Forward Engine - 5 Folds]
    WF --> G1_SEL[Model G1: 118 Selections]
    G1_SEL --> G1_R[16 Real Opta Selections: +1.32% CLV]
    G1_SEL --> G1_P[102 Proxy Goal Selections: +1.80% CLV]
```

---

## 4. Immutable Artifact Hashes (SHA-256)

| Artifact Path | SHA-256 Hash |
| :--- | :--- |
| `canonical_research_v1.parquet` | `05ff8b3bf9dd407df06b28e70737b021521328bd370f30ce7ec47701acebb81a` |
| `data/providers/dribble360/normalized/matches_44899.parquet` | `9fd5611c0ef4366f13b317423c3920f3858872e880ee056258845631affed912` |
| `data/providers/dribble360/normalized/team_matches_70651.parquet` | `a49fc849e314520a79ef088b55cd6b2452e885e4410b35120c17d30b9aedf5c2` |
| `data/research/epic71/EPIC71_MATCH_MAPPING.parquet` | `743cd010b5579305509c453d8361ea298d5bc89498bc91e6187ee343c3e02bcb` |
| `data/research/epic71/EPIC71_FEATURE_DATASET.parquet` | `4a21ba77e6caa86fed3c67c61d9eb5692486c3b2ec937f9300bf5a4fd385b9da` |
| `data/research/epic71/EPIC71_EXPERIMENT_RESULTS.parquet` | `2a2b17136889d1642747a0a5ec635ab10d8b930ffc77345e2c091db4dd67e100` |
| `data/research/epic71/EPIC71_SELECTIONS_DETAIL.parquet` | `05d30ead76f24717d6ed39b8f4caf0e996cbc6b2d99275c25024eb678042557f` |
