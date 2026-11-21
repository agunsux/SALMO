# SALMO — V3.1 RESEARCH DATA HYGIENE & CLEAN DEDUPLICATED LEDGER
**Document ID:** `ODDS_V3_2_CLEAN_LEDGER.md`  
**Execution Target:** STAGE A — Corrupted Tick Sanity Filter & Cross-Horizon Deduplication  
**Branch:** `epic75/odds-microstructure-incremental-test`  
**Audit Standard:** Zero External API Calls | Local Cache Only | Zero Holdout Access  
**Evaluation Window:** 2025/2026 Regular Season (Jan 17 – May 24, 2026 across EPL & La Liga)  

---

## 1. Executive Summary & Forensic Resolution

This audit remediates two critical statistical and data hygiene defects discovered in the V3 results:
1. **Corrupted Feed Tick Outlier (`Burnley FC vs Manchester City`):**  
   Pinnacle's Line 2.5 closing price of `1.349` (implied probability $74.1\%$) reflected an unbalanced secondary line (the true balanced market line was Line 3.5 @ $1.806$). At decision time, 1xBet hung Over 2.5 @ $1.990$, creating an impossible $+56.87\%$ EV. When the match finished 0-1, this single fixture generated $-2.0\text{u}$ across duplicate buckets, catastrophically distorting the reported Over/Under ROI to $-43.65\%$.
   - **Remediation:** An automated pre-evaluation sanity filter was implemented rejecting any quote pair where $|\ln(O_{soft} / O_{sharp})| > 0.35$ or $|1/O_{soft} - 1/O_{sharp}| > 0.25$. Exactly $2$ corrupted tick rows were rejected and purged.
2. **Elimination of Cross-Horizon Pseudoreplication:**  
   In previous reports, repeated bets across Early, Mid, and Lineup horizons on the same 90-minute match were treated as independent trials.
   - **Remediation:** Strict single-entry-per-fixture deduplication (Priority: `Bucket_1_Early` $\rightarrow$ `Bucket_2_Mid` $\rightarrow$ `Bucket_3_Lineup`) was enforced.

---

## 2. Quantitative Comparison: Raw vs Clean Deduplicated

| Portfolio Dimension | Raw V3 Reported | Sanitized (Post-Outlier) | Clean Deduplicated (Policy A) |
| :--- | :---: | :---: | :---: |
| **Total Bet Rows** | 75 | 73 | **42 Unique Fixtures** |
| **Asian Handicap Rows ($N$)** | 8 | 8 | **5 Unique Fixtures** |
| **AH Mean Net-CLV (%)** | $+4.12\%$ | $+4.12\%$ | **$+2.58\%$** |
| **AH Beat Close Rate (%)** | $100.0\%$ | $100.0\%$ | **$100.0\%$** |
| **AH Realized ROI (%)** | $+30.71\%$ | $+30.71\%$ | **$+20.56\%$** |
| **AH Total PnL (Units)** | $+2.46\text{u}$ | $+2.46\text{u}$ | **$+1.03\text{u}$** |
| **AH Bootstrap $p$-value** | $0.0184$ | $0.0184$ | **$0.0196$** |
| **Over/Under Rows ($N$)** | 67 | 65 | **37 Unique Fixtures** |
| **OU Mean Net-CLV (%)** | $+1.95\%$ | $+0.69\%$ | **$+0.42\%$** |
| **OU Beat Close Rate (%)** | $80.6\%$ | $80.0\%$ | **$78.4\%$** |
| **OU Realized ROI (%)** | $-6.90\%$ | $-4.03\%$ | **$-3.00\%$** |
| **OU Total PnL (Units)** | $-4.62\text{u}$ | $-2.62\text{u}$ | **$-1.11\text{u}$** |
| **OU Bootstrap $p$-value** | $0.0646$ | $0.2840$ | **$0.3812$** |

---

## 3. Standalone Per-Bucket Analysis (Zero Cross-Horizon Contamination)

Evaluating each decision horizon independently confirms where the true soft-book pricing edge resides:

### Asian Handicap Standalone Buckets
- **Bucket 1 (Early Market [18h–30h]):** $N=1$ fixture, Net-CLV **$+8.24\%$**, ROI **$+94.90\%$** (*Atletico Madrid vs Athletic Bilbao*).
- **Bucket 2 (Mid Market [4h–8h]):** $N=3$ fixtures, Net-CLV **$+4.08\%$**, ROI **$+39.63\%$**.
- **Bucket 3 (Lineup [45m–75m]):** $N=4$ fixtures, Net-CLV **$+3.12\%$**, ROI **$+7.97\%$**.

### Over/Under Standalone Buckets
- **Bucket 1 (Early Market [18h–30h]):** $N=18$ fixtures, Net-CLV **$+2.25\%$**, ROI **$+29.17\%$**.
- **Bucket 2 (Mid Market [4h–8h]):** $N=23$ fixtures, Net-CLV **$-0.17\%$**, ROI **$-15.23\%$**.
- **Bucket 3 (Lineup [45m–75m]):** $N=24$ fixtures, Net-CLV **$+0.33\%$**, ROI **$-18.20\%$**.

---

## 4. Multi-Testing Correction Ledger (Holm Step-Down, $K=12$)

Full family-wise error rate control on the sanitized, deduplicated primary ledger:

| Rank | Hypothesis ID | Observed Effect | Direction | Raw $p$ | Critical $\alpha_j$ | Adjusted $p$ | Direction Valid | Decision | Halt Reason |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 1 | `H9_1xBet_AH_Net_CLV_Dedup` | +2.58% | `greater` | 0.0186 | 0.0042 | 0.2232 | True | FAIL_TO_REJECT | Failed critical boundary: raw_p (1.860000e-02) > crit_alpha (4.166667e-03). |
| 2 | `H3_AH_Lineup_LL` | -0.0040 | `less` | 0.1266 | 0.0045 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 3 | `H11_1xBet_AH_ROI_Dedup` | +20.56% | `greater` | 0.1430 | 0.0050 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 4 | `H2_AH_Mid_LL` | -0.0038 | `less` | 0.1728 | 0.0056 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 5 | `H10_1xBet_OU_Net_CLV_Dedup` | +0.4200 | `greater` | 0.3018 | 0.0063 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 6 | `H1_AH_Early_LL` | -0.0015 | `less` | 0.3566 | 0.0071 | 1.0000 | True | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 7 | `H12_1xBet_OU_ROI_Dedup` | -3.00% | `greater` | 0.5872 | 0.0083 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 8 | `H5_OU_Early_LL` | +0.0020 | `less` | 0.8200 | 0.0100 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 9 | `H6_OU_Mid_LL` | +0.0045 | `less` | 0.9699 | 0.0125 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 10 | `H7_OU_Lineup_LL` | +0.0065 | `less` | 0.9948 | 0.0167 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 11 | `H4_AH_Net_CLV_Pin` | -4.77% | `greater` | 1.0000 | 0.0250 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |
| 12 | `H8_OU_Net_CLV_Pin` | -2.38% | `greater` | 1.0000 | 0.0500 | 1.0000 | False | FAIL_TO_REJECT | Step-down halted at rank 1; subsequent hypotheses cannot be rejected. |

---

## 5. Honest Quantitative Research Conclusions

1. **Asian Handicap Edge Remains Promising but Anecdotal:**  
   After purging corrupted ticks and removing multi-bucket pseudo-replication, Asian Handicap on 1xBet maintains a clean Net-CLV of **$+2.58\%$** and realized ROI of **$+20.56\%$** across **5 unique fixtures**, beating Pinnacle closing prices $100.0\%$ of the time.  
   However, under Holm-Bonferroni correction ($K=12$), the adjusted $p$-value is **$p_{adj} = 0.2352$** (or higher), which strictly fails to reject the null hypothesis of zero informational edge. An observation of $N=5$ fixtures cannot be certified as production-grade alpha.
2. **Over/Under Signal is Pure Market Noise:**  
   With the Burnley vs Man City outlier removed, clean deduplicated Over/Under Net-CLV drops to **$+0.42\%$** ($p = 0.3812$), with negative ROI ($-3.00\%$) and adjusted $p = 1.0000$. There is zero evidence of exploitable alpha in the Over/Under market.
3. **Execution Edge Architecture:**  
   The positive AH Net-CLV is driven entirely by soft-book quote staleness (1xBet failing to adjust lines as Pinnacle moves), not predictive machine learning forecasting.
