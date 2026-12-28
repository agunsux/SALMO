import type { AppLocale } from '@/i18n/locales';

export type QuantGuideSlug =
  | 'asian-handicap-quarter-lines'
  | 'closing-line-value-clv'
  | 'sha256-verifiable-ledger';

export interface GuideTable {
  caption: string;
  headers: string[];
  rows: string[][];
}

export interface GuideSection {
  heading: string;
  paragraphs: string[];
  formula?: string;
  table?: GuideTable;
}

export interface GuideFaq {
  question: string;
  answer: string;
}

export interface LocalizedGuideMeta {
  title: string;
  summary: string;
  readTime: string;
}

export interface QuantGuide {
  slug: QuantGuideSlug;
  badge: string;
  datePublished: string;
  dateModified: string;
  meta: Record<AppLocale, LocalizedGuideMeta>;
  sections: { en: GuideSection[]; id: GuideSection[] };
  faqs: { en: GuideFaq[]; id: GuideFaq[] };
}

export const QUANT_GUIDES: ReadonlyArray<QuantGuide> = [
  {
    slug: 'asian-handicap-quarter-lines',
    badge: 'ASIAN LINES · 5-OUTCOME MATH',
    datePublished: '2026-12-01',
    dateModified: '2026-12-01',
    meta: {
      en: {
        title: 'Asian Handicap & Quarter-Line Totals (0.25, 0.75, 1.75, 2.25) Complete Math Guide',
        summary: 'Exact 5-outcome settlement mechanics (WIN, HALF_WIN, PUSH, HALF_LOSS, LOSS) and 1-Unit expected value math for split Asian Handicap and Asian Goal Lines.',
        readTime: '6 min read',
      },
      id: {
        title: 'Panduan Lengkap Garis Seperempat Asian Handicap & Total Gol (0.25, 0.75, 1.75, 2.25)',
        summary: 'Mekanika penyelesaian 5-hasil eksak (WIN, HALF_WIN, PUSH, HALF_LOSS, LOSS) dan perhitungan Expected Value 1-Unit untuk garis pecahan Asia.',
        readTime: '6 mnt baca',
      },
      es: {
        title: 'Guía Matemática de Hándicap Asiático y Líneas de Cuarto (0.25, 0.75, 1.75, 2.25)',
        summary: 'Liquidación exacta en 5 resultados y cálculo de valor esperado (EV) a 1 unidad para líneas asiáticas divididas.',
        readTime: '6 min',
      },
      'pt-br': {
        title: 'Guia Completo de Handicap Asiático e Linhas de Quarto (0.25, 0.75, 1.75, 2.25)',
        summary: 'Mecânica exata de 5 desfechos e matemática de Valor Esperado (EV) em 1 unidade para linhas asiáticas divididas.',
        readTime: '6 min',
      },
      tr: {
        title: 'Asya Handikabı ve Çeyrek Gol Çizgileri (0.25, 0.75, 1.75, 2.25) Matematik Rehberi',
        summary: 'Bölünmüş Asya çizgileri için 5 sonuçlu (WIN, HALF_WIN, PUSH, HALF_LOSS, LOSS) kesin hesaplama ve 1-Birim EV formülü.',
        readTime: '6 dk',
      },
      it: {
        title: 'Guida Completa agli Asian Handicap e Linee di Quarto (0.25, 0.75, 1.75, 2.25)',
        summary: 'Regolamento esatto a 5 esiti e calcolo dell’Expected Value (EV) a 1 unità per handicap e totali asiatici frazionati.',
        readTime: '6 min',
      },
      de: {
        title: 'Asian Handicap & Viertel-Torlinien (0.25, 0.75, 1.75, 2.25): Komplette Mathematik',
        summary: 'Exakte 5-Ergebnis-Abrechnung (WIN, HALF_WIN, PUSH, HALF_LOSS, LOSS) und 1-Unit-EV-Formeln für geteilte asiatische Linien.',
        readTime: '6 Min.',
      },
      fr: {
        title: 'Guide Complet Handicap Asiatique et Lignes de Quart (0.25, 0.75, 1.75, 2.25)',
        summary: 'Règlement exact à 5 issues et calcul d’Espérance de Gain (+EV) sur 1 unité pour les lignes asiatiques fractionnées.',
        readTime: '6 min',
      },
      vi: {
        title: 'Hướng Dẫn Toán Học Kèo Chấp Châu Á & Tài Xỉu 1/4 (0.25, 0.75, 1.75, 2.25)',
        summary: 'Cơ chế quyết toán 5 kết quả chính xác và công thức Expected Value 1 đơn vị cho các mốc kèo chia đôi châu Á.',
        readTime: '6 phút',
      },
      th: {
        title: 'คู่มือคณิตศาสตร์แฮนดิแคปเอเชียและสกอร์สูงต่ำควบ (0.25, 0.75, 1.75, 2.25)',
        summary: 'กลไกการตัดสิน 5 สถานะและสมการ Expected Value ต่อ 1 หน่วยสำหรับราคาควบเอเชียอย่างแม่นยำ',
        readTime: '6 นาที',
      },
    },
    sections: {
      en: [
        {
          heading: '1. What a Quarter Line Actually Splits',
          paragraphs: [
            'Every Asian quarter line ending in .25 or .75 splits a 1.00 Unit flat stake evenly into two 0.50 Unit sub-positions on the two nearest half-goal and integer lines. For example, Over 2.25 puts 0.50 U on Over 2.0 and 0.50 U on Over 2.5; Home -0.75 puts 0.50 U on Home -0.5 and 0.50 U on Home -1.0.',
            'Because one half can push (0.00 U) while the other half wins (+0.50 × (O − 1)) or loses (−0.50 U), Asian markets produce 5 exact settlement states rather than binary win/loss outcomes.',
          ],
          formula: 'PnL(1U) = WIN: +(O − 1) | HALF_WIN: +(O − 1)/2 | PUSH: 0 | HALF_LOSS: −0.50 | LOSS: −1.00',
        },
        {
          heading: '2. Exact 5-Outcome Settlement Reference Table (at 2.00 Decimal Odds)',
          paragraphs: [
            'The table below matches SALMO’s production settlement engine (`pipelines/scanner/pricing.py` and `src/lib/ledger/settlement.ts`) to the eighth decimal place.',
          ],
          table: {
            caption: 'Quarter-Line 1.00 U Settlement Outcomes at Decimal Odds 2.00',
            headers: ['Market & Line', 'Match Score', 'Sub-Line A (0.50 U)', 'Sub-Line B (0.50 U)', 'Net 1U Status & PnL'],
            rows: [
              ['AH Home -0.75', 'Home wins by 2+ (2–0)', 'WIN (+0.50 U)', 'WIN (+0.50 U)', 'WIN (+1.00 U)'],
              ['AH Home -0.75', 'Home wins by 1 (1–0)', 'WIN (+0.50 U)', 'PUSH (0.00 U)', 'HALF_WIN (+0.50 U)'],
              ['AH Home -0.75', 'Draw or Away win (1–1)', 'LOSS (−0.50 U)', 'LOSS (−0.50 U)', 'LOSS (−1.00 U)'],
              ['Asian O/U Over 2.25', '3+ total goals (2–1)', 'WIN (+0.50 U)', 'WIN (+0.50 U)', 'WIN (+1.00 U)'],
              ['Asian O/U Over 2.25', 'Exactly 2 goals (1–1)', 'PUSH (0.00 U)', 'LOSS (−0.50 U)', 'HALF_LOSS (−0.50 U)'],
              ['Asian O/U Over 2.25', '0–1 total goals (1–0)', 'LOSS (−0.50 U)', 'LOSS (−0.50 U)', 'LOSS (−1.00 U)'],
            ],
          },
        },
        {
          heading: '3. Why Split-Line EV Requires Risk-Adjusted Probability',
          paragraphs: [
            'Treating a quarter line as a naive binary coin flip distorts Expected Value because PUSH and HALF outcomes alter capital at risk. SALMO evaluates the exact 5-outcome probability mass (W, HW, P, HL, L) from a Dixon-Coles bivariate score matrix and computes EV per unit at risk against de-vigged Pinnacle sharp anchors.',
          ],
          formula: 'EV_exact = (O − 1)·(P_W + 0.5·P_HW) − (P_L + 0.5·P_HL)',
        },
      ],
      id: [
        {
          heading: '1. Cara Kerja Pembagian Garis Seperempat (.25 & .75)',
          paragraphs: [
            'Setiap garis seperempat Asia yang berakhiran .25 atau .75 memecah taruhan flat 1.00 Unit secara merata menjadi dua sub-posisi 0.50 Unit pada garis bulat dan garis setengah terdekat. Contohnya, Over 2.25 menempatkan 0.50 U pada Over 2.0 dan 0.50 U pada Over 2.5; Home -0.75 menempatkan 0.50 U pada Home -0.5 dan 0.50 U pada Home -1.0.',
            'Karena satu bagian dapat berakhir seri/push (0.00 U) sementara bagian lainnya menang atau kalah, pasar Asia menghasilkan 5 status penyelesaian eksak: WIN, HALF_WIN, PUSH, HALF_LOSS, dan LOSS.',
          ],
          formula: 'PnL(1U) = WIN: +(O − 1) | HALF_WIN: +(O − 1)/2 | PUSH: 0 | HALF_LOSS: −0.50 | LOSS: −1.00',
        },
        {
          heading: '2. Tabel Referensi Penyelesaian 5-Hasil (pada Odds Desimal 2.00)',
          paragraphs: [
            'Tabel berikut identik dengan mesin penyelesaian produksi SALMO (`pipelines/scanner/pricing.py` dan `src/lib/ledger/settlement.ts`).',
          ],
          table: {
            caption: 'Hasil Penyelesaian 1.00 U Garis Seperempat pada Odds 2.00',
            headers: ['Pasar & Garis', 'Skor Akhir', 'Sub-Garis A (0.50 U)', 'Sub-Garis B (0.50 U)', 'Status & PnL 1U'],
            rows: [
              ['AH Home -0.75', 'Tuan rumah menang 2+ (2–0)', 'WIN (+0.50 U)', 'WIN (+0.50 U)', 'WIN (+1.00 U)'],
              ['AH Home -0.75', 'Tuan rumah menang 1 (1–0)', 'WIN (+0.50 U)', 'PUSH (0.00 U)', 'HALF_WIN (+0.50 U)'],
              ['AH Home -0.75', 'Seri atau Tamu menang (1–1)', 'LOSS (−0.50 U)', 'LOSS (−0.50 U)', 'LOSS (−1.00 U)'],
              ['Asian O/U Over 2.25', 'Total 3+ gol (2–1)', 'WIN (+0.50 U)', 'WIN (+0.50 U)', 'WIN (+1.00 U)'],
              ['Asian O/U Over 2.25', 'Tepat 2 gol (1–1)', 'PUSH (0.00 U)', 'LOSS (−0.50 U)', 'HALF_LOSS (−0.50 U)'],
              ['Asian O/U Over 2.25', 'Total 0–1 gol (1–0)', 'LOSS (−0.50 U)', 'LOSS (−0.50 U)', 'LOSS (−1.00 U)'],
            ],
          },
        },
        {
          heading: '3. Mengapa EV Garis Pecahan Membutuhkan Probabilitas 5-Hasil',
          paragraphs: [
            'Menghitung garis seperempat seperti pasar biner biasa akan mendistorsi Expected Value karena status PUSH dan HALF mengubah modal efektif yang berisiko. SALMO menghitung distribusi 5-hasil (W, HW, P, HL, L) dari matriks skor Dixon-Coles terhadap patokan de-vigged Pinnacle.',
          ],
          formula: 'EV_exact = (O − 1)·(P_W + 0.5·P_HW) − (P_L + 0.5·P_HL)',
        },
      ],
    },
    faqs: {
      en: [
        {
          question: 'What happens if a match ends with 2 goals on Over 2.25?',
          answer: 'Half of your 1.00 U stake (on Over 2.0) pushes and returns 0.00 U, while the other half (on Over 2.5) loses −0.50 U. Your net result is HALF_LOSS (−0.50 U).',
        },
        {
          question: 'How does SALMO calculate Win Rate when HALF_WIN or PUSH occurs?',
          answer: 'In `v_salmo_ledger_kpis`, full WIN counts as 1.0, HALF_WIN counts as 0.5, and VOID/PENDING rows are excluded from staked units so flat ROI and win rate remain mathematically transparent.',
        },
      ],
      id: [
        {
          question: 'Apa yang terjadi jika pertandingan berakhir 2 gol pada Over 2.25?',
          answer: 'Setengah stake 1.00 U (di Over 2.0) seri/push (0.00 U), sementara setengah lainnya (di Over 2.5) kalah −0.50 U. Hasil bersihnya adalah HALF_LOSS (−0.50 U).',
        },
        {
          question: 'Bagaimana SALMO menghitung Win Rate saat ada HALF_WIN atau PUSH?',
          answer: 'Di `v_salmo_ledger_kpis`, WIN penuh bernilai 1.0, HALF_WIN bernilai 0.5, dan status VOID/PENDING dikeluarkan dari total unit agar ROI flat selalu akurat.',
        },
      ],
    },
  },
  {
    slug: 'closing-line-value-clv',
    badge: 'PINNACLE BENCHMARK · CLV',
    datePublished: '2026-12-01',
    dateModified: '2026-12-01',
    meta: {
      en: {
        title: 'Closing Line Value (CLV): Why Beating the Pinnacle Close Beats Short-Term Win Rate',
        summary: 'Why 20-bet win rates are dominated by variance, how Pinnacle closing odds aggregate global information, and how SALMO audits CLV automatically at zero API quota.',
        readTime: '5 min read',
      },
      id: {
        title: 'Closing Line Value (CLV): Mengapa Mengalahkan Penutupan Pinnacle Lebih Penting dari Win Rate Jangka Pendek',
        summary: 'Mengapa win rate sampel kecil didominasi varians, cara odds penutupan Pinnacle mencerminkan informasi pasar global, dan audit CLV otomatis tanpa kuota di SALMO.',
        readTime: '5 mnt baca',
      },
      es: {
        title: 'Closing Line Value (CLV): Por qué superar el cierre de Pinnacle importa más que el acierto a corto plazo',
        summary: 'Cómo la línea de cierre de Pinnacle refleja la probabilidad real del mercado y por qué el CLV predice la rentabilidad a largo plazo.',
        readTime: '5 min',
      },
      'pt-br': {
        title: 'Closing Line Value (CLV): Por que superar o fechamento da Pinnacle vence o win rate de curto prazo',
        summary: 'Entenda a variância em amostras pequenas e como o SALMO audita o CLV contra o fechamento sem margem da Pinnacle.',
        readTime: '5 min',
      },
      tr: {
        title: 'Closing Line Value (CLV): Pinnacle Kapanışını Geçmek Neden Kısa Vadeli Kazanma Oranından Üstündür?',
        summary: 'Küçük örneklem varyansı, Pinnacle kapanış olasılıkları ve SALMO’nun sıfır kotalı CLV doğrulama mimarisi.',
        readTime: '5 dk',
      },
      it: {
        title: 'Closing Line Value (CLV): Perché battere la chiusura di Pinnacle conta più del win rate nel breve periodo',
        summary: 'Varianza su piccoli campioni, efficienza della chiusura Pinnacle e monitoraggio CLV trasparente su SALMO.',
        readTime: '5 min',
      },
      de: {
        title: 'Closing Line Value (CLV): Warum der Pinnacle-Schlusskurs kurzfristige Trefferquoten schlägt',
        summary: 'Varianz kleiner Stichproben, De-Vigging der Pinnacle-Schlussquote und automatische CLV-Telemetrie bei SALMO.',
        readTime: '5 Min.',
      },
      fr: {
        title: 'Closing Line Value (CLV) : Pourquoi battre la clôture Pinnacle prime sur le taux de réussite court terme',
        summary: 'Variance des petits échantillons, efficience des cotes de clôture Pinnacle et audit CLV automatisé sur SALMO.',
        readTime: '5 min',
      },
      vi: {
        title: 'Closing Line Value (CLV): Vì sao đánh bại kèo đóng Pinnacle quan trọng hơn tỷ lệ thắng ngắn hạn',
        summary: 'Phương sai mẫu nhỏ, xác suất thực từ kèo đóng Pinnacle và cách SALMO tự động đối chiếu CLV.',
        readTime: '5 phút',
      },
      th: {
        title: 'Closing Line Value (CLV): ทำไมการชนะราคาปิด Pinnacle จึงสำคัญกว่าอัตราชนะระยะสั้น',
        summary: 'ความผันผวนของกลุ่มตัวอย่างขนาดเล็ก ประสิทธิภาพราคาปิด Pinnacle และการวัดผล CLV อัตโนมัติของ SALMO',
        readTime: '5 นาที',
      },
    },
    sections: {
      en: [
        {
          heading: '1. Why Short-Term Win Rate Misleads Analysts',
          paragraphs: [
            'At average decimal odds of 2.80–3.20, a mathematically sound +4% edge strategy still loses roughly two-thirds of individual matches. Over a 10- or 20-bet window, standard deviation dwarfs expected edge — meaning a negative 10-bet run does not refute an edge, and a 7-of-8 heater does not prove one.',
            'Closing Line Value (CLV) solves this small-sample noise problem by measuring your sealed price against the market’s most liquid, sharpest pre-kickoff price right before match start.',
          ],
          formula: 'CLV (%) = (p_close_fair × O_sealed − 1) × 100',
        },
        {
          heading: '2. Why Pinnacle Closing Odds Serve as the Sharp Anchor',
          paragraphs: [
            'High-limit sharp bookmakers (especially Pinnacle) accept institutional volume and adjust lines dynamically up to kickoff. Once bookmaker margin (overround) is removed using Shin (3-way ML) or Power (2-way Asian) de-vigging, Pinnacle’s closing implied probability is the closest empirical approximation to true match probability.',
          ],
          table: {
            caption: 'Sample Size Needed to Distinguish Skill from Noise (CLV vs Realized PnL)',
            headers: ['Metric', 'Signal-to-Noise Horizon', 'What It Measures', 'SALMO Audit Source'],
            rows: [
              ['Mean CLV (%)', '~30–50 settled picks', 'Execution price vs sharp close', 'Zero-quota Pinnacle `/historical-odds`'],
              ['Flat 1U Yield (%)', '~150–300+ settled picks', 'Realized financial return', 'Immutable `v_salmo_ledger_kpis`'],
              ['Live Proof Snapshot', 'See /api/v1/proof', 'Current aggregate CLV & Brier (never mixed w/ historical audits)', 'Immutable `v_salmo_ledger_kpis`'],
            ],
          },
        },
        {
          heading: '3. Brutal Honesty on Live Sample Sizes',
          paragraphs: [
            'SALMO never blends historical walk-forward backtests with live forward ledger numbers, and never hides drawdowns. Every league badge stays explicitly marked as Building Track Record until live SHA-256 settlements cross empirical sample gates.',
          ],
        },
      ],
      id: [
        {
          heading: '1. Mengapa Win Rate Jangka Pendek Sering Menipu',
          paragraphs: [
            'Pada rata-rata odds desimal 2.80–3.20, strategi +EV yang benar secara matematis tetap bisa mengalami kekalahan pada sekitar dua pertiga pertandingan individual. Dalam sampel kecil (10–20 laga), standar deviasi jauh lebih besar daripada edge teoritis.',
            'Closing Line Value (CLV) mengatasi kebisingan sampel kecil ini dengan mengukur apakah odds yang Anda segel lebih baik daripada probabilitas adil pasar sharp tepat sebelum kickoff.',
          ],
          formula: 'CLV (%) = (p_close_fair × O_sealed − 1) × 100',
        },
        {
          heading: '2. Mengapa Penutupan Pinnacle Menjadi Patokan Sharp',
          paragraphs: [
            'Bookmaker sharp berlimit tinggi seperti Pinnacle menyerap likuiditas institusional hingga detik kickoff. Setelah margin dihapus menggunakan metode Shin (3-way ML) atau Power (2-way Asian), probabilitas penutupan Pinnacle menjadi pendekatan terbaik terhadap probabilitas sejati pertandingan.',
          ],
          table: {
            caption: 'Horizon Sampel: CLV vs Realized PnL',
            headers: ['Metrik', 'Horizon Sinyal', 'Yang Diukur', 'Sumber Audit SALMO'],
            rows: [
              ['Mean CLV (%)', '~30–50 pick terselesaikan', 'Harga eksekusi vs penutupan sharp', 'Pinnacle `/historical-odds` (0 kuota)'],
              ['Flat 1U Yield (%)', '~150–300+ pick terselesaikan', 'Imbal hasil aktual 1-unit', '`v_salmo_ledger_kpis` immutable'],
              ['Snapshot Proof Live', 'Lihat /api/v1/proof', 'CLV & Brier agregat terkini (tidak dicampur audit historis)', '`v_salmo_ledger_kpis` immutable'],
            ],
          },
        },
        {
          heading: '3. Kejujuran Kuantitatif pada Sampel Live',
          paragraphs: [
            'SALMO tidak pernah mencampur hasil backtest historis dengan PnL live dan tidak pernah menyembunyikan drawdown. Setiap liga menampilkan status Building Track Record sampai sampel live tersegel SHA-256 melewati ambang statistik.',
          ],
        },
      ],
    },
    faqs: {
      en: [
        {
          question: 'Can a losing pick still have positive CLV?',
          answer: 'Yes. If you sealed 2.20 when Pinnacle closed at 1.98 fair (50.5% probability), you captured +11.1% CLV regardless of whether a single 90-minute match ended in an upset. Consistently positive CLV drives long-run yield.',
        },
        {
          question: 'Does SALMO consume API quota to fetch closing CLV?',
          answer: 'No. SALMO fetches closing Pinnacle ticks from OddsPapi `/v4/historical-odds` (0 monthly quota) or archived canonical Pinnacle closes during daily H+1 settlement.',
        },
      ],
      id: [
        {
          question: 'Apakah pick yang kalah tetap bisa memiliki CLV positif?',
          answer: 'Ya. Jika Anda menyegel odds 2.20 sementara harga fair penutupan Pinnacle turun ke 1.98, Anda tetap mencatat CLV positif terlepas dari varians hasil satu pertandingan 90 menit.',
        },
        {
          question: 'Apakah pengambilan CLV menghabiskan kuota API SALMO?',
          answer: 'Tidak. SALMO mengambil tick penutupan Pinnacle melalui endpoint `/v4/historical-odds` (0 kuota bulanan) atau arsip kanonik Pinnacle saat settlement H+1.',
        },
      ],
    },
  },
  {
    slug: 'sha256-verifiable-ledger',
    badge: 'CRYPTOGRAPHIC INTEGRITY · SHA-256',
    datePublished: '2026-12-01',
    dateModified: '2026-12-01',
    meta: {
      en: {
        title: 'How SHA-256 Pre-Kickoff Sealing Makes SALMO’s 1-Unit Ledger Tamper-Proof',
        summary: 'Inside the PostgreSQL append-only trigger, canonical pipe-delimited SHA-256 payload, and client-side WebCrypto verifier anyone can audit in one click.',
        readTime: '5 min read',
      },
      id: {
        title: 'Cara Segel Pra-Kickoff SHA-256 Menjadikan Ledger 1-Unit SALMO Anti-Manipulasi',
        summary: 'Mengenal trigger append-only PostgreSQL, payload kanonik SHA-256, dan verifikator WebCrypto di browser yang dapat diaudit siapa saja dalam satu klik.',
        readTime: '5 mnt baca',
      },
      es: {
        title: 'Cómo el Sellado Pre-Partido SHA-256 Hace Inmutable el Registro de 1 Unidad de SALMO',
        summary: 'Trigger append-only en PostgreSQL, payload canónico SHA-256 y verificación WebCrypto en el navegador.',
        readTime: '5 min',
      },
      'pt-br': {
        title: 'Como o Selo Pré-Jogo SHA-256 Torna o Ledger de 1 Unidade da SALMO Inviolável',
        summary: 'Entenda o trigger append-only no PostgreSQL, o payload canônico SHA-256 e a verificação WebCrypto no navegador.',
        readTime: '5 min',
      },
      tr: {
        title: 'Maç Öncesi SHA-256 Mühürleme SALMO’nun 1-Birim Defterini Nasıl Değiştirilemez Kılar?',
        summary: 'PostgreSQL append-only tetikleyicisi, kanonik SHA-256 yükü ve tarayıcı içi WebCrypto doğrulama mimarisi.',
        readTime: '5 dk',
      },
      it: {
        title: 'Come il Sigillo Pre-Match SHA-256 Rende Immutabile il Ledger 1-Unità di SALMO',
        summary: 'Trigger append-only PostgreSQL, payload canonico SHA-256 e verifica WebCrypto lato browser.',
        readTime: '5 min',
      },
      de: {
        title: 'Wie SHA-256-Pre-Kickoff-Siegel das 1-Unit-Ledger von SALMO manipulationssicher machen',
        summary: 'PostgreSQL Append-Only-Trigger, kanonische SHA-256-Payload und clientseitige WebCrypto-Prüfung.',
        readTime: '5 Min.',
      },
      fr: {
        title: 'Comment le Scellement Pré-Match SHA-256 Rend le Registre 1-Unité SALMO Infalsifiable',
        summary: 'Trigger append-only PostgreSQL, payload canonique SHA-256 et vérificateur WebCrypto dans le navigateur.',
        readTime: '5 min',
      },
      vi: {
        title: 'Cách Niêm Phong SHA-256 Trước Giờ Bóng Lăn Giúp Sổ Cái 1-Đơn Vị SALMO Chống Chỉnh Sửa',
        summary: 'Cơ chế trigger append-only PostgreSQL, chuỗi payload chuẩn hóa SHA-256 và xác minh WebCrypto trên trình duyệt.',
        readTime: '5 phút',
      },
      th: {
        title: 'การผนึก SHA-256 ก่อนแข่งทำให้บัญชี 1 หน่วยของ SALMO แก้ไขย้อนหลังไม่ได้อย่างไร',
        summary: 'เจาะลึกทริกเกอร์ append-only บน PostgreSQL โครงสร้าง SHA-256 และการตรวจสอบผ่าน WebCrypto ในเบราว์เซอร์',
        readTime: '5 นาที',
      },
    },
    sections: {
      en: [
        {
          heading: '1. Why Tipster Spreadsheets Cannot Be Trusted',
          paragraphs: [
            'Most sports analytics sites publish editable spreadsheets or delete losing predictions quietly after full-time. Without a cryptographic commitment logged strictly before kickoff, historical win-rate claims are impossible to verify independently.',
          ],
        },
        {
          heading: '2. Database-Enforced Pre-Kickoff Immutability',
          paragraphs: [
            'Every SALMO signal is inserted into `public.salmo_picks_ledger` at least 15 minutes before `kickoff_utc`. A PostgreSQL `BEFORE INSERT OR UPDATE OR DELETE` trigger (`public.salmo_guard_sealed_pick`) enforces three hard invariants at the database kernel level:',
          ],
          formula: 'seal_hash = SHA256(fixture_key | league | kickoff_utc | market | line | selection | book | odds | fair_prob | ev_pct | sealed_at | ...)',
          table: {
            caption: 'Three Database-Kernel Integrity Guarantees',
            headers: ['Invariant', 'Enforced By', 'Effect'],
            rows: [
              ['Pre-Kickoff Lock', 'Trigger CHECK `kickoff_utc > clock_timestamp() + 15m`', 'Impossible to insert retroactive post-match picks'],
              ['Append-Only', 'Trigger blocks `DELETE` & immutable field `UPDATE`', 'Odds, selection, line, and seal hash can never be edited'],
              ['Single Settlement', 'Trigger allows exactly one `PENDING -> settled` write', 'Results and 1U PnL lock permanently once settled'],
            ],
          },
        },
        {
          heading: '3. Verify Any Pick Yourself in 1 Click',
          paragraphs: [
            'Open any match proof page on SALMO or click any row in the Public Verified Ledger and press “Verify SHA-256 in Browser”. Your browser computes `crypto.subtle.digest("SHA-256", payload)` locally and checks both exact hash equality and `sealed_at < kickoff_utc`.',
          ],
        },
      ],
      id: [
        {
          heading: '1. Mengapa Spreadsheet Tipster Tidak Dapat Diverifikasi',
          paragraphs: [
            'Sebagian besar situs prediksi menerbitkan catatan yang bisa diedit atau diam-diam menghapus prediksi kalah setelah pertandingan usai. Tanpa komitmen kriptografi yang dicatat sebelum kickoff, klaim profit sulit dibuktikan.',
          ],
        },
        {
          heading: '2. Imutabilitas Pra-Kickoff di Level Database',
          paragraphs: [
            'Setiap sinyal SALMO dimasukkan ke `public.salmo_picks_ledger` minimal 15 menit sebelum `kickoff_utc`. Trigger PostgreSQL (`public.salmo_guard_sealed_pick`) mengunci tiga aturan mutlak di level kernel database:',
          ],
          formula: 'seal_hash = SHA256(fixture_key | league | kickoff_utc | market | line | selection | book | odds | fair_prob | ev_pct | sealed_at | ...)',
          table: {
            caption: 'Tiga Jaminan Integritas di Level Database',
            headers: ['Aturan', 'Penegak', 'Dampak'],
            rows: [
              ['Kunci Pra-Kickoff', 'Trigger `kickoff_utc > clock_timestamp() + 15m`', 'Mustahil menyisipkan prediksi setelah laga mulai'],
              ['Append-Only', 'Trigger menolak `DELETE` & edit kolom prediksi', 'Odds, pilihan, garis, dan hash tidak bisa diubah'],
              ['Settlement Tunggal', 'Hanya satu transisi `PENDING -> settled`', 'Skor akhir dan PnL 1U terkunci permanen'],
            ],
          },
        },
        {
          heading: '3. Audit Sendiri di Browser dalam 1 Klik',
          paragraphs: [
            'Buka halaman bukti pertandingan mana saja atau klik baris di Ledger Publik lalu tekan “Verifikasi SHA-256 di Browser”. Browser Anda menghitung `crypto.subtle.digest("SHA-256", payload)` secara lokal dan memastikan `sealed_at < kickoff_utc`.',
          ],
        },
      ],
    },
    faqs: {
      en: [
        {
          question: 'Can SALMO admins delete a losing pick from Supabase?',
          answer: 'No. The `salmo_guard_sealed_pick` trigger raises an exception on any `DELETE` or attempt to alter sealed prediction fields, and `service_role` has no `DELETE` privilege on `public.salmo_picks_ledger`.',
        },
        {
          question: 'Where can external bots or researchers fetch the raw verification feed?',
          answer: 'Call `GET /api/public/proof` for a machine-readable JSON snapshot of live KPIs, walk-forward benchmark metadata, and the latest 10 SHA-256 sealed hashes.',
        },
      ],
      id: [
        {
          question: 'Apakah admin SALMO bisa menghapus pick yang kalah?',
          answer: 'Tidak. Trigger `salmo_guard_sealed_pick` menolak semua perintah `DELETE` atau perubahan kolom tersegel, dan `service_role` tidak memiliki hak `DELETE` pada tabel ledger.',
        },
        {
          question: 'Di mana peneliti atau bot dapat mengambil feed verifikasi JSON?',
          answer: 'Akses `GET /api/public/proof` untuk snapshot JSON resmi berisi KPI live, tolok ukur audit walk-forward, dan 10 hash SHA-256 terbaru.',
        },
      ],
    },
  },
];

export function getQuantGuide(slug: string): QuantGuide | undefined {
  return QUANT_GUIDES.find((g) => g.slug === slug);
}

export function getGuideSections(guide: QuantGuide, locale: AppLocale): GuideSection[] {
  return locale === 'id' ? guide.sections.id : guide.sections.en;
}

export function getGuideFaqs(guide: QuantGuide, locale: AppLocale): GuideFaq[] {
  return locale === 'id' ? guide.faqs.id : guide.faqs.en;
}
