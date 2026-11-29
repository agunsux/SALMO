# EPIC 68A — MANDATORY CLV DEFINITION & MEASUREMENT AUDIT

**Document ID:** `SALMO-AUDIT-EPIC68A-CLV-DEFINITION-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic68/underdog-edge-verification`  
**Status:** **AUDIT COMPLETE & MATHEMATICALLY RECONCILED**

---

## 1. THE DUALITY OF CLV DEFINITIONS IN LITERATURE & CODE

In sports betting quantitative analytics, "Closing Line Value (CLV)" is frequently used to describe two mathematically distinct concepts:

### Definition A: Odds-Based CLV (The Vig-Impaired Form)
$$\text{CLV}_{\text{odds}} = \left( O_{\text{open}} \cdot p_{\text{close, novig}} - 1 \right) \times 100\%$$
- **Origin in codebase:** Implemented in [`scripts/research/run_market_anchored_walk_forward.py#L360`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/run_market_anchored_walk_forward.py#L360).
- **Properties:** Multiplies the raw opening odds $O_{\text{open}}$ (which contains the bookmaker overround / vig $\approx 2.5\%$) by the closing no-vig implied probability $p_{\text{close, novig}}$.
- **Structural Consequence:** 
  If the market does not move at all between open and close ($p_{\text{close}} = p_{\text{open}}$), this formula produces:
  $$\text{CLV}_{\text{odds}} = O_{\text{open}} \cdot p_{\text{open, novig}} - 1 \approx -\text{vig} \approx -2.5\%$$
  **This explains why Model A (the uninformative market baseline across all 39,372 positions) yielded exactly -2.59% in the EPIC 67B summary table!** The baseline -2.59% is simply the bookmaker vig subtracted from an unmoved market.

### Definition B: Implied-Probability Ratio CLV (The True Price Discovery Form)
$$\text{CLV}_{\text{ratio}} = \left( \frac{p_{\text{close, novig}}}{p_{\text{open, novig}}} - 1 \right) \times 100\%$$
- **Properties:** Compares the de-vigged closing implied probability directly against the de-vigged opening implied probability.
- **Structural Consequence:**
  If the market does not move, $\text{CLV}_{\text{ratio}} = 0.00\%$.
  Across the entire 39,372 population in Model A, $\text{CLV}_{\text{ratio}} = \mathbf{+0.21\%}$ (virtually zero, reflecting that closing lines are unbiased martingales relative to opening lines).

---

## 2. RECONCILIATION OF REPORTED NUMBERS

When evaluating both formulas across identical datasets:

| Population & Sub-Cohort | Sample ($N$) | Definition A: $\text{CLV}_{\text{odds}}$ (%) | Definition B: $\text{CLV}_{\text{ratio}}$ (%) | Beat Close Rate ($\text{CLV} > 0$) | Realized ROI (%) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Model A: All Candidate Positions** | 39,372 | **-2.59%** | **+0.21%** | 33.66% / 49.45% | -2.72% |
| **Model A: Odds > 2.00 (Placebo Dog)** | 15,381 | **+0.98%** | **+4.38%** | 44.82% / 61.91% | -4.33% |
| **Model A: Odds $\le$ 2.00 (Placebo Fav)** | 23,991 | **-4.88%** | **-2.47%** | 26.51% / 41.47% | -1.69% |
| **Model C: Selected Bets (All)** | 715 | **-0.16%** | **+2.38%** | 44.34% / 57.76% | +9.37% |
| **Model C: Odds > 2.00 (Dog Slice)** | 261 | **+8.09%** | **+11.04%** | 70.50% / 84.29% | +10.08% |
| **Model C: Odds $\le$ 2.00 (Fav Slice)** | 454 | **-4.91%** | **-2.60%** | 29.30% / 42.51% | +8.95% |

### Critical Measurement Insight:
1. In the EPIC 67B executive summary, the reported numbers (-2.59% for baseline, -0.16% for Model C, +8.09% for dog, and -4.91% for fav) were **strictly computed using Definition A ($\text{CLV}_{\text{odds}}$)**.
2. In Definition A, every bet carries an implicit -2.5% vig penalty. Underdogs with high decimal odds ($O > 2.00$) naturally produce positive percentage swings when odds shorten (e.g. from 2.20 to 2.00 is a 10% move, whereas 1.50 to 1.45 is only a 3.4% move).
3. Both definitions confirm that higher decimal odds lines exhibit positive baseline drift into closing (+0.98% to +4.38% in the general population).

---

## 3. LINE MOVEMENT CONVERSION (MOVING LINES IN AH & OU)

When closing lines move (e.g. AH opening at $-0.5$ but closing at $-0.75$):
- In [`scripts/research/run_market_anchored_walk_forward.py#L147-L153`](file:///c:/Users/RYZEN/.antigravity-ide/SALMO/scripts/research/run_market_anchored_walk_forward.py#L147-L153), moving lines are handled by adjusting closing probability via the empirical goal-line conversion factor:
  $$p_{\text{close\_adj}} = \text{clamp}\left(p_{\text{close\_raw}} + (\text{line}_{\text{close}} - \text{line}_{\text{open}}) \times 0.26, \, 0.01, \, 0.99\right)$$
- Where $0.26$ represents the empirical probability shift per 1.0 goal of Asian Handicap line movement in European soccer.
- For exact same lines ($\text{line}_{\text{diff}} == 0$), $p_{\text{close\_adj}} = p_{\text{close\_raw}}$.

---

## 4. STANDARDIZATION DIRECTIVE FOR EPIC 68

To ensure total transparency:
1. All future reports in EPIC 68 must report **BOTH** $\text{CLV}_{\text{odds}}$ and $\text{CLV}_{\text{ratio}}$.
2. The primary paired estimand must be computed as:
   $$\Delta \text{CLV}_{\text{paired}} = \text{CLV}_{\text{Model C}} - \text{CLV}_{\text{Matched Placebo}}$$
   Because subtracting matched observations on the same fixture removes the common baseline vig and drift identically under both definitions!
