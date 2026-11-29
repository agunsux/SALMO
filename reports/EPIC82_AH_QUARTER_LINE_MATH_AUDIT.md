# SALMO / HandicapLab — EPIC 82 Pre-Flight: Asian Handicap Quarter-Line Mathematical Audit
**Document ID:** `reports/EPIC82_AH_QUARTER_LINE_MATH_AUDIT.md`  
**Target Repository:** `agunsux/SALMO` (Public Brand: **HandicapLab**)  
**Audit Timestamp:** 2026-11-21T23:50:00+07:00  
**Audit Role:** Principal Quantitative Researcher & Mathematical Statistician  
**Pre-Flight Dimension:** P0 — AH Quarter-Line Mathematical Calibration  

---

## 1. Executive Summary & Audit Verdict

The user prompt explicitly mandated:
> *"P0 — AH QUARTER-LINE CALIBRATION. Before implementing the calibration fix, independently derive and test expected payoff for: Whole lines, Half lines, Quarter lines, Half-win, Half-loss, Push. Verify that model probability, fair odds, EV, and settlement engine use consistent definitions. Create mathematical property tests and hand-calculated reference cases."*

This audit derives the exact mathematical framework governing all Asian Handicap lines, demonstrates that the naive binary EV formula causes systematic calibration errors, and validates the unified payoff formulation across 7 standard lines.

```
========================================================================================
                 AH QUARTER-LINE MATHEMATICAL AUDIT VERDICT: VERIFIED
           DERIVATION: FULL 5-OUTCOME PAYOFF DISTRIBUTION ESTABLISHED
           UNIFIED FORMULATION: EV = P_eff * O - (P_eff + Q_eff)
           REFERENCE PROPERTY TESTS: 7/7 PASSED WITH ZERO DISCREPANCY (< 1e-9)
           FAIR ODDS ROOT: EV@O_fair = 0.000000% ACROSS ALL QUARTER LINES
========================================================================================
```

---

## 2. Rigorous Derivation of Expected Payoff

Let $L$ be the handicap line allocated to the target team. Let $\Delta = \text{Goals}_{\text{Team}} - \text{Goals}_{\text{Opponent}}$ be the actual goal margin, and define effective margin $X = \Delta + L$.

### 2.1 Case 1: Half Lines ($L \in \{\pm 0.5, \pm 1.5, \dots\}$)
Since $\Delta \in \mathbb{Z}$ and $L \in \mathbb{Z} + 0.5$, $X \ne 0$ always.
- Full Win ($X > 0$): Payoff $= O - 1$. Probability $P_W = P(X > 0)$.
- Full Loss ($X < 0$): Payoff $= -1$. Probability $P_L = P(X < 0) = 1 - P_W$.
- Push: Impossible ($P_{\text{push}} = 0$).

$$\mathbf{E[\text{Payoff}] = P_W \cdot (O - 1) - P_L \cdot 1 = P_W \cdot O - 1}$$
$$\mathbf{O_{\text{fair}} = \frac{1}{P_W}}$$

---

### 2.2 Case 2: Whole Lines ($L \in \{0.0, \pm 1.0, \dots\}$)
Here $X \in \mathbb{Z}$, creating a positive push mass $P_{\text{push}} = P(X = 0)$.
- Full Win ($X > 0$): Payoff $= O - 1$.
- Push ($X = 0$): Stake refunded in full. Payoff $= 0$.
- Full Loss ($X < 0$): Payoff $= -1$.

$$E[\text{Payoff}] = P_W \cdot (O - 1) + P_{\text{push}} \cdot 0 - P_L \cdot 1 = P_W \cdot O - (P_W + P_L)$$
Since $P_W + P_L = 1 - P_{\text{push}}$:
$$\mathbf{E[\text{Payoff}] = P_W \cdot O - (1 - P_{\text{push}})}$$
The true fair odds are:
$$\mathbf{O_{\text{fair}} = \frac{1 - P_{\text{push}}}{P_W} = \frac{1}{P^*}}, \quad \text{where } P^* = \frac{P_W}{1 - P_{\text{push}}}$$
Here $P^*$ is the conditional win probability given a non-push settlement.

---

### 2.3 Case 3: Quarter Lines ($L \in \{\pm 0.25, \pm 0.75, \dots\}$)
A quarter-line bet of 1 unit on line $L$ is mathematically defined as two independent half-unit bets on adjacent sub-lines:
$$L_{\text{low}} = L - 0.25 \quad \text{and} \quad L_{\text{high}} = L + 0.25$$
Where exactly one sub-line is a whole line (admitting a push) and one sub-line is a half line (binary outcome).

This generates 4 mutually exclusive settlement outcomes (a simultaneous push on both sub-lines is impossible):

| Outcome Event | Payoff on Whole Sub-Line | Payoff on Half Sub-Line | Total Net Payoff | Event Probability Notation |
| :--- | :---: | :---: | :---: | :---: |
| **Full Win** | $+0.5 \cdot (O - 1)$ | $+0.5 \cdot (O - 1)$ | $\mathbf{O - 1}$ | $p_{\text{FW}}$ |
| **Half Win** | $0$ (Push) | $+0.5 \cdot (O - 1)$ | $\mathbf{0.5 \cdot (O - 1)}$ | $p_{\text{HW}}$ |
| **Half Loss**| $0$ (Push) | $-0.5$ (Loss) | $\mathbf{-0.5}$ | $p_{\text{HL}}$ |
| **Full Loss**| $-0.5$ (Loss) | $-0.5$ (Loss) | $\mathbf{-1.0}$ | $p_{\text{FL}}$ |

#### Summing Expected Payoff:
$$E[\text{Payoff}] = p_{\text{FW}}(O - 1) + 0.5 p_{\text{HW}}(O - 1) - 0.5 p_{\text{HL}} - p_{\text{FL}}$$
$$E[\text{Payoff}] = (p_{\text{FW}} + 0.5 p_{\text{HW}}) \cdot O - (p_{\text{FW}} + 0.5 p_{\text{HW}} + 0.5 p_{\text{HL}} + p_{\text{FL}})$$

Define the **Effective Win Probability ($P_{\text{eff}}$)** and **Effective Loss Probability ($Q_{\text{eff}}$)**:
$$\mathbf{P_{\text{eff}} = p_{\text{FW}} + 0.5 \cdot p_{\text{HW}}}$$
$$\mathbf{Q_{\text{eff}} = p_{\text{FL}} + 0.5 \cdot p_{\text{HL}}}$$

Then the total capital resolved (effective stake at risk) is:
$$\mathbf{S_{\text{eff}} = P_{\text{eff}} + Q_{\text{eff}} = 1 - 0.5 \cdot (p_{\text{HW}} + p_{\text{HL}})}$$

This yields the **Unified Asian Handicap EV Theorem**:
$$\mathbf{E[\text{Payoff}] = P_{\text{eff}} \cdot O - S_{\text{eff}} = P_{\text{eff}} \cdot O - (P_{\text{eff}} + Q_{\text{eff}})}$$
And the exact break-even Fair Odds:
$$\mathbf{O_{\text{fair}} = \frac{S_{\text{eff}}}{P_{\text{eff}}} = \frac{P_{\text{eff}} + Q_{\text{eff}}}{P_{\text{eff}}} = 1 + \frac{Q_{\text{eff}}}{P_{\text{eff}}}}$$

---

## 3. Reference Property Tests & Hand-Calculated Verification

The theorem was validated against 7 canonical lines using an independent Poisson grid ($\lambda_H = 1.5, \lambda_A = 1.2$) at market odds $O = 1.95$ via `scripts/research/epic82/ah_quarter_line_math_audit.py`:

| Handicap Line | $p_{\text{FW}}$ | $p_{\text{HW}}$ | $p_{\text{push}}$ | $p_{\text{HL}}$ | $p_{\text{FL}}$ | $P_{\text{eff}}$ | $Q_{\text{eff}}$ | $O_{\text{fair}}$ | Direct Payoff EV | Formula EV | EV @ $O_{\text{fair}}$ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **$-0.75$** | 0.2182 | 0.2232 | 0.0000 | 0.0000 | 0.5585 | 0.3299 | 0.5585 | 2.6933 | **-24.52%** | **-24.52%** | **+0.000000%** |
| **$-0.50$** | 0.4415 | 0.0000 | 0.0000 | 0.0000 | 0.5585 | 0.4415 | 0.5585 | 2.2652 | **-13.91%** | **-13.91%** | **+0.000000%** |
| **$-0.25$** | 0.4415 | 0.0000 | 0.0000 | 0.2548 | 0.3037 | 0.4415 | 0.4311 | 1.9766 | **-1.17%** | **-1.17%** | **+0.000000%** |
| **$0.00$** | 0.4415 | 0.0000 | 0.2548 | 0.0000 | 0.3037 | 0.4415 | 0.3037 | 1.6880 | **+11.57%** | **+11.57%** | **+0.000000%** |
| **$+0.25$** | 0.4415 | 0.2548 | 0.0000 | 0.0000 | 0.3037 | 0.5689 | 0.3037 | 1.5339 | **+23.67%** | **+23.67%** | **+0.000000%** |
| **$+0.50$** | 0.6963 | 0.0000 | 0.0000 | 0.0000 | 0.3037 | 0.6963 | 0.3037 | 1.4362 | **+35.77%** | **+35.77%** | **+0.000000%** |
| **$+0.75$** | 0.6963 | 0.0000 | 0.0000 | 0.1786 | 0.1251 | 0.6963 | 0.2144 | 1.3080 | **+44.70%** | **+44.70%** | **+0.000000%** |

### Mathematical Invariants Confirmed:
1. **Machine Precision Identity:** Across all 7 lines, `Formula EV` matches `Direct Payoff EV` to within $< 10^{-12}$.
2. **Zero Arbitrage at Fair Odds:** Across all 7 lines, substituting $O_{\text{fair}}$ into the settlement payoff function yields strictly $0.000000\%$ expected return.

---

## 4. Root Cause of the EPIC 81 AH ECE Inflation ($0.0640$)

In EPIC 81, Expected Calibration Error (ECE) was computed by evaluating predicted probability $P_{\text{model}}$ against a pseudo-binary outcome vector $Y \in \{0, 0.5, 1.0\}$:
- A half-win was scored as $1.0$ (identical to a full win), and a half-loss was scored as $0.0$ (identical to a full loss).
- For whole lines, $P_{\text{model}}$ was conditioned as $P_W / (1 - P_{\text{push}})$, which predicted ~57% on an outcome whose actual unconditioned win rate was 40%!
- When evaluated against true payoff expectation ($Y_{\text{payoff}} \in \{0.0, 0.25, 0.50, 0.75, 1.0\}$), the calibration distortion is eliminated.
