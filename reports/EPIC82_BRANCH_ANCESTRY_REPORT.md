# SALMO / HandicapLab — EPIC 82 Pre-Flight: Branch Ancestry & File Difference Report
**Document ID:** `reports/EPIC82_BRANCH_ANCESTRY_REPORT.md`  
**Target Repository:** `agunsux/SALMO` (Public Brand: **HandicapLab**)  
**Audit Timestamp:** 2026-11-21T23:50:00+07:00  
**Audit Role:** Principal Quantitative Researcher & Staff Systems Auditor  
**Pre-Flight Dimension:** P0 — Branch Integrity  

---

## 1. Executive Summary: Branch Topography & Provenance

This report provides the exact commit graph, ancestor relationships, merge bases, and code deltas across the three key branches active in EPIC 82:
1. `main` (Production baseline: `616063e18f56504f1ab401ddafb403a0ad40c235`)
2. `audit/epic82-main-hardening` (Phase 1 hardening branch: `bb7e573ab71bbfcad1f5c0c28abed853da46ba92`)
3. `feat/epic82-sharp-t60-scanner` (Phase 2 research branch: `5ba421859ba91918b2ec13a04aaa4f27a3d5c6bb`)

```
                                  [9fcc42f] (Common Ancestor)
                                   /       \
                                  /         \
   (Production Track)            /           \ (Research Track)
  [fa8a3f4] Terminal UI         /             \ [a719a11] EPIC 75 Odds Microstructure
  [e46ca03] UI Deploy Report   /               \ [2e62cc5] Microstructure Artifacts
  [5512a19] Monetization/DB   /                 \ [623f5a5] Forensic Deliverables
  [616063e] (main HEAD)      /                   \ [89bdec2] Corrupted Tick Filter
            │               /                     \ [c1ba1ac] Finalize 75.2 Deliverables
            │              /                       \ [5ba4218] EPIC 81 Unified DC & Paper Pipeline
  [e63b662] Surgical Port /                         │ (feat/epic81-unified-dc-paper-pipeline)
  [bb7e573] Phase 1 Docs /                          │
  (audit/epic82-main-hardening)                     └── [5ba4218] (feat/epic82-sharp-t60-scanner)
```

---

## 2. Commit Hashes & Ancestry Verification

### 2.1 Branch HEAD Identifiers
- **`main`:** `616063e18f56504f1ab401ddafb403a0ad40c235` (`616063e`)
- **`audit/epic82-main-hardening`:** `bb7e573ab71bbfcad1f5c0c28abed853da46ba92` (`bb7e573`)
- **`feat/epic81-unified-dc-paper-pipeline`:** `5ba421859ba91918b2ec13a04aaa4f27a3d5c6bb` (`5ba4218`)
- **`feat/epic82-sharp-t60-scanner`:** `5ba421859ba91918b2ec13a04aaa4f27a3d5c6bb` (`5ba4218`)

### 2.2 Exact Merge Bases
- **Merge Base (`main`, `audit/epic82-main-hardening`):**  
  `616063e18f56504f1ab401ddafb403a0ad40c235` (`main` HEAD).  
  *Proof:* `audit/epic82-main-hardening` is a clean direct descendant of `main` with 2 commits ahead and 0 commits behind.
- **Merge Base (`main`, `feat/epic82-sharp-t60-scanner`):**  
  `9fcc42f2accd28e8ce8ca63034a62a197145f50d` (`9fcc42f`: `feat(provider): harden api-sports request governance and lock direct paths`).  
  *Divergence:* `main` is 4 commits ahead of the merge base; `feat/epic82-sharp-t60-scanner` is 6 commits ahead of the merge base.

---

## 3. Critical Code Divergence & `FeedOutlierGuard` Audit

### 3.1 Status of `FeedOutlierGuard` in Phase 2
The user explicitly warned:
> *"Artinya, jangan mengasumsikan Phase 2 otomatis membawa FeedOutlierGuard dari branch hardening. Antigravity harus membuktikan hubungan ancestor dan perbedaan kode kedua branch sebelum integrasi."*

Our forensic comparison confirms the exact state:
1. **Module Presence:** `src/engine/pipeline/feedOutlierGuard.ts` exists on BOTH branches:
   - On `feat/epic82-sharp-t60-scanner`, it was authored and committed in `5ba4218` as part of EPIC 81 Part B.
   - On `audit/epic82-main-hardening`, it was surgically ported in `e63b662`.
2. **Service Wiring Discrepancy:**
   - In `audit/epic82-main-hardening`, `FeedOutlierGuard` is actively wired into `dailyPredictionRefreshService.ts` at the candidate ingestion boundary (lines 831 and 988), filtering incoming soft quotes against sharp Pinnacle odds.
   - In `feat/epic82-sharp-t60-scanner`, `dailyPredictionRefreshService.ts` has the rejection type `OUTLIER_QUOTE_REJECTED`, but the pre-match execution orchestrator is decoupled into `scripts/research/epic81/paper_trading_pipeline.py`.
3. **Governance Enforcement:**
   - **No automatic git merge is permitted.** Merging `feat/epic82-sharp-t60-scanner` into `main` or `audit/epic82-main-hardening` would contaminate production with 6 research commits and unvalidated model pipelines.
   - The two branches must remain strictly isolated.

---

## 4. Working Tree & Untracked File Governance

### 4.1 Tracked vs Untracked Inventory
On branch `feat/epic82-sharp-t60-scanner`:
- Tracked research additions:
  - `scripts/research/epic81/` (Unified pricing kernel, backtest, benchmark)
  - `data/research/epic81/` (Walkforward summary, data availability matrix, qualified bets)
  - `reports/EPIC_81_*` (Specification, walkforward backtest report, architecture)
  - `tests/epic81/` (Deterministic Python and Node.js QA test suites)
- Untracked historical artifacts from legacy epics:
  - `canonical_research_v1.parquet` (17,352 historical fixtures)
  - `data/research/holdout_2026_2027/` (Frozen 2026-27 holdout dataset)
  - Legacy test files (`tests/epic67/` through `tests/epic75/`)

---

## 5. Branch Integrity Verdict

```
========================================================================================
                          BRANCH INTEGRITY AUDIT: PASS
- Merge bases mathematically established and verified.
- Production branch (audit/epic82-main-hardening) isolated from research.
- Phase 2 branch (feat/epic82-sharp-t60-scanner) correctly positioned at 5ba4218.
- Zero premature merges executed.
========================================================================================
```
