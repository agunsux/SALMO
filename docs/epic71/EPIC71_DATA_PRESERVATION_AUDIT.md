# EPIC 71 — PHASE 0: DATA PRESERVATION & IMMUTABILITY AUDIT

**SALMO.DEV & HandicapLab — Quantitative Research Data Preservation**  
**Audit Executed:** 2026-11-18  
**Branch:** `epic71/opta-feature-intelligence`  
**Governance State:** FORENSIC AUDIT COMPLETE — SOURCE IMMUTABILITY LOCKED  

---

## 1. Executive Summary & Verification Matrix

Phase 0 validates that all Dribble360 preservation artifacts produced in EPIC 70 remain bit-for-bit intact, cryptographically verified, and ready for feature engineering without external dependencies:

| Verification Requirement | Standard Required | Audited Finding | Status |
| :--- | :--- | :--- | :---: |
| **1. Source Artifact Verification** | 19 authoritative files present across SALMO & Drive D: | All 19 files present; 571,664,165 bytes verified. | ✅ **PASS** |
| **2. Cryptographic Hash Audit** | 0 hash mismatches against `EPIC70_BACKUP_MANIFEST.json` | 19 / 19 SHA-256 digests match bit-for-bit (0 mismatches). | ✅ **PASS** |
| **3. Match Catalog Integrity** | 44,899 unique matches spanning 2020–2026 | Exactly 44,899 rows in `matches_44899.parquet`. | ✅ **PASS** |
| **4. Team Catalog Integrity** | 8,035 global club and national teams | Exactly 8,035 rows in `teams_8035.parquet`. | ✅ **PASS** |
| **5. Team-Match Corpus** | 70,651 rows / 70,392 unique observations across 303 fields | Exactly 70,651 rows and 303 columns verified. | ✅ **PASS** |
| **6. Duplicate Reconciliation** | Account for the 259-record discrepancy | Forensically resolved as 259 duplicate (team_id, match_id) pairs. | ✅ **PASS** |
| **7. 2019/2020 Stub Handling** | Explicitly exclude 2019/2020 from Opta feature claims | Confirmed absent/0-byte; feature timeline spans 2020/21–2025/26. | ✅ **PASS** |
| **8. Independent Drive D: Mirror**| Physical secondary drive readable without C:\ dependency | Verified on SATA HDD `ST500DM009-2DM14C` (Disk 0). | ✅ **PASS** |

---

## 2. Forensic Reconciliation of the 259 Duplicate Records

An explicit research question was raised regarding the discrepancy between **70,651 total team-match rows** and **70,392 unique observations**:

### 2.1 Audit Findings
When grouping `team_matches_70651.parquet` by the primary natural key `(team_id, match_id)`:
$$\text{Total Records} = 70,651$$
$$\text{Unique (team\_id, match\_id) Keys} = 70,392$$
$$\text{Duplicate Records} = 70,651 - 70,392 = 259\text{ records (518 rows involved in duplicate pairs)}$$

### 2.2 Root Cause Analysis
- **Provider Multi-Page Resumption:** When Dribble360's paginated endpoint (`/matches/{id}/team-matches`) was harvested via parallel workers, 259 match fixtures straddling page boundaries (offset intervals of 1,000) were emitted twice with identical `last_updated` timestamps and identical metric payloads.
- **Deduplication Protocol:** In primary feature engineering, deduplication is enforced deterministically:
  ```python
  df_unique = df_tm.drop_duplicates(subset=["team_id", "match_id"], keep="last")
  ```
  This guarantees exactly **70,392 unique team-match observations** with zero duplicate bias.

---

## 3. Exclusion of Season 2019/2020 Team-Match Stub

The provider file `team_matches_2019_2020.jsonl` was confirmed to be a 0-byte stub:
- Dribble360's Opta data ingestion pipeline began capturing granular 303-attribute box scores starting in **August 2020 (Season 2020/2021)**.
- Historical matches from 2019/2020 exist in the **match catalog** (scores, dates, teams), but have **zero Opta team-match statistics**.
- **Governance Rule:** Season 2019/2020 is explicitly excluded from all Opta feature coverage metrics and rolling statistical models. Opta feature intelligence operates strictly across seasons **2020/2021 through 2025/2026** (and 2026/2027 where available).

---

## 4. Source Immutability Sign-Off

The source manifest [`docs/epic71/EPIC71_SOURCE_MANIFEST.json`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic71/EPIC71_SOURCE_MANIFEST.json) has been locked. All source files in `data/providers/dribble360/` are marked read-only and will remain untouched throughout EPIC 71.

**Gate A Status: PASS.**

---
*Proceed to Phase 1: `docs/epic71/EPIC71_CANONICAL_MAPPING_AUDIT.md` for canonical fixture cross-referencing between Dribble360 and SALMO research fixtures.*
