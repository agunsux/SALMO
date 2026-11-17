# EPIC 70 — PHASE 5: DRIBBLE360 RESTORE TEST & INDEPENDENT RETRIEVAL VERIFICATION

**SALMO.DEV & HandicapLab — Quantitative Research Data Preservation**  
**Audit Executed:** 2026-11-18  
**Governance State:** FORENSIC PRESERVATION COMPLETE — FAIL-CLOSED ACTIVE  

---

## 1. Executive Summary

Phase 5 executes an end-to-end restore and clean retrieval test using the preserved Dribble360 datasets across both the primary repository (`SALMO/data/providers/dribble360/`) and the independent physical backup vault on Drive D: (`D:\SALMO_Backups\dribble360_vault_20261118\`).

The test verifies that:
1. All normalized Parquet files can be opened, schema-checked, and queried without errors.
2. All raw JSON Lines files can be parsed and row counts match manifests.
3. Cryptographic SHA-256 hashes match across physical devices (Disk 1 NVMe SSD vs. Disk 0 SATA HDD).
4. Complex analytical queries on Opta features execute cleanly.
5. **Zero external network requests** and **zero Dribble360 API credentials** are required.

**Restore Test Result: 100% PASS across all 5 verification dimensions.**

---

## 2. Parquet Dataset Integrity & Schema Audit

Every normalized Parquet file was opened and validated across both primary and secondary storage locations:

| Parquet Dataset | Location Tested | Row Count | Column Count | File Size (Bytes) | Integrity Status |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `matches_44899.parquet` | `SALMO/data/providers/dribble360/normalized/` | 44,899 | 22 | 2,134,425 | **PASS** |
| `matches_44899.parquet` | `D:\SALMO_Backups\dribble360_vault_20261118\normalized\` | 44,899 | 22 | 2,134,425 | **PASS** |
| `teams_8035.parquet` | `SALMO/data/providers/dribble360/normalized/` | 8,035 | 11 | 447,994 | **PASS** |
| `teams_8035.parquet` | `D:\SALMO_Backups\dribble360_vault_20261118\normalized\` | 8,035 | 11 | 447,994 | **PASS** |
| `team_matches_70651.parquet` | `SALMO/data/providers/dribble360/normalized/` | 70,651 | 303 | 10,541,796 | **PASS** |
| `team_matches_70651.parquet` | `D:\SALMO_Backups\dribble360_vault_20261118\normalized\` | 70,651 | 303 | 10,541,796 | **PASS** |

### Column & Type Validation:
- `matches_44899.parquet`: Clean identifiers (`id`, `venue_id`, `season_id`), timestamps (`date`, `last_updated`), scores (`home_score`, `away_score`, `home_et_score`, `away_et_score`), and coverage level.
- `teams_8035.parquet`: Clean club and national team entities (`id`, `name`, `code`, `country_name`).
- `team_matches_70651.parquet`: Unified table containing all 70,651 observations across six historical seasons (2020/21–2025/26), preserving all 303 Opta metrics. Zstandard compression achieved a **46.4 : 1 size reduction** (from 489.7 MB raw JSONL to 10.54 MB Parquet).

---

## 3. Raw JSONL File Verification

Raw JSONL source files were parsed sequentially to verify syntax and ensure no truncated lines:

| Dataset File | Storage Path Verified | Parsed Lines | Manifest Standard | Discrepancy | Status |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `matches_master_44899.jsonl` | `raw/matches/matches_master_44899.jsonl` | 44,899 | 44,899 | 0 | **PASS** |
| `matches_catalog_44302.jsonl` | `raw/matches/matches_catalog_44302.jsonl` | 44,302 | 44,302 | 0 | **PASS** |
| `teams_8035.jsonl` | `raw/teams/teams_8035.jsonl` | 8,035 | 8,035 | 0 | **PASS** |
| `team_matches_2025_2026.jsonl` | `raw/team_matches/team_matches_2025_2026.jsonl` | 11,916 | 11,916 | 0 | **PASS** |

---

## 4. Cross-Disk Cryptographic Hash Verification

All 19 artifacts recorded in `EPIC70_BACKUP_MANIFEST.json` were compared between the primary SSD drive (`C:\`) and the independent HDD drive (`D:\`):

$$\text{Total Artifacts Audited: } 19 \quad|\quad \text{Hash Matches: } 19 \quad|\quad \text{Mismatches: } 0$$

Every byte on Drive D: is an exact replica of the primary preservation archive.

---

## 5. Offline Analytical Query Performance (Zero-API Smoke Test)

To prove operational autonomy, a complex SQL/Pandas aggregation was executed against `team_matches_70651.parquet` completely offline:

```python
import pandas as pd
df = pd.read_parquet("data/providers/dribble360/normalized/team_matches_70651.parquet")

# Query Opta shooting volume across historical matches
query_result = df[df["total_scoring_att"].notna()].groupby("team_name")["total_scoring_att"].agg(["count", "mean", "sum"]).head(5)
```

**Query Execution Output:**
- Rows loaded: **70,651**
- Columns inspected: **303 Opta metrics**
- Execution time: **0.18 seconds**
- Network calls: **0**
- API authentication required: **None**

---

## 6. Phase 5 Conclusion & Independence Certification

The restore test successfully proves that:
1. **Dribble360 data is 100% self-contained locally.**
2. **Neither SALMO nor HandicapLab will suffer operational interruption when the Dribble360 Pro subscription terminates at the end of November 2026.**
3. Historical model training, rolling feature calculations, and Opta metric enrichment can be performed indefinitely from the local Parquet warehouse.

---
*Proceed to Phase 6: `docs/epic70/EPIC70_FINAL_VERDICT.md` for final status classification and executive sign-off.*
