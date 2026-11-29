# EPIC 71B — PHASE A: VAR-ERA & HISTORICAL REGIME AUDIT

**Audit Timestamp:** 2026-11-18T02:26:00Z  
**Branch:** `epic71b/independent-alpha-verification`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. League-Specific VAR Implementation Dates

Video Assistant Referee (VAR) was adopted at different times across the European Big Five leagues:

| Competition | League ID | Official VAR Introduction Date | First Regular Matchday | Status in 2020–2026 Dataset |
| :--- | :--- | :---: | :---: | :---: |
| **German Bundesliga** | `DEU-BUNDESLIGA` | 2017-08-18 | Bayern Munich vs Bayer Leverkusen | 100% VAR-Era |
| **Italian Serie A** | `ITA-SERIEA` | 2017-08-19 | Juventus vs Cagliari | 100% VAR-Era |
| **Spanish La Liga** | `ESP-LALIGA` | 2018-08-17 | Girona vs Real Valladolid | 100% VAR-Era |
| **French Ligue 1** | `FRA-LIGUE1` | 2018-08-10 | Marseille vs Toulouse | 100% VAR-Era |
| **English Premier League** | `ENG-PL` | 2019-08-09 | Liverpool vs Norwich City | 100% VAR-Era |

---

## 2. Regime Breakdown in Canonical vs Feature Datasets

### 2.1 Canonical Dataset Universe (2015–2026, 17,352 Matches)
- **Pre-VAR Fixtures:** 3,726 matches (21.5%)
- **VAR-Era Fixtures:** 13,626 matches (78.5%)

### 2.2 EPIC 71 Walk-Forward Feature Dataset (2020–2026, 10,732 Matches)
- **Pre-VAR Fixtures:** 0 matches (0.0%)
- **VAR-Era Fixtures:** 10,732 matches (100.0%)

### Forensic Conclusion on VAR Discrepancy:
The discrepancy between the 6,726 mapped matches and the 10,732 feature dataset matches is **NOT caused by VAR-era filtering**.
All 10,732 matches in the 2020–2026 window were played strictly within the VAR era.
As demonstrated in [EPIC71B_DATA_LINEAGE_AUDIT.md](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic71b/EPIC71B_DATA_LINEAGE_AUDIT.md), the discrepancy is 100% attributable to **team alias slug mismatches** during canonical mapping.
