# SALMO Research — Odds Microstructure Feature Dictionary

**Document Version**: v2.0-Quant  
**Status**: APPROVED & INTEGRATED  
**Engine Implementation**: [`scripts/research/odds_microstructure/feature_engine.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/feature_engine.py)  
**Mathematical Preprocessor**: [`scripts/research/odds_microstructure/market_state_engine.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/market_state_engine.py)

---

## 1. Mathematical Framework & Preprocessing

Raw discrete handicap line jumps (e.g. $-0.5$ @ $1.82 \to -0.75$ @ $2.04$) cannot be treated as raw price differences.
Every market quote is first de-vigged and inverted into continuous latent goal coordinates:
- $\mu_{\text{sup}}(t) = \lambda_H(t) - \lambda_A(t)$ (Implied Goal Superiority)
- $\Sigma_{\text{tot}}(t) = \lambda_H(t) + \lambda_A(t)$ (Implied Total Goal Expectancy)

### 1.1 De-Vigging Formulations:
1. **2-Way Markets (Asian Handicap & Over/Under)**:
   Power Method: Solves $(1/O_1)^k + (1/O_2)^k = 1.0$ for $k > 0$.
   Fair probabilities: $p_i = (1/O_i)^k$. Exact conservation $\sum p_i = 1.0$.
2. **3-Way Markets (1X2 Match Odds)**:
   Shin's Method: Solves for insider trading parameter $z(t) \in [0, 0.5]$ such that:
   $$p_i(z) = \frac{\sqrt{z^2 + 4(1 - z)\frac{\pi_i}{\beta}} - z}{2(1 - z)}$$
   where $\pi_i = 1/O_i, \beta = \sum \pi_i$, and $\sum_{i=1}^3 p_i(z) = 1.0$.

### 1.2 Skellam Goal Difference Inversion:
Given fair home probability $p_H$ on handicap line $H$, $\mu_{\text{sup}}$ is obtained by root-finding on the Skellam distribution:
$$P(\text{Home covers } H \mid \mu_{\text{sup}}, \Sigma_{\text{tot}}) = p_H$$
Monotonicity Guarantee: $\frac{\partial P}{\partial \mu_{\text{sup}}} > 0$ everywhere, ensuring a unique solution.

---

## 2. Feature Group Specifications

### Group A: Line-Normalized Steam

Captures the magnitude and velocity of sharp price movement from opening liquidity to decision timestamp $t$.

#### 1. `feat_A_delta_mu_sup`
- **Definition**: Change in Pinnacle latent goal superiority from opening ($t_{\text{open}} = T - 72\text{h}$) to decision time $t$:
  $$\Delta \mu_{\text{sup}}(t) = \mu_{\text{sup}}^{\text{Pin}}(t) - \mu_{\text{sup}}^{\text{Pin}}(t_{\text{open}})$$
- **Units**: Implied goals (typically $[-0.50, +0.50]$).
- **Interpretation**: Positive values indicate market steam towards the home team.
- **Causality**: Evaluated strictly at $\le t < T_{\text{kickoff}}$.

#### 2. `feat_A_delta_sigma_tot`
- **Definition**: Change in Pinnacle implied total goal expectancy from opening to decision time $t$:
  $$\Delta \Sigma_{\text{tot}}(t) = \Sigma_{\text{tot}}^{\text{Pin}}(t) - \Sigma_{\text{tot}}^{\text{Pin}}(t_{\text{open}})$$
- **Units**: Implied total goals (typically $[-0.35, +0.35]$).
- **Interpretation**: Positive values indicate market steam towards the Over.

#### 3. `feat_A_velocity_mu`
- **Definition**: Rate of change of latent goal superiority per hour:
  $$v_{\mu}(t) = \frac{\Delta \mu_{\text{sup}}(t)}{\Delta t_{\text{hours}}}$$
- **Units**: Goals / hour.
- **Interpretation**: Measures high-acceleration steam versus gradual drift.

---

### Group B: Sharp-vs-Sharp Lead-Lag

Captures structural divergence between independent sharp liquidity pools (Pinnacle vs Singbet/Crown).

#### 4. `feat_B_div_mu_pin_sing`
- **Definition**: Divergence between Pinnacle and Singbet latent goal superiority at timestamp $t$:
  $$\text{div}_{\mu}(t) = \mu_{\text{sup}}^{\text{Pin}}(t) - \mu_{\text{sup}}^{\text{Sing}}(t)$$
- **Units**: Implied goals.
- **Interpretation**: Non-zero values identify liquidity lead-lag where one sharp bookmaker has updated prices ahead of the other.

#### 5. `feat_B_div_sigma_pin_sing`
- **Definition**: Divergence between Pinnacle and Singbet total goal expectancy at timestamp $t$:
  $$\text{div}_{\Sigma}(t) = \Sigma_{\text{tot}}^{\text{Pin}}(t) - \Sigma_{\text{tot}}^{\text{Sing}}(t)$$
- **Units**: Implied total goals.

---

### Group C: Cross-Market Structural Tension

Measures internal price inconsistency across correlated markets within Pinnacle.

#### 6. `feat_C_tension_1x2_ah`
- **Definition**: Discrepancy between the 1X2-implied goal superiority $\mu_{\text{sup}}^{1\text{X}2}(t)$ and the Asian Handicap-implied goal superiority $\mu_{\text{sup}}^{\text{AH}}(t)$:
  $$\text{tension}_{1\text{X}2\text{-AH}}(t) = \mu_{\text{sup}}^{1\text{X}2}(t) - \mu_{\text{sup}}^{\text{AH}}(t)$$
- **Units**: Implied goals.
- **Interpretation**: Structural arbitrage/friction between 1X2 retail flow and AH syndicate flow.

---

### Group D: Market Toxicity & Dispersion

Measures information asymmetry, insider betting pressure, and inter-book disagreement.

#### 7. `feat_D_sigma_cross_book_mu`
- **Definition**: Cross-book standard deviation of implied superiority across Pinnacle, Singbet, and Bet365:
  $$\sigma_{\mu}(t) = \sqrt{\frac{1}{B} \sum_{b=1}^B (\mu_b(t) - \bar{\mu}(t))^2}$$
- **Units**: Goals.
- **Interpretation**: High dispersion indicates market uncertainty or split sharp opinion; low dispersion indicates consensus.

#### 8. `feat_D_shin_z`
- **Definition**: Shin's insider trading fraction $z(t) \in [0, 0.5]$ extracted from 3-way 1X2 odds at timestamp $t$.
- **Interpretation**: Estimated proportion of total market volume driven by informed/insider traders.

#### 9. `feat_D_delta_shin_z`
- **Definition**: Opening-to-decision shift in insider trading parameter:
  $$\Delta z(t) = z(t) - z(t_{\text{open}})$$
- **Interpretation**: Surges in $z(t)$ leading into kickoff indicate late private information arrivals (e.g., confirmed injury or tactical lineup shock).

---

## 3. Strict Anti-Leakage Constraints

1. **Max-Tick Timestamp Bound**:
   $$\max_{k} \{ t_{\text{tick}, k} \} \le t_{\text{decision}} < T_{\text{kickoff}}$$
   Verified by unit test [`tests/epic_odds_microstructure/test_feature_causality.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/tests/epic_odds_microstructure/test_feature_causality.py).
2. **Closing Odds Prohibition**:
   Closing odds ($\tau \in [0\text{m}, 15\text{m}]$) are strictly prohibited from appearing in any feature calculation. Verified by string-level assertion across all output datasets.
