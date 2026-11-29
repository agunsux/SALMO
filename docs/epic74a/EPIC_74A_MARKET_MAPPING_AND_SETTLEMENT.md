# EPIC 74A: Market Mapping & Exact Settlement Specification

**Document Version:** 1.0  
**Audit Timestamp:** 2026-11-18  
**Scope:** Canonical Derivation of 1X2, Asian Handicap, Over/Under, and BTTS from Joint Score Distribution $M_{h,a}$  

---

## 1. Primary Mapping Axiom

Every market probability and expected payoff must be derived from the exact same normalized joint score matrix:
$$M_{h,a} = P(X = h, Y = a), \quad h, a \in \{0, 1, \dots, 10\}$$
No market may apply an independent unconstrained ad-hoc multiplier that breaks mathematical coherence with the underlying score distribution.

---

## 2. Market 1: 1X2 Moneyline

$$\text{Home Win: } P(1) = \sum_{h > a} M_{h,a}$$
$$\text{Draw: } P(X) = \sum_{h = a} M_{h,a}$$
$$\text{Away Win: } P(2) = \sum_{h < a} M_{h,a}$$
By construction: $P(1) + P(X) + P(2) = \sum_{h, a} M_{h,a} = 1.00000000$.

---

## 3. Market 2: Asian Handicap (AH)

Let $L$ denote the handicap line applied to the Home team (e.g. $L = -0.5, 0.0, -0.25, -0.75, +1.25$).  
The net goal difference is $\Delta = h - a + L$.

The Asian Handicap market produces four discrete settlement outcomes:
1. **Full Win:** Payoff multiplier = $+1.0 \times (O - 1)$
2. **Half Win:** Payoff multiplier = $+0.5 \times (O - 1)$
3. **Push / Refund:** Payoff multiplier = $0.0$ (stake returned)
4. **Half Loss:** Payoff multiplier = $-0.5$ (half stake lost)
5. **Full Loss:** Payoff multiplier = $-1.0$ (full stake lost)

### Settlement Distribution by Line Family:

#### A. Half-Lines ($L \in \{\pm 0.5, \pm 1.5, \pm 2.5, \dots\}$)
No push is possible ($\Delta \ne 0$).
$$P(\text{Win}_{\text{Home}}) = \sum_{h - a + L > 0} M_{h,a}$$
$$P(\text{Loss}_{\text{Home}}) = \sum_{h - a + L < 0} M_{h,a}$$
Expected Payoff:
$$E[\text{Payoff}] = P(\text{Win}) \times (O - 1) - P(\text{Loss}) \times 1.0$$

#### B. Whole-Lines ($L \in \{0.0, \pm 1.0, \pm 2.0, \dots\}$)
Push occurs when $\Delta = 0$.
$$P(\text{Win}_{\text{Home}}) = \sum_{h - a + L > 0} M_{h,a}$$
$$P(\text{Push}_{\text{Home}}) = \sum_{h - a + L = 0} M_{h,a}$$
$$P(\text{Loss}_{\text{Home}}) = \sum_{h - a + L < 0} M_{h,a}$$
Normalized Binary Cover Probability:
$$p_{\text{cover}} = \frac{P(\text{Win})}{1.0 - P(\text{Push})}$$
Expected Payoff:
$$E[\text{Payoff}] = P(\text{Win}) \times (O - 1) - P(\text{Loss}) \times 1.0$$

#### C. Quarter-Lines ($L \in \{\pm 0.25, \pm 0.75, \pm 1.25, \dots\}$)
A quarter-line is a split stake between the two adjacent half- and whole-lines: $L_1 = L - 0.25$ and $L_2 = L + 0.25$.  
- For $L = -0.25$ (Split between $0.0$ and $-0.5$):
  - Home wins by $\ge 1$: Full Win ($\Delta > 0$ on both).
  - Draw ($h=a$): Half Loss (Push on $0.0$, Loss on $-0.5$).
  - Away wins: Full Loss.
  - Expected Payoff:
    $$E[\text{Payoff}] = P(h > a) \times (O - 1) + P(h = a) \times (-0.5) - P(h < a) \times 1.0$$
- For $L = +0.25$ (Split between $0.0$ and $+0.5$):
  - Home wins: Full Win.
  - Draw ($h=a$): Half Win (Push on $0.0$, Win on $+0.5$). Payoff = $+0.5 \times (O - 1)$.
  - Away wins: Full Loss.
  - Expected Payoff:
    $$E[\text{Payoff}] = P(h > a) \times (O - 1) + P(h = a) \times 0.5 \times (O - 1) - P(h < a) \times 1.0$$

---

## 4. Market 3: Over/Under (OU)

Let $T$ denote the total goals line (e.g. $T = 2.5, 2.0, 2.75$). Total goals $G = h + a$.

### Settlement Distribution by Line Family:
- **Half-Line ($T = 2.5$):**
  $$P(\text{Over}) = \sum_{h + a > T} M_{h,a}, \qquad P(\text{Under}) = \sum_{h + a < T} M_{h,a}$$
- **Whole-Line ($T = 2.0, 3.0$):**
  $$P(\text{Over}) = \sum_{h + a > T} M_{h,a}, \quad P(\text{Push}) = \sum_{h + a = T} M_{h,a}, \quad P(\text{Under}) = \sum_{h + a < T} M_{h,a}$$
  $$E[\text{Payoff}_{\text{Over}}] = P(\text{Over}) \times (O - 1) - P(\text{Under}) \times 1.0$$
- **Quarter-Line ($T = 2.25, 2.75$):** Split-stake evaluation between $T - 0.25$ and $T + 0.25$.
  - For $T = 2.25$: If $G=2$, Over loses half ($-0.5$), Under wins half ($+0.5 \times (O-1)$).
  - For $T = 2.75$: If $G=3$, Over wins half ($+0.5 \times (O-1)$), Under loses half ($-0.5$).

---

## 5. Market 4: Both Teams To Score (BTTS)

$$P(\text{BTTS Yes}) = \sum_{h \ge 1, \; a \ge 1} M_{h,a} = 1.0 - \sum_{h=0}^{10} M_{h,0} - \sum_{a=0}^{10} M_{0,a} + M_{0,0}$$
$$P(\text{BTTS No}) = 1.0 - P(\text{BTTS Yes})$$

### Prohibition of Ad-Hoc Multipliers:
In prior exploratory scripts, some models applied an arbitrary multiplicative scalar (e.g. $p_{\text{BTTS}} \leftarrow 1.05 \times p_{\text{BTTS}}$) to boost BTTS performance.  
**Rule:** Any such adjustment destroys mathematical coherence with the score matrix $M_{h,a}$. If correlation adjustments are required, they must enter through the joint dependence parameter ($\rho$ in Dixon-Coles or $\lambda_3$ in Bivariate Poisson).  
**Operational Status:** BTTS remains **`RESEARCH_ONLY`** and cannot be promoted until historical BTTS odds are provisioned.
