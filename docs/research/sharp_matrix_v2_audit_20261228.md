# Phase 11J — Sharp Matrix v2 Offline LOMO & Realism Audit (2026-12-28)

**Auto-Gate Verdict:** **`BRANCH_B_STICK_TO_ML`** (SKIP matrix rollout; 0 DB migrations; 0 edits to `fair_price_telemetry.py`, `run_7day_scan.py`, or any public ledger path).

**Production Posture:** Public ledger `public.salmo_picks_ledger` remains **100% Stick to ML (1X2) + existing gated AH**. O/U 2.5 and BTTS remain strictly excluded from publication.

---

## 1. Executive Summary

An objective, read-only (`0` paid API credits) Leave-One-Market-Out (LOMO) and execution-realism audit of **Sharp-Implied Clamped Dixon-Coles Matrix v2** (`pipelines/scanner/sharp_matrix_v2.py`) was executed via `scripts/research/audit_sharp_matrix_v2.py` across all `public.salmo_shadow_ev_candidates` observations since `2026-12-26T00:00:00Z` (`2,864` rows; `120` fixture snapshots; `68` multi-market OddsPapi fixtures from Panen #1 + `52` post-11G `the-odds-api` ML fixtures from 27 Dec), plus a zero-credit cross-check against `250` historical genuine Pinnacle closing lines in `archive.matches_canonical` (seasons `2526`–`2627`).

Both Cabang B rejection triggers fired unambiguously:

| Auto-Gate Criterion | Gate Threshold | Observed Value | Verdict |
|---|---:|---:|---|
| LOMO `AH` MAE (`ML + OU -> AH`, 612 lines / 68 fixtures) | `<= 1.20 pp` | **`1.1536 pp`** (`I1: 1.2720`, `I2: 1.5045`) | Borderline Pass (fails on `I1`, `I2`) |
| LOMO `OU` MAE (`ML + AH -> OU`, 590 lines / 68 fixtures) | `<= 1.20 pp` | **`6.0193 pp`** (`OU 2.5: 6.4125 pp`; bias `-5.9811 pp`) | **FAIL (5.0x threshold)** |
| LOMO `BTTS` MAE (`ML + OU + AH -> BTTS`, 50 fixtures) | `<= 1.20 pp` | **`1.2348 pp`** (systematic bias `-1.1608 pp`) | **FAIL** |
| Clean Signals — Strict `sharp_source == 'pinnacle'` | `> 0` | **`0`** (`0` EQUIV, `0` DIRECT, `0` MATRIX) | **FAIL (0 clean signals)** |
| Clean Derived Signals — Sensitivity (incl. legacy Panen #1) | `> 0` derived | **`0` `EQUIVALENCE`**, **`0` `MATRIX_DERIVED`** (`10` legacy `DIRECT_SHARP` with NULL `sharp_source`/`best_bookmaker`) | **FAIL (0 matrix-derived/equiv signals)** |

**Decision:** Do **NOT** create a shadow matrix table or hook `sharp_matrix_v2` into `fair_price_telemetry.py` or `run_7day_scan.py`. Keep only the reusable pricing module, reproducible read-only audit script, unit tests, and this research report.

---

## 2. Dataset Inventory (`observed_at >= 2026-12-26T00:00:00Z`)

| Scan Timestamp (UTC) | Provider | Fixtures | Rows | Markets Covered | `sharp_source` | `best_bookmaker` | `lam_home` / `lam_away` |
|---|---|---:|---:|---|---|---|---|
| `2026-12-26 22:48:59Z` (Panen #1, pre-11G/11H) | `oddspapi` | 68 | 2,708 | `ML` (204), `AH` (1,224; 27 lines `-3.25..+3.25`), `OU` (1,180; 16 lines `0.5..4.5`), `BTTS` (100; 50 fx) | `NULL` (pre-11G) | `NULL` (pre-11G/11H) | `NULL` (pre-11G) |
| `2026-12-27 09:19:11Z` (post-11G) | `the-odds-api` | 52 | 156 | `ML` (156) | `'pinnacle'` (156/156) | Populated (156/156) | Populated (138/156 = 46 fx) |
| **Total** | **Both** | **120 snapshots** | **2,864** | **E0, E1, E2, E3, I1, I2, SC0** | — | — | 45 matched Panen #1 <-> TOA |

---

## 3. Leave-One-Market-Out (LOMO) Accuracy Audit

All fits used the clamped `13x13` (`MAX_GOALS = 12`) Dixon-Coles matrix with calibrated league priors (`E0: -0.0687`, `E1: -0.0465`, `I1: -0.0142`, `I2: -0.0823`, `SC0: +0.0011`, fallback `-0.05`) and strictly excluded `BTTS` from every fit.

### 3.1 Headline LOMO Metrics (Percentage Points)

| Held-Out Market | Fit Inputs | N Lines / Fixtures | MAE (pp) | P90 (pp) | Max (pp) | Signed Bias (pp) | Static `rho=-0.05` MAE (pp) |
|---|---|---:|---:|---:|---:|---:|---:|
| **`AH`** (all lines) | `ML + OU` | 612 / 68 | **1.1536** | 2.0671 | 3.4435 | +0.0438 | 1.1675 |
| **`OU`** (all lines) | `ML + AH` | 590 / 68 | **6.0193** | 9.6528 | 19.5037 | -5.9811 | 6.1554 |
| **`OU 2.5`** subset | `ML + AH` | 67 / 67 | **6.4125** | 9.1057 | 15.2515 | — | — |
| **`BTTS`** (independent) | `ML + OU + AH` | 50 / 50 | **1.2348** | 2.1953 | 3.8270 | **-1.1608** | 1.2934 |
| *Full-fit in-sample RMSE* | `ML + OU + AH` | 68 fixtures | *0.9772* | *1.2590* | *2.1278* | — | — |

### 3.2 Per-League LOMO Breakdown (MAE in pp)

| League | Prior $\rho$ | `AH` LOMO MAE | `OU` LOMO MAE | `BTTS` LOMO MAE |
|---|---:|---:|---:|---:|
| `E0` | `-0.0687` | 1.0564 | 5.3074 | 1.0984 |
| `E1` | `-0.0465` | 1.1394 | 5.8231 | 0.8046 |
| `E2` | `-0.0500` | 1.0857 | 5.4412 | 0.9720 |
| `E3` | `-0.0500` | 1.0810 | 4.9814 | 0.9385 |
| `I1` | `-0.0142` | 1.2720 | 8.2040 | 1.6313 |
| `I2` | `-0.0823` | 1.5045 | 7.8781 | 2.1176 |
| `SC0` | `+0.0011` | 1.0270 | 6.7507 | 1.1960 |

League-specific $\rho$ priors consistently improved MAE over static `-0.05` across all three markets (`AH`: `1.1675 -> 1.1536 pp`, `OU`: `6.1554 -> 6.0193 pp`, `BTTS`: `1.2934 -> 1.2348 pp`), confirming the direction of league calibration, but the gains (`0.01–0.14 pp`) are far too small to close the structural errors in `OU` and `BTTS`.

### 3.3 Secondary Leave-One-Line-Out (LOLO) Diagnostics

| Market | N Lines | LOLO MAE (pp) | LOLO P90 (pp) | LOLO Max (pp) | Interpretation |
|---|---:|---:|---:|---:|---|
| `AH` (1 line held out) | 612 | 1.2154 | 2.0689 | 3.6501 | Still `> 1.20 pp` due to tail-line distortion (Section 4) |
| `OU` (1 line held out) | 590 | 0.5776 | 1.2918 | 2.8869 | Accurate *within-family* OU interpolation when other OU lines are observed, but fails cross-market prediction |

---

## 4. Root-Cause Forensic Diagnostics (Why LOMO Failed)

### 4.1 Structural Non-Identifiability of Total Goals from Goal-Difference Markets (`ML + AH -> OU`)

To verify whether the `6.02 pp` `OU` LOMO error was caused by Panen #1 alt-AH lines or by a deeper mathematical limitation, we ran two additional read-only sensitivity checks:

1. **Removing alternate AH lines on Panen #1 (`N = 68` fixtures):**
   - `ML only -> OU`: `MAE = 3.909 pp`, `P90 = 8.653 pp`, `Bias = -1.070 pp`
   - `ML + Main AH -> OU`: `MAE = 3.564 pp`, `P90 = 7.845 pp`, `Bias = -1.451 pp`
   - `ML + All AH -> OU`: `MAE = 6.019 pp`, `P90 = 9.653 pp`, `Bias = -5.981 pp`
2. **Genuine Historical Pinnacle Closing Odds (`archive.matches_canonical`, `N = 250` matches in `E0, E1, I1, I2, SC0`, seasons `2526–2627`):**
   - `ML + AH -> OU 2.5` (Power de-vig): **`MAE = 3.963 pp`**, `P90 = 8.821 pp`
   - `ML + AH -> OU 2.5` (Multiplicative de-vig): **`MAE = 4.029 pp`**, `P90 = 9.353 pp`
   - `ML + OU 2.5 -> AH` (Power / Mult): `MAE = 0.745 pp` / `0.716 pp` (`P90 = 1.957 / 1.833 pp`)

**Root cause:** Both `ML` and `AH` depend exclusively on the goal difference $D = H - A$. Extracting total expected goals $\mu = \lambda_h + \lambda_a$ from $P(D = 0)$ and the spread of $D$ is weakly identified and confounded by match-specific tempo/correlation. Consequently, `ML + AH -> OU` structurally fails `<= 1.20 pp` even on clean historical Pinnacle closing lines.

### 4.2 Systematic Dixon-Coles `BTTS` Underpricing (`-1.16 pp` Bias)

Even when all `16` Pinnacle `OU` lines are included in the fit alongside `ML` and `AH`, the clamped Dixon-Coles matrix systematically **underestimates `BTTS YES` by `-1.1608 pp`** across the `50` BTTS fixtures (`MAE = 1.2348 pp`, worst in `I1: 1.6313 pp` and `I2: 2.1176 pp`). Deploying `MATRIX_DERIVED` BTTS signals under a `-1.16 pp` negative model bias would systematically generate false-positive `BTTS NO` signals and miss genuine `BTTS YES` value.

### 4.3 Panen #1 De-Vig & `pinnacle+30` S-Curve Distortion (Why Strict `pinnacle`-Only Is Essential)

Empirical checks of **mathematically identical** Equivalence pairs (0.00% theoretical model error) exposed a clean forensic signature on Panen #1 (`oddspapi`, pre-11G `sharp_source IS NULL`):

| Equivalence Pair | Genuine Archive Pinnacle Close (`n=38`) | Panen #1 `oddspapi` (`sharp_source IS NULL`) |
|---|---|---|
| `ML_HOME` vs `AH HOME -0.5` | Mean `+0.105 pp`, MAE `0.306 pp` | Mean `+0.480 pp`, MAE `0.6354 pp` (`n=57`, Max `1.4084 pp`) |
| `ML_AWAY` vs `AH AWAY -0.5` | — | Mean `+0.678 pp`, MAE `0.8213 pp` (`n=55`, Max `1.5671 pp`) |
| `ML_DNB` vs `AH HOME 0.0` | — | MAE `0.7013 pp` (`n=62`, Max `1.3548 pp`) |
| `ML_DRAW` vs Synthetic Draw (`AH+0.5 - AH-0.5`) | — | **Mean `-1.619 pp`, MAE `1.6188 pp` (`n=45`, 45/45 negative, Max `2.0580 pp`)** |

Inspecting `AH` LOMO signed residuals (`Pred_from_ML+OU - Pin_AH`) by Pinnacle AH probability bin confirms a symmetric S-curve:
- `0.00–0.30` (`n=124`): mean **`+1.630 pp`** (MAE `1.630 pp`)
- `0.30–0.45` (`n=138`): mean **`+0.998 pp`** (MAE `1.023 pp`)
- `0.45–0.55` (`n=95`): mean **`+0.099 pp`** (MAE `0.416 pp`)
- `0.55–0.70` (`n=142`): mean **`-0.981 pp`** (MAE `0.986 pp`)
- `0.70–1.00` (`n=113`): mean **`-1.621 pp`** (MAE `1.621 pp`)

High-overround `pinnacle+30` fallback quotes on OddsPapi combined with 2-way `power()` de-vigging push asymmetric AH probabilities excessively away from `0.50` (inflating favorites and compressing underdogs), which both creates a `1.62 pp` artificial Synthetic Draw gap and makes the fitted AH slope artificially steep (pulling `no_ou_mu` down by `~0.35` goals). This empirically validates Phase 11G's strict separation of `pinnacle` vs `pinnacle+30`.

---

## 5. Implied $\lambda$ vs Phase 11G Archive $\lambda$ Comparison

Across `45` Panen #1 fixtures matched via Phase 11I deduplication (`fixtures_match_for_dedupe`) to the 27 Dec `the-odds-api` scan carrying Phase 11G archive lambdas (`lam_home`, `lam_away`):

| Metric | Value |
|---|---:|
| Matched fixtures | `45` |
| `MAE(implied_lh, archive_lh)` | `0.2120` goals |
| `MAE(implied_la, archive_la)` | `0.1989` goals |
| `MAE(implied_mu, archive_mu)` | `0.2383` goals |
| Mean bias `(implied_mu - archive_mu)` | `+0.1269` goals |
| `corr(implied_lh, archive_lh)` | `0.7270` |
| `corr(implied_la, archive_la)` | `0.7816` |
| `corr(implied_diff, archive_diff)` | **`0.7963`** |
| `corr(implied_mu, archive_mu)` | **`0.3756`** |

Team relative strength (`lam_home - lam_away`) aligns well (`r = 0.796`), whereas total-goal tempo (`mu`) correlates weakly (`r = 0.376`) because archive Elo currently uses a league-wide rolling `mu` while Pinnacle prices matchup-specific goal expectations.

---

## 6. Candidate Yield Under Realism Filters (Strict vs Sensitivity)

| Cohort | Input Rows | Rejected Stale Outlier (`>1.05x` med) | Rejected RMSE | Rejected Feed (`>15%`) | Clean `EQUIVALENCE` | Clean `DIRECT_SHARP` | Clean `MATRIX_DERIVED` | Total Clean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Strict `sharp_source == 'pinnacle'`** (`the-odds-api`, 27 Dec) | 156 | 71 | 0 | 1 | **0** | **0** | **0** | **0** |
| **Sensitivity** (incl. `pinnacle+30` & legacy Panen #1 `NULL`) | 2,864 | 390 | 166 | 0 | **0** | 10 (`OU:5, AH:3, ML:2`) | **0** | 10 |

- In **strict `pinnacle` mode**, all `8` `the-odds-api` ML rows with `ev >= +2.0%` failed realism checks: `1` exceeded the `15%` feed-error cap (`17.08%`), and all `7` remaining rows (`2.45%–5.57%` EV) had `best_soft_odds / soft_median_odds` in `1.0542–1.1538` across `13–22` soft books (`> 1.05`).
- In **sensitivity mode**, **zero** `EQUIVALENCE` and **zero** `MATRIX_DERIVED` (BTTS / alt-line) candidates cleared the gates. All `10` surviving `DIRECT_SHARP` rows come from pre-11G/pre-11H Panen #1 where `sharp_source` and `best_bookmaker` are `NULL`, so neither `pinnacle+30` nor `matchbook` exclusion can be confirmed on them.

---

## 7. Final Recommendation: **100% STICK TO ML**

1. **Do NOT deploy `sharp_matrix_v2` to shadow DB or scanner hooks** (`0` migrations, `0` edits to `fair_price_telemetry.py` or `run_7day_scan.py`).
2. **Keep public production 100% Stick to ML (1X2) + existing gated AH** (`public.salmo_picks_ledger` untouched).
3. **Retain Phase 11J research artifacts only:**
   - `pipelines/scanner/sharp_matrix_v2.py` (clean reusable math/pricing module)
   - `scripts/research/audit_sharp_matrix_v2.py` (reproducible read-only LOMO audit CLI)
   - `pipelines/scanner/tests/test_sharp_matrix_v2.py` (mathematical & guardrail unit tests)
   - `docs/research/sharp_matrix_v2_audit_20261228.md` (this report)
4. **Future Re-Evaluation Preconditions (before ever revisiting derived matrices):**
   - Collect post-11G/11H OddsPapi scans with explicit `sharp_source == 'pinnacle'` (excluding `pinnacle+30`) and `best_bookmaker` populated (excluding exchanges).
   - If revisiting `BTTS` specifically, evaluate a Bivariate Poisson ($\lambda_3 > 0$) or dedicated joint-scoring parameterization rather than 2-parameter Dixon-Coles, and require independent LOMO `MAE <= 1.20 pp` with near-zero bias (`|bias| <= 0.30 pp`) before any shadow rollout.
