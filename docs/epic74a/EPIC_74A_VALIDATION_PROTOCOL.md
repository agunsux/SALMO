# EPIC 74A: Statistical Validation Protocol & Target Disambiguation

**Document Version:** 1.0  
**Audit Timestamp:** 2026-11-18  
**Scope:** Chronological Walk-Forward Invariants, Target Variable Disambiguation, Baseline Benchmarks, and Multiple Testing Controls  

---

## 1. Temporal Integrity & Leakage Prevention Rules

To ensure that research backtests reflect real-world execution conditions, all future empirical phases must enforce strict chronological invariants:

$$t_{\text{source}} < t_{\text{decision}} < t_{\text{kickoff}}$$

### Six Mandatory Anti-Leakage Invariants:
1. **Temporal Precedence:** Features and model parameters for fixture $k$ occurring at timestamp $T_k$ must be computed exclusively from completed fixtures where $T_{\text{match}} < T_k$.
2. **Lineup & News Cutoff:** No confirmed starting XI or injury news announced after $t_{\text{decision}}$ may enter the feature matrix.
3. **Closing Line Isolation:** Sharp closing odds ($O_{\text{close}}$) may be used strictly as an evaluation benchmark, never as a feature or input to opening decision rules.
4. **No In-Sample Hyperparameter Tuning:** Regularization weights ($\gamma_H, \gamma_A, \lambda_{\text{ridge}}$) must be frozen across expanding walk-forward windows or cross-validated strictly on past folds.
5. **No Cross-Split Contamination:** Global league averages (e.g. mean home advantage) must be computed dynamically using expanding historical windows up to $t_{\text{decision}}$, never calculated across the entire dataset.
6. **Zero Holdout Access:** The 2026/27 holdout dataset is permanently firewalled.

---

## 2. Target Variable Disambiguation: Resolving the 0.215 vs 0.263 Paradox

### Forensic Audit of EPIC 72/73 Target:
A critical mathematical confusion was unraveled during the EPIC 74A audit (documented in [EPIC74A_CLOSING_BRIER_FORENSIC_AUDIT.json](file:///C:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic74a/EPIC74A_CLOSING_BRIER_FORENSIC_AUDIT.json)):
- In EPIC 72 and EPIC 73, the models were trained and evaluated on **line movement direction**:
  $$y_{\text{move}} = \mathbf{1}_{\{p_{\text{close\_adj}} > p_{\text{open}}\}}$$
- Evaluating the closing market probability $p_{\text{close\_adj}}$ against $y_{\text{move}}$ yielded an artificially deflated Brier score of **$0.215709$**, because $p_{\text{close}}$ directly defines the condition $p_{\text{close}} > p_{\text{open}}$.
- The opening market prior $p_{\text{open}}$ (which has no foreknowledge of the future line move) and Pure Opta M2 achieved Brier scores of **$0.263129$** and **$0.262863$**, which is the expected variance around a $0.50$ prior.

### Mandatory Protocol for Future Epics:
Every Brier score and calibration evaluation must explicitly specify its target variable:
1. **Calibration against Match Outcome ($y_{\text{match}}$):**
   $$y_{\text{match}} \in \{0, 1\} \quad \text{(e.g. Home win vs Draw/Loss, Over vs Under, Cover vs Fail)}$$
   - On true match outcome, the opening market Brier score is **$0.249141$**, and the closing market Brier score is **$0.248312$** ($\Delta \text{Brier} \approx -0.0009$).
   - The closing line is modestly more efficient, not a massive $+0.047$ artifact.
2. **Calibration against Line Movement ($y_{\text{move}}$):**
   - Must be explicitly labeled **`LINE_MOVEMENT_DIRECTION_BRIER`** and never conflated with match probability calibration.

---

## 3. Mandatory Benchmark Hierarchy

Every candidate pricing model must be benchmarked against five progressively stricter baselines:

1. **Benchmark 0 (Sharp Opening Market Prior):** $p_{\text{open, no-vig}}$ (Shin for 1X2, Proportional for AH/OU).
2. **Benchmark 1 (Frozen EPIC 73A Model B):** 2-feature rolling goal differential and rest days baseline.
3. **Benchmark 2 (Independent Poisson Prior):** $P(X=h, Y=a) = \text{Pois}(h; \lambda_H) \text{Pois}(a; \lambda_A)$.
4. **Benchmark 3 (Dixon–Coles Model):** Low-scoring correlation parameter $\rho$ with verified indices $\tau(1,0)=1+\lambda_A\rho, \tau(0,1)=1+\lambda_H\rho$.
5. **Benchmark 4 (Sharp Closing Line):** $p_{\text{close, no-vig}}$ (Information efficiency benchmark).

---

## 4. Evaluation Metrics & Clustering Protocol

For each market (1X2, AH, OU, and BTTS), report:
- **Brier Score:** With cluster-robust standard errors aggregated by match date.
- **Log Loss:** With cluster-robust standard errors.
- **Expected Calibration Error (ECE):** Using 10 equal-mass bins, with uncertainty reported.
- **Exact-Line Ratio CLV:** Mean, cluster SE, and 95% CI on identical lines.
- **Flat-Stake Net ROI:** After deducting transaction costs and vig.
- **Sample Size:** Total opportunities, qualified selections, and effective sample size ($N_{\text{eff}} = N / VIF$).

### Clustered Inference & Multiple Testing:
- Selections from multiple markets on the same fixture (e.g. Home $-0.5$ and Over $2.5$) **cannot be treated as independent observations**.
- All hypothesis families must register primary hypotheses prior to inspection, with Holm-Bonferroni and Benjamini-Hochberg FDR adjustments applied across all tests.
