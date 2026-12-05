# SALMO — VPS Deploy & Quota-Aware Automation Operations Guide

Panduan operasional ringkas untuk mengelola web `https://salmo.dev` di VPS Biznet GIO (`139.190.110.49`) dan otomatisasi pemindaian/settlement sadar-kuota di GitHub Actions.

---

## 1. Arsitektur Produksi (Web-Only VPS + GitHub Actions Scanner)

- **VPS (`139.190.110.49`, `/var/www/salmo`)**: Hanya menjalankan web Next.js (`salmo-web`, PM2 fork, binding `127.0.0.1:3002`, `max_memory_restart: 450M`) di belakang Caddy HTTPS otomatis.
  - **Zero cron SALMO di VPS** (`ENABLE_PRODUCTION_CRON=false`, tidak ada API key OddsPapi/The Odds API di `.env.production`).
  - **Isolasi penuh:** Jangan pernah menyentuh PM2/direktori/blok Caddy milik `shinerva.id`, `shinerva.com`, maupun `tikum-app`.
- **GitHub Actions (`.github/workflows/salmo-prematch-scan-and-settle.yml`)**: Satu-satunya tempat scanner prematch & auto-settlement berjalan secara terjadwal.

---

## 2. Cara Update Web `salmo-web` di VPS dengan Aman

```bash
ssh -i "$env:USERPROFILE\.ssh\shinerva-key.pem" agunsux@139.190.110.49
cd /var/www/salmo
git fetch origin main && git checkout -B main origin/main
# Jalankan npm ci hanya bila package-lock.json berubah:
# npm ci --no-audit --no-fund
NODE_OPTIONS="--max-old-space-size=1024" npm run build
pm2 reload salmo-web --update-env
pm2 save
```

### Cek Kesehatan, RAM & Log VPS
```bash
pm2 list
free -h
pm2 logs salmo-web --lines 40 --nostream
curl -I https://salmo.dev/en/picks
curl -I https://shinerva.id
```

---

## 3. Cara Mengelola Dashboard Analytics Privat (`/admin/analytics`)

- **Pengumpulan data:** Komponen client mengirim beacon ringan (`navigator.sendBeacon`) ke `POST /api/analytics/collect` (`Cache-Control: no-store`) → menyimpan hash anonim harian (`ANALYTICS_HASH_SALT`), negara (`CF-IPCountry`), sumber trafik/subreddit Reddit, dan halaman ke tabel `public.salmo_analytics_events` (RLS ketat `service_role` only).
- **Akses admin:** Pastikan email Anda terdaftar pada `ADMIN_EMAILS=emailanda@domain.com` di `/var/www/salmo/.env.production`, lalu login via Magic Link di `https://salmo.dev/en/login?next=/admin/analytics`.

---

## 4. Pengaturan Kuota Dinamis di GitHub Repository Variables

Buka **GitHub Repo → Settings → Secrets and variables → Actions → Variables** dan atur (atau biarkan default Free Tier):

| Repository Variable | Default (Free Tier) | Contoh Upgrade Paket Berbayar | Fungsi |
| :--- | :---: | :---: | :--- |
| `SALMO_FORWARD_ENABLED` | Unset = off | `true` | Explicit opt-in for the production workflow |
| `ODDSPAPI_MONTHLY_BUDGET` | `250` | `2000` | Batas request bulanan OddsPapi |
| `THE_ODDS_API_MONTHLY_BUDGET` | `500` | `20000` | Batas kredit bulanan The Odds API |
| `QUOTA_HARD_STOP_PCT` | `90` | `90` | Ambang stop scanner (menyisakan 10% khusus settlement) |

> **Zero edit kode saat upgrade paket:** Cukup naikkan angka pada `ODDSPAPI_MONTHLY_BUDGET` / `THE_ODDS_API_MONTHLY_BUDGET` di GitHub Variables — seluruh batas auto-throttling, hard-stop 90%, dan cadangan 10% settlement otomatis menyesuaikan pada run berikutnya.

---

## 5. Cara Kerja Dynamic Quota Guard

1. **Normal (`< 60%` atau sesuai pace tanggal):** Menjalankan scan penuh sesuai jadwal (OddsPapi ≤ 12 req/run, The Odds API ≤ 10 kredit/run).
2. **Light Throttle (`>= 60%` & burn-rate `>= 1.20x` dengan sisa ≥ 8 hari):** Memangkas kapasitas run menjadi ≤ 8 req (OddsPapi) / ≤ 7 kredit (The Odds API).
3. **Eco Throttle (`>= 75%` atau `>= 65%` & burn-rate `>= 1.25x`):** Otomatis memotong kapasitas run menjadi ≤ 6 req (OddsPapi) / ≤ 5 kredit (The Odds API) dengan memprioritaskan 5 liga High-Disparity teratas.
4. **Hard-Stop (`>= QUOTA_HARD_STOP_PCT`, default `90%`):**
   - Scanner berhenti elegan dengan **exit code `0`** (`0` panggilan API eksternal, tidak memicu alarm merah palsu).
   - Scan ceilings are 225/250 and 450/500. Only settlement can use the remaining capacity. Emergency buffers further cap settlement at 245 and 485 respectively; settlement can still defer when those caps or a provider limit are reached.
5. **Pre-API Fixture Deduplication:** Sebelum menembak endpoint berbayar `/odds`, scanner memeriksa `/events` (gratis 0 kredit) terhadap `public.salmo_picks_ledger`. Jika seluruh jadwal 7 hari suatu liga sudah ter-seal `PENDING`, panggilan `/odds` dilewati (`0` kredit).

   This deduplication applies to The Odds API, not the OddsPapi tournament feed. The current OddsPapi v4 `/odds-by-tournaments` reference specifies five IDs for ordinary books and three for exchanges such as `betfair-ex`. The scan roster uses ordinary books only. Ten leagues across six books therefore cost up to 12 requests; the existing batch-rejection fallback applies if the provider enforces a tighter limit. No live request was used to validate these limits.

---

## 6. Jadwal Cron Otomatis Mingguan (WIB & UTC)

| Hari & Jam WIB | Cron UTC | Mode | Provider | Estimasi Biaya |
| :--- | :---: | :--- | :--- | :---: |
| Selasa 16:00 WIB | `0 9 * * 2` | Full Multi-Market | OddsPapi (failover TOA) | ~12 req |
| Rabu 16:00 WIB | `0 9 * * 3` | ML-Booster | The Odds API (EU h2h) | ~9 kredit |
| Kamis 16:00 WIB | `0 9 * * 4` | ML-Booster | The Odds API (EU h2h) | ~9 kredit |
| Jumat 16:00 WIB | `0 9 * * 5` | Full Multi-Market | OddsPapi (failover TOA) | ~12 req |
| Sabtu 13:00 WIB | `0 6 * * 6` | Full Multi-Market | OddsPapi (failover TOA) | ~12 req |
| Minggu 13:00 WIB | `0 6 * * 0` | ML-Booster | The Odds API (EU h2h) | ~9 kredit |
| Harian 06:00 WIB | `0 23 * * *` | Auto-Settlement + CLV | 3-Tier (10% reserve) | 0–4 kredit / 0–1 req |
