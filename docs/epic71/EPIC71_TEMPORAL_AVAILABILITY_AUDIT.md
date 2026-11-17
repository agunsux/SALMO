# EPIC 71 — PHASE 2: TEMPORAL FEATURE AVAILABILITY & LEAKAGE AUDIT

**SALMO.DEV & HandicapLab — Quantitative Research Data Preservation**  
**Audit Executed:** 2026-11-18  
**Branch:** `epic71/opta-feature-intelligence`  
**Governance State:** FORENSIC AUDIT COMPLETE — TEMPORAL BOUNDARY ENFORCED  

---

## 1. Executive Summary & The Fundamental Temporal Distinction

Phase 2 executes an exhaustive forensic audit of the temporal availability of all 303 Opta attributes in the preserved Dribble360 dataset.

The central finding of this audit is an **absolute temporal boundary**:
> [!CAUTION]
> **ALL 303 OPTA ATTRIBUTES IN `team_matches_70651.parquet` ARE POST-KICKOFF FULL-TIME OUTCOME MEASURES.**  
> They represent final match box-score totals (final shots, final xG, total box touches, fouls committed, saves made).  
> **Using any attribute from match $t$ directly as an input to predict match $t$ constitutes catastrophic target leakage.**

To transform these post-match outcome metrics into legitimate pre-match predictive intelligence, we establish the **Strict Rolling Lag Protocol**:
$$\mathbf{F}_t(\text{Team}) = \text{Aggregation}\left(\{ \text{Stat}(\text{Team}, \tau) \mid \tau < t \}\right)$$
For any match kicking off at time $t$, the feature vector may only observe completed match box-scores from matches with final whistle strictly prior to $t$.

---

## 2. Temporal Partitioning of Football Information

| Category | Information Elements | Temporal Availability | Permitted Role in Model |
| :--- | :--- | :--- | :--- |
| **Category A: True Pre-Match Prior** | Pinnacle Opening Odds, Asian Handicap Lines, Over/Under 2.5 Lines | Available T-24h to T-2h before kickoff | **Primary Market Prior** ($p_{\text{open}}$) |
| **Category B: Historical Performance (t-1 Lags)** | Rolling xG (last 5/10), Rolling SOT Ratio, Box Touch Dominance | Finalized at whistle of previous matches ($\tau < t$) | **Permitted Residual Adjustments** ($\delta$) |
| **Category C: Same-Match Box Outcomes** | Match xG, Final Total Shots, Final Goals, Final Corners | Finalized at $T_{\text{kickoff}} + 95\text{m}$ | **STRICTLY PROHIBITED AS PREDICTOR** |
| **Category D: Future Market Information** | Pinnacle Closing Odds, Final Line Shifts | Recorded at kickoff $T_0$ | **Evaluation Benchmark Only (CLV)** |

---

## 3. Rolling Lag Architecture & Windowing Protocols

To capture short-term form, medium-term team strength, and regression to the mean without leakage, three strictly backward-looking windows are defined:

```
Timeline:
... ───► Match (t-10) ───► Match (t-5) ───► Match (t-1) ───► [KICKOFF t] ───► Match Outcome (t)
                                                              ▲
                                                              │
                                    Pre-match Features Evaluated Here
                                    (Zero same-match data observed)
```

1. **Short-Term Form Window ($N = 5$ matches):**
   - Captures recent tactical shifts, tactical adjustments, and current attacking momentum:
     $$\bar{X}_{5}(\text{Team}, t) = \frac{1}{\min(n_t, 5)} \sum_{k=1}^{\min(n_t, 5)} X_{t-k}$$
2. **Medium-Term Baseline Window ($N = 10$ matches):**
   - High-sample variance reduction for chance creation and shot suppression metrics.
3. **Rest & Congestion Differential:**
   $$\Delta \text{Rest}_t = \text{DaysSinceLastMatch}(\text{Home}) - \text{DaysSinceLastMatch}(\text{Away})$$
4. **Minimum Observation Threshold:**
   - Teams entering the season with $< 3$ prior matches have their rolling averages regularized toward the league seasonal mean:
     $$\hat{X}_{\text{reg}} = \frac{n}{n + 5} \bar{X}_n + \frac{5}{n + 5} \mu_{\text{league}}$$

---

## 4. Verification Deliverable

- **Dataset Produced:** [`data/research/epic71/EPIC71_FEATURE_AVAILABILITY.parquet`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/data/research/epic71/EPIC71_FEATURE_AVAILABILITY.parquet)
- **Features Audited:** 298 candidate statistical attributes.
- **Leakage Status:** 100% of candidate features classified as `POST_MATCH_OBSERVATION` requiring mandatory $t-1$ lag transformation.

**Gate B Status: COMPLETE & VERIFIED.**

---
*Proceed to Phase 3: `docs/epic71/EPIC71_OPTA_FEATURE_CATALOG.md` for feature classification, missingness, and correlation audits.*
