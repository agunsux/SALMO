# Phase 9G — Menyalakan cron eksternal SALMO

Pilih **satu** penjadwal. Keduanya mengirim `workflow_dispatch` ke GitHub; tidak ada proses baru di AWS dan tidak ada secret odds, Telegram, atau Supabase di penjadwal. Jadwal memakai menit UTC, **bukan jaminan eksekusi tepat detik**. Runner GitHub tetap bisa antre setelah dispatch diterima. Cloudflare Workers Free menyediakan lima Cron Trigger per akun; SALMO memakai empat (periksa kapasitas akun terlebih dahulu). Kuota GitHub Actions tetap mengikuti paket repo.

## Opsi 1 — Cloudflare Worker Cron (direkomendasikan)

1. Di GitHub, buka **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**. Pilih resource owner yang memiliki `agunsux/SALMO`, **Only select repositories → SALMO**, dan **Repository permissions → Actions: Read and write**. Jangan tambahkan izin lain di luar izin metadata bawaan GitHub. Tetapkan kedaluwarsa, simpan aman, dan ingat untuk rotasi sebelum habis. Jika perlu, tunggu persetujuan pemilik repo. Jangan paste token ke terminal sebagai argumen atau ke Git.
2. Dari folder `infra/cron-dispatcher`, login ke akun Cloudflare Free (`npx wrangler login`). Deploy dalam mode uji, lalu masukkan token lewat prompt rahasia:

   ```sh
   npx wrangler deploy --var DISPATCH_TEST_ONLY:true
   npx wrangler secret put GITHUB_DISPATCH_TOKEN
   ```

   Biarkan `EXTERNAL_CRON_ACTIVE` belum aktif. Tunggu propagasi trigger (bisa hingga 15 menit) lalu lihat **satu** hasil jadwal di GitHub **Actions → SALMO Prematch Scan & Auto-Settlement**: job `dispatch-test` harus menampilkan `DISPATCH_TEST_OK`, tanpa DB, odds, atau Telegram. Selesaikan cutover atau nonaktifkan trigger sebelum slot uji berikutnya. `live_preview: true` **bukan** mode uji tanpa kredit.
3. Di luar jam slot, cek tidak ada run produksi lama yang masih antre atau berjalan. Deploy ulang normal dengan `npx wrangler deploy`, lalu di repo **Settings → Secrets and variables → Actions → Variables → New repository variable**, set `EXTERNAL_CRON_ACTIVE` ke `true`. Periksa slot berikutnya: workflow dispatch diterima, dan job cron bawaan di-skip. Untuk rollback, set variabel ke `false` dan matikan trigger eksternal. Run yang sudah mulai tidak otomatis berhenti.

Worker tidak memiliki endpoint HTTP publik. Jika log menunjukkan timeout, cek daftar run Actions sebelum mencoba ulang: request bisa sudah diterima. Worker tidak mengulang POST otomatis. Untuk menghentikan biaya/aktivitas, matikan trigger; bila token bocor, cabut token di GitHub dan perbarui secret Worker.

## Opsi 2 — cron-job.org tanpa CLI

Cloudflare tetap direkomendasikan: menurut FAQ cron-job.org, layanannya tidak memvalidasi sertifikat TLS target. Jangan gunakan opsi ini jika kebijakan keamanan Anda mewajibkan validasi sertifikat untuk mengirim token.

Buat token terbatas seperti langkah 1. Buat satu job **POST** per baris jadwal di bawah, dengan zona **UTC** dan job produksi belum aktif. Pakai opsi **Advanced → Headers**. Simpan token hanya di kolom header privat, bukan URL, judul, atau body. Jangan jalankan uji coba pada payload produksi; untuk uji, gunakan endpoint football dengan `{"ref":"main","inputs":{"dispatch_test":"true"}}` lalu cek `DISPATCH_TEST_OK` di Actions. Setelah tes, tempel payload produksi, aktifkan job, lalu set `EXTERNAL_CRON_ACTIVE=true` di luar jam slot setelah memeriksa run lama. Jangan aktifkan opsi ini bersamaan dengan Worker.

**Endpoint football:**

```text
https://api.github.com/repos/agunsux/SALMO/actions/workflows/salmo-prematch-scan-and-settle.yml/dispatches
```

**Endpoint tennis:**

```text
https://api.github.com/repos/agunsux/SALMO/actions/workflows/salmo-tennis-beta.yml/dispatches
```

**Header untuk kedua endpoint:**

```text
Authorization: Bearer <FINE_GRAINED_PAT>
Accept: application/vnd.github+json
Content-Type: application/json
X-GitHub-Api-Version: 2026-03-10
```

| Cron UTC | Slot WIB | Endpoint | JSON body |
|---|---|---|---|
| `17 23 * * *` | Harian 06:17 (hari berikutnya dari tanggal UTC) | Football | `{"ref":"main","inputs":{"external_cron":"true","mode":"settle","live_preview":"false","core_only":"false"}}` |
| `23 3 * * *` | Harian 10:23 | Tennis | `{"ref":"main","inputs":{"external_cron":"true","mode":"both","dry_run":"false"}}` |
| `17 9 * * 2` | Selasa 16:17 | Football | `{"ref":"main","inputs":{"external_cron":"true","mode":"scan","scan_mode":"full","provider":"oddspapi","days":"3","max_calls":"12","live_preview":"false","core_only":"false"}}` |
| `17 9 * * 3` | Rabu 16:17 | Football | `{"ref":"main","inputs":{"external_cron":"true","mode":"scan","scan_mode":"ml-booster","provider":"auto","days":"3","max_calls":"8","live_preview":"false","core_only":"false"}}` |
| `17 9 * * 4` | Kamis 16:17 | Football | `{"ref":"main","inputs":{"external_cron":"true","mode":"scan","scan_mode":"ml-booster","provider":"auto","days":"4","max_calls":"8","live_preview":"false","core_only":"false"}}` |
| `17 9 * * 5` | Jumat 16:17 | Football | `{"ref":"main","inputs":{"external_cron":"true","mode":"scan","scan_mode":"full","provider":"oddspapi","days":"4","max_calls":"12","live_preview":"false","core_only":"false"}}` |
| `17 6 * * 6` | Sabtu 13:17 | Football | `{"ref":"main","inputs":{"external_cron":"true","mode":"scan","scan_mode":"full","provider":"oddspapi","days":"4","max_calls":"12","live_preview":"false","core_only":"false"}}` |
| `17 6 * * 0` | Minggu 13:17 | Football | `{"ref":"main","inputs":{"external_cron":"true","mode":"scan","scan_mode":"ml-booster","provider":"auto","days":"4","max_calls":"8","live_preview":"false","core_only":"false"}}` |

Fallback GitHub mempertahankan parameter lama (Sabtu/Minggu 3 hari, Booster 10, dan Full `auto`). Slot eksternal Sabtu/Minggu memakai 4 hari; Full eksternal tidak failover ke The Odds API. Booster hanya merutekan ke The Odds API.

## Membaca guard dan rollback

- Sakelar menentukan sumber jadwal: `true` menerima dispatch bertanda `external_cron` dan men-skip jadwal bawaan. `false`/kosong melakukan sebaliknya. Dispatch manual biasa tetap tersedia. Biarkan `SALMO_FORWARD_ENABLED` dan `SALMO_TENNIS_ENABLED` sesuai kebijakan produksi saat ini.
- GitHub menserialkan workflow football dan tennis di grup masing-masing dengan `cancel-in-progress: false`; run pending dapat digantikan sesuai mekanisme concurrency GitHub. Jangan menumpuk beberapa dispatch saat cutover.
- Scan football produksi memakai advisory lock PostgreSQL lintas mode, lalu memeriksa keberhasilan mode yang sama dalam 5 jam sebelum menghubungi provider. `SKIPPED_RECENT_SLOT_COOLDOWN` atau `SKIPPED_SCAN_ALREADY_RUNNING` berarti nol panggilan. Scan sukses tanpa pick atau Zero-Waste juga tercatat; run lama sebelum Phase 9G tidak bisa dipilah menurut mode. Tidak ada migrasi DB yang perlu diterapkan. Cooldown ini bukan deduplikasi historis tanpa batas untuk settlement/tennis atau scan yang gagal setelah memakai kuota.
- Gunakan `force_scan` hanya untuk keperluan manual yang disengaja. Flag ini tidak membypass advisory lock, `max_calls`, atau batas bulanan. `max_calls` adalah batas atas, bukan jumlah panggilan yang harus dihabiskan.