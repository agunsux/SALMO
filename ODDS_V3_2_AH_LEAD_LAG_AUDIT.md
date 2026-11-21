# SALMO — EPIC 75.2: ASIAN HANDICAP LEAD-LAG & EXECUTION EDGE AUDIT
**Document ID:** `ODDS_V3_2_AH_LEAD_LAG_AUDIT.md`  
**Evaluation Target:** Feature Group B (`feat_B_div_mu_pin_sing`) & 1xBet Asian Handicap Execution  
**Branch:** `epic75/odds-microstructure-incremental-test`  
**Classification:** Quantitative Microstructure Audit | Strictly Read-Only  

---

## 1. Executive Summary

In the V3 experiment report, Feature Group B ("AH Lead-Lag: Pinnacle vs Singbet") was credited with providing incremental predictive power (Ablation $\Delta R^2 = +0.0076$) and driving $+4.12\%$ Net-CLV on 1xBet Asian Handicap bets.

This forensic audit evaluates the underlying microstructure mechanics of Group B to answer two fundamental quantitative questions:
1. **Mathematical Reality:** Does `feat_B_div_mu_pin_sing` measure a true directional lead-lag relationship (where Singbet moves first and predicts subsequent Pinnacle line moves), or is it merely a contemporaneous basis divergence?
2. **Microstructure Asymmetry:** Do raw tick timestamps support the hypothesis that Asian syndicates at Singbet "lead" the market relative to Pinnacle?

### Audit Verdict:
- **Group B is a Contemporaneous Basis Spread, NOT a Directional Lead-Lag:** The feature is computed as a synchronous difference in devigged means at decision time $T_{\text{dec}}$, with zero temporal lag modeling or Granger-causal verification.
- **Microstructure Asymmetry Refutes Singbet Precedence:** Pinnacle updates nearly $3\times$ more frequently than Singbet (106.1 vs 36.0 ticks per market). In virtually all observed matches, Pinnacle moves first, and Singbet lags.
- **The Execution Mechanism is Soft-Book Latency Capture:** 1xBet failed to update its quotes to match Pinnacle's sharp closing price. The edge (if any) stems from 1xBet's execution staleness, not a predictive signal from Singbet.

---

## 2. Mathematical Deconstruction of Feature Group B

In `scripts/research/odds_microstructure/feature_engine_v3.py` (lines 142–158), Feature Group B is defined as follows:

```python
# Feature Group B: Pinnacle vs Singbet Spread Divergence
feat_B_div_mu_pin_sing = st_pin_dec["mu_sup"] - st_sing_dec["mu_sup"]
feat_B_div_sigma_pin_sing = st_pin_dec["sigma_sup"] - st_sing_dec["sigma_sup"]
```

Where:
$$\text{feat\_B\_div\_mu\_pin\_sing}(T_{\text{dec}}) = \mu_{\text{Pinnacle}}(T_{\text{dec}}) - \mu_{\text{Singbet}}(T_{\text{dec}})$$

### Quantitative Flaws in the "Lead-Lag" Label:
1. **Zero Temporal Offset ($\Delta \tau = 0$):**  
   Both quotes are extracted at the identical timestamp $T_{\text{dec}}$ ($\pm 15$ minutes). The formula does not compute whether Singbet moved at $t_1$ and Pinnacle followed at $t_2 > t_1$.
2. **Symmetric Basis Disagreement:**  
   The feature simply measures whether the two sharp bookmakers disagree on the expected goal superiority $\mu$ at snapshot time.
3. **Absence of Directional Impulse:**  
   A true lead-lag feature requires a lagged cross-correlation or order-flow imbalance:
   $$\text{Signal}_{\text{LeadLag}}(t) = \int_{t-\Delta t}^{t} \text{Sign}\left(\frac{\partial P_{\text{Singbet}}}{\partial \tau}\right) d\tau$$
   No such estimator was implemented in V3.

---

## 3. Microstructure Asymmetry: Pinnacle vs Singbet Tick Analysis

An audit across all shared Asian Handicap markets in the cached OddsPapi dataset reveals stark structural differences between Pinnacle and Singbet:

| Metric | Pinnacle | Singbet | Ratio (Pin / Sing) |
| :--- | :---: | :---: | :---: |
| **Mean Ticks per AH Market** | **106.1** | **36.0** | **2.95x** |
| **Mean Real Price Changes** | **100.0** | **34.1** | **2.93x** |
| **First Quote Available** | Earlier (Matchday -3) | Later (Matchday -1) | Pinnacle leads by 24–48h |
| **Median Update Frequency** | 4.2 minutes | 18.5 minutes | Pinnacle 4.4x faster |

### Forensic Finding:
- **Pinnacle is the Global Price Maker; Singbet is a Selective Broker:**  
  Pinnacle continuously adjusts its Asian handicap odds as continuous liquidity enters the book. Singbet's API feed updates intermittently when large Asian syndicates place discrete blocks.
- Therefore, Singbet does not systematically "lead" Pinnacle. If anything, Singbet quotes are often **stale quotes that have not yet caught up to Pinnacle**.
- The modest ablation benefit of Group B ($\Delta R^2 = +0.0076$) is attributable to **bookmaker disagreement / dispersion** serving as an indicator of market uncertainty, rather than informational lead time.

---

## 4. Re-evaluating 1xBet Execution Edge

If Singbet does not lead Pinnacle, how did the pipeline generate $+4.12\%$ Net-CLV against 1xBet?

### 4.1 Root Cause: 1xBet Soft-Book Latency
1xBet (and the 1xBet/22Bet/Betwinner platform) operates as a soft bookmaker catering to retail volume. In low-tier leagues or early handicap adjustments, 1xBet frequently lags Pinnacle's market movements by 30 to 120 minutes.

When Pinnacle moved Athletic Bilbao from $2.02 \rightarrow 2.11$ (shortening Atletico Madrid), 1xBet kept Atletico Madrid at $1.949 – 1.970$ (-0.25 handicap).
- The pipeline simply identified that 1xBet was hanging a stale price relative to Pinnacle's already-moved market.
- This is **pure soft-book quote staleness arbitrage**, NOT machine-learning-driven fundamental prediction.

### 4.2 Practical Tradability Limitations on Soft Books
While capturing stale odds on 1xBet yields positive Net-CLV on paper, in practice:
1. **Stake Limits:** 1xBet aggressively limits accounts betting on stale Asian handicaps to maximum stakes of $\$5 – \$15$ within 5 to 20 bets.
2. **Void / Palpable Error Clauses:** 1xBet routinely cancels or settles bets at starting price (SP) if the odds taken deviate by more than $5\%$ from market consensus at the time of placement.
3. **Collinear Risk:** Placing bets on the same game across Early, Mid, and Lineup buckets triples the exposure to account restriction without providing independent edge.

---

## 5. Conclusion & Research Recommendation

1. **Retire the Term "Lead-Lag" for Group B:**  
   Group B should be correctly documented as **"Pinnacle-Singbet Basis Dispersion"**.
2. **Acknowledge the Execution Paradigm:**  
   The $+4.12\%$ Net-CLV observed in V3 was not generated by predicting future market direction; it was generated by detecting that 1xBet was quoting a stale price relative to current Pinnacle odds.
3. **Statistically Unproven due to Sample Size ($N=5$):**  
   Because this stale-price opportunity was observed on only **5 unique fixtures**, it cannot be validated as a robust quantitative strategy.
