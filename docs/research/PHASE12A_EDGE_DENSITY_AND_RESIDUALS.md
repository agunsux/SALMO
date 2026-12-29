# Phase 12A — Phase 11K Shadow Audit, Market-Specific KPI & Archive-Only Residual Intelligence

- **Generated (UTC):** `2026-12-29T16:35:44.054791+00:00`
- **Data Source:** `supabase_read_only` (`transaction_read_only=on`, `$0.00` API spend, `blended=false`)
- **Zero Overfitting Guarantee:** Residual intelligence is computed **strictly** on historical OOS archive data (`phase12a_oos_predictions.csv.gz`), never on `public.salmo_picks_ledger`.

## 1. Phase 11K Passive Shadow Harvest Audit

- **`public.salmo_shadow_matrix_signals` (`phase11k_v1`):** `n_total = 0` (all versions: `0`), `unique_fixtures = 0`, `n_settled = 0`, `unique_fixtures_settled = 0`, distance to gate (`n >= 100`): **`100`**.
- **Breakdown by `pricing_type`:** `{'DIRECT_SHARP': 0, 'EQUIVALENCE': 0, 'MATRIX_DERIVED': 0}`
- **Breakdown by `market`:** `{'AH': 0, 'OU': 0, 'BTTS': 0}` · **Outliers:** `{}`
- **Status Note:** Table currently has `0` rows (no full Oddspapi scan with active Phase 11K logger has emitted qualifying matrix signals yet). `settle_and_report_shadow_matrix.py --report-only` logic executed cleanly with 0 errors.

### Telemetry Pipeline (`public.salmo_shadow_ev_candidates`: `6122` rows)

| Market | `sharp_source` | Public League | Rows | Unique Fixtures | Date Span (UTC) |
|---|---|---|---:|---:|---|
| AH | `NULL` | `True` | 1134 | 63 | 2026-12-26 22:48 → 2026-12-26 22:48 |
| AH | `NULL` | `False` | 90 | 5 | 2026-12-26 22:48 → 2026-12-26 22:48 |
| AH | `pinnacle` | `True` | 1178 | 66 | 2026-12-28 08:47 → 2026-12-28 08:47 |
| AH | `pinnacle` | `False` | 108 | 6 | 2026-12-28 08:47 → 2026-12-28 08:47 |
| BTTS | `NULL` | `True` | 98 | 49 | 2026-12-26 22:48 → 2026-12-26 22:48 |
| BTTS | `NULL` | `False` | 2 | 1 | 2026-12-26 22:48 → 2026-12-26 22:48 |
| BTTS | `pinnacle` | `True` | 118 | 59 | 2026-12-28 08:47 → 2026-12-28 08:47 |
| BTTS | `pinnacle` | `False` | 12 | 6 | 2026-12-28 08:47 → 2026-12-28 08:47 |
| ML | `NULL` | `True` | 357 | 119 | 2026-12-24 09:19 → 2026-12-26 22:48 |
| ML | `NULL` | `False` | 33 | 11 | 2026-12-24 09:19 → 2026-12-26 22:48 |
| ML | `pinnacle` | `True` | 489 | 124 | 2026-12-27 09:19 → 2026-12-29 09:19 |
| ML | `pinnacle` | `False` | 39 | 13 | 2026-12-27 09:19 → 2026-12-29 09:19 |
| OU | `NULL` | `True` | 1104 | 63 | 2026-12-26 22:48 → 2026-12-26 22:48 |
| OU | `NULL` | `False` | 76 | 5 | 2026-12-26 22:48 → 2026-12-26 22:48 |
| OU | `pinnacle` | `True` | 1184 | 66 | 2026-12-28 08:47 → 2026-12-28 08:47 |
| OU | `pinnacle` | `False` | 100 | 6 | 2026-12-28 08:47 → 2026-12-28 08:47 |

## 2. Market-Specific KPI Breakdown (Live Public Ledger, `blended: false`)

- **Total Reconciliation:** `109` total rows = `82` published settled (`79` active 8-league public + `3` excluded non-public/legacy: `{'SP1/OU/None/STANDARD_VALUE': 1, 'SP1/AH/None/STANDARD_VALUE': 1, 'SP1/ML/None/STANDARD_VALUE': 1}`) + `9` published pending + `11` unpublished/shadow settled + `7` unpublished/shadow pending (`salmo_pick_clv_evidence` BFE rows = `50`).

| Market | Settled | Pending | W/HW/P/HL/L | Win Rate (Eff%) | Net Units | ROI % (95% CI) | Max DD (U) | PIN CLV % (n/N, 95% CI) | BFE CLV % (n/N, 95% CI) | Brier (n) | Sample Power |
|---|---:|---:|---|---:|---:|---|---:|---|---|---|---|
| **ML** | 67 | 9 | 26/0/0/0/41 | 38.8% | +17.09 | +25.51% `[-12.58, +64.79]` | 7.00 | +4.07% (16/67, `[0.7178, 7.5131]`) | +2.59% (50/67, `[0.3234, 4.8241]`) | 0.2450 (67) | `ADEQUATE_PILOT` |
| **AH** | 8 | 0 | 3/1/1/2/1 | 50.0% | +0.21 | +2.62% `[-37.50, +41.88]` | 2.00 | +2.58% (8/8, `[-2.6279, 8.1069]`) | N/A (0/8) | 0.1421 (7) | `INSUFFICIENT_SAMPLE` |
| **OU** | 4 | 0 | 3/0/0/0/1 | 75.0% | +1.63 | +40.75% `[-52.50, +103.00]` | 1.00 | +4.23% (4/4, `[0.7445, 7.7222]`) | N/A (0/4) | 0.2134 (4) | `INSUFFICIENT_SAMPLE` |
| **TOTAL_PUBLIC** | 79 | 9 | 32/1/1/2/43 | 41.7% | +18.93 | +23.96% `[-9.00, +59.41]` | 7.00 | +3.66% (28/79, `[1.1274, 6.2722]`) | +2.59% (50/79, `[0.3234, 4.8241]`) | 0.2342 (78) | `ADEQUATE_PILOT` |

- **Interpretation:** `ML` (`n=67`) carries the active public ledger. `AH` (`n=8`) and legacy `OU` (`n=4`) are strictly flagged `INSUFFICIENT_SAMPLE` — too small for live inference or promotion decisions.

## 3. Archive-Only Residual Intelligence (Historical OOS, Benjamini-Hochberg FDR `alpha=0.05`)

### Pinnacle Closing OOS (`2324–2526`, 8 Public Leagues) — Tested Buckets: `17` (`PASS_FDR`: actual=`6`, market_gap=`12`)

| Dimension | Bucket | n_obs (matches) | `actual − model` (95% CI) | raw p | BH q | Actual FDR | `market − model` (95% CI) | raw p | BH q | Market Gap FDR |
|---|---|---:|---|---:|---:|---|---|---:|---:|---|
| odds_bucket | <1.60 | 1260 (1260) | +0.1011 `[+0.0746, +0.1261]` | 0 | 0 | **PASS_FDR** | +0.0874 `[+0.0835, +0.0912]` | 0 | 0 | **PASS_FDR** |
| odds_bucket | 1.60-2.00 | 2258 (2258) | +0.0614 `[+0.0409, +0.0831]` | 1e-08 | 0 | **PASS_FDR** | +0.0525 `[+0.0495, +0.0556]` | 0 | 0 | **PASS_FDR** |
| odds_bucket | 2.00-2.80 | 4666 (4558) | +0.0149 `[+0.0008, +0.0289]` | 0.03775 | 0.09168 | **NOISE_AFTER_FDR** | +0.0115 `[+0.0095, +0.0135]` | 0 | 0 | **PASS_FDR** |
| odds_bucket | 2.80-4.00 | 9860 (5856) | -0.0015 `[-0.0086, +0.0061]` | 0.6933 | 0.7367 | **NOISE_AFTER_FDR** | -0.0027 `[-0.0036, -0.0019]` | 1e-08 | 0 | **PASS_FDR** |
| odds_bucket | >4.00 | 6889 (4456) | -0.0466 `[-0.0547, -0.0386]` | 0 | 0 | **PASS_FDR** | -0.0371 `[-0.0383, -0.0358]` | 0 | 0 | **PASS_FDR** |
| side | Home Favorite | 5717 (5717) | +0.0280 `[+0.0151, +0.0407]` | 1.646e-05 | 4.7e-05 | **PASS_FDR** | +0.0282 `[+0.0262, +0.0302]` | 0 | 0 | **PASS_FDR** |
| side | Away Favorite | 2594 (2594) | +0.0658 `[+0.0483, +0.0841]` | 0 | 0 | **PASS_FDR** | +0.0459 `[+0.0430, +0.0488]` | 0 | 0 | **PASS_FDR** |
| side | Draw | 8311 (8311) | +0.0066 `[-0.0031, +0.0160]` | 0.1663 | 0.2827 | **NOISE_AFTER_FDR** | +0.0015 `[+0.0008, +0.0021]` | 2.86e-06 | 5e-06 | **PASS_FDR** |
| side | Underdog | 8311 (8311) | -0.0464 `[-0.0547, -0.0372]` | 0 | 0 | **PASS_FDR** | -0.0353 `[-0.0366, -0.0340]` | 0 | 0 | **PASS_FDR** |
| league_home_win | E0 | 970 (970) | -0.0083 `[-0.0340, +0.0176]` | 0.5454 | 0.6181 | **NOISE_AFTER_FDR** | +0.0023 `[-0.0026, +0.0072]` | 0.3673 | 0.4163 | **NOISE_AFTER_FDR** |
| league_home_win | E1 | 1375 (1375) | +0.0146 `[-0.0100, +0.0394]` | 0.2518 | 0.3567 | **NOISE_AFTER_FDR** | -0.0019 `[-0.0061, +0.0026]` | 0.4147 | 0.4406 | **NOISE_AFTER_FDR** |
| league_home_win | E2 | 1269 (1269) | +0.0088 `[-0.0164, +0.0362]` | 0.5308 | 0.6181 | **NOISE_AFTER_FDR** | +0.0038 `[-0.0011, +0.0087]` | 0.1263 | 0.1533 | **NOISE_AFTER_FDR** |
| league_home_win | E3 | 1271 (1271) | +0.0036 `[-0.0229, +0.0310]` | 0.7949 | 0.7949 | **NOISE_AFTER_FDR** | +0.0006 `[-0.0043, +0.0055]` | 0.812 | 0.812 | **NOISE_AFTER_FDR** |
| league_home_win | I1 | 958 (958) | -0.0180 `[-0.0462, +0.0096]` | 0.2144 | 0.3313 | **NOISE_AFTER_FDR** | +0.0072 `[+0.0029, +0.0115]` | 0.001097 | 0.001695 | **PASS_FDR** |
| league_home_win | I2 | 850 (850) | -0.0236 `[-0.0546, +0.0088]` | 0.1562 | 0.2827 | **NOISE_AFTER_FDR** | +0.0067 `[+0.0017, +0.0121]` | 0.01101 | 0.0156 | **PASS_FDR** |
| league_home_win | D1 | 761 (761) | -0.0306 `[-0.0616, -0.0006]` | 0.06236 | 0.1325 | **NOISE_AFTER_FDR** | +0.0058 `[+0.0000, +0.0116]` | 0.05606 | 0.07331 | **NOISE_AFTER_FDR** |
| league_home_win | T1 | 857 (857) | +0.0129 `[-0.0166, +0.0427]` | 0.4052 | 0.5299 | **NOISE_AFTER_FDR** | +0.0116 `[+0.0056, +0.0177]` | 0.0001862 | 0.000316 | **PASS_FDR** |

### Betfair Exchange Closing OOS (`2425–2627`, 8 Public Leagues) — Tested Buckets: `17` (`PASS_FDR`: actual=`7`, market_gap=`13`)

| Dimension | Bucket | n_obs (matches) | `actual − model` (95% CI) | raw p | BH q | Actual FDR | `market − model` (95% CI) | raw p | BH q | Market Gap FDR |
|---|---|---:|---|---:|---:|---|---|---:|---:|---|
| odds_bucket | <1.60 | 1181 (1181) | +0.0971 `[+0.0719, +0.1236]` | 0 | 0 | **PASS_FDR** | +0.0905 `[+0.0865, +0.0945]` | 0 | 0 | **PASS_FDR** |
| odds_bucket | 1.60-2.00 | 2140 (2140) | +0.0511 `[+0.0294, +0.0718]` | 2.79e-06 | 8e-06 | **PASS_FDR** | +0.0566 `[+0.0535, +0.0596]` | 0 | 0 | **PASS_FDR** |
| odds_bucket | 2.00-2.80 | 4548 (4447) | +0.0260 `[+0.0118, +0.0403]` | 0.0003435 | 0.000834 | **PASS_FDR** | +0.0135 `[+0.0115, +0.0155]` | 0 | 0 | **PASS_FDR** |
| odds_bucket | 2.80-4.00 | 9662 (5763) | -0.0073 `[-0.0150, -0.0000]` | 0.05396 | 0.1147 | **NOISE_AFTER_FDR** | -0.0034 `[-0.0043, -0.0026]` | 0 | 0 | **PASS_FDR** |
| odds_bucket | >4.00 | 6430 (4214) | -0.0422 `[-0.0504, -0.0331]` | 0 | 0 | **PASS_FDR** | -0.0399 `[-0.0412, -0.0386]` | 0 | 0 | **PASS_FDR** |
| side | Home Favorite | 5440 (5440) | +0.0326 `[+0.0201, +0.0455]` | 4.4e-07 | 1e-06 | **PASS_FDR** | +0.0294 `[+0.0275, +0.0314]` | 0 | 0 | **PASS_FDR** |
| side | Away Favorite | 2547 (2547) | +0.0612 `[+0.0420, +0.0819]` | 0 | 0 | **PASS_FDR** | +0.0500 `[+0.0471, +0.0526]` | 0 | 0 | **PASS_FDR** |
| side | Draw | 7987 (7987) | +0.0082 `[-0.0014, +0.0184]` | 0.09029 | 0.1705 | **NOISE_AFTER_FDR** | +0.0018 `[+0.0012, +0.0025]` | 5e-08 | 0 | **PASS_FDR** |
| side | Underdog | 7987 (7987) | -0.0500 `[-0.0590, -0.0414]` | 0 | 0 | **PASS_FDR** | -0.0378 `[-0.0391, -0.0365]` | 0 | 0 | **PASS_FDR** |
| league_home_win | E0 | 878 (878) | -0.0200 `[-0.0490, +0.0111]` | 0.1807 | 0.3073 | **NOISE_AFTER_FDR** | +0.0073 `[+0.0023, +0.0123]` | 0.00557 | 0.007891 | **PASS_FDR** |
| league_home_win | E1 | 1308 (1308) | -0.0028 `[-0.0301, +0.0235]` | 0.8354 | 0.8995 | **NOISE_AFTER_FDR** | -0.0030 `[-0.0076, +0.0017]` | 0.2048 | 0.2321 | **NOISE_AFTER_FDR** |
| league_home_win | E2 | 1275 (1275) | +0.0084 `[-0.0191, +0.0347]` | 0.5311 | 0.6945 | **NOISE_AFTER_FDR** | -0.0010 `[-0.0058, +0.0044]` | 0.6985 | 0.6985 | **NOISE_AFTER_FDR** |
| league_home_win | E3 | 1291 (1291) | +0.0001 `[-0.0251, +0.0263]` | 0.9926 | 0.9926 | **NOISE_AFTER_FDR** | -0.0023 `[-0.0072, +0.0025]` | 0.3425 | 0.3639 | **NOISE_AFTER_FDR** |
| league_home_win | I1 | 879 (879) | -0.0030 `[-0.0333, +0.0268]` | 0.8466 | 0.8995 | **NOISE_AFTER_FDR** | +0.0069 `[+0.0020, +0.0114]` | 0.004654 | 0.007193 | **PASS_FDR** |
| league_home_win | I2 | 899 (899) | +0.0054 `[-0.0257, +0.0377]` | 0.7345 | 0.8919 | **NOISE_AFTER_FDR** | +0.0035 `[-0.0015, +0.0086]` | 0.1641 | 0.1992 | **NOISE_AFTER_FDR** |
| league_home_win | D1 | 702 (702) | -0.0187 `[-0.0510, +0.0145]` | 0.2769 | 0.3923 | **NOISE_AFTER_FDR** | +0.0073 `[+0.0019, +0.0129]` | 0.01045 | 0.01366 | **PASS_FDR** |
| league_home_win | T1 | 755 (755) | +0.0191 `[-0.0167, +0.0497]` | 0.2531 | 0.3911 | **NOISE_AFTER_FDR** | +0.0134 `[+0.0069, +0.0197]` | 1.994e-05 | 3.4e-05 | **PASS_FDR** |

### Paired `PIN` vs `BFE` Closing Divergence (`n_matches = 4828`)

| Outcome | Mean `(PIN − BFE)` (pp) | 95% CI (pp) | MAE (pp) |
|---|---:|---|---:|
| **H** | +0.0520 | `[0.0195, 0.0818]` | 0.7115 |
| **D** | -0.1825 | `[-0.2003, -0.1649]` | 0.4909 |
| **A** | +0.1306 | `[0.1021, 0.1599]` | 0.6695 |
