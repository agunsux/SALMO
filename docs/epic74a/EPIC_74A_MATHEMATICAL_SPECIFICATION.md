# EPIC 74A: Mathematical Specification of Joint Score Distribution Framework

**Document Version:** 1.0  
**Audit Timestamp:** 2026-11-18  
**Scope:** Closed-Form Specifications, De-Vigging Algorithms, Inversion Optimization, and Model Alternatives  

---

## 1. Unified Score Distribution Foundation

The central architectural requirement of the *Market-Anchored Joint Pricing Framework* is that all individual betting markets—Moneyline (1X2), Asian Handicap (AH), Over/Under (OU), and Both Teams To Score (BTTS)—must be mathematically derived from a **single coherent joint probability distribution** over score outcomes:
$$M_{h,a} = P(X = h, Y = a) \quad \text{for } h, a \in \{0, 1, \dots, N_{\text{max}}\}$$
subject to strict probability axioms:
$$M_{h,a} \ge 0 \quad \forall (h, a), \qquad \sum_{h=0}^{N_{\text{max}}} \sum_{a=0}^{N_{\text{max}}} M_{h,a} = 1.0$$

---

## 2. Sharp Market De-Vigging Methodology

### 2.1 Two-Way Markets (Asian Handicap & Over/Under)
For binary markets with gross quoted odds $(O_1, O_2)$, we compute proportional fair probabilities:
$$q_1 = \frac{1}{O_1}, \quad q_2 = \frac{1}{O_2}, \quad S = q_1 + q_2$$
$$p_1 = \frac{q_1}{S}, \quad p_2 = \frac{q_2}{S}$$
This standard preserves odds ratios and eliminates the bookmaker margin symmetrically.

### 2.2 Three-Way Markets (1X2 Moneyline) — Validated Shin Method
For three-outcome markets where favourite-longshot bias is asymmetric, proportional de-vigging is mathematically inadequate. We implement the canonical **Shin (1992, 1993)** formulation:

Let $O = (O_H, O_D, O_A)$ be the quoted gross odds, $q_i = 1 / O_i$, and $S = \sum_{i=1}^3 q_i > 1$.  
The Shin fair probabilities $p_i(z)$ are defined by:
$$p_i(z) = \frac{\sqrt{z^2 + 4(1 - z) \frac{q_i^2}{S}} - z}{2(1 - z)}$$
where $z \in [0, 1)$ represents the market's implied proportion of informed (insider) capital.

The parameter $z$ is solved numerically via Brent's method (`scipy.optimize.root_scalar`) on the bracket $z \in [0.0, 0.5]$ to satisfy the exact normalization constraint:
$$f(z) = \sum_{i \in \{H, D, A\}} p_i(z) - 1.0 = 0$$

#### Critique & Rejection of Alternative Shin Formula:
A competing formulation circulated in preliminary notes proposed:
$$p_i = \frac{\sqrt{z^2 + 4(1-z)q_i} - z}{2(1-z)}$$
**Mathematical Disproof:** Omitting the denominator factor $S$ and the squaring $q_i^2$ results in $\sum p_i \ne 1$ and breaks dimensional consistency. Empirical tests in [EPIC74A_SHIN_BENCHMARK_RESULTS.csv](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic74a/EPIC74A_SHIN_BENCHMARK_RESULTS.csv) confirm that the canonical formulation with $q_i^2/S$ achieves machine-precision normalization ($\sum p_i = 1.00000000$) across heavy favourites, balanced matches, and extreme underdogs.

---

## 3. Alternative Joint Score Distribution Models

### Model A: Independent Poisson Benchmark
$$P_{\text{Ind}}(X = h, Y = a) = \frac{\lambda_H^h e^{-\lambda_H}}{h!} \times \frac{\lambda_A^a e^{-\lambda_A}}{a!}$$
- **Parameters:** $\lambda_H > 0$ (Home expected goals), $\lambda_A > 0$ (Away expected goals).
- **Limitation:** Assumes independence ($\text{Cov}(X, Y) = 0$). Systematically underestimates draw probabilities (especially 0-0 and 1-1).

### Model B: Dixon–Coles Model (Validated Formulation)
Dixon and Coles (1997) introduce a low-scoring modification factor $\tau(h, a)$ to capture correlation:
$$P_{\text{DC}}(X = h, Y = a) = \tau(h, a) \times \frac{\lambda_H^h e^{-\lambda_H}}{h!} \times \frac{\lambda_A^a e^{-\lambda_A}}{a!}$$
where:
$$\tau(h, a) = \begin{cases} 
1 - \lambda_H \lambda_A \rho & (h=0, a=0) \\
1 + \lambda_A \rho & (h=1, a=0) \\
1 + \lambda_H \rho & (h=0, a=1) \\
1 - \rho & (h=1, a=1) \\
1 & \text{otherwise}
\end{cases}$$

#### Mathematical Verification of Indices $\tau(1,0)$ and $\tau(0,1)$:
The critique correctly flags that in preliminary discussions, the parameters for $(1,0)$ and $(0,1)$ were erroneously swapped.  
**Proof of Correct Indexing:**  
When summing $P_{\text{DC}}(X=0, Y=a)$ over all away goals $a \ge 0$:
$$\sum_{a=0}^\infty P(0, a) = P(0,0) + P(0,1) + \sum_{a=2}^\infty P(0,a)$$
$$= (1 - \lambda_H \lambda_A \rho) e^{-\lambda_H} e^{-\lambda_A} + (1 + \lambda_H \rho) e^{-\lambda_H} \lambda_A e^{-\lambda_A} + \sum_{a=2}^\infty \frac{\lambda_A^a e^{-\lambda_A}}{a!} e^{-\lambda_H}$$
$$= e^{-\lambda_H} e^{-\lambda_A} \left[ (1 - \lambda_H \lambda_A \rho) + \lambda_A (1 + \lambda_H \rho) + \sum_{a=2}^\infty \frac{\lambda_A^a}{a!} \right]$$
$$= e^{-\lambda_H} e^{-\lambda_A} \left[ 1 - \lambda_H \lambda_A \rho + \lambda_A + \lambda_H \lambda_A \rho + \sum_{a=2}^\infty \frac{\lambda_A^a}{a!} \right] = e^{-\lambda_H} e^{-\lambda_A} \left[ \sum_{a=0}^\infty \frac{\lambda_A^a}{a!} \right] = e^{-\lambda_H}$$
Notice that $-\lambda_H \lambda_A \rho$ cancels **strictly** with $+\lambda_A \cdot (\lambda_H \rho)$!  
If $\tau(0,1)$ had used $\lambda_A \rho$ instead of $\lambda_H \rho$, the marginal distribution of Home goals would depend on $\rho$, destroying marginal Poisson consistency. The verified formulation preserves marginal Poisson distributions exactly.

### Model C: Bivariate Poisson (Shared Component)
Unlike Dixon-Coles (which modifies 4 discrete probabilities), the Bivariate Poisson model (Karlis & Ntzoufras 2003) assumes three independent latent Poisson processes:
$$X_1 \sim \text{Poisson}(\lambda_1), \quad X_2 \sim \text{Poisson}(\lambda_2), \quad X_3 \sim \text{Poisson}(\lambda_3)$$
$$X = X_1 + X_3, \qquad Y = X_2 + X_3$$
- Marginal means: $E[X] = \lambda_1 + \lambda_3 = \lambda_H$, $E[Y] = \lambda_2 + \lambda_3 = \lambda_A$.
- Covariance: $\text{Cov}(X, Y) = \lambda_3 \ge 0$.
- Probability mass function:
  $$P_{\text{BP}}(X=h, Y=a) = e^{-(\lambda_1 + \lambda_2 + \lambda_3)} \frac{\lambda_1^h}{h!} \frac{\lambda_2^a}{a!} \sum_{k=0}^{\min(h, a)} \binom{h}{k} \binom{a}{k} k! \left( \frac{\lambda_3}{\lambda_1 \lambda_2} \right)^k$$
- **Distinction:** Bivariate Poisson can only model non-negative correlation ($\lambda_3 \ge 0$), whereas Dixon-Coles can accommodate slight negative correlation ($\rho < 0$). They are **mutually distinct alternatives** and must not be blended into a hybrid without rigorous justification.

---

## 4. Market-to-Goals Inversion & Pricing Residuals

### 4.1 Numerical Optimization Formulation
Given verified de-vigged market probabilities:
- 1X2 Moneyline: $p_H^{\text{mkt}}, p_D^{\text{mkt}}, p_A^{\text{mkt}}$ (from Shin)
- Over/Under 2.5: $p_{\text{over}}^{\text{mkt}}, p_{\text{under}}^{\text{mkt}}$ (from proportional)
- Asian Handicap line $L$: $p_{\text{ahh}}^{\text{mkt}}, p_{\text{aha}}^{\text{mkt}}$ (from proportional)

We estimate the implied score parameters $\theta = (\lambda_H, \lambda_A, \rho)$ via constrained optimization:
$$\min_{\lambda_H \in [0.2, 5.0], \; \lambda_A \in [0.2, 5.0], \; \rho \in [-0.25, 0.25]} \mathcal{L}(\theta)$$
$$\mathcal{L}(\theta) = \sum_{i \in \{H, D, A\}} (P_{1X2}(i; \theta) - p_i^{\text{mkt}})^2 + (P_{OU}(>2.5; \theta) - p_{\text{over}}^{\text{mkt}})^2$$

### 4.2 Cross-Market Pricing Residuals (Empirical Audit)
In a random sample of 100 historical matches from Season 2023/24 ([EPIC74A_MARKET_INVERSION_RESIDUALS.csv](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic74a/EPIC74A_MARKET_INVERSION_RESIDUALS.csv)):
- **1X2 and OU 2.5 Fit:** The optimization converges to machine precision (mean squared residual $7.42 \times 10^{-11}$).
- **Asian Handicap Residual:** When the fitted score matrix is used to price the Asian Handicap market at the closing line, the pricing residual $|P_{\text{AH}}(\theta) - p_{\text{AH}}^{\text{mkt}}|$ has:
  - Mean residual: **$0.0085$ ($0.85$ pp)**
  - Median residual: **$0.0069$ ($0.69$ pp)**
  - 95th percentile: **$0.0223$ ($2.23$ pp)**
  - Maximum residual: **$0.0253$ ($2.53$ pp)**
  - Inconsistent matches ($> 2.0$ pp discrepancy): **7 out of 100 matches (7.0%)**.

**Governing Rule:** A three-parameter score distribution does not perfectly span all bookmaker lines. When the pricing residual across markets exceeds $0.020$ ($2.0$ pp), the match must be flagged as **`CROSS_MARKET_INCONSISTENT`** rather than forced into an artificial fit.

---

## 5. Grid Truncation & Probability Conservation

- **Grid Size:** The joint probability distribution is evaluated on an $11 \times 11$ grid ($h, a \in \{0, 1, \dots, 10\}$).
- **Tail Mass Bound:** For typical football intensities ($\lambda_H \le 2.5, \lambda_A \le 2.0$), the tail mass outside the grid is strictly bounded:
  $$P(X > 10 \text{ or } Y > 10) < 6.14 \times 10^{-7}$$
- **Exact Normalization:** Rather than truncating or discarding probability mass, the matrix is explicitly normalized:
  $$M_{h,a} \leftarrow \frac{M_{h,a}}{\sum_{i=0}^{10} \sum_{j=0}^{10} M_{i,j}}$$
  guaranteeing exact zero probability leakage.
