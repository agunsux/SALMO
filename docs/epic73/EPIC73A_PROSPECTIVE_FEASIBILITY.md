# EPIC 73A: Prospective Research Feasibility & Power Protocol

**Evaluation Timestamp:** 2026-11-18  
**Scope:** Sample Size Recalculation, Provider Quota Modeling, and Operational Feasibility Assessment  
**Operational Status:** **FEASIBILITY ANALYSIS ONLY — PAPER TRADING STRICTLY PROHIBITED**  

---

## 1. Clustered Sample Size Requirements

To establish whether future prospective research could resolve an incremental effect between Model B ($M_1$) and an alternative model ($M_2$), sample size requirements were recalculated using match-date clustering and empirical variance:

### Parameters:
- **CLV Standard Deviation per Bet ($\sigma$):** $\approx 8.0\%$ to $10.6\%$
- **Design Effect / Variance Inflation Factor ($VIF$):**
  $$VIF = 1 + (\bar{m} - 1) \times ICC \approx 1 + (2.0 - 1) \times 0.15 = \mathbf{1.15}$$
- **Significance Level ($\alpha$):** $0.05$ (Two-sided, $z_{0.025} = 1.9600$)
- **Statistical Power ($1 - \beta$):** $80\%$ ($z_{0.20} = 0.8416$) or $90\%$ ($z_{0.10} = 1.2816$)

### Required Sample Size Formula:
$$N_{\text{req}} = \frac{(z_{\alpha/2} + z_{\beta})^2 \times \sigma^2 \times VIF}{\Delta^2}$$

| Target Effect ($\Delta$) | Required Sample ($N$) at 80% Power | Required Sample ($N$) at 90% Power | Required Match Date Clusters |
| :---: | :---: | :---: | :---: |
| **+0.50 pp** | **2,311 bets** | **3,197 bets** | ~1,350 dates |
| **+0.75 pp** | **1,027 bets** | **1,421 bets** | ~600 dates |
| **+1.00 pp** | **578 bets** | **799 bets** | ~340 dates |
| **+1.50 pp** | **257 bets** | **355 bets** | ~150 dates |

---

## 2. Realistic Monthly Volume & Provider Quota Modeling

### Provider Environment:
- **Active Free Provider:** API-Football (RapidAPI Free Tier).
- **Daily Quota:** 100 requests / day (3,000 requests / month).
- **Safety Reserve:** 20% reserved for failovers and retries $\implies$ **80 usable requests / day**.
- **Per-Match Ingestion Cost:** ~2 requests (1 fixture discovery + 1 odds line snapshot).
- **Daily Fixture Capacity:** Up to 40 matches / day (fully sufficient for weekend Big 5 matchdays).

### Monthly Fixture Universe (European Big 5 Leagues):
- Premier League, La Liga, Serie A, Bundesliga, Ligue 1.
- Active season: August to May (~9.5 active months/year).
- Total fixtures per month: **~175 matches / month** (350 decision opportunities across Home and Away).

### Qualifying Bet Volume Projections:

| Scenario | Model Decision Rule | Monthly Model B Bets | Monthly Opta Bets | Monthly Consensus Bets | Time to 80% Power (+1.0 pp, $N=578$) | Time to 80% Power (+0.75 pp, $N=1,027$) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Conservative** | Absolute Edge $\ge 1.5\%$ | **0.07 bets/mo** | 15.5 bets/mo | **0.0 bets/mo** | **Infeasible (>100 yrs)** | **Infeasible** |
| **Base** | Absolute Edge $\ge 1.0\%$ | **3.8 bets/mo** | 47.4 bets/mo | **2.5 bets/mo** | **19.2 active seasons** | **34.2 active seasons** |
| **Optimistic** | Relative Top 10% Opportunities | **17.5 bets/mo** | 17.5 bets/mo | **4.9 bets/mo** | **9.8 active seasons** | **17.5 active seasons** |

---

## 3. Operational Feasibility Verdict

# **`OPERATIONALLY INFEASIBLE FOR SHORT-TERM RESOLUTION`**

### Summary of Barriers:
1. **The Disjoint Selection Dilemma:**  
   Because Model B and Opta agree on only 27.8% of their top picks, prospective evaluation of a consensus strategy generates only **~2.5 to 5.0 consensus bets per month**. Accumulating 578 bets would require **10 to 20 full European football seasons**.
2. **Independent Arm Comparison:**  
   Even if both models were run as separate independent portfolios, Model B's low feature variance under L2 regularization produces an extremely low qualifying volume (fewer than 4 bets per month at $\ge 1.0\%$ edge).
3. **Economic Irrelevance:**  
   Because historical walk-forward evaluation across 8,714 matches over 5 full seasons already proved that Model B and Pure Opta M2 achieve identical performance (+1.42% vs +1.41% CLV), investing operational bandwidth and capital into a multi-year prospective trial to differentiate between two redundant models is unjustified.

---

## 4. Governance Constraints

1. **Paper Trading Status:** **STRICTLY PROHIBITED**.
2. **Quota Consumption:** **Zero live network calls permitted**.
3. **Pre-Registration Requirement:** No prospective data collection may begin without a formal pre-registration document and explicit written approval from the product owner.
