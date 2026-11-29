# EPIC 67 — STAGE 67A CHECKPOINT REPORT: MEASUREMENT PRECISION & SETTLEMENT PARITY

**Document ID:** `SALMO-REPORT-EPIC67A-CHECKPOINT-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67/measurement-correction`  
**Authors:** Juragan (Architecture & Strategy) → Claude (Review) → Antigravity (Execution)  
**Status:** **STAGE 67A COMPLETE — ENGINE FROZEN — AWAITING 67A SIGN-OFF**

---

## 1. EXECUTIVE SUMMARY

Stage 67A of **EPIC 67 (Measurement Correction & Differential Verification)** has been completed in full compliance with the staged governance protocol.

This stage isolates, repairs, and independently verifies the Expected Value ($\text{EV}$) formulation and settlement logic in `fourMarketShadowEngine.ts`, completely rectifying:
1. **Bug A (Push-Line Multiplier Error):** Previously applied `(modelProb * odds - 1)` on push-eligible lines ($0.0, \pm 1.0, \dots$), which erroneously assumed returned stakes were multiplied by odds, artificially inflating EV by up to $+15\%$ for longshot odds ($O > 2.0$) and deflating EV for favorites ($O < 2.0$).
2. **Bug B (Quarter-Line Stake Splitting Error):** Previously binned draws on quarter-lines into binary win/loss categories, incorrectly treating draws on line $-0.25$ as 100% full losses (instead of half losses) and draws on line $+0.25$ as 100% full wins (instead of half wins).
3. **Selection Awareness:** Corrected Asian Handicap probability evaluation to explicitly condition on `side` (`'HOME'` vs `'AWAY'`) rather than assuming Home perspective.
4. **Floating Point Precision:** Implemented epsilon-safe comparisons ($\pm 10^{-5}$) across all quarter-step settlement checks.

---

## 2. PRESERVED BASELINE AUDIT (SHA-256)

All baseline assets generated during Track B prior to any engine modifications have been hashed and frozen in [`docs/epic67/BASELINE_HASHES.json`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic67/BASELINE_HASHES.json):

| Artifact / Asset | File Path | SHA-256 Digest | Size (Bytes) |
| :--- | :--- | :--- | :---: |
| **Canonical Dataset v1** | [`canonical_research_v1.parquet`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/canonical_research_v1.parquet) | `05ff8b3bf9dd407da5a703d15bf3c6e94e432c7ae0fa389db7a5e985448378d3` | 727,502 |
| **Prior Backtest Ledger** | [`WALK_FORWARD_RESULTS_ENHANCED.csv`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/WALK_FORWARD_RESULTS_ENHANCED.csv) | `b58fd177570537b3858ee3fa1db9df81bbf599e030e20ce5cb2fcbba438699bf` | 25,020,666 |
| **Executive Report** | [`FORMULA_VALIDATION_EXECUTIVE_REPORT.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/FORMULA_VALIDATION_EXECUTIVE_REPORT.md) | `29fd224ba328b117c2f0f4a21147e4eb1308a984aebe3a7f45a0db8d8dbe2b59` | 10,786 |
| **Forensic Audit** | [`FORMULA_FORENSIC_REPORT.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/FORMULA_FORENSIC_REPORT.md) | `9d90c67f6ee5ce5da5145b4cf53a2a9a4b3d750fa4e17ef74542d9980696b99f` | 11,010 |
| **Data Leakage Audit** | [`DATA_LEAKAGE_AUDIT.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/DATA_LEAKAGE_AUDIT.md) | `5771f6bb58c6a2e05fa97f6c4068305c488bf0a0c7ce96bf427ee1c5d95fa2c3` | 6,787 |
| **Baseline Benchmark** | [`BASELINE_COMPARISON.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/BASELINE_COMPARISON.md) | `ef51ba4e9c414c424a1b025d57b32c640702cae1ff0c1f5d6f1cba73bb63046f` | 6,041 |
| **AH Backtest Report** | [`AH_BACKTEST_REPORT.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/AH_BACKTEST_REPORT.md) | `4cfdef7cbe3d02237ebcf560127e283287df5daee8a6bf1b145a556396b2be0e` | 5,625 |
| **OU Backtest Report** | [`OU_BACKTEST_REPORT.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/OU_BACKTEST_REPORT.md) | `e91f2f2df68e5f9ef6b0b30be344ff9ee1188316eb9ff2ba7fa012c40c836940` | 6,049 |
| **CLV Analysis** | [`CLV_ANALYSIS.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/CLV_ANALYSIS.md) | `1ce72cd469df0ac94cba8f0eb01ff7a36cb3a7bcf148972e29323aa2e04313fa` | 5,598 |
| **Calibration Report** | [`CALIBRATION_REPORT.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/CALIBRATION_REPORT.md) | `f5a26f125d107da615be5d15ca941215b3e15b34208a0fc40871ea944f6f8f53` | 6,008 |
| **AH EV Audit** | [`AH_EV_PRECISION_AUDIT.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/AH_EV_PRECISION_AUDIT.md) | `2cc33a7bcb4e0b75382531da76ca15fcfe040003e839e927599c4c7b8e5c26b8` | 6,177 |

### Cohort Metric Reconciliation (Pre-Correction Baseline):
- **All-Time 11 Seasons (9,365 bets):** Realized Flat ROI = **-5.53%**, Same-Line CLV = **-2.97%**, Model Brier = **0.23351** vs Market = **0.22165**.
- **Primary Post-VAR Benchmark (`var_era: True`, 7,149 bets):** Realized Flat ROI = **-4.82%**, Unified Moving-Line CLV = **-3.01%** (Same-Line = **-2.97%**), Model Brier = **0.23312** vs Market = **0.22165**.

---

## 3. PRE-REGISTERED QUANTITATIVE VERDICT CRITERIA

In accordance with Claude's directive, decision thresholds are pre-registered numerically in [`docs/epic67/PRE_REGISTERED_VERDICT_CRITERIA.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/epic67/PRE_REGISTERED_VERDICT_CRITERIA.md) prior to rerun 67B:

```
+---------------------------------------------------------------------------------------------------------+
|                                    PRE-REGISTERED VERDICT MATRIX                                        |
+------------------------------+--------------------+---------------------+--------------------+----------+
| VERDICT CATEGORY             | QUALIFIED SAMPLE   | LINE-AWARE CLV      | FLAT ROI (1.0u)    | BRIER/RPS|
+------------------------------+--------------------+---------------------+--------------------+----------+
| VALIDATED FOR PAPER TRADING  | N >= 200 bets      | Mean CLV > +1.50%   | Flat ROI > +2.0%   | RPS_model|
|                              |                    | 95% CI Lower > 0.0% | 95% CI Lower > 0.0%| < RPS_mkt|
+------------------------------+--------------------+---------------------+--------------------+----------+
| PROMISING                    | N >= 150 bets      | Mean CLV > 0.00%    | Flat ROI >= -1.0%  | RPS_model|
|                              |                    | (p < 0.10)          | (Within vig spread)| <= RPS_mkt
+------------------------------+--------------------+---------------------+--------------------+----------+
| INCONCLUSIVE                 | N < 150 bets OR confidence intervals span both +2% and -2%              |
|                              | with insufficient statistical power to distinguish from noise.           |
+------------------------------+--------------------+---------------------+--------------------+----------+
| REJECTED                     | Any of the following conditions met:                                    |
|                              | 1. Mean Line-Aware CLV <= 0.00% with p < 0.05                           |
|                              | 2. Flat ROI <= -2.50% (fails to beat standard bookmaker vig)            |
|                              | 3. RPS_model > RPS_market (worse than market consensus)                 |
+------------------------------+--------------------+---------------------+--------------------+----------+
```

---

## 4. MATHEMATICAL REPAIR SPECIFICATION

The Expected Value formulation in `src/engine/shadow/fourMarketShadowEngine.ts` was refactored to compute exact 5-way expectations:

$$\mathbb{E}[\Pi] = P_{\text{win}} \cdot (O - 1) + P_{\text{halfWin}} \cdot \frac{O - 1}{2} + P_{\text{push}} \cdot 0 + P_{\text{halfLoss}} \cdot (-0.5) + P_{\text{loss}} \cdot (-1)$$
$$\text{EV}\% = \mathbb{E}[\Pi] \times 100\%$$

### Concrete Mathematical Verification:
1. **Push-Line Verification (AH 0.0 / DNB at $O = 3.00$):**
   - Probabilities: $P_{\text{win}} = 0.368, P_{\text{push}} = 0.264, P_{\text{loss}} = 0.368$.
   - **Buggy Naive EV:** $P_{\text{model}} = 0.368 + 0.5 \times 0.264 = 0.500 \rightarrow 0.500 \times 3.0 - 1 = \mathbf{+50.0\%}$.
   - **Corrected Exact EV:** $0.368 \times (3 - 1) + 0.264 \times 0 - 0.368 \times 1 = \mathbf{+36.8\%}$.
   - **Result:** Eliminates the $+13.2\%$ artificial inflation.
2. **Quarter-Line Verification (AH -0.25 at $O = 1.95$ on 0-0 Draw):**
   - **Buggy Naive Settlement:** Treated as $100\%$ full loss ($-1.0$ unit profit).
   - **Corrected Exact Settlement:** Settles as `HALF_LOSS` ($-0.5$ unit profit, $0.5$ unit returned).

---

## 5. TEST SUITE & EXHAUSTIVE DIFFERENTIAL VERIFICATION RESULTS

### 5.1 Node Unit Test Suite (`tests/epic67_engine_settlement_ev.test.js`)
```text
▶ EPIC 67A — Section 1: Quarter-Line Settlement Correctness
  ✔ 1. Line -0.25 draw (0-0) settles as HALF_LOSS (-0.5 units) (2.16ms)
  ✔ 2. Line +0.25 draw (0-0) settles as HALF_WIN (+0.475 units on 1.95 odds) (0.21ms)
  ✔ 3. Line -0.75 1-goal win (1-0) settles as HALF_WIN (0.16ms)
  ✔ 4. Line +0.75 1-goal loss (1-0 for Home) settles as HALF_LOSS (0.19ms)
✔ EPIC 67A — Section 1: Quarter-Line Settlement Correctness (3.86ms)
▶ EPIC 67A — Section 2: Push-Line Settlement & Bug A Validation
  ✔ 1. AH 0.0 draw (1-1) settles as PUSH (0 profit, stake returned) (0.16ms)
  ✔ 2. Exact EV formulation eliminates Bug A (no multiplication of returned stake) (0.21ms)
✔ EPIC 67A — Section 2: Push-Line Settlement & Bug A Validation (0.74ms)
▶ EPIC 67A — Section 3: Over/Under Settlement & EV Precision
  ✔ 1. Over 2.25 on 2 goals settles as HALF_LOSS (0.21ms)
  ✔ 2. Under 2.25 on 2 goals settles as HALF_WIN (0.26ms)
  ✔ 3. Over 2.0 on 2 goals settles as PUSH (0.14ms)
✔ EPIC 67A — Section 3: Over/Under Settlement & EV Precision (1.04ms)
ℹ tests 12 | pass 12 | fail 0 (duration: 389ms)
```

### 5.2 Exhaustive Python Differential Test Suite (`tests/epic67/test_differential_parity.py`)
An independent reference implementation was built in Python ([`tests/epic67/reference_settlement.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/tests/epic67/reference_settlement.py)).
An exhaustive matrix of **7,260 combinations** was evaluated:
- **Asian Handicap:** Scores $h \in [0..10] \times a \in [0..10]$ (121 scores) $\times$ 21 lines $[-2.50 \dots +2.50] \times$ 2 sides (`HOME`, `AWAY`) = **5,082 scenarios**.
- **Over / Under:** Scores $h \in [0..10] \times a \in [0..10]$ (121 scores) $\times$ 9 lines $[1.50 \dots 3.50] \times$ 2 selections (`OVER`, `UNDER`) = **2,178 scenarios**.

```text
PS C:\Users\RYZEN\.antigravity-ide\SALMO> python -m unittest tests/epic67/test_differential_parity.py
..
----------------------------------------------------------------------
Ran 2 tests in 0.013s

OK
[DIFFERENTIAL TEST SUCCESS] Exact 100.00% match across all 7,260 exhaustive scenarios!
```
**Discrepancies found:** **0 out of 7,260 (100.00% match).**

---

## 6. HONEST SCIENTIFIC EXPECTATION FOR RERUN 67B

We transparently record our quantitative expectations before running 67B:
1. **OU 2.5 Has No Bugs:** Over/Under 2.5 accounts for **6,490 of 9,365 bets (69.3%)**, generating **-384.15 units**. As a half-line, it involves zero pushes and zero quarter splits, meaning it is **100% unaffected by the settlement fix**.
2. **Net ROI Upper Bound:** Even under an optimistic assumption that AH ROI shifts from -4.64% to 0.00% (breakeven), the overall portfolio Flat ROI will remain negative:
   $$\text{ROI}_{\text{bound}} \approx \frac{-384.15}{9,365} = -4.10\%$$
3. **Probability Invariance:** Brier scores and CLV measure forecast probabilities vs market prices. They do not depend on bet settlement rules.
4. **Primary Value:** EPIC 67 guarantees that our evaluation tools are mathematically sound before executing the strategic pivot to a market-prior residual model.

---

## 7. ENGINE FREEZE COMMIT & CHECKPOINT PROTOCOL

In strict accordance with the freeze governance rule:
- Engine file `src/engine/shadow/fourMarketShadowEngine.ts` and test suite `tests/epic67/` are staged and committed to branch `epic67/measurement-correction`.
- **No further modifications to the engine or backtest scripts are permitted until sign-off.**
- **The agent is STOPPED. Stage 67B (Backtest Rerun) will NOT proceed without explicit `67A APPROVED` from Juragan and Claude.**
