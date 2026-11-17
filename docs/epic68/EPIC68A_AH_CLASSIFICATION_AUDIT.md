# EPIC 68A — ASIAN HANDICAP CLASSIFICATION & UNDERDOG ORIENTATION AUDIT

**Document ID:** `SALMO-AUDIT-EPIC68A-AH-ORIENTATION-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic68/underdog-edge-verification`  
**Status:** **AUDIT COMPLETE & MAJOR TAXONOMY DEFECT RECONCILED**

---

## 1. EXECUTIVE SUMMARY & CORE DISCOVERY

A profound methodological finding was uncovered during Stage 68A:
> **Using decimal odds threshold ($O > 2.00$ vs $O \le 2.00$) to classify selections as "Favorites" vs "Underdogs" in Asian Handicap is fundamentally invalid and inverted 92.5% of the portfolio.**

In European Asian Handicap, bookmakers continuously adjust the handicap goal line (e.g. $+0.5, +1.0, +1.5, +2.25$) so that odds on both sides hover near even money ($\approx 1.85\text{–}2.05$).
- When a massive underdog (e.g. FC Lorient vs Paris Saint-Germain, or Crystal Palace vs Manchester United) receives $+1.5$ or $+2.25$ goals, the market price to take the underdog $+1.5$ is frequently priced at $1.92$ or $1.97$.
- In the initial EPIC 67B analysis, any selection with $O \le 2.00$ was labeled a "Favorite".
- **Consequently, 420 out of the 454 bets (92.5%) in the so-called "Favorite" cohort were ACTUALLY UNDERDOGS receiving positive goal handicaps!**

---

## 2. CROSS-TABULATION OF TAXONOMIES (MODEL C, $N = 715$)

Cross-tabulating the three distinct classification paradigms across the 715 Model C qualified selections:

### Table 1: Odds Threshold ($O > 2.00$) vs Handicap Line Sign ($\text{Line} > 0$)
| Odds Classification | Handicap Minus ($\text{Line} < 0$, Fav) | Pick'em ($\text{Line} = 0$, PK) | Handicap Plus ($\text{Line} > 0$, Dog) | Total Bets |
| :--- | :---: | :---: | :---: | :---: |
| **"Favorite" ($O \le 2.00$)** | 20 | 14 | **420 (92.5%)** | **454** |
| **"Underdog" ($O > 2.00$)** | 21 | 16 | **224 (85.8%)** | **261** |
| **Portfolio Total** | **41 (5.7%)** | **30 (4.2%)** | **644 (90.1%)** | **715** |

### Table 2: Market Probability ($p < 0.50$) vs Handicap Line Sign ($\text{Line} > 0$)
| Market Probability ($p_{\text{open}}$) | Handicap Minus ($\text{Line} < 0$, Fav) | Pick'em ($\text{Line} = 0$, PK) | Handicap Plus ($\text{Line} > 0$, Dog) | Total Bets |
| :--- | :---: | :---: | :---: | :---: |
| **Favorite ($p > 0.50$)** | 16 | 9 | **272 (91.6%)** | **297** |
| **Neutral ($p = 0.50$)** | 0 | 0 | 30 | 30 |
| **Underdog ($p < 0.50$)** | 25 | 21 | **342 (88.1%)** | **388** |
| **Portfolio Total** | **41** | **30** | **644** | **715** |

---

## 3. AUDIT OF HANDICAP PERSPECTIVE IN CODE

We conducted a forensic inspection of [`scripts/research/run_market_anchored_walk_forward.py#L163-L176`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/run_market_anchored_walk_forward.py#L163-L176):
- For HOME selections: `line` is recorded as `ol` (e.g. if home is favored by 0.5, `ol = -0.5`).
- For AWAY selections: `line` is recorded as `-ol` (e.g. if home is favored by 0.5, away `line = +0.5`).
- Settlement logic in [`tests/epic67/reference_settlement.py#L11`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/tests/epic67/reference_settlement.py#L11):
  $$\text{diff} = (\text{selected\_goals} - \text{opponent\_goals}) + \text{line}$$
- **Verification Result:** The `line` field is strictly oriented from the **selected team's perspective**.
  - A positive line ($\text{line} > 0$) means the selected team **receives** goals (handicap plus).
  - A negative line ($\text{line} < 0$) means the selected team **gives** goals (handicap minus).
  - Out of 715 bets in Model C, **644 bets (90.1%) were selections receiving goals ($\text{line} > 0$)**.

---

## 4. PERFORMANCE RE-EVALUATION BY TRUE HANDICAP ORIENTATION

When Model C selections are evaluated by true handicap orientation rather than arbitrary odds cutoffs:

| Handicap Orientation | Sample ($N$) | Odds-based CLV (%) | Ratio-based CLV (%) | Beat Close (%) | Realized Flat ROI (%) | Realized Profit (u) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Underdog Plus ($\text{Line} > 0$)** | **644** | **-0.55%** | **+1.99%** | **43.94%** | **+10.57%** | **+68.09 u** |
| **Favorite Minus ($\text{Line} < 0$)** | 41 | +2.07% | +4.54% | 41.46% | +5.48% | +2.25 u |
| **Pick'em Level ($\text{Line} = 0$)** | 30 | +5.17% | +7.71% | 56.67% | -11.20% | -3.36 u |
| **Total Portfolio** | **715** | **-0.16%** | **+2.38%** | **44.34%** | **+9.37%** | **+66.97 u** |

### Key Findings:
1. **Model C is an Underdog-Plus Strategy:** 90.1% of all bets selected by the model are on teams receiving handicap goals (+0.5 to +2.5).
2. **The "Favorite" vs "Underdog" Split Was an Illusion:**
   - In EPIC 67B, splitting by $O > 2.00$ vs $O \le 2.00$ created the appearance of two diametrically opposed cohorts (+8.09% vs -4.91%).
   - In reality, almost the entire portfolio was betting on plus-handicap underdogs! The $O > 2.00$ subset was simply the slightly longer-priced slice of the same plus-handicap selections.
3. **Canonical Standardization:** From Stage 68A forward, the system deprecates `odds > 2.00` as an underdog proxy and mandates explicit canonical fields (`selected_team_handicap` and `favorite_underdog_by_handicap`).
