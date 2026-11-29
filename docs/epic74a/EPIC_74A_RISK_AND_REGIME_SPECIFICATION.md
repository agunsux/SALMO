# EPIC 74A: Portfolio Risk Architecture & Regime Monitoring Specification

**Document Version:** 1.0  
**Audit Timestamp:** 2026-11-18  
**Scope:** Theoretical Portfolio Covariance, Staking Rules, Regime Shift Diagnostics, and Execution Safety Gates  
**Status:** **SPECIFICATION ONLY — NO STAKING OR EXECUTION ACTIVATION AUTHORIZED**  

---

## 1. Cross-Market Correlation & Covariance Structure

When simultaneously pricing 1X2, Asian Handicap, and Over/Under, individual bet payoffs within the same match are inherently correlated:
- **Intra-Match Correlation:** Home Win ($1$) and Home $-0.5$ are logically identical. Home Win ($1$) and Over $2.5$ exhibit positive empirical covariance for attacking teams ($\text{Corr} \approx +0.35$).
- **Inter-Match Correlation:** Matches kicking off in the same window share bookmaker exposure and liquidity pool constraints.

### The Multi-Market Kelly Trap:
Applying independent Kelly criterion formulas across correlated markets on the same fixture leads to catastrophic over-betting:
$$f_i^* = \frac{b p_i - q_i}{b} \implies \sum_{i \in \text{markets}} f_i^* > f_{\text{joint}}^*$$
If a fixture qualifies for Home $-0.5$ (e.g. $3\%$ Kelly) and Over $2.5$ (e.g. $3\%$ Kelly), independent staking commits $6\%$ of bankroll to a single event with correlated failure modes (e.g. a $0-0$ draw causes a simultaneous $100\%$ loss on both bets).

---

## 2. Portfolio Staking Specification (Research Formulation)

### 2.1 Joint Discrete Payoff Formulation
Let $\mathbf{f} = (f_1, \dots, f_K)^T$ be the stake fractions allocated across $K$ candidate bets.  
Let $\mathbf{r}_s \in \mathbb{R}^K$ denote the vector of net return multipliers under discrete joint score outcome $s = (h, a)$.  
The expected log-growth rate under the joint score distribution $M_{h,a}$ is:
$$G(\mathbf{f}) = \sum_{h=0}^{10} \sum_{a=0}^{10} M_{h,a} \log \left( 1 + \sum_{k=1}^K f_k r_{k, (h,a)} \right)$$
subject to:
$$f_k \ge 0 \quad \forall k, \qquad \sum_{k=1}^K f_k \le f_{\text{max\_fixture}} \le 0.05 \quad (5\% \text{ maximum single-fixture exposure})$$

### 2.2 Conservative Fractional Scaling:
Because estimation uncertainty in probability estimates compounds aggressively under full Kelly staking:
1. **Primary Research Benchmark:** Flat-stake unit wagering ($1.0$ unit per bet).
2. **Maximum Risk Cap:** Quarter-Kelly ($0.25 \times \mathbf{f}^*$) or Eighth-Kelly ($0.125 \times \mathbf{f}^*$), strictly bounded by bookmaker liquidity limits.
3. **Execution Rule:** **Zero real or paper staking is authorized.**

---

## 3. Regime Shift & Data Quality Monitoring

To detect performance degradation without triggering knee-jerk model retraining:

### 3.1 Monitored Metrics (Statistical Control Charts)
1. **Rolling Calibration Residual:** $\Delta_{\text{Brier, 100}} = \frac{1}{100} \sum_{i=t-99}^t (p_i - y_i)^2 - \text{Baseline Brier}$.
2. **Closing Line Slip Rate:** Percentage of selections where $O_{\text{exec}} < O_{\text{close, no-vig}}$ over rolling 50 bets.
3. **Bookmaker Overround Drift:** Monitoring whether average bookmaker margin shifts by $> 0.5\%$.
4. **Cross-Market Inconsistency Spike:** Tracking the percentage of matches where $\sum \epsilon_{\text{inversion}}^2 > 0.02$.

### 3.2 Formal Sequential Change-Point Detection
- **Prohibition of 30-Day ROI Triggers:** A 30-day drawdown is standard variance in high-odds wagering and does **NOT** constitute statistical evidence of model breakdown.
- **Approved Change Detection:** Page-Hinkley or ADWIN algorithms evaluated on probability probability scoring residuals ($p_i - y_i$), with a minimum false-alarm horizon of at least $500$ observations.
- **Circuit Breaker:** If consecutive rolling Brier scores deteriorate by more than $2.5\sigma$ over 200 matches, the market tier is automatically placed on **`AUDIT_HOLD`** without automated retraining.
