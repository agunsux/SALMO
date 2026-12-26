import type { AppLocale } from '@/i18n/locales';
import type { McpPricingCopy } from './mcpPricingPost';
import { europeanMcpPricingCopy } from './mcpPricingCopyEurope';
import { asianMcpPricingCopy } from './mcpPricingCopyAsia';

export const mcpPricingCopy = {
  ...europeanMcpPricingCopy,
  ...asianMcpPricingCopy,
  en: {
    seoTitle: 'Unified Polymarket-Kalshi APIs & MCP Skills Solved Execution, Not Pricing | SALMO Research',
    title: "Unified Polymarket–Kalshi APIs & MCP Skills Solved Execution. They Didn't Solve Pricing.",
    description:
      'Unified prediction-market APIs and MCP agent skills simplify cross-venue execution, but bots still leak edge without league-calibrated probabilities and unblended sharp CLV benchmarks.',
    excerpt:
      'Late-2026 prediction-market APIs and MCP agent skills make routing orders trivial. Without calibrated football probabilities and unblended closing-line benchmarks, faster execution only compounds negative edge faster.',
    readTime: '6 min read',
    s1: [
      '1. The Missing Layer: Execution Plumbing vs. Sharp Pricing',
      'Throughout late 2026, a wave of unified prediction-market APIs and Model Context Protocol (MCP) agent skills dramatically compressed the engineering work required to interact with Polymarket and Kalshi. Orderbook polling, cross-venue authentication, and tool-calling syntax now take minutes rather than weeks.',
      'Yet execution plumbing solves only how fast an agent routes an order — not whether the underlying price is mispriced. Faster execution on poorly calibrated probabilities does not generate edge; it simply accelerates adverse selection against the sharp closing line.',
      'Two failure modes show up repeatedly across open-source trading bots and LLM agent experiments. First, treating retail mid-market prices as fair probability ignores bookmaker margin, thin-book skew, and structural favorite-longshot bias. Second, bolting a raw LLM prompt or a generic uncalibrated Poisson script directly onto live venues skips per-league calibration and out-of-sample Closing Line Value (CLV) grading altogether.',
    ],
    s2: [
      '2. What Calibrated Probability Infrastructure Looks Like (SALMO Architecture)',
      'SALMO approaches football pricing as narrow, auditable market-efficiency infrastructure rather than an all-sports execution bot. Coverage is deliberately restricted to 8 active public European football leagues: 6 Core GO leagues (E0 Premier League, E1 Championship, I1 Serie A, I2 Serie B, D1 Bundesliga, T1 Süper Lig) plus 2 Pilot leagues (E2 EFL League One, E3 EFL League Two).',
      'Market discipline matters just as much as league selection. Public production signals focus strictly on Moneyline (1X2) and gated Asian Handicap. Over/Under 2.5 goals and Both Teams to Score (BTTS) were transparently pruned from public signals after live forward CLV printed negative — keeping the public feed aligned with empirical evidence rather than alert volume.',
      'Every closing-line comparison is kept strictly unblended across two separate sharp benchmarks: Primary Pinnacle closing lines are tracked independently from Secondary Betfair Exchange closing lines (gross exchange back odds before commission, de-vigged using Shin 3-way). Before any signal settles, its payload is sealed pre-kickoff with SHA-256 hashes (no post-kickoff edits or retroactive deletions).',
    ],
    s3: [
      '3. Live Forward-Test Snapshot (Pre-Revenue Validation Gate)',
      'Snapshot captured read-only from GET https://salmo.dev/api/public/proof on December 26, 2026 (17:23 UTC / December 27, 00:23 WIB). Every figure below comes strictly from the live sealed forward ledger — completely separated from historical walk-forward backtests.',
      'SALMO remains intentionally pre-revenue inside a validation gate targeting 150–200 settled picks. Commercial paywalls, billing, and the authenticated /api/v1/signals feed (currently returning HTTP 503) stay locked until sample maturity is reached. Small-sample variance warning: +18.15% ROI across n=74 at 2.90 avg odds is clearly noisy and expected to regress toward +4% to +8% over larger samples. The diagnostic signal worth monitoring first is consistent +3.4%+ mean CLV and ~68%+ beat-close frequency.',
    ],
    s4: [
      '4. Plugging Read-Only Proof Into MCP Agents ($0, Zero Auth)',
      'Developers testing prediction-market agents on Polymarket, Kalshi, or quantitative research dashboards do not need an API key, credit card, or raw odds subscription to inspect SALMO’s schema and verification trail. Both the sample JSON endpoint and the live proof feed are zero-auth read-only.',
      'For MCP-native workflows (Claude Desktop, Cursor, or custom agent loops), connect directly to https://salmo.dev/api/mcp and inspect the machine-readable discovery manifest at https://salmo.dev/.well-known/mcp.json and https://salmo.dev/llms.txt. Four read-only tools are exposed: get_salmo_live_proof, get_salmo_sample_signals, get_salmo_league_catalog, and get_salmo_b2b_overview.',
    ],
    tableMeta: [
      'Live Forward Ledger Snapshot — 2026-12-26T17:23:14Z (1.00 U Flat Stake, Unblended Benchmarks)',
      'Metric',
      'Live Value',
      'Protocol Note',
      'Settled / Pending Sealed',
      'Pre-revenue gate target: 150–200 settled picks',
      'Outcome Record',
      'Win rate 39.86% · Avg odds 2.9014 · 0 voids',
      'Net Units · Flat ROI',
      'Small sample (n=74); expect long-run regression toward +4–8%',
      'Primary Pinnacle CLV',
      'Mean / Median · Beat close · 29/74 matched (separate series)',
      'Secondary Betfair Exchange CLV',
      'Gross back before commission (Shin 3-way) · 44/74 matched',
      'Total Sharp CLV Coverage',
      'Unblended dual-benchmark tracking (blended: false)',
      'Latest Chain Seal',
      'CONFIRMED_PRE_KICKOFF · 6 picks · Telegram msg #11',
    ],
    codeLabel: 'Read-Only Proof & Remote MCP Endpoints (Zero Auth)',
    callout: [
      'Verification Note on Sample Endpoint',
      'Even https://salmo.dev/api/v1/signals/sample exposes both winning and losing sealed records (1 WIN and 2 LOSSes in the current snapshot) so agents can test schema parsing against realistic outcomes.',
    ],
    faq: [
      '5. Frequently Asked Questions',
      [
        'Why do unified Polymarket-Kalshi APIs and MCP skills still need a calibrated probability model?',
        'Unified APIs and MCP skills streamline routing, authentication, and order placement, but they do not create statistical edge. Without league-calibrated fair probabilities and disciplined CLV tracking, automated execution simply locks in negative expected value faster.',
      ],
      [
        'Why does SALMO keep Pinnacle and Betfair Exchange CLV strictly separate (unblended)?',
        'Pinnacle closing odds and Betfair Exchange gross back prices (before exchange commission, Shin 3-way de-vigged) follow different market conventions and liquidity profiles. Keeping both series separate preserves audit honesty and prevents hidden benchmark mixing.',
      ],
      [
        'How can an AI agent or quant developer inspect SALMO via Remote MCP without a paid subscription?',
        'Point any MCP client at https://salmo.dev/api/mcp or inspect https://salmo.dev/llms.txt and https://salmo.dev/.well-known/mcp.json. Four zero-auth read-only tools return live proof metrics, sample settled records, active league metadata, and B2B overview specs at $0 cost.',
      ],
    ],
    links: [
      'Open the Verified Public Ledger',
      'Inspect B2B Signals JSON API',
      'View Current Active Picks',
      'Read: +EV Football vs. S&P 500 & ExPrysm',
    ],
    sourcesHeading: 'Public Endpoints & Verification Manifests',
    disclaimer:
      '18+ Informational and quantitative market-efficiency research only. SALMO is not a bookmaker, exchange, or investment advisor, and does not accept or route wagers. All forward-test figures reflect an uncompleted validation sample and never guarantee future outcomes.',
  },
  id: {
    seoTitle: 'API Terpadu Polymarket-Kalshi & MCP Skill Selesaikan Eksekusi, Bukan Harga Wajar | Riset SALMO',
    title: 'API Terpadu Polymarket–Kalshi & MCP Skill Menyelesaikan Eksekusi, Bukan Penentuan Harga Wajar.',
    description:
      'API pasar prediksi terpadu dan MCP skill menyederhanakan routing lintas platform, tetapi sistem otomatis tetap tergerus tanpa probabilitas sepak bola terkalibrasi dan benchmark CLV tajam yang terpisah.',
    excerpt:
      'Gelombang API terpadu Polymarket–Kalshi dan MCP agent skill akhir 2026 memangkas friksi teknis eksekusi. Tanpa model probabilitas yang terkalibrasi per liga dan audit CLV yang jujur, kecepatan eksekusi hanya mempercepat deviasi negatif terhadap harga penutupan.',
    readTime: '6 mnt baca',
    s1: [
      '1. Lapisan yang Hilang: Pipa Eksekusi vs. Kalibrasi Harga Wajar',
      'Sepanjang akhir 2026, kemunculan API pasar prediksi terpadu (yang menyatukan orderbook Polymarket dan Kalshi) serta Agent Skill berbasis Model Context Protocol (MCP) menyederhanakan sisi integrasi teknis secara drastis. Membaca buku order, autentikasi lintas platform, dan pemanggilan fungsi agen AI kini cukup dalam hitungan menit.',
      'Namun, pipa eksekusi hanya menjawab cara mengirim perintah dengan rapi — bukan apakah harga referensi tersebut benar secara statistik. Menjalankan automasi cepat di atas estimasi probabilitas yang belum terkalibrasi tidak menciptakan keunggulan analitis, melainkan justru mempercepat kerugian relatif terhadap harga penutupan pasar tajam.',
      'Dua pola kesalahan teknis paling sering muncul pada bot open-source dan eksperimen agen AI: pertama, memperlakukan harga tengah pasar ritel sebagai probabilitas wajar (fair probability) tanpa mengoreksi margin dan bias favorit-underdog. Kedua, menempelkan prompt LLM mentah atau skrip Poisson generik langsung ke data pasar tanpa kalibrasi per kompetisi dan tanpa pelacakan Closing Line Value (CLV) di luar sampel.',
    ],
    s2: [
      '2. Arsitektur Infrastruktur Probabilitas Terkalibrasi (SALMO)',
      'SALMO diposisikan secara ketat sebagai infrastruktur riset probabilitas statistik sepak bola, efisiensi penetapan harga pasar, dan integrasi protokol data kuantitatif/MCP — bukan layanan ajakan bertaruh. Cakupan dibatasi secara disiplin pada 8 liga sepak bola Eropa publik aktif: 6 liga Core GO (E0 Premier League, E1 Championship, I1 Serie A, I2 Serie B, D1 Bundesliga, T1 Süper Lig) dan 2 liga Pilot (E2 EFL League One, E3 EFL League Two).',
      'Seleksi pasar dilakukan sama ketatnya dengan seleksi liga. Publikasi aktif hanya berfokus pada Moneyline (1X2) dan Asian Handicap terfilter (gated). Pasar Over/Under 2.5 dan Both Teams to Score (BTTS) secara transparan dipangkas dari sinyal publik setelah catatan CLV live menunjukkan nilai negatif.',
      'Pengukuran benchmark penutupan dijaga tegas agar tidak pernah dicampur (unblended): Primary Pinnacle closing lines dicatat terpisah dari Secondary Betfair Exchange closing lines (gross exchange back sebelum komisi exchange, de-vig Shin 3-way). Setiap catatan pra-kickoff disegel dengan hash kriptografis SHA-256 sehingga tidak dapat diubah setelah laga dimulai.',
    ],
    s3: [
      '3. Snapshot Forward-Test Live (Gerbang Validasi Prapendapatan)',
      'Snapshot diambil secara read-only dari GET https://salmo.dev/api/public/proof pada 26 Desember 2026 (17:23 UTC / 27 Desember 00:23 WIB). Seluruh angka di bawah bersumber langsung dari ledger prospektif bersegel SHA-256 dan dipisahkan mutlak dari hasil backtest walk-forward historis.',
      'Saat ini SALMO sengaja menahan monetisasi di dalam gerbang validasi menuju 150–200 observasi terselesaikan. Paywall dan endpoint /api/v1/signals (status HTTP 503) tetap terkunci sampai sampel matang. Peringatan varians sampel kecil: yield +18,15% pada n=74 (rata-rata odds 2,9014) bersifat bising dan secara realistis diperkirakan beregresi ke kisaran +4% hingga +8% dalam jangka panjang. Indikator utama yang dipantau adalah konsistensi mean CLV di atas +3,4% dan rasio beat close ~68%+.',
    ],
    s4: [
      '4. Menghubungkan Bukti Read-Only ke Agen MCP ($0, Tanpa Auth)',
      'Peneliti data, pengembang protokol MCP, dan analis kuantitatif dapat memverifikasi struktur JSON serta bukti audit SALMO tanpa API key, tanpa kartu kredit, dan tanpa berlangganan feed odds berbayar. Endpoint sampel JSON dan endpoint bukti live keduanya bersifat publik read-only.',
      'Untuk klien kompatibel MCP (seperti Claude Desktop, Cursor, atau alur agen kustom), arahkan langsung ke https://salmo.dev/api/mcp dan baca indeks manifest di https://salmo.dev/.well-known/mcp.json serta https://salmo.dev/llms.txt. Tersedia 4 tool read-only: get_salmo_live_proof, get_salmo_sample_signals, get_salmo_league_catalog, dan get_salmo_b2b_overview.',
    ],
    tableMeta: [
      'Snapshot Ledger Prospektif Live — 2026-12-26T17:23:14Z (Bobot Tetap 1,00 U, Benchmark Terpisah)',
      'Metrik',
      'Nilai Live',
      'Catatan Protokol',
      'Selesai / Tertunda Bersegel',
      'Target gerbang validasi prapendapatan: 150–200 observasi',
      'Catatan Hasil',
      'Win rate 39,86% · Rata-rata odds 2,9014 · 0 void',
      'Net Units · Yield Flat',
      'Sampel kecil (n=74); ekspektasi regresi ke +4–8%',
      'Primary Pinnacle CLV',
      'Mean / Median · Beat close · 29/74 cocok (seri terpisah)',
      'Secondary Betfair Exchange CLV',
      'Gross back sebelum komisi (Shin 3-way) · 44/74 cocok',
      'Total Cakupan CLV Tajam',
      'Pelacakan dua benchmark tanpa penggabungan (blended: false)',
      'Segel Rantai Terbaru',
      'CONFIRMED_PRE_KICKOFF · 6 observasi · Telegram msg #11',
    ],
    codeLabel: 'Endpoint Bukti Read-Only & Remote MCP (Tanpa Autentikasi)',
    callout: [
      'Catatan Transparansi Endpoint Sampel',
      'Endpoint https://salmo.dev/api/v1/signals/sample secara jujur menampilkan hasil menang maupun kalah (saat ini 1 WIN dan 2 LOSS) agar pengembang dapat menguji validasi skema pada distribusi data nyata.',
    ],
    faq: [
      '5. Pertanyaan yang Sering Diajukan',
      [
        'Mengapa API terpadu Polymarket–Kalshi dan MCP skill tetap membutuhkan model probabilitas terkalibrasi?',
        'API terpadu dan MCP skill mempermudah konektivitas, autentikasi, serta protokol agen, tetapi tidak menciptakan keunggulan matematis. Tanpa kalibrasi probabilitas per liga dan evaluasi CLV out-of-sample, automasi hanya mempercepat erosi terhadap harga penutupan.',
      ],
      [
        'Mengapa SALMO memisahkan CLV Pinnacle dan Betfair Exchange secara ketat (unblended)?',
        'Harga penutupan Pinnacle dan harga gross back Betfair Exchange (sebelum komisi exchange, metode de-vig Shin 3-way) memiliki konvensi pasar dan profil likuiditas berbeda. Memisahkan keduanya mencegah pencampuran benchmark yang menyembunyikan kualitas data.',
      ],
      [
        'Bagaimana agen AI atau pengembang kuantitatif memeriksa SALMO lewat Remote MCP secara gratis?',
        'Hubungkan klien MCP ke https://salmo.dev/api/mcp atau periksa https://salmo.dev/llms.txt dan https://salmo.dev/.well-known/mcp.json. Empat tool read-only tanpa autentikasi menyajikan metrik bukti live, sampel JSON, katalog liga aktif, dan ringkasan spesifikasi B2B tanpa biaya.',
      ],
    ],
    links: [
      'Buka Ledger Publik Terverifikasi',
      'Lihat Spesifikasi B2B Signals JSON API',
      'Lihat Papan Sinyal Aktif',
      'Baca: Analisis +EV Sepak Bola vs S&P 500 & ExPrysm',
    ],
    sourcesHeading: 'Endpoint Publik & Manifest Verifikasi',
    disclaimer:
      'Materi ini murni untuk riset infrastruktur probabilitas statistik sepak bola, efisiensi penetapan harga pasar, dan protokol data kuantitatif/MCP (18+). SALMO bukan penyelenggara perjudian, bukan pialang, dan bukan penasihat investasi. Seluruh angka validasi berjalan bukan jaminan kinerja di masa depan.',
  },
} satisfies Record<AppLocale, McpPricingCopy>;
