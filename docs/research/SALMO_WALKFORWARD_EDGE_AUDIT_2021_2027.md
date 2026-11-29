# SALMO / HandicapLab — Walk-Forward Positive-Edge Discovery & 4-Market Quant Audit (2021–2027)

**Generated:** 2026-11-29 08:32 UTC  
**Supabase Archive Run ID:** `afef13ef-0331-46d5-83a2-1e0ba19ef4ef`  
**Methodology:** Zero Look-Ahead (`LeakageGuard`), Batch-by-Date Causal Features, 1,000x Weekly Block-Bootstrap, Strict Anti-P-Hacking Holdout (`2526`–`2627`) + 4-Fold Expanding Walk-Forward (`2324`–`2627`).

---

## 1. Live Supabase Archive Health & Sharp-Benchmark Coverage

- **Canonical Historical Matches (`2122`–`2627`, 12 Leagues):** `21,696`
- **Pinnacle Closing Coverage (Legacy `2122`–Jan 2026):** `18,132` (`83.57%`)
- **Unified Sharp Closing Coverage (`Pinnacle -> Betfair Exchange -> Closing Market Avg`):** `21,667 / 21,696` (**`99.87%`**)
- **Sharp Close Source Breakdown:** `{'pinnacle': 18132, 'betfair_exchange': 3281, 'market_avg': 254, 'missing': 29}`
- **Unresolved Team Aliases:** `0`
- **Supabase Free-Tier Footprint (`pg_total_relation_size`):** **`58.21 MB` / `500 MB`** (`11.64%`)

## 2. Model Zoo Probabilistic Comparison (Expanding Walk-Forward OOS: `2324`–`2627`, N = 13,446)

| Model | ML Brier | ML LogLoss | ML ECE | ML BSS | AH Brier | AH ECE | AH BSS | OU2.5 Brier | OU2.5 ECE | OU2.5 BSS | BTTS Brier | BTTS ECE | Dist Sanity |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Market_SharpOpen` | 0.5747 | 0.9664 | 0.0119 | -0.0056 | 0.2499 | 0.0142 | -0.0026 | 0.2402 | 0.0099 | -0.0109 | 0.2458 | 0.0202 | PASS |
| `Market_SharpClose` | 0.5715 | 0.9616 | 0.0109 | 0.0000 | 0.2492 | 0.0147 | 0.0000 | 0.2376 | 0.0109 | 0.0000 | 0.2445 | 0.0213 | PASS |
| `M1_Baseline_DixonColes` | 0.5934 | 0.9947 | 0.0146 | -0.0383 | 0.2607 | 0.0832 | -0.0461 | 0.2429 | 0.0151 | -0.0225 | 0.2466 | 0.0127 | PASS |
| `M2_Enhanced_DC_Elo_ProxyXG` | 0.5869 | 0.9850 | 0.0098 | -0.0269 | 0.2554 | 0.0559 | -0.0248 | 0.2427 | 0.0089 | -0.0216 | 0.2468 | 0.0088 | PASS |
| `M3_Hybrid_MarketBlend` | 0.5748 | 0.9666 | 0.0123 | -0.0058 | 0.2499 | 0.0137 | -0.0026 | 0.2402 | 0.0100 | -0.0109 | 0.2455 | 0.0158 | PASS |

### BTTS Decomposition & Post-Hoc Calibration Impact (OOS)
- Score-Matrix BTTS Raw: Brier `0.24689`, ECE `0.01948`
- Dedicated BTTS Decomposition Raw: Brier `0.24723`, ECE `0.01843`
- Beta-Calibrated BTTS (M2 Final): Brier **`0.24680`**, ECE **`0.00883`**
- *Note on BTTS Execution:* Football-Data.co.uk does not archive bookmaker BTTS odds; BTTS is evaluated strictly on proper scoring rules & calibration (no fabricated odds). Live BTTS ROI/CLV validation requires OddsPapi BTTS feeds.

### Untouched Primary Holdout (`2526`–`2627`, N = 5,339, Trained `2122`–`2324`, Calibrated `2425`)

| Model | ML Brier | ML ECE | AH Brier | AH ECE | OU2.5 Brier | OU2.5 ECE | BTTS Brier | BTTS ECE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Market_SharpOpen` | 0.5820 | 0.0136 | 0.2506 | 0.0232 | 0.2427 | 0.0182 | 0.2460 | 0.0211 |
| `Market_SharpClose` | 0.5783 | 0.0112 | 0.2496 | 0.0226 | 0.2388 | 0.0109 | 0.2439 | 0.0181 |
| `M1_Baseline_DixonColes` | 0.5976 | 0.0185 | 0.2596 | 0.0798 | 0.2432 | 0.0220 | 0.2463 | 0.0138 |
| `M2_Enhanced_DC_Elo_ProxyXG` | 0.5912 | 0.0135 | 0.2574 | 0.0792 | 0.2435 | 0.0340 | 0.2456 | 0.0121 |
| `M3_Hybrid_MarketBlend` | 0.5820 | 0.0135 | 0.2506 | 0.0231 | 0.2427 | 0.0186 | 0.2454 | 0.0142 |

## 3. Execution Venue Comparison (Expanding Walk-Forward OOS, EV Threshold `>= +2.0%`)

| Strategy | Execution Venue | Bets | Mean CLV | CLV 95% CI | Flat Yield | Yield 95% CI | p-val (Yield>0) | 0.25x Kelly Growth | Max DD (Units) | Sharpe |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `M1_Baseline_DixonColes` | `sharp_close` | 16,531 | -2.62% | [-2.83%, -2.40%] | -3.76% | [-5.32%, -1.97%] | 1.0000 | -100.00% | 633.95u | -2.31 |
| `M1_Baseline_DixonColes` | `bet365_open` | 15,121 | -5.73% | [-5.89%, -5.58%] | -7.69% | [-9.87%, -5.53%] | 1.0000 | -100.00% | 1167.99u | -3.56 |
| `M1_Baseline_DixonColes` | `market_max_open` | 17,786 | -2.72% | [-2.94%, -2.52%] | -4.56% | [-6.50%, -2.49%] | 1.0000 | -100.00% | 817.65u | -2.40 |
| `M2_Enhanced_DC_Elo_ProxyXG` | `sharp_close` | 17,477 | -2.55% | [-2.77%, -2.35%] | -5.85% | [-7.62%, -3.99%] | 1.0000 | -100.00% | 1026.71u | -3.23 |
| `M2_Enhanced_DC_Elo_ProxyXG` | `bet365_open` | 14,825 | -4.98% | [-5.12%, -4.85%] | -6.80% | [-8.88%, -4.75%] | 1.0000 | -100.00% | 1012.13u | -3.48 |
| `M2_Enhanced_DC_Elo_ProxyXG` | `market_max_open` | 18,469 | -1.95% | [-2.18%, -1.74%] | -3.47% | [-5.30%, -1.65%] | 1.0000 | -100.00% | 652.75u | -1.89 |
| `M3_Hybrid_MarketBlend` | `sharp_close` | 15,494 | -2.37% | [-2.60%, -2.16%] | -4.10% | [-5.93%, -2.45%] | 1.0000 | -100.00% | 666.62u | -2.42 |
| `M3_Hybrid_MarketBlend` | `bet365_open` | 742 | -3.94% | [-4.86%, -2.88%] | -3.45% | [-11.48%, +4.05%] | 0.8242 | -19.35% | 47.85u | -0.56 |
| `M3_Hybrid_MarketBlend` | `market_max_open` | 2,434 | +0.52% | [-0.07%, +1.11%] | -0.60% | [-5.56%, +4.47%] | 0.5714 | -38.88% | 77.47u | -0.14 |
| `M4_TopDown_SharpOpen` | `bet365_open` | 275 | -0.79% | [-1.94%, +0.39%] | +3.01% | [-13.39%, +19.72%] | 0.3906 | +1.04% | 15.32u | 0.22 |
| `M4_TopDown_SharpOpen` | `market_max_open` | 2,061 | +2.22% | [+1.82%, +2.56%] | +6.63% | [+1.33%, +11.84%] | 0.0070 | +70.22% | 25.16u | 1.37 |
| `M4_TopDown_SharpClose` | `bet365_close` | 704 | +4.94% | [+4.56%, +5.25%] | +4.14% | [-3.67%, +13.75%] | 0.1518 | +1.43% | 27.14u | 0.63 |
| `M4_TopDown_SharpClose` | `market_max_close` | 7,608 | +4.39% | [+4.27%, +4.52%] | +3.27% | [+0.48%, +6.10%] | 0.0130 | +847.04% | 74.56u | 1.22 |

### 3.1 Primary Holdout (`2526`–`2627` Untouched OOS) Execution Check (`EV in [+2%, +15%]`, FeedOutlierGuard Active)

| Strategy | Venue | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-value | 0.25x Kelly |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `M2_Enhanced_DC_Elo_ProxyXG` | `bet365_open` | 6,296 | -5.36% | -4.04% | [-7.24%, -0.75%] | 0.9950 | -99.74% |
| `M2_Enhanced_DC_Elo_ProxyXG` | `market_max_open` | 7,133 | -3.38% | -3.21% | [-6.44%, -0.02%] | 0.9750 | -99.68% |
| `M3_Hybrid_MarketBlend` | `bet365_open` | 134 | -2.07% | -10.65% | [-29.55%, +11.16%] | 0.8501 | -7.62% |
| `M3_Hybrid_MarketBlend` | `market_max_open` | 471 | +1.28% | +1.74% | [-8.59%, +13.01%] | 0.3826 | -2.94% |
| `M4_TopDown_SharpOpen` | `bet365_open` | 132 | -2.33% | +1.28% | [-17.61%, +24.40%] | 0.4466 | +2.33% |
| `M4_TopDown_SharpOpen` | `market_max_open` | 575 | +1.41% | +11.04% | [+1.12%, +21.23%] | 0.0110 | +38.89% |
| `M4_TopDown_SharpClose` | `market_max_close` | 1,302 | +4.93% | +2.44% | [-3.91%, +8.57%] | 0.1848 | +26.25% |

### 3.2 Out-of-Sample Seasonal Stability (`2324`–`2627`, `EV in [+2%, +15%]`)

| Strategy / Scope | Season | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `M4_TopDown_SharpOpen@market_max_open (ALL)` | `2324` | 813 | +2.41% | +7.20% | [-0.97%, +14.86%] | 0.0400 |
| `M4_TopDown_SharpOpen@market_max_open (ALL)` | `2425` | 673 | +2.67% | +2.18% | [-5.82%, +11.05%] | 0.3057 |
| `M4_TopDown_SharpOpen@market_max_open (ALL)` | `2526` | 471 | +1.36% | +11.70% | [+0.39%, +23.55%] | 0.0220 |
| `M4_TopDown_SharpOpen@market_max_open (ALL)` | `2627` | 104 | +1.65% | +8.07% | [-12.72%, +30.74%] | 0.2388 |
| `M4_TopDown_SharpOpen@market_max_open (ML)` | `2324` | 517 | +2.65% | +9.83% | [-3.32%, +21.39%] | 0.0629 |
| `M4_TopDown_SharpOpen@market_max_open (ML)` | `2425` | 502 | +2.98% | +1.41% | [-9.65%, +11.12%] | 0.3996 |
| `M4_TopDown_SharpOpen@market_max_open (ML)` | `2526` | 299 | +1.60% | +15.34% | [-2.34%, +34.56%] | 0.0420 |
| `M4_TopDown_SharpOpen@market_max_open (ML)` | `2627` | 75 | +1.85% | +16.56% | [-12.12%, +44.87%] | 0.1379 |
| `M3_Hybrid_MarketBlend@market_max_open (ALL)` | `2324` | 784 | +1.61% | +5.86% | [-2.74%, +15.06%] | 0.0949 |
| `M3_Hybrid_MarketBlend@market_max_open (ALL)` | `2425` | 842 | +0.99% | -4.98% | [-12.27%, +3.67%] | 0.8891 |
| `M3_Hybrid_MarketBlend@market_max_open (ALL)` | `2526` | 396 | +1.23% | +1.02% | [-9.87%, +13.04%] | 0.4336 |
| `M3_Hybrid_MarketBlend@market_max_open (ALL)` | `2627` | 412 | -3.25% | -5.53% | [-18.43%, +5.14%] | 0.8462 |
| `M3_Hybrid_MarketBlend@market_max_open (ML)` | `2324` | 585 | +1.49% | +8.35% | [-2.27%, +19.94%] | 0.0729 |
| `M3_Hybrid_MarketBlend@market_max_open (ML)` | `2425` | 468 | +2.81% | -3.92% | [-14.83%, +7.13%] | 0.7393 |
| `M3_Hybrid_MarketBlend@market_max_open (ML)` | `2526` | 244 | +1.42% | +7.26% | [-11.44%, +28.57%] | 0.2178 |
| `M3_Hybrid_MarketBlend@market_max_open (ML)` | `2627` | 66 | +1.44% | +12.26% | [-13.04%, +50.42%] | 0.2048 |

> **Microstructure & Execution Caveat:** `market_max_open` represents the best available soft-book opening quote across multi-book aggregators (line-shopping ceiling), whereas `bet365_open` represents a single sharp-ish retail bookmaker. Live execution via a single soft book (`22Bet`) will realistically fall between `bet365_open` and `market_max_open`; capturing the full `+EV` requires multi-book soft-line shopping plus strict `FeedOutlierGuard` (`EV <= +15%`) protection against stale/palped lines.

## 4. EV Threshold Sweep (`1%`–`7%`) on Soft Multi-Book Execution (`market_max_open`)

### `M2_Enhanced_DC_Elo_ProxyXG@market_max_open`
| EV Cutoff | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val | 0.25x Kelly |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `+1%` | 20,988 | -1.94% | -3.59% | [-5.23%, -1.93%] | 1.0000 | -100.00% |
| `+2%` | 18,469 | -1.95% | -3.47% | [-5.30%, -1.65%] | 1.0000 | -100.00% |
| `+3%` | 16,049 | -1.99% | -3.50% | [-5.58%, -1.39%] | 1.0000 | -100.00% |
| `+5%` | 11,703 | -2.14% | -4.09% | [-6.42%, -1.79%] | 0.9990 | -100.00% |
| `+7%` | 8,233 | -2.31% | -4.39% | [-6.92%, -1.64%] | 0.9990 | -99.99% |

### `M3_Hybrid_MarketBlend@market_max_open`
| EV Cutoff | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val | 0.25x Kelly |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `+1%` | 4,302 | +0.56% | +1.17% | [-2.39%, +4.68%] | 0.2577 | -17.69% |
| `+2%` | 2,434 | +0.52% | -0.60% | [-5.56%, +4.47%] | 0.5714 | -38.88% |
| `+3%` | 1,485 | +0.20% | -0.86% | [-6.71%, +4.86%] | 0.6244 | -29.69% |
| `+5%` | 694 | -0.55% | -2.80% | [-10.24%, +4.75%] | 0.7552 | -17.35% |
| `+7%` | 377 | -1.57% | -3.28% | [-14.19%, +7.24%] | 0.7153 | -3.04% |

### `M4_TopDown_SharpOpen@market_max_open`
| EV Cutoff | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val | 0.25x Kelly |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `+1%` | 4,359 | +1.72% | +3.67% | [+0.44%, +6.99%] | 0.0150 | +96.09% |
| `+2%` | 2,061 | +2.22% | +6.63% | [+1.33%, +11.84%] | 0.0070 | +70.22% |
| `+3%` | 1,075 | +2.74% | +7.73% | [+0.20%, +15.14%] | 0.0230 | +46.23% |
| `+5%` | 377 | +3.53% | -3.51% | [-16.60%, +9.27%] | 0.7093 | +1.39% |
| `+7%` | 154 | +3.54% | +7.36% | [-14.79%, +30.14%] | 0.2727 | +37.63% |

### `M4_TopDown_SharpOpen@bet365_open`
| EV Cutoff | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val | 0.25x Kelly |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `+1%` | 462 | -0.62% | +4.39% | [-8.12%, +17.07%] | 0.2378 | +1.88% |
| `+2%` | 275 | -0.79% | +3.01% | [-13.39%, +19.72%] | 0.3906 | +1.04% |
| `+3%` | 183 | -1.15% | +1.64% | [-17.12%, +23.32%] | 0.4376 | -1.73% |
| `+5%` | 93 | -1.06% | -0.99% | [-25.91%, +21.84%] | 0.5445 | +1.53% |
| `+7%` | 47 | -3.59% | -9.09% | [-42.37%, +20.64%] | 0.7163 | -2.86% |

## 5. Market Regime Breakdown (`EARLY_SEASON` vs `MID_SEASON` vs `LATE_SEASON`, Fixed `EV >= +2.0%`)

| Strategy | Regime | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `M2_Enhanced@market_max_open` | `EARLY_SEASON` | 3,324 | -1.44% | -3.30% | [-7.43%, +0.77%] | 0.9331 |
| `M2_Enhanced@market_max_open` | `MID_SEASON` | 12,962 | -1.89% | -4.42% | [-6.46%, -2.33%] | 1.0000 |
| `M2_Enhanced@market_max_open` | `LATE_SEASON` | 3,428 | -2.52% | -1.34% | [-5.60%, +2.94%] | 0.6973 |
| `M3_Hybrid@market_max_open` | `EARLY_SEASON` | 469 | +0.93% | +7.59% | [-2.39%, +20.07%] | 0.0779 |
| `M3_Hybrid@market_max_open` | `MID_SEASON` | 1,857 | +0.56% | +0.07% | [-5.21%, +5.32%] | 0.4855 |
| `M3_Hybrid@market_max_open` | `LATE_SEASON` | 705 | -0.21% | -2.40% | [-12.50%, +7.21%] | 0.6633 |
| `M4_TopDown_Open@market_max_open` | `EARLY_SEASON` | 410 | +2.58% | +17.80% | [+7.07%, +29.13%] | 0.0020 |
| `M4_TopDown_Open@market_max_open` | `MID_SEASON` | 1,292 | +2.57% | +5.04% | [-1.65%, +12.01%] | 0.0639 |
| `M4_TopDown_Open@market_max_open` | `LATE_SEASON` | 359 | +0.53% | -0.37% | [-14.33%, +13.44%] | 0.5215 |

## 6. Empirical Go / No-Go Deployment Matrix

**Strict Promotion Criteria (`GO`):** `Bets >= 200` AND `Mean CLV > +1.5%` AND `ECE < 0.05` AND `Bootstrap p < 0.05` AND `95% Yield CI Low > 0%` (with `FeedOutlierGuard` cap `EV <= +15%`).

### 6.1 Aggregate Market-Level Matrix (`ALL` 12 Leagues)

| Strategy | Venue | Market | Bets | Sample | Mean CLV | Flat Yield | Yield 95% CI | p-val | ECE | Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `M4_TopDown_SharpClose` | `market_max_close` | `OU25` | 2,249 | POWERED | +4.16% | +5.00% | [+0.14%, +9.49%] | 0.0240 | 0.0109 | **GO** |
| `M4_TopDown_SharpOpen` | `market_max_open` | `ML` | 1,393 | POWERED | +2.50% | +8.34% | [+1.24%, +15.33%] | 0.0050 | 0.0119 | **GO** |
| `M4_TopDown_SharpClose` | `market_max_close` | `AH` | 2,187 | POWERED | +4.55% | +1.78% | [-2.00%, +5.58%] | 0.2018 | 0.0147 | **PILOT_WATCHLIST** |
| `M4_TopDown_SharpClose` | `market_max_close` | `ML` | 3,172 | POWERED | +4.45% | +3.07% | [-1.46%, +7.18%] | 0.0859 | 0.0109 | **PILOT_WATCHLIST** |
| `M3_Hybrid_MarketBlend` | `market_max_open` | `AH` | 250 | POWERED | +2.13% | +4.29% | [-7.55%, +14.80%] | 0.2368 | 0.0137 | **PILOT_WATCHLIST** |
| `M4_TopDown_SharpOpen` | `market_max_open` | `AH` | 350 | POWERED | +2.00% | +8.55% | [-0.84%, +18.21%] | 0.0360 | 0.0142 | **PILOT_WATCHLIST** |
| `M3_Hybrid_MarketBlend` | `market_max_open` | `ML` | 1,363 | POWERED | +1.93% | +4.13% | [-2.87%, +11.60%] | 0.1289 | 0.0123 | **PILOT_WATCHLIST** |
| `M3_Hybrid_MarketBlend` | `bet365_open` | `AH` | 72 | UNDERPOWERED | +1.34% | -7.21% | [-26.62%, +9.06%] | 0.7902 | 0.0137 | **NO-GO / DISABLE** |
| `M4_TopDown_SharpOpen` | `bet365_open` | `AH` | 42 | UNDERPOWERED | +1.12% | -10.50% | [-32.20%, +13.43%] | 0.8102 | 0.0142 | **NO-GO / DISABLE** |
| `M4_TopDown_SharpOpen` | `market_max_open` | `OU25` | 318 | POWERED | +1.08% | -2.95% | [-13.29%, +7.66%] | 0.7173 | 0.0099 | **NO-GO / DISABLE** |
| `M4_TopDown_SharpOpen` | `bet365_open` | `ML` | 184 | UNDERPOWERED | -0.58% | +6.66% | [-15.77%, +32.11%] | 0.2937 | 0.0119 | **NO-GO / DISABLE** |
| `M2_Enhanced_DC_Elo_ProxyXG` | `market_max_open` | `AH` | 5,985 | POWERED | -1.03% | -4.59% | [-6.87%, -2.28%] | 1.0000 | 0.0559 | **NO-GO / DISABLE** |
| `M2_Enhanced_DC_Elo_ProxyXG` | `market_max_open` | `ML` | 6,320 | POWERED | -1.61% | -3.69% | [-7.32%, -0.18%] | 0.9790 | 0.0098 | **NO-GO / DISABLE** |
| `M3_Hybrid_MarketBlend` | `bet365_open` | `ML` | 277 | POWERED | -1.77% | +3.77% | [-12.19%, +21.30%] | 0.3187 | 0.0123 | **NO-GO / DISABLE** |
| `M3_Hybrid_MarketBlend` | `market_max_open` | `OU25` | 821 | POWERED | -2.08% | -9.96% | [-18.02%, -2.04%] | 0.9900 | 0.0100 | **NO-GO / DISABLE** |
| `M4_TopDown_SharpOpen` | `bet365_open` | `OU25` | 49 | UNDERPOWERED | -2.46% | +0.86% | [-28.07%, +26.99%] | 0.4925 | 0.0099 | **NO-GO / DISABLE** |
| `M2_Enhanced_DC_Elo_ProxyXG` | `market_max_open` | `OU25` | 6,164 | POWERED | -2.84% | -2.17% | [-4.71%, +0.35%] | 0.9560 | 0.0089 | **NO-GO / DISABLE** |
| `M3_Hybrid_MarketBlend` | `bet365_open` | `OU25` | 393 | POWERED | -5.98% | -7.85% | [-18.46%, +1.17%] | 0.9560 | 0.0100 | **NO-GO / DISABLE** |

### 6.2A Pre-Match Executable League × Market Pockets (Zero Closing-Line Oracle, `N >= 40`)

| League | Market | Strategy | Venue | Bets | Sample | Mean CLV | Flat Yield | Yield 95% CI | p-val | Verdict |
| :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `I1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 163 | UNDERPOWERED | +4.05% | +19.04% | [-3.98%, +44.38%] | 0.0549 | **PILOT_WATCHLIST** |
| `I1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 191 | UNDERPOWERED | +4.03% | +28.70% | [+2.80%, +54.04%] | 0.0060 | **PILOT_WATCHLIST** |
| `D1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 99 | UNDERPOWERED | +3.51% | +10.08% | [-19.84%, +41.35%] | 0.2727 | **PILOT_WATCHLIST** |
| `E0` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 117 | UNDERPOWERED | +3.34% | +10.72% | [-14.08%, +37.23%] | 0.2218 | **PILOT_WATCHLIST** |
| `D1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 93 | UNDERPOWERED | +3.24% | +5.62% | [-24.71%, +39.14%] | 0.3497 | **PILOT_WATCHLIST** |
| `G1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 71 | UNDERPOWERED | +3.08% | +0.61% | [-34.48%, +36.37%] | 0.4835 | **PILOT_WATCHLIST** |
| `E0` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 105 | UNDERPOWERED | +2.59% | +13.45% | [-13.75%, +42.02%] | 0.1798 | **PILOT_WATCHLIST** |
| `T1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 208 | POWERED | +2.55% | +16.33% | [-4.44%, +38.51%] | 0.0759 | **PILOT_WATCHLIST** |
| `E1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 147 | UNDERPOWERED | +2.34% | +16.65% | [-4.42%, +41.95%] | 0.0629 | **PILOT_WATCHLIST** |
| `T1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 170 | UNDERPOWERED | +2.17% | +18.19% | [-5.42%, +41.16%] | 0.0749 | **PILOT_WATCHLIST** |
| `G1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 90 | UNDERPOWERED | +1.47% | +4.50% | [-26.16%, +37.43%] | 0.4076 | **PILOT_WATCHLIST** |
| `E1` | `AH` | `M3_Hybrid_MarketBlend` | `market_max_open` | 56 | UNDERPOWERED | +1.17% | +17.19% | [-2.79%, +38.00%] | 0.0440 | **PILOT_WATCHLIST** |
| `SP1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 126 | UNDERPOWERED | +3.62% | -4.92% | [-27.93%, +18.40%] | 0.6663 | **NO-GO / DISABLE** |
| `B1` | `AH` | `M4_TopDown_SharpOpen` | `market_max_open` | 44 | UNDERPOWERED | +3.60% | -14.39% | [-38.54%, +10.36%] | 0.8641 | **NO-GO / DISABLE** |
| `SP1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 154 | UNDERPOWERED | +3.41% | -9.88% | [-30.79%, +11.12%] | 0.8382 | **NO-GO / DISABLE** |
| `F1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 110 | UNDERPOWERED | +2.83% | -14.00% | [-37.04%, +9.51%] | 0.8511 | **NO-GO / DISABLE** |
| `F1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 129 | UNDERPOWERED | +2.38% | -2.27% | [-24.29%, +20.61%] | 0.5924 | **NO-GO / DISABLE** |
| `T1` | `AH` | `M4_TopDown_SharpOpen` | `market_max_open` | 47 | UNDERPOWERED | +2.15% | +8.43% | [-21.35%, +36.47%] | 0.2767 | **NO-GO / DISABLE** |
| `SC0` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 46 | UNDERPOWERED | +1.95% | +37.74% | [-10.30%, +92.15%] | 0.0729 | **NO-GO / DISABLE** |
| `B1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 71 | UNDERPOWERED | +1.02% | -32.39% | [-61.74%, -0.41%] | 0.9750 | **NO-GO / DISABLE** |
| `B1` | `OU25` | `M4_TopDown_SharpOpen` | `market_max_open` | 44 | UNDERPOWERED | +0.82% | +3.64% | [-24.20%, +28.36%] | 0.3966 | **NO-GO / DISABLE** |
| `N1` | `ML` | `M3_Hybrid_MarketBlend` | `market_max_open` | 41 | UNDERPOWERED | +0.82% | -15.68% | [-51.89%, +25.37%] | 0.7802 | **NO-GO / DISABLE** |
| `F1` | `OU25` | `M3_Hybrid_MarketBlend` | `market_max_open` | 40 | UNDERPOWERED | +0.54% | +11.62% | [-25.61%, +52.13%] | 0.2847 | **NO-GO / DISABLE** |
| `B1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 98 | UNDERPOWERED | +0.41% | -27.27% | [-50.75%, +0.46%] | 0.9720 | **NO-GO / DISABLE** |
| `N1` | `ML` | `M4_TopDown_SharpOpen` | `market_max_open` | 53 | UNDERPOWERED | +0.32% | -5.89% | [-43.52%, +39.01%] | 0.6004 | **NO-GO / DISABLE** |

### 6.2B Theoretical Closing-Line Oracle Ceiling (`M4_TopDown_SharpClose @ market_max_close`, `N >= 100`)

| League | Market | Bets | Sample | Mean CLV | Flat Yield | Yield 95% CI | p-val | Verdict |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `E1` | `ML` | 431 | POWERED | +4.44% | +16.49% | [+2.57%, +28.95%] | 0.0110 | **GO** |
| `SP1` | `OU25` | 225 | POWERED | +4.22% | +19.88% | [+8.04%, +33.17%] | 0.0030 | **GO** |
| `G1` | `AH` | 132 | UNDERPOWERED | +4.97% | +1.79% | [-13.88%, +15.56%] | 0.4146 | **PILOT_WATCHLIST** |
| `B1` | `AH` | 173 | UNDERPOWERED | +4.75% | +4.28% | [-9.98%, +18.87%] | 0.2867 | **PILOT_WATCHLIST** |
| `B1` | `ML` | 235 | POWERED | +4.67% | +16.98% | [-0.63%, +35.42%] | 0.0310 | **PILOT_WATCHLIST** |
| `N1` | `AH` | 157 | UNDERPOWERED | +4.67% | +1.42% | [-12.38%, +14.37%] | 0.4086 | **PILOT_WATCHLIST** |
| `G1` | `ML` | 167 | UNDERPOWERED | +4.65% | +20.17% | [+0.50%, +43.52%] | 0.0230 | **PILOT_WATCHLIST** |
| `E1` | `AH` | 225 | POWERED | +4.63% | +5.50% | [-7.14%, +18.71%] | 0.1828 | **PILOT_WATCHLIST** |
| `P1` | `AH` | 180 | UNDERPOWERED | +4.60% | +13.19% | [-0.49%, +25.23%] | 0.0300 | **PILOT_WATCHLIST** |
| `T1` | `OU25` | 185 | UNDERPOWERED | +4.58% | +21.73% | [+2.87%, +38.88%] | 0.0130 | **PILOT_WATCHLIST** |
| `D1` | `AH` | 166 | UNDERPOWERED | +4.55% | +10.48% | [-1.41%, +23.11%] | 0.0380 | **PILOT_WATCHLIST** |
| `F1` | `AH` | 183 | UNDERPOWERED | +4.49% | +1.08% | [-11.75%, +13.87%] | 0.4036 | **PILOT_WATCHLIST** |
| `N1` | `ML` | 177 | UNDERPOWERED | +4.49% | +34.63% | [+9.81%, +57.30%] | 0.0050 | **PILOT_WATCHLIST** |
| `F1` | `OU25` | 186 | UNDERPOWERED | +4.34% | +4.58% | [-11.00%, +19.65%] | 0.3037 | **PILOT_WATCHLIST** |
| `E0` | `AH` | 201 | POWERED | +4.28% | +3.25% | [-9.99%, +17.60%] | 0.3117 | **PILOT_WATCHLIST** |

## 7. Learned Hybrid Blend Weights (`val = 2425` Primary Split) & Production Recommendations

```json
{
  "tier1_AH_EARLY_SEASON": 0.0,
  "tier1_AH_LATE_SEASON": 0.0,
  "tier1_AH_MID_SEASON": 0.0,
  "tier1_BTTS_EARLY_SEASON": 0.2452,
  "tier1_BTTS_LATE_SEASON": 0.1241,
  "tier1_BTTS_MID_SEASON": 0.5458,
  "tier1_ML_EARLY_SEASON": 0.0,
  "tier1_ML_LATE_SEASON": 0.0,
  "tier1_ML_MID_SEASON": 0.0,
  "tier1_OU25_EARLY_SEASON": 0.0,
  "tier1_OU25_LATE_SEASON": 0.1325,
  "tier1_OU25_MID_SEASON": 0.0,
  "tier2_AH_EARLY_SEASON": 0.0,
  "tier2_AH_LATE_SEASON": 0.306,
  "tier2_AH_MID_SEASON": 0.0,
  "tier2_BTTS_EARLY_SEASON": 0.1537,
  "tier2_BTTS_LATE_SEASON": 0.0264,
  "tier2_BTTS_MID_SEASON": 0.0,
  "tier2_ML_EARLY_SEASON": 0.0,
  "tier2_ML_LATE_SEASON": 0.306,
  "tier2_ML_MID_SEASON": 0.0,
  "tier2_OU25_EARLY_SEASON": 0.2327,
  "tier2_OU25_LATE_SEASON": 0.2803,
  "tier2_OU25_MID_SEASON": 0.0
}
```

### Actionable Next Steps for OddsPapi (`Pinnacle + 22Bet`) & API-Football (`T-55m Lineups`)
1. **Prioritize Soft-Book Execution & Line Shopping:** Any statistically significant edge must be captured against soft/retail books (`22Bet`, `Bet365`, regional books) rather than crossing Pinnacle/Betfair closing lines directly.
2. **Deploy Hybrid Market-Blended Pricing (`M3`) + Top-Down Disparity Monitor (`M4`):** Keep low model weight $w$ in hyper-efficient Top-5 leagues and `EARLY_SEASON`; reserve higher $w$ for `MID_SEASON` and Tier 2 leagues where lineups/fatigue/proxy-xG signals move slower.
3. **Add API-Football T-55m Starting-XI Shock Features:** Pre-match box-score history alone cannot see late injury/rotation shocks; adding T-55m confirmed lineup strength delta is the cleanest orthogonal alpha layer for beating opening-to-closing movement.
4. **Enforce Strict Disablement of `NO-GO / DISABLE` Pockets:** Load `src/lib/archive/edgePolicyConfig.ts` into Salmo's `DecisionEngine` so negative-EV markets/leagues stay quarantined as `RESEARCH_ONLY` until live forward paper-trading passes `N >= 200`, `CLV > +1.5%`, and `p < 0.05`.
