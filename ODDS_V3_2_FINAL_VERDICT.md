# SALMO — EPIC 75.2: FINAL FORENSIC VERDICT & RESEARCH AUDIT
**Document ID:** `ODDS_V3_2_FINAL_VERDICT.md`  
**Evaluation Scope:** EPIC 75 V3 & V3.2 Odds Microstructure & Soft-Execution Experiment  
**Branch:** `epic75/odds-microstructure-incremental-test`  
**Audit Date:** 2026-11-21  
**Classification:** Senior Quantitative Research Audit | Read-Only | Zero-Leakage  

---

## 1. Formal Verdict Declaration

```
========================================================================================
                                 SALMO FINAL VERDICT:
                             PROMISING_BUT_UNPROVEN
========================================================================================
```

### Verdict Justification Summary:
1. **Promising Signals:**  
   Soft-book execution on 1xBet Asian Handicap (AH) generates positive Net-CLV ($+2.26\%$ to $+2.58\%$ after deduplication) and a $100\%$ beat-the-close rate against Pinnacle devigged fair prices, yielding $+20.56\%$ realized ROI. Asian Handicap demonstrates substantially superior market microstructure properties compared to Over/Under (OU).
2. **Unproven Statistical Evidence:**  
   - **Severe Pseudo-Replication ($N=5$):** The reported $N=8$ AH bets come from only **5 unique matches**. A single match (*Atletico Madrid vs Athletic Bilbao*) was bet 3 times across all decision horizons, accounting for $60\%$ of all winning bets and $117\%$ of total AH Net PnL.
   - **Multiple Testing Rejection:** Under Holm-Bonferroni family-wise error rate control ($K=12$), AH Net-CLV yields an adjusted $p$-value of $p_{\text{adj}} = 0.5664$, failing to reject the null hypothesis of zero incremental edge.
   - **Microstructure Asymmetry:** Group B is mathematically a **synchronous cross-bookmaker basis spread**, not a directional lead-lag indicator. Pinnacle leads Singbet in tick velocity ($2.95\times$) and update frequency; Singbet does not lead Pinnacle.

---

## 2. Comprehensive Audit Synthesis (5 Critical Angles)

### Angle 1: Fixture Uniqueness & Pseudo-Replication (P0)
- **Observed Defect:** In `ODDS_V3_REGIME2_1XBET_BETS.csv`, repeated evaluation at `Bucket_1_Early`, `Bucket_2_Mid`, and `Bucket_3_Lineup` resulted in logging multiple bets on the same 90-minute match.
- **Quantitative Impact:**
  - **Asian Handicap:** 8 bet rows $\rightarrow$ **5 unique fixtures**. 
  - **Over/Under:** 67 bet rows $\rightarrow$ **38 unique fixtures** (21 fixtures repeated up to 3 times).
  - When deduplicated under Predeclared Policy A (Earliest Horizon Priority):
    $$\text{Net-CLV}_{\text{AH}}: +4.12\% \xrightarrow{\text{Deduplicated}} +2.58\% \quad (N=5)$$
    $$\text{Net-CLV}_{\text{OU}}: +1.95\% \xrightarrow{\text{Deduplicated}} +1.52\% \quad (N=38, \, p=0.1262)$$
  - Treating non-independent snapshots of the same sporting event as independent trials invalidates textbook $t$-tests and creates artificial sample size inflation.

### Angle 2: AH Lead-Lag (Group B) Mechanism (P0)
- **Observed Defect:** Feature Group B was labeled as "AH Lead-Lag: Pinnacle vs Singbet" and hypothesized to capture Asian syndicate order flow.
- **Quantitative Reality:**
  - In `feature_engine_v3.py`, the calculation is strictly:
    $$\text{feat\_B\_div\_mu\_pin\_sing}(t) = \mu_{\text{Pinnacle}}(t) - \mu_{\text{Singbet}}(t)$$
  - This is a contemporaneous basis spread at timestamp $t$, with zero temporal lead offset ($\Delta \tau = 0$).
  - Raw tick audit across shared markets shows Pinnacle averages **106.1 ticks and 100.0 price moves**, whereas Singbet averages only **36.0 ticks and 34.1 price moves**. Pinnacle quotes open 24–48 hours earlier and adjust with higher granularity.
  - Therefore, Singbet does not systematically lead Pinnacle. The small ablation lift ($\Delta R^2 = +0.0076$) reflects bookmaker price dispersion / uncertainty, not directional latency arbitrage.

### Angle 3: Net-CLV Reconstruction & Over/Under $-43.65\%$ Anomaly (P0)
- **Observed Defect:** At $EV \ge 3\%$, Over/Under bets produced $+3.27\%$ Net-CLV but suffered a catastrophic $-43.65\%$ realized ROI (11 wins, 24 losses; $31.4\%$ win rate).
- **Quantitative Analysis:**
  - Expected wins under Pinnacle closing probabilities: $20.33$ wins ($58.1\%$).
  - Exact Poisson-binomial test: the probability of observing $\le 11$ wins from these closing prices is $p = 0.0011$ ($0.11\%$).
  - Monte Carlo simulated ROI distribution ($100,000$ iterations) has a $95\%$ CI of $[-23.29\%, +35.67\%]$, with empirical probability $p = 0.0005$ of observing ROI $\le -43.65\%$.
  - **Root Cause Identified:** This extreme divergence was caused by **fixture duplication clustering**. Multiple losing bets were logged on the same low-scoring matches (e.g., three separate Under/Over losses each on *Burnley vs Bournemouth*, *Fulham vs West Ham*, and *Real Oviedo vs Atletico*), compounding drawdowns.

### Angle 4: Selection Bias & Threshold Sensitivity
- **Observed Defect:** Sweeping the EV threshold from $1.5\%$ to $5.0\%$ caused AH Net-CLV to appear to rise monotonically ($+4.12\% \rightarrow +6.78\%$).
- **Quantitative Reality:**
  - Raising the threshold simply filtered the sample down from 5 fixtures ($N=8$) to 2 fixtures ($N=4$), with the fixture *Atletico Madrid vs Athletic Bilbao* dominating the higher thresholds.
  - This is classic small-sample survivorship/selection bias rather than evidence of a calibrated edge curve.

### Angle 5: Family-Wise Error Rate Control (Holm-Bonferroni, $K=12$)
- Under the corrected one-sided bootstrap protocol, the 12 primary hypotheses yielded:
  - $H_9$ (1xBet AH Net-CLV $> 0$): Raw $p = 0.0472 \rightarrow p_{\text{adj}} = 0.5664$ (FAIL TO REJECT NULL).
  - $H_{10}$ (1xBet OU Net-CLV $> 0$): Raw $p = 0.0680 \rightarrow p_{\text{adj}} = 0.7480$ (FAIL TO REJECT NULL).
  - $H_1$ – $H_8$ (Sharp Pinnacle CLV & Edge): All null or negative.
- **Zero hypotheses survive family-wise correction.**

---

## 3. Master Comparative Audit Ledger

| Metric / Attribute | V3 Raw Report | V3.2 Policy A (Earliest) | V3.2 Policy B (Lineup) | Forensic Interpretation |
| :--- | :---: | :---: | :---: | :--- |
| **AH Bet Count ($N$)** | 8 | 5 | 5 | Reduced to 5 unique matches |
| **AH Mean Net-CLV** | **+4.12%** | **+2.58%** | **+2.26%** | Compressed by removing duplicate wins |
| **AH Bootstrap $p$-value** | 0.0184 | 0.0196 | 0.0154 | Nominally significant, but $N=5$ |
| **AH Holm-Adjusted $p$** | 0.5664 | > 0.50 | > 0.50 | Fails family-wise significance |
| **AH Beat Close Rate** | 100.0% | 100.0% | 100.0% | Consistently beats Pinnacle close |
| **AH Realized ROI** | +30.71% | +20.56% | +20.76% | Robustly positive on 5 fixtures |
| **OU Bet Count ($N$)** | 67 | 38 | 38 | Reduced to 38 unique matches |
| **OU Mean Net-CLV** | +1.95% | +1.52% | +1.05% | Weak positive margin |
| **OU Bootstrap $p$-value** | 0.0646 | 0.1262 | 0.2160 | Indistinguishable from noise |
| **OU Realized ROI** | -6.90% | -5.55% | -5.92% | Persistently negative |
| **Group B Feature Mechanism** | "Lead-Lag" | Basis Spread | Basis Spread | Synchronous difference, Pin leads |

---

## 4. Key Recommendations for Future Research (Stage 2)

1. **Mandate Fixture-Level Deduplication in Experiment Contracts:**  
   Future experiment specifications must strictly enforce that an evaluated betting strategy can log at most **one bet per match-market combination** (or treat multi-horizon bets as dynamic position adjustments under clustered variance).
2. **Re-Architect Group B to True Latency Indicators:**  
   If lead-lag is to be tested, it must compute directional time differences:
   $$\tau_{\text{lead}} = t_{\text{Pinnacle}}(\text{line change}) - t_{\text{Singbet}}(\text{line change})$$
   rather than static differences at decision time.
3. **Scale Asian Handicap Sample to $N \ge 100$ Unique Fixtures:**  
   Asian Handicap on soft books (1xBet, Bet365) remains the single most promising informational angle in SALMO. However, before committing capital or moving beyond Stage 1 research, this effect must be demonstrated across at least $100$ independent matches without snapshot duplication.
4. **Preserve Production & Holdout Boundaries:**  
   The 2026/27 holdout dataset and production environments remain completely unaccessed and uncompromised.
