# EPIC 67B — PHASE 0: FORENSIC BASELINE & DATA RECONCILIATION REPORT

**Document ID:** `SALMO-REPORT-EPIC67B-BASELINE-RECON-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67b/market-anchored-model`  
**Governance Hierarchy:** Juragan (Product Owner) → Claude (Review) → Antigravity (Execution)  
**Status:** **PHASE 0 CERTIFIED & FROZEN**

---

## 1. RECONCILIATION OF PREVIOUS EMPIRICAL BASELINE

All previous model metrics from the standalone v1.2 formula have been independently audited, reconciled, and decomposed across regimes, markets, and selections.

### 1.1 Complete Reconciliation Breakdown

| Cohort Period | Market | Selection Side | Qualified Sample ($N$) | Total Stake (Units) | Net Profit (Units) | Realized Flat ROI | Sample with Pinnacle Close | Mean No-Vig CLV (%) | Beat Close Rate (%) | Illustrative Breakeven Ceiling ROI |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ALL SEASONS** | **ALL** | **ALL** | **9,365** | **9,365.0** | **-517.67** | **-5.53%** | **5,563** | **-2.97%** | **29.15%** | **-4.10%** |
| ALL SEASONS | AH | ALL | 2,875 | 2,875.0 | -133.52 | -4.64% | 1,842 | -2.09% | 34.69% | N/A |
| ALL SEASONS | AH | HOME | 1,142 | 1,142.0 | -83.61 | -7.32% | 728 | -1.50% | 38.05% | N/A |
| ALL SEASONS | AH | AWAY | 1,733 | 1,733.0 | -49.91 | -2.88% | 1,114 | -2.53% | 32.50% | N/A |
| ALL SEASONS | OU | ALL | 6,490 | 6,490.0 | -384.15 | -5.92% | 3,721 | -3.18% | 26.42% | N/A |
| ALL SEASONS | OU | OVER | 2,761 | 2,761.0 | -136.41 | -4.94% | 1,586 | -3.78% | 23.58% | N/A |
| ALL SEASONS | OU | UNDER | 3,729 | 3,729.0 | -247.74 | -6.64% | 2,135 | -2.73% | 28.52% | N/A |
| **PRE-VAR** | **ALL** | **ALL** | **2,216** | **2,216.0** | **-172.74** | **-7.79%** | **0** | **N/A** | **N/A** | **-6.94%** |
| PRE-VAR | AH | ALL | 846 | 846.0 | -18.94 | -2.24% | 0 | N/A | N/A | N/A |
| PRE-VAR | AH | HOME | 277 | 277.0 | +12.05 | +4.35% | 0 | N/A | N/A | N/A |
| PRE-VAR | AH | AWAY | 569 | 569.0 | -30.99 | -5.45% | 0 | N/A | N/A | N/A |
| PRE-VAR | OU | ALL | 1,370 | 1,370.0 | -153.80 | -11.23% | 0 | N/A | N/A | N/A |
| PRE-VAR | OU | OVER | 612 | 612.0 | -24.49 | -4.00% | 0 | N/A | N/A | N/A |
| PRE-VAR | OU | UNDER | 758 | 758.0 | -129.31 | -17.06% | 0 | N/A | N/A | N/A |
| **POST-VAR** | **ALL** | **ALL** | **7,149** | **7,149.0** | **-344.93** | **-4.82%** | **5,563** | **-2.97%** | **29.15%** | **-3.22%** |
| POST-VAR | AH | ALL | 2,029 | 2,029.0 | -114.58 | -5.65% | 1,842 | -2.09% | 34.69% | N/A |
| POST-VAR | AH | HOME | 865 | 865.0 | -95.66 | -11.06% | 728 | -1.50% | 38.05% | N/A |
| POST-VAR | AH | AWAY | 1,164 | 1,164.0 | -18.92 | -1.63% | 1,114 | -2.53% | 32.50% | N/A |
| POST-VAR | OU | ALL | 5,120 | 5,120.0 | -230.35 | -4.50% | 3,721 | -3.18% | 26.42% | N/A |
| POST-VAR | OU | OVER | 2,149 | 2,149.0 | -111.92 | -5.21% | 1,586 | -3.78% | 23.58% | N/A |
| POST-VAR | OU | UNDER | 2,971 | 2,971.0 | -118.43 | -3.99% | 2,135 | -2.73% | 28.52% | N/A |

*Full machine-readable ledger:* [`docs/epic67b/EPIC67B_COHORT_AUDIT.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic67b/EPIC67B_COHORT_AUDIT.csv)

---

## 2. SCIENTIFIC RE-LABELING OF THE -4.10% FIGURE

Per Directive Section 1.2, previous references to -4.10% are formally clarified and re-labeled:

> **Label:** **"Illustrative best-case ceiling under the speculative assumption that Asian Handicap reaches exactly breakeven."**
> 
> - **Mathematical Derivation:**
>   - In All-Seasons cohort: OU component lost **-384.15 units** across 6,490 bets. If the remaining 2,875 AH bets produced **0.00 units** (exact breakeven), portfolio ROI would be:
>     $$\text{ROI}_{\text{ceiling, all-seasons}} = \frac{-384.15 + 0.00}{9,365} = -4.1019\% \approx \mathbf{-4.10\%}$$
>   - In Post-VAR primary benchmark cohort: OU component lost **-230.35 units** across 5,120 bets. If Post-VAR AH produced **0.00 units**, portfolio ROI would be:
>     $$\text{ROI}_{\text{ceiling, post-VAR}} = \frac{-230.35 + 0.00}{7,149} = -3.2221\% \approx \mathbf{-3.22\%}$$
> - **What it is NOT:**
>   - It is **NOT** a lower confidence bound.
>   - It is **NOT** a measured empirical performance metric.
>   - It is **NOT** evidence that the portfolio will achieve this result.
> - If AH remains negative (as measured at -4.64% all-seasons and -5.65% post-VAR), actual portfolio ROI is substantially lower (-5.53% all-seasons, -4.82% post-VAR).

---

## 3. AUDIT OF SUSPICIOUS STAGE B TEST LOG SEQUENCE

Directive Section 8 item 6 flagged a suspicious log sequence during Stage B execution:
```text
Daily calls so far: 0.
...
HALT: Daily hard stop reached (4250/4250 calls used today).
```

### Forensic Diagnosis:
- In [`tests/dribble360/test_harvest_harness.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/tests/dribble360/test_harvest_harness.py#L187-L197):
  ```python
  def test_08_daily_cap_halt(self):
      """Test that runner halts immediately if daily limit (4250) has been reached."""
      with patch.dict(os.environ, {"DRIBBLE360_API_KEY": "drb_test_dummy_key"}), \
           patch.object(HarvestLedger, "get_today_requests", return_value=4250), \
           patch("urllib.request.urlopen") as mock_url:
          run_harvest(tier="P0", max_calls=10)
          mock_url.assert_not_called()
  ```
- **Finding:** Test `test_08` specifically mocked `get_today_requests` to return `4250` in order to test that `run_harvest` immediately halts and prints the safety warning before any HTTP call.
- **Verification:**
  1. The log was emitted by `unittest` running `test_08_daily_cap_halt`.
  2. The SQLite database `harvest_ledger.sqlite` on disk was confirmed at **0 requests**.
  3. Actual live API calls consumed to date remain strictly **0 calls**.
- **Conclusion:** This was a mocked unit test fixture verifying the safety circuit-breaker, NOT a production accounting defect or real quota exhaustion.

---

## 4. INPUT CRYPTOGRAPHIC MANIFEST

| Input File | SHA-256 Digest | Size (Bytes) | Role |
| :--- | :--- | :---: | :--- |
| `canonical_research_v1.parquet` | `05ff8b3bf9dd407da5a703d15bf3c6e94e432c7ae0fa389db7a5e985448378d3` | 727,502 | Frozen canonical historical fixtures |
| `WALK_FORWARD_RESULTS_ENHANCED.csv`| `b58fd177570537b3858ee3fa1db9df81bbf599e030e20ce5cb2fcbba438699bf` | 25,020,666 | Prior backtest ledger (v1.2 baseline) |
| `fourMarketShadowEngine.ts` | (Commit `1818c7a`) | 20,441 | EPIC 67A verified settlement engine |
| `reference_settlement.py` | `9b3eb1ff33df19f56477161b36968d9047ea63b2167c7e5a87e02584102c918c` | 2,752 | Independent Python reference engine |
| `ts_settlement_grid.json` | `75f1b80db2687a419eb930514ca660d5bfa78ee1da4c0627e16345ec99be3c16` | 711,882 | 7,260 exhaustive differential test grid |
