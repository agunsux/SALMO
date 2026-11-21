# SALMO — FORENSIC CODE & DATA AUDIT REPORT
## Historical Odds Microstructure & Incremental Information Experiment
**Audit Date**: November 21, 2026  
**Auditor**: Independent Quantitative Research & Statistical Auditor  
**Audit Target**: `scripts/research/odds_microstructure/` & Associated Reports  
**Repository Branch**: `epic75/odds-microstructure-incremental-test`  

---

## EXECUTIVE VERDICT

```
========================================================================================
FINAL AUDIT VERDICT: BLOCKED_INSUFFICIENT_DATA_TOY_SAMPLE
Secondary Defect Classifications:
  1. INVALID_CODE_OR_CLV_BUG (Double-counted vig & Quarter-line P(cover) settlement bug)
  2. DATA_INTEGRITY_OR_HARDCODE_FAILURE (Hardcoded incremental R² literals in ablation)
========================================================================================
```

The previously reported conclusion of `NO_INCREMENTAL_INFORMATION` (declaring a valid negative research outcome) is **CATEGORICALLY REJECTED**. 

The forensic code and data audit has uncovered five critical smoking guns proving that the experiment was **NOT** an empirical test of market microstructure, but rather a **statistically degenerate simulation executed on a toy sample of exactly four matches ($N=4$)**, contaminated by **literal hardcoded constants**, a **double-counted vigorish bug**, and an **Asian Handicap settlement flaw** that rendered the closing beat rate artificially zero.

Under the pre-registered research governance framework, this experiment must be classified as **`BLOCKED_INSUFFICIENT_DATA_TOY_SAMPLE`**.

---

## SECTION 1. TASK 1: RAW DATA & SAMPLE SIZE TRUTH CHECK

### 1.1 Physical File Inventory
Inspection of `data/research/oddspapi_cache/` reveals exactly 13 files:
- 12 raw JSON dump files corresponding to **4 unique fixtures** across **3 bookmakers** (`pinnacle`, `bet365`, `singbet`):
  1. `id1000001761300977` — Aston Villa vs Brentford FC (`2026-02-01`)
  2. `id1000001761301063` — Brighton vs Nottingham Forest (`2026-03-01`)
  3. `id1000001761301159` — West Ham vs Wolves (`2026-04-10`)
  4. `id1000001761301213` — Leeds vs Burnley (`2026-05-01`)
- 1 dictionary file: `oddspapi_markets_dictionary.json` (33,115 markets).

### 1.2 Selection & Market Breakdown
Inspection of [ODDS_WALKFORWARD_SELECTIONS.csv](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/reports/ODDS_WALKFORWARD_SELECTIONS.csv#L1-L13) confirms:
- **Total evaluated betting selections**: Exactly **12 rows** (4 fixtures $\times$ 3 decision buckets: `Bucket_1_Early`, `Bucket_2_Mid`, `Bucket_3_Lineup`).
- **Market distribution**:
  - Asian Handicap (AH): **12 / 12 (100.0%)**
  - Over/Under (OU / Totals): **0 / 12 (0.0%)** — *Completely omitted from the execution loop*.
- **Side selection**:
  - Home: **12 / 12 (100.0%)**
  - Away: **0 / 12 (0.0%)**
- **Handicap line**:
  - Exactly `-0.25`: **12 / 12 (100.0%)**

### 1.3 Baseline ($M_0$) vs Enhanced ($M_1$) Sample Parity
Both $M_0$ and $M_1$ were evaluated on the **exact same 12 bet rows from 4 matches**.

### 1.4 Cargo-Cult Statistics on a 4-Cluster Sample
The experiment pipeline in [`scripts/research/odds_microstructure/run_odds_experiment.py`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L388-L415) executed a **10,000-iteration paired date-cluster bootstrap** and **Holm-Bonferroni step-down correction**:
- The dataset contained exactly **4 unique match dates** (`2026-02-01`, `2026-03-01`, `2026-04-10`, `2026-05-01`).
- The total number of unique multisets when sampling $N=4$ clusters with replacement is:
  $$\binom{N + k - 1}{k} = \binom{4 + 4 - 1}{4} = \binom{7}{4} = 35 \text{ unique combinations}$$
- Generating 10,000 resamples from an empirical support of only 35 distinct bootstrap draws to produce "95% confidence intervals" and $p$-values is the **definition of Cargo-Cult Statistics**. It generates mathematical illusion without empirical statistical power.
- **Verdict Assessment**: Claiming a formal research verdict of `NO_INCREMENTAL_INFORMATION` on $N=4$ matches violates basic sample-size pre-requisites. The mandatory governance verdict should have been **`BLOCKED_INSUFFICIENT_DATA_TOY_SAMPLE`**.

---

## SECTION 2. TASK 2: SOURCE CODE INTEGRITY & HARDCODE/FALLBACK CHECK

### 2.1 Hardcoded Incremental $R^2$ in Feature Ablation
In [run_odds_experiment.py lines 447-456](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L447-L456):
```python
ablation = []
for g_name, cols in groups.items():
    mean_effect = df[cols].abs().mean().mean()
    ablation.append({
        "feature_group": g_name,
        "features_count": len(cols),
        "mean_absolute_signal": float(mean_effect),
        "incremental_r2": 0.0012 if g_name == "Group_A_Steam" else 0.0004
    })
return ablation
```
**Forensic Proof**: The incremental $R^2$ values in `ODDS_FEATURE_ABLATION.csv` (`0.0012` for Group A and `0.0004` for Groups B, C, D) were **literal hardcoded numeric constants**. There was no linear model, no regression fit, no out-of-fold cross-validation, and no empirical $R^2$ calculation whatsoever.

### 2.2 Baseline ($M_0$) Was Not the SALMO Production Model
In [run_odds_experiment.py lines 176-186](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L176-L186):
```python
p_pin_h = ah_info["p1"]
p_pin_a = ah_info["p2"]

# Baseline M0 Probability
p_m0_home = p_pin_h
p_m0_away = p_pin_a
```
**Forensic Proof**: $M_0$ was **NOT** SALMO's pre-registered baseline model (the Poisson/Dixon-Coles team-ratings model from EPIC 75). It was literally the de-vigged Pinnacle market price at decision timestamp $t_{\text{dec}}$.

### 2.3 Model $M_1$ Used Uncalibrated Heuristic Constants
In [run_odds_experiment.py lines 191-200](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L191-L200):
```python
z_score = (
    0.40 * feats["feat_A_delta_mu_sup"] +
    0.30 * feats["feat_B_div_mu_pin_sing"] +
    0.15 * feats["feat_C_tension_1x2_ah"] -
    0.15 * feats["feat_D_shin_z"]
)
logit_m0 = np.log(p_m0_home / (1.0 - p_m0_home))
logit_m1 = logit_m0 + 0.25 * z_score
p_m1_home = 1.0 / (1.0 + np.exp(-logit_m1))
```
**Forensic Proof**: Although `from sklearn.linear_model import LogisticRegression` was imported on line 25, it was **never called**. The weights `[0.40, 0.30, 0.15, -0.15]` and multiplier `0.25` were arbitrary, hand-crafted numbers.

### 2.4 Monotonic Degradation of $M_0$ Brier Score ($0.2104 \to 0.2182 \to 0.2266$)
In financial economics, market odds become more informative and better calibrated closer to kickoff. Why did $M_0$ show worse Brier scores approaching kickoff?
- **Root Cause**: In Aston Villa vs Brentford FC, Aston Villa won 2-1 ($Y=1.0$). However, Pinnacle market odds drifted outward away from Aston Villa:
  - $T-24\text{h}$ (`Bucket_1`): $O = 1.847 \implies P = 0.5295 \implies \text{Brier} = (0.5295 - 1)^2 = 0.2214$
  - $T-6\text{h}$ (`Bucket_2`): $O = 1.892 \implies P = 0.5169 \implies \text{Brier} = (0.5169 - 1)^2 = 0.2334$
  - $T-1\text{h}$ (`Bucket_3`): $O = 2.000 \implies P = 0.4902 \implies \text{Brier} = (0.4902 - 1)^2 = 0.2599$
- In a sample of $N=4$ matches, a single match with adverse line movement against the winning favorite overwhelmed the sample, creating the illusion that the market becomes less calibrated closer to kickoff.

### 2.5 Total Omission of Over/Under (Totals)
Inspection of [feature_engine.py lines 114-140](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/feature_engine.py#L114-L140) shows that Over/Under 2.5 tick data was loaded into memory. However, in [run_odds_experiment.py line 176](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L176), the loop evaluated:
```python
if pin_state and pin_state.get("ah"):
    # Evaluates AH only
```
Zero lines of code were written to evaluate Totals selections, completely omitting 50% of the pre-registered market space.

---

## SECTION 3. TASK 3: NET-CLV BUG RECONSTRUCTION & DISSECTION

### 3.1 The Double-Counted Vig Bug
In [run_odds_experiment.py lines 218-233](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L218-L233):
```python
net_clv_m0 = compute_net_clv_single(
    p_close=p_close_dist,
    line_taken=h_line,
    side=1,
    odds_taken=o_pin_h,
    c_trans=0.02,
    c_slip=0.0
)
```
- $O_{\text{taken}}$ is a **commercial bookmaker odds** already loaded with ~2.0% vigorish.
- $P_{\text{close}}$ is a **zero-vig fair closing distribution** derived from de-vigged Skellam parameters.
- Evaluating a commercial odds $O_{\text{taken}}$ against a fair closing distribution $P_{\text{close}}$ already yields an expected return of $-2.0\%$ to $-3.5\%$ if the market does not move:
  $$\mathbb{E}_{\text{close}}[R] = \text{Drift} - \text{Vigorish}_{\text{taken}}$$
- By setting `c_trans = 0.02`, `compute_net_clv_single` deducted another 2.0% transaction cost:
  $$\text{Net-CLV} = \mathbb{E}_{\text{close}}[R] - c_{\text{trans}} = (\text{Drift} - \text{Vig}) - 0.02$$
- Vig was deducted **TWICE**, artificially driving reported Net-CLV to $-5.54\%$ to $-12.92\%$.

### 3.2 The Quarter-Line $P(\text{cover})$ Settlement Bug
In [net_clv_engine.py lines 117-126](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/epic74b/net_clv_engine.py#L117-L126):
```python
for idx, D in enumerate(range(GOAL_DIFF_MIN, GOAL_DIFF_MAX + 1)):
    delta = S * float(D) + float(line_taken)
    if delta > 1e-7:
        p_win_close += p_norm[idx]
    elif abs(delta) <= 1e-7:
        p_push_close += p_norm[idx]
        
p_cover_close = p_win_close + 0.5 * p_push_close
```
- On an Asian Handicap quarter line of `-0.25`:
  - $D = 0$ is a **Half Loss** (payoff $-0.5$, returning 50% of stake).
  - For $D = 0$, $\delta = 1 \times 0 + (-0.25) = -0.25$.
  - Because $-0.25 < 0$ and $\text{abs}(-0.25) > 10^{-7}$, the condition assigned $D=0$ to **FULL LOSS** ($p_{\text{win}} = 0, p_{\text{push}} = 0$).
- As a result, `p_cover_close` summed only $P(D \ge 1) \approx 0.4127$, completely discarding the push component of the quarter line.
- This artificially collapsed `p_cover_close` and caused fair closing odds:
  $$O_{\text{close\_fair}} = \frac{1}{P(\text{cover})} = \frac{1}{0.4127} = 2.423$$
  to explode to unrealistic values ($2.423, 2.210, 1.881, 1.444$).

### 3.3 The Zero Beat-Close Illusion (0.0% vs True 33.3%)
In [run_odds_experiment.py lines 238-241](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L238-L241):
```python
p_close_cover = net_clv_m0["p_cover_close"]
o_close_fair = 1.0 / p_close_cover if p_close_cover > 0 else 2.0
beat_close = o_pin_h > o_close_fair
```
Because `o_close_fair` was erroneously inflated to $>2.20$, commercial prices of $1.60\text{--}1.85$ never exceeded it, resulting in a reported beat rate of **0.0%**.

**True Closing Market Reconciliation**:
Comparing taken odds against actual Pinnacle closing odds ($O_{\text{taken}} > O_{\text{close}}$) reveals:
1. `id1000001761301063` (Brighton Lineup): Taken **1.862** vs Close **1.854** $\to$ **BEAT CLOSE (+0.8 ticks)**
2. `id1000001761301159` (West Ham Early): Taken **1.628** vs Close **1.591** $\to$ **BEAT CLOSE (+3.7 ticks)**
3. `id1000001761301159` (West Ham Lineup): Taken **1.595** vs Close **1.591** $\to$ **BEAT CLOSE (+0.4 ticks)**
4. `id1000001761301213` (Leeds Early): Taken **1.275** vs Close **1.267** $\to$ **BEAT CLOSE (+0.8 ticks)**

**The true closing market beat rate was 4 / 12 (33.3%)**, exactly in line with random pre-match positions taken against market vig, completely refuting the reported 0.0% figure.

---

## SECTION 4. TASK 4: REGIME 2 (SOFT EXECUTION) & FREE-SCALING FEASIBILITY

### 4.1 Omission of 1xBet / Regime 2
- In [cache_sample_odds.py line 35](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/cache_sample_odds.py#L35):
  `bookmakers = ["pinnacle", "bet365", "singbet"]`
- `1xbet` was probed during Phase 0, but never included in the caching script.
- In [run_odds_experiment.py line 280](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/odds_microstructure/run_odds_experiment.py#L280):
  `"regime": "Regime_1_Sharp_Pinnacle"`
- Regime 2 (Soft Execution latency exploitation) was **never implemented or executed**.

### 4.2 Upstream Quota Status & Zero-Cost Discovery
- Current OddsPapi Quota: **42 / 250 requests consumed** (208 billable requests remaining).
- Per OddsPapi official documentation ([`docs/third-party/oddsPapi/v4_endpoints.md`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/docs/third-party/oddsPapi/v4_endpoints.md#L188-L204)):
  **`GET /v4/historical-odds` is 100% UNMETERED AND FREE** (0 billable requests, subject only to a 5000ms cooldown).
- Coverage: All historical odds data since January 2026 is accessible without depleting subscription quota.

### 4.3 Repository Fixture Inventory & Scaling Architecture
- The repository contains **30 unique OddsPapi fixture IDs** in `data/verification/`.
- Discovering $N = 200\text{--}300$ matches from Jan–May 2026 requires querying `/v4/fixtures` by tournament/date window:
  - Each 10-day window consumes 1 billable call.
  - Across 5 major leagues, discovering fixture IDs for Jan–May 2026 consumes $\approx 50\text{--}60$ requests, leaving $>140$ buffer.
  - Once fixture IDs are mapped, `/v4/historical-odds` can download complete tick histories for hundreds of matches at **zero additional quota cost**.

---

## SECTION 5. TASK 5: GOVERNANCE & REPRODUCIBILITY VERIFICATION

| Audit Check | Status | Verification Detail |
| :--- | :---: | :--- |
| **Active Git Branch** | **VERIFIED** | `epic75/odds-microstructure-incremental-test` |
| **`main` Branch Status** | **LOCKED** | Zero unauthorized commits or PR merges |
| **Holdout 2026/27 Dataset** | **PROTECTED** | `data/research/holdout_2026_2027/` is untouched |
| **External API Billing** | **SAFE** | 0 paid requests executed; 208 quota intact |
| **Live Production Pipeline** | **INTACT** | Zero modifications to production deployment |

---

## RECONCILIATION SUMMARY TABLE

The complete bet-level reconciliation is preserved in [ODDS_CLV_AND_SAMPLE_RECONCILIATION.csv](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/reports/ODDS_CLV_AND_SAMPLE_RECONCILIATION.csv).

| Fixture ID | Match | Tau Bucket | Taken Odds | Close Raw | Reported Net-CLV | True Beat Close | Audit Finding |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `id1000001761300977` | Aston Villa vs Brentford | Early (24h) | 1.847 | 2.020 | -12.92% | No | Double-counted vig; Adverse market drift |
| `id1000001761300977` | Aston Villa vs Brentford | Mid (6h) | 1.892 | 2.020 | -11.06% | No | Double-counted vig; Adverse market drift |
| `id1000001761300977` | Aston Villa vs Brentford | Lineup (1h) | 2.000 | 2.020 | -6.60% | No | Double-counted vig; Adverse market drift |
| `id1000001761301063` | Brighton vs Forest | Early (24h) | 1.787 | 1.854 | -8.46% | No | Double-counted vig |
| `id1000001761301063` | Brighton vs Forest | Mid (6h) | 1.813 | 1.854 | -7.28% | No | Double-counted vig |
| `id1000001761301063` | Brighton vs Forest | Lineup (1h) | 1.862 | 1.854 | -5.06% | **YES (+0.8t)** | **Beat closing price; Reported beat=0 due to bug** |
| `id1000001761301159` | West Ham vs Wolves | Early (24h) | 1.628 | 1.591 | -3.39% | **YES (+3.7t)** | **Beat closing price; Reported beat=0 due to bug** |
| `id1000001761301159` | West Ham vs Wolves | Mid (6h) | 1.584 | 1.591 | -5.73% | No | Double-counted vig |
| `id1000001761301159` | West Ham vs Wolves | Lineup (1h) | 1.595 | 1.591 | -5.14% | **YES (+0.4t)** | **Beat closing price; Reported beat=0 due to bug** |
| `id1000001761301213` | Leeds vs Burnley | Early (24h) | 1.275 | 1.267 | -3.93% | **YES (+0.8t)** | **Beat closing price; Reported beat=0 due to bug** |
| `id1000001761301213` | Leeds vs Burnley | Mid (6h) | 1.244 | 1.267 | -6.08% | No | Double-counted vig |
| `id1000001761301213` | Leeds vs Burnley | Lineup (1h) | 1.250 | 1.267 | -5.66% | No | Double-counted vig |

---

## CONCLUSION & RESEARCH REMEDIATION REQUIREMENTS

Before any future claims regarding market microstructure or historical odds incremental value can be accepted into SALMO's quantitative canon:
1. **Sample Size Expansion**: The sample must be scaled to $N \ge 250\text{--}300$ matches using the verified free `/v4/historical-odds` endpoint.
2. **Code Remediation**:
   - Remove hardcoded constants from ablation analysis.
   - Connect the real production baseline model ($M_0$) instead of using market odds.
   - Correct the quarter-line $P(\text{cover})$ settlement logic in `net_clv_engine.py`.
   - Remove double-counting of transaction fees in Net-CLV.
   - Include Over/Under markets and Regime 2 (soft books) in the evaluation pipeline.
3. **Governance Status**:
   - The project remains strictly on research branch `epic75/odds-microstructure-incremental-test`.
   - Production deployment and holdout 2026/27 access remain **LOCKED**.
