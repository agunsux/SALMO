# Phase 7A — League expansion audit (December 5, 2026)

No league activation or promotion. The scanner registry and historical promotion registry serve different purposes: inclusion in one is not calibration approval in the other.

| Scanner league | H8 walk-forward ID | Evaluated fixtures | Quarter-line AH / O/U 2.5 CI gates | Public settled / pending |
|---|---|---:|---|---:|
| I1 | ITA-SERIEA | 300 | Fail / Fail | 2 / 2 |
| T1 | Not in H8 | — | Not established | 0 / 5 |
| E1 | ENG-CHAMP | 300 | Fail / Fail | 1 / 13 |
| P1 | POR-PRIMEIRA | 300 | Pass / Fail | 0 / 0 |
| B1 | BEL-PRO | 300 | Fail / Fail | 0 / 0 |
| SC0 | SCO-PREM | 210 | Fail / Fail | 0 / 0 |
| E0 | ENG-PL | 300 | Fail / Fail | 4 / 1 |
| SP1 | ESP-LALIGA | 300 | Fail / Fail | 3 / 0 |
| D1 | DEU-BUNDESLIGA | 300 | Pass / Pass | 0 / 4 |
| F1 | FRA-LIGUE1 | 300 | Pass / Fail | 0 / 0 |

Use the machine-readable corrected H8 report (`data/verification/h8_walkforward_backtest_recompute_report.json`), not the blanket flip list in the release notes; the two disagree for D1, F1 and P1. Pass means the artifact's corrected `ci95PassLt025` for that market only. The aggregate `CALIBRATION_REPORT.json` does not establish per-league certification; `LIVE_SHADOW_CALIBRATION.json` records frozen monitoring, not a pass. T1 is live-ingested (pending picks exist) but has no H8 result; do not label it a failed backtest or assume it was never ingested.

Read-only production ledger snapshot: 10 published, non-void settled pick rows, 25 pending and zero void, from the first public seal on November 29 to December 5 UTC (~6 days). At ~11.7 settlements/week, reaching 150–200 total would take ~12–16 more weeks. At a rounded-down planning rate of 10/week: 14–19 more weeks. This is a short, unsettled launch cohort, not a confidence interval or an estimate of unique fixtures.

| Candidate | Evidence | Incremental settled picks/week | Action |
|---|---|---|---|
| Eredivisie | 300 evaluated, fails quarter-line AH, passes O/U 2.5 | 0–2 scenario only | First offline O/U coverage and qualification check |
| MLS, Saudi Pro League, J1, K League 1 | 208–300 evaluated each; fail both shown gates | Zero in approved forecast | Research-only; rerun a market-specific gate before estimating yield |
| Indonesia Liga 1 | H8 reports zero ingested/evaluated fixtures | Not estimable | Establish historical fixture and odds coverage first |

The 0–2 scenario is a sensitivity assumption, not a measured yield: the existing ten leagues averaged about 1.2 public settlements per league-week with wide dispersion. Do not infer ROI or transfer the existing conversion rate to a new league. Require a replay with verified fixtures, as-of prices, qualified signals and held-out outcomes.

Provider costing, assuming a supported candidate and unchanged cadence: OddsPapi's current endpoint reference allows five IDs per ordinary book and three per exchange. For the ordinary-book roster, league 11 opens a third batch: six books rise from 12 to 18 requests per full scan (+6/run, about +78 per 13 runs/month); only four books fit the 12-request cap. If an account enforces a three-ID limit instead, both ten and eleven leagues take four batches: 24 calls for six books, or at most three books within the current cap. The Odds API costs one credit per billed one-region `h2h` scan of the candidate (+~13 for 13 runs/month before dedup; +~26 if also included on 13 fallback runs). These exclude settlement and assume catalog/plan entitlement; no live odds calls were used. Keep the exact ten-league registry unchanged.