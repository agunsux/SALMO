# EPIC 71 — PHASE 4: MODEL SPECIFICATIONS & EXPERIMENTAL ARCHITECTURE

**Audit Timestamp:** 2026-11-17T18:52:00Z  
**Branch:** `epic71/opta-feature-intelligence`  
**Execution Environment:** Isolated Research Environment (`SALMO.DEV / HandicapLab`)  
**Production Status:** LOCKED / DEPLOYMENT PROHIBITED  

---

## 1. Executive Summary

Phase 4 defines the scientific model architecture, target formulation, loss functions, and regularization framework used to evaluate whether Opta features provide an incremental predictive advantage over Pinnacle's Asian Handicap opening prices.

To eliminate data leakage, mechanical artifacts, and asymmetric bias, the experimental architecture enforces five non-negotiable principles:
1. **Market Anchor:** Opening prices are taken as the prior expectation ($p_{\text{open}}$). The model predicts the *line-adjusted residual movement* to the closing line ($p_{\text{close,adj}}$), rather than predicting raw match outcomes in isolation.
2. **Logit-Space Formulation:** Probability adjustments are modeled in logit space ($\Delta \text{logit} = \text{logit}(p_{\text{close,adj}}) - \text{logit}(p_{\text{open}})$) to preserve odds-ratio symmetry and eliminate boundary compression near 0.0 and 1.0.
3. **Symmetric Invariance:** Every match is evaluated from both perspectives simultaneously ($X_{\text{home}}, y_{\text{home}}$) and ($-X_{\text{away}}, -y_{\text{away}}$) to guarantee that the model is unbiased with respect to home/away labeling.
4. **Point-in-Time Rolling Covariates:** All features are computed strictly out of the prior 5 matches ($t-1$ lag) with zero access to same-match statistics.
5. **Shrinkage & Regularization:** Regularized Ridge regression with cross-validated penalty parameter selection ($\alpha \in \{10, 50, 100, 500, 1000, 5000\}$) controls variance and penalizes multicollinearity among correlated football metrics.

---

## 2. Mathematical Architecture

### 2.1 Opening & Closing De-Vigging (Shin Method)
For each match with opening decimal odds $(o_{\text{home,open}}, o_{\text{away,open}})$ and closing decimal odds $(o_{\text{home,close}}, o_{\text{away,close}})$, bookmaker margins are removed using Shin's two-way devigging method, which solves for the proportion of insider/informed bettors $z$:

$$\sum_{i=1}^2 \sqrt{z^2 + 4(1-z) \frac{\pi_i^2}{\sum \pi_j}} = 2$$

where $\pi_i = 1 / o_i$. The true fair probabilities $p_i$ are extracted as:

$$p_i = \frac{\sqrt{z^2 + 4(1-z) \frac{\pi_i^2}{\sum \pi_j}} - z}{2(1-z)}$$

### 2.2 Line-Movement Adjustment (EPIC 67B Standard)
Asian Handicap lines frequently shift between open and close (e.g., from $-0.25$ to $-0.50$). Comparing raw closing probabilities across different lines introduces an apples-to-oranges measurement error. Following the EPIC 67B standard, closing probabilities are adjusted for line movement using the empirical conversion factor of $0.26$ probability points per handicap goal:

$$p_{\text{close,adj,home}} = \text{clip}\left(p_{\text{close,home}} + (\text{line}_{\text{close}} - \text{line}_{\text{open}}) \times 0.26, \, 0.01, \, 0.99\right)$$

$$p_{\text{close,adj,away}} = 1.0 - p_{\text{close,adj,home}}$$

### 2.3 Residual Target Formulation
The model predicts the market movement in log-odds space:

$$y_{\text{home}} = \ln\left(\frac{p_{\text{close,adj,home}}}{1 - p_{\text{close,adj,home}}}\right) - \ln\left(\frac{p_{\text{open,home}}}{1 - p_{\text{open,home}}}\right)$$

$$y_{\text{away}} = -y_{\text{home}}$$

### 2.4 Symmetric Training Pairs & Ridge Regularization
Given features $X_i \in \mathbb{R}^k$ (where $k$ is the number of differential features: Home minus Away):

$$\mathbf{X}_{\text{train}} = \begin{bmatrix} X_1 \\ -X_1 \\ \vdots \\ X_N \\ -X_N \end{bmatrix}, \quad \mathbf{y}_{\text{train}} = \begin{bmatrix} y_1 \\ -y_1 \\ \vdots \\ y_N \\ -y_N \end{bmatrix}$$

Features are standardized ($\mu=0, \sigma=1$). Ridge coefficients $\hat{\beta}$ minimize the penalized residual sum of squares:

$$\hat{\beta} = \arg\min_{\beta} \left\{ \|\mathbf{y}_{\text{train}} - \mathbf{X}_{\text{train}}\beta\|_2^2 + \alpha \|\beta\|_2^2 \right\} = (\mathbf{X}^T\mathbf{X} + \alpha \mathbf{I})^{-1} \mathbf{X}^T \mathbf{y}$$

where $\alpha$ is chosen via 5-fold cross-validation on the training set alone.

### 2.5 Out-of-Sample Prediction & Selection Rule
For a test match, the model generates predicted probabilities:

$$p_{\text{pred,home}} = \sigma\left(\text{logit}(p_{\text{open,home}}) + X_{\text{test}}\hat{\beta}\right)$$

$$p_{\text{pred,away}} = \sigma\left(\text{logit}(p_{\text{open,away}}) - X_{\text{test}}\hat{\beta}\right)$$

where predictions are constrained within a maximum $\pm 5.0\%$ corridor around the opening price to prevent catastrophic tail-model excursions.

A bet is selected if and only if the projected edge satisfies the locked decision threshold:

$$\text{Edge}_{\text{side}} = \left(\frac{p_{\text{pred,side}}}{p_{\text{open,side}}} - 1\right) \times 100 \ge 1.50\%$$

---

## 3. Model Suite Specifications

Ten distinct model configurations were specified to systematically isolate the incremental contribution of each statistical family:

| Model ID | Model Name | Features Included | Family Coverage | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Model A** | Market Only Placebo | *None* | Baseline Market | Quantify structural market drift & devigging noise |
| **Model B** | Baseline 67B | `feat_gd`, `feat_rest` | Scoreline + Rest | Legacy baseline without advanced metrics |
| **Model C** | Baseline + Opta xG | `feat_gd`, `feat_rest`, `feat_xg` | Scoreline + xG | Isolate the incremental effect of expected goals |
| **Model D** | Baseline + xG + SOT | `feat_gd`, `feat_rest`, `feat_xg`, `feat_sot` | Scoreline + Shot Quality | Evaluate combined shot volume and quality |
| **Model E** | Baseline + xG + Attacks/Def | `feat_gd`, `feat_rest`, `feat_xg`, `feat_box`, `feat_def` | Scoreline + Territorial + Def | Test whether non-shot metrics add predictive edge |
| **Model F** | Full Regularized Opta | `feat_gd`, `feat_rest`, `feat_xg`, `feat_sot`, `feat_box`, `feat_def` | All 6 Attributes | Complete feature suite with L2 shrinkage |
| **Model G1** | Opta xG Only Probe | `feat_xg` | Pure xG | Isolate standalone predictive power of Opta xG |
| **Model G2** | Opta SOT Only Probe | `feat_sot` | Pure Shots on Target | Isolate standalone predictive power of SOT |
| **Model G3** | Opta Box Only Probe | `feat_box` | Pure Box Touches | Probe territorial dominance signal |
| **Model G4** | Opta Def Only Probe | `feat_def` | Pure Defensive Actions | Probe defensive stability signal |

---

## 4. Primary Performance Metrics

1. **Ratio CLV (Closing Line Value):**
   $$\text{Ratio CLV} = \left(\frac{p_{\text{close}}}{p_{\text{open}}} - 1\right) \times 100\%$$
   The industry gold standard for measuring genuine informational edge against Pinnacle closing prices.
2. **Beat-Close Percentage:**
   $$\% \text{ Beat Close} = \frac{1}{N} \sum_{i=1}^N \mathbb{I}(\text{Ratio CLV}_i > 0) \times 100\%$$
   A benchmark coin-flip strategy achieves $50.0\%$. Values $>55.0\%$ indicate strong market directional skill.
3. **Odds CLV (Sensitivity Metric):**
   $$\text{Odds CLV} = \left(\frac{o_{\text{open}}}{o_{\text{close}}} - 1\right) \times 100\%$$
   Reported alongside Ratio CLV to confirm directionality across odds-ratio formulations.
4. **Clustered Bootstrap Confidence Intervals:**
   Resampling 1,000 bootstrap iterations clustered by `match_id` to account for simultaneous selection dependence.

---

## 5. Summary of Experimental Data Universe

- **Total Canonical Matches:** 17,352 (2015–2026)
- **Big 5 Filter Window:** 2020-08-01 to 2026-05-24
- **Working Universe with Complete AH Odds:** 10,732 matches
- **Leagues Covered:** `ENG-PL`, `ESP-LALIGA`, `ITA-SERIEA`, `DEU-BUNDESLIGA`, `FRA-LIGUE1`
- **Seasons Evaluated:** 6 (`2020-2021` through `2025-2026`)
- **Holdout Preservation:** 2026/2027 season preserved completely untouched in `/data/research/holdout_2026_2027/`.
