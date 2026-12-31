# SALMO Phase 13A (Stage 1) — Basketball Smoke Probe (`EuroLeague`, `NCAAB`, `NBA`)

- **Generated (UTC):** `2026-12-31T14:46:10.240007+00:00`
- **Mode:** `DRY_RUN` (`DRY_RUN_SYNTHETIC_OK`) — **SYNTHETIC MOCK DATA ONLY; LIVE KEY NOT PRESENT**
- **Billing Query Mode:** `bookmakers=pinnacle,onexbet,bet365,unibet_eu,draftkings,fanduel,williamhill,betmgm,marathonbet,betsson` (`2` credits/league, hard cap `<= 6` credits)
- **Credits Spent (The Odds API):** `0` (`x-requests-last` total: `0`, remaining: `None`)
- **OddsPapi / API-Football / Monid:** `0` / `0` / `$0.00`
- **Stopped Reason:** `NONE`
- **Pricing & Filter Parity:** Pinnacle 2-Way Power De-Vig (`pipelines/tennis/pricing.py`), exact spread point match only, EV `[+2.5%, +12.0%]`, exchange blocklist, anti-stale median gap `<= +8.0%` (`>= 3` soft books; single isolated book flagged).

## 1. League x Market Summary

> **NOTE:** Tabel di bawah ini berasal dari **fixture sintetis `--dry-run`** untuk memverifikasi logika de-vig, matching garis spread, dan filter anti-stale. **Bukan data pasar live.**

| League | Market | Events | Pinnacle Cov % | >=3 Soft % | Raw EV >=2.5% | Rej >12% | Rej Stale | Clean EV | Mean EV % | Mean Odds | Top Soft Books |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `basketball_euroleague` | `h2h` | 2 | 50.0% | 50.0% | 0 | 0 | 0 | **0** | n/a | n/a | - |
| `basketball_euroleague` | `spreads` | 2 | 50.0% | 50.0% | 1 | 0 | 0 | **1** | +4.000% | 2.080 | `onexbet`(1) |
| `basketball_ncaab` | `h2h` | 1 | 100.0% | 100.0% | 1 | 1 | 0 | **0** | n/a | n/a | - |
| `basketball_ncaab` | `spreads` | 1 | 100.0% | 100.0% | 1 | 1 | 0 | **0** | n/a | n/a | - |
| `basketball_nba` | `h2h` | 1 | 100.0% | 100.0% | 1 | 0 | 0 | **1** | +3.068% | 1.900 | `fanduel`(1) |
| `basketball_nba` | `spreads` | 1 | 100.0% | 100.0% | 1 | 0 | 0 | **1** | +3.000% | 2.060 | `fanduel`(1) |

## 2. Tracked Bookmaker Coverage (Events Quoted)

| Bookmaker | `basketball_euroleague` | `basketball_ncaab` | `basketball_nba` |
| :--- | ---: | ---: | ---: |
| `pinnacle` | 1 | 1 | 1 |
| `onexbet` | 1 | 0 | 0 |
| `22bet` | 0 | 0 | 0 |
| `bet365` | 2 | 0 | 1 |
| `unibet` | 0 | 0 | 0 |
| `unibet_eu` | 1 | 0 | 0 |
| `draftkings` | 0 | 1 | 1 |
| `fanduel` | 0 | 1 | 1 |
| `williamhill` | 0 | 1 | 0 |
| `betmgm` | 0 | 1 | 0 |
| `marathonbet` | 0 | 0 | 0 |
| `betsson` | 0 | 0 | 0 |

## 3. Stage 1 -> Stage 2 Verdict

- **`basketball_euroleague` (`h2h` / `spreads`):** `PENDING_LIVE_PROBE` (menunggu `THE_ODDS_API_KEY`).
- **`basketball_ncaab` (`h2h` / `spreads`):** `PENDING_LIVE_PROBE` (menunggu `THE_ODDS_API_KEY`).
- **`basketball_nba` (`h2h` / `spreads`):** `PENDING_LIVE_PROBE` (menunggu `THE_ODDS_API_KEY`).

### Perintah 1 Baris Saat `THE_ODDS_API_KEY` Tersedia

```powershell
$env:THE_ODDS_API_KEY='<KEY>'; python scripts/research/probe_basketball_ev_smoke.py --live
```

- Default `--live` memakai paket tepat 10 bandar EU+US (`2` kredit/liga x `3` liga = `<= 6` kredit total) dan berhenti otomatis jika `x-requests-remaining < 100`.
- Catatan billing TOA v4: `regions=eu,us` + `markets=h2h,spreads` berbiaya `2 x 2 = 4` kredit/liga (`12` kredit untuk 3 liga), sehingga script membatasinya keras agar tidak melewati `6` kredit.
