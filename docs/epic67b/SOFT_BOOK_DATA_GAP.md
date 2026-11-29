# EPIC 67B — SOFT-BOOK HISTORICAL DATA GAP AUDIT

**Document ID:** `SALMO-AUDIT-EPIC67B-SOFT-BOOK-GAP-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic67b/market-anchored-model`  
**Status:** **OFFICIAL DATA GAP REGISTER**

---

## 1. NATURE OF THE GAP

| Required Field for Value Scanner Backtest | Current Canonical Status | Impact on Historical Validation |
| :--- | :--- | :--- |
| **Soft-Book Opening & Intermediate Odds** | Missing granular time-series | Cannot verify if stale soft-book odds existed when signal fired. |
| **Simultaneous Sharp vs Soft Timestamp** | Only single opening snapshot | Cannot verify if Pinnacle moved before or after the soft bookmaker. |
| **Execution Latency Buffer** | Not recorded | Cannot verify whether prices were available to a human bettor. |
| **Market Depth & Limit Availability** | Not recorded | Cannot model slippage or maximum stake size. |

---

## 2. GOVERNANCE PROTOCOL

1. **Zero Fabrication:** The agent will not synthesize or extrapolate artificial Bet365 or European soft-book historical lines.
2. **Forward Paper Trading Only:** Testing of the soft-book value scanner must be deferred to forward paper-trading in production shadows where live WebSockets / API ticks record genuine simultaneous order books.
3. **Historical Isolation:** Historical research remains strictly focused on sharp market movement (Pinnacle opening to Pinnacle closing).
