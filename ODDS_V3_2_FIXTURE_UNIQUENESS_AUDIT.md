# SALMO — EPIC 75.2: FIXTURE & BET UNIQUENESS AUDIT
**Document ID:** `ODDS_V3_2_FIXTURE_UNIQUENESS_AUDIT.md`  
**Evaluation Target:** `ODDS_V3_REGIME2_1XBET_BETS.csv` (V3 1xBet Soft-Book Execution)  
**Branch:** `epic75/odds-microstructure-incremental-test`  
**Classification:** Quantitative Forensic Audit | Strictly Read-Only  

---

## 1. Executive Summary

A critical vulnerability identified during the post-V3 forensic review was whether the reported **$+4.12\%$ Net-CLV** in Asian Handicap (AH) and **$+1.95\%$ Net-CLV** in Over/Under (OU) represented genuine independent betting decisions, or whether they were an illusion created by **pseudo-replication**—i.e., taking multiple bets across different decision horizons (`Bucket_1_Early`, `Bucket_2_Mid`, `Bucket_3_Lineup`) on the exact same 90-minute football match.

### Key Audit Findings:
1. **Severe Asian Handicap Pseudo-Replication ($N=8 \rightarrow N=5$):**  
   The $N=8$ qualifying AH bets were derived from only **5 unique fixtures**. A single fixture (`id1000000861624568` — *Atletico Madrid vs Athletic Bilbao*) appeared in **all 3 decision buckets**, winning all three times ($+0.949\text{u}$, $+0.970\text{u}$, $+0.959\text{u}$) with massive Net-CLV ($+8.24\%$, $+9.28\%$, $+8.73\%$). This single match accounted for **$60\%$ of all winning AH bets** and **$117\%$ of total AH Net PnL** ($+2.878\text{u}$ out of $+2.459\text{u}$).
2. **Systemic Over/Under Duplication ($N=67 \rightarrow N=38$):**  
   The $N=67$ OU bets spanned only **38 unique fixtures**. Twenty-one (21) fixtures were bet repeatedly (up to 3 times each across early, mid, and lineup buckets), creating heavily correlated clusters of wins or losses.
3. **Deduplication Impact:**  
   Enforcing strict deduplication (one bet per match-market):
   - **Asian Handicap Net-CLV drops from $+4.12\%$ to $+2.58\%$** (Earliest Horizon) or **$+2.26\%$** (Lineup Horizon). Realized ROI drops from $+30.71\%$ to $+20.56\%$. With $N=5$, statistical power is virtually nil.
   - **Over/Under Net-CLV drops from $+1.95\%$ to $+1.52\%$** ($p=0.1262$) or **$+1.05\%$** ($p=0.2160$), rendering the signal indistinguishable from random market noise.

---

## 2. Forensic Breakdown of the 75 Bet Rows

| Dimension / Granularity Metric | Asian Handicap (AH) | Over/Under (OU) | Total Combined Portfolio |
| :--- | :---: | :---: | :---: |
| **Total Bet Rows (V3 Ledger)** | **8** | **67** | **75** |
| **Unique Fixture IDs** | **5** | **38** | **41** *(2 fixtures overlap AH & OU)* |
| **Unique Fixture-Market-Side Combinations** | **5** | **38** | **43** *(5 AH sides + 38 OU sides)* |
| **Unique Fixture-Market-Horizon Combinations** | **8** | **67** | **75** |
| **Intra-Snapshot Duplicate Timestamps** | **0** | **0** | **0** *(Zero same-time duplicates)* |
| **Cross-Horizon Duplicate Bet Rows** | **3** *(37.5%)* | **29** *(43.3%)* | **32** *(42.7%)* |
| **Fixtures Bet Exactly 1 Time** | 3 (60.0%) | 17 (44.7%) | 18 (43.9%) |
| **Fixtures Bet Exactly 2 Times** | 1 (20.0%) | 13 (34.2%) | 14 (34.1%) |
| **Fixtures Bet Exactly 3 Times** | 1 (20.0%) | 8 (21.1%) | 9 (22.0%) |
| **Unique Date Clusters** | **4** | **22** | **24** |
| **Duplication Ratio (Rows / Unique Fixtures)** | **1.60x** | **1.76x** | **1.83x** |
| **Effective Independent Sample Size ($N_{\text{eff}}$)** | **5** | **38** | **41** |

---

## 3. Fixture Duplication Ledger

### 3.1 Asian Handicap Repeated Fixtures ($N=8$)

Every single qualifying Asian Handicap bet row from `ODDS_V3_REGIME2_1XBET_BETS.csv` is itemized below:

| Fixture ID | Match | Date | Market | Line | Side | Tau Bucket | 1xBet Odds | Pin Close | Net-CLV | PnL | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `id1000000861624568` | Atletico Madrid vs Athletic Bilbao | 2026-04-25 | AH | -0.25 | Home | `Bucket_1_Early` | 1.949 | 1.704 | +8.24% | +0.949u | **Win (Repeat 1)** |
| `id1000000861624568` | Atletico Madrid vs Athletic Bilbao | 2026-04-25 | AH | -0.25 | Home | `Bucket_2_Mid` | 1.970 | 1.704 | +9.28% | +0.970u | **Win (Repeat 2)** |
| `id1000000861624568` | Atletico Madrid vs Athletic Bilbao | 2026-04-25 | AH | -0.25 | Home | `Bucket_3_Lineup` | 1.959 | 1.704 | +8.73% | +0.959u | **Win (Repeat 3)** |
| `id1000000861624560` | Real Betis Seville vs Real Madrid | 2026-04-24 | AH | -0.25 | Home | `Bucket_2_Mid` | 3.710 | 3.260 | +4.16% | -0.500u | Half-Loss (Repeat 1) |
| `id1000000861624560` | Real Betis Seville vs Real Madrid | 2026-04-24 | AH | -0.25 | Home | `Bucket_3_Lineup` | 3.625 | 3.260 | +2.06% | -0.500u | Half-Loss (Repeat 2) |
| `id1000000861624470` | Villarreal CF vs Elche CF | 2026-03-08 | AH | -0.25 | Home | `Bucket_3_Lineup` | 1.360 | 1.307 | +0.81% | +0.360u | Half-Win (Single) |
| `id1000000861624566` | Rayo Vallecano vs Real Sociedad | 2026-04-26 | AH | -0.25 | Home | `Bucket_3_Lineup` | 2.488 | 2.320 | +0.89% | -0.500u | Half-Loss (Single) |
| `id1000000861624572` | Villarreal CF vs RC Celta de Vigo | 2026-04-26 | AH | -0.25 | Home | `Bucket_2_Mid` | 1.719 | 1.671 | -1.19% | +0.719u | Win (Single) |

#### Quantitative Diagnosis:
- **The Atletico Match Illusion:** Because *Atletico Madrid* won (3-1), the pipeline logged three separate winning bets for this single match. In reality, a bettor can either hold one bet or increase exposure, but mathematically these are **perfectly collinear trials**.
- The raw $+30.71\%$ ROI in V3 was driven almost entirely by logging three bets on this single fixture (PnL $+2.878\text{u}$ vs $+2.459\text{u}$ total portfolio profit).
- When deduplicated, AH profit drops to $+1.03\text{u}$ ($+20.56\%$ ROI across 5 bets).

### 3.2 Over/Under Repeated Fixtures ($N=67$)

In the Over/Under market, 21 out of 38 fixtures had duplicate horizon bets. Top repeated fixtures include:
- `Burnley FC vs Brentford FC` (3 bets across Early, Mid, Lineup) $\rightarrow$ 3 wins ($+2.58\text{u}$).
- `Real Oviedo vs Atletico Madrid` (3 bets across Early, Mid, Lineup) $\rightarrow$ 3 losses ($-3.00\text{u}$).
- `Fulham FC vs West Ham United` (3 bets across Early, Mid, Lineup) $\rightarrow$ 3 losses ($-3.00\text{u}$).
- `Burnley FC vs AFC Bournemouth` (3 bets across Early, Mid, Lineup) $\rightarrow$ 3 losses ($-3.00\text{u}$).
- `Fulham FC vs Burnley FC` (3 bets across Early, Mid, Lineup) $\rightarrow$ 3 losses ($-3.00\text{u}$).
- `Nottingham Forest vs Burnley FC` (3 bets across Early, Mid, Lineup) $\rightarrow$ 3 losses ($-3.00\text{u}$).

This high clustering explains the severe negative ROI variance observed in the OU market (see Section 4).

---

## 4. Deduplication Policy Impact Analysis

To eliminate pseudo-replication, two predeclared deduplication policies were audited against the raw snapshot data:
- **Policy A (Earliest Horizon Priority):** Prioritize `Bucket_1_Early` $\rightarrow$ `Bucket_2_Mid` $\rightarrow$ `Bucket_3_Lineup`. (Captures early soft bookmaker mispricings).
- **Policy B (Latest Horizon Priority):** Prioritize `Bucket_3_Lineup` $\rightarrow$ `Bucket_2_Mid` $\rightarrow$ `Bucket_1_Early`. (Uses the latest possible information set closest to kickoff).

### Comprehensive Robustness Comparison Table

| Deduplication Policy | Market | Bet Rows ($N$) | Unique Fixtures | Mean Net-CLV (%) | Net-CLV Std Err | Date-Cluster Bootstrap $p$ | Beat Close Rate (%) | Realized ROI (%) | Total PnL (Units) | Realized Win Rate (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Original (Row-Level)** | **AH** | **8** | **5** | **+4.12%** | **1.46%** | **0.0184** | **100.0%** | **+30.71%** | **+2.46u** | **62.5%** |
| Original (Row-Level) | OU | 67 | 38 | +1.95% | 1.02% | 0.0646 | 80.6% | -6.90% | -4.62u | 52.2% |
| Original (Row-Level) | ALL | 75 | 41 | +2.18% | 0.92% | 0.0248 | 82.7% | -2.89% | -2.16u | 53.3% |
| **Policy A (Earliest)** | **AH** | **5** | **5** | **+2.58%** | **1.65%** | **0.0196** | **100.0%** | **+20.56%** | **+1.03u** | **60.0%** |
| Policy A (Earliest) | OU | 38 | 38 | +1.52% | 1.33% | 0.1262 | 78.9% | -5.55% | -2.11u | 52.6% |
| Policy A (Earliest) | ALL | 43 | 41 | +1.64% | 1.18% | 0.0668 | 81.4% | -2.52% | -1.08u | 53.5% |
| **Policy B (Lineup)** | **AH** | **5** | **5** | **+2.26%** | **1.70%** | **0.0154** | **100.0%** | **+20.76%** | **+1.04u** | **60.0%** |
| Policy B (Lineup) | OU | 38 | 38 | +1.05% | 1.31% | 0.2160 | 81.6% | -5.92% | -2.25u | 52.6% |
| Policy B (Lineup) | ALL | 43 | 41 | +1.19% | 1.17% | 0.1548 | 83.7% | -2.82% | -1.21u | 53.5% |

---

## 5. Statistical Verdict on Sample Independence

1. **Pseudo-Replication Confirmed:**  
   Treating repeated snapshots as independent bets violates the fundamental i.i.d. assumption of statistical inference. When deduplicated, the effective sample size for Asian Handicap is **$N=5$**.
2. **CLV Magnitude Compression:**  
   Net-CLV shrinks from $+4.12\%$ down to $+2.26\%$ – $+2.58\%$. While still nominally positive, an experiment with $N=5$ observations cannot be certified as an informational edge; it is an anecdotal observation.
3. **OU Insignificance Confirmed:**  
   Under both Policy A ($p=0.1262$) and Policy B ($p=0.2160$), Over/Under Net-CLV fails to achieve statistical significance even at the unadjusted $\alpha = 0.05$ level.
