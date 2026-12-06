import { getWtpOptionsForTier, type PppTier, type WtpOption } from '@/lib/pppTier';

export interface SurveyOption {
  value: string;
  labelEn: string;
  labelId: string;
}

export const DISCOVERY_SOURCE_OPTIONS: ReadonlyArray<SurveyOption> = [
  { value: 'Reddit', labelEn: 'Reddit', labelId: 'Reddit' },
  { value: 'Telegram', labelEn: 'Telegram', labelId: 'Telegram' },
  { value: 'Discord', labelEn: 'Discord', labelId: 'Discord' },
  { value: 'X / Twitter', labelEn: 'X / Twitter', labelId: 'X / Twitter' },
  { value: 'Google Search', labelEn: 'Google Search', labelId: 'Google Search' },
  { value: 'Friend / Group', labelEn: 'Friend / Group', labelId: 'Teman / Grup' },
  { value: 'AI / LLM', labelEn: 'AI / LLM (ChatGPT, Gemini, etc.)', labelId: 'AI / LLM (ChatGPT, Gemini, dsb.)' },
  { value: 'Other', labelEn: 'Other', labelId: 'Lainnya' },
];

export const FAVORITE_MARKET_OPTIONS: ReadonlyArray<SurveyOption> = [
  { value: 'Asian Handicap', labelEn: 'Asian Handicap', labelId: 'Asian Handicap' },
  { value: 'Over / Under', labelEn: 'Over / Under', labelId: 'Over / Under' },
  { value: 'BTTS', labelEn: 'BTTS', labelId: 'BTTS' },
  { value: '1X2 / Moneyline', labelEn: '1X2 / Moneyline', labelId: '1X2 / Moneyline' },
  { value: 'Stats & Ledger only', labelEn: 'Stats & Ledger only', labelId: 'Statistik & Ledger saja' },
];

export const EXPERIENCE_LEVEL_OPTIONS: ReadonlyArray<SurveyOption> = [
  { value: 'Casual / Beginner', labelEn: 'Casual / Beginner', labelId: 'Kasual / Pemula' },
  { value: 'Weekly Regular', labelEn: 'Weekly Regular', labelId: 'Rutin Mingguan' },
  { value: 'Serious (Value / CLV)', labelEn: 'Serious (Value / CLV)', labelId: 'Serius (Value / CLV)' },
  { value: 'Data / Quant Analyst', labelEn: 'Data / Quant Analyst', labelId: 'Analis Data / Quant' },
];

export const PRIMARY_GOAL_OPTIONS: ReadonlyArray<SurveyOption> = [
  { value: 'Daily Picks', labelEn: 'Daily Picks', labelId: 'Picks Harian' },
  { value: 'Check Accuracy & Ledger', labelEn: 'Check Accuracy & Ledger', labelId: 'Cek Akurasi & Ledger' },
  { value: 'Odds Comparison', labelEn: 'Odds Comparison', labelId: 'Perbandingan Odds' },
  { value: 'Learn Football Analytics', labelEn: 'Learn Football Analytics', labelId: 'Belajar Analitik Sepak Bola' },
];

const DISCOVERY_SET = new Set(DISCOVERY_SOURCE_OPTIONS.map((o) => o.value));
const MARKET_SET = new Set(FAVORITE_MARKET_OPTIONS.map((o) => o.value));
const EXPERIENCE_SET = new Set(EXPERIENCE_LEVEL_OPTIONS.map((o) => o.value));
const GOAL_SET = new Set(PRIMARY_GOAL_OPTIONS.map((o) => o.value));

export interface OnboardingAnswers {
  discovery_source: string;
  favorite_market: string;
  experience_level: string;
  primary_goal: string;
  willingness_to_pay: string;
}

export type OnboardingValidationResult =
  | { ok: true; action: 'skip' }
  | { ok: true; action: 'submit'; answers: OnboardingAnswers }
  | { ok: false; status: number; error: string };

function normalizeHyphens(s: string): string {
  return s.replace(/[\u2013\u2014-]/g, '–').replace(/\s+/g, ' ').trim();
}

export function matchWtpOptionForTier(rawInput: unknown, tier: PppTier): WtpOption | null {
  if (typeof rawInput !== 'string') return null;
  const cleaned = normalizeHyphens(rawInput);
  if (!cleaned) return null;
  const options = getWtpOptionsForTier(tier);
  const lower = cleaned.toLowerCase();
  for (const opt of options) {
    if (
      normalizeHyphens(opt.value).toLowerCase() === lower ||
      normalizeHyphens(opt.label).toLowerCase() === lower ||
      normalizeHyphens(opt.labelId).toLowerCase() === lower
    ) {
      return opt;
    }
  }
  return null;
}

export function validateOnboardingPayload(
  rawBody: unknown,
  serverPppTier: PppTier
): OnboardingValidationResult {
  if (!rawBody || typeof rawBody !== 'object' || Array.isArray(rawBody)) {
    return { ok: false, status: 400, error: 'Request body must be a JSON object.' };
  }

  const body = rawBody as Record<string, unknown>;
  const action = typeof body.action === 'string' ? body.action.trim().toLowerCase() : 'submit';

  if (action === 'skip') {
    return { ok: true, action: 'skip' };
  }

  if (action !== 'submit') {
    return { ok: false, status: 400, error: 'Unsupported onboarding action.' };
  }

  const discovery = typeof body.discovery_source === 'string' ? body.discovery_source.trim() : '';
  const market = typeof body.favorite_market === 'string' ? body.favorite_market.trim() : '';
  const experience = typeof body.experience_level === 'string' ? body.experience_level.trim() : '';
  const goal = typeof body.primary_goal === 'string' ? body.primary_goal.trim() : '';

  if (!DISCOVERY_SET.has(discovery)) {
    return { ok: false, status: 400, error: 'Invalid discovery_source option.' };
  }
  if (!MARKET_SET.has(market)) {
    return { ok: false, status: 400, error: 'Invalid favorite_market option.' };
  }
  if (!EXPERIENCE_SET.has(experience)) {
    return { ok: false, status: 400, error: 'Invalid experience_level option.' };
  }
  if (!GOAL_SET.has(goal)) {
    return { ok: false, status: 400, error: 'Invalid primary_goal option.' };
  }

  const matchedWtp = matchWtpOptionForTier(body.willingness_to_pay, serverPppTier);
  if (!matchedWtp) {
    return { ok: false, status: 400, error: 'Invalid willingness_to_pay option for your PPP tier.' };
  }

  return {
    ok: true,
    action: 'submit',
    answers: {
      discovery_source: discovery,
      favorite_market: market,
      experience_level: experience,
      primary_goal: goal,
      willingness_to_pay: matchedWtp.value,
    },
  };
}

export interface OnboardingCopy {
  badge: string;
  eta: string;
  stepOf: (step: number, total: number) => string;
  skip: string;
  back: string;
  saving: string;
  researchNote: string;
  clickToFinish: string;
  errorGeneric: string;
  questions: {
    discovery_source: string;
    favorite_market: string;
    experience_level: string;
    primary_goal: string;
    willingness_to_pay: string;
  };
}

export function getOnboardingCopy(locale: string): OnboardingCopy {
  const isId = locale.trim().toLowerCase() === 'id';
  if (isId) {
    return {
      badge: 'Selamat Datang di SALMO',
      eta: '15 detik · 1-klik',
      stepOf: (step, total) => `Pertanyaan ${step} dari ${total}`,
      skip: 'Lewati dulu',
      back: 'Kembali',
      saving: 'Menyimpan...',
      researchNote: 'Hanya untuk riset produk — SALMO 100% gratis selama Public Beta (tanpa paywall).',
      clickToFinish: 'Klik satu opsi untuk langsung selesai',
      errorGeneric: 'Gagal menyimpan jawaban. Silakan coba lagi atau klik Lewati dulu.',
      questions: {
        discovery_source: 'Dari mana kamu tahu SALMO?',
        favorite_market: 'Pasar mana yang paling diminati?',
        experience_level: 'Level pengalaman saat ini?',
        primary_goal: 'Tujuan utama pakai SALMO?',
        willingness_to_pay: 'Jika SALMO merilis 30-Day Pro Pass nanti, kisaran harga mana yang wajar?',
      },
    };
  }
  return {
    badge: 'Welcome to SALMO',
    eta: '15 sec · 1-click',
    stepOf: (step, total) => `Question ${step} of ${total}`,
    skip: 'Skip for now',
    back: 'Back',
    saving: 'Saving...',
    researchNote: 'Product research only — SALMO is 100% free during Public Beta with no paywall.',
    clickToFinish: 'Click an option to finish instantly',
    errorGeneric: 'Could not save your response. Please retry or click Skip for now.',
    questions: {
      discovery_source: 'How did you hear about SALMO?',
      favorite_market: 'Which market are you most interested in?',
      experience_level: 'What is your current experience level?',
      primary_goal: 'What is your main goal with SALMO?',
      willingness_to_pay: 'If SALMO releases a 30-Day Pro Pass later, what price range feels fair?',
    },
  };
}
