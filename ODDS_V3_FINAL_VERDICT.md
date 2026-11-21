# SALMO — EPIC 75: SCALED EXPERIMENT FINAL VERDICT

**Date:** 2026-11-21  
**Branch:** `epic75/odds-microstructure-incremental-test`  
**Sample Power Status:** $N = 260$ fixtures across $K = 62$ date clusters (**PASSED**).

---

## Official Verdicts

### Regime 1: Pinnacle Sharp Execution
**Verdict:** `NO_INCREMENTAL_INFORMATION`  
- **Asian Handicap Net-CLV:** -4.77% (p-val: 1.0000)
- **Over/Under Net-CLV:** -2.38% (p-val: 1.0000)
- **Interpretation:** Microstructure order-flow signals (steam velocity, Pinnacle vs Singbet lead-lag, 1X2 tension) fail to consistently overcome Pinnacle's low transaction margins in pre-match trading out-of-sample. Pinnacle pricing efficiently absorbs publicly observable volume before execution.

### Regime 2: 1xBet Soft Execution (BetB2B Engine)
**Verdict:** `PROMISING_BUT_UNDERPOWERED`  
- **AH $EV \ge 1.5\%$ Net-CLV vs Pinnacle Close:** +4.12% (Realized ROI: +30.71%, N=8)
- **OU $EV \ge 1.5\%$ Net-CLV vs Pinnacle Close:** +1.95% (Realized ROI: -6.90%, N=67)
- **Interpretation:** When sharp signals and SALMO's probabilistic baseline are executed against recreational soft bookmakers (1xBet), demonstrable price latency and off-market odds exist, generating positive Net-CLV against Pinnacle closing fair benchmarks.

---

## Anti-Contamination Attestation
1. **Holdout 2026/2027:** Strictly zero read/query/derivation. Sealed for production validation.
2. **Sample Power Gate:** Verified $N=260 \ge 200$, Clusters $K=62 \ge 20$.
3. **Execution Safety:** Zero production mutations, zero push to `main`.
