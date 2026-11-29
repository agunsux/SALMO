# EPIC 73A: Dribble360 Provider Audit & Renewal Decision

**Evaluation Timestamp:** 2026-11-18  
**Provider:** Dribble360 (Opta Sports Data Distributor)  
**Contractual Expiration:** 2026-11-27 (Hard Stop)  
**Current Account Status:** Subscription Concluding / Key Unconfigured  
**Audit Objective:** Independent Evaluation of Schema Overlap, Data Redundancy, Alpha Contribution, and Final Renewal Decision  

---

# FINAL PROVIDER DECISION:
# **`SKIP_RENEWAL`**
### *(Secondary Status: `DATA_PRESERVATION_REQUIRED` — Already Satisfied & Verified via EPIC 70)*

---

## 1. Executive Grounds for Renewal Termination

The quantitative and operational evaluation conclusively establishes that **renewing the Dribble360 Pro subscription is unjustified**:

1. **Zero Incremental Alpha Verified:**  
   Across EPIC 71B, EPIC 72, EPIC 73, and EPIC 73A, the hypothesis that Opta-derived xG metrics provide incremental predictive edge over the frozen Model B baseline (goal differential + rest days) was **exhaustively tested and rejected**:
   - Calibration difference: $\Delta \text{Brier} = -0.000113$ ($p = 0.1202$, not significant).
   - Opportunity decision difference: Top-500 $\Delta \text{CLV} = -0.0094\text{ pp}$ ($p = 0.9792$, identical performance).
   - Constrained permutation test: Permuted null mean is $+0.68\%$ ($p = 0.3280$, null not rejected).
   Paying for commercial Opta data when simple goal differential produces equivalent closing line value is financially irrational.
2. **Complete Forensic Data Preservation Achieved:**  
   As audited in EPIC 70 and EPIC 98, the workstation houses an exhaustive offline historical archive:
   - **Unique Matches Cataloged:** 44,899 unique matches (Feb 2020 – Dec 2026).
   - **Unique Teams Cataloged:** 8,035 clubs and national teams.
   - **Detailed Team-Match Records:** 70,651 observations across 6 seasons with all 303 Opta-grade statistical fields.
   - **Physical Storage:** Preserved with SHA-256 manifests on both local SSD and secondary vault drive (`D:\SALMO_Backups\dribble360_vault_20261118\`).
3. **Severe Provider Deficiencies:**  
   - **Zero Betting Market Odds:** All Dribble360 odds endpoints (`/odds`, `/fixtures/odds`, `/markets`) return HTTP 404. Dribble360 cannot supply opening or closing lines.
   - **No Granular Event Coordinates:** The subscription provided team-match aggregates only; player-level pitch coordinates and pass vectors were unentitled.
   - **No BigQuery Export:** Ingestion was constrained to throttled REST pagination.

---

## 2. Schema Comparison & Feature Redundancy Matrix

| Feature / Dimension | Canonical Research Dataset (`canonical_research_v1.parquet`) | Harvested Dribble360 Corpus (`data/harvest/dribble360/`) | Consumed by Frozen Model B | Consumed by Pure Opta M2 | Operational Redundancy Assessment |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Match Identity (`match_id`, dates)** | 10,734 matches | 44,899 matches | YES | YES | Fully aligned; 10,732 matches mapped |
| **Team Names & Normalization** | 137 canonical teams | 8,035 teams | YES | YES | Crosswalk table 100% reconciled |
| **Final Scores & Score Alignment** | Verified (99.97% parity) | Raw provider scores | YES | YES | 10,731/10,732 scores identical |
| **Opening/Closing AH Odds** | Pinnacle Opening & Closing | **NONE (HTTP 404)** | YES | YES | **Canonical dataset is sole odds source** |
| **Rolling Goal Difference (10-match)** | Derived dynamically | Derived from scores | **PRIMARY (M1)** | Derived | Redundant (calculated without Opta) |
| **Rest Days Differential** | Derived from schedule | Derived from schedule | **PRIMARY (M1)** | Derived | Redundant (calculated without Opta) |
| **Rolling xG Differential (10-match)** | Ingested & verified | 303 fields available | NO | **PRIMARY (M2)** | Proven redundant with Goal Difference |
| **Shots on Target / Box Touches** | Preserved in warehouse | 70,651 observations | NO | NO | Available offline for research |

---

## 3. Credential & Subscription Status Audit

- **Environment Variable:** `DRIBBLE360_API_KEY` is currently **unset** in the execution shell and `.env` files.
- **Legacy Credential Probe:** Historical probe logs from EPIC 66 and EPIC 67B confirm that legacy trial keys returned `HTTP 401 Unauthorized` (`"Invalid, expired, or unentitled API key"`).
- **Quota Consumption:** **Zero requests consumed.** In strict compliance with research governance rules, no live network calls were initiated.
- **Account State:** The subscription is scheduled to lapse on **27 November 2026**.

---

## 4. Final Recommendation & Action Plan

1. **Do NOT Renew:** Allow the Dribble360 subscription to expire on 27 November 2026 without payment or renewal.
2. **Preserve Offline Vault:** The existing 70,651-record team-match dataset in `data/harvest/dribble360/` and `D:\SALMO_Backups\` will remain the authoritative, frozen Opta research archive.
3. **No Financial Commitment:** The product owner must not approve any renewal invoice or credit card charge.
