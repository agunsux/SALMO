/**
 * Automatic 4-Tier Purchasing Power Parity (PPP) mapping & member geo/device helpers.
 * Pure module with zero server-only imports so both API routes and UI can share types/options.
 */

export type PppTier = 1 | 2 | 3 | 4;
export type DeviceType = 'mobile' | 'desktop' | 'tablet';

export const TIER_1_COUNTRIES = [
  'US', 'GB', 'CA', 'AU', 'NZ', 'CH', 'NO', 'SE', 'DK', 'FI',
  'IE', 'DE', 'FR', 'NL', 'BE', 'AT', 'LU', 'SG', 'JP', 'HK',
] as const;

export const TIER_2_COUNTRIES = [
  'ES', 'IT', 'PT', 'PL', 'CZ', 'GR', 'HU', 'SK', 'SI', 'EE',
  'LT', 'LV', 'AE', 'QA', 'SA', 'IL', 'KR', 'TW', 'MX', 'CL', 'UY',
] as const;

export const TIER_3_COUNTRIES = [
  'BR', 'MY', 'TH', 'TR', 'PE', 'CO', 'AR', 'ZA', 'RO', 'BG',
  'HR', 'RS', 'CN', 'CR', 'PA',
] as const;

export const TIER_4_NOTABLE_COUNTRIES = [
  'ID', 'VN', 'PH', 'IN', 'PK', 'BD', 'NG', 'KE', 'GH', 'EG', 'MA',
] as const;

const TIER_1_SET = new Set<string>(TIER_1_COUNTRIES);
const TIER_2_SET = new Set<string>(TIER_2_COUNTRIES);
const TIER_3_SET = new Set<string>(TIER_3_COUNTRIES);

const INVALID_COUNTRY_CODES = new Set(['XX', 'T1', 'A1', 'A2', 'ZZ']);

export interface WtpOption {
  /** Human-readable range displayed on the button (English canonical). */
  label: string;
  /** Indonesian display label. */
  labelId: string;
  /** Canonical stored string combining PPP tier code + range, e.g. `T4: $5–$10 / 30d`. */
  value: string;
  /** False only for `Free only`. */
  isPaid: boolean;
}

const RAW_WTP_OPTIONS_BY_TIER: Record<PppTier, ReadonlyArray<{ label: string; labelId: string; isPaid: boolean }>> = {
  1: [
    { label: 'Free only', labelId: 'Gratis saja', isPaid: false },
    { label: 'Credit Pack ($5–$10)', labelId: 'Paket Kredit ($5–$10)', isPaid: true },
    { label: '$15–$25 / 30d', labelId: '$15–$25 / 30 hari', isPaid: true },
    { label: '$25–$45 / 30d', labelId: '$25–$45 / 30 hari', isPaid: true },
    { label: '$45+ / 30d', labelId: '$45+ / 30 hari', isPaid: true },
  ],
  2: [
    { label: 'Free only', labelId: 'Gratis saja', isPaid: false },
    { label: 'Credit Pack ($5–$8)', labelId: 'Paket Kredit ($5–$8)', isPaid: true },
    { label: '$10–$20 / 30d', labelId: '$10–$20 / 30 hari', isPaid: true },
    { label: '$20–$35 / 30d', labelId: '$20–$35 / 30 hari', isPaid: true },
    { label: '$35+ / 30d', labelId: '$35+ / 30 hari', isPaid: true },
  ],
  3: [
    { label: 'Free only', labelId: 'Gratis saja', isPaid: false },
    { label: 'Credit Pack ($5)', labelId: 'Paket Kredit ($5)', isPaid: true },
    { label: '$8–$15 / 30d', labelId: '$8–$15 / 30 hari', isPaid: true },
    { label: '$15–$25 / 30d', labelId: '$15–$25 / 30 hari', isPaid: true },
    { label: '$25+ / 30d', labelId: '$25+ / 30 hari', isPaid: true },
  ],
  4: [
    { label: 'Free only', labelId: 'Gratis saja', isPaid: false },
    { label: 'Credit Pack ($5)', labelId: 'Paket Kredit ($5)', isPaid: true },
    { label: '$5–$10 / 30d', labelId: '$5–$10 / 30 hari', isPaid: true },
    { label: '$10–$15 / 30d', labelId: '$10–$15 / 30 hari', isPaid: true },
    { label: '$15+ / 30d', labelId: '$15+ / 30 hari', isPaid: true },
  ],
};

export function normalizeMemberCountryCode(raw?: string | null): string {
  if (!raw) return 'UNKNOWN';
  const code = raw.trim().toUpperCase();
  if (/^[A-Z]{2}$/.test(code) && !INVALID_COUNTRY_CODES.has(code)) {
    return code;
  }
  return 'UNKNOWN';
}

export function normalizeCity(raw?: string | null): string | null {
  if (!raw) return null;
  let value = raw.trim();
  if (!value) return null;
  try {
    if (value.includes('%')) {
      value = decodeURIComponent(value);
    }
  } catch {
    // Keep original trimmed value if percent-decoding fails
  }
  const clean = value.replace(/[\r\n\t\x00-\x1f\x7f]+/g, ' ').replace(/\s{2,}/g, ' ').trim().slice(0, 100);
  return clean.length > 0 ? clean : null;
}

export function resolvePppTier(countryCode?: string | null): PppTier {
  const code = normalizeMemberCountryCode(countryCode);
  if (TIER_1_SET.has(code)) return 1;
  if (TIER_2_SET.has(code)) return 2;
  if (TIER_3_SET.has(code)) return 3;
  return 4;
}

export function detectDeviceType(userAgent?: string | null): DeviceType {
  const ua = (userAgent || '').trim();
  if (!ua) return 'desktop';
  if (/(ipad|tablet|playbook|silk|kindle)/i.test(ua) || (/android/i.test(ua) && !/mobile/i.test(ua))) {
    return 'tablet';
  }
  if (/(mobi|iphone|ipod|android.*mobile|windows phone|blackberry|opera mini|iemobile)/i.test(ua)) {
    return 'mobile';
  }
  return 'desktop';
}

export function formatWtpStorageValue(tier: PppTier, optionLabel: string): string {
  return `T${tier}: ${optionLabel}`;
}

export function getWtpOptionsForTier(tier: PppTier): WtpOption[] {
  const safeTier: PppTier = tier === 1 || tier === 2 || tier === 3 || tier === 4 ? tier : 4;
  return RAW_WTP_OPTIONS_BY_TIER[safeTier].map((item) => ({
    label: item.label,
    labelId: item.labelId,
    value: formatWtpStorageValue(safeTier, item.label),
    isPaid: item.isPaid,
  }));
}

export function parseWtpStorageValue(stored?: string | null): {
  tier: PppTier | null;
  label: string;
  isPaid: boolean;
} {
  const raw = (stored || '').trim();
  if (!raw) return { tier: null, label: '', isPaid: false };
  const match = raw.match(/^T([1-4])\s*[:|]\s*(.+)$/i);
  const tier = match ? (Number(match[1]) as PppTier) : null;
  const label = (match ? match[2] : raw).trim();
  const isPaid = label.length > 0 && label.toLowerCase() !== 'free only';
  return { tier, label, isPaid };
}

export function isPaidWtpChoice(stored?: string | null): boolean {
  return parseWtpStorageValue(stored).isPaid;
}

export function extractGeoAndDeviceFromHeaders(
  getHeader: (name: string) => string | null
): {
  countryCode: string;
  city: string | null;
  pppTier: PppTier;
  deviceType: DeviceType;
} {
  const countryCode = normalizeMemberCountryCode(
    getHeader('cf-ipcountry') ?? getHeader('x-vercel-ip-country')
  );
  const city = normalizeCity(getHeader('cf-ipcity') ?? getHeader('x-vercel-ip-city'));
  const pppTier = resolvePppTier(countryCode);
  const deviceType = detectDeviceType(getHeader('user-agent'));
  return { countryCode, city, pppTier, deviceType };
}
