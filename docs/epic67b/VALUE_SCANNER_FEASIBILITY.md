# EPIC 67B — VALUE SCANNER FEASIBILITY & EXECUTION PREREQUISITES

**Document ID:** `SALMO-REPORT-EPIC67B-VALUE-SCANNER-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67b/market-anchored-model`  
**Status:** **PHASE 5 DESIGNATED: `DATA_BLOCKED`**

---

## 1. PURPOSE & PRINCIPLES

Per Directive Section 6:
> "A market-anchored model that predicts closing movement does not automatically prove that a user can obtain positive EV at a soft bookmaker... If soft-book data is unavailable, mark this phase `DATA_BLOCKED` and do not simulate soft-book prices."

This document establishes the theoretical boundary between:
1. **Sharp Market Forecasting Edge:** Predicting directional movement in Pinnacle closing prices.
2. **Soft Bookmaker Execution Edge:** Capitalizing on lagging, stale, or off-market lines at recreational sportsbooks (e.g. Bet365, SkyBet, Unibet).

---

## 2. THE THREE DISTRIBUTIONS OF BETTING VALUE

In quantitative sports trading, three separate metrics must never be conflated:

```
[1. Pre-Match Sharp Deviation]               [2. Closing Line Value]                 [3. Realized Soft-Book ROI]
     EV_sharp = p_model * O_open - 1             CLV = (O_open * p_close) - 1            ROI = (Profit / Stake)
             |                                             |                                          |
             v                                             v                                          v
   Model opinion vs current                    Did the sharp market move in             Did the bet cash at the
   Pinnacle consensus. Fails                   our predicted direction? The gold        executable price? Subject
   if model has negative CLV.                  standard of predictive edge.             to sample variance.
```

---

## 3. AUDIT OF HISTORICAL SOFT-BOOK ODDS

To rigorously test an executable value scanner, historical data must contain:
1. High-frequency tick snapshots of soft-book odds (e.g. Bet365 opening and intermediate price changes).
2. Exact pre-match timestamps matching simultaneous Pinnacle odds snapshots.
3. Realistic execution latency (accounting for line movement and user execution delays).

### Audit Findings:
- Historical canonical archives (`canonical_research_v1.parquet`) contain opening consensus odds and Pinnacle closing odds.
- No granular tick logs or simultaneous timestamped soft-book order books exist in historical records spanning 2015–2026.
- In accordance with Hard Principle 0: **No fabricated data or simulated soft-book prices will be manufactured.**

---

## 4. FORMAL STATUS: `DATA_BLOCKED`

Because the historical empirical record lacks simultaneous soft-book price ticks, **Phase 5 cannot be empirically backtested**.
- Any claim of positive EV from a soft-book scanner without verified timestamped historical quotes is statistically invalid.
- Phase 5 is formally classified as **`DATA_BLOCKED`** until forward paper-trading tick infrastructure is established.
