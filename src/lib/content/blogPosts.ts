import type { AppLocale } from '@/i18n/locales';
import { EV_BLOG_POST, EV_BLOG_SLUG } from './evFootballPost';
import { MCP_PRICING_POST, MCP_PRICING_SLUG } from './mcpPricingPost';

export type LaunchBlogSlug =
  | typeof EV_BLOG_SLUG
  | typeof MCP_PRICING_SLUG
  | 'understanding-the-4-football-markets'
  | 'bankroll-and-risk-management-compounding'
  | 'independent-analytics-not-a-tipster';

export interface BlogCallout {
  title: string;
  body: string;
}

export interface BlogTable {
  caption: string;
  headers: string[];
  rows: string[][];
}

export interface BlogCodeBlock {
  label: string;
  code: string;
}

export interface BlogSection {
  heading: string;
  paragraphs: string[];
  callout?: BlogCallout;
  table?: BlogTable;
  codeBlock?: BlogCodeBlock;
}

export interface LocalizedBlogMeta {
  title: string;
  excerpt: string;
  readTime: string;
  seoTitle?: string;
  description?: string;
  faq?: { heading: string; items: readonly { question: string; answer: string }[] };
  links?: readonly { label: string; href: string }[];
  sources?: { heading: string; items: readonly { label: string; href: string }[] };
  disclaimer?: string;
}

export interface LaunchBlogPost {
  slug: LaunchBlogSlug;
  category: string;
  publishDate: string;
  meta: Record<AppLocale, LocalizedBlogMeta>;
  sections: Partial<Record<AppLocale, BlogSection[]>> & Record<'en' | 'id', BlogSection[]>;
}

export const LAUNCH_BLOG_POSTS: ReadonlyArray<LaunchBlogPost> = [
  EV_BLOG_POST,
  MCP_PRICING_POST,
  {
    slug: 'understanding-the-4-football-markets',
    category: 'MARKETS 101',
    publishDate: '2026-12-01',
    meta: {
      en: {
        title: 'The 4 Football Markets Explained Simply: Moneyline, Asian Handicap, Over/Under, and Both Teams to Score',
        excerpt: 'A plain-English walkthrough with real match scores (1–0, 2–0, 2–1, 1–1), intuitive quarter-line math (-0.75, +0.25, O/U 2.25), and why SALMO ignores noisy novelty markets.',
        readTime: '6 min read',
      },
      id: {
        title: 'Memahami 4 Pasar Sepak Bola Secara Sederhana: Moneyline, Asian Handicap, Over/Under, dan Kedua Tim Mencetak Gol',
        excerpt: 'Penjelasan santai dengan contoh skor nyata (1–0, 2–0, 2–1, 1–1), cara kerja garis seperempat (-0.75, +0.25, O/U 2.25), dan alasan SALMO fokus hanya pada 4 pasar ini.',
        readTime: '6 mnt baca',
      },
      es: {
        title: 'Los 4 Mercados de Fútbol Explicados Fácil: Resultado del Partido, Hándicap Asiático, Over/Under y Ambos Equipos Marcan',
        excerpt: 'Ejemplos reales de marcadores (1–0, 2–0, 2–1, 1–1) y cómo funcionan las líneas asiáticas divididas.',
        readTime: '6 min',
      },
      'pt-br': {
        title: 'Os 4 Mercados de Futebol Explicados de Forma Simples: Resultado da Partida, Handicap Asiático, Over/Under e Ambos os Times Marcam',
        excerpt: 'Exemplos práticos com placares reais (1–0, 2–0, 2–1, 1–1) e por que a SALMO foca apenas nesses 4 mercados.',
        readTime: '6 min',
      },
      tr: {
        title: '4 Temel Futbol Piyasası Basitçe: Moneyline, Asya Handikabı, Alt/Üst ve Karşılıklı Gol',
        excerpt: 'Gerçek maç skorlarıyla (1–0, 2–0, 2–1, 1–1) çeyrek çizgiler ve SALMO’nun neden sadece 4 piyasaya odaklandığı.',
        readTime: '6 dk',
      },
      it: {
        title: 'I 4 Mercati del Calcio Spiegati Semplicemente: Esito della Partita, Asian Handicap, Over/Under e Entrambe le Squadre Segnano',
        excerpt: 'Esempi concreti con risultati reali (1–0, 2–0, 2–1, 1–1) e spiegazione intuitiva delle linee di quarto.',
        readTime: '6 min',
      },
      de: {
        title: 'Die 4 Fußballmärkte einfach erklärt: Moneyline, Asian Handicap, Over/Under & Beide Teams Treffen',
        excerpt: 'Mit echten Spielständen (1–0, 2–0, 2–1, 1–1), Viertellinien (-0.75, +0.25, O/U 2.25) und klarem Fokus.',
        readTime: '6 Min.',
      },
      fr: {
        title: 'Les 4 Marchés du Football Expliqués Simplement : Résultat du Match, Handicap Asiatique, Over/Under et Les Deux Équipes Marquent',
        excerpt: 'Exemples concrets avec scores réels (1–0, 2–0, 2–1, 1–1) et décryptage des lignes de quart asiatiques.',
        readTime: '6 min',
      },
      vi: {
        title: 'Giải Thích Đơn Giản 4 Thị Trường Bóng Đá: Kết Quả Trận Đấu, Kèo Chấp Châu Á, Tài Xỉu và Cả Hai Đội Ghi Bàn',
        excerpt: 'Ví dụ tỷ số thực tế (1–0, 2–0, 2–1, 1–1), kèo 1/4 (-0.75, +0.25, O/U 2.25) và lý do SALMO chỉ tập trung 4 thị trường.',
        readTime: '6 phút',
      },
      th: {
        title: 'เข้าใจ 4 ตลาดฟุตบอลแบบง่ายที่สุด: Moneyline, Asian Handicap, Over/Under และ ทั้งสองทีมทำประตู',
        excerpt: 'อธิบายด้วยสกอร์จริง (1–0, 2–0, 2–1, 1–1) พร้อมวิธีอ่านราคาควบเอเชีย (-0.75, +0.25, O/U 2.25)',
        readTime: '6 นาที',
      },
    },
    sections: {
      en: [
        {
          heading: 'Why SALMO Deliberately Focuses on Only 4 Markets',
          paragraphs: [
            'Open a typical sports screen and you are hit with 300+ confusing markets per match: corner races, first throw-in, player shots on target, same-game parlays. Those novelty markets carry massive hidden bookmaker margins (often 10%–25%) and low liquidity, making it nearly impossible to establish an objective fair price.',
            'SALMO cuts out all of that noise. We analyze only 4 transparent, high-liquidity 90-minute football markets where sharp benchmarks like Pinnacle reveal true market probabilities cleanly.',
          ],
        },
        {
          heading: '1. Moneyline (ML / 1X2) — Pick the 90-Minute Result',
          paragraphs: [
            'Moneyline is the simplest market in football. You choose one of three regulation-time outcomes: Home Win (HOME), Draw (DRAW), or Away Win (AWAY).',
            'Example: You review Arsenal vs Chelsea and the signal is ML HOME. If Arsenal wins 2–1 or 1–0, it is a full WIN. If the match ends 1–1 or 0–2, it is a LOSS.',
          ],
        },
        {
          heading: '2. Asian Handicap (AH) & Quarter Lines (-0.75, +0.25)',
          paragraphs: [
            'In football, heavy favorites often trade at tiny Moneyline prices (like 1.25). Asian Handicap balances uneven matchups by giving one side a virtual goal head-start or deficit — and removing the Draw.',
            'Quarter lines ending in .25 or .75 simply split a 1.00 Unit stake into two 0.50 Unit halves on the two nearest half and whole lines. That is why Asian lines can produce Half-Wins or Half-Losses instead of all-or-nothing swings.',
          ],
          table: {
            caption: 'Intuitive Score Cheat-Sheet for Asian Handicap & Totals',
            headers: ['Pick', 'Final Score', 'What Happens', 'Net 1U Result'],
            rows: [
              ['Home -0.75 (half on -0.5, half on -1.0)', '2–0 (Home by 2)', 'Both halves win', 'WIN'],
              ['Home -0.75 (half on -0.5, half on -1.0)', '1–0 (Home by 1)', '-0.5 wins, -1.0 pushes', 'HALF_WIN'],
              ['Home -0.75 (half on -0.5, half on -1.0)', '1–1 (Draw)', 'Both halves lose', 'LOSS'],
              ['Away +0.25 (half on 0.0, half on +0.5)', '1–1 (Draw)', '0.0 pushes, +0.5 wins', 'HALF_WIN'],
              ['Over 2.25 (half on 2.0, half on 2.5)', '2–1 (3 goals)', 'Both halves win', 'WIN'],
              ['Over 2.25 (half on 2.0, half on 2.5)', '1–1 (2 goals)', '2.0 pushes, 2.5 loses', 'HALF_LOSS'],
              ['Under 2.75 (half on 2.5, half on 3.0)', '2–1 (3 goals)', '2.5 loses, 3.0 pushes', 'HALF_LOSS'],
            ],
          },
        },
        {
          heading: '3. Asian Over/Under Goals (O/U) & 4. BTTS',
          paragraphs: [
            'Asian Over/Under (O/U) ignores who wins and focuses strictly on combined goals from both clubs across lines from 0.75 to 4.25. If you pick Over 2.5 and the match ends 2–1 (3 goals), it is a WIN; 1–1 (2 goals) is a LOSS.',
            'Both Teams To Score (BTTS) is simply YES (both teams score, e.g., 1–1 or 2–1) or NO (at least one clean sheet, e.g., 2–0 or 0–0). On SALMO, BTTS is kept strictly in private Research/Shadow tracking while active public signals focus on empirically validated Core-5 markets.',
          ],
          callout: {
            title: 'Tip for Beginners',
            body: 'Whenever you see an abbreviation like ML, AH, +EV, CLV, or HW on SALMO, hover (desktop) or tap (mobile) directly on the dotted term to see an instant plain-English definition.',
          },
        },
      ],
      id: [
        {
          heading: 'Mengapa SALMO Sengaja Hanya Fokus pada 4 Pasar',
          paragraphs: [
            'Buka situs odds biasa dan Anda langsung dibanjiri 300+ pasar rumit per laga: jumlah lemparan ke dalam, tendangan sudut, parlay kombinasi. Pasar-pasar seperti itu menyimpan margin tersembunyi yang sangat besar (sering 10%–25%) dan likuiditas rendah sehingga hampir mustahil menemukan harga adil yang objektif.',
            'SALMO membuang seluruh kebisingan tersebut. Kami hanya menganalisis 4 pasar sepak bola 90 menit yang transparan dan likuid di mana patokan sharp seperti Pinnacle mencerminkan probabilitas pasar secara akurat.',
          ],
        },
        {
          heading: '1. Moneyline (ML / 1X2) — Pilih Hasil 90 Menit',
          paragraphs: [
            'Moneyline adalah pasar paling dasar di sepak bola. Anda cukup memilih salah satu dari tiga hasil 90 menit: Tuan Rumah Menang (HOME), Seri (DRAW), atau Tamu Menang (AWAY).',
            'Contoh: Pada laga Arsenal vs Chelsea dengan sinyal ML HOME, jika skor akhir 2–1 atau 1–0 maka WIN penuh. Jika berakhir 1–1 atau 0–2 maka LOSS.',
          ],
        },
        {
          heading: '2. Asian Handicap (AH) & Garis Seperempat (-0.75, +0.25)',
          paragraphs: [
            'Pada pertandingan yang timpang, Asian Handicap menyeimbangkan peluang dengan memberikan voor gol virtual — sekaligus menghilangkan opsi seri.',
            'Garis seperempat berakhiran .25 atau .75 cukup dipahami sebagai pemecahan 1.00 Unit menjadi dua bagian 0.50 Unit pada garis setengah dan garis bulat terdekat. Itulah alasan munculnya status Half-Win (menang setengah) atau Half-Loss (kalah setengah).',
          ],
          table: {
            caption: 'Panduan Cepat Skor Nyata untuk Asian Handicap & Over/Under',
            headers: ['Pilihan', 'Skor Akhir', 'Penjelasan', 'Hasil 1U'],
            rows: [
              ['Home -0.75 (0.5U di -0.5 & 0.5U di -1.0)', '2–0 (Menang 2 gol)', 'Kedua bagian menang', 'WIN'],
              ['Home -0.75 (0.5U di -0.5 & 0.5U di -1.0)', '1–0 (Menang 1 gol)', '-0.5 menang, -1.0 seri', 'HALF_WIN'],
              ['Home -0.75 (0.5U di -0.5 & 0.5U di -1.0)', '1–1 (Seri)', 'Kedua bagian kalah', 'LOSS'],
              ['Away +0.25 (0.5U di 0.0 & 0.5U di +0.5)', '1–1 (Seri)', '0.0 seri, +0.5 menang', 'HALF_WIN'],
              ['Over 2.25 (0.5U di 2.0 & 0.5U di 2.5)', '2–1 (3 gol)', 'Kedua bagian menang', 'WIN'],
              ['Over 2.25 (0.5U di 2.0 & 0.5U di 2.5)', '1–1 (2 gol)', '2.0 seri, 2.5 kalah', 'HALF_LOSS'],
              ['Under 2.75 (0.5U di 2.5 & 0.5U di 3.0)', '2–1 (3 gol)', '2.5 kalah, 3.0 seri', 'HALF_LOSS'],
            ],
          },
        },
        {
          heading: '3. Asian Over/Under (O/U) & 4. BTTS',
          paragraphs: [
            'Asian Over/Under (O/U) hanya melihat total gol gabungan kedua tim di garis 0.75 sampai 4.25 tanpa peduli siapa yang menang. Over 2.5 menang saat skor 2–1 (3 gol) dan kalah saat 1–1 (2 gol).',
            'Both Teams To Score (BTTS) adalah pilihan sederhana YES (kedua tim mencetak gol, mis. 1–1 atau 2–1) atau NO (minimal satu tim clean sheet, mis. 2–0 atau 0–0). Di SALMO, BTTS dijaga pada mode Riset/Shadow internal.',
          ],
          callout: {
            title: 'Tips untuk Pemula',
            body: 'Setiap kali melihat singkatan seperti ML, AH, +EV, CLV, atau HW di SALMO, cukup arahkan kursor (desktop) atau ketuk (HP) untuk melihat penjelasan instan dalam bahasa sehari-hari.',
          },
        },
      ],
    },
  },
  {
    slug: 'bankroll-and-risk-management-compounding',
    category: 'RISK & COMPOUNDING',
    publishDate: '2026-12-01',
    meta: {
      en: {
        title: 'Risk Management & Bankroll 101: Treating Football Edge Like Long-Term Compounding',
        excerpt: 'Why flat 1-unit sizing (1%–2% of dedicated bankroll), variance awareness, and patient discipline mirror institutional index-style thinking — with zero hype and zero guarantees.',
        readTime: '6 min read',
      },
      id: {
        title: 'Manajemen Risiko & Bankroll 101: Memandang Edge Sepak Bola Seperti Disiplin Compounding Jangka Panjang',
        excerpt: 'Mengapa ukuran flat 1-unit (1%–2% dari bankroll khusus), kesadaran varians, dan kesabaran jangka panjang melindungi modal — tanpa hype dan tanpa jaminan profit.',
        readTime: '6 mnt baca',
      },
      es: {
        title: 'Gestión de Banca y Riesgo 101: Disciplina de Largo Plazo con 1 Unidad Plana',
        excerpt: 'Por qué el tamaño fijo de 1 unidad (1%–2%) y el control de varianza superan a la emoción impulsiva.',
        readTime: '6 min',
      },
      'pt-br': {
        title: 'Gestão de Banca e Risco 101: Disciplina de Longo Prazo com 1 Unidade Fixa',
        excerpt: 'Entenda por que 1%–2% por unidade fixa protege contra a variância natural e evita perseguição de perdas.',
        readTime: '6 min',
      },
      tr: {
        title: 'Kasa ve Risk Yönetimi 101: Uzun Vadeli Disiplinli 1-Birim Yaklaşımı',
        excerpt: 'Sabit %1–%2 birim boyutlandırma, varyans gerçekliği ve kayıpları kovalamamanın önemi.',
        readTime: '6 dk',
      },
      it: {
        title: 'Gestione del Bankroll e del Rischio 101: Disciplina a 1 Unità Fissa nel Lungo Periodo',
        excerpt: 'Perché lo staking fisso all’1%–2% gestisce la varianza e previene scelte emotive.',
        readTime: '6 min',
      },
      de: {
        title: 'Bankroll- & Risikomanagement 101: Disziplinierte 1-Unit-Methodik statt Bauchgefühl',
        excerpt: 'Warum flaches 1%–2%-Sizing natürliche Varianz abfedert und langfristige Prozessdisziplin schafft.',
        readTime: '6 Min.',
      },
      fr: {
        title: 'Gestion de Bankroll & Risque 101 : La Discipline d’une Unité Fixe sur le Long Terme',
        excerpt: 'Pourquoi une mise fixe de 1%–2% protège contre la variance et élimine la chasse aux pertes.',
        readTime: '6 min',
      },
      vi: {
        title: 'Quản Trị Vốn & Rủi Ro 101: Tư Duy Kỷ Luật Dài Hạn Với 1 Đơn Vị Cố Định',
        excerpt: 'Tại sao giữ mức 1%–2% mỗi vị thế giúp vượt qua phương sai ngắn hạn và tránh gỡ gạc cảm tính.',
        readTime: '6 phút',
      },
      th: {
        title: 'การบริหารความเสี่ยงและงบประมาณ 101: วินัยระยะยาวด้วยขนาดคงที่ 1 หน่วย',
        excerpt: 'เหตุผลที่ขนาดคงที่ 1%–2% ช่วยรองรับความผันผวนตามธรรมชาติและป้องกันการไล่ตามผลขาดทุน',
        readTime: '6 นาที',
      },
    },
    sections: {
      en: [
        {
          heading: '1. Edge Without Risk Control Still Breaks Down',
          paragraphs: [
            'Most beginners think finding a good price is the hard part. In reality, sizing discipline is what determines whether a quantitative process survives long enough for math to play out.',
            'Even when a pricing signal carries a genuine +4% Expected Value at average odds near 2.85, losing 5 or 7 matches in a row is a completely normal statistical event. If someone puts 20% of their dedicated budget on one match — or doubles stakes after a loss ("chasing") — a routine cold streak causes irreversible damage.',
          ],
        },
        {
          heading: '2. Flat 1-Unit Staking (1%–2% Rule)',
          paragraphs: [
            'SALMO measures every public signal on an identical 1.00 Unit flat stake (and notes 0.50 U reference sizing for higher-variance odds >= 2.80). In disciplined risk management, 1.00 Unit typically represents 1% to 2% of a strictly ring-fenced analytical budget — never rent money, never borrowed funds.',
          ],
          table: {
            caption: 'How Flat 1-Unit Sizing Absorbs Normal Variance (Illustrative Example)',
            headers: ['Sizing Approach', '1 Unit Size', 'Impact of 5 Straight Losses', 'Outcome After Drawdown'],
            rows: [
              ['Disciplined Flat (1% / unit)', '1% of budget', '−5.0%', '95% intact; calm process continues'],
              ['Moderate Flat (2% / unit)', '2% of budget', '−10.0%', '90% intact; manageable swing'],
              ['Emotional Chasing / Martingale', 'Doubling after loss', '−31% to −100%', 'Blow-up risk before edge converges'],
            ],
          },
        },
        {
          heading: '3. Patient Institutional Discipline (Not Overnight Riches)',
          paragraphs: [
            'Think about the behavioral discipline behind patient long-term index investing (such as calmly holding a broad index like the S&P 500 across noisy weeks rather than panic-trading headlines). The analogy is strictly about temperament and time horizon — NOT a promise of stock-market safety or guaranteed returns.',
            'Sports analytics carries high short-term variance and drawdowns, and there are never guaranteed profits. The only sustainable mindset is measuring process quality over hundreds of matches: consistent positive Closing Line Value (CLV), fixed unit discipline, and zero emotional tilting.',
          ],
          callout: {
            title: 'Strict Compliance Reminder',
            body: 'SALMO provides independent quantitative analytics for informational and educational purposes only (18+). Nothing on SALMO is financial advice, investment management, or a guarantee of profit.',
          },
        },
      ],
      id: [
        {
          heading: '1. Edge Matematis Tanpa Kontrol Risiko Tetap Gagal',
          paragraphs: [
            'Banyak pemula mengira bagian tersulit adalah mencari sinyal yang tepat. Kenyataannya, disiplin ukuran posisi (sizing) lah yang menentukan apakah proses kuantitatif mampu bertahan cukup lama hingga matematika bekerja.',
            'Bahkan ketika sinyal memiliki Expected Value +4% yang valid di rata-rata odds 2.85, mengalami 5 atau 7 kekalahan beruntun adalah kejadian statistik yang sangat wajar. Jika seseorang mempertaruhkan 20% dana pada satu laga atau menggandakan nominal untuk "balas dendam" setelah kalah, fluktuasi normal saja sudah menghancurkan modal.',
          ],
        },
        {
          heading: '2. Aturan Staking Flat 1-Unit (1%–2%)',
          paragraphs: [
            'SALMO mencatat seluruh ledger publik secara seragam menggunakan 1.00 Unit flat (serta catatan referensi 0.50 U untuk odds varians tinggi >= 2.80). Dalam manajemen risiko yang sehat, 1.00 Unit idealnya hanya 1% hingga 2% dari anggaran terpisah — bukan uang kebutuhan pokok dan bukan dana pinjaman.',
          ],
          table: {
            caption: 'Perbandingan Dampak Varians 5 Kekalahan Beruntun (Ilustrasi)',
            headers: ['Pendekatan Sizing', 'Ukuran 1 Unit', 'Dampak 5 Kekalahan Beruntun', 'Kondisi Modal'],
            rows: [
              ['Flat Disiplin (1% / unit)', '1% anggaran', '−5.0%', '95% utuh; proses berjalan tenang'],
              ['Flat Moderat (2% / unit)', '2% anggaran', '−10.0%', '90% utuh; fluktuasi masih terukur'],
              ['Emosional / Martingale', 'Gandakan saat kalah', '−31% hingga −100%', 'Risiko habis sebelum sampel konvergen'],
            ],
          },
        },
        {
          heading: '3. Disiplin Sabar Jangka Panjang (Bukan Cepat Kaya)',
          paragraphs: [
            'Bayangkan disiplin mental investor jangka panjang yang tenang mengikuti indeks pasar seperti S&P 500 melintasi fluktuasi mingguan, alih-alih panik mengejar sensasi harian. Analogi ini murni tentang kesabaran dan horizon ratusan laga — BUKAN janji keamanan ataupun jaminan keuntungan.',
            'Analitik olahraga selalu memiliki varians dan drawdown nyata. Pola pikir yang sehat adalah menilai kualitas proses dari ratusan pertandingan: menjaga Closing Line Value (CLV) positif, ukuran unit tetap, dan nol keputusan emosional.',
          ],
          callout: {
            title: 'Pengingat Kepatuhan',
            body: 'SALMO menyediakan analitik kuantitatif independen murni untuk edukasi dan informasi (khusus 18+). Konten SALMO bukan nasihat keuangan dan tidak pernah menjamin keuntungan.',
          },
        },
      ],
    },
  },
  {
    slug: 'independent-analytics-not-a-tipster',
    category: 'TRANSPARENCY & INTEGRITY',
    publishDate: '2026-12-01',
    meta: {
      en: {
        title: 'Zero Bookmaker Ties, Pre-Kickoff SHA-256 Seals & Why Independent Data Matters',
        excerpt: 'How revenue-share affiliate tipsters profit when followers lose, why SALMO refuses bookmaker kickbacks, and how you can cryptographically audit every signal yourself.',
        readTime: '5 min read',
      },
      id: {
        title: 'Nol Afiliasi Bookmaker, Segel Pra-Kickoff SHA-256 & Mengapa Data Independen Itu Penting',
        excerpt: 'Cara kerja tipster afiliasi yang justru untung saat pengikutnya kalah, alasan SALMO menolak komisi bandar, dan cara mengaudit setiap sinyal sendiri.',
        readTime: '5 mnt baca',
      },
      es: {
        title: 'Cero Vínculos con Casas de Apuestas, Sellos SHA-256 y Datos Independientes',
        excerpt: 'Por qué SALMO rechaza comisiones de afiliación y sella cada pronóstico con SHA-256 antes del inicio.',
        readTime: '5 min',
      },
      'pt-br': {
        title: 'Zero Vínculos com Casas de Apostas, Selos SHA-256 e Dados Independentes',
        excerpt: 'Entenda o conflito de interesse dos tipsters afiliados e como auditar cada sinal no ledger da SALMO.',
        readTime: '5 min',
      },
      tr: {
        title: 'Sıfır Bahis Bürosu Bağlantısı, SHA-256 Mühürleri ve Bağımsız Verinin Önemi',
        excerpt: 'Gelir ortaklığıyla çalışan hesapların çıkar çatışması ve SALMO’nun şeffaf doğrulama standardı.',
        readTime: '5 dk',
      },
      it: {
        title: 'Zero Legami con Bookmaker, Sigilli SHA-256 e Perché i Dati Indipendenti Contano',
        excerpt: 'Il conflitto d’interessi dell’affiliazione e l’audit crittografico aperto su SALMO.',
        readTime: '5 min',
      },
      de: {
        title: 'Null Buchmacher-Verbindungen, SHA-256-Siegel & warum unabhängige Daten zählen',
        excerpt: 'Interessenkonflikte bei Affiliate-Tipstern und wie Sie jedes SALMO-Signal selbst prüfen.',
        readTime: '5 Min.',
      },
      fr: {
        title: 'Zéro Lien avec les Bookmakers, Scellement SHA-256 et Données Indépendantes',
        excerpt: 'Pourquoi les tipsters affiliés ont un conflit d’intérêts et comment auditer librement SALMO.',
        readTime: '5 min',
      },
      vi: {
        title: 'Không Liên Kết Nhà Cái, Niêm Phong SHA-256 & Giá Trị Của Dữ Liệu Độc Lập',
        excerpt: 'Xung đột lợi ích của tipster nhận hoa hồng và cách tự kiểm chứng từng tín hiệu trên SALMO.',
        readTime: '5 phút',
      },
      th: {
        title: 'ไร้พันธมิตรเว็บพนัน ผนึก SHA-256 ก่อนแข่ง และเหตุผลที่ข้อมูลอิสระสำคัญ',
        excerpt: 'ผลประโยชน์ทับซ้อนของสายแนะนำเว็บและวิธีตรวจสอบข้อมูล SALMO ด้วยตัวคุณเอง',
        readTime: '5 นาที',
      },
    },
    sections: {
      en: [
        {
          heading: '1. The Hidden Conflict Behind "Free" Affiliate Tipsters',
          paragraphs: [
            'Most free tipster channels on Telegram, X, and Instagram survive on bookmaker affiliate revenue-share contracts. Under standard rev-share deals, the tipster earns 25%–40% of their followers’ net losses.',
            'That business model creates a perverse incentive: promote reckless parlays, delete losing screenshots after full-time, and hype "guaranteed VIP locks" to keep users depositing.',
          ],
        },
        {
          heading: '2. SALMO’s Zero-Affiliation Independence Rule',
          paragraphs: [
            'SALMO has zero commercial affiliation, zero referral links, and zero revenue-share deals with any bookmaker. We are strictly an independent quantitative data and analytics publisher — not a gambling site.',
            'When bookmaker names like Pinnacle, Betfair Exchange, or Unibet appear inside SALMO’s line-shopping strip, they are purely neutral market-price benchmarks so you can see where pricing efficiency sits.',
          ],
        },
        {
          heading: '3. Don’t Trust Screenshots — Verify the SHA-256 Hash Yourself',
          paragraphs: [
            'Every published pick on SALMO is locked into PostgreSQL at least 15 minutes before kickoff with an append-only database trigger that blocks edits and deletions. Whether the ledger is up or in a drawdown, every settled pick stays public forever.',
            'Click any pick on our Verified Ledger or open our machine-readable `/api/public/proof` feed to run a browser-side WebCrypto SHA-256 verification check in one click.',
          ],
          callout: {
            title: 'Verify Right Now',
            body: 'Visit the Verified Ledger, open any settled or pending match proof page, and press "Verify SHA-256 in Browser" — zero login required.',
          },
        },
      ],
      id: [
        {
          heading: '1. Konflik Kepentingan di Balik Tipster Afiliasi "Gratis"',
          paragraphs: [
            'Sebagian besar kanal tipster gratis di Telegram, X, dan Instagram hidup dari skema bagi hasil afiliasi bookmaker. Dalam kontrak standar tersebut, tipster justru memperoleh komisi 25%–40% dari total kekalahan bersih pengikutnya.',
            'Model bisnis itu mendorong praktik merugikan: mempromosikan parlay berisiko ekstrem, diam-diam menghapus screenshot yang kalah setelah pertandingan usai, dan menjual janji palsu "pasti tembus".',
          ],
        },
        {
          heading: '2. Aturan Independensi Mutlak SALMO',
          paragraphs: [
            'SALMO memiliki nol afiliasi komersial, nol tautan referral, dan nol kontrak komisi dengan bookmaker mana pun. Kami murni penerbit data dan analitik kuantitatif independen — bukan situs judi.',
            'Nama bookmaker seperti Pinnacle, Betfair Exchange, atau Unibet muncul di SALMO semata-mata sebagai referensi harga pasar publik yang netral.',
          ],
        },
        {
          heading: '3. Jangan Percaya Screenshot — Verifikasi Hash SHA-256 Sendiri',
          paragraphs: [
            'Setiap sinyal publik SALMO dikunci di PostgreSQL minimal 15 menit sebelum kickoff menggunakan trigger database append-only yang memblokir edit dan penghapusan. Baik saat profit maupun drawdown, seluruh catatan tetap terbuka selamanya.',
            'Klik baris mana saja di Ledger Terverifikasi atau buka endpoint `/api/public/proof` untuk memeriksa integritas SHA-256 langsung di browser Anda dalam satu klik.',
          ],
          callout: {
            title: 'Audit Sekarang Juga',
            body: 'Buka Ledger Terverifikasi, klik halaman bukti pertandingan mana pun, lalu tekan "Verifikasi SHA-256 di Browser" — tanpa perlu login.',
          },
        },
      ],
    },
  },
];

export function getLaunchBlogPost(slug: string): LaunchBlogPost | undefined {
  return LAUNCH_BLOG_POSTS.find((p) => p.slug === slug);
}

export function getBlogSections(post: LaunchBlogPost, locale: AppLocale): BlogSection[] {
  return post.sections[locale] ?? post.sections.en;
}
