# EPIC 68B: CLOSING LINE VALUE (CLV) FORENSIC RECONCILIATION

**SALMO.DEV — Quantitative Research Governance**  
**Document ID:** `docs/epic68/EPIC68B_CLV_RECONCILIATION.md`  
**Branch:** `epic68/underdog-edge-verification`  
**Audit Target:** Complete Deconstruction of Ratio CLV vs Odds CLV Discrepancy & Line Adjustment Mechanics  
**Execution Timestamp:** 2026-11-18T00:15:00Z  

---

## 1. THE OBSERVED CLV DISCREPANCY

In Stage 68B, the true holdout validation revealed a persistent, large numerical spread between the primary **Probability Ratio CLV** and the sensitivity **Odds-based CLV**:

| Cohort | Selections ($N$) | Primary Ratio CLV | Sensitivity Odds CLV | Numerical Gap | Beat-Close Rate (Ratio) | Beat-Close Rate (Odds) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Overall Portfolio** | 27 | **-0.14%** | **-9.63%** | **-9.49 pp** | 51.9% | 14.8% |
| **Asian Handicap (AH)** | 18 | **+0.10%** | **-6.52%** | **-6.62 pp** | 61.1% | 16.7% |
| **Over / Under (OU)** | 9 | **-0.64%** | **-15.86%** | **-15.22 pp** | 33.3% | 11.1% |

This audit provides the complete mathematical and economic reconciliation of why this gap exists and confirms why **Ratio CLV** was pre-registered as the primary line-aware metric.

---

## 2. MATHEMATICAL DECONSTRUCTION OF FORMULAS

### 2.1 Formula 1: Probability Ratio CLV (Primary Line-Aware Metric)
$$\text{CLV}_{\text{ratio}} = \left(\frac{p_{\text{close, adj}}}{p_{\text{open, novig}}} - 1\right) \times 100\%$$

- **Numerator ($p_{\text{close, adj}}$):** Shin devigged closing probability, line-adjusted for any handicap shift:
  $$p_{\text{close, adj}} = \text{clip}\left(p_{\text{close, raw}} + (cl - ol) \times 0.26, 0.01, 0.99\right)$$
- **Denominator ($p_{\text{open, novig}}$):** Shin devigged opening probability ($z$-parameter accounting for informed trader fraction).
- **Vig Status:** **ZERO VIG.** Both opening and closing prices are stripped of bookmaker margins before ratio comparison.
- **Breakeven Property:** If the closing market consensus equals the opening consensus ($p_{\text{close}} = p_{\text{open}}$), $\text{CLV}_{\text{ratio}} = \mathbf{0.00\%}$.

### 2.2 Formula 2: Odds-Based CLV (Sensitivity Metric)
$$\text{CLV}_{\text{odds}} = \left(O_{\text{open, raw}} \times p_{\text{close, adj}} - 1\right) \times 100\%$$

- **Opening Multiplier ($O_{\text{open, raw}}$):** Raw retail decimal opening odds with **full bookmaker margin (vig) embedded**.
- **Closing Multiplier ($p_{\text{close, adj}}$):** Devigged fair closing probability.
- **The Structural Vig Penalty:**  
  By definition of bookmaker pricing, raw decimal odds reflect fair probability minus the bookmaker overround $v$:
  $$O_{\text{open, raw}} = \frac{1 - v}{p_{\text{open, novig}}}$$
  Substituting this into Formula 2:
  $$\text{CLV}_{\text{odds}} = \left(\frac{1 - v}{p_{\text{open, novig}}} \times p_{\text{close, adj}} - 1\right) \times 100\% = (1 - v)\left(1 + \frac{\text{CLV}_{\text{ratio}}}{100}\right) - 1$$
  $$\mathbf{\text{CLV}_{\text{odds}} \approx \text{CLV}_{\text{ratio}} - v \times 100\%}$$

---

## 3. WHY THE GAP VARIES BY MARKET

### 3.1 Asian Handicap Markets ($v \approx 5.5\% \text{ to } 6.5\%$)
In two-way balanced Asian Handicap lines, market consensus opening overround is typically 5.0% to 6.5% (e.g. 1.90 / 1.90 represents a 5.26% vig; 1.84 / 1.98 represents a 5.86% vig).
- Expected Vig Drag: $\approx -5.5\% \text{ to } -6.5\%$.
- Observed Asian Handicap Ratio CLV: **+0.10%**.
- Observed Asian Handicap Odds CLV: **-6.52%**.
- Residual Spread: $-6.52\% - (+0.10\%) = \mathbf{-6.62\%}$, which **exactly matches the average opening overround** of the 18 selected Asian Handicap markets.

### 3.2 Over/Under Longshot Markets ($v \approx 12\% \text{ to } 18\%$)
All 9 Over/Under selections in the holdout were `UNDER 2.5` bets in extreme high-scoring matches with long odds ($O \in [4.01, 7.19]$).
- In sports betting economics, the **favorite-longshot bias** causes bookmakers to load disproportionate margin onto longshot prices.
- Example: Match 18 (`DEU-BUNDESLIGA` Bayern Munich vs Union Berlin, Under 2.5):
  - Raw Opening Odds: $O = 7.19 \implies \text{Implied Probability} = 1 / 7.19 = 13.91\%$.
  - Shin Devigged Fair Opening Probability: $p_{\text{open, novig}} = \mathbf{11.08\%}$ (a 25.5% relative markup!).
  - Closing Fair Probability: $p_{\text{close, novig}} = \mathbf{10.48\%}$.
  - **Ratio CLV:** $\frac{0.1048}{0.1108} - 1 = \mathbf{-5.45\%}$.
  - **Odds CLV:** $7.19 \times 0.1048 - 1 = 0.7535 - 1 = \mathbf{-24.66\%}$.
- The 19.21 percentage point gap on this single match is entirely the bookmaker longshot tax!

---

## 4. EXACT-LINE MATCHING & LINE MOVEMENT RECONCILIATION

Of the 18 Asian Handicap selections:
- **13 Fixtures (72.2%):** `same_line == True` ($cl == ol$). Line did not move; only decimal price fluctuated.
- **5 Fixtures (27.8%):** `same_line == False` ($cl \ne ol$). Line moved by a quarter-ball to half-ball:

| Match ID | Fixture | Opening Line ($ol$) | Closing Line ($cl$) | Line Shift ($\Delta l$) | Raw Closing Prob | Adjusted Closing Prob ($p_{\text{close, adj}}$) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `0003` | Santander vs Villarreal | +0.25 | +0.50 | +0.25 | 0.5029 | **0.5679** |
| `0006` | Atletico vs Malaga | -1.50 | -1.25 | +0.25 | 0.4758 | **0.5408** |
| `0006` (ITA) | Venezia vs Lecce | +0.25 | +0.50 | +0.25 | 0.4626 | **0.5276** |
| `0004` (DEU) | Mainz vs Paderborn | +0.75 | +1.00 | +0.25 | 0.4758 | **0.5408** |
| `0016` (DEU) | Schalke vs Bayern | +2.25 | +2.00 | -0.25 | 0.4561 | **0.3911** |

In all 5 line-shift cases, the pre-registered linear line-sensitivity coefficient ($\Delta p = \Delta l \times 0.26$) properly adjusted the closing probability to preserve comparability against the opening decision line.

---

## 5. WHY BEAT-CLOSE RATE ALONE DOES NOT PROVE EDGE

The report noted a **61.1% beat-close rate** on Asian Handicap (11 out of 18 selections moved in the model's favor).
However, SALMO governance prohibits declaring an edge based on beat-close rate alone:
- **Mean Positive Move (11 bets):** $+4.34\%$
- **Mean Negative Move (7 bets):** $-6.56\%$
- **Net Weighted Average (18 bets):** $\mathbf{+0.10\%}$

Because negative market moves in this sample were slightly larger in magnitude than positive moves, the net Ratio CLV is near-zero (+0.10%).  
**Conclusion:** A favorable beat-close rate (>50%) is encouraging directional telemetry, but only a statistically significant, positive Ratio CLV bounding zero above $p < 0.05$ constitutes formal quantitative proof of predictive edge.
