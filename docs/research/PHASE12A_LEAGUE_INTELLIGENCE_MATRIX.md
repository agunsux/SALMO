# Phase 12A — League Intelligence Matrix & Independent Batch-3 Calibration

- **Generated (UTC):** `2026-12-29T16:34:56.779179+00:00`
- **Data Source:** `supabase_read_only` (`transaction_read_only=on`, `$0.00` API spend, `blended=false`)
- **Tournaments Cache:** `LOADED (2020 tournaments)`
- **Quota Cap Reference:** OddsPapi `<= 200/250` (80% cap; 3 batches x 6 books = 18 credits/scan), The Odds API `<= 400/500` (80% cap)
- **Registry Note:** `pipelines/scanner/league_registry.py` already registers Batch-3 (`POL, SWZ, DNK, JPN, AUT`) in `BATCH3_SHADOW_LEAGUES` (`is_published=False`, strictly `SHADOW`). No mutation was made in Phase 12A.

## 1. League Intelligence Matrix (All 19 Leagues)

| League | Current Status | Phase 12B Rec | Calendar / Summer Gap | Archive n (Span) | PIN % (all) | BFE % (all) | OOS n | OOS LL | OOS Brier | OOS ECE | Fitted `(gamma, rho, xi)` | OddsPapi ID | Alias Active Cov (`FD/OP/TOA`) | Est. Monthly Quota |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| **E0** | CORE | **CORE** | Aug–May (European main) (NO (May–Aug gap)) | 2040 (2021-08-13 → 2026-12-06) | 84.8% | 43.0% | 1280 | 0.9890 | 0.5896 | 0.0176 | (0.180, -0.023, 0.0030) | 17 (`OK`) | 100% / 0% / 0% | In Batch 1/2 (6 cr/batch) |
| **E1** | CORE | **CORE** | Jul–May (European early) (PARTIAL (Jul)) | 3000 (2021-08-06 → 2026-12-09) | 82.6% | 43.6% | 1896 | 1.0508 | 0.6333 | 0.0129 | (0.229, -0.004, 0.0018) | 18 (`OK`) | 100% / 0% / 0% | In Batch 1/2 (6 cr/batch) |
| **E2** | PILOT | **PILOT** | Jul–May (European early) (PARTIAL (Jul)) | 2964 (2021-08-07 → 2026-12-05) | 80.1% | 43.0% | 1860 | 1.0425 | 0.6265 | 0.0095 | (0.207, 0.000, 0.0030) | 24 (`OK`) | 100% / 100% / 0% | In Batch 1/2 (6 cr/batch) |
| **E3** | PILOT | **PILOT** | Aug–May (European main) (NO (May–Aug gap)) | 2973 (2021-08-07 → 2026-12-05) | 79.9% | 43.4% | 1869 | 1.0633 | 0.6423 | 0.0028 | (0.192, -0.031, 0.0005) | 25 (`OK`) | 100% / 100% / 100% | In Batch 1/2 (6 cr/batch) |
| **I1** | CORE | **CORE** | Aug–May (European main) (NO (May–Aug gap)) | 3560 (2017-08-19 → 2026-12-07) | 91.0% | 24.7% | 1280 | 0.9806 | 0.5845 | 0.0227 | (0.146, -0.055, 0.0030) | 23 (`OK`) | 100% / 13% / 13% | In Batch 1/2 (6 cr/batch) |
| **I2** | PILOT | **PILOT** | Aug–May (European main) (NO (May–Aug gap)) | 2060 (2021-08-20 → 2026-12-09) | 78.2% | 43.6% | 1300 | 1.0630 | 0.6419 | 0.0147 | (0.201, -0.116, 0.0030) | 53 (`OK`) | 100% / 100% / 4% | In Batch 1/2 (6 cr/batch) |
| **D1** | CORE | **CORE** | Aug–May (European main) (NO (May–Aug gap)) | 1638 (2021-08-13 → 2026-12-06) | 83.8% | 42.9% | 1026 | 0.9894 | 0.5895 | 0.0189 | (0.254, -0.129, 0.0005) | 35 (`OK`) | 100% / 0% / 0% | In Batch 1/2 (6 cr/batch) |
| **T1** | CORE | **CORE** | Aug–May (European main) (NO (May–Aug gap)) | 1876 (2021-08-13 → 2026-12-07) | 82.6% | 40.2% | 1154 | 0.9784 | 0.5819 | 0.0203 | (0.225, -0.110, 0.0030) | 52 (`OK`) | 100% / 5% / 14% | In Batch 1/2 (6 cr/batch) |
| **SC0** | SHADOW | **SHADOW** | Jul–May (European early) (PARTIAL (Jul)) | 1241 (2021-07-31 → 2026-12-07) | 77.9% | 43.8% | 785 | 0.9689 | 0.5741 | 0.0192 | (0.260, -0.010, 0.0030) | 36 (`OK`) | 100% / 0% / 0% | In Batch 1/2 (6 cr/batch) |
| **G1** | SHADOW | **SHADOW** | Aug–May (European main) (NO (May–Aug gap)) | 1278 (2021-09-11 → 2026-12-07) | 78.9% | 42.6% | 798 | 0.9467 | 0.5599 | 0.0198 | (0.198, -0.102, 0.0030) | 185 (`OK`) | 100% / 100% / 0% | In Batch 1/2 (6 cr/batch) |
| **AUT** | SHADOW (Batch-3, Phase 10.8B) | **SHADOW_CANDIDATE** | Jul–May (European early) (PARTIAL (Jul)) | 1065 (2021-07-23 → 2026-12-13) | 79.1% | 42.8% | 675 | 1.0376 | 0.6227 | 0.0271 | (0.132, -0.118, 0.0005) | 45 (`OK`) | 100% / 100% / 100% | Shared Batch-3 (6 cr/batch; ~0 incremental inside 3x5) |
| **DNK** | SHADOW (Batch-3, Phase 10.8B) | **SHADOW_CANDIDATE** | Jul–May (European early) (PARTIAL (Jul)) | 1065 (2021-07-16 → 2026-12-07) | 79.7% | 43.4% | 679 | 1.0216 | 0.6132 | 0.0143 | (0.120, -0.047, 0.0030) | 39 (`OK`) | 100% / 100% / 100% | Shared Batch-3 (6 cr/batch; ~0 incremental inside 3x5) |
| **JPN** | SHADOW (Batch-3, Phase 10.8B) | **SHADOW_CANDIDATE** | 2021–2025 cal; 2627 Aug–Jun (break Jan) (PARTIAL (Jun)) | 1945 (2021-02-26 → 2026-12-16) | 89.7% | 37.5% | 1255 | 1.0691 | 0.6459 | 0.0149 | (0.160, -0.032, 0.0005) | 196 (`OK`) | 100% / 100% / 100% | Shared Batch-3 (6 cr/batch; ~0 incremental inside 3x5) |
| **POL** | SHADOW (Batch-3, Phase 10.8B) | **SHADOW_CANDIDATE** | Jul–May (European early) (PARTIAL (Jul)) | 1692 (2021-07-23 → 2026-12-17) | 79.0% | 44.3% | 1080 | 1.0498 | 0.6317 | 0.0104 | (0.258, -0.052, 0.0005) | 202 (`OK`) | 100% / 100% / 100% | Shared Batch-3 (6 cr/batch; ~0 incremental inside 3x5) |
| **SWZ** | SHADOW (Batch-3, Phase 10.8B) | **SHADOW_CANDIDATE** | Jul–May (European early) (PARTIAL (Jul)) | 1151 (2021-07-24 → 2026-12-13) | 76.4% | 47.4% | 788 | 1.0412 | 0.6261 | 0.0209 | (0.237, -0.050, 0.0005) | 215 (`OK`) | 100% / 100% / 100% | Shared Batch-3 (6 cr/batch; ~0 incremental inside 3x5) |
| **BRA** | UNREGISTERED | **RESEARCH** | Apr–Dec (Summer) (YES (May–Aug)) | 0 (MISSING) | — | — | — | — | — | — | — | 325 (`OK`) | MISSING (0) | Needs Batch-4 (6 cr/batch; +~36-60 cr/mo in May–Aug) |
| **USA** | UNREGISTERED | **RESEARCH** | Feb–Nov (Summer) (YES (May–Aug)) | 0 (MISSING) | — | — | — | — | — | — | — | 242 (`OK`) | MISSING (0) | Needs Batch-4 (6 cr/batch; +~36-60 cr/mo in May–Aug) |
| **SWE** | UNREGISTERED | **RESEARCH** | Mar–Nov (Summer) (YES (May–Aug)) | 0 (MISSING) | — | — | — | — | — | — | — | 40 (`OK`) | MISSING (0) | Needs Batch-4 (6 cr/batch; +~36-60 cr/mo in May–Aug) |
| **NOR** | UNREGISTERED | **RESEARCH** | Mar–Nov (Summer) (YES (May–Aug)) | 0 (MISSING) | — | — | — | — | — | — | — | 20 (`OK`) | MISSING (0) | Needs Batch-4 (6 cr/batch; +~36-60 cr/mo in May–Aug) |

## 2. Batch-3 Independent Per-League Calibration vs Naive EPL Transfer (`blended: false`)

| League | OOS n | `gamma` (mean ± std) | `rho` (mean ± std) | `xi` | `w_elo` | Prod `fit_live` `(rho, lam3)` | Matched n | Indep LL (matched) | EPL-Transfer LL | ΔLL (Indep − Transfer) | 95% CI | ΔBrier | vs PIN ΔLL (n, %) | vs BFE ΔLL (n, %) |
|---|---:|---|---|---:|---:|---|---:|---:|---:|---:|---|---:|---|---|
| **AUT** | 675 | 0.1322 ± 0.0232 | -0.1179 ± 0.0138 | 0.0005 | 0.00 | (-0.0815, 0.0000) | 648 | 1.04083 | 1.04348 | -0.00265 | `[-0.01009, +0.00426]` | -0.00197 | +0.02043 (452, 67.0%) | +0.02552 (456, 67.6%) |
| **DNK** | 679 | 0.1200 ± 0.0350 | -0.0474 ± 0.0332 | 0.0030 | 0.50 | (-0.0710, 0.0000) | 654 | 1.02628 | 1.02593 | +0.00035 | `[-0.00350, +0.00390]` | +0.00027 | +0.02675 (463, 68.2%) | +0.01948 (462, 68.0%) |
| **JPN** | 1255 | 0.1601 ± 0.0078 | -0.0324 ± 0.0244 | 0.0005 | 0.00 | (0.0213, 0.0960) | 1048 | 1.07428 | 1.07947 | -0.00519 | `[-0.01030, -0.00034]` | -0.00404 | +0.02118 (1056, 84.1%) | +0.03159 (729, 58.1%) |
| **POL** | 1080 | 0.2576 ± 0.0106 | -0.0523 ± 0.0150 | 0.0005 | 0.50 | (-0.0525, 0.0538) | 1043 | 1.05182 | 1.05590 | -0.00408 | `[-0.00756, -0.00106]` | -0.00272 | +0.00799 (724, 67.0%) | +0.00927 (749, 69.3%) |
| **SWZ** | 788 | 0.2366 ± 0.0153 | -0.0503 ± 0.0342 | 0.0005 | 0.50 | (-0.0219, 0.0000) | 764 | 1.04142 | 1.04118 | +0.00024 | `[-0.00323, +0.00392]` | +0.00014 | +0.01112 (517, 65.6%) | +0.02195 (545, 69.2%) |

## 3. Readiness Decisions & Summer Expansion Prerequisites

- **AUT** → `SHADOW_CANDIDATE`: Passes OOS, sharp coverage, OddsPapi ID, and alias prerequisites
- **DNK** → `SHADOW_CANDIDATE`: Passes OOS, sharp coverage, OddsPapi ID, and alias prerequisites
- **JPN** → `SHADOW_CANDIDATE`: Passes OOS, sharp coverage, OddsPapi ID, and alias prerequisites
- **POL** → `SHADOW_CANDIDATE`: Passes OOS, sharp coverage, OddsPapi ID, and alias prerequisites
- **SWZ** → `SHADOW_CANDIDATE`: Passes OOS, sharp coverage, OddsPapi ID, and alias prerequisites

### Summer-Gap Coverage (May–Aug)

- Current 15 registered leagues drop sharply during May–Aug (only `JPN` plays in June; early-start European leagues resume in July).
- Verified OddsPapi tournament IDs for summer expansion candidates (`BRA=325`, `USA=242`, `SWE=40`, `NOR=20`) exist in the local cache, **but** all 4 have `0` rows in `archive.matches_canonical` and `0` rows in `archive.team_aliases`. Archive ingestion + alias mapping + independent walk-forward calibration are strict prerequisites before any summer `SHADOW` onboarding.
- **Note on `2627` Pinnacle Coverage:** Season `2627` has `0` Pinnacle closing rows in `archive.matches_canonical` across all leagues; `BFE` closing covers `100%` of ingested `2627` matches and is reported strictly unblended (`blended: false`).

## 4. Per-Fold Parameter Stability (Batch-3 + E0 Reference)

| League | Fold | Refit Cutoffs | `gamma` | `rho` | `mu0` | Avg Goals |
|---|---|---:|---:|---:|---:|---:|
| E0 | 2324 | 10 | 0.2250 | 0.0459 | 0.2184 | 3.000 |
| E0 | 2425 | 10 | 0.1522 | -0.0355 | 0.2991 | 3.094 |
| E0 | 2526 | 10 | 0.1579 | -0.0579 | 0.2536 | 2.909 |
| E0 | 2627 | 4 | 0.1870 | -0.0864 | 0.2163 | 2.829 |
| AUT | 2324 | 10 | 0.1016 | -0.1265 | 0.2415 | 2.855 |
| AUT | 2425 | 9 | 0.1399 | -0.1137 | 0.2099 | 2.789 |
| AUT | 2526 | 9 | 0.1411 | -0.1123 | 0.2007 | 2.766 |
| AUT | 2627 | 5 | 0.1585 | -0.1089 | 0.2083 | 2.776 |
| DNK | 2324 | 9 | 0.0715 | -0.0179 | 0.2063 | 2.743 |
| DNK | 2425 | 9 | 0.1334 | -0.0546 | 0.2523 | 2.913 |
| DNK | 2526 | 10 | 0.1400 | -0.0556 | 0.3110 | 3.080 |
| DNK | 2627 | 5 | 0.1514 | -0.0863 | 0.3045 | 3.044 |
| JPN | 2023 | 10 | 0.1659 | -0.0601 | 0.1159 | 2.509 |
| JPN | 2024 | 10 | 0.1524 | -0.0398 | 0.1343 | 2.534 |
| JPN | 2025 | 10 | 0.1587 | -0.0140 | 0.1140 | 2.521 |
| JPN | 2627 | 5 | 0.1685 | -0.0005 | 0.1347 | 2.545 |
| POL | 2324 | 11 | 0.2429 | -0.0469 | 0.1028 | 2.590 |
| POL | 2425 | 10 | 0.2595 | -0.0506 | 0.1163 | 2.621 |
| POL | 2526 | 10 | 0.2656 | -0.0510 | 0.1324 | 2.680 |
| POL | 2627 | 5 | 0.2645 | -0.0728 | 0.1591 | 2.699 |
| SWZ | 2324 | 10 | 0.2292 | -0.0844 | 0.2742 | 3.084 |
| SWZ | 2425 | 10 | 0.2377 | -0.0239 | 0.2296 | 2.966 |
| SWZ | 2526 | 10 | 0.2515 | -0.0469 | 0.2515 | 3.019 |
| SWZ | 2627 | 5 | 0.2161 | -0.0419 | 0.3325 | 3.111 |
