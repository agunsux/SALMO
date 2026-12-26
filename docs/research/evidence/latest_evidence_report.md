# SALMO Football Evidence Report — Milestone 50 (`n = 74`)

- **Generated (UTC):** `2026-12-26T21:35:19.509972+00:00`
- **Mode:** `READ ONLY` (0 API credits, 0 DB mutations, Football public cohort only, 0 Tennis, 0 SHADOW)
- **Bootstrap:** `seed = 42`, `B = 10,000` resamples
- **Next +50 Milestone:** `100` (26 settled picks remaining)

## 1. Anti-Double-Count Sharp Coverage Matrix (`blended = false`)

| Bucket | Count | Share |
|---|---:|---:|
| PIN only (`pinnacle_close_primary`) | 29 | 39.19% |
| BFE only (`betfair_exchange_close`, gross before comm.) | 44 | 59.46% |
| Both PIN & BFE (overlap) | 0 | 0.00% |
| Unmatched | 1 | 1.35% |
| **Distinct Sharp Covered (`COUNT(DISTINCT pick_id)`)** | **73 / 74** | **98.65%** |

## 2. Unblended Closing Line Value (CLV) & Bootstrap 95% CI

| Benchmark | n | Mean CLV | Median CLV | Bootstrap 95% CI | Beat Close (unsigned) | CI Lower > 0 |
|---|---:|---:|---:|---:|---:|:---:|
| **Primary Pinnacle (PIN)** | 29 | +3.48% | +3.11% | [+1.06%, +6.00%] | 68.97% | PASS |
| **Secondary Betfair Exchange (BFE)** | 44 | +3.44% | +4.52% | [+1.07%, +5.84%] | 68.18% | PASS |

## 3. Realized 1.00 U Flat ROI, Variance & Calibration

- **Record:** `29W · 1HW · 1P · 2HL · 41L · 0V` (Win rate: `39.86%`, Avg odds: `2.9014`)
- **Net Units / ROI:** **`+13.43 U` / `+18.15%`** (Max Drawdown: `7.65 U`)
- **ROI 95% CI (Normal):** `[-16.20%, +52.50%]` (SE: `17.53%`)
- **ROI 95% CI (Bootstrap):** `[-15.60%, +52.96%]`
- **Calibration (`WIN`/`LOSS`, `n = 70`):** Brier Score = `0.2438` · Log-Loss = `0.6831`

## 4. Breakdown Tables

### By League

| Group | n | Avg Odds | Net U | ROI | PIN n / Mean CLV / Beat | BFE n / Mean CLV / Beat |
|---|---:|---:|---:|---:|---|---|
| `D1` | 12 | 2.8767 | +7.81 | +65.08% | 2 / -4.82% / 50.00% | 10 / +2.91% / 70.00% |
| `E0` | 14 | 3.6107 | +0.60 | +4.29% | 5 / +4.85% / 60.00% | 9 / +2.09% / 66.67% |
| `E1` | 24 | 2.5196 | +11.47 | +47.79% | 13 / +4.60% / 61.54% | 10 / +3.94% / 60.00% |
| `E2` | 1 | 2.94 | -1.00 | -100.00% | 0 / — / — | 1 / -5.66% / 0.00% |
| `E3` | 1 | 3.2 | +2.20 | +220.00% | 1 / -2.25% / 0.00% | 0 / — / — |
| `I1` | 13 | 3.2754 | -1.75 | -13.46% | 1 / +4.37% / 100.00% | 12 / +4.02% / 75.00% |
| `I2` | 1 | 3.1 | +2.10 | +210.00% | 0 / — / — | 1 / +19.35% / 100.00% |
| `SP1` | 3 | 1.929 | -3.00 | -100.00% | 3 / +3.01% / 100.00% | 0 / — / — |
| `T1` | 5 | 2.312 | -5.00 | -100.00% | 4 / +3.81% / 100.00% | 1 / +2.22% / 100.00% |

### By Market

| Group | n | Avg Odds | Net U | ROI | PIN n / Mean CLV / Beat | BFE n / Mean CLV / Beat |
|---|---:|---:|---:|---:|---|---|
| `AH` | 9 | 1.8528 | -0.79 | -8.78% | 9 / +2.68% / 55.56% | 0 / — / — |
| `ML` | 60 | 3.1412 | +13.59 | +22.65% | 15 / +3.84% / 66.67% | 44 / +3.44% / 68.18% |
| `OU` | 5 | 1.9124 | +0.63 | +12.60% | 5 / +3.83% / 100.00% | 0 / — / — |

### By Odds Bucket

| Group | n | Avg Odds | Net U | ROI | PIN n / Mean CLV / Beat | BFE n / Mean CLV / Beat |
|---|---:|---:|---:|---:|---|---|
| `2.00-2.99` | 21 | 2.5748 | -1.66 | -7.90% | 8 / +5.39% / 87.50% | 12 / +1.51% / 66.67% |
| `3.00+` | 36 | 3.6636 | +19.41 | +53.92% | 8 / +4.50% / 62.50% | 28 / +4.81% / 71.43% |
| `<2.00` | 17 | 1.691 | -4.32 | -25.41% | 13 / +1.67% / 61.54% | 4 / -0.37% / 50.00% |

### By Benchmark Subset (Selection-Bias Check)

| Group | n | Avg Odds | Net U | ROI | PIN n / Mean CLV / Beat | BFE n / Mean CLV / Beat |
|---|---:|---:|---:|---:|---|---|
| `pin_matched` | 29 | 2.5216 | +6.56 | +22.62% | 29 / +3.48% / 68.97% | 0 / — / — |
| `bfe_matched` | 44 | 3.1625 | +5.44 | +12.36% | 0 / — / — | 44 / +3.44% / 68.18% |
| `unmatched` | 1 | 2.43 | +1.43 | +143.00% | 0 / — / — | 0 / — / — |

## 5. Two-Stage Validation Gates

### Gate 1 — 150–200 Settled Picks (B2B Pilot & Predictive-Edge Gate): **`PENDING`**
- [ ] `settled_ge_200`: `PENDING`
- [x] `pin_mean_clv_gt_2pct`: `PASS`
- [x] `bfe_mean_clv_gt_2pct`: `PASS`
- [x] `clv_bootstrap_ci_lower_gt_zero`: `PASS`
- [x] `unique_sharp_coverage_ge_80pct`: `PASS`

### Gate 2 — 500+ Settled Picks (Full Commercial & ROI Stability Gate): **`PENDING`**
- [ ] `settled_ge_500`: `PENDING`
- [ ] `gate1_passed`: `PENDING`
- [x] `positive_net_units`: `PASS`
