# Phase 11H — Audit Komisi Exchange & Pengecualian Matchbook / Un-Commissioned Exchanges

> **Audit Read-Only (`$0` kredit API, `SET TRANSACTION READ ONLY`):** `2026-12-27`
> **Status Historis Ledger:** `0` mutasi DB, seluruh baris lama (termasuk 13 pick *settled* & 3 *pending* `matchbook`) tetap **100% utuh**.
> **Status Benchmark CLV BFE:** `betfair_exchange_close` (`salmo_pick_clv_evidence`, `BFECH/BFECD/BFECA`) tetap **100% utuh**.

## 1. Temuan Audit Kode (Stage 0)

1. **Apakah pipeline sudah memotong komisi *exchange* secara konsisten?**
   - **TIDAK (parsial saja).** Pada `pipelines/scanner/bookmaker_offers.py:6` & `:25`:
     - Set `EXCHANGES` sudah memuat `{"betfair", "betfair-ex", "betfair_exchange", "matchbook", "betdaq", "smarkets"}` (dan diimpor oleh `fair_price_telemetry.py:16`).
     - Namun baris `25` hanya memotong komisi 2% untuk `{"betfair", "betfair-ex", "betfair_exchange"}` (`1 + (odds - 1) * Decimal("0.98")`).
     - Akibatnya, **`matchbook`, `betdaq`, dan `smarkets` tetap dievaluasi dengan *gross odds* (`0%` komisi)** dan seluruh exchange masih bisa berstatus `execution_band = "PLAYABLE"` serta terpilih sebagai `best_bookmaker` / `is_best_price = True`.
2. **Normalisasi kunci exchange tambahan:**
   - `providers.py:833` memetakan `betfair_ex_eu` & `betfair_ex_uk` → `betfair_exchange`.
   - Set tunggal `EXCHANGES` di `bookmaker_offers.py` kini diperluas mencakup `{"betfair", "betfair-ex", "betfair_exchange", "betfair_ex_eu", "betfair_ex_uk", "betfair_ex_au", "matchbook", "betdaq", "smarkets"}` (seluruhnya dicocokkan *case-insensitive* `.strip().lower()`).
   - **Bukan exchange (tetap dipertahankan sebagai soft book):** `betfair_sb_uk` (Betfair Sportsbook ritel) dan `onexbet` (1xBet sportsbook).
3. **Catatan constraint DB (`20261130000013_pick_bookmaker_offers.sql`):**
   - `execution_band` wajib berada di `('PLAYABLE','MARGINAL','SKIP','OUTLIER_REJECTED')`, `bookmaker_role` di `('SHARP_ANCHOR','EXCHANGE','SOFT_RETAIL')`, dan `is_best_price` hanya boleh `true` bila `execution_band = 'PLAYABLE'`.
   - Oleh karena itu, seluruh exchange pada `rank_offers()` diberi `execution_band = "SKIP"` (role tetap `"EXCHANGE"`), sehingga `best_bookmaker`, `best_odds`, `is_best_price`, dan `playable_books_count` **100% bebas exchange** tanpa perubahan skema DB.

## 2. Dampak Historis pada `public.salmo_picks_ledger` (`is_published = true`)

- **Total pick publik *settled*:** **`80`** (`56` `ACTIVE` + `24` legacy `status IS NULL`; `0` exchange di legacy `status IS NULL`).
- **Distribusi exchange pada *settled*:** **`13` pick `matchbook`** (`23.21%` dari `56` `ACTIVE`, `16.25%` dari `80` total publik) — `3 W / 10 L`, **`0` pick dari exchange lain** (`betfair_exchange` hanya muncul di `63` snapshot `pick_bookmaker_offers`, tidak pernah menjadi `best_bookmaker`).
- **Distribusi exchange pada *pending* publik:** **`3` pick `matchbook`** dari `8` *pending* publik.

### Perbandingan Komisi 0% vs 2% vs 4% vs Excluded

*(Rumus komisi atas profit bersih: $O_{\text{net}} = 1 + (O - 1)\cdot(1 - c)$, lalu `ev_net_pct = (sharp_fair_prob * O_net - 1) * 100`.)*

| Skenario | `ACTIVE` (`n`) | Net `ACTIVE` (U) | ROI `ACTIVE` | Semua Publik (`n`) | Net Semua (U) | ROI Semua | Subset `matchbook` (`n=13`) | Turun `< +2.0% EV` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **0% (baseline gross)** | `56` | `+11.99 U` | `+21.41%` | `80` | `+14.48 U` | `+18.10%` | `-3.00 U` (`-23.08%`) | **`0 / 13`** |
| **2% komisi** | `56` | `+11.85 U` | `+21.16%` | `80` | `+14.34 U` | `+17.93%` | `-3.14 U` (`-24.15%`) | **`10 / 13` (`76.9%`)** |
| **4% komisi** | `56` | `+11.71 U` | `+20.91%` | `80` | `+14.20 U` | `+17.75%` | `-3.28 U` (`-25.23%`) | **`12 / 13` (`92.3%`)** |
| **Excluded (non-exchange)** | `43` | `+14.99 U` | `+34.86%` | `67` | `+17.48 U` | `+26.09%` | *(di-skip)* | — |

> *Catatan kejujuran statistik:* alasan matematis utama mengecualikan `matchbook` bukan kinerja PnL sampel kecil (`n=13` memiliki varians tinggi), melainkan kenyataan bahwa **`10/13` (`76.9%`) pada komisi 2%** dan **`12/13` (`92.3%`) pada komisi 4%** sejatinya jatuh **di bawah ambang `+2.0% EV`**.

## 3. Cek Bandar Lunak Cadangan (`public.pick_bookmaker_offers`)

- **Pada `13` pick *settled* `matchbook`:**
  - **`2 / 13` (`15.4%`)** memiliki bandar lunak non-exchange cadangan (`SOFT_RETAIL`, `PLAYABLE`, `ev >= 2.0%`):
    - `I1` Bologna vs AS Roma → `nordicbet @ 1.88 (+2.76%)`
    - `E0` Newcastle United vs Manchester City → `unibet_nl @ 4.10 (+3.03%)`
  - **`11 / 13` (`84.6%`)** **tidak memiliki** bandar lunak cadangan (sehingga volume `ACTIVE` riil berkurang ~`19.6%` / `11` dari `56` pick jika exchange dikecualikan).
- **Pada `3` pick *pending* `matchbook` (tetap utuh di ledger karena sudah disegel):**
  - **`1 / 3`** memiliki bandar cadangan: `E1` Burnley vs Lincoln City → `leovegas_se @ 3.40 (+2.57%)`.
  - **`2 / 3`** tidak memiliki bandar cadangan: `E1` Bristol City vs Stoke City (`NONE`), `E2` Wigan Athletic vs Notts County (`NONE`).
- *`no_offers_logged = 0`* — seluruh `13` pick *settled* dan `3` pick *pending* `matchbook` memiliki snapshot lengkap di `pick_bookmaker_offers`.

## 4. Detail 13 Pick *Settled* `matchbook`

| Liga | Pertandingan | Hasil (PnL Gross) | `matchbook` Odds | EV `0%` | EV `2%` | EV `4%` | Bandar Cadangan (`>= +2.0%`) |
|---|---|---|---:|---:|---:|---:|---|
| `I1` | Bologna vs AS Roma | `LOSS (-1.00U)` | `1.92` | `+4.94%` | `+3.94%` | `+2.93%` | `nordicbet @ 1.88 (+2.76%)` |
| `I1` | Lazio vs Atalanta BC | `LOSS (-1.00U)` | `3.70` | `+3.06%` | `+1.55%` | `+0.05%` | `NONE` |
| `E1` | West Ham United vs Middlesbrough | `WIN (+2.35U)` | `3.35` | `+2.76%` | `+1.32%` | `-0.13%` | `NONE` |
| `E1` | Preston North End vs Portsmouth | `LOSS (-1.00U)` | `3.65` | `+2.82%` | `+1.33%` | `-0.16%` | `NONE` |
| `D1` | Hamburger SV vs FC Schalke 04 | `WIN (+2.30U)` | `3.30` | `+2.31%` | `+0.89%` | `-0.54%` | `NONE` |
| `E2` | Notts County vs Plymouth Argyle | `LOSS (-1.00U)` | `2.94` | `+4.46%` | `+3.08%` | `+1.70%` | `NONE` |
| `E0` | Liverpool vs Tottenham Hotspur | `LOSS (-1.00U)` | `4.20` | `+3.68%` | `+2.10%` | `+0.52%` | `NONE` |
| `D1` | RB Leipzig vs Borussia Dortmund | `LOSS (-1.00U)` | `3.05` | `+2.33%` | `+0.96%` | `-0.42%` | `NONE` |
| `D1` | SC Freiburg vs VfB Stuttgart | `LOSS (-1.00U)` | `4.10` | `+2.32%` | `+0.77%` | `-0.78%` | `NONE` |
| `E0` | Aston Villa vs Leeds United | `LOSS (-1.00U)` | `3.55` | `+2.02%` | `+0.56%` | `-0.91%` | `NONE` |
| `E2` | Burton Albion vs Sheffield Wednesday | `LOSS (-1.00U)` | `3.75` | `+2.95%` | `+1.44%` | `-0.07%` | `NONE` |
| `E1` | Cardiff City vs Millwall | `WIN (+2.35U)` | `3.35` | `+3.24%` | `+1.79%` | `+0.34%` | `NONE` |
| `E0` | Newcastle United vs Manchester City | `LOSS (-1.00U)` | `4.10` | `+3.03%` | `+1.47%` | `-0.09%` | `unibet_nl @ 4.10 (+3.03%)` |
