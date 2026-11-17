# EPIC 70 — PHASE 1: DRIBBLE360 CROSS-REPOSITORY FORENSIC DATA INVENTORY

**SALMO.DEV & HandicapLab — Quantitative Research Data Preservation**  
**Audit Executed:** 2026-11-18  
**Governance State:** FORENSIC PRESERVATION COMPLETE — FAIL-CLOSED ACTIVE  

---

## 1. Executive Summary & Inventory Scope

In anticipation of the Dribble360 Pro subscription conclusion at the end of November 2026, an exhaustive forensic scan was conducted across all accessible repositories and physical storage devices on the workstation:
- **Primary Workspace 1:** `C:\Users\RYZEN\.antigravity-ide\SALMO`
- **Primary Workspace 2:** `C:\Users\RYZEN\.antigravity-ide\HandicapLab`
- **Independent Storage Drive:** `D:\SALMO_Backups` (Physical SATA HDD: `ST500DM009-2DM14C`, 305 GB free)

Across all scanned locations, **968 total files** related to Dribble360 were cataloged, hashed, and categorized into raw provider exports, normalized columnar datasets, entity crosswalks, schema definitions, and usage ledgers.

---

## 2. Master Repository Data Locations

The table below enumerates all primary storage directories housing Dribble360 data prior to EPIC 70 preservation:

| Repository / Location | Directory Path | File Count | Total Size (Bytes) | Primary Content |
| :--- | :--- | :---: | :---: | :--- |
| **HandicapLab (Harvest)** | `HandicapLab/data/harvest/dribble360/` | 22 | 303,217,776 | Nov 1 Harvest: 8 match files, `teams.jsonl`, `team_matches.jsonl`, plus 10 Parquet files. |
| **HandicapLab (Research)**| `HandicapLab/data/research/dribble360/harvest/` | 14 | 661,599,195 | Sep 30 Harvest: 7 seasonal match files (310,114 rows) + 6 distinct team-match files (70,651 rows, 489.7 MB). |
| **HandicapLab (Root)** | `HandicapLab/data/research/dribble360/` | 73 | 715,670,460 | Canonical mappings, raw captures, schemas, coverage matrices, usage ledgers. |
| **HandicapLab (Cache)** | `HandicapLab/data/cache/` | 2 | 886,447 | `dribble_audit_raw.json` (19.4 KB), `dribble_team_matches_cache.json` (867.0 KB). |
| **SALMO (Raw Dribble)** | `SALMO/research/raw_dribble/` | 273 | 82,359,430 | Matchweek probe captures, incremental snapshots, request ledgers. |
| **SALMO (Warehouse)** | `SALMO/research/warehouse/` | 2 | 1,288,150 | `matches_2026_2027.parquet` (346 KB), `team_matches_2026_2027.parquet` (942 KB). |
| **SALMO (Mappings)** | `SALMO/research/mappings/` | 7 | 9,222,210 | `match_mapping.parquet` (2.03 MB), `team_mapping.parquet`, `referee_mapping.parquet`. |
| **SALMO (Features)** | `SALMO/research/features/` | 1 | 1,458,885 | `stage4_features_2026_2027.parquet` (1.46 MB). |
| **Drive D: (Legacy Vault)**| `D:\SALMO_Backups\dribble360_vault_20261013\` | 502 | 822,905,040 | Initial cross-disk backup snapshot created on 2026-10-13. |
| **Drive D: (EPIC 70 Vault)**| `D:\SALMO_Backups\dribble360_vault_20261118\` | 19 | 571,664,165 | **New Authoritative Vault** containing verified raw, normalized Parquet, schemas, and master manifests. |

---

## 3. Detailed Forensic Dataset Inspection

### 3.1 Seasonal Match Catalogs (`matches_*.jsonl`)
Two major seasonal match snapshots exist in HandicapLab:
1. **The September 30 Snapshot (`HandicapLab/data/research/dribble360/harvest/`):**
   - Comprises 7 files: `matches_2019_2020.jsonl` through `matches_2025_2026.jsonl`.
   - Each file has **44,302 lines** and exactly **24,558,260 bytes**.
   - SHA-256 Checksum: `2bead2b87ec9e289bf443f33ca5b5bb2df1e523f99e8460ddbe47169bbd18987` across all 7 files.
   - Date range: **2020-02-29 to 2026-11-29**.
   - Unique matches in catalog: **44,302 unique matches**.
2. **The November 1 Snapshot (`HandicapLab/data/harvest/dribble360/`):**
   - Comprises 8 files: `matches_2019_2020.jsonl` through `matches_2026_2027.jsonl`.
   - Each file has **44,899 lines** and **24,887,791 bytes** (an incremental addition of 597 matches).
   - SHA-256 Checksum: `22f6624d10d9a769588c89bc5bd1b5be3c025163fd16063a0c8d1f3c557732a5`.
   - Date range: **2020-02-29 to 2026-12-29**.
   - Unique matches in catalog: **44,899 unique matches**.

### 3.2 Historical Team-Match Statistics (`team_matches_*.jsonl`)
The team-match datasets stored in `HandicapLab/data/research/dribble360/harvest/` represent the highest-value analytical asset:
- **`team_matches_2019_2020.jsonl`:** `0` bytes (empty stub; provider did not populate Opta team metrics for 2019/20).
- **`team_matches_2020_2021.jsonl`:** 76,911,704 bytes | 11,096 records | 5,533 matches | SHA-256: `04eb346d94f3...`
- **`team_matches_2021_2022.jsonl`:** 82,295,127 bytes | 11,861 records | 5,890 matches | SHA-256: `25c28559baf1...`
- **`team_matches_2022_2023.jsonl`:** 82,164,503 bytes | 11,846 records | 5,889 matches | SHA-256: `7e16a113199d...`
- **`team_matches_2023_2024.jsonl`:** 81,695,456 bytes | 11,794 records | 5,862 matches | SHA-256: `84b4b8203549...`
- **`team_matches_2024_2025.jsonl`:** 84,111,303 bytes | 12,138 records | 6,069 matches | SHA-256: `df0d1450ca74...`
- **`team_matches_2025_2026.jsonl`:** 82,513,282 bytes | 11,916 records | 5,954 matches | SHA-256: `1b68f57b4122...`
- **Total Volume:** **489,691,375 bytes** (~489.7 MB).
- **Total Records:** **70,651 team-match observations**.
- **Unique Match Coverage:** **35,197 distinct matches**.
- **Field Dimensionality:** **303 Opta-grade statistical fields** per observation.

### 3.3 Global Teams Catalog (`teams.jsonl`)
- Stored in `HandicapLab/data/harvest/dribble360/teams.jsonl`.
- File size: **2,297,527 bytes**.
- Total records: **8,035 unique clubs and national teams**.
- Fields: `id`, `name`, `code`, `country_id`, `country_name`, `venue_id`, `is_national`, `gender`, `created_at`, `updated_at`.
- SHA-256 Checksum: `dc3895e6878b275bf8fa9960ff52d0fa3b8fe3c9fc4da4226d9c6ec7a30e38fe`.

---

## 4. Deficiencies, Partial Harvests & Provider Limitations

The forensic audit confirms four critical limitations in the acquired Dribble360 corpus:
1. **Empty 2019/2020 Team-Match Stub:**
   - `team_matches_2019_2020.jsonl` is 0 bytes. Dribble360's API endpoint did not return team-match statistics for the 2019/20 season.
2. **Zero Odds Capability:**
   - In accordance with the Stage A audit and `DRIBBLE360_ELITE_HARVEST_REPORT.md`, all Dribble360 odds endpoints (`/odds`, `/fixtures/odds`, `/markets`) returned HTTP 404. Dribble360 provided **zero betting lines or market odds**.
3. **No Player-Level Statistics or Lineup Events:**
   - The harvested corpus contains match metadata and team aggregate statistics. Granular player-level event logs (heatmaps, pass-by-pass coordinates) were not part of the active subscription tier or harvest payload.
4. **No BigQuery Entitlement:**
   - Dribble360 direct BigQuery dataset export was un-entitled on this account. All data was ingested via REST API pagination.

---

## 5. Phase 1 Forensic Conclusion

The raw Dribble360 corpus is fully accounted for on physical disk. While seasonal match catalogs were duplicated due to API filter behavior, the **underlying unique match catalog (44,899 matches)**, **global teams catalog (8,035 teams)**, and **Opta team-match performance archive (70,651 observations across 6 seasons)** are intact and verified.

---
*Proceed to Phase 2: `docs/epic70/EPIC70_COVERAGE_RECONCILIATION.md` for mathematical reconciliation of the reported harvest numbers.*
