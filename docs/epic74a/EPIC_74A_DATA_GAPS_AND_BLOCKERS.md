# EPIC 74A: Forensic Data Gaps, Execution Blockers & Remediation Roadmap

**Document Version:** 1.0  
**Audit Timestamp:** 2026-11-18  
**Scope:** Explicit Identification of Missing Infrastructure, Blocked Market Paths, and Prerequisites for Prospective Research  

---

## 1. Master Forensic Blocker Matrix

| Blocker ID | Research Domain | Underlying Defect / Missing Asset | Severity | Status | Remediation Prerequisite |
| :---: | :--- | :--- | :---: | :---: | :--- |
| **BLK-01** | **BTTS Historical Backtesting** | $0$ of $17,352$ matches in `canonical_research_v1.parquet` contain historical BTTS odds. Shadow ledger contains only $15$ unclosed picks. | **CRITICAL** | **`DATA_BLOCKED`** | Provision commercial historical BTTS odds feed or restrict BTTS strictly to prospective data collection. |
| **BLK-02** | **Execution Latency Testing** | Historical database stores daily dates and discrete open/close snapshots. No sub-minute tick timestamps exist to test $30\text{s}$, $60\text{s}$, $180\text{s}$ latency degradation. | **HIGH** | **`HYPOTHETICAL_EXECUTION_ONLY`** | Ingest streaming websocket order book snapshots or record timestamped real-time odds deltas. |
| **BLK-03** | **Pre-2019 Closing Odds** | Seasons 2015/16 through 2018/19 ($5,858$ matches) have $0\%$ closing AH/OU quotes in football-data archives. | **MODERATE** | **`SECTOR_BLOCKED`** | Restrict all closing line value evaluations strictly to modern era (Seasons 2019/20 to 2025/26, $11,494$ matches). |
| **BLK-04** | **Soft-Book Execution Realism** | Bet365 quotes represent informational snapshots without recorded max stake limits, user account restrictions, or bet acceptance latencies. | **HIGH** | **`HYPOTHETICAL_EXECUTION_ONLY`** | Implement live shadow bet-placement recording with simulated/observed liquidity limits. |
| **BLK-05** | **Cross-Market Pricing Residuals** | A 3-parameter score distribution ($\lambda_H, \lambda_A, \rho$) exhibits $> 2.0\text{ pp}$ pricing residuals against Asian Handicap in $7\%$ of fixtures. | **MODERATE** | **`FILTER_ENFORCED`** | Filter out inconsistent fixtures ($\sum \epsilon^2 > 0.02$) using a `CROSS_MARKET_INCONSISTENT` flag. |

---

## 2. Deep Dive on Critical Blockers

### BLK-01: The Absolute BTTS Data Absence
- **Empirical Fact:** Across 11 seasons and 17,352 matches in the canonical dataset, there is not a single column storing historical Both Teams To Score opening or closing prices.
- **Consequence:** It is mathematically impossible to evaluate whether a model generates positive CLV or profitable flat-stake returns on BTTS using historical data.
- **Prohibition:** Any report claiming historical backtest profitability for BTTS is **fabricated or invalid**. BTTS must remain strictly a theoretical mathematical derivation ($P(\text{BTTS}) = \sum_{h \ge 1, a \ge 1} M_{h,a}$) until prospective data is ingested.

### BLK-02: The Intraday Latency Myth
- **Empirical Fact:** The historical dataset records match dates as `2023-08-12` and opening/closing odds. It does not record whether the opening quote occurred at 09:15:32 UTC or 14:22:10 UTC, nor how many seconds elapsed before bookmakers adjusted prices.
- **Consequence:** Simulating a 30-second or 60-second execution delay on historical data cannot be computed from real price trajectories; it would require inventing an ungrounded synthetic decay function.
- **Prohibition:** Do not fabricate latency decay curves. Mark all historical execution models as `HYPOTHETICAL_EXECUTION_ONLY`.

---

## 3. Unblocking Prerequisites for Future Epics

Before any execution-aware production system (EPIC 74B or beyond) can be authorized:
1. **Prospective Real-Time Odds Logging:** A dedicated ingestion worker must capture live odds snapshots at fixed intervals ($t - 12\text{h}, t - 4\text{h}, t - 1\text{h}, t - 15\text{m}$) with verified millisecond timestamps.
2. **BTTS Live Ingestion:** Live odds collection must include BTTS lines alongside 1X2, AH, and OU.
3. **Execution Limit Grounding:** Track actual minimum/maximum allowed stakes on monitored sportsbooks.
