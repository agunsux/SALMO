import type { AppLocale } from '@/i18n/locales';
import { LOCALE_META } from '@/i18n/locales';
import { SITE_ORIGIN } from '@/lib/seo/metadata';

export type GlossaryCategory =
  | 'Markets'
  | 'Asian Lines'
  | 'Quant & Math'
  | 'Risk & Integrity';

export type GlossaryTermId =
  | 'ml'
  | 'ah'
  | 'quarter-lines'
  | 'ou'
  | 'btts'
  | 'ev'
  | 'clv'
  | 'sharp-vs-soft'
  | 'devig-fair-odds'
  | 'unit-staking'
  | 'five-outcome'
  | 'sha256-seal';

export interface GlossaryCopy {
  term: string;
  shortDefinition: string;
  plainExample: string;
}

export interface GlossaryEntry {
  id: GlossaryTermId;
  abbr: string;
  category: GlossaryCategory;
  copy: { en: GlossaryCopy; id: GlossaryCopy };
}

export const GLOSSARY_CATEGORIES: ReadonlyArray<{
  id: GlossaryCategory;
  labelEn: string;
  labelId: string;
}> = [
  { id: 'Markets', labelEn: '4 Core Markets', labelId: '4 Pasar Utama' },
  { id: 'Asian Lines', labelEn: 'Asian Quarter Lines', labelId: 'Garis Seperempat Asia' },
  { id: 'Quant & Math', labelEn: 'Quant & Math', labelId: 'Kuantitatif & Matematika' },
  { id: 'Risk & Integrity', labelEn: 'Risk & Integrity', labelId: 'Risiko & Integritas' },
];

export const GLOSSARY_ENTRIES: ReadonlyArray<GlossaryEntry> = [
  {
    id: 'ml',
    abbr: 'ML',
    category: 'Markets',
    copy: {
      en: {
        term: 'Moneyline (ML / 1X2)',
        shortDefinition: 'The simplest football market: pick whether the 90-minute result ends in a Home Win (1), Draw (X), or Away Win (2).',
        plainExample: 'If you back Inter ML HOME against Napoli and the match ends 2–1, your pick is a full WIN. A 1–1 draw or 0–1 away win is a LOSS.',
      },
      id: {
        term: 'Moneyline (ML / 1X2)',
        shortDefinition: 'Pasar sepak bola paling sederhana: memilih hasil 90 menit Tuan Rumah Menang (1), Seri (X), atau Tamu Menang (2).',
        plainExample: 'Jika Anda memilih Inter ML HOME melawan Napoli dan skor akhir 2–1, hasilnya WIN penuh. Skor 1–1 atau 0–1 berarti LOSS.',
      },
    },
  },
  {
    id: 'ah',
    abbr: 'AH',
    category: 'Markets',
    copy: {
      en: {
        term: 'Asian Handicap (AH)',
        shortDefinition: 'A goal head-start (or deficit) applied to a team’s final score to balance favorites and underdogs — eliminating the Draw option.',
        plainExample: 'Arsenal -1.0 means Arsenal must win by 2+ goals (e.g., 2–0) to WIN. Winning by exactly 1 goal (1–0) is a PUSH (0.00 U refund).',
      },
      id: {
        term: 'Asian Handicap (AH)',
        shortDefinition: 'Garis voor gol yang ditambahkan atau dikurangkan ke skor akhir untuk menyeimbangkan tim unggulan dan underdog tanpa opsi seri.',
        plainExample: 'Arsenal -1.0 artinya Arsenal harus menang selisih 2+ gol (mis. 2–0) untuk WIN. Menang tepat 1 gol (1–0) menghasilkan PUSH (0.00 U).',
      },
    },
  },
  {
    id: 'quarter-lines',
    abbr: '0.25 / 0.75',
    category: 'Asian Lines',
    copy: {
      en: {
        term: 'Quarter Lines (0.25, 0.75, 1.25, 1.75, 2.25, 2.75)',
        shortDefinition: 'Split Asian lines that divide your 1.00 U stake equally into two 0.50 U halves on the nearest whole and half-goal lines.',
        plainExample: 'Home -0.75 puts 0.50 U on -0.5 and 0.50 U on -1.0. If the match ends 1–0, the -0.5 half wins and the -1.0 half pushes -> HALF_WIN.',
      },
      id: {
        term: 'Garis Seperempat (0.25, 0.75, 1.25, 1.75, 2.25, 2.75)',
        shortDefinition: 'Garis Asia pecahan yang membagi 1.00 U secara merata menjadi dua bagian 0.50 U pada garis bulat dan garis setengah terdekat.',
        plainExample: 'Home -0.75 membagi 0.50 U di -0.5 dan 0.50 U di -1.0. Jika skor akhir 1–0, bagian -0.5 menang dan -1.0 seri -> HALF_WIN.',
      },
    },
  },
  {
    id: 'ou',
    abbr: 'O/U',
    category: 'Markets',
    copy: {
      en: {
        term: 'Asian Over/Under Goals (O/U)',
        shortDefinition: 'Predict whether combined goals from both teams finish Over or Under a specific Asian goal line (0.75 up to 4.25).',
        plainExample: 'On Over 2.25, a 2–1 match (3 goals) is a full WIN, a 1–1 match (2 goals) is a HALF_LOSS (−0.50 U), and 1–0 (1 goal) is a full LOSS.',
      },
      id: {
        term: 'Asian Over/Under Gol (O/U)',
        shortDefinition: 'Memprediksi apakah total gol gabungan kedua tim berakhir di atas (Over) atau di bawah (Under) garis Asia (0.75 hingga 4.25).',
        plainExample: 'Pada Over 2.25, skor 2–1 (3 gol) adalah WIN penuh, skor 1–1 (2 gol) adalah HALF_LOSS (−0.50 U), dan 1–0 adalah LOSS penuh.',
      },
    },
  },
  {
    id: 'btts',
    abbr: 'BTTS',
    category: 'Markets',
    copy: {
      en: {
        term: 'Both Teams To Score (BTTS)',
        shortDefinition: 'A binary Yes/No market asking whether both teams score at least one goal during 90 minutes. Kept in Research/Shadow mode on SALMO.',
        plainExample: 'A 1–1 or 2–1 score wins BTTS YES. A 2–0 or 0–0 clean sheet wins BTTS NO.',
      },
      id: {
        term: 'Both Teams To Score (BTTS)',
        shortDefinition: 'Pasar sederhana Ya/Tidak apakah kedua tim mencetak minimal 1 gol dalam 90 menit. Di SALMO pasar ini berstatus Riset/Shadow.',
        plainExample: 'Skor 1–1 atau 2–1 memenangkan BTTS YES. Skor 2–0 atau 0–0 memenangkan BTTS NO.',
      },
    },
  },
  {
    id: 'ev',
    abbr: '+EV',
    category: 'Quant & Math',
    copy: {
      en: {
        term: 'Positive Expected Value (+EV)',
        shortDefinition: 'The mathematical percentage advantage when an available bookmaker price is higher than the true margin-free fair odds.',
        plainExample: 'If true fair probability is 50% (fair odds 2.00) and a soft book offers 2.10, EV = (0.50 × 2.10 − 1) = +5.00% edge per unit.',
      },
      id: {
        term: 'Positive Expected Value (+EV)',
        shortDefinition: 'Persentase keunggulan matematis ketika odds yang tersedia lebih tinggi daripada odds adil (fair odds) tanpa margin.',
        plainExample: 'Jika probabilitas sejati 50% (fair odds 2.00) dan tersedia odds 2.10, maka EV = (0.50 × 2.10 − 1) = +5.00% per unit.',
      },
    },
  },
  {
    id: 'clv',
    abbr: 'CLV',
    category: 'Quant & Math',
    copy: {
      en: {
        term: 'Closing Line Value (CLV)',
        shortDefinition: 'Measures whether your sealed price beat the de-vigged Pinnacle closing price right before kickoff — the strongest short-sample proof of real edge.',
        plainExample: 'You seal 2.20 early in the week; by kickoff Pinnacle’s fair closing odds drop to 2.05 (48.8% prob). Your CLV is +7.32%, even before the match kicks off.',
      },
      id: {
        term: 'Closing Line Value (CLV)',
        shortDefinition: 'Mengukur apakah odds yang Anda segel lebih baik dari harga penutupan Pinnacle sebelum kickoff — indikator terkuat adanya edge nyata.',
        plainExample: 'Anda menyegel 2.20 di awal pekan; jelang kickoff fair odds Pinnacle turun ke 2.05. Anda mencatat CLV +7.32% terlepas dari varians 1 laga.',
      },
    },
  },
  {
    id: 'sharp-vs-soft',
    abbr: 'Sharp vs. Soft',
    category: 'Quant & Math',
    copy: {
      en: {
        term: 'Sharp vs. Soft Odds (Pinnacle Benchmark)',
        shortDefinition: 'Sharp books (like Pinnacle) accept high limits and reflect global market consensus quickly; soft retail books adjust slower, creating temporary price gaps.',
        plainExample: 'Pinnacle moves a favorite to 1.95 after lineup news, while a soft retail book still quotes 2.12 — SALMO flags that gap if EV sits inside [+2%, +15%].',
      },
      id: {
        term: 'Odds Sharp vs. Soft (Patokan Pinnacle)',
        shortDefinition: 'Bookmaker sharp (seperti Pinnacle) menerima limit besar sehingga cepat mencerminkan harga adil; bookmaker ritel (soft) sering terlambat menyesuaikan.',
        plainExample: 'Pinnacle menurunkan odds ke 1.95 sementara bookmaker ritel masih 2.12 — SALMO menandai selisih ini jika EV berada di rentang [+2%, +15%].',
      },
    },
  },
  {
    id: 'devig-fair-odds',
    abbr: 'De-Vig',
    category: 'Quant & Math',
    copy: {
      en: {
        term: 'De-Vig / Fair Odds',
        shortDefinition: 'Removing the bookmaker’s built-in margin (overround / vig) using Shin (3-way ML) or Power (2-way Asian) math to isolate true implied probability.',
        plainExample: 'A 2-way coin flip priced at 1.91 / 1.91 has 4.7% vig. After de-vigging, fair probability is 50.0% / 50.0% (fair odds 2.00).',
      },
      id: {
        term: 'De-Vig / Fair Odds',
        shortDefinition: 'Menghapus margin bawaan bookmaker (overround/vig) menggunakan rumus Shin (3-way ML) atau Power (2-way Asia) untuk menemukan probabilitas murni.',
        plainExample: 'Pasar seimbang dengan odds 1.91 / 1.91 mengandung vig 4.7%. Setelah di-devig, probabilitas adilnya adalah 50.0% / 50.0% (fair odds 2.00).',
      },
    },
  },
  {
    id: 'unit-staking',
    abbr: '1.00 U',
    category: 'Risk & Integrity',
    copy: {
      en: {
        term: 'Flat 1-Unit Staking (1.00 U)',
        shortDefinition: 'Tracking every verified signal at an identical 1.00 Unit baseline (typically 1%–2% of a dedicated bankroll) so results cannot be distorted by Martingale doubling.',
        plainExample: 'With a 100-unit bankroll (1 U = 1%), a 5-bet losing streak costs −5% rather than wiping out your account — keeping long-term compounding intact.',
      },
      id: {
        term: 'Staking Flat 1-Unit (1.00 U)',
        shortDefinition: 'Mencatat setiap sinyal pada ukuran identik 1.00 Unit (umumnya 1%–2% dari bankroll khusus) agar hasil tidak dimanipulasi dengan gandakan taruhan.',
        plainExample: 'Dengan bankroll 100 unit (1 U = 1%), 5 kekalahan beruntun hanya mengurangi −5% modal, sehingga disiplin jangka panjang tetap terjaga.',
      },
    },
  },
  {
    id: 'five-outcome',
    abbr: 'W/HW/P/HL/L',
    category: 'Asian Lines',
    copy: {
      en: {
        term: '5-Outcome Settlement (W · HW · P · HL · L)',
        shortDefinition: 'Full breakdown of Asian & ML results: Win (+(O−1)), Half-Win (+(O−1)/2), Push (0.00 U), Half-Loss (−0.50 U), and Loss (−1.00 U).',
        plainExample: 'At 2.00 odds on AH -0.75: a 2–0 win pays +1.00 U (W), 1–0 pays +0.50 U (HW), and 1–1 returns −1.00 U (L).',
      },
      id: {
        term: 'Penyelesaian 5-Hasil (W · HW · P · HL · L)',
        shortDefinition: 'Rincian lengkap hasil Asia & ML: Win (+(O−1)), Half-Win (+(O−1)/2), Push (0.00 U), Half-Loss (−0.50 U), dan Loss (−1.00 U).',
        plainExample: 'Pada odds 2.00 di AH -0.75: menang 2–0 menghasilkan +1.00 U (W), menang 1–0 menghasilkan +0.50 U (HW), dan 1–1 adalah −1.00 U (L).',
      },
    },
  },
  {
    id: 'sha256-seal',
    abbr: 'SHA-256',
    category: 'Risk & Integrity',
    copy: {
      en: {
        term: 'SHA-256 Pre-Kickoff Cryptographic Seal',
        shortDefinition: 'A 64-character tamper-proof cryptographic fingerprint generated by PostgreSQL at least 15 minutes before kickoff — making retroactive edits or deletions impossible.',
        plainExample: 'Click any row in SALMO’s ledger to run WebCrypto SHA-256 right inside your browser and verify the exact pre-kickoff payload matches its stored hash.',
      },
      id: {
        term: 'Segel Kriptografi Pra-Kickoff SHA-256',
        shortDefinition: 'Sidik jari kriptografi 64 karakter yang dibuat PostgreSQL minimal 15 menit sebelum kickoff — mencegah edit atau penghapusan mundur.',
        plainExample: 'Klik baris mana saja di ledger SALMO untuk menjalankan verifikasi WebCrypto SHA-256 langsung di browser Anda.',
      },
    },
  },
];

export function getGlossaryCopy(entry: GlossaryEntry, locale: AppLocale): GlossaryCopy {
  return locale === 'id' ? entry.copy.id : entry.copy.en;
}

export function findGlossaryEntry(id: GlossaryTermId): GlossaryEntry {
  const found = GLOSSARY_ENTRIES.find((e) => e.id === id);
  return found ?? GLOSSARY_ENTRIES[0];
}

export function buildGlossaryDefinedTermSetJsonLd(locale: AppLocale) {
  return {
    '@context': 'https://schema.org',
    '@type': 'DefinedTermSet',
    name: 'SALMO Quantitative Football & Asian Lines Glossary',
    url: `${SITE_ORIGIN}/${locale}/glossary`,
    inLanguage: LOCALE_META[locale].hreflang,
    hasDefinedTerm: GLOSSARY_ENTRIES.map((entry) => {
      const c = getGlossaryCopy(entry, locale);
      return {
        '@type': 'DefinedTerm',
        name: c.term,
        termCode: entry.abbr,
        description: c.shortDefinition,
        url: `${SITE_ORIGIN}/${locale}/glossary#${entry.id}`,
      };
    }),
  };
}
