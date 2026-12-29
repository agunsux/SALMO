# SALMO DIBP vs BP vs DC Multi-Market Benchmark — Final Verdict Archive

- **Date:** `2026-12-29`
- **Final Verdict:** **`KEEP_DC`** (Keep clamped Dixon-Coles locked in production)
- **Production Quant Mutation:** `NONE` (0 changes to `pipelines/quant/`, `pipelines/scanner/sharp_matrix_v2.py`, or model-engine selection; abandoned DIBP benchmark code is intentionally **not** merged into `pipelines/`)
- **Source Report:** `SALMO-research-dibp-out/dibp_benchmark_report.md` (generated `2026-12-29T00:00:23.137540+00:00`, `supabase_read_only`, `transaction_read_only=on`, `blended=false`)

## Scope & Dataset

- **Models Compared (13x13 grid, `MAX_GOALS = 12`):**
  - `DC`: Clamped Dixon-Coles (`pipelines.scanner.sharp_matrix_v2.clamped_dixon_coles_matrix`)
  - `BP`: Bivariate Poisson (Holgate / Karlis-Ntzoufras, `lambda_3 >= 0`)
  - `DIBP`: Diagonal-Inflated Bivariate Poisson (`lambda_3 >= 0`, `p in [0, 0.25]`, `q in [0.05, 0.85]`)
- **Public Leagues:** `E0, E1, E2, E3, I1, I2, D1, T1`
- **Archive Rows Loaded:** `18,591` · **OOS Scored (`2324–2627`):** `11,665` (`AH`: `10,969`)
- **Shadow Audit:** `eligible_public_pinnacle = 2,831` rows, `multimarket = 66`, `SC0_excluded_rows = 442` (`sync_proxy=observed_at_window_300s_no_per_quote_ts`)

## Key Findings

### Track A — Top-Down LOMO Head-to-Head

| Track | Market | Model | n | MAE (pp) | Δ MAE vs DC (pp) | 95% CI |
|---|---|---|---:|---:|---:|---|
| A1 (Shadow PIN) | AH | DC / BP / DIBP | 589 | 1.1891 / 1.1598 / 1.1598 | -0.0293 / -0.0293 | `[-0.0977, 0.0417]` (crosses 0) |
| A1 (Shadow PIN) | OU | DC / BP / DIBP | 593 | 6.3918 / 6.7596 / 6.7596 | +0.3678 / +0.3678 | `[-0.2093, 0.9552]` (regression) |
| A1 (Shadow PIN) | BTTS | DC / BP / DIBP | 59 | 1.1955 / 1.2683 / 1.2683 | +0.0728 / +0.0728 | `[-0.0521, 0.2002]` |
| A2 (Archive PIN) | AH | DC / BP / DIBP | 8,271 | 0.6252 / 0.6145 / 0.5970 | -0.0107 / -0.0282 | `[-0.0169, -0.0041]` / `[-0.0334, -0.0229]` (tiny, economically negligible) |
| A2 (Archive PIN) | OU | DC / BP / DIBP | 8,271 | 5.2526 / 6.2032 / 5.5169 | +0.9506 / +0.2643 | `[0.8871, 1.0151]` / `[0.2128, 0.3179]` (regression) |

### Track B — Bottom-Up Walk-Forward OOS Scoring (`2324–2627`)

| Market | n | DC Log-Loss | BP ΔLL vs DC (95% CI) | DIBP ΔLL vs DC (95% CI) |
|---|---:|---:|---|---|
| ML (control) | 11,665 | 1.028584 | +0.000211 `[-0.000262, 0.000720]` | +0.000148 `[-0.000242, 0.000547]` |
| AH | 10,969 | 0.705586 | +0.000203 `[-0.000021, 0.000430]` | +0.000269 `[+0.000068, +0.000467]` (significant regression) |
| OU | 11,665 | 0.690730 | -0.000083 `[-0.000193, 0.000036]` | -0.000035 `[-0.000180, 0.000113]` |
| BTTS | 11,665 | 0.690750 | -0.000256 `[-0.000475, -0.000041]` | -0.000254 `[-0.000489, -0.000017]` (tiny, economically negligible) |

### Track B — +EV `[2%, 15%]` Simulation (Strictly Unblended: `pinnacle` vs `bfe`)

| Benchmark | Market | Bets (DC/BP/DIBP) | DC ROI % (PnL U) | BP ROI % (PnL U) | DIBP ROI % (PnL U) |
|---|---|---:|---:|---:|---:|
| `pinnacle` | ML | 4205 / 4114 / 4164 | -2.41% (-101.31 U) | -2.71% (-111.57 U) | -2.46% (-102.55 U) |
| `pinnacle` | OU | 4020 / 4043 / 4050 | -6.19% (-248.93 U) | -6.32% (-255.64 U) | -6.15% (-249.01 U) |
| `pinnacle` | AH | 2754 / 2746 / 2739 | -2.14% (-59.06 U) | -2.07% (-56.87 U) | -1.83% (-50.02 U) |
| `bfe` | ML | 4150 / 4110 / 4147 | **+3.01% (+124.99 U)** | +1.97% (+81.01 U) | +2.38% (+98.81 U) |
| `bfe` | OU | 3928 / 3950 / 3937 | -3.07% (-120.71 U) | -2.45% (-96.75 U) | -2.52% (-99.21 U) |

## Auto-Verdict & Production Decision

| Market | Overall Verdict | BP Verdict | DIBP Verdict |
|---|---|---|---|
| AH | **NO_SIGNIFICANT_GAIN** | NO_SIGNIFICANT_GAIN | REGRESSION |
| OU | **REGRESSION** | REGRESSION | REGRESSION |
| BTTS | **NO_SIGNIFICANT_GAIN** | NO_SIGNIFICANT_GAIN | NO_SIGNIFICANT_GAIN |

**Decision (`KEEP_DC`):** Neither Bivariate Poisson nor Diagonal-Inflated Bivariate Poisson improves over clamped Dixon-Coles across out-of-sample scoring or live-like +EV simulations. On AH bottom-up walk-forward, DIBP significantly regresses (`+0.000269` Log-Loss, 95% CI `[+0.000068, +0.000467]`). On OU top-down LOMO, both BP and DIBP regress substantially. On BFE ML +EV simulation, DC outperforms BP and DIBP by `+1.04 pp` and `+0.63 pp` ROI respectively. Production remains locked on Dixon-Coles.
