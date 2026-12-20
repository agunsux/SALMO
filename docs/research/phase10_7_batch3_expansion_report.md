# Phase 10.7: Football Batch-3 $0 Expansion Backtest, 3-Batch Quota Simulation & Tennis Beta (Jan 2027) Readiness

**Base Commit:** `a2fbf1568079ed015f32763187f7a4dc0c547e1b` (`origin/main`)
**Audit Date (UTC):** `2026-12-20`
**Worktree:** Clean LF detached worktree (zero changes to `src/`, `pipelines/scanner/`, `pipelines/quant/`, `league_registry.py`, or production ledgers)
**Paid API Calls Executed:** `0`

---

## 1. Existing Research Audit (No Duplicated Work)

- **Already tested with full opening + closing `mmz4281` data (Phase 7B & `salmo_summer_and_e3_expansion_backtest.json`):**
  - Promoted / Active: `E2`, `I2`, `E3` (plus core `I1`, `T1`, `E1`, `E0`, `D1`).
  - Active Shadow (Batch 2):
    - `G1` (Greece Super League, OP `185`, TOA `soccer_greece_super_league`): `oos=785`, ML `bets=90`, Mean CLV `+1.473%`, ROI `+4.500%`, `clv_p=0.0509`, ECE `0.02570` (`PILOT_WATCHLIST`).
    - `SC0` (Scotland Premiership, OP `36`, TOA `soccer_spl`): `oos=767`, ML `bets=46`, Mean CLV `+1.948%`, ROI `+37.739%`, `clv_p=0.0150`, ECE `0.02474` (small sample `n=46`).
  - Previously rejected (`NO_GO`): `D2` (`CLV +1.202%, ROI -6.685%`), `SP2` (`CLV +1.615%, ROI -10.332%`), `F2` (`CLV +0.068%, ROI -13.660%`), plus retired `B1`, `SP1`, `F1`, `P1`.
- **Newly evaluated in Phase 10.7 ($0 offline from cached `football-data.co.uk` CSVs):**
  - Standard `mmz4281` (opening + closing odds, ML + AH): `SC1`, `EC`.
  - Extra `/new/*.csv` (closing-only odds — **no opening odds**): `AUT`, `SWZ`, `POL`, `JPN`, `FIN` (new) plus `DNK`, `SWE`, `NOR`, `BRA`, `USA` (re-evaluated with `BFECH` coverage + `yield_p_value` + Brier/ECE + picks/active month).

> **Methodological Disclosure (Provider Probe & Closing-Only Caveat):**
> 1. `THE_ODDS_API_KEY` is stored solely in GitHub Actions `production` secrets and is absent locally; live `GET /v4/sports?all=true` could not be invoked from this workstation. TOA `sport_key` mappings below were verified from official `the-odds-api.com` documentation (zero paid credits), while live `active` flags remain to be confirmed via one-time CI 0-credit probe before Batch-3 activation.
> 2. All 10 `/new/{CODE}.csv` files contain **0% opening odds** (`PSCH/PSCD/PSCA` ~76%–90% in 2021+, `BFECH/BFECD/BFECA` ~37.5%–47.4% recent seasons, `MaxCH` 100%). Therefore `M4_TopDown_SharpClose_Max` measures **closing cross-book disparity (`MaxCH` vs sharp close)**, NOT temporal open→close CLV. Notice all 10 leagues show `+4.36%..+5.38%` (`p=0.001`) disparity even when realized ROI is negative (`NOR -17.95%`, `FIN -4.29%`, `USA -0.08%`). Per Phase 9H, every `/new/` candidate must undergo live forward OddsPapi Shadow validation (`n >= 60` settled picks, true open→close CLV `> +1.50%`) before public promotion.
> 3. `pipelines.quant.backtest.summarize_bets` does not emit `median_clv_pct`; reported below as `—` rather than estimated.

---

## 2. Batch-3 Candidate Ranking & Provider Mapping

OddsPapi `tournamentId` values verified strictly from local cache `data/external/oddspapi_tournaments_cache.json` (`2,020` rows, snapshot `2026-11-29`, **0 network calls**).

| Rank | Code | League | Season Calendar | OddsPapi ID (futureFix) | TOA `sport_key` (Docs) | Data Kind | OOS Seasons (`n`) | Bets (ML) | Mean CLV / Disp % | Median CLV | ROI % (`yield_p`) | `clv_p` | Brier / ECE | Est. Picks/Mo | Verdict |
| ---: | :--- | :--- | :--- | :---: | :--- | :--- | :--- | ---: | ---: | :---: | :---: | ---: | :---: | ---: | :--- |
| 1 | **POL** | Poland Ekstraklasa | Jul–May (winter brk) | `202` (`171`) | `soccer_poland_ekstraklasa` | Closing-only* | `2324–2627` (`1,080`) | 213 | +4.84%* | — | **+18.13%** (`0.036`) | 0.001* | `0.6275 / 0.0210` | 7.38 | **`SHADOW_CANDIDATE` (#1 Jan)** |
| 2 | **SWZ** | Switzerland Super League | Jul–May (winter brk) | `215` (`48`) | `soccer_switzerland_superleague` | Closing-only* | `2324–2627` (`788`) | 155 | +5.04%* | — | **+16.29%** (`0.084`) | 0.001* | `0.6116 / 0.0259` | 5.55 | **`SHADOW_CANDIDATE` (#2 Jan)** |
| 3 | **DNK** | Denmark Superliga | Jul–May (winter brk) | `39` (`42`) | `soccer_denmark_superliga` | Closing-only* | `2324–2627` (`679`) | 113 | +4.55%* | — | **+23.19%** (`0.087`) | 0.001* | `0.5988 / 0.0282` | 4.26 | **`SHADOW_CANDIDATE` (#3 Jan)** |
| 4 | **JPN** | Japan J1 League | **Aug–Jun** (2026–27 shift) | `196` (`230`) | `soccer_japan_j_league` | Closing-only* | `2023–2025` (`1,066`) | 325 | +5.38%* | — | **+12.39%** (`0.047`) | 0.001* | `0.6315 / 0.0193` | 13.54 | **`SHADOW_CANDIDATE` (#4 Feb)** |
| 5 | **AUT** | Austria Bundesliga | Jul–May (winter brk) | `45` (`54`) | `soccer_austria_bundesliga` | Closing-only* | `2324–2627` (`675`) | 166 | +4.74%* | — | +4.57% (`0.327`) | 0.001* | `0.6041 / 0.0314` | 6.37 | **`SHADOW_CANDIDATE` (#5 Jan)** |
| 6 | **BRA** | Brazil Serie A | Apr–Dec | `325` (`21`) | `soccer_brazil_campeonato` | Closing-only* | `2023–2026` (`1,520`) | 371 | +4.71%* | — | **+12.90%** (`0.042`) | 0.001* | `0.5902 / 0.0205` | 11.57 | **`SUMMER_2027_WAIT` (#1)** |
| 7 | **SWE** | Sweden Allsvenskan | Apr–Nov | `40` (`11`) | `soccer_sweden_allsvenskan` | Closing-only* | `2023–2026` (`962`) | 197 | +4.71%* | — | +11.28% (`0.174`) | 0.001* | `0.5929 / 0.0417` | 7.55 | **`SUMMER_2027_WAIT` (#2)** |
| 8 | **USA** | USA MLS | Feb–Nov | `242` (`16`) | `soccer_usa_mls` | Closing-only* | `2023–2026` (`2,120`) | 570 | +4.87%* | — | -0.08% (`0.496`) | 0.001* | `0.6143 / 0.0173` | 16.58 | **`SUMMER_2027_WAIT` (Auto-prune guard)** |
| 9 | **EC** | England National League | Aug–Apr | `173` (`337`) | Not indexed (verify via API) | **Open+Close** | `2324–2627` (`1,911`) | 147 | +1.13% | — | -0.71% (`0.505`) | 0.061 | `0.6116 / 0.0136` | 4.98 | **`NO_GO`** (AH: `42`, CLV `-0.19%`, ROI `+7.52%`) |
| 10 | **SC1** | Scotland Championship | Aug–May | `206` (`102`) | Not indexed (verify via API) | **Open+Close** | `2324–2627` (`629`) | 50 | +3.37% | — | -22.96% (`0.884`) | 0.013 | `0.6150 / 0.0310` | 1.65 | **`NO_GO`** (AH: `36`, CLV `+1.07%`, ROI `-0.64%`) |
| 11 | **FIN** | Finland Veikkausliiga | Apr–Oct | `41` (`0`) | `soccer_finland_veikkausliiga` | Closing-only* | `2023–2026` (`692`) | 87 | +4.36%* | — | -4.29% (`0.621`) | 0.001* | `0.5958 / 0.0310` | 3.34 | **`NO_GO`** (thin limits, negative ROI) |
| 12 | **NOR** | Norway Eliteserien | Mar–Nov | `20` (`25`) | `soccer_norway_eliteserien` | Closing-only* | `2023–2026` (`964`) | 150 | +4.90%* | — | -17.95% (`0.976`) | 0.001* | `0.5628 / 0.0286` | 5.33 | **`NO_GO`** (negative ROI, 95% CI `[-37.6%, -0.05%]`) |

\*Closing-only cross-book disparity (`MaxCH` vs `PSCH/BFECH`), not temporal open→close CLV. Note also `M2_Enhanced_DC_Elo_SharpClose` (bottom-up Elo-DC vs sharp close) recorded negative CLV (`-2.70%` to `-3.46%`) across all 10 `/new/` leagues, confirming SALMO must remain strictly `M4_TOPDOWN_SHARP` for Batch-3 Shadow.

**Recommended Top-5 Batch-3 `SHADOW` Slate (Jan/Feb 2027):** **`POL`, `SWZ`, `DNK`, `JPN`, `AUT`**.
*(Summer 2027 rotation: rotate in `BRA` and `SWE` as European winter leagues wind down in May 2027. `G1` and `SC0` stay in Batch 2 Shadow unchanged.)*

---

## 3. Combined 3-Batch (15-League) Football + Tennis Beta Quota Simulation

Calibrated directly against live **December 2026** `public.api_quota_ledger` telemetry (read-only snapshot `2026-12-20T06:19Z`: OddsPapi `88/250`, TOA football `151/500`, TOA `/scores/` avg `4.0 cr/day` ≈ `120–124 cr/mo` for 10L, Tennis `0/85`) and active Cloudflare Worker cron (`infra/cron-dispatcher/src/index.js`: Tue/Fri/Sat OddsPapi `full`, Wed/Thu/Sun TOA `ml-booster` capped at `max_calls=8`, daily `23:17 UTC` settle, daily `03:23 UTC` Tennis).

**Peak 31-day month = January 2027** (`4 MON, 4 TUE, 4 WED, 4 THU, 5 FRI, 5 SAT, 5 SUN` = 14 OP slots / 13 TOA slots). Limits: OddsPapi scanner `≤ 200/250` (80%), total `≤ 212/250` (85%, ≥15% reserve = 38); TOA scanner+tennis `≤ 400/500` (80%), total `≤ 425/500` (85%, ≥15% reserve = 75).

| Scenario | Period | OddsPapi (Scan + Settle) / 250 | OP 80% / 85% | TOA (Scan + Settle + Tennis) / 500 | TOA 85% | Free Tier Safe? |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 10L Baseline (3x OP radar + 3x TOA max8 + Tennis 85) | Jan 2027 (31d) | `144 + 6 = 150` (**60.0%**) | OK / OK | `96 + 124 + 85 = 305` (**61.0%**) | OK | **PASS** |
| 10L Baseline (3x OP radar + 3x TOA max8 + Tennis 85) | Avg 30d | `129 + 6 = 135` (**53.9%**) | OK / OK | `94 + 120 + 85 = 299` (**59.9%**) | OK | **PASS** |
| 15L 3x/wk OP (NO radar, 18 req/scan) + 3x TOA + Tennis 85 | Jan 2027 (31d) | `252 + 8 = 260` (**104.0%**) | NO / NO | `104 + 165 + 85 = 354` (**70.8%**) | OK | **OVER** |
| 15L 3x/wk OP (Radar: Tue 1b, Fri/Sat 3b) + 3x TOA max8 + Tennis 85 | Jan 2027 (31d) | `204 + 8 = 212` (**84.8%**) | **NO** / OK | `96 + 165 + 85 = 346` (**69.2%**) | OK | **OVER (80% scan)** |
| **15L 2x/wk OP (Fri+Sat 3b = 18r) + 3x TOA max8 + Tennis 85** | **Jan 2027 (31d)** | **`180 + 8 = 188` (75.2%)** | **OK / OK** | **`96 + 165 + 85 = 346` (69.2%)** | **OK** | **PASS (24.8% OP / 30.8% TOA left)** |
| **15L 2x/wk OP (Fri+Sat 3b = 18r) + 2x TOA max8 + Tennis 85** | **Avg 30d** | **`154 + 8 = 162` (65.0%)** | **OK / OK** | **`69 + 145 + 85 = 299` (59.7%)** | **OK** | **PASS (35.0% OP / 40.3% TOA left)** |
| 15L 3x/wk OP (Radar: Tue 1b, Fri 3b, Sat 2b) + 3x TOA max8 + Tennis 85 | Jan 2027 (31d) | `174 + 8 = 182` (**72.8%**) | OK / OK | `96 + 150 + 85 = 331` (**66.2%**) | OK | **PASS** |

*Activation Prerequisite (do NOT execute in Phase 10.7):* Moving to 3 batches (`18 req/scan`) requires raising the current Free-Tier per-run OddsPapi cap (`12 → 18` in `pipelines/scanner/providers.py` and `--max-calls` cap in `run_7day_scan.py`), switching scheduled OddsPapi `full` from 3x/wk to 2x/wk (Fri+Sat) — OR upgrading to Paid Stage #1 (`$19/mo` OddsPapi Pro 10k req) per Phase 9H.

---

## 4. Tennis Beta (Jan 2027 Australian Swing) Readiness Audit & Hardening

1. **Scheduler & History (`salmo-tennis-beta.yml` + Cloudflare Worker):**
   - `EXTERNAL_CRON_ACTIVE = true`, `SALMO_FORWARD_ENABLED = true`.
   - Cloudflare Worker (`infra/cron-dispatcher/src/index.js`) maps `23 3 * * *` (10:23 WIB) → `workflow_dispatch` (`external_cron: 'true', mode: 'both', dry_run: 'false'`).
   - Verified `gh run list`: Dec 18 (`50216799239`), Dec 19 (`50437303401`), and Dec 20 (`50575337648`) all ran at `03:23:35Z` and succeeded; native GitHub `schedule` runs cleanly `skipped`.
   - Latest run JSON (`2026-12-20T03:23:54Z`): `oddspapi_requests=0`, `credits_spent=0`, `reported_remaining=357`, `football_ledger_used=143`, `tennis_monthly_used=0`, `allowed_calls=4`, `status="no_active_tournaments"`.
2. **CRITICAL BUG FOUND & FIXED — `sport_key` Filter (`pipelines/tennis/run_daily_tennis.py`):**
   - Previous regex `^tennis_(atp|wta)_[a-z0-9_]+_singles$` strictly required `_singles`.
   - Official The Odds API documentation shows **only Australian Open** uses `_singles` (`tennis_atp_aus_open_singles`, `tennis_wta_aus_open_singles`), while **French Open, Wimbledon, US Open, Qatar Open, Dubai, Indian Wells, Miami, Monte Carlo, Madrid, Italian Open, and Cincinnati all omit `_singles`** (e.g., `tennis_atp_qatar_open`, `tennis_wta_qatar_open`, `tennis_atp_dubai`, `tennis_wta_dubai`, `tennis_atp_french_open`, `tennis_wta_wimbledon`, `tennis_wta_us_open`). Leaving the old regex would have caused silent 0 picks from February to November 2027.
   - **Minimal fix applied:** Updated `TENNIS_SPORT_KEY_RE` to `^tennis_(atp|wta)_[a-z0-9_]+$` paired with `is_supported_tennis_sport()` explicit blocklist (`EXCLUDED_TENNIS_TOKENS` + `EXCLUDED_TENNIS_TITLE_RE`) rejecting `doubles`, `mixed`, `challenger`, `itf`, `futures`, `exhibition`, `qualifying`, `qualifier(s)`, `junior(s)`, `wheelchair`, `utr` in `sport_key`, `title`, or `description`. Added regression test in `pipelines/tennis/tests/test_daily_tennis_runner.py`.
3. **SUBTLE BUG FOUND & FIXED — Out-of-Order `last_match_retired` Overwrite (`apply_organic_elo_update`):**
   - Wrapped `last_match_retired` update in `CASE WHEN last_match_at IS NULL OR EXCLUDED.last_match_at >= last_match_at THEN EXCLUDED.last_match_retired ELSE last_match_retired END` so delayed settlement of an older match cannot overwrite a newer match's retirement flag.
4. **Elo Freshness, Default Model, Guards & Settlement Limitation:**
   - Offline Phase 9A backtest (`salmo_tennis_beta_v1_backtest.json`) covers `2019–2025` only (no 2026 matches); `tennis-data.co.uk/2026/2026.xlsx` and `2026w/2026.xlsx` returned HTTP `404` on `2026-12-20`.
   - Production `public.salmo_tennis_player_ratings` is **intentionally organic** (`0` rows, zero non-commercial Sackmann CSV imports), relying on Cold-Start Guard (`COLD_START_MIN_MATCHES=5`, `WARMING_UP` skips `|p_elo - p_sharp| <= 0.12` while enforcing Pinnacle 2-Way Power De-Vig + EV `2.5%–12.0%` + Odds `1.45–3.50` + `ONE_SET_COMPLETED` book allowlist) and `Plain Overall Elo` (`blend=False`, `rust_points=0.0`, `convert_bo5=False`).
   - **Documented TOA `/scores` Limitation:** The Odds API `/scores` does not reliably expose explicit `RET`/`W/O` flags or set-by-set breakdowns for tennis. `parse_the_odds_api_tennis_score()` fails closed on missing/tied/non-integer scores, keeping settlement conservative.
5. **Residual-Quota Guard, Dry-Run, DB RLS & Live Web Check:**
   - `FOOTBALL_RESERVE_CREDITS=125`, `TENNIS_MONTHLY_CREDIT_CAP=85`, `MAX_TOURNAMENTS_PER_DAY=4`, `0` OddsPapi requests — compatible with live football schedule (`151/500` used by football on `2026-12-20`, leaving `349` remaining).
   - Local dry-run `python pipelines/tennis/run_daily_tennis.py --mode both --dry-run`: exit `0`, `0` paid credits, `0` DB writes.
   - Read-only Supabase snapshot (`2026-12-20`):
     - `public.salmo_tennis_picks_ledger`: `0` rows, `rls_enabled=true`.
     - `public.salmo_tennis_player_ratings`: `0` rows, `rls_enabled=true`.
     - `public.salmo_tennis_quota_ledger`: `5` rows (all `/sports` 0-credit), `rls_enabled=true`.
     - `public.salmo_picks_ledger`: `85` rows, `rls_enabled=true` (isolated & untouched).
   - Live HTTPS checks: `https://salmo.dev/en/tennis` → `200 OK` (`85,772 B`), `/en/tennis/ledger` → `200 OK` (`86,376 B`), `/en/ledger` → `200 OK` (`510,348 B`), `/en/picks` → `200 OK` (`156,447 B`).
