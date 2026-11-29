# EPIC 72: Phase B â€” Match Identity Forensic Reconciliation Report

**Audit Date:** 2026-11-18  
**Scope:** Canonical Research v1 Matches (2020-08-01 to 2026-05-24) vs Dribble360 Normalized Match Corpus  
**Result:** **10,732 / 10,734 (99.98%) RECONCILED**  

---

## 1. Reconciliation Scorecard

| Category | Count | Percentage |
| :--- | :---: | :---: |
| **Total Canonical Matches (2020-2026)** | **10,734** | 100.00% |
| **Successfully Mapped Matches** | **10,732** | **99.98%** |
| **Score-Verified Matches** | **10,731** | **99.97%** |
| **Matches with Genuine Opta xG on Both Sides** | **10,723** | **99.90%** |
| **Unmapped Missing Provider Matches** | **2** | **0.02%** |
| **Score Discrepancy Exceptions (Administrative)** | **1** | **0.01%** |

---

## 2. Forensic Exception Log

### 2.1 Administrative Forfeit Match
- **Canonical Match ID:** `ITA-SERIEA|2020-2021|2020-09-19|hellas-verona|as-roma`
- **Canonical Result:** 0 - 0 (On-pitch score)
- **Dribble360 Result:** 3 - 0 (Official administrative forfeit score)
- **Explanation:** In the opening match of the 2020/21 Serie A season, AS Roma drew 0-0 against Hellas Verona. Subsequently, the Lega Serie A disciplinary commission awarded Verona a 3-0 default win because Roma fielded Amadou Diawara while registered under the U22 list despite turning 23. This match is 100% verified as an identical event with full Opta statistics preserved.

### 2.2 Unharvested Provider Matches
Only 2 matches out of 10,734 in the canonical research corpus were absent from the Dribble360 team matches collection:
1. `ENG-PL|2021-2022|2021-08-21|crystal-palace|brentford` (0-0)
2. `ENG-PL|2022-2023|2022-08-20|everton|nottingham-forest` (1-1)
*Both matches are recorded in the exceptions ledger. Under EPIC 72 rules, these matches strictly contain `is_opta_available = False` and will NEVER receive goal-difference proxies.*

---

## 3. Preservation of Data Lineage

- **Match Mapping Parquet:** [EPIC72_MATCH_MAPPING.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_MATCH_MAPPING.parquet)
- **Exceptions Parquet:** [EPIC72_MATCH_MAPPING_EXCEPTIONS.parquet](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic72/EPIC72_MATCH_MAPPING_EXCEPTIONS.parquet)
