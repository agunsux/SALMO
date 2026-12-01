import { normalizeLocale, type AppLocale } from '@/i18n/locales';

export type SubscriberChannel = 'email' | 'telegram' | 'whatsapp';
export type SubscriberIntent = 'weekly_digest' | 'pro_early_access' | 'api_waitlist';

export interface ValidatedSubscriptionInput {
  email: string;
  locale: AppLocale;
  country_code: string | null;
  channel_preference: SubscriberChannel;
  intent: SubscriberIntent;
  source_path: string | null;
}

export type ValidationResult =
  | { ok: true; data: ValidatedSubscriptionInput }
  | { ok: false; code: 'INVALID_JSON' | 'BOT_DETECTED' | 'INVALID_EMAIL' | 'RATE_LIMITED'; status: number; message: string };

const EMAIL_RE = /^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/i;
const VALID_CHANNELS: ReadonlySet<SubscriberChannel> = new Set(['email', 'telegram', 'whatsapp']);
const VALID_INTENTS: ReadonlySet<SubscriberIntent> = new Set([
  'weekly_digest',
  'pro_early_access',
  'api_waitlist',
]);

const SUCCESS_MESSAGES: Record<AppLocale, Record<SubscriberIntent, string>> = {
  en: {
    weekly_digest: 'Subscribed. You will receive the weekly SHA-256 audited ledger digest & early free picks.',
    pro_early_access: 'Early-access spot reserved with your regional PPP rate locked. No card required.',
    api_waitlist: 'Added to the quantitative API waitlist. We will notify you before opening access.',
  },
  id: {
    weekly_digest: 'Berhasil terdaftar. Anda akan menerima ringkasan audit ledger SHA-256 mingguan & prediksi gratis lebih awal.',
    pro_early_access: 'Akses awal terdaftar dengan kunci harga PPP lokal Anda. Tanpa kartu kredit.',
    api_waitlist: 'Masuk daftar tunggu API kuantitatif. Kami akan menghubungi sebelum akses dibuka.',
  },
  es: {
    weekly_digest: 'Suscripción confirmada. Recibirás el resumen semanal auditado con SHA-256 y picks gratuitos.',
    pro_early_access: 'Plaza de acceso anticipado reservada con tu tarifa regional PPP. Sin tarjeta.',
    api_waitlist: 'Añadido a la lista de espera de la API cuantitativa.',
  },
  'pt-br': {
    weekly_digest: 'Inscrição confirmada. Você receberá o resumo semanal auditado com SHA-256 e picks gratuitos.',
    pro_early_access: 'Vaga de acesso antecipado reservada com sua tarifa PPP regional. Sem cartão.',
    api_waitlist: 'Adicionado à lista de espera da API quantitativa.',
  },
  tr: {
    weekly_digest: 'Kaydınız tamamlandı. Haftalık SHA-256 denetimli defter özeti ve ücretsiz seçimler e-postanıza gelecek.',
    pro_early_access: 'Bölgesel PPP fiyat kilidiyle erken erişim kaydınız alındı. Kart gerekmez.',
    api_waitlist: 'Kantitatif API bekleme listesine eklendiniz.',
  },
  it: {
    weekly_digest: 'Iscrizione confermata. Riceverai il riepilogo settimanale verificato SHA-256 e i pick gratuiti.',
    pro_early_access: 'Accesso anticipato riservato con tariffa regionale PPP bloccata. Nessuna carta richiesta.',
    api_waitlist: 'Inserito nella lista d’attesa API quantitativa.',
  },
  de: {
    weekly_digest: 'Angemeldet. Sie erhalten den wöchentlichen SHA-256-Audit-Digest und frühe kostenlose Picks.',
    pro_early_access: 'Early-Access-Platz mit regionalem PPP-Tarif reserviert. Keine Kreditkarte erforderlich.',
    api_waitlist: 'Auf der Warteliste für die quantitative API eingetragen.',
  },
  fr: {
    weekly_digest: 'Inscription confirmée. Vous recevrez le bilan hebdomadaire audité SHA-256 et nos picks gratuits.',
    pro_early_access: 'Accès anticipé réservé avec votre tarif PPP régional. Sans carte bancaire.',
    api_waitlist: 'Inscrit sur la liste d’attente API quantitative.',
  },
  vi: {
    weekly_digest: 'Đăng ký thành công. Bạn sẽ nhận bản tin kiểm toán SHA-256 hàng tuần và nhận định miễn phí sớm.',
    pro_early_access: 'Đã giữ suất truy cập sớm theo mức giá PPP khu vực. Không cần thẻ tín dụng.',
    api_waitlist: 'Đã thêm vào danh sách chờ API định lượng.',
  },
  th: {
    weekly_digest: 'สมัครเรียบร้อย คุณจะได้รับรายงานตรวจสอบ SHA-256 รายสัปดาห์และคู่คัดฟรีล่วงหน้า',
    pro_early_access: 'สำรองสิทธิ์เข้าถึงล่วงหน้าพร้อมล็อกราคา PPP ท้องถิ่นแล้ว ไม่ต้องใช้บัตรเครดิต',
    api_waitlist: 'เพิ่มเข้าสู่รายชื่อรอรับสิทธิ์ Quantitative API เรียบร้อย',
  },
};

export function getLocalizedSubscribeSuccess(locale: AppLocale, intent: SubscriberIntent): string {
  return SUCCESS_MESSAGES[locale]?.[intent] ?? SUCCESS_MESSAGES.en[intent];
}

export function validateSubscriptionPayload(rawBody: unknown): ValidationResult {
  if (!rawBody || typeof rawBody !== 'object' || Array.isArray(rawBody)) {
    return {
      ok: false,
      code: 'INVALID_JSON',
      status: 400,
      message: 'Request body must be a JSON object.',
    };
  }
  const body = rawBody as Record<string, unknown>;

  // Honeypot anti-bot field: real users never populate hidden `website` input.
  if (typeof body.website === 'string' && body.website.trim().length > 0) {
    return {
      ok: false,
      code: 'BOT_DETECTED',
      status: 400,
      message: 'Submission rejected.',
    };
  }

  const rawEmail = typeof body.email === 'string' ? body.email.trim().toLowerCase() : '';
  if (!rawEmail || rawEmail.length > 254 || !EMAIL_RE.test(rawEmail)) {
    return {
      ok: false,
      code: 'INVALID_EMAIL',
      status: 400,
      message: 'Please provide a valid email address.',
    };
  }

  const locale = normalizeLocale(typeof body.locale === 'string' ? body.locale : 'en');
  const rawCountry =
    typeof body.country_code === 'string'
      ? body.country_code
      : typeof body.countryCode === 'string'
      ? body.countryCode
      : '';
  const countryTrimmed = rawCountry.trim().toUpperCase();
  const country_code = /^[A-Z]{2}$/.test(countryTrimmed) ? countryTrimmed : null;

  const rawChannel = String(body.channel_preference ?? body.channelPreference ?? 'email')
    .trim()
    .toLowerCase() as SubscriberChannel;
  const channel_preference: SubscriberChannel = VALID_CHANNELS.has(rawChannel) ? rawChannel : 'email';

  const rawIntent = String(body.intent ?? 'weekly_digest')
    .trim()
    .toLowerCase() as SubscriberIntent;
  const intent: SubscriberIntent = VALID_INTENTS.has(rawIntent) ? rawIntent : 'weekly_digest';

  const rawSource =
    typeof body.source_path === 'string'
      ? body.source_path
      : typeof body.sourcePath === 'string'
      ? body.sourcePath
      : '';
  const cleanSource = rawSource.trim().slice(0, 160);
  const source_path = cleanSource.startsWith('/') ? cleanSource : null;

  return {
    ok: true,
    data: {
      email: rawEmail,
      locale,
      country_code,
      channel_preference,
      intent,
      source_path,
    },
  };
}

export class SlidingWindowRateLimiter {
  private readonly hits = new Map<string, number[]>();

  constructor(
    private readonly maxRequests: number = 6,
    private readonly windowMs: number = 60_000
  ) {}

  allow(key: string, nowMs: number = Date.now()): boolean {
    const cutoff = nowMs - this.windowMs;
    const recent = (this.hits.get(key) ?? []).filter((ts) => ts > cutoff);
    if (recent.length >= this.maxRequests) {
      this.hits.set(key, recent);
      return false;
    }
    recent.push(nowMs);
    this.hits.set(key, recent);
    if (this.hits.size > 2_000) {
      for (const [k, list] of this.hits.entries()) {
        if (!list.length || list[list.length - 1] <= cutoff) {
          this.hits.delete(k);
        }
      }
    }
    return true;
  }
}

export function isValidUnsubscribeToken(token: string | null | undefined): token is string {
  return typeof token === 'string' && /^[a-f0-9]{32}$/i.test(token.trim());
}
