# Phase 12C — Summer Leagues Independent Walk-Forward Readiness (`BRA, USA, SWE, NOR`)

- **Generated (UTC):** `2026-12-29T17:19:10.525147+00:00`
- **Data Source:** `supabase_read_only` (`transaction_read_only=on`, `$0.00` API spend, `blended=false`)
- **Tournaments Cache:** `LOADED (2020 tournaments)`
- **Closing-Only Limitation:** Football-Data `/new/{BRA,USA,SWE,NOR}.csv` provides **closing 1X2 odds only** (`0` opening odds, `0` Asian Handicap, `0` O/U 2.5). Earlier Phase 5/6 proxy ROI figures below cannot be treated as live executable edge without forward OddsPapi CLV verification.
- **Registry Safety:** `league_registry.py` and scheduled scanner workflows remain **unchanged**. `BRA, USA, SWE, NOR` remain outside `DEFAULT_BACKFILL_LEAGUES`.

## 1. Independent Walk-Forward Calibration (`2023–2026`, `blended: false`)

| League | Archive n (Span) | OOS n | `gamma` (mean ± std) | `rho` (mean ± std) | `xi` / `w_elo` | Prod `fit_live` `(rho, lam3)` | Indep LL (matched n) | EPL-Transfer LL | ΔLL (Indep − Transfer, 95% CI) | Brier | ECE (10b) | vs PIN ΔLL (`n`, `%`) | vs BFE ΔLL (`n`, `%`) |
|---|---:|---:|---|---|---|---:|---:|---:|---|---:|---:|---|---|
| **BRA** | 2280 (`2021-05-29 → 2026-12-03`) | 1520 | 0.3311 ± 0.0377 | 0.0003 ± 0.0306 | `0.0030` / `0.50` | `(-0.0242, 0.0000)` | 1.01824 (`1342`) | 1.02210 | -0.00386 `[-0.00724, -0.00034]` | 0.6116 | 0.0171 | +0.03073 (`1096`, `72.1%`) | +0.03268 (`965`, `63.5%`) |
| **USA** | 3082 (`2021-04-17 → 2026-12-19`) | 2121 | 0.3150 ± 0.0724 | -0.0814 ± 0.0351 | `0.0030` / `0.50` | `(0.0050, 0.0451)` | 1.04579 (`1776`) | 1.04808 | -0.00229 `[-0.00597, +0.00115]` | 0.6290 | 0.0169 | +0.01942 (`1568`, `73.9%`) | +0.01992 (`1225`, `57.8%`) |
| **SWE** | 1446 (`2021-04-10 → 2026-11-29`) | 962 | 0.2285 ± 0.0273 | -0.0006 ± 0.0326 | `0.0005` / `0.50` | `(0.0159, 0.0000)` | 1.02706 (`794`) | 1.02448 | +0.00257 `[-0.00003, +0.00511]` | 0.6116 | 0.0131 | +0.02311 (`706`, `73.4%`) | +0.02062 (`584`, `60.7%`) |
| **NOR** | 1447 (`2021-05-09 → 2026-12-13`) | 964 | 0.2696 ± 0.0275 | -0.0081 ± 0.0319 | `0.0005` / `0.50` | `(0.0134, 0.0000)` | 0.98662 (`802`) | 0.98801 | -0.00139 `[-0.00499, +0.00226]` | 0.5861 | 0.0192 | +0.03168 (`690`, `71.6%`) | +0.04625 (`588`, `61.0%`) |

## 2. Provider Readiness, Alias Gaps & Honest Phase 5/6 Comparison

| League | OddsPapi ID (Cache) | The Odds API `sport_key` | Active Aliases (`FD / OP / TOA`) | Phase 5/6 Closing-Only Proxy ROI (p-val) | Prior Verdict | Phase 12C Rec |
|---|---|---|---|---|---|---|
| **BRA** | `325` (`OK`) | `soccer_brazil_campeonato` (`UNVERIFIED_LOCAL`) | `100% / 0% / 0%` | +12.90% (n=371, p=0.0420) | `SHADOW_CANDIDATE_POST_150` | **`RESEARCH`** |
| **USA** | `242` (`OK`) | `soccer_usa_mls` (`UNVERIFIED_LOCAL`) | `100% / 0% / 0%` | -0.08% (n=570, p=0.4955) | `NO-GO` | **`DEFER`** |
| **SWE** | `40` (`OK`) | `UNKNOWN` | `100% / 0% / 0%` | +11.28% (n=197, p=0.1738) | `SHADOW_CANDIDATE_POST_150` | **`RESEARCH`** |
| **NOR** | `20` (`OK`) | `UNKNOWN` | `100% / 0% / 0%` | -17.40% (n=149, p=0.9550) | `NO-GO` | **`DEFER`** |

## 3. Readiness Decisions & Prerequisites Before Any `SHADOW` Onboarding

- **BRA** → **`RESEARCH`**: Archive & independent DC+Elo calibration ready (potential May–Aug SHADOW_CANDIDATE AFTER provider alias seeding & live /v4/sports verification).
  - Prerequisites: Closing-only archive (0 opening odds, 0 AH, 0 O/U 2.5); oddspapi alias coverage 0.0% < 80%; the_odds_api alias coverage 0.0% < 80%; the_odds_api sport_key UNVERIFIED_LOCAL.
- **USA** → **`DEFER`**: Negative prior closing-only proxy ROI; keep in RESEARCH/DEFER until live forward evidence warrants revisiting.
  - Prerequisites: Closing-only archive (0 opening odds, 0 AH, 0 O/U 2.5); oddspapi alias coverage 0.0% < 80%; the_odds_api alias coverage 0.0% < 80%; the_odds_api sport_key UNVERIFIED_LOCAL.
- **SWE** → **`RESEARCH`**: Archive & independent DC+Elo calibration ready (potential May–Aug SHADOW_CANDIDATE AFTER provider alias seeding & live /v4/sports verification).
  - Prerequisites: Closing-only archive (0 opening odds, 0 AH, 0 O/U 2.5); oddspapi alias coverage 0.0% < 80%; the_odds_api alias coverage 0.0% < 80%; the_odds_api sport_key UNKNOWN.
- **NOR** → **`DEFER`**: Negative prior closing-only proxy ROI; keep in RESEARCH/DEFER until live forward evidence warrants revisiting.
  - Prerequisites: Closing-only archive (0 opening odds, 0 AH, 0 O/U 2.5); oddspapi alias coverage 0.0% < 80%; the_odds_api alias coverage 0.0% < 80%; the_odds_api sport_key UNKNOWN.

## 4. Per-Fold Parameter Stability (`2023–2026` + `E0` Reference)

| League | Fold | Refit Cutoffs | `gamma` | `rho` | `mu0` | Avg Goals |
|---|---|---:|---:|---:|---:|---:|
| BRA | 2023 | 8 | 0.3394 | -0.0034 | -0.0615 | 2.403 |
| BRA | 2024 | 8 | 0.2930 | 0.0187 | 0.0089 | 2.440 |
| BRA | 2025 | 9 | 0.3389 | -0.0064 | -0.0204 | 2.430 |
| BRA | 2026 | 11 | 0.3592 | -0.0111 | 0.0156 | 2.573 |
| USA | 2023 | 10 | 0.4131 | -0.0913 | 0.1013 | 2.830 |
| USA | 2024 | 10 | 0.3376 | -0.1214 | 0.1817 | 2.942 |
| USA | 2025 | 10 | 0.2482 | -0.0737 | 0.2466 | 2.988 |
| USA | 2026 | 11 | 0.2551 | -0.0329 | 0.2846 | 3.127 |
| SWE | 2023 | 8 | 0.2620 | -0.0417 | 0.1056 | 2.719 |
| SWE | 2024 | 8 | 0.2398 | 0.0255 | 0.1322 | 2.785 |
| SWE | 2025 | 8 | 0.2127 | 0.0217 | 0.1377 | 2.767 |
| SWE | 2026 | 7 | 0.1954 | -0.0058 | 0.1827 | 2.814 |
| NOR | 2023 | 9 | 0.3098 | -0.0521 | 0.2243 | 3.132 |
| NOR | 2024 | 9 | 0.2540 | 0.0010 | 0.2234 | 3.086 |
| NOR | 2025 | 9 | 0.2434 | 0.0162 | 0.2025 | 3.048 |
| NOR | 2026 | 10 | 0.2683 | 0.0095 | 0.2121 | 3.093 |
