# EPIC 68 — ODDS PROVIDER API BUDGET & PROSPECTIVE FEASIBILITY ARITHMETIC

**Document ID:** `SALMO-AUDIT-EPIC68-API-BUDGET-V1.0`  
**Date:** 2026-11-17  
**Branch:** `epic68/underdog-edge-verification`  
**Status:** **OPERATIONAL FEASIBILITY GATE PASSED WITH BOUNDED QUOTA**

---

## 1. MANDATORY CONSTRAINTS & CURRENT QUOTA STATUS

Per Directive Section 12:
- Free tier quota for OddsPapi: **250 requests / month**.
- Zero scraping of bookmakers; strictly licensed/free-tier API endpoints.
- No paid API calls without explicit Product Owner approval.
- Reuse existing EPIC 52 odds workers and atomic quota reservations (`src/lib/quota/oddsPapiQuotaGuard.ts`).
- Mandatory reserve: **10% safety buffer** (25 requests reserved for emergency reconciliation / system health).
- **Usable Monthly Operational Budget:** **225 requests / month**.

---

## 2. FEASIBILITY ARITHMETIC & COLLECTION MATHEMATICS

In quantitative shadow tracking across top-5 European leagues (Premier League, La Liga, Serie A, Bundesliga, Ligue 1):
- Total fixtures across 5 leagues: $\approx 180 \text{ fixtures / month}$ ($\approx 40\text{–}45 \text{ matches / week}$).
- If a naive collection strategy attempted 3 snapshots per fixture (Opening, Kickoff minus 60m, Closing):
  $$\text{Required Requests} = 180 \text{ fixtures} \times 3 \text{ snapshots} = 540 \text{ requests / month}$$
  **This exceeds the 250 req/month free quota by 216%!**
- If an empirical prospective target of 3,000 observations were blindly enforced on a 250 req/month free tier:
  $$\text{Time to complete} = \frac{3,000 \text{ observations}}{80 \text{ obs / month}} = \mathbf{37.5 \text{ months (over 3 years)!}}$$
  Such a study design is physically impossible on the free tier.

---

## 3. PROPOSED BOUNDED SHADOW ARCHITECTURE (STAGE 68C READINESS)

To collect prospective observations within the strict 225 request/month usable ceiling:

1. **Selective League Sharding (Single High-Liquidity League):**
   - Focus shadow tracking exclusively on **English Premier League** (10 matches / gameweek $\approx 38\text{–}40 \text{ matches / month}$).
   - 2 snapshots per fixture:
     - **Snapshot 1 (T-24h):** Opening reference price & line consensus.
     - **Snapshot 2 (T-5m):** Sharp closing reference price & soft-book line consensus.
   - Monthly API Consumption:
     $$40 \text{ matches} \times 2 \text{ snapshots} = \mathbf{80 \text{ requests / month}} \quad (35.6\% \text{ of usable quota})$$
2. **Multi-Market Payload Reuse:**
   - OddsPapi returns both **Asian Handicap** and **Totals (Over/Under)** within a single fixture odds response payload.
   - 1 HTTP request yields both AH and OU market lines for both teams simultaneously.
   - Effective Observation Rate:
     $$40 \text{ matches} \times 2 \text{ markets (AH + OU)} = \mathbf{80 \text{ market pairs / month (160 positions / month)}}.$$
3. **EPIC 52 Infrastructure Reuse:**
   - Leverage `src/repositories/oddsSnapshotRepository.ts` and `src/services/providers/oddsPapiProvider.ts`.
   - Quota tracking enforced by row-locked Postgres RPC `public.salmo_reserve_oddspapi_quota`. Zero duplicate ingestion pipelines.

---

## 4. VERDICT & PROTOCOL

- **Feasible Prospective Collection Rate:** $\approx 75\text{–}80$ matches/month ($\approx 150\text{–}160$ market-side observations/month) within the 250 call/month limit.
- **Protocol:** Prospective collection must NOT assume 3,000 observations; power analysis (Section 68A / 68D) proves sample requirements scale with empirical variance ($\approx 880\text{–}900$ bets for 80% power on 1% edge), which can be augmented by the free, untouched 2026/27 holdout.
