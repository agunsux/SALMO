# SALMO — VPS Deploy & Quota-Aware Automation Operations Guide

Panduan operasional ringkas untuk mengelola web `https://salmo.dev` di AWS Lightsail Sydney (`ubuntu@3.105.254.99`) dan otomatisasi pemindaian/settlement sadar-kuota di GitHub Actions.

---

## 1. Arsitektur Produksi (Web-Only VPS + GitHub Actions Scanner)

- **VPS AWS (`ubuntu@3.105.254.99`, `/var/www/salmo-next`)**: Hanya menjalankan web Next.js (`salmo-web-next`, PM2 fork, binding `127.0.0.1:3003`, `max_memory_restart: 450M`) di belakang Caddy HTTPS otomatis (`salmo.dev` → `reverse_proxy 127.0.0.1:3003`).
  - **Direktori legacy `/var/www/salmo` (`:3002`):** Terverifikasi tidak aktif melalui audit read-only (0 blok Caddy aktif, 0 aplikasi PM2, 0 cron, 0 listener pada `:3002`; hanya backup lama `/etc/caddy/Caddyfile.bak.20261220T095718Z` yang menyebut `3002`). Jangan dihapus otomatis sebelum konfirmasi manual terpisah.
  - **Zero cron SALMO di VPS** (`ENABLE_PRODUCTION_CRON=false`, tidak ada API key OddsPapi/The Odds API di `/var/www/salmo-next/.env.production`, mode `600`).
  - **Isolasi penuh:** Jangan pernah menyentuh PM2/direktori/blok Caddy milik layanan sibling di VPS yang sama (`shinerva.id`, `shinerva.com`, `selidiki.id`, `tikum-prod-web-1`).
- **GitHub Actions (`.github/workflows/salmo-prematch-scan-and-settle.yml`)**: Satu-satunya tempat scanner prematch & auto-settlement berjalan secara terjadwal.

---

## 2. Cara Update Web `salmo-web-next` di VPS dengan Aman

Perubahan yang hanya menyentuh workflow, dokumentasi, atau tes operasional tidak perlu deploy web, SSH, atau restart layanan di VPS.

Jalankan koneksi dari PowerShell lokal:

```powershell
ssh -i "C:\Users\RYZEN\.ssh\aws-lightsail-sydney.pem" ubuntu@3.105.254.99
```

Untuk deploy web, jalankan perintah berikut di sesi SSH:

```bash
cd /var/www/salmo-next
git fetch origin main && git checkout -B main origin/main
# Jalankan npm ci hanya bila package-lock.json berubah:
# npm ci --no-audit --no-fund
NODE_OPTIONS="--max-old-space-size=1024" npm run build
pm2 reload salmo-web-next --update-env
pm2 save
```

### Cek Kesehatan, RAM & Log VPS
```bash
pm2 list
free -h
pm2 logs salmo-web-next --lines 40 --nostream
curl -I https://salmo.dev/en/picks
curl -sS -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3003/en/ledger
```

### Catatan Backlog CI
- **Flake transien `next/font/google` di GitHub Actions:** Pada commit `c75c91a` dan `7f57189`, langkah `Verify Production Build` di runner sempat gagal transien akibat fetch `next/font/google` (`TypeError: Cannot read properties of null (reading '1')`) dan lulus bersih pada rerun job `--failed`. Backlog web terpisah: pertimbangkan migrasi ke `next/font/local` agar CI 100% bebas ketergantungan jaringan eksternal saat build.

---

## 3. Cara Mengelola Dashboard Analytics Privat (`/admin/analytics`)

- **Pengumpulan data:** Komponen client mengirim beacon ringan (`navigator.sendBeacon`) ke `POST /api/analytics/collect` (`Cache-Control: no-store`) → menyimpan hash anonim harian (`ANALYTICS_HASH_SALT`), negara (`CF-IPCountry`), sumber trafik/subreddit Reddit, dan halaman ke tabel `public.salmo_analytics_events` (RLS ketat `service_role` only).
- **Akses admin:** Pastikan email Anda terdaftar pada `ADMIN_EMAILS=emailanda@domain.com` di `/var/www/salmo-next/.env.production` (mode `600`), lalu login via Magic Link di `https://salmo.dev/en/login?next=/admin/analytics`.

---

## 4. Pengaturan Kuota Dinamis di GitHub Repository Variables

Buka **GitHub Repo → Settings → Secrets and variables → Actions → Variables** dan atur (atau biarkan default Free Tier):

| Repository Variable | Default (Free Tier) | Contoh Upgrade Paket Berbayar | Fungsi |
| :--- | :---: | :---: | :--- |
| `SALMO_FORWARD_ENABLED` | Unset = off | `true` | Explicit opt-in for the production workflow |
| `ODDSPAPI_MONTHLY_BUDGET` | `250` | `2000` | Batas request bulanan OddsPapi |
| `THE_ODDS_API_MONTHLY_BUDGET` | `500` | `20000` | Batas kredit bulanan The Odds API |
| `SCANNER_HARD_STOP_PCT` | `80` | `80` | Ambang stop scanner (`200/250` OddsPapi, `400/500` The Odds API) |
| `QUOTA_HARD_STOP_PCT` | `85` | `85` | Plafon keras total termasuk settlement (`212/250` & `425/500`), menyisakan **≥ 15%** buffer |

> **Zero edit kode saat upgrade paket:** Cukup naikkan angka pada `ODDSPAPI_MONTHLY_BUDGET` / `THE_ODDS_API_MONTHLY_BUDGET` di GitHub Variables — seluruh batas auto-throttling, stop scanner 80%, plafon 85%, dan cadangan buffer ≥ 15% otomatis menyesuaikan pada run berikutnya.

---

## 5. Cara Kerja 30-Day Zero-Waste Quota Optimizer

1. **Free Pre-Flight Fixture Radar (0 Kredit — Berlaku untuk OddsPapi & The Odds API):**
   - Sebelum menembak endpoint berbayar `/odds-by-tournaments` (OddsPapi) atau `/odds` (The Odds API), scanner menjalankan radar gratis (`GET /v4/sports` + `GET /v4/sports/{sport_key}/events` = **0 kredit**) lalu mencocokkan jadwal terhadap `public.salmo_picks_ledger`.
   - Jika sebuah liga memiliki **0 pertandingan** dalam jendela scan efektif (jeda internasional / pekan tanpa laga tengah pekan) ATAU semua laganya sudah memiliki pick segar `PENDING` → liga tersebut dilewati (**0 req/kredit**).
   - Untuk **OddsPapi** (15 slot = 3 batch × 5 liga), liga yang benar-benar butuh dipindai dipaketkan otomatis ke batch 5-liga:
     - 0 liga aktif → **SKIP penuh (`0` req, hemat 18 req!)**
     - 1–5 liga aktif → **1 batch (`6` req, hemat 12 req!)**
     - 6–10 liga aktif → **2 batch (`12` req, hemat 6 req — mis. selama jeda musim dingin Batch-3!)**
     - 11–15 liga aktif → **3 batch (`18` req)**
2. **30-Day Calendar Monthly Pacing (`remaining_safe_budget / remaining_runs_this_month`):**
   - Menghitung sisa jadwal run aktual di kalender bulan berjalan (`Fri/Sat` untuk OddsPapi 2x/minggu; `Tue/Thu/Sun` untuk The Odds API 3x/minggu) sehingga jatah aman `safe_budget_per_run` terdistribusi mulus dari tanggal 1 sampai tanggal 30/31.
   - **Normal:** Menjalankan kapasitas penuh (OddsPapi ≤ 18 req/run, The Odds API ≤ 8 kredit/run dengan **8 liga publik selalu diprioritaskan di atas 7 liga `SHADOW`**) bila `safe_budget_per_run` mencukupi.
   - **Light Throttle (`>= 55%` & burn rate `>= 1.15x`):** Menyesuaikan kapasitas dan memprioritaskan 8 liga publik (`I1, T1, E1, I2, E2, E3, E0, D1`) di atas 7 liga Shadow (`SC0, G1, POL, SWZ, DNK, JPN, AUT`).
   - **Eco Throttle (`>= 70%`):** Memangkas kapasitas ke 1 batch teratas (OddsPapi ≤ 6 req untuk Batch 1 `I1, T1, E1, I2, E2`; The Odds API ≤ 5 kredit) agar kuota tidak pernah habis di tengah bulan.
   - **Scanner Hard-Stop (`>= SCANNER_HARD_STOP_PCT`, default `80%`) & Total Ceiling (`>= QUOTA_HARD_STOP_PCT`, default `85%`):**
     - Scanner (`run_7day_scan.py`) berhenti elegan (**exit code `0`**, `0` panggilan API) di **`200/250` OddsPapi** dan **`400/500` The Odds API**.
     - Auto-Settlement (`settle_picks.py`) hanya boleh memakai slot `80–85%` (`201–212` OddsPapi, `401–425` The Odds API) dan berhenti mutlak di **85%** (`212/250` & `425/500`), sehingga minimal **`38` req (`15,2%`)** OddsPapi dan **`75` kredit (`15,0%`)** The Odds API selalu utuh hingga akhir bulan.

---

## 6. Jadwal Cron Optimal Mingguan & Proyeksi 30 Hari (WIB & UTC)

Cron scanner dan settlement Football berjalan pada menit `:17`, sedangkan Tennis Beta pada `03:23 UTC` (`10:23 WIB`) setiap hari. Menjauh dari awal jam mengurangi risiko antrean GitHub Actions, tetapi tidak menjamin run tepat waktu. Jika run terlambat, cocokkan langkah yang benar-benar berjalan dengan slot cron; settlement pukul `23:17 UTC` jatuh pukul `06:17 WIB` pada hari berikutnya.

Jendela kickoff diperketat (**3 hari / 72 jam** untuk midweek & refresh akhir pekan; **4 hari / 96 jam** untuk pembukaan akhir pekan) agar tidak memindai ulang laga akhir pekan sejak Selasa saat likuiditas sharp masih tipis:

| Hari & Jam WIB | Cron UTC | Jendela (`--days`) | Mode | Provider | Biaya Maks / Realistis (w/ Radar) |
| :--- | :---: | :---: | :--- | :--- | :---: |
| Selasa 16:17 WIB | `17 9 * * 2` | **3 hari (72j)** | ML-Booster Midweek | The Odds API (EU h2h, 8 publik prioritas) | 8 kredit / **0–6 kredit** |
| Kamis 16:17 WIB | `17 9 * * 4` | **4 hari (96j)** | ML-Booster Weekend Open | The Odds API (EU h2h, 8 publik prioritas) | 8 kredit / **6–8 kredit** |
| Jumat 15:17 WIB | `17 8 * * 5` | **4 hari (96j)** | Full Weekend Main (3 batch) | OddsPapi (failover TOA) | 18 req / **12–18 req** |
| Sabtu 15:17 WIB | `17 8 * * 6` | **4 hari (96j)** | Full Weekend Refresh (3 batch) | OddsPapi (failover TOA) | 18 req / **12–18 req** |
| Minggu 16:17 WIB | `17 9 * * 0` | **3 hari (72j)** | ML-Booster Weekend Final | The Odds API (EU h2h, 8 publik prioritas) | 8 kredit / **4–8 kredit** |
| Harian 10:23 WIB | `23 3 * * *` | Harian | Tennis Beta (Residual Guard) | The Odds API (0 OddsPapi, cap 85/bln) | 0–4 kredit / **0–85 kredit/bln** |
| Harian 06:17 WIB | `17 23 * * *` | H+1 | Auto-Settlement + CLV | 3-Tier (slot 80–85%, stop 85%) | 0–6 kredit / **0–1 req** |

**Estimasi puncak 31 hari penuh (Januari 2027 — 5 Jum, 5 Sab, 4 Sel, 4 Kam, 5 Min):**
- **OddsPapi:** Worst-case tanpa skip = `10 × 18 = 180` + settlement `~8` = **`188 / 250` (`75,2%`)**, aman di bawah stop scanner `200/250` (80%) dan plafon keras `212/250` (85%).
- **The Odds API:** Scanner `~96` kredit + Settlement `~165` kredit + Tennis Beta cap `85` kredit = **`346 / 500` (`69,2%`)**, aman di bawah stop scanner `400/500` (80%) dan plafon keras `425/500` (85%).

## Betfair Exchange CLV evidence sync

`.github/workflows/salmo-clv-evidence-bfe.yml` runs Tuesdays and Thursdays at 04:23 UTC (11:23 WIB). Scheduled runs use `--apply` without migration and read free football-data.co.uk CSVs only: zero OddsPapi or The Odds API credits.
